"""Lado do professor: `entrega avaliar` roda muitas entregas em isolamento e gera relatório."""

__all__ = ["Config", "Registro", "avaliar_lista"]


def __getattr__(nome: str):
    # Import preguiçoso: `python -m entrega.avaliador` mostra erro amigável
    # (cli.py) em vez de traceback quando o núcleo está mal instalado.
    if nome in __all__:
        from . import avaliar

        return getattr(avaliar, nome)
    raise AttributeError(nome)
