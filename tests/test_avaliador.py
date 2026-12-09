# -*- coding: utf-8 -*-
"""QA do avaliador do professor (entrega/avaliador/ — dono: Claude Code).

Cobre, com entregas falsas LOCAIS:
- avaliar.py/coleta.py: um caso para cada status oficial (ok, erro_dependencia,
  base_inacessivel, entrega_inacessivel, timeout, erro_execucao);
- lista em .txt e .csv; pasta de zips; zip slip na coleta vira entrega_inacessivel;
- relatorio.csv: UTF-8 COM BOM + separador ';' + vírgula decimal (para abrir direto no Excel em pt-BR);
- relatório HTML: não vaza variáveis de ambiente nem caminhos do professor e
  cada entrega aparece;
- modo --docker marcado @pytest.mark.docker.

Roda contra o executor REAL do núcleo (entrega/executor.py, medido ORIGEM=nucleo
em 2026-12-08). Se falhar por mudança de outro agente, o teste falha de propósito:
registramos arquivo:linha em notas/opencode.md em vez de contornar.

Roda com venv efêmero (nada instala no Python global):
  python -m uv run --no-project --with-editable . --with pytest --with pytest-httpserver --with uv \
      python -m pytest tests/test_avaliador.py -q
(o --with uv coloca o binário uv no PATH do venv; no PC do professor o uv já está no PATH)
"""
import csv
import io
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


def _avaliar_lista(tmp_path: Path, entregas: dict, timeout: float = 8, **cfg_kw):
    from entrega.avaliador.avaliar import Config, avaliar_lista
    lista = tmp_path / "lista.txt"
    lista.write_text("".join(f"{nome}; {pasta}\n" for nome, pasta in entregas.items()), encoding="utf-8")
    cfg = Config(saida=tmp_path / "saida", timeout=timeout, **cfg_kw)
    return avaliar_lista(lista, cfg, progresso=lambda *a: None)


def _zip_entrega(caminho: Path, membros: dict) -> Path:
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in membros.items():
            z.writestr(nome, conteudo)
    return caminho


# ------------------------------------------------- 1) um caso por status oficial
def test_status_ok(tmp_path, host_pronto):
    ent = _entrega(tmp_path / "ana", main="print('ola do aluno')\n")
    reg = _avaliar_lista(tmp_path, {"Ana": ent})[0]
    assert reg.status == "ok", f"esperava ok, veio {reg.status}: {reg.stderr[-400:]}"
    assert "ola do aluno" in reg.stdout
    assert reg.aluno == "Ana" and reg.matricula == "1"


def test_status_erro_execucao(tmp_path, host_pronto):
    ent = _entrega(tmp_path / "bruno", main="1/0\n")
    reg = _avaliar_lista(tmp_path, {"Bruno": ent})[0]
    assert reg.status == "erro_execucao", f"{reg.status}: {reg.mensagem}"
    assert "ZeroDivisionError" in (reg.stderr + reg.mensagem)


def test_status_erro_dependencia(tmp_path, host_pronto):
    # import faltando -> refinar_status converte erro_execucao em erro_dependencia
    ent = _entrega(tmp_path / "carla", main="import modulo_inexistente_xyz123\n")
    reg = _avaliar_lista(tmp_path, {"Carla": ent})[0]
    assert reg.status == "erro_dependencia", f"{reg.status}: {reg.mensagem}"
    assert "modulo_inexistente_xyz123" in reg.mensagem


def test_status_base_inacessivel(tmp_path, host_pronto):
    ent = _entrega(tmp_path / "diego", main="print('x')\n",
                   fontes=[{"caminho": "dados/faltando.csv"}])
    reg = _avaliar_lista(tmp_path, {"Diego": ent})[0]
    assert reg.status == "base_inacessivel", f"{reg.status}: {reg.mensagem}"


def test_status_timeout(tmp_path, host_pronto):
    ent = _entrega(tmp_path / "elisa", main="import time; time.sleep(120)\n")
    t0 = time.monotonic()
    reg = _avaliar_lista(tmp_path, {"Elisa": ent}, timeout=6)[0]
    total = time.monotonic() - t0
    assert reg.status == "timeout", f"{reg.status}: {reg.mensagem}"
    assert total < 60, f"timeout demorou {total:.1f}s para matar"


