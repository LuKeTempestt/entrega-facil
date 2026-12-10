"""0.2.0: `entrega avaliar` para UMA entrega (entrega/avaliador/cli.py — dono: Claude Code).

Contrato: ENTREGA é um .zip, uma pasta de aluno ou um link; o relatório vai para
relatorio_<nome>/ (ou _2, _3...) sem apagar o de outro aluno; caminho inexistente
é erro com saída 2 e sem relatório; o HTML abre no navegador, salvo --nao-abrir
ou ENTREGA_NAO_ABRIR=1.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from entrega.avaliador import cli


@pytest.fixture
def host_pronto():
    from entrega.avaliador import executor

    executor.preparar_host()


def _zip(caminho: Path, membros: dict[str, str]) -> Path:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in membros.items():
            z.writestr(nome, conteudo)
    return caminho


def _html(pasta: Path) -> str:
    return (pasta / "relatorio.html").read_text(encoding="utf-8")


def test_dois_alunos_seguidos_na_mesma_pasta_os_dois_relatorios_ficam(tmp_path, monkeypatch, capsys, host_pronto):
    monkeypatch.chdir(tmp_path)
    _zip(tmp_path / "ana_silva.zip", {"main.py": "print('sou a Ana')\n"})
    _zip(tmp_path / "bruno_lima.zip", {"main.py": "print('sou o Bruno')\n"})
    assert cli.main(["ana_silva.zip", "--timeout", "120"]) == 0
    saida_ana = capsys.readouterr().out.splitlines()
    assert cli.main(["bruno_lima.zip", "--timeout", "120"]) == 0
    assert "sou a Ana" in _html(tmp_path / "relatorio_ana_silva")
    assert "sou o Bruno" in _html(tmp_path / "relatorio_bruno_lima")
    assert not list(tmp_path.glob("relatorio_*/relatorio.csv"))  # sem CSV de turma
    # terminal no singular: "Avaliando ana_silva.zip (venv uv)", "ana_silva: ok (N,N s)", "Relatório: <html>"
    assert saida_ana[0] == "Avaliando ana_silva.zip (venv uv)"
    assert saida_ana[1].startswith("ana_silva: ok (") and saida_ana[1].endswith(" s)") and "," in saida_ana[1]
    assert saida_ana[2] == f"Relatório: {tmp_path / 'relatorio_ana_silva' / 'relatorio.html'}"


def test_dois_trabalho_zip_de_alunos_diferentes_nao_se_sobrescrevem(tmp_path, monkeypatch, host_pronto):
    monkeypatch.chdir(tmp_path)
    a = _zip(tmp_path / "ana" / "trabalho.zip", {"main.py": "print('trabalho da Ana')\n"})
    b = _zip(tmp_path / "bruno" / "trabalho.zip", {"main.py": "print('trabalho do Bruno')\n"})
    assert cli.main([str(a), "--timeout", "120"]) == 0
    assert cli.main([str(b), "--timeout", "120"]) == 0
    assert "trabalho da Ana" in _html(tmp_path / "relatorio_trabalho")
    assert "trabalho do Bruno" in _html(tmp_path / "relatorio_trabalho_2")


@pytest.mark.parametrize("entrega", ["nao_existe.zip", "pasta_que_nao_existe"])
def test_caminho_inexistente_sai_2_sem_relatorio(tmp_path, monkeypatch, capsys, entrega):
    monkeypatch.chdir(tmp_path)
    assert cli.main([entrega]) == 2
    assert f"Arquivo ou pasta não encontrado: {entrega}" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []  # nenhum relatorio_*


def test_docker_indisponivel_sai_2_sem_pasta_vazia(tmp_path, monkeypatch, capsys):
    from entrega.avaliador import avaliar

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(avaliar, "docker_disponivel", lambda: "daemon parado")
    _zip(tmp_path / "ana.zip", {"main.py": "print(1)\n"})
    assert cli.main(["ana.zip", "--docker"]) == 2
    assert "o Docker não está disponível: daemon parado" in capsys.readouterr().err
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ana.zip"]  # nenhum relatorio_ana vazio


def test_lista_txt_nao_e_mais_aceita(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "lista.txt").write_text("Ana; ana.zip\n", encoding="utf-8")
    assert cli.main(["lista.txt"]) == 2
    assert "lista.txt não é um .zip" in capsys.readouterr().err
    assert sorted(p.name for p in tmp_path.iterdir()) == ["lista.txt"]


def test_paralelo_saiu_do_comando(capsys):
    with pytest.raises(SystemExit) as saida:
        cli.main(["ana.zip", "--paralelo", "2"])
    assert saida.value.code == 2
    assert "--paralelo" in capsys.readouterr().err


def test_pasta_de_aluno_sem_manifesto_com_dados_e_resultados_e_uma_entrega(tmp_path, monkeypatch, host_pronto):
    """dados/ e resultados/ nunca viram entregas: a pasta inteira é a entrega do aluno."""
    monkeypatch.chdir(tmp_path)
    aluno = tmp_path / "carla_souza"
    (aluno / "dados").mkdir(parents=True)
    (aluno / "resultados").mkdir()
    (aluno / "dados" / "base.csv").write_text("id\n1\n2\n", encoding="utf-8")
    (aluno / "resultados" / "antigo.txt").write_text("x", encoding="utf-8")
    (aluno / "analise.py").write_text("print('linhas', len(open('dados/base.csv').read().split()))\n", encoding="utf-8")
    assert cli.main([str(aluno), "--timeout", "120"]) == 0
    html = _html(tmp_path / "relatorio_carla_souza")
    assert "linhas 3" in html
    assert "sem entrega.yaml: entrada analise.py" in html
    assert sorted(p.name for p in tmp_path.glob("relatorio_*")) == ["relatorio_carla_souza"]
    assert sorted(p.name for p in (tmp_path / "relatorio_carla_souza" / "_trabalho").iterdir()) == ["carla_souza"]


# ------------------------------------------------------------ --dados relativo à pasta do professor
def test_dados_relativo_resolve_na_pasta_do_professor(tmp_path, monkeypatch, host_pronto):
    """m39: antes, 'base.csv' era procurado dentro da entrega extraída e a base não aparecia."""
    import yaml

    monkeypatch.chdir(tmp_path)
    (tmp_path / "bases").mkdir()
    (tmp_path / "bases" / "base_prof.csv").write_text("id\n1\n2\n3\n4\n", encoding="utf-8")
    man = {"aluno": {"nome": "Ana", "matricula": "1"}, "atividade": "A1", "python": "3.11", "entrada": "main.py",
           "dependencias": "requirements.txt", "saidas": [],
           "dados": [{"nome": "estudantes", "fontes": [{"caminho": "dados/nao_veio.csv"}], "arquivo": "*"}]}
    _zip(tmp_path / "ana.zip", {
        "entrega.yaml": yaml.safe_dump(man),
        "requirements.txt": "",
        "main.py": "import os\nprint('linhas', len(open(os.environ['ENTREGA_DADOS_ESTUDANTES']).read().split()))\n",
    })
    assert cli.main(["ana.zip", "--timeout", "120", "--dados", "estudantes=bases/base_prof.csv"]) == 0
    html = _html(tmp_path / "relatorio_ana")
    assert "linhas 5" in html, html[-1500:]
    assert "bases trocadas: estudantes" in html


@pytest.fixture
def cfg_capturada(tmp_path, monkeypatch):
    """Avaliação falsa que só guarda a Config que o CLI montou."""
    from entrega.avaliador import avaliar

    vista = {}

    def avaliar_falso(item, cfg, progresso=print):
        vista["cfg"] = cfg
        cfg.saida.mkdir(parents=True, exist_ok=True)
        return avaliar.Registro(ident=item.ident, origem=item.origem, slug="ana", status="ok")

    monkeypatch.setattr(avaliar, "avaliar_entrega", avaliar_falso)
    monkeypatch.setattr(avaliar, "docker_disponivel", lambda: None)
    monkeypatch.chdir(tmp_path)
    _zip(tmp_path / "ana.zip", {"main.py": "print(1)\n"})
    return vista


def test_dados_url_fica_como_esta(cfg_capturada):
    url = "https://drive.google.com/file/d/abc/view?usp=sharing"
    assert cli.main(["ana.zip", "--dados", f"estudantes={url}"]) == 0
    assert cfg_capturada["cfg"].dados == {"estudantes": url}


def test_dados_local_vira_caminho_absoluto(tmp_path, cfg_capturada):
    assert cli.main(["ana.zip", "--dados", "estudantes=bases/x.csv"]) == 0
    assert cfg_capturada["cfg"].dados == {"estudantes": str((tmp_path / "bases" / "x.csv").resolve())}


def test_dados_local_no_docker_sai_2_com_mensagem_clara(tmp_path, cfg_capturada, capsys):
    """Medido em m39: o contêiner procurava /work/codigo/C:\\... e dava base_inacessivel."""
    assert cli.main(["ana.zip", "--docker", "--dados", "estudantes=base.csv"]) == 2
    assert "não funciona no --docker" in capsys.readouterr().err
    assert "cfg" not in cfg_capturada
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ana.zip"]


# ------------------------------------------------------------ abrir no navegador
@pytest.fixture
def navegador(tmp_path, monkeypatch):
    """Avaliação falsa (rápida) e navegador espiado: só o que o CLI faz no fim importa aqui."""
    from entrega.avaliador import avaliar

    abertos: list[str] = []
    monkeypatch.setattr(cli.webbrowser, "open", lambda url, *a, **k: abertos.append(url) or True)
    def avaliar_falso(item, cfg, progresso=print):
        cfg.saida.mkdir(parents=True, exist_ok=True)
        return avaliar.Registro(ident=item.ident, origem=item.origem, slug="ana", status="ok")

    monkeypatch.setattr(avaliar, "avaliar_entrega", avaliar_falso)
    monkeypatch.delenv("ENTREGA_NAO_ABRIR", raising=False)
    monkeypatch.chdir(tmp_path)
    _zip(tmp_path / "ana.zip", {"main.py": "print(1)\n"})
    return abertos


def test_abre_o_relatorio_no_navegador_ao_final(tmp_path, navegador):
    assert cli.main(["ana.zip"]) == 0
    assert navegador == [(tmp_path / "relatorio_ana" / "relatorio.html").as_uri()]


def test_nao_abrir_pela_opcao(navegador):
    assert cli.main(["ana.zip", "--nao-abrir"]) == 0
    assert navegador == []


@pytest.mark.parametrize(("valor", "abre"), [("1", False), ("0", True), ("", True)])
def test_nao_abrir_pela_variavel(navegador, monkeypatch, valor, abre):
    monkeypatch.setenv("ENTREGA_NAO_ABRIR", valor)
    assert cli.main(["ana.zip"]) == 0
    assert bool(navegador) is abre


def test_ajuda_do_entrega_fala_de_um_aluno():
    from typer.testing import CliRunner

    from entrega import cli as cli_principal

    resultado = CliRunner().invoke(cli_principal.app, ["--help"])
    assert "Avalia o .zip de um aluno e gera o relatório." in " ".join(resultado.output.split())
    ajuda = " ".join(cli.configurar(__import__("argparse").ArgumentParser()).format_help().split())
    for termo in ("lista", "lote", "turma", "--paralelo", "todas as entregas"):
        assert termo not in ajuda, termo


# ------------------------------------------------------------ F) pergunta do entrega init em português claro
def test_init_pergunta_qual_arquivo_sem_jargao(tmp_path):
    import yaml
    from typer.testing import CliRunner

    from entrega import cli as cli_principal

    (tmp_path / "main.py").write_text("print(1)\n", encoding="utf-8")
    respostas = "\n".join([
        "Ana Silva", "123", "Atividade 1", "", "",  # nome, matrícula, atividade, Python e entrada padrão
        "y", "estudantes", "kaggle:debayank2024/ai-and-social-media-impact-student-health-and-grades", "n",
        "*.csv", "n",
    ]) + "\n"
    r = CliRunner().invoke(cli_principal.app, ["init", str(tmp_path)], input=respostas)
    assert r.exit_code == 0, r.output
    assert "Glob" not in r.output
    assert "Se a base vem em .zip ou pasta com vários arquivos, qual usar?" in r.output
    man = yaml.safe_load((tmp_path / "entrega.yaml").read_text(encoding="utf-8"))
    assert man["dados"] == [{
        "nome": "estudantes",
        "fontes": [{"kaggle": "debayank2024/ai-and-social-media-impact-student-health-and-grades"}],
        "arquivo": "*.csv",
    }]


# ------------------------------------------------------------ J) empacotar não deixa a base para trás
def _projeto_com_base(raiz: Path, caminho_base: str) -> Path:
    import yaml

    (raiz / Path(caminho_base).parent).mkdir(parents=True, exist_ok=True)
    (raiz / caminho_base).write_text("id\n1\n", encoding="utf-8")
    (raiz / "main.py").write_text("print(1)\n", encoding="utf-8")
    (raiz / "requirements.txt").write_text("", encoding="utf-8")
    man = {"aluno": {"nome": "Ana", "matricula": "1"}, "atividade": "A1", "python": "3.11", "entrada": "main.py",
           "dependencias": "requirements.txt", "saidas": ["resultados/"],
           "dados": [{"nome": "estudantes", "fontes": [{"caminho": caminho_base}]}]}
    (raiz / "entrega.yaml").write_text(yaml.safe_dump(man), encoding="utf-8")
    return raiz


def test_empacotar_falha_se_a_base_nao_existe(tmp_path):
    """Base na pasta de saída, oculta etc.: tests/test_validacao_m40.py. Aqui, o arquivo nem existe."""
    from typer.testing import CliRunner

    from entrega import cli as cli_principal

    raiz = _projeto_com_base(tmp_path / "ana", "dados/base.csv")
    (raiz / "dados" / "base.csv").unlink()
    r = CliRunner().invoke(cli_principal.app, ["empacotar", str(raiz), "--saida", str(tmp_path / "ana.zip")])
    assert r.exit_code != 0
    assert "A base 'estudantes' (dados/base.csv) não existe na pasta da entrega." in " ".join(r.output.split())
    assert not (tmp_path / "ana.zip").exists()
    assert not list(tmp_path.glob(".entrega-*.zip"))


def test_empacotar_leva_a_base_de_dados(tmp_path):
    from typer.testing import CliRunner

    from entrega import cli as cli_principal

    raiz = _projeto_com_base(tmp_path / "ana", "dados/base.csv")
    r = CliRunner().invoke(cli_principal.app, ["empacotar", str(raiz), "--saida", str(tmp_path / "ana.zip")])
    assert r.exit_code == 0, r.output
    assert "dados/base.csv" in zipfile.ZipFile(tmp_path / "ana.zip").namelist()
