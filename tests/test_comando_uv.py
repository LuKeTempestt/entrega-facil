"""Localização do uv pelo avaliador (entrega/avaliador/_processo.py — dono: Claude Code).

Ordem: variável UV (exportada por `uv run`/`uvx`) -> localizador do núcleo
(entrega.ambiente._localizar_uv) -> erro claro em pt-BR. Nunca `python -m uv`.
"""

from __future__ import annotations

import os
import sys
import sysconfig
from pathlib import Path

import pytest

from entrega.avaliador._processo import comando_uv
from entrega.erros import ErroDependencia

NOME_UV = "uv.exe" if os.name == "nt" else "uv"


def _uv_falso(pasta: Path) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    exe = pasta / NOME_UV
    exe.write_bytes(b"#!/bin/sh\n")
    exe.chmod(0o755)
    return exe


@pytest.fixture
def sem_uv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Nenhum uv em lugar nenhum: PATH vazio, sem módulo uv, sem uv ao lado do Python."""
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    monkeypatch.delenv("UV", raising=False)
    monkeypatch.setenv("PATH", str(vazio))
    monkeypatch.setattr(sys, "executable", str(vazio / "python"))
    monkeypatch.setitem(sys.modules, "uv", None)  # import uv -> ImportError
    monkeypatch.setattr(sysconfig, "get_path", lambda *a, **k: str(vazio))
    return tmp_path


def test_usa_variavel_uv(sem_uv: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    exe = _uv_falso(sem_uv / "instalado-pelo-lancador")
    monkeypatch.setenv("UV", str(exe))
    assert comando_uv() == [str(exe)]


def test_variavel_uv_inexistente_e_ignorada(sem_uv: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    no_path = _uv_falso(sem_uv / "bin")
    monkeypatch.setenv("UV", str(sem_uv / "nao-existe" / NOME_UV))
    monkeypatch.setenv("PATH", str(no_path.parent))
    assert Path(comando_uv()[0]).resolve() == no_path.resolve()


def test_uv_so_no_path(sem_uv: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    exe = _uv_falso(sem_uv / "bin")
    monkeypatch.setenv("PATH", str(exe.parent))
    assert Path(comando_uv()[0]).resolve() == exe.resolve()


def test_sem_uv_da_erro_claro_em_portugues(sem_uv: Path) -> None:
    with pytest.raises(ErroDependencia, match="Não encontrei uv") as erro:
        comando_uv()
    assert "-m" not in str(erro.value)