def test_status_entrega_inacessivel(tmp_path, host_pronto):
    from entrega.avaliador.avaliar import Config, avaliar_item
    from entrega.avaliador.coleta import ItemLista
    cfg = Config(saida=tmp_path / "saida", timeout=8)
    reg = avaliar_item(ItemLista("Fantasma", str(tmp_path / "nao_existe.zip")), "fantasma", cfg)
    assert reg.status == "entrega_inacessivel", f"{reg.status}: {reg.mensagem}"


# ------------------------------------------------- 1b) lista txt/csv, pasta de zips, zip slip
def test_ler_lista_txt(tmp_path):
    from entrega.avaliador.coleta import ler_lista
    arq = tmp_path / "lista.txt"
    arq.write_text("# comentario\nAna; C:\\entregas\\ana\nhttps://github.com/u/r\n", encoding="utf-8")
    itens = ler_lista(arq)
    assert [i.ident for i in itens] == ["Ana", "u/r"]
    assert itens[0].origem == "C:\\entregas\\ana"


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
def test_ler_lista_ident_github_sem_ref(tmp_path, sufixo, ident):
    from entrega.avaliador.coleta import ItemLista, ler_lista

    origem = f"https://github.com/LuKeTempestt/entrega-facil{sufixo}"
    lista = tmp_path / "lista.txt"
    lista.write_text(f"{origem}\n", encoding="utf-8")

    assert ler_lista(lista) == [ItemLista(ident, origem)]


def test_anonimizar_preserva_ident_github_e_oculta_pasta_local(tmp_path):
    from entrega.avaliador.avaliar import Config, Registro
    from entrega.avaliador.coleta import ler_lista
    from entrega.avaliador.privacidade import anonimizar

    origem = "https://github.com/LuKeTempestt/entrega-facil/tree/v0.1.0/exemplos/ai-social-media"
    lista = tmp_path / "lista.txt"
    lista.write_text(f"{origem}\n", encoding="utf-8")
    (item,) = ler_lista(lista)
    cfg = Config(saida=tmp_path / "relatorio")
    codigo = cfg.saida / "_trabalho" / "exemplo" / "codigo"
    registro = Registro(ident=item.ident, origem=item.origem, slug="exemplo", stdout=str(codigo))
    (limpo,) = anonimizar([registro], cfg)

    assert limpo.ident == "LuKeTempestt/entrega-facil/exemplos/ai-social-media"
    assert limpo.origem == origem
    assert limpo.stdout == "<entrega>"


def test_ler_lista_csv_com_cabecalho(tmp_path):
    from entrega.avaliador.coleta import ler_lista
    arq = tmp_path / "turma.csv"
    arq.write_text("aluno;link\nAna;C:\\entregas\\ana\nBruno;https://github.com/b/r2\n", encoding="utf-8")
    itens = ler_lista(arq)
    assert [i.ident for i in itens] == ["Ana", "Bruno"]
    assert itens[1].origem == "https://github.com/b/r2"


def test_ler_lista_pasta_de_zips_e_subpastas(tmp_path):
    from entrega.avaliador.coleta import ler_lista
    pasta = tmp_path / "zips"
    pasta.mkdir()
    for nome in ("ana", "bruno"):
        _zip_entrega(pasta / f"{nome}.zip", {"entrega.yaml": "atividade: x\n"})
    (pasta / "subpasta").mkdir()
    itens = ler_lista(pasta)
    assert sorted(i.ident for i in itens) == ["ana", "bruno", "subpasta"]


def test_obter_de_zip_local_acha_raiz_do_manifesto(tmp_path):
    from entrega.avaliador.coleta import ItemLista, obter
    z = _zip_entrega(tmp_path / "fabio.zip", {
        "pasta-mae/entrega.yaml": "atividade: x\n",
        "pasta-mae/main.py": "print(1)\n",
    })
    raiz = obter(ItemLista("Fabio", str(z)), tmp_path / "dest")
    assert (raiz / "entrega.yaml").is_file()
    assert (raiz / "main.py").is_file()


