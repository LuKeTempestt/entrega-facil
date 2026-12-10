"""0.1.3: entrega SEM entrega.yaml roda quando for óbvio (entrega/avaliador/avaliar.py — dono: Claude Code).

Óbvio = exatamente 1 .py/.ipynb na raiz, sem pyproject.toml/environment.yml e sem
importar o pacote entrega. O manifesto mínimo vai só para a cópia temporária;
o relatório marca "sem entrega.yaml" num campo próprio, no detalhe do HTML.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest
import yaml

from entrega.avaliador.avaliar import PYTHON_SEM_MANIFESTO, Config, avaliar_item
from entrega.avaliador.coleta import Entrega

MSG = "Entrega sem entrega.yaml: o aluno não usou entrega empacotar. Peça que rode entrega init e envie de novo."
CSV = "id,nome\n1,Ana\n2,Bruno\n"


@pytest.fixture
def host_pronto():
    from entrega.avaliador import executor

    executor.preparar_host()


def _zip(caminho: Path, membros: dict[str, str]) -> Path:
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in membros.items():
            z.writestr(nome, conteudo)
    return caminho


def _avaliar(tmp_path: Path, origem: Path, ident: str = "Ana"):
    return avaliar_item(Entrega(ident, str(origem)), ident.lower(), Config(saida=tmp_path / "saida", timeout=120))


def _celula(fonte: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": fonte}


# ------------------------------------------------------------ (1) o zip "esquecido" roda e é marcado
def test_zip_esquecido_roda_ok_com_a_marca_no_html(tmp_path, host_pronto):
    from entrega.avaliador.relatorio import gerar_html

    z = _zip(tmp_path / "ana.zip", {
        # pasta-mãe única, como o "Comprimir" do Windows faz
        "trabalho/main.py": "import csv\nprint('linhas', len(list(csv.reader(open('dados.csv')))))\n",
        "trabalho/requirements.txt": "",
        "trabalho/dados.csv": CSV,
        "__MACOSX/trabalho/._main.py": "lixo",
    })
    reg = _avaliar(tmp_path, z)
    assert reg.status == "ok", f"{reg.status}: {reg.mensagem}\n{reg.stderr[-800:]}"
    assert "linhas 3" in reg.stdout  # rodou na pasta que já tem os dados do zip
    assert reg.sem_manifesto == (
        f"sem entrega.yaml: entrada main.py, Python {PYTHON_SEM_MANIFESTO}, requirements.txt"
    )
    cfg = Config(saida=tmp_path / "saida")
    html = gerar_html(reg, cfg, cfg.saida / "relatorio.html").read_text(encoding="utf-8")
    assert "<dt>Manifesto</dt><dd>sem entrega.yaml: entrada main.py" in html
    assert "rodou sem" not in html and "instalado" not in html  # texto factual
    assert f"Python {PYTHON_SEM_MANIFESTO}" in html


# ------------------------------------------------------------ (2)(3)(4) não óbvio -> mensagem clara
@pytest.mark.parametrize(("membros", "motivo"), [
    ({"a.py": "print(1)\n", "b.py": "print(2)\n", "c.ipynb": "{}"},
     "Motivo: 3 arquivos .py/.ipynb na raiz (a.py, b.py, c.ipynb)."),
    ({"main.py": "print(1)\n", "pyproject.toml": "[project]\nname='x'\n"}, "Motivo: tem pyproject.toml."),
    ({"main.py": "print(1)\n", "environment.yml": "name: x\n"}, "Motivo: tem environment.yml."),
    ({"main.py": "from entrega import dados\ndf = dados.carregar('estudantes')\n"},
     "Motivo: o código importa o pacote entrega (main.py), que exige o entrega.yaml."),
    ({"main.py": "import util\n", "util/__init__.py": "from entrega.dados import caminho\n"},
     "Motivo: o código importa o pacote entrega (util/__init__.py), que exige o entrega.yaml."),
    # import com alias
    ({"main.py": "import entrega.dados as d\ndf = d.carregar('x')\n"},
     "Motivo: o código importa o pacote entrega (main.py), que exige o entrega.yaml."),
    ({"main.py": "if True:\n    from entrega import dados as base\n"},
     "Motivo: o código importa o pacote entrega (main.py), que exige o entrega.yaml."),
    # mesma regra de extensão (maiúsculas) na seleção e na varredura
    ({"MAIN.PY": "import util\n", "util/X.PY": "import entrega\n"},
     "Motivo: o código importa o pacote entrega (util/X.PY), que exige o entrega.yaml."),
    ({"Analise.IPYNB": json.dumps({"cells": [_celula("from entrega import dados")]})},
     "Motivo: o código importa o pacote entrega (Analise.IPYNB), que exige o entrega.yaml."),
    ({"leia-me.txt": "oi"}, "Motivo: nenhum arquivo .py ou .ipynb na raiz."),
])
def test_entrega_nao_obvia_cai_na_mensagem_clara(tmp_path, membros, motivo):
    reg = _avaliar(tmp_path, _zip(tmp_path / "x.zip", membros))
    assert reg.status == "entrega_inacessivel"
    assert reg.mensagem == f"{MSG} {motivo}"
    assert reg.sem_manifesto == ""
    assert "Errno" not in reg.mensagem


def test_ocultos_e_pycache_nao_contam_como_entrada(tmp_path, monkeypatch):
    from entrega.avaliador import avaliar

    pasta = tmp_path / "ent"
    (pasta / "__pycache__").mkdir(parents=True)
    (pasta / "main.py").write_text("print(1)\n", encoding="utf-8")
    (pasta / ".rascunho.py").write_text("print(2)\n", encoding="utf-8")
    (pasta / "__pycache__" / "x.py").write_text("dados.carregar('a')\n", encoding="utf-8")
    assert avaliar.preparar_sem_manifesto(pasta).startswith("sem entrega.yaml: entrada main.py")


@pytest.mark.parametrize("membros", [
    # comentário, string e nome parecido citam a API, mas o código não importa o pacote
    {"main.py": "# antes eu usava dados.carregar('x')\nimport entregas_antigas_nao_existe as e  # noqa\n"
                "txt = 'from entrega import dados'\nprint(1)\n"},
    # célula Markdown e saída de notebook não contam: só células de código
    {"analise.ipynb": json.dumps({"cells": [
        {"cell_type": "markdown", "metadata": {}, "source": "import entrega\nfrom entrega import dados"},
        {**_celula("print(1)"), "outputs": [{"output_type": "stream", "name": "stdout",
                                             "text": "from entrega import dados\n"}]},
    ]})},
])
def test_mencao_sem_import_nao_bloqueia(tmp_path, membros):
    from entrega.avaliador import avaliar

    pasta = tmp_path / "e"
    pasta.mkdir()
    for nome, conteudo in membros.items():
        (pasta / nome).write_text(conteudo, encoding="utf-8")
    assert avaliar.preparar_sem_manifesto(pasta).startswith("sem entrega.yaml: entrada ")


def test_comentario_citando_dados_carregar_roda_de_verdade(tmp_path, host_pronto):
    pasta = tmp_path / "fabi"
    pasta.mkdir()
    (pasta / "main.py").write_text("# troquei dados.carregar('x') por open\nprint('rodou')\n", encoding="utf-8")
    reg = _avaliar(tmp_path, pasta, "Fabi")
    assert reg.status == "ok", f"{reg.status}: {reg.mensagem}\n{reg.stderr[-800:]}"
    assert "rodou" in reg.stdout


# ------------------------------------------------------------ triagem nunca vira traceback
def test_arquivo_ilegivel_vira_diagnostico(tmp_path, monkeypatch, host_pronto):
    """Erro de leitura na triagem (aqui PermissionError) vira mensagem da entrega, sem traceback."""
    import builtins

    from entrega.avaliador import avaliar

    ruim = tmp_path / "ruim"
    (ruim / "util").mkdir(parents=True)
    (ruim / "main.py").write_text("print(1)\n", encoding="utf-8")
    (ruim / "util" / "segredo.py").write_text("x = 1\n", encoding="utf-8")
    abrir = builtins.open

    def open_falso(arquivo, *a, **k):
        modo = a[0] if a else k.get("mode", "r")
        # Só a leitura da cópia de trabalho falha (a cópia em si, feita pela coleta, passa).
        if Path(arquivo).name == "segredo.py" and "_trabalho" in Path(arquivo).parts and modo.startswith("r"):
            raise PermissionError(13, "Permissão negada", str(arquivo))
        return abrir(arquivo, *a, **k)

    monkeypatch.setattr(builtins, "open", open_falso)
    from entrega.avaliador.coleta import entrega_unica

    reg = avaliar.avaliar_entrega(entrega_unica(str(ruim)), Config(saida=tmp_path / "saida", timeout=120),
                                  progresso=lambda *a: None)
    assert reg.status == "entrega_inacessivel", reg.mensagem
    assert reg.mensagem.startswith(f"{MSG} Motivo: não consegui ler a entrega (PermissionError:")


def test_falha_ao_listar_a_pasta_vira_diagnostico(tmp_path, monkeypatch):
    from entrega.avaliador import avaliar

    pasta = tmp_path / "e"
    pasta.mkdir()
    (pasta / "main.py").write_text("print(1)\n", encoding="utf-8")

    def rglob_falho(self, padrao):
        raise OSError(5, "Erro de E/S")

    monkeypatch.setattr(Path, "rglob", rglob_falho)
    with pytest.raises(avaliar.SemManifesto, match=r"Motivo: não consegui ler a entrega \(OSError: "):
        avaliar.preparar_sem_manifesto(pasta)
    assert not (pasta / "entrega.yaml").exists()


def test_arquivo_acima_do_limite_de_leitura(tmp_path, monkeypatch):
    from entrega.avaliador import avaliar

    monkeypatch.setitem(avaliar._LIMITE_LEITURA, ".py", 1024 * 1024)
    pasta = tmp_path / "e"
    (pasta / "util").mkdir(parents=True)
    (pasta / "main.py").write_text("print(1)\n", encoding="utf-8")
    (pasta / "util" / "grande.py").write_bytes(b"#" * (1024 * 1024 + 1))
    with pytest.raises(avaliar.SemManifesto, match=r"Motivo: grande\.py passa de 1 MB\."):
        avaliar.preparar_sem_manifesto(pasta)


# ------------------------------------------------------------ (5) sem requirements.txt roda
def test_sem_requirements_roda_e_nao_mexe_na_pasta_original(tmp_path, host_pronto):
    pasta = tmp_path / "bruno"
    pasta.mkdir()
    (pasta / "analise.py").write_text("print('sem requirements')\n", encoding="utf-8")
    antes = sorted(p.name for p in pasta.iterdir())
    reg = _avaliar(tmp_path, pasta, "Bruno")
    assert reg.status == "ok", f"{reg.status}: {reg.mensagem}\n{reg.stderr[-800:]}"
    assert "sem requirements" in reg.stdout
    assert reg.sem_manifesto.endswith("sem requirements.txt")
    assert sorted(p.name for p in pasta.iterdir()) == antes  # manifesto só na cópia temporária


# ------------------------------------------------------------ (6) .ipynb único roda
def test_notebook_unico_roda(tmp_path, host_pronto):
    nb = {"nbformat": 4, "nbformat_minor": 5, "metadata": {},
          "cells": [_celula("total = sum(range(5))\nprint('total', total)")]}
    z = _zip(tmp_path / "carla.zip", {"analise.ipynb": json.dumps(nb), "dados.csv": CSV})
    reg = _avaliar(tmp_path, z, "Carla")
    assert reg.status == "ok", f"{reg.status}: {reg.mensagem}\n{reg.stderr[-800:]}"
    assert "total 10" in reg.stdout
    assert "entrada analise.ipynb" in reg.sem_manifesto


# ------------------------------------------------------------ (7) COM entrega.yaml: igual à 0.1.2
def test_com_manifesto_nada_muda(tmp_path, host_pronto):
    pasta = tmp_path / "dani"
    pasta.mkdir()
    man = {"aluno": {"nome": "Dani", "matricula": "7"}, "atividade": "A", "python": "3.11",
           "entrada": "main.py", "dependencias": "requirements.txt", "dados": [], "saidas": []}
    (pasta / "entrega.yaml").write_text(yaml.safe_dump(man), encoding="utf-8")
    (pasta / "main.py").write_text("print('com manifesto')\n", encoding="utf-8")
    (pasta / "extra.py").write_text("X = 1\n", encoding="utf-8")  # 2 .py: com manifesto não importa
    (pasta / "requirements.txt").write_text("", encoding="utf-8")
    reg = _avaliar(tmp_path, pasta, "dani")
    assert reg.status == "ok", f"{reg.status}: {reg.mensagem}\n{reg.stderr[-800:]}"
    assert reg.sem_manifesto == ""
    assert (reg.aluno, reg.matricula) == ("Dani", "7")
    copia = tmp_path / "saida" / "_trabalho" / "dani" / "codigo" / "entrega.yaml"
    assert yaml.safe_load(copia.read_text(encoding="utf-8")) == man


# ------------------------------------------------------------ revisão do Codex (notas/codex.md, 0.1.3)
@pytest.mark.parametrize("nome", ["análise final.py", "-entrada.py", "ação.ipynb", "a'b #c.py", "x\"y.py"])
def test_nome_da_entrada_volta_igual_no_manifesto(tmp_path, nome):
    """Espaço, acento, hífen inicial e aspas: yaml.safe_dump com dicionário, sem interpolar."""
    from entrega import manifesto
    from entrega.avaliador import avaliar

    if '"' in nome and __import__("os").name == "nt":
        pytest.skip("o Windows não aceita aspas duplas em nome de arquivo")
    pasta = tmp_path / "e"
    pasta.mkdir()
    (pasta / nome).write_text("print(1)\n" if nome.endswith(".py") else "{}", encoding="utf-8")
    assert avaliar.preparar_sem_manifesto(pasta) == (
        f"sem entrega.yaml: entrada {nome}, Python 3.11, sem requirements.txt"
    )
    lido = manifesto.ler(pasta / "entrega.yaml")
    assert (lido.entrada, lido.python, lido.dependencias, lido.dados) == (nome, "3.11", "requirements.txt", ())
    assert (lido.aluno.nome, lido.aluno.matricula) == ("", "")  # nada inferido do aluno
    assert (pasta / "requirements.txt").read_bytes() == b""


def test_hifen_espaco_e_acento_rodam_de_verdade(tmp_path, host_pronto):
    """`-análise final.py` chega ao Python como caminho, não como opção."""
    pasta = tmp_path / "eva"
    pasta.mkdir()
    (pasta / "-análise final.py").write_text("print('rodou o hífen')\n", encoding="utf-8")
    reg = _avaliar(tmp_path, pasta, "Eva")
    assert reg.status == "ok", f"{reg.status}: {reg.mensagem}\n{reg.stderr[-800:]}"
    assert "rodou o hífen" in reg.stdout
    assert reg.aluno == ""  # o relatório mostra o nome do .zip/pasta


def test_nome_com_espaco_na_ponta_pede_para_renomear(tmp_path):
    from entrega.avaliador import avaliar

    pasta = tmp_path / "e"
    pasta.mkdir()
    (pasta / " main.py").write_text("print(1)\n", encoding="utf-8")
    with pytest.raises(avaliar.SemManifesto, match="peça para renomear o arquivo"):
        avaliar.preparar_sem_manifesto(pasta)
    assert not (pasta / "entrega.yaml").exists()


def test_requirements_que_e_pasta_cai_na_mensagem(tmp_path):
    reg = _avaliar(tmp_path, _zip(tmp_path / "x.zip", {"main.py": "print(1)\n", "requirements.txt/leia.txt": "x"}))
    assert reg.status == "entrega_inacessivel"
    assert reg.mensagem == f"{MSG} Motivo: requirements.txt não é um arquivo comum."


def test_requirements_existente_fica_intacto(tmp_path):
    from entrega.avaliador import avaliar

    pasta = tmp_path / "e"
    pasta.mkdir()
    (pasta / "main.py").write_text("print(1)\n", encoding="utf-8")
    (pasta / "requirements.txt").write_bytes(b"pandas\r\n")
    assert avaliar.preparar_sem_manifesto(pasta).endswith("Python 3.11, requirements.txt")
    assert (pasta / "requirements.txt").read_bytes() == b"pandas\r\n"


def test_criacao_exclusiva_nao_sobrescreve(tmp_path):
    from entrega.avaliador import avaliar

    alvo = tmp_path / "entrega.yaml"
    alvo.write_text("do aluno", encoding="utf-8")
    with pytest.raises(FileExistsError):
        avaliar._criar_exclusivo(alvo, "sintético")
    assert alvo.read_text(encoding="utf-8") == "do aluno"


def test_symlink_nao_conta_como_entrada(tmp_path):
    from entrega.avaliador import avaliar

    fora = tmp_path / "fora.py"
    fora.write_text("print('fora')\n", encoding="utf-8")
    pasta = tmp_path / "e"
    pasta.mkdir()
    try:
        (pasta / "main.py").symlink_to(fora)
    except OSError:
        pytest.skip("não verifiquei: sem permissão para criar symlink nesta máquina")
    with pytest.raises(avaliar.SemManifesto, match="nenhum arquivo .py ou .ipynb na raiz"):
        avaliar.preparar_sem_manifesto(pasta)


def test_manifesto_sintetico_nao_vira_titulo_do_relatorio(tmp_path, host_pronto):
    """O título vem da atividade do entrega.yaml DESTA entrega; o sintético não tem atividade."""
    reg = _avaliar(tmp_path, _zip(tmp_path / "x.zip", {"main.py": "print(1)\n"}))
    assert reg.status == "ok" and reg.sem_manifesto, f"{reg.status}: {reg.mensagem}"
    assert reg.atividade == ""  # cai em "Relatório da entrega"
    real = _zip(tmp_path / "y.zip", {"entrega.yaml": "atividade: Atividade 3\n", "main.py": "print(1)\n"})
    assert _avaliar(tmp_path, real, "Bia").atividade == "Atividade 3"


# ------------------------------------------------------------ m39c (I): entrega.yml não é lido pelo núcleo
YML = "aluno:\n  nome: Ana\n  matricula: '1'\natividade: A1\npython: '3.11'\nentrada: main.py\n"


def test_entrega_yml_cai_no_modo_sem_manifesto_e_pede_renomear(tmp_path, host_pronto):
    """Antes: avaliar.py aceitava .yml, pulava este modo e o núcleo quebrava com Errno 2."""
    reg = _avaliar(tmp_path, _zip(tmp_path / "ana.zip", {"entrega.yml": YML, "main.py": "print('rodou')\n"}))
    assert reg.status == "ok", f"{reg.status}: {reg.mensagem}\n{reg.stderr[-800:]}"
    assert "Errno" not in reg.mensagem + reg.stderr
    assert reg.sem_manifesto.startswith("sem entrega.yaml: entrada main.py")
    assert reg.sem_manifesto.endswith("Há um entrega.yml: renomeie para entrega.yaml.")


def test_entrega_yml_nao_obvia_explica_o_motivo_e_pede_renomear(tmp_path):
    reg = _avaliar(tmp_path, _zip(tmp_path / "x.zip", {"entrega.yml": YML, "a.py": "1\n", "b.py": "2\n"}))
    assert reg.status == "entrega_inacessivel"
    assert reg.mensagem == (f"{MSG} Motivo: 2 arquivos .py/.ipynb na raiz (a.py, b.py)."
                            " Há um entrega.yml: renomeie para entrega.yaml.")
