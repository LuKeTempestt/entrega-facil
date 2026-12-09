"""Frases com contagem e cor própria do relatório (entrega/avaliador/relatorio.py — dono: Claude Code)."""

from __future__ import annotations

import re

import pytest

from entrega.avaliador import relatorio


@pytest.mark.parametrize(
    ("rodaram", "total", "esperado"),
    [
        (1, 1, "A entrega rodou até o fim."),
        (0, 1, "A entrega não rodou até o fim."),
        (3, 3, "Todas as 3 entregas rodaram."),
        (0, 3, "Nenhuma das 3 entregas rodou até o fim."),
        (1, 3, "1 de 3 entregas rodou até o fim."),
        (2, 3, "2 de 3 entregas rodaram até o fim."),
    ],
)
def test_frase_do_topo_concorda_em_numero(rodaram: int, total: int, esperado: str) -> None:
    assert relatorio._frase_rodaram(rodaram, total) == esperado


@pytest.mark.parametrize(
    ("passou", "total", "esperado"),
    [
        (1, 1, "o teste passou"),
        (0, 1, "o teste não passou"),
        (0, 4, "nenhum dos 4 passou"),
        (1, 4, "1 de 4 passou"),
        (3, 4, "3 de 4 passaram"),
        (4, 4, "todos os 4 passaram"),
    ],
)
def test_frase_dos_testes_concorda_em_numero(passou: int, total: int, esperado: str) -> None:
    assert relatorio._frase_testes(passou, total) == esperado


def test_log_de_uma_linha_no_singular() -> None:
    assert "1 linha<" in relatorio._log("stdout", "uma só")
    assert "2 linhas<" in relatorio._log("stdout", "a\nb")


def test_relatorio_nao_herda_cor_da_pagina_anfitria() -> None:
    """Embutido no Colab escuro, o body é do anfitrião: a folha e o h1 têm cor própria."""
    css = relatorio.CSS
    folha = " ".join(re.findall(r"\.folha\{([^}]*)\}", css))
    assert "color:var(--grafite)" in folha
    assert "background-color:var(--papel)" in folha
    assert "color-scheme:light" in folha
    assert re.search(r"(?m)^h1\{[^}]*color:var\(--grafite\)", css)
    assert "html{color-scheme" not in css  # não muda o esquema de cores da página anfitriã
