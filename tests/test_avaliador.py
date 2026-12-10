# -*- coding: utf-8 -*-
"""QA do avaliador do professor (entrega/avaliador/ — dono: Claude Code).

Cobre, com entregas falsas LOCAIS:
- avaliar.py/coleta.py: um caso para cada status oficial (ok, erro_dependencia,
  base_inacessivel, entrega_inacessivel, timeout, erro_execucao);
- uma entrega: link do GitHub vira identificação; zip slip na coleta vira entrega_inacessivel;
- relatório HTML de 1 aluno: detalhe aberto, sem filtros, busca ou tabela de turma;
- relatório HTML: não vaza variáveis de ambiente nem caminhos do professor;
- modo --docker marcado @pytest.mark.docker.

Roda contra o executor REAL do núcleo (entrega/executor.py, medido ORIGEM=nucleo
em 2026-12-08). Se falhar por mudança de outro agente, o teste falha de propósito:
registramos arquivo:linha em notas/opencode.md em vez de contornar.

Roda com venv efêmero (nada instala no Python global):
  python -m uv run --no-project --with-editable . --with pytest --with pytest-httpserver --with uv \
      python -m pytest tests/test_avaliador.py -q
(o --with uv coloca o binário uv no PATH do venv; no PC do professor o uv já está no PATH)
"""
import time
import zipfile
from pathlib import Path

import pytest
import yaml

from _apoio import CSV_UTF8


# ------------------------------------------------------------------ helpers
def _entrega(pasta: Path, *, main: str, fontes=None, requirements: str = "") -> Path:
    """Entrega falsa local válida (entrega.yaml + main.py + requirements + dados)."""
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "dados").mkdir(exist_ok=True)
    (pasta / "dados" / "x.csv").write_bytes(CSV_UTF8)
    (pasta / "main.py").write_text(main, encoding="utf-8")
    (pasta / "requirements.txt").write_text(requirements, encoding="utf-8")
    man = {
        "aluno": {"nome": pasta.name.capitalize(), "matricula": "1"},
        "atividade": "Atividade QA",
        "python": "3.11",
        "entrada": "main.py",
        "dependencias": "requirements.txt",
        "dados": [{
            "nome": "estudantes",
            "fontes": fontes or [{"caminho": "dados/x.csv"}],
            "arquivo": "*",
            "sha256": None,
        }],
        "saidas": ["resultados/"],
    }
    (pasta / "entrega.yaml").write_text(yaml.safe_dump(man, allow_unicode=True), encoding="utf-8")
    return pasta


@pytest.fixture
def host_pronto():
    """Garante uv no PATH (no venv efêmero de teste o uv vem do pacote; no PC real já está)."""
    from entrega.avaliador import executor
    executor.preparar_host()


def _avaliar(tmp_path: Path, pasta: Path, timeout: float = 8, **cfg_kw):
    from entrega.avaliador.avaliar import Config, avaliar_entrega
    from entrega.avaliador.coleta import entrega_unica
    cfg = Config(saida=tmp_path / "saida", timeout=timeout, **cfg_kw)
    return avaliar_entrega(entrega_unica(str(pasta)), cfg, progresso=lambda *a: None)


def _zip_entrega(caminho: Path, membros: dict) -> Path:
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in membros.items():
            z.writestr(nome, conteudo)
    return caminho


# ------------------------------------------------- 1) um caso por status oficial
def test_status_ok(tmp_path, host_pronto):
    ent = _entrega(tmp_path / "ana", main="print('ola do aluno')\n")
    reg = _avaliar(tmp_path, ent)
    assert reg.status == "ok", f"esperava ok, veio {reg.status}: {reg.stderr[-400:]}"
    assert "ola do aluno" in reg.stdout
    assert reg.aluno == "Ana" and reg.matricula == "1"


def test_status_erro_execucao(tmp_path, host_pronto):
    ent = _entrega(tmp_path / "bruno", main="1/0\n")
    reg = _avaliar(tmp_path, ent)
    assert reg.status == "erro_execucao", f"{reg.status}: {reg.mensagem}"
    assert "ZeroDivisionError" in (reg.stderr + reg.mensagem)


def test_status_erro_dependencia(tmp_path, host_pronto):
    # import faltando -> refinar_status converte erro_execucao em erro_dependencia
    ent = _entrega(tmp_path / "carla", main="import modulo_inexistente_xyz123\n")
    reg = _avaliar(tmp_path, ent)
    assert reg.status == "erro_dependencia", f"{reg.status}: {reg.mensagem}"
    assert "modulo_inexistente_xyz123" in reg.mensagem