def test_zip_slip_na_coleta_bloqueado(tmp_path):
    from entrega.avaliador.coleta import EntregaInacessivel, ItemLista, obter
    z = _zip_entrega(tmp_path / "mal.zip", {"../fora.txt": b"pwned", "entrega.yaml": "atividade: x\n"})
    with pytest.raises(EntregaInacessivel):
        obter(ItemLista("Mal", str(z)), tmp_path / "dest2")
    assert not (tmp_path / "fora.txt").exists(), "zip slip: fora.txt escapou"


def test_zip_slip_vira_status_entrega_inacessivel(tmp_path, host_pronto):
    from entrega.avaliador.avaliar import Config, avaliar_item
    from entrega.avaliador.coleta import ItemLista
    z = _zip_entrega(tmp_path / "mal2.zip", {"../../fora2.txt": b"pwned", "entrega.yaml": "atividade: x\n"})
    reg = avaliar_item(ItemLista("Mal", str(z)), "mal", Config(saida=tmp_path / "saida", timeout=8))
    assert reg.status == "entrega_inacessivel", f"{reg.status}: {reg.mensagem}"
    assert not (tmp_path / "fora2.txt").exists()


# ------------------------------------------------- 1c) CLI gera os dois relatórios
def test_cli_avaliar_gera_html_e_csv(tmp_path, host_pronto):
    from entrega.avaliador import cli
    ent = _entrega(tmp_path / "ana", main="print('ok')\n")
    lista = tmp_path / "lista.txt"
    lista.write_text(f"{ent}\n", encoding="utf-8")
    saida = tmp_path / "relatorio_entregas"
    rc = cli.main([str(lista), "-o", str(saida), "--timeout", "20"])
    assert rc == 0
    assert (saida / "relatorio.html").is_file()
    assert (saida / "relatorio.csv").is_file()


# ------------------------------------------------- 2) relatorio.csv: UTF-8 COM BOM + ';'
def _registro(ident, slug, status="ok", origem="lista.txt", **kw):
    from entrega.avaliador.avaliar import Registro
    return Registro(ident=ident, origem=origem, slug=slug, status=status, **kw)


def test_relatorio_csv_utf8_com_bom_ponto_e_virgula(tmp_path):
    from entrega.avaliador.avaliar import Config  # noqa: F401 (só para cfg do html)
    from entrega.avaliador.relatorio import escrever_csv
    regs = [
        _registro("ana", "ana", status="ok", aluno="Ana", matricula="1", duracao_s=1.5, preparo_s=0.25),
        _registro("bruno", "bruno", status="erro_execucao", mensagem="ZeroDivisionError", duracao_s=0.0),
    ]
    arq = escrever_csv(regs, tmp_path / "relatorio.csv")
    bruto = arq.read_bytes()
    assert bruto.startswith(b"\xef\xbb\xbf"), "relatorio.csv deve ser UTF-8 COM BOM (para abrir direto no Excel em pt-BR)"
    texto = bruto.decode("utf-8-sig")
    primeira = texto.splitlines()[0]
    assert primeira.count(";") >= 10, f"separador deve ser ';': {primeira[:120]}"
    linhas = list(csv.reader(io.StringIO(texto), delimiter=";"))
    assert linhas[0][0] == "aluno" and linhas[0][4] == "status"
    assert linhas[1][6] == "1,50", f"vírgula decimal esperada em tempo_execucao_s: {linhas[1][6]!r}"
    assert linhas[2][4] == "erro de execução", f"status em pt-BR: {linhas[2][4]!r}"


