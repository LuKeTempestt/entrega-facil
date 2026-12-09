"""Impressão digital da imagem do --docker (entrega/avaliador/imagem.py — dono: Claude Code).

O checkout no Windows (core.autocrlf=true) tem CRLF e o zip da tag tem LF:
os dois precisam gerar a MESMA tag de imagem.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from entrega.avaliador import imagem


def _pacote(raiz: Path, fim: bytes, binario: bytes = b"\x89PNG\r\n\x1a\n") -> Path:
    pacote = raiz / "entrega"
    (pacote / "avaliador" / "docker").mkdir(parents=True)
    texto = b"# -*- coding: utf-8 -*-\nprint('relat\xc3\xb3rio')\nx = 1\n".replace(b"\n", fim)
    (pacote / "avaliador" / "modulo.py").write_bytes(texto)
    (pacote / "avaliador" / "docker" / "Dockerfile").write_bytes(b"FROM python:3.11-slim\nUSER aluno\n".replace(b"\n", fim))
    (pacote / "dados.yaml").write_bytes(b"a: 1\nb: 2\n".replace(b"\n", fim))
    (pacote / "figura.png").write_bytes(binario)
    return pacote


def _impressao(monkeypatch: pytest.MonkeyPatch, pacote: Path) -> str:
    monkeypatch.setattr(imagem, "pasta_pacote", lambda: pacote)
    monkeypatch.setattr(imagem, "_distribuicao", lambda: None)
    return imagem.impressao_digital()


def test_lf_e_crlf_geram_a_mesma_impressao(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lf = _impressao(monkeypatch, _pacote(tmp_path / "lf", b"\n"))
    crlf = _impressao(monkeypatch, _pacote(tmp_path / "crlf", b"\r\n"))
    assert (tmp_path / "crlf" / "entrega" / "avaliador" / "modulo.py").read_bytes().count(b"\r\n") == 3
    assert lf == crlf


def test_conteudo_diferente_muda_a_impressao(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    a = _impressao(monkeypatch, _pacote(tmp_path / "a", b"\n"))
    pacote_b = _pacote(tmp_path / "b", b"\n")
    (pacote_b / "avaliador" / "modulo.py").write_bytes(b"x = 2\n")
    assert a != _impressao(monkeypatch, pacote_b)


def test_binario_entra_com_bytes_crus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    a = _impressao(monkeypatch, _pacote(tmp_path / "a", b"\n", binario=b"\x00\r\n\x01"))
    b = _impressao(monkeypatch, _pacote(tmp_path / "b", b"\n", binario=b"\x00\n\x01"))
    assert a != b


def test_tag_tem_versao_e_hash_curto(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(imagem, "_distribuicao", lambda: None)
    assert imagem.nome_da_tag("0123456789abcdef") == "entrega-avaliador:fonte-0123456789ab"