def test_status_base_inacessivel(tmp_path, host_pronto):
    ent = _entrega(tmp_path / "diego", main="print('x')\n",
                   fontes=[{"caminho": "dados/faltando.csv"}])
    reg = _avaliar(tmp_path, ent)
    assert reg.status == "base_inacessivel", f"{reg.status}: {reg.mensagem}"


def test_status_timeout(tmp_path, host_pronto):
    ent = _entrega(tmp_path / "elisa", main="import time; time.sleep(120)\n")
    t0 = time.monotonic()
    reg = _avaliar(tmp_path, ent, timeout=6)
    total = time.monotonic() - t0
    assert reg.status == "timeout", f"{reg.status}: {reg.mensagem}"
    assert total < 60, f"timeout demorou {total:.1f}s para matar"


def test_status_entrega_inacessivel(tmp_path, host_pronto):
    from entrega.avaliador.avaliar import Config, avaliar_item
    from entrega.avaliador.coleta import Entrega
    cfg = Config(saida=tmp_path / "saida", timeout=8)
    reg = avaliar_item(Entrega("Fantasma", str(tmp_path / "nao_existe.zip")), "fantasma", cfg)
    assert reg.status == "entrega_inacessivel", f"{reg.status}: {reg.mensagem}"


# ------------------------------------------------- 1b) uma entrega: link, zip slip
@pytest.mark.parametrize(
    ("sufixo", "ident"),
    [
        ("", "LuKeTempestt/entrega-facil"),
        (
            "/tree/v0.1.0/exemplos/ai-social-media",
            "LuKeTempestt/entrega-facil/exemplos/ai-social-media",
        ),
        (
            "/blob/main/exemplos/outra/entrega.yaml?plain=1#L1",
            "LuKeTempestt/entrega-facil/exemplos/outra/entrega.yaml",
        ),
    ],
)
def test_entrega_unica_ident_github(sufixo, ident):
    from entrega.avaliador.coleta import Entrega, entrega_unica

    origem = f"https://github.com/LuKeTempestt/entrega-facil{sufixo}"
    assert entrega_unica(origem) == Entrega(ident, origem)


def test_anonimizar_preserva_ident_github_e_oculta_pasta_local(tmp_path):
    from entrega.avaliador.avaliar import Config, Registro
    from entrega.avaliador.coleta import entrega_unica
    from entrega.avaliador.privacidade import anonimizar

    origem = "https://github.com/LuKeTempestt/entrega-facil/tree/v0.1.0/exemplos/ai-social-media"
    item = entrega_unica(origem)
    cfg = Config(saida=tmp_path / "relatorio")
    codigo = cfg.saida / "_trabalho" / "exemplo" / "codigo"
    registro = Registro(ident=item.ident, origem=item.origem, slug="exemplo", stdout=str(codigo))
    limpo = anonimizar(registro, cfg)

    assert limpo.ident == "LuKeTempestt/entrega-facil/exemplos/ai-social-media"
    assert limpo.origem == origem
    assert limpo.stdout == "<entrega>"


def test_obter_de_zip_local_acha_raiz_do_manifesto(tmp_path):
    from entrega.avaliador.coleta import Entrega, obter
    z = _zip_entrega(tmp_path / "fabio.zip", {
        "pasta-mae/entrega.yaml": "atividade: x\n",
        "pasta-mae/main.py": "print(1)\n",
    })
    raiz = obter(Entrega("Fabio", str(z)), tmp_path / "dest")
    assert (raiz / "entrega.yaml").is_file()
    assert (raiz / "main.py").is_file()


def test_zip_slip_na_coleta_bloqueado(tmp_path):
    from entrega.avaliador.coleta import Entrega, EntregaInacessivel, obter
    z = _zip_entrega(tmp_path / "mal.zip", {"../fora.txt": b"pwned", "entrega.yaml": "atividade: x\n"})
    with pytest.raises(EntregaInacessivel):
        obter(Entrega("Mal", str(z)), tmp_path / "dest2")
    assert not (tmp_path / "fora.txt").exists(), "zip slip: fora.txt escapou"


