"""Adaptador para o executor do núcleo (entrega/executor.py).

Interface usada (conferida no código do núcleo):
    preparar(pasta, *, dados=None, venv=None) -> Preparo   (Preparo: .python .env .manifesto .entrada .raiz, .fechar())
    rodar(preparo, *, timeout=600, cwd=None) -> ResultadoExecucao
Erros em `entrega.erros`: ErroDependencia, BaseInacessivel (ErroEntrega é a base).
"""

from __future__ import annotations

import os
import shutil

ORIGEM = "nucleo"

try:
    from entrega.erros import BaseInacessivel, ErroDependencia  # noqa: F401
    from entrega.executor import preparar, preparar_e_rodar, rodar  # noqa: F401
except ModuleNotFoundError as erro:
    # Núcleo presente com dependência faltando (ex.: gdown) = instalação quebrada.
    raise ImportError(
        f"A instalação do entrega está incompleta: falta '{erro.name}'. "
        "Instale o pacote completo (uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega ..., "
        "pip install -e . ou uv run --with-editable .)."
    ) from erro


def fechar(preparo) -> None:
    """Libera recursos do Preparo do núcleo."""
    f = getattr(preparo, "fechar", None)
    if callable(f):
        f()


def preparar_host() -> None:
    """Ajusta o ambiente do processo antes de chamar o núcleo.

    - rede com HTTPS interceptado (antivírus/proxy) exige a CA do sistema;
    - uv instalado com `pip install --user uv` fica fora do PATH.
    """
    os.environ.setdefault("UV_SYSTEM_CERTS", "1")
    os.environ.setdefault("UV_LINK_MODE", "copy")
    if shutil.which("uv") is None:
        try:
            from uv import find_uv_bin  # type: ignore[import-not-found]

            pasta = os.path.dirname(find_uv_bin())
            os.environ["PATH"] = pasta + os.pathsep + os.environ.get("PATH", "")
        except (ImportError, FileNotFoundError):
            pass
