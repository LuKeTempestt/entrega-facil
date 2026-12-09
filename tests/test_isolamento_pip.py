"""`!pip install` no notebook do aluno fica DENTRO da venv (entrega/ambiente.py — dono: Claude Code).

Achado da revisão 0.1.1: `uv venv` sem `--seed` não tem pip, e o `!pip` do kernel
caía no pip do PATH, instalando no Python global de quem rodava (aluno ou professor).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from entrega import ambiente, executor
from entrega.manifesto import Manifesto

PACOTE = "inofensivo_entrega_teste"


def _wheel(pasta: Path) -> Path:
    """Wheel mínimo e inofensivo (um módulo com uma constante), sem rede."""
    nome = f"{PACOTE}-0.0.1-py3-none-any.whl"
    info = f"{PACOTE}-0.0.1.dist-info"
    arquivos = {
        f"{PACOTE}.py": b"VALOR = 42\n",
        f"{info}/METADATA": f"Metadata-Version: 2.1\nName: {PACOTE}\nVersion: 0.0.1\n".encode(),
        f"{info}/WHEEL": b"Wheel-Version: 1.0\nGenerator: teste\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
    }
    registro = []
    for caminho, dados in arquivos.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(dados).digest()).decode().rstrip("=")
        registro.append(f"{caminho},sha256={digest},{len(dados)}")
    registro.append(f"{info}/RECORD,,")
    arquivos[f"{info}/RECORD"] = ("\n".join(registro) + "\n").encode()
    destino = pasta / nome
    with zipfile.ZipFile(destino, "w") as z:
        for caminho, dados in arquivos.items():
            z.writestr(caminho, dados)
    return destino


def _celula(fonte: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": fonte}


def _pip_list(python: str) -> set[str]:
    saida = subprocess.run(
        [python, "-m", "pip", "list", "--format=freeze", "--disable-pip-version-check"],
        capture_output=True, text=True, check=False,
    )
    return {linha.split("==")[0].lower() for linha in saida.stdout.splitlines() if "==" in linha}


def test_kernel_e_aluno_veem_scripts_da_venv_primeiro_e_pip_exige_venv(tmp_path, monkeypatch):
    scripts = tmp_path / "venv" / ("Scripts" if os.name == "nt" else "bin")
    python = scripts / ("python.exe" if os.name == "nt" else "python")
    global_ = str(tmp_path / "python-global")
    monkeypatch.setenv("PATH", os.pathsep.join([global_, str(scripts)]))
    env = ambiente.ambiente_execucao(python)
    pastas = env["PATH"].split(os.pathsep)
    assert pastas[0] == str(scripts)
    assert pastas.count(str(scripts)) == 1  # sem duplicar
    assert global_ in pastas
    assert env["PIP_REQUIRE_VIRTUALENV"] == "1"
    assert env["VIRTUAL_ENV"] == str(tmp_path / "venv")


def _manifesto(entrada: str = "main.py") -> Manifesto:
    return Manifesto.model_validate(
        {"aluno": {"nome": "A", "matricula": "1"}, "atividade": "X", "python": "3.11",
         "entrada": entrada, "dependencias": "requirements.txt", "dados": [], "saidas": []}
    )


def test_venv_e_criada_com_pip_proprio(tmp_path, monkeypatch):
    chamadas: list[list[str]] = []

    def falso(argumentos, raiz, **_):
        chamadas.append(argumentos)
        if argumentos[0] == "venv":
            scripts = Path(argumentos[-1]) / ("Scripts" if os.name == "nt" else "bin")
            scripts.mkdir(parents=True)
            for nome in ("python", "pip"):
                (scripts / (nome + (".exe" if os.name == "nt" else ""))).write_bytes(b"")
            (Path(argumentos[-1]) / "pyvenv.cfg").write_text("", encoding="utf-8")

    monkeypatch.setattr(ambiente, "_comando_uv", falso)
    (tmp_path / "requirements.txt").write_text("", encoding="utf-8")
    ambiente.criar_ambiente(_manifesto(), tmp_path, tmp_path / "venv")
    assert chamadas[0][:2] == ["venv", "--seed"]


def test_venv_antiga_sem_pip_ganha_pip_sem_recriar(tmp_path, monkeypatch):
    """--manter-ambientes de versão anterior: mesma entrega, venv pronta mas sem pip."""
    chamadas: list[list[str]] = []
    venv = tmp_path / "venv"

    def falso(argumentos, raiz, **_):
        chamadas.append(argumentos)
        scripts = venv / ("Scripts" if os.name == "nt" else "bin")
        scripts.mkdir(parents=True, exist_ok=True)
        nomes = ("python", "pip") if "--seed" in argumentos else ("python",)
        for nome in nomes:
            (scripts / (nome + (".exe" if os.name == "nt" else ""))).write_bytes(b"")
        (venv / "pyvenv.cfg").write_text("", encoding="utf-8")

    monkeypatch.setattr(ambiente, "_comando_uv", falso)
    (tmp_path / "requirements.txt").write_text("", encoding="utf-8")
    ambiente.criar_ambiente(_manifesto(), tmp_path, venv)
    # Simula a venv da 0.1.1: pronta, mesma assinatura, sem pip.
    pip = ambiente.pip_da_venv(venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
    pip.unlink()
    chamadas.clear()
    ambiente.criar_ambiente(_manifesto(), tmp_path, venv)
    assert chamadas[0][:3] == ["venv", "--seed", "--allow-existing"]
    assert pip.is_file()


@pytest.mark.skipif(shutil.which("uv") is None and not os.environ.get("UV"), reason="não verifiquei: uv indisponível")
def test_notebook_pip_install_fica_na_venv_e_nao_no_global(tmp_path, monkeypatch):
    """Prova ponta a ponta: o notebook faz `!pip install` de um wheel local inofensivo."""
    raiz = tmp_path / "entrega"
    raiz.mkdir()
    wheel = _wheel(raiz)
    (raiz / "requirements.txt").write_text("", encoding="utf-8")
    (raiz / "entrega.yaml").write_text(
        "aluno: {nome: A, matricula: '1'}\natividade: X\npython: '3.11'\n"
        "entrada: analise.ipynb\ndependencias: requirements.txt\ndados: []\nsaidas: []\n",
        encoding="utf-8",
    )
    notebook = {
        "nbformat": 4, "nbformat_minor": 5, "metadata": {},
        "cells": [
            _celula(f"!pip install --no-index --no-deps --disable-pip-version-check {wheel.name}"),
            _celula(f"import {PACOTE}, sys\nprint('VALOR', {PACOTE}.VALOR)\nprint('PREFIXO', sys.prefix)"),
        ],
    }
    (raiz / "analise.ipynb").write_text(json.dumps(notebook), encoding="utf-8")

    global_antes = _pip_list(sys.executable)
    assert PACOTE not in global_antes
    venv = tmp_path / "venv"
    with executor.preparar(raiz, venv=venv) as preparo:
        resultado = executor.rodar(preparo, timeout=300)
    assert resultado.status == "ok", resultado.stderr[-2000:]
    assert "VALOR 42" in resultado.stdout
    python_venv = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    assert PACOTE.lower() in _pip_list(str(python_venv))
    assert _pip_list(sys.executable) == global_antes  # nada entrou no Python de quem rodou