def test_zip_slip_vira_status_entrega_inacessivel(tmp_path, host_pronto):
    from entrega.avaliador.avaliar import Config, avaliar_item
    from entrega.avaliador.coleta import Entrega
    z = _zip_entrega(tmp_path / "mal2.zip", {"../../fora2.txt": b"pwned", "entrega.yaml": "atividade: x\n"})
    reg = avaliar_item(Entrega("Mal", str(z)), "mal", Config(saida=tmp_path / "saida", timeout=8))
    assert reg.status == "entrega_inacessivel", f"{reg.status}: {reg.mensagem}"
    assert not (tmp_path / "fora2.txt").exists()


# ------------------------------------------------- 1c) CLI gera o relatório HTML (sem CSV)
def test_cli_avaliar_gera_so_o_html(tmp_path, host_pronto):
    from entrega.avaliador import cli
    ent = _entrega(tmp_path / "ana", main="print('ok')\n")
    saida = tmp_path / "rel"
    rc = cli.main([str(ent), "-o", str(saida), "--timeout", "20"])
    assert rc == 0
    assert (saida / "relatorio.html").is_file()
    assert not (saida / "relatorio.csv").exists()


def _registro(ident, slug, status="ok", origem="aluno.zip", **kw):
    from entrega.avaliador.avaliar import Registro
    return Registro(ident=ident, origem=origem, slug=slug, status=status, **kw)


# ------------------------------------------------- 3) relatório HTML de 1 aluno
def test_relatorio_html_de_um_aluno_com_detalhe_aberto(tmp_path):
    from entrega.avaliador.avaliar import Config
    from entrega.avaliador.relatorio import gerar_html
    reg = _registro("ana_silva", "ana_silva", status="erro_execucao", aluno="Ana Silva",
                    mensagem="ZeroDivisionError: division by zero", stderr="Traceback\nZeroDivisionError")
    texto = gerar_html(reg, Config(saida=tmp_path), tmp_path / "relatorio.html").read_text(encoding="utf-8")
    assert "<h1>Relatório da entrega</h1>" in texto
    assert "Ana Silva: a entrega não rodou até o fim (erro de execução)." in texto
    assert "ZeroDivisionError: division by zero" in texto  # diagnóstico visível sem clicar
    assert '<details class="log" open>' in texto  # stderr aberto quando falhou
    for coisa_de_turma in ("filtro", "busca", "diario", "marca", 'class="cab"', "<script"):
        assert coisa_de_turma not in texto, coisa_de_turma


def test_relatorio_html_titulo_da_atividade(tmp_path):
    from entrega.avaliador.avaliar import Config
    from entrega.avaliador.relatorio import gerar_html
    reg = _registro("ana", "ana", aluno="Ana")
    texto = gerar_html(reg, Config(saida=tmp_path), tmp_path / "r.html", titulo="Atividade 2").read_text(encoding="utf-8")
    assert "<h1>Atividade 2</h1>" in texto and "Ana: a entrega rodou até o fim." in texto


def test_relatorio_html_nao_vaza_caminhos_do_professor(tmp_path):
    from entrega.avaliador.avaliar import Config
    from entrega.avaliador.relatorio import gerar_html
    # origem local guarda caminho absoluto da máquina do professor
    # (ex.: C:/Users/<usuario>/AppData/Local/Temp/...): não pode vazar no HTML
    origem = str(tmp_path / "entregas" / "ana")
    reg = _registro("ana", "ana", origem=origem, aluno="Ana")
    texto = gerar_html(reg, Config(saida=tmp_path), tmp_path / "relatorio.html").read_text(encoding="utf-8")
    assert "C:\\Users" not in texto and "C:/Users" not in texto, (
        "caminho absoluto do professor vazou no HTML (ver _detalhe/Origem em relatorio.py)"
    )
    assert str(tmp_path) not in texto, "caminho absoluto do professor vazou no HTML"


def test_relatorio_html_nao_vaza_variaveis_de_ambiente(tmp_path, monkeypatch):
    from entrega.avaliador.avaliar import Config
    from entrega.avaliador.relatorio import gerar_html
    monkeypatch.setenv("SEGREDO_PROFESSOR_QA", "senha-12345")
    reg = _registro("ana", "ana", aluno="Ana", stdout="ok", stderr="")
    html = gerar_html(reg, Config(saida=tmp_path), tmp_path / "relatorio.html")
    assert "senha-12345" not in html.read_text(encoding="utf-8"), "env do professor vazou no HTML"


