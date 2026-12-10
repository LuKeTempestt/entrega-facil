"""m41: o que a validação m40 (OpenCode e Codex) achou no `entrega avaliar` e no `entrega empacotar`.

Cada teste reproduz uma sonda do Codex (C:/Users/joaof/.maestri/roles/.../m40-codex/codex.md).
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
import yaml

from entrega.avaliador import cli


@pytest.fixture
def host_pronto():
    from entrega.avaliador import executor

    executor.preparar_host()


def _zip(caminho: Path, membros: dict[str, str]) -> Path:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(caminho, "w") as z:
        for nome, conteudo in membros.items():
            z.writestr(nome, conteudo)
    return caminho


def _html(pasta: Path) -> str:
    return (pasta / "relatorio.html").read_text(encoding="utf-8")


def _manifesto(atividade: str) -> str:
    return yaml.safe_dump({"aluno": {"nome": "X", "matricula": "1"}, "atividade": atividade, "python": "3.11",
                           "entrada": "main.py", "dependencias": "requirements.txt", "saidas": []})


# ------------------------------------------------------------ 1) avaliar a pasta atual
def test_avaliar_a_pasta_atual_nao_copia_o_relatorio_para_dentro_dela(tmp_path, monkeypatch, capsys, host_pronto):
    aluno = tmp_path / "carla_souza"
    aluno.mkdir()
    (aluno / "main.py").write_text("print('rodei da pasta')\n", encoding="utf-8")
    monkeypatch.chdir(aluno)
    assert cli.main([".", "--timeout", "120"]) == 0
    saida = capsys.readouterr().out
    assert "Avaliando carla_souza (venv uv)" in saida
    assert "carla_souza: ok (" in saida, saida
    html = _html(aluno / "relatorio_carla_souza")
    assert "rodei da pasta" in html and "RecursionError" not in html


def test_entrega_inacessivel_mostra_o_motivo_no_terminal_e_no_html(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _zip(tmp_path / "ana.zip", {"a.py": "1\n", "b.py": "2\n"})
    assert cli.main(["ana.zip"]) == 0
    saida = capsys.readouterr().out.splitlines()
    assert saida[1].startswith("ana: código inacessível (")
    assert saida[2].startswith("  Entrega sem entrega.yaml") and "Motivo: 2 arquivos .py/.ipynb na raiz" in saida[2]
    assert 'class="diagnostico">Entrega sem entrega.yaml' in _html(tmp_path / "relatorio_ana")


# ------------------------------------------------------------ 2) caminho local exatamente como recebido
def test_espaco_no_inicio_do_nome_nao_troca_o_zip_de_aluno(tmp_path, monkeypatch, host_pronto):
    monkeypatch.chdir(tmp_path)
    _zip(tmp_path / "trabalho.zip", {"main.py": "print('codigo da Ana')\n"})
    _zip(tmp_path / " trabalho.zip", {"main.py": "print('codigo do Bruno')\n"})
    assert cli.main([" trabalho.zip", "--timeout", "120"]) == 0
    (pasta,) = tmp_path.glob("relatorio_*")
    html = _html(pasta)
    assert "codigo do Bruno" in html and "codigo da Ana" not in html


# ------------------------------------------------------------ 3) --saida reaproveitada
def test_saida_reaproveitada_nao_sobrescreve_e_titulo_e_da_entrega_corrente(tmp_path, monkeypatch, capsys, host_pronto):
    monkeypatch.chdir(tmp_path)
    _zip(tmp_path / "ana.zip", {"entrega.yaml": _manifesto("Atividade da Ana"), "requirements.txt": "",
                                "main.py": "print('codigo da Ana')\n"})
    _zip(tmp_path / "bruno.zip", {"main.py": "print('codigo do Bruno')\n"})
    assert cli.main(["ana.zip", "--saida", "retorno", "--timeout", "120"]) == 0
    assert cli.main(["bruno.zip", "--saida", "retorno", "--timeout", "120"]) == 0
    ana, bruno = _html(tmp_path / "retorno"), _html(tmp_path / "retorno_2")
    assert "codigo da Ana" in ana and "<h1>Atividade da Ana</h1>" in ana
    assert "codigo do Bruno" in bruno and "codigo da Ana" not in bruno
    assert "<h1>Relatório da entrega</h1>" in bruno  # sem manifesto: não herda o título da Ana
    assert f"Relatório: {tmp_path / 'retorno_2' / 'relatorio.html'}" in capsys.readouterr().out


def test_saida_vazia_existente_e_usada(tmp_path, monkeypatch):
    from entrega.avaliador.cli import pasta_livre

    (tmp_path / "vazia").mkdir()
    (tmp_path / "relatorio_ana").mkdir()
    assert pasta_livre(tmp_path / "vazia") == tmp_path / "vazia"
    assert pasta_livre(tmp_path / "relatorio_ana") == tmp_path / "relatorio_ana"


# ------------------------------------------------------------ 4) empacotar confere o que entra no zip
def _projeto(raiz: Path, base: dict, arquivo_base: str, saidas: list[str]) -> Path:
    (raiz / Path(arquivo_base).parent).mkdir(parents=True, exist_ok=True)
    (raiz / arquivo_base).write_text("id\n1\n", encoding="utf-8")
    (raiz / "main.py").write_text("print(1)\n", encoding="utf-8")
    (raiz / "requirements.txt").write_text("", encoding="utf-8")
    man = {"aluno": {"nome": "Ana", "matricula": "1"}, "atividade": "A1", "python": "3.11", "entrada": "main.py",
           "dependencias": "requirements.txt", "saidas": saidas, "dados": [{"nome": "estudantes", **base}]}
    (raiz / "entrega.yaml").write_text(yaml.safe_dump(man), encoding="utf-8")
    return raiz


def _empacotar(raiz: Path, destino: Path):
    from typer.testing import CliRunner

    from entrega import cli as cli_principal

    return CliRunner().invoke(cli_principal.app, ["empacotar", str(raiz), "--saida", str(destino)])


@pytest.mark.parametrize(("base", "arquivo_base", "saidas"), [
    # pasta da base + arquivo, e o próprio arquivo listado como saída
    ({"fontes": [{"caminho": "dados"}], "arquivo": "base.csv"}, "dados/base.csv", ["dados/base.csv"]),
    # pasta oculta: o empacotar pula pastas que começam com ponto
    ({"fontes": [{"caminho": ".dados/base.csv"}]}, ".dados/base.csv", ["resultados/"]),
    # base dentro da pasta de saída (m39 J)
    ({"fontes": [{"caminho": "resultados/base.csv"}]}, "resultados/base.csv", ["resultados/"]),
])
def test_empacotar_falha_se_a_base_nao_entra_no_zip(tmp_path, base, arquivo_base, saidas):
    r = _empacotar(_projeto(tmp_path / "ana", base, arquivo_base, saidas), tmp_path / "ana.zip")
    assert r.exit_code != 0
    texto = " ".join(r.output.split())
    assert "A base 'estudantes'" in texto and "não entraria no .zip" in texto and "Mova o arquivo para dados/" in texto
    assert not (tmp_path / "ana.zip").exists()


@pytest.mark.parametrize(("base", "arquivo_base"), [
    ({"fontes": [{"caminho": "dados"}], "arquivo": "base.csv"}, "dados/base.csv"),
    ({"fontes": [{"caminho": "dados"}]}, "dados/sub/base.csv"),
    ({"fontes": [{"caminho": "dados/base.csv"}]}, "dados/base.csv"),
    ({"fontes": [{"kaggle": "dono/base"}, {"caminho": "dados/base.csv"}]}, "dados/base.csv"),
])
def test_empacotar_aceita_base_que_entra_no_zip(tmp_path, base, arquivo_base):
    r = _empacotar(_projeto(tmp_path / "ana", base, arquivo_base, ["resultados/"]), tmp_path / "ana.zip")
    assert r.exit_code == 0, r.output
    assert arquivo_base in zipfile.ZipFile(tmp_path / "ana.zip").namelist()


# ------------------------------------------------------------ 5) --dados vazio
@pytest.mark.parametrize("par", ["estudantes=", "estudantes=  ", "=base.csv"])
def test_dados_vazio_sai_2_antes_de_avaliar(tmp_path, monkeypatch, capsys, par):
    from entrega.avaliador import avaliar

    monkeypatch.setattr(avaliar, "avaliar_entrega", lambda *a, **k: pytest.fail("não devia avaliar"))
    monkeypatch.chdir(tmp_path)
    _zip(tmp_path / "ana.zip", {"main.py": "print(1)\n"})
    assert cli.main(["ana.zip", "--dados", par]) == 2
    assert "--dados espera NOME=VALOR com os dois preenchidos" in capsys.readouterr().err
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ana.zip"]


# ------------------------------------------------------------ m43: reconferência do Codex
def test_saida_dentro_de_dados_nao_tira_a_base_da_copia(tmp_path, monkeypatch, host_pronto):
    """`entrega avaliar . --saida dados/relatorio`: só a subárvore da saída fica fora; dados/base.csv vai junto."""
    aluno = tmp_path / "carla"
    (aluno / "dados").mkdir(parents=True)
    (aluno / "dados" / "base.csv").write_text("id\n1\n2\n", encoding="utf-8")
    (aluno / "main.py").write_text("print('linhas', len(open('dados/base.csv').read().split()))\n", encoding="utf-8")
    monkeypatch.chdir(aluno)
    assert cli.main([".", "--saida", "dados/relatorio", "--timeout", "120"]) == 0
    html = _html(aluno / "dados" / "relatorio")
    assert "linhas 3" in html, html[-1500:]
    copia = aluno / "dados" / "relatorio" / "_trabalho" / "carla" / "codigo"
    assert (copia / "dados" / "base.csv").is_file()
    assert not (copia / "dados" / "relatorio").exists()


def test_empacotar_falha_se_arquivo_da_base_e_ambiguo(tmp_path):
    """O avaliador recusa 2 candidatos (arquivos.selecionar_nome); o empacotar recusa antes, com o mesmo seletor."""
    raiz = _projeto(tmp_path / "ana", {"fontes": [{"caminho": "dados"}], "arquivo": "*.csv"}, "dados/base.csv",
                    ["resultados/"])
    (raiz / "dados" / "outra.csv").write_text("id\n9\n", encoding="utf-8")
    r = _empacotar(raiz, tmp_path / "ana.zip")
    assert r.exit_code != 0
    texto = " ".join(r.output.split())
    assert "A base 'estudantes' (dados)" in texto
    assert "Mais de um arquivo corresponde a *.csv: base.csv, outra.csv" in texto
    assert not (tmp_path / "ana.zip").exists()
