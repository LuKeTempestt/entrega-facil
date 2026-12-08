"""Inspeção estática de imports e de caminhos dependentes de máquina."""

import ast
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

from entrega import ambiente, fontes, manifesto
from entrega.erros import ErroEntrega
from entrega.projeto import arquivos_projeto

_CAMINHO_ABSOLUTO = re.compile(
    r"(?i)(?:\b[A-Z]:[\\/]|/(?:home|Users|content)/)[^\s\"']*"
)
_DISTRIBUICOES = {
    "bs4": "beautifulsoup4",
    "cv2": "opencv-python",
    "dotenv": "python-dotenv",
    "PIL": "pillow",
    "sklearn": "scikit-learn",
    "yaml": "pyyaml",
    "skimage": "scikit-image",
    "dateutil": "python-dateutil",
}
_VERIFICAR = """
import importlib.util, sys
for nome in sys.argv[1:]:
    if importlib.util.find_spec(nome) is None:
        print(nome)
"""


def _blocos(raiz: Path) -> Iterator[tuple[Path, str, str]]:
    for arquivo in arquivos_projeto(raiz):
        try:
            if arquivo.suffix.lower() == ".py":
                yield arquivo, "", arquivo.read_text(encoding="utf-8-sig")
            elif arquivo.suffix.lower() == ".ipynb":
                notebook = json.loads(arquivo.read_text(encoding="utf-8-sig"))
                for numero, celula in enumerate(notebook.get("cells", []), 1):
                    if celula.get("cell_type") == "code":
                        yield (
                            arquivo,
                            f":célula {numero}",
                            "".join(celula.get("source", "")),
                        )
        except (OSError, UnicodeError, ValueError, AttributeError):
            continue


def imports_externos(raiz: Path) -> set[str]:
    locais = {item.stem for item in raiz.glob("*.py")} | {
        item.name for item in raiz.iterdir() if item.is_dir()
    }
    nomes: set[str] = set()
    for _, _, codigo in _blocos(raiz):
        codigo = "\n".join(
            linha
            for linha in codigo.splitlines()
            if not linha.lstrip().startswith(("%", "!"))
        )
        try:
            arvore = ast.parse(codigo)
        except SyntaxError:
            continue
        for no in ast.walk(arvore):
            if isinstance(no, ast.Import):
                nomes.update(alias.name.split(".")[0] for alias in no.names)
            elif isinstance(no, ast.ImportFrom) and no.level == 0 and no.module:
                nomes.add(no.module.split(".")[0])
    return nomes - locais - sys.stdlib_module_names - {"entrega", "__future__"}


def adivinhar_dependencias(raiz: Path) -> list[str]:
    return sorted({_DISTRIBUICOES.get(nome, nome) for nome in imports_externos(raiz)})


def verificar(
    raiz: Path, *, timeout_preparo: float | None = None
) -> tuple[list[str], list[str]]:
    """Verifica todas as bases e os imports em um venv novo sem executar a entrada."""
    projeto = manifesto.ler(raiz)
    avisos = []
    erros = []
    entrada = manifesto.caminho_interno(raiz, projeto.entrada)
    if not entrada.is_file():
        erros.append(f"Entrada não encontrada: {projeto.entrada}.")
    for arquivo, celula, codigo in _blocos(raiz):
        for numero, linha in enumerate(codigo.splitlines(), 1):
            if _CAMINHO_ABSOLUTO.search(linha):
                avisos.append(
                    f"Caminho absoluto em {arquivo.relative_to(raiz)}{celula}:{numero}."
                )
    bases_disponiveis = []
    for base in projeto.dados:
        arquivos = []
        override = os.environ.get(manifesto.variavel_dados(base.nome))
        if override is not None:
            try:
                arquivos.append(fontes.resolver(base, raiz, override))
            except (ErroEntrega, OSError) as erro:
                avisos.append(str(erro))
        for resultado in fontes.tentar_fontes(base, raiz, revalidar=True):
            if isinstance(resultado, Path):
                arquivos.append(resultado)
            else:
                avisos.append(f"Base {base.nome!r}, fonte indisponível: {resultado}")
        if arquivos:
            bases_disponiveis.append(arquivos[0])
        else:
            erros.append(f"Base {base.nome!r} inacessível: nenhuma fonte funcionou.")
    try:
        with TemporaryDirectory(prefix="entrega-check-") as pasta:
            python = ambiente.criar_ambiente(
                projeto,
                raiz,
                Path(pasta) / "venv",
                arquivos=bases_disponiveis,
                timeout_preparo=timeout_preparo,
            )
            teste = subprocess.run(
                [str(python), "-I", "-c", _VERIFICAR, *sorted(imports_externos(raiz))],
                cwd=pasta,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                check=False,
            )
            if teste.returncode:
                erros.append(f"Falha ao verificar imports: {teste.stderr.strip()}")
            else:
                avisos.extend(
                    f"Dependência faltando: import {nome}. Inclua {_DISTRIBUICOES.get(nome, nome)} nas dependências."
                    for nome in teste.stdout.splitlines()
                )
    except (ErroEntrega, OSError, subprocess.TimeoutExpired) as erro:
        erros.append(str(erro))
    return avisos, erros