# ------------------------------------------------- 5) 0.1.2: falha genérica na coleta vira status
def test_coleta_com_erro_generico_vira_status(tmp_path, monkeypatch):
    import ssl

    from entrega.avaliador import avaliar
    from entrega.avaliador.coleta import Entrega

    def obter_falho(item, destino, fora=None):
        # SSLError genérico (ex.: gdown com pasta privada do Drive) não é EntregaInacessivel
        raise ssl.SSLError("certificate verify failed: pasta privada do Drive")

    monkeypatch.setattr(avaliar, "obter", obter_falho)
    reg = avaliar.avaliar_item(Entrega("Bruno", "https://drive.google.com/drive/folders/x"), "bruno",
                               avaliar.Config(saida=tmp_path / "saida"))
    assert reg.status == "entrega_inacessivel"
    assert "SSLError" in reg.mensagem, reg.mensagem
    assert "certificado" in reg.mensagem, "mensagem deveria orientar falha de certificado"
    assert "Traceback" in reg.stderr


# ------------------------------------------------- 6) 0.1.2: teto no download da coleta
class _RespostaFalsa:
    headers: dict = {"Content-Length": str(3 * 1024**3)}

    def read(self, n):
        return b""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_baixar_recusa_tamanho_anunciado(tmp_path, monkeypatch):
    from entrega.avaliador import coleta

    monkeypatch.setattr(coleta.urllib.request, "urlopen", lambda *a, **k: _RespostaFalsa())
    with pytest.raises(coleta.EntregaInacessivel, match="anunciados"):
        coleta._baixar("http://127.0.0.1/x.bin", tmp_path / "a.bin")
    assert not (tmp_path / "a.bin").exists(), "arquivo parcial deveria ser removido"


def test_baixar_recusa_enviado_acima_do_teto_e_remove_parcial(tmp_path, httpserver, monkeypatch):
    from entrega.avaliador import coleta

    monkeypatch.setattr(coleta, "LIMITE_DOWNLOAD_BYTES", 1024)
    httpserver.expect_request("/x.bin").respond_with_data(b"x" * 5000)
    with pytest.raises(coleta.EntregaInacessivel, match="2 GiB"):
        coleta._baixar(httpserver.url_for("/x.bin"), tmp_path / "parcial.bin")
    assert not (tmp_path / "parcial.bin").exists(), "arquivo parcial deveria ser removido"


def test_baixar_prazo_total(tmp_path, httpserver, monkeypatch):
    from entrega.avaliador import coleta

    monkeypatch.setattr(coleta, "PRAZO_DOWNLOAD_S", 0)
    httpserver.expect_request("/lento.bin").respond_with_data(b"x" * 5000)
    with pytest.raises(coleta.EntregaInacessivel, match="prazo total"):
        coleta._baixar(httpserver.url_for("/lento.bin"), tmp_path / "lento.bin")
    assert not (tmp_path / "lento.bin").exists()


def test_baixar_inatividade(tmp_path, monkeypatch):
    from entrega.avaliador import coleta

    class _Parada(_RespostaFalsa):
        headers: dict = {}

        def read(self, n):
            raise TimeoutError("timed out")

    monkeypatch.setattr(coleta.urllib.request, "urlopen", lambda *a, **k: _Parada())
    with pytest.raises(coleta.EntregaInacessivel, match="sem receber dados"):
        coleta._baixar("http://127.0.0.1/parado.bin", tmp_path / "parado.bin")
    assert not (tmp_path / "parado.bin").exists()


def test_baixar_ok_pequeno(tmp_path, httpserver):
    from entrega.avaliador import coleta

    httpserver.expect_request("/ok.bin").respond_with_data(b"conteudo")
    arq = coleta._baixar(httpserver.url_for("/ok.bin"), tmp_path / "ok.bin")
    assert arq.read_bytes() == b"conteudo"


# ------------------------------------------------- 4) Docker (só com -m docker)
@pytest.mark.docker
def test_avaliar_modo_docker_isolado(tmp_path, host_pronto):
    from entrega.avaliador.avaliar import Config, avaliar_item, docker_disponivel
    from entrega.avaliador.coleta import Entrega
    erro = docker_disponivel()
    if erro:
        pytest.skip(f"Docker indisponível neste PC: {erro}")
    ent = _entrega(tmp_path / "ana", main="print('ok docker')\n")
    reg = avaliar_item(Entrega("Ana", str(ent)), "ana",
                       Config(saida=tmp_path / "saida", timeout=120, docker=True, memoria="1g"))
    assert reg.isolamento == "docker"
    assert reg.status == "ok", f"{reg.status}: {reg.stderr[-400:]}"
