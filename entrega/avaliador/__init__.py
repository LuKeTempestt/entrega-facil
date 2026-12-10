"""Lado do professor: `entrega avaliar` avalia o .zip de um aluno e gera o relatório."""

__all__ = ["Config", "Registro", "avaliar_entrega"]


def __getattr__(nome: str):
    # Import preguiçoso: `python -m entrega.avaliador` mostra erro amigável
    # (cli.py) em vez de traceback quando o núcleo está mal instalado.
    if nome in __all__:
        from . import avaliar

        return getattr(avaliar, nome)
    raise AttributeError(nome)
