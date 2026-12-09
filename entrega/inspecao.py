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
    "google.protobuf": "protobuf",
}
# Módulos que só existem dentro do Google Colab (não estão no PyPI).
_SO_COLAB = frozenset({"google.colab"})
# Instalação dentro do notebook: `!pip install`, `%pip install`, `!python -m pip install`...
_INSTALACAO_NOTEBOOK = re.compile(
    r"^\s*[!%]\s*(?:pip3?|python3?\s+-m\s+pip|uv\s+pip|conda|mamba)\s+install\b"
)
_VERIFICAR = """
import importlib.util, sys
for nome in sys.argv[1:]:
    try:
        achou = importlib.util.find_spec(nome) is not None
    except (ImportError, ValueError):
        achou = False
    if not achou:
        print(nome)
"""


def _nome_import(modulo: str) -> str:
    """Nome verificável do import: o pacote de topo, exceto no namespace google.

    `google` sozinho não é uma biblioteca: `google.colab` só existe no Colab,
    `google.genai` vem de google-genai e `google.cloud.storage` de google-cloud-storage.
    """
    partes = modulo.split(".")
    if partes[0] != "google" or len(partes) == 1:
        return partes[0]
    return ".".join(partes[:3] if partes[1] == "cloud" and len(partes) > 2 else partes[:2])


def _distribuicao(nome: str) -> str:
    if nome in _DISTRIBUICOES:
        return _DISTRIBUICOES[nome]
    if nome.startswith("google."):
        return nome.replace(".", "-").replace("_", "-")
    return nome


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


def _imports(raiz: Path) -> set[str]:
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
                nomes.update(_nome_import(alias.name) for alias in no.names)
            elif isinstance(no, ast.ImportFrom) and no.level == 0 and no.module:
                nome = _nome_import(no.module)
                if nome == "google":  # from google import genai -> google.genai
                    nomes.update(_nome_import(f"google.{alias.name}") for alias in no.names)
                else:
                    nomes.add(nome)
    return nomes - locais - sys.stdlib_module_names - {"entrega", "__future__"}


def imports_externos(raiz: Path) -> set[str]:
    """Imports que precisam de uma biblioteca instalada (sem os exclusivos do Colab)."""
    return _imports(raiz) - _SO_COLAB


def adivinhar_dependencias(raiz: Path) -> list[str]:
    return sorted({_distribuicao(nome) for nome in imports_externos(raiz)})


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
        local = f"{arquivo.relative_to(raiz)}{celula}"
        for numero, linha in enumerate(codigo.splitlines(), 1):
            if _INSTALACAO_NOTEBOOK.match(linha):
                avisos.append(
                    f"Instalação dentro do notebook em {local}:{numero} ({linha.strip()[:60]}). "
                    f"Declare as bibliotecas em {projeto.dependencias} e apague a linha: "
                    "o professor instala tudo antes de rodar."
                )
            elif _CAMINHO_ABSOLUTO.search(linha):
                avisos.append(
                    f"Caminho absoluto em {local}:{numero}. Ele só existe no seu computador: "
                    'declare a base em entrega.yaml e use dados.carregar("nome") '
                    "(ou dados.caminho), ou um caminho relativo à pasta da entrega."
                )
    if _imports(raiz) & _SO_COLAB:
        avisos.append(
            "O código importa google.colab, que só existe no Google Colab: "
            'troque drive.mount e files.upload por dados.carregar("nome") '
            "com a base declarada em entrega.yaml."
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
                    f"Dependência faltando: import {nome}. Inclua {_distribuicao(nome)} nas dependências."
                    for nome in teste.stdout.splitlines()
                )
    except (ErroEntrega, OSError, subprocess.TimeoutExpired) as erro:
        erros.append(str(erro))
    return avisos, erros
