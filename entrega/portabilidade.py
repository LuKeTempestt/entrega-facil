"""Regras de nomes Windows usadas também na extração em outros sistemas."""

import ntpath
import os
from pathlib import PureWindowsPath


def nome_reservado(nome: str) -> bool:
    """Valida nomes de arquivo Windows, inclusive quando a entrega roda em Linux."""
    verificar = (
        getattr(os.path, "isreserved", None)
        if os.name == "nt"
        else getattr(ntpath, "isreserved", None)
    )
    if verificar is not None:
        return verificar(nome)
    return (
        nome.endswith((".", " "))
        or any(ord(caractere) < 32 or caractere in '<>:"/\\|?*' for caractere in nome)
        or PureWindowsPath(nome).is_reserved()
    )
