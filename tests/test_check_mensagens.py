"""Mensagens do `entrega check` e aviso do `entrega avaliar` sem Docker (dono: Claude Code).

- `!pip`/`%pip` no notebook vira aviso para declarar em requirements.txt;
- `google.colab` não vira "inclua google nas dependências";
- caminho absoluto sugere `dados.carregar`;
- `entrega avaliar` sem --docker avisa, no terminal, que o código roda com a conta do professor.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pytest

from entrega import ambiente, inspecao
from entrega.avaliador import cli as cli_avaliador

MANIFESTO = (
    "aluno: {nome: A, matricula: '1'}\natividade: X\npython: '3.11'\n"
    "entrada: analise.ipynb\ndependencias: requirements.txt\ndados: []\nsaidas: []\n"
)


def _celula(fonte: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": fonte}


def _entrega(raiz: Path, *celulas: str) -> Path:
    raiz.mkdir(parents=True, exist_ok=True)
    (raiz / "entrega.yaml").write_text(MANIFESTO, encoding="utf-8")
    (raiz / "requirements.txt").write_text("", encoding="utf-8")
    nb = {"nbformat": 4, "nbformat_minor": 5, "metadata": {}, "cells": [_celula(c) for c in celulas]}
    (raiz / "analise.ipynb").write_text(json.dumps(nb), encoding="utf-8")
    return raiz


@pytest.fixture
def sem_venv(monkeypatch):
    """O check usa o Python atual no lugar de criar uma venv (teste rápido, sem uv)."""
    monkeypatch.setattr(ambiente, "criar_ambiente", lambda *a, **k: Path(sys.executable))


def test_pip_no_notebook_avisa_para_declarar_em_requirements(tmp_path, sem_venv):
    raiz = _entrega(
        tmp_path / "e",
        "!pip install -q seaborn",
        "%pip install requests\nimport json",
        "!python -m pip install tqdm",
        "# !pip install comentado não conta\nx = 1",
    )
    avisos, erros = inspecao.verificar(raiz)
    pip = [a for a in avisos if a.startswith("Instalação dentro do notebook")]
    assert [a.split(" (")[0] for a in pip] == [
        "Instalação dentro do notebook em analise.ipynb:célula 1:1",
        "Instalação dentro do notebook em analise.ipynb:célula 2:1",
        "Instalação dentro do notebook em analise.ipynb:célula 3:1",
    ]
    assert all("requirements.txt" in a for a in pip)
    assert erros == []


def test_google_colab_nao_vira_dependencia_google(tmp_path, sem_venv):
    raiz = _entrega(
        tmp_path / "e",
        "from google.colab import drive\ndrive.mount('/content/drive')",
        "import pandas as pd\ndf = pd.read_csv('/content/drive/MyDrive/x.csv')",
    )
    avisos, _ = inspecao.verificar(raiz)
    texto = "\n".join(avisos)
    assert "Inclua google " not in texto
    assert "import google." not in texto
    colab = [a for a in avisos if "google.colab" in a]
    assert len(colab) == 1 and "dados.carregar" in colab[0]
    absolutos = [a for a in avisos if a.startswith("Caminho absoluto")]
    assert len(absolutos) == 2
    assert all('dados.carregar("nome")' in a for a in absolutos)
    assert "google" not in "".join(inspecao.adivinhar_dependencias(raiz))


def test_namespace_google_sugere_a_distribuicao_certa(tmp_path):
    raiz = tmp_path / "e"
    raiz.mkdir()
    (raiz / "main.py").write_text(
        "from google import genai\nimport google.cloud.storage\nfrom google.protobuf import json_format\n"
        "from google.colab import files\nimport sklearn\n",
        encoding="utf-8",
    )
    assert inspecao.adivinhar_dependencias(raiz) == [
        "google-cloud-storage", "google-genai", "protobuf", "scikit-learn",
    ]


def _args(docker: bool, saida: Path) -> argparse.Namespace:
    p = cli_avaliador.configurar(argparse.ArgumentParser())
    aluno = saida.parent / "ana_silva.zip"
    aluno.write_bytes(b"")  # só precisa existir: o teste para antes de abrir
    argv = [str(aluno), "--saida", str(saida)] + (["--docker"] if docker else [])
    return p.parse_args(argv)


@pytest.mark.parametrize("docker", [False, True])
def test_avaliar_sem_docker_avisa_no_terminal(tmp_path, monkeypatch, capsys, docker):
    from entrega.avaliador import avaliar

    def para(*_a, **_k):
        raise ValueError("parei aqui")

    monkeypatch.setattr(avaliar, "avaliar_entrega", para)
    assert cli_avaliador.executar_cli(_args(docker, tmp_path / "rel")) == 2
    erro = capsys.readouterr().err
    linhas = erro.splitlines()
    if docker:
        assert "--docker" not in erro
    else:
        assert linhas[0] == (
            "Aviso: sem --docker, o código do aluno roda com as permissões da sua conta; "
            "para entrega de origem desconhecida, use --docker."
        )


def test_aviso_sem_docker_nao_vai_para_o_relatorio_html():
    from entrega.avaliador import relatorio

    fonte = Path(relatorio.__file__).read_text(encoding="utf-8")
    assert "permissões da sua conta" not in fonte


def test_empacotar_deixa_fora_o_notebook_executado(tmp_path):
    """`entrega run` gera <nome>.executado.ipynb; o ZIP do aluno não leva essa saída."""
    import zipfile

    from entrega.projeto import arquivos_projeto, empacotar

    raiz = _entrega(tmp_path / "e", "x = 1")
    (raiz / "analise.executado.ipynb").write_text("{}", encoding="utf-8")
    (raiz / "Outro.Executado.IPYNB").write_text("{}", encoding="utf-8")
    (raiz / "executado.ipynb").write_text("{}", encoding="utf-8")  # nome do aluno: fica
    destino = empacotar(raiz, tmp_path / "e.zip")
    nomes = sorted(zipfile.ZipFile(destino).namelist())
    assert nomes == ["analise.ipynb", "entrega.yaml", "executado.ipynb", "requirements.txt"]
    # arquivos_projeto continua vendo o executado (o executor precisa dele).
    assert raiz / "analise.executado.ipynb" in set(arquivos_projeto(raiz))
