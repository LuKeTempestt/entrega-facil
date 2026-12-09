# -*- coding: utf-8 -*-
"""Auditoria de QA (OpenCode). Rodam de verdade contra o que já foi entregue:

A) Segurança do avaliador (código do aluno = não confiável):
   - timeout mata a árvore inteira de processos (entrega/avaliador/_processo.py)
   - ambiente do aluno não herda VIRTUAL_ENV/PYTHONPATH do professor
   - log gigante é cortado
   - coleta.extrair_zip bloqueia zip-slip / zip-bomba
   - relatório HTML não vaza variáveis de ambiente do professor
B) Auditoria estática do pacote entrega/: sem caminho absoluto hardcoded,
   sem print de os.environ, sem eval/exec.
C) Segurança do fluxo de dados (núcleo): path traversal em `caminho:` e em
   `arquivo:` bloqueado no manifesto; zip-slip bloqueado na extração; erros pt-BR;
   cache sem caminho absoluto do aluno.
D) Portabilidade Windows/Linux: barra invertida no manifesto, UTF-8 sem BOM.
"""
import io
import sys
import time
import zipfile
from pathlib import Path

import pytest

from _apoio import CSV_UTF8, PROJETO, manifesto, parece_ptbr


def _zip_bytes(membros: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in membros.items():
            z.writestr(nome, conteudo)
    return buf.getvalue()


# ------------------------------------------------- A) avaliador (Claude Code)
def _processo():
    return pytest.importorskip("entrega.avaliador._processo")


def test_avaliador_timeout_mata_processo_longo_rapido():
    p = _processo()
    t0 = time.monotonic()
    s = p.executar([sys.executable, "-c", "import time; time.sleep(60)"], timeout=2)
    dur = time.monotonic() - t0
    assert s.estourou_tempo is True and s.returncode is None
    assert dur < 15, f"timeout não matou rápido: levou {dur:.1f}s"


def test_avaliador_timeout_mata_arvore_de_processos():
    p = _processo()
    code = (
        "import subprocess,sys,time;"
        "subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);"
        "time.sleep(60)"
    )
    t0 = time.monotonic()
    s = p.executar([sys.executable, "-c", code], timeout=2)
    dur = time.monotonic() - t0
    assert s.estourou_tempo is True
    assert dur < 20, f"árvore de processos não foi morta: {dur:.1f}s"


def test_avaliador_ambiente_base_limpa_venv_e_pythonpath(monkeypatch):
    p = _processo()
    for chave, valor in (("VIRTUAL_ENV", "/venv/professor"), ("PYTHONPATH", "/segredo"),
                         ("PYTHONHOME", "/home"), ("CONDA_PREFIX", "/conda")):
        monkeypatch.setenv(chave, valor)
    env = p.ambiente_base()
    for chave in ("VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME", "CONDA_PREFIX"):
        assert chave not in env, f"{chave} vazou para o ambiente do aluno"
    assert env["PYTHONIOENCODING"] == "utf-8" and env["PYTHONUTF8"] == "1"


def test_avaliador_saida_corta_log_gigante():
    p = _processo()
    s = p.executar([sys.executable, "-c", "print('x' * 500_000)"], timeout=30)
    assert s.estourou_tempo is False
    assert len(s.stdout) <= 200_000 + 200, f"log não foi cortado: {len(s.stdout)} chars"


def test_coleta_extrai_zip_bloqueia_zip_slip(tmp_path):
    coleta = pytest.importorskip("entrega.avaliador.coleta")
    malicioso = tmp_path / "malicioso.zip"
    malicioso.write_bytes(_zip_bytes({"../evil.txt": b"pwned", "ok.csv": CSV_UTF8}))
    destino = tmp_path / "saida"
    with pytest.raises(Exception):
        coleta.extrair_zip(malicioso, destino)
    assert not (tmp_path / "evil.txt").exists(), "zip slip: evil.txt escapou"


def test_coleta_extrai_zip_bloqueia_zip_bomba_bytes(tmp_path):
    # Limite real medido em coleta.py:20 — LIMITE_ZIP_BYTES = 2 GiB descompactados.
    # Escrevo 3 GiB de zeros via stream (deflate deixa o .zip pequeno no disco).
    coleta = pytest.importorskip("entrega.avaliador.coleta")
    bomba = tmp_path / "bomba.zip"
    with zipfile.ZipFile(bomba, "w", zipfile.ZIP_DEFLATED) as z:
        with z.open("grande.bin", "w", force_zip64=True) as w:  # 3 GiB exige zip64
            bloco = b"\0" * (64 * 1024 * 1024)
            for _ in range(48):  # 48 * 64 MiB = 3 GiB > limite de 2 GiB
                w.write(bloco)
    with pytest.raises(Exception):
        coleta.extrair_zip(bomba, tmp_path / "saida2")


def test_coleta_extrai_zip_bloqueia_arquivos_demais(tmp_path):
    # Limite real medido em coleta.py:21 — LIMITE_ZIP_ARQUIVOS = 20_000.
    coleta = pytest.importorskip("entrega.avaliador.coleta")
    muitos = tmp_path / "muitos.zip"
    with zipfile.ZipFile(muitos, "w", zipfile.ZIP_DEFLATED) as z:
        for i in range(20_001):
            z.writestr(f"a{i}.txt", b"x")
    with pytest.raises(Exception):
        coleta.extrair_zip(muitos, tmp_path / "saida3")


def test_relatorio_html_nao_vaza_env_do_professor(monkeypatch, tmp_path):
    aval = pytest.importorskip("entrega.avaliador.avaliar")
    rel = pytest.importorskip("entrega.avaliador.relatorio")
    monkeypatch.setenv("SEGREDO_TESTE_QA", "valor-secreto-987654")
    cfg = aval.Config(saida=tmp_path)
    reg = aval.Registro(ident="1", origem="local", slug="teste", status="ok",
                        mensagem="tudo certo", stdout="ok", stderr="")
    html = rel.gerar_html([reg], cfg, tmp_path / "relatorio.html")
    texto = html.read_text(encoding="utf-8")
    assert "valor-secreto-987654" not in texto, "segredo do ambiente vazou no relatório HTML"


# ------------------------------------- B) auditoria estática do pacote entrega/
def _py_do_pacote():
    pacote = PROJETO / "entrega"
    if not pacote.exists():
        return []
    return sorted(p for p in pacote.rglob("*.py") if "__pycache__" not in p.parts)


def test_pacote_sem_caminho_absoluto_do_windows_hardcoded():
    achados = []
    for arq in _py_do_pacote():
        for i, linha in enumerate(arq.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if "C:\\Users" in linha or "C:/Users" in linha:
                achados.append(f"{arq.relative_to(PROJETO)}:{i}")
    assert not achados, "caminho absoluto hardcoded no pacote: " + "; ".join(achados)


def test_pacote_sem_print_de_variaveis_de_ambiente():
    achados = []
    for arq in _py_do_pacote():
        for i, linha in enumerate(arq.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            cod = linha.split("#", 1)[0]
            if "print(" in cod and ("environ" in cod or "getenv" in cod):
                achados.append(f"{arq.relative_to(PROJETO)}:{i}: {linha.strip()}")
    assert not achados, "print de env (segredo pode vazar no relatório): " + "; ".join(achados)


def test_pacote_sem_eval_exec():
    achados = []
    for arq in _py_do_pacote():
        for i, linha in enumerate(arq.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            cod = linha.split("#", 1)[0]
            if "eval(" in cod or "exec(" in cod:
                achados.append(f"{arq.relative_to(PROJETO)}:{i}")
    assert not achados, "eval/exec no pacote: " + "; ".join(achados)


# ------------------------------------- C) segurança do fluxo de dados (núcleo)
def test_path_traversal_em_caminho_e_bloqueado_no_manifesto(dados, fabrica_entrega, tmp_path):
    fora = tmp_path / "fora_da_entrega.csv"
    fora.write_bytes(CSV_UTF8)
    fabrica_entrega(manifesto([{"caminho": "../fora_da_entrega.csv"}]))
    with pytest.raises(Exception) as exc:
        dados.carregar("estudantes")
    assert parece_ptbr(str(exc.value)), f"mensagem não parece pt-BR: {exc.value}"


def test_path_traversal_em_glob_arquivo_e_bloqueado_no_manifesto(dados, fabrica_entrega):
    fabrica_entrega(
        manifesto([{"caminho": "pacote.zip"}], arquivo="../*.csv"),
        {"pacote.zip": _zip_bytes({"dentro.csv": CSV_UTF8})},
    )
    with pytest.raises(Exception) as exc:
        dados.carregar("estudantes")
    assert ".." in str(exc.value) or parece_ptbr(str(exc.value))


def test_zip_slip_bloqueado_na_extracao_do_nucleo(tmp_path):
    arquivos = pytest.importorskip("entrega.arquivos")
    malicioso = tmp_path / "malicioso.zip"
    malicioso.write_bytes(_zip_bytes({"../evil.txt": b"pwned", "ok.csv": CSV_UTF8}))
    destino = tmp_path / "extraido"
    destino.mkdir()
    with pytest.raises(Exception):
        arquivos.extrair_zip(malicioso, destino)
    assert not (tmp_path / "evil.txt").exists(), "zip slip no núcleo: evil.txt escapou"


def test_mensagem_fonte_inexistente_ptbr(dados, fabrica_entrega):
    fabrica_entrega(manifesto([{"caminho": "dados/faltando.csv"}]))
    with pytest.raises(Exception) as exc:
        dados.carregar("estudantes")
    assert parece_ptbr(str(exc.value)), f"mensagem não parece pt-BR: {exc.value}"


def test_cache_nao_guarda_caminho_absoluto_do_aluno(dados, fabrica_entrega, home_isolado):
    fabrica_entrega(manifesto([{"caminho": "dados/x.csv"}]), {"dados/x.csv": CSV_UTF8})
    dados.carregar("estudantes")
    cache = home_isolado / ".cache"
    if cache.exists():
        for arq in cache.rglob("*"):
            if arq.is_file():
                conteudo = arq.read_bytes()
                assert b"C:\\Users" not in conteudo and b"C:/Users" not in conteudo, (
                    f"caminho absoluto do aluno vazou no cache: {arq}"
                )


# ------------------------------------- D) portabilidade Windows/Linux
def test_barra_invertida_no_manifesto_funciona_no_windows(dados, fabrica_entrega):
    fabrica_entrega(manifesto([{"caminho": "dados\\x.csv"}]), {"dados/x.csv": CSV_UTF8})
    assert len(dados.carregar("estudantes")) == 2


def test_barra_normal_tambem_funciona(dados, fabrica_entrega):
    fabrica_entrega(manifesto([{"caminho": "dados/x.csv"}]), {"dados/x.csv": CSV_UTF8})
    assert len(dados.carregar("estudantes")) == 2


def test_manifesto_utf8_sem_bom_com_acentos(dados, fabrica_entrega):
    man = manifesto([{"caminho": "dados/x.csv"}])
    man["aluno"]["nome"] = "João Érica Çñ"
    raiz = fabrica_entrega(man, {"dados/x.csv": CSV_UTF8})
    bruto = (raiz / "entrega.yaml").read_bytes()
    assert not bruto.startswith(b"\xef\xbb\xbf"), "entrega.yaml deve ser UTF-8 sem BOM"
    assert len(dados.carregar("estudantes")) == 2
    assert dados.carregar("estudantes").iloc[0]["nome"] == "Ana"


# --------------------------- E) 0.1.2: cotas do ZIP de dados, logs e glob ambíguo
def test_zip_de_dados_respeita_a_cota_de_bytes(tmp_path, monkeypatch):
    arquivos = pytest.importorskip("entrega.arquivos")
    monkeypatch.setattr(arquivos, "LIMITE_ZIP_BYTES", 64 * 1024)
    grande = tmp_path / "grande.zip"
    grande.write_bytes(_zip_bytes({"x.csv": b"x" * (128 * 1024)}))
    with pytest.raises(Exception, match="grande demais"):
        arquivos.extrair_zip(grande, tmp_path / "extrai")
    with pytest.raises(Exception, match="grande demais"):
        arquivos.selecionar_arquivo(grande, None, tmp_path / "tmp")


def test_zip_de_dados_respeita_a_cota_de_arquivos(tmp_path, monkeypatch):
    arquivos = pytest.importorskip("entrega.arquivos")
    monkeypatch.setattr(arquivos, "LIMITE_ZIP_ARQUIVOS", 3)
    muitos = tmp_path / "muitos.zip"
    muitos.write_bytes(_zip_bytes({f"a{i}.csv": b"1" for i in range(4)}))
    with pytest.raises(Exception, match="arquivos demais"):
        arquivos.extrair_zip(muitos, tmp_path / "extrai2")


def test_cota_do_zip_configuravel_por_variavel_de_ambiente(tmp_path, monkeypatch):
    arquivos = pytest.importorskip("entrega.arquivos")
    monkeypatch.setenv("ENTREGA_ZIP_MAX_ARQUIVOS", "2")
    arq = tmp_path / "tres.zip"
    arq.write_bytes(_zip_bytes({f"a{i}.csv": b"1" for i in range(3)}))
    with pytest.raises(Exception) as exc:
        arquivos.extrair_zip(arq, tmp_path / "saida")
    texto = str(exc.value)
    assert "ENTREGA_ZIP_MAX_ARQUIVOS" in texto, texto
    assert "empacotar" in texto and "link" in texto, texto


def test_copiar_limitado_conta_bytes_reais():
    from io import BytesIO

    arquivos = pytest.importorskip("entrega.arquivos")
    with pytest.raises(Exception, match="grande demais"):
        arquivos._copiar_limitado(BytesIO(b"x" * 100), BytesIO(), 50)
    saida = BytesIO()
    assert arquivos._copiar_limitado(BytesIO(b"abc"), saida, 50) == 47
    assert saida.getvalue() == b"abc"


def test_processo_corta_log_gigante_na_leitura(tmp_path):
    import os

    from entrega import processo

    codigo = "import sys; sys.stdout.write('x' * 2_000_000); sys.stderr.write('y' * 2_000_000)"
    s = processo.executar([sys.executable, "-c", codigo], tmp_path, dict(os.environ), timeout=60)
    assert s.returncode == 0
    assert len(s.stdout) <= processo.LIMITE_LOG + 200, f"stdout não foi cortado: {len(s.stdout)}"
    assert len(s.stderr) <= processo.LIMITE_LOG + 200, f"stderr não foi cortado: {len(s.stderr)}"
    assert "bytes omitidos" in s.stdout and "bytes omitidos" in s.stderr


def test_processo_timeout_mata_arvore_e_rapido(tmp_path):
    import os
    import subprocess

    from entrega import processo

    marca = tmp_path / "neto_vivo.txt"
    neto = f"import time; time.sleep(5); open(r'{marca}', 'w').write('vivo')"
    codigo = (
        "import subprocess,sys,time;"
        f"subprocess.Popen([sys.executable,'-c',{neto!r}]);"
        "time.sleep(60)"
    )
    t0 = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        processo.executar([sys.executable, "-c", codigo], tmp_path, dict(os.environ), timeout=1)
    dur = time.monotonic() - t0
    assert dur < 20, f"timeout não matou rápido: {dur:.1f}s"
    time.sleep(6)  # se o neto sobreviveu, ele grava a marca em 5 s
    assert not marca.exists(), "o processo neto sobreviveu ao timeout"


def test_glob_ambiguo_falha_listando_candidatos():
    from entrega.arquivos import selecionar_nome

    nomes = ["ok.csv", "spam.txt", "files_1/spam.txt", "files_2/spam.txt"]
    with pytest.raises(Exception) as exc:
        selecionar_nome(nomes, "spam.txt")
    texto = str(exc.value)
    for nome in ("spam.txt", "files_1/spam.txt", "files_2/spam.txt"):
        assert nome in texto, f"candidato {nome} não listado: {texto}"
    assert "específico" in texto