# ------------------------------------------------- 3) relatório HTML
def test_relatorio_html_cada_entrega_aparece(tmp_path):
    from entrega.avaliador.avaliar import Config
    from entrega.avaliador.relatorio import gerar_html
    regs = [
        _registro("ana", "ana", status="ok", aluno="Ana"),
        _registro("bruno", "bruno", status="timeout", aluno="Bruno"),
        _registro("carla", "carla", status="erro_execucao", aluno="Carla"),
    ]
    html = gerar_html(regs, Config(saida=tmp_path), tmp_path / "relatorio.html")
    texto = html.read_text(encoding="utf-8")
    for r in regs:
        assert f'id="e-{r.slug}"' in texto, f"entrega {r.slug} não apareceu no HTML"
        assert r.aluno in texto, f"nome {r.aluno} não apareceu no HTML"


def test_relatorio_html_nao_vaza_caminhos_do_professor(tmp_path):
    from entrega.avaliador.avaliar import Config
    from entrega.avaliador.relatorio import gerar_html
    # origem local guarda caminho absoluto da máquina do professor
    # (ex.: C:/Users/<usuario>/AppData/Local/Temp/...): não pode vazar no HTML
    origem = str(tmp_path / "entregas" / "ana")
    regs = [_registro("ana", "ana", origem=origem, aluno="Ana")]
    html = gerar_html(regs, Config(saida=tmp_path), tmp_path / "relatorio.html")
    texto = html.read_text(encoding="utf-8")
    assert "C:\\Users" not in texto and "C:/Users" not in texto, (
        "caminho absoluto do professor vazou no HTML (ver _detalhe/Origem em relatorio.py)"
    )
    assert str(tmp_path) not in texto, "caminho absoluto do professor vazou no HTML"


def test_relatorio_html_nao_vaza_variaveis_de_ambiente(tmp_path, monkeypatch):
    from entrega.avaliador.avaliar import Config
    from entrega.avaliador.relatorio import gerar_html
    monkeypatch.setenv("SEGREDO_PROFESSOR_QA", "senha-12345")
    regs = [_registro("ana", "ana", aluno="Ana", stdout="ok", stderr="")]
    html = gerar_html(regs, Config(saida=tmp_path), tmp_path / "relatorio.html")
    assert "senha-12345" not in html.read_text(encoding="utf-8"), "env do professor vazou no HTML"


# ------------------------------------------------- 5) 0.1.2: falha na coleta não derruba o lote
def test_coleta_com_erro_generico_vira_status_e_lote_continua(tmp_path, monkeypatch):
    import ssl

    from entrega.avaliador import avaliar

    original = avaliar.obter
    chamadas = []

    def obter_falho(item, destino):
        chamadas.append(item.ident)
        if item.ident == "Bruno":
            # SSLError genérico (ex.: gdown com pasta privada do Drive) não é EntregaInacessivel
            raise ssl.SSLError("certificate verify failed: pasta privada do Drive")
        return original(item, destino)

    monkeypatch.setattr(avaliar, "obter", obter_falho)
    lista = tmp_path / "lista.txt"
    lista.write_text(
        "".join(f"{n}; {tmp_path / ('nao-existe-' + n)}\n" for n in ("Ana", "Bruno", "Carla")),
        encoding="utf-8",
    )
    regs = avaliar.avaliar_lista(
        lista, avaliar.Config(saida=tmp_path / "saida"), progresso=lambda *a: None
    )
    assert chamadas == ["Ana", "Bruno", "Carla"], "o lote parou depois da falha genérica"
    assert [r.status for r in regs] == ["entrega_inacessivel"] * 3
    bruno = regs[1]
    assert "SSLError" in bruno.mensagem, bruno.mensagem
    assert "certificado" in bruno.mensagem, "mensagem deveria orientar falha de certificado"
    assert "Traceback" in bruno.stderr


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
    from entrega.avaliador.coleta import ItemLista
    erro = docker_disponivel()
    if erro:
        pytest.skip(f"Docker indisponível neste PC: {erro}")
    ent = _entrega(tmp_path / "ana", main="print('ok docker')\n")
    reg = avaliar_item(ItemLista("Ana", str(ent)), "ana",
                       Config(saida=tmp_path / "saida", timeout=120, docker=True, memoria="1g"))
    assert reg.isolamento == "docker"
    assert reg.status == "ok", f"{reg.status}: {reg.stderr[-400:]}"
