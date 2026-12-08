"""Disponibiliza a distribuição do núcleo para instalação pelo uv."""

import base64
import csv
import io
import re
import tomllib
from collections.abc import Iterable
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from entrega.erros import ErroDependencia
from entrega.formatos import motor_opcional

_FONTE = Path(__file__).resolve().parent


def _metadados() -> tuple[str, bytes]:
    try:
        pacote = distribution("entrega")
    except PackageNotFoundError:
        try:
            with (_FONTE.parent / "pyproject.toml").open("rb") as stream:
                projeto = tomllib.load(stream)["project"]
        except (OSError, KeyError, tomllib.TOMLDecodeError) as erro:
            raise ErroDependencia(
                "Instale o pacote entrega antes de preparar uma atividade."
            ) from erro
        linhas = [
            "Metadata-Version: 2.3",
            "Name: entrega",
            f"Version: {projeto['version']}",
            f"Requires-Python: {projeto['requires-python']}",
            *(f"Requires-Dist: {item}" for item in projeto["dependencies"]),
        ]
        return projeto["version"], ("\n".join(linhas) + "\n\n").encode()
    metadados = pacote.read_text("METADATA")
    if metadados is None:
        raise ErroDependencia("A instalação atual do pacote entrega está incompleta.")
    return pacote.version, metadados.encode()


_MODULOS_DADOS = {
    "__init__",
    "arquivos",
    "cache",
    "dados",
    "erros",
    "fontes",
    "formatos",
    "manifesto",
    "portabilidade",
    "remotas",
}


def wheel(entrada: str, arquivos: Iterable[Path]) -> tuple[str, bytes]:
    """Empacota a API de dados e os motores de leitura requeridos pela entrega."""
    versao, metadados = _metadados()
    deps = {"pandas", "pydantic", "pyyaml"}
    deps.update(motor for arquivo in arquivos if (motor := motor_opcional(arquivo)))
    modulos = set(_MODULOS_DADOS)
    if Path(entrada).suffix.lower() == ".ipynb":
        deps.update({"ipykernel", "jupyter-client", "nbclient", "nbformat"})
        modulos.add("notebook")
    cabecalho, separador, corpo = metadados.partition(b"\n\n")
    metadados = (
        b"\n".join(
            linha
            for linha in cabecalho.splitlines()
            if not (requisito := re.match(rb"Requires-Dist:\s*([\w.-]+)", linha))
            or requisito[1].decode().lower().replace("_", "-") in deps
        )
        + separador
        + corpo
    )
    info = f"entrega-{versao}.dist-info"
    conteudo = {
        f"entrega/{nome}.py": (_FONTE / f"{nome}.py").read_bytes()
        for nome in sorted(modulos)
    }
    conteudo.update(
        {
            f"{info}/METADATA": metadados,
            f"{info}/WHEEL": b"Wheel-Version: 1.0\nGenerator: entrega\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        }
    )
    registro = io.StringIO(newline="")
    tabela = csv.writer(registro, lineterminator="\n")
    memoria = io.BytesIO()
    with ZipFile(memoria, "w") as zipado:
        for nome, dados in conteudo.items():
            zipado.writestr(ZipInfo(nome), dados, compress_type=ZIP_DEFLATED)
            digest = (
                base64.urlsafe_b64encode(sha256(dados).digest()).decode().rstrip("=")
            )
            tabela.writerow((nome, f"sha256={digest}", len(dados)))
        tabela.writerow((f"{info}/RECORD", "", ""))
        zipado.writestr(
            ZipInfo(f"{info}/RECORD"), registro.getvalue(), compress_type=ZIP_DEFLATED
        )
    return f"entrega-{versao}-py3-none-any.whl", memoria.getvalue()
