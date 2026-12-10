# -*- coding: utf-8 -*-
"""Fixtures dos testes de QA do contrato entrega-facil (OpenCode — dono de tests/).

API real lida em 2026-12-08 (núcleo entregue pelo Codex):
- `entrega.dados.carregar(nome)` / `dados.caminho(nome)` localizam `entrega.yaml`
  a partir do cwd (`manifesto.localizar()` sobe pastas).
- Override: variável `ENTREGA_DADOS_<NOME>` (maiúsculo, `-` vira `_`).
- Cache: `ENTREGA_CACHE` ou `~/.cache/entrega` (`cache.raiz_cache()`).
- Cliente HTTP: httpx2 (`remotas.baixar_http`); Drive via gdown; kaggle via kagglehub.
  Por isso os mocks de URL usam pytest-httpserver (HTTP real em 127.0.0.1) e
  monkeypatch em `entrega.remotas.baixar_http`/`gdown.download` para espiar
  normalização de links.
"""
from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path

import pytest

from _apoio import PROJETO, para_yaml

if str(PROJETO) not in sys.path:
    sys.path.insert(0, str(PROJETO))  # modo sem instalar o pacote (sys.path)


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "rede: e2e que acessa a internet de verdade (rodar com -m rede)"
    )
    config.addinivalue_line(
        "markers", "docker: exige Docker disponível no PC do professor (rodar com -m docker)"
    )


@pytest.fixture(autouse=True)
def _sem_navegador(monkeypatch):
    """`entrega avaliar` abre o relatório no navegador ao final; nos testes, nunca."""
    monkeypatch.setenv("ENTREGA_NAO_ABRIR", "1")


@pytest.fixture
def home_isolado(tmp_path, monkeypatch):
    """Isola HOME/USERPROFILE/XDG_CACHE_HOME/ENTREGA_CACHE para medir o cache
    (~/.cache/entrega) sem tocar no cache real da máquina."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("XDG_CACHE_HOME", str(home / ".cache"))
    monkeypatch.setenv("ENTREGA_CACHE", str(home / ".cache" / "entrega"))
    for var in list(__import__("os").environ):
        if var.startswith("ENTREGA_DADOS_"):
            monkeypatch.delenv(var, raising=False)
    return home


@pytest.fixture
def api():
    """Pacote real; falha com mensagem clara se o núcleo (Codex) não existir."""
    if importlib.util.find_spec("entrega") is None:
        pytest.fail(f"pacote 'entrega' não existe em {PROJETO} (núcleo é do Codex).")
    if importlib.util.find_spec("entrega.dados") is None:
        pytest.fail("API do contrato 'entrega.dados' ainda não existe (núcleo do Codex).")
    return importlib.import_module("entrega")


@pytest.fixture
def dados(api, monkeypatch, tmp_path):
    """API do contrato (`entrega.dados`) com cwd dentro de uma entrega vazia."""
    mod = importlib.import_module("entrega.dados")
    raiz = tmp_path / "entrega"
    raiz.mkdir(exist_ok=True)
    monkeypatch.chdir(raiz)
    return mod


@pytest.fixture
def fabrica_entrega(tmp_path, monkeypatch):
    """Cria uma entrega (entrega.yaml + arquivos) e faz chdir nela. Retorna a raiz.

    Observação medida no código real: `caminho:` no manifesto só aceita caminho
    RELATIVO à entrega (manifesto.caminho_relativo rejeita drive/..//), então os
    testes colocam zips/arquivos dentro da própria entrega.
    """
    estado = {"n": 0}

    def criar(man: dict, arquivos: dict | None = None) -> Path:
        estado["n"] += 1
        raiz = tmp_path / f"entrega{estado['n']}"
        raiz.mkdir()
        (raiz / "entrega.yaml").write_text(para_yaml(man), encoding="utf-8")  # UTF-8 sem BOM
        for nome, conteudo in (arquivos or {}).items():
            p = raiz / nome
            p.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(conteudo, str):
                conteudo = conteudo.encode("utf-8")
            p.write_bytes(conteudo)
        monkeypatch.chdir(raiz)
        return raiz

    return criar
