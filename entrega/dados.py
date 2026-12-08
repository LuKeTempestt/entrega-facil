"""API pública de dados para scripts e notebooks."""

import os
from pathlib import Path

import pandas as pd

from entrega import fontes, formatos, manifesto
from entrega.erros import BaseInacessivel


def caminho(nome: str) -> Path:
    """Resolve a base a partir do manifesto mais próximo da pasta atual."""
    arquivo = manifesto.localizar()
    projeto = manifesto.ler(arquivo)
    for base in projeto.dados:
        if base.nome == nome:
            return fontes.resolver(
                base, arquivo.parent, os.environ.get(manifesto.variavel_dados(nome))
            )
    raise BaseInacessivel(f"Base {nome!r} não declarada em {arquivo}.")


def carregar(nome: str) -> pd.DataFrame:
    """Resolve a base e a lê em um DataFrame pandas."""
    return formatos.carregar(caminho(nome))
