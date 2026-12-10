"""Abertura e empacotamento de entregas."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile

from entrega.arquivos import candidatos, extrair_zip, selecionar_nome
from entrega.erros import ErroFonte, ErroManifesto
from entrega.manifesto import NOME_MANIFESTO, caminho_interno, ler
from entrega.remotas import baixar_http, github_repositorio

_IGNORADOS = frozenset(
    {
        "__pycache__",
        "__macosx",
        "venv",
        "env",
        "node_modules",
        "dist",
        "build",
        "thumbs.db",
        "desktop.ini",
        "kaggle.json",
    }
)


def arquivos_projeto(raiz: Path) -> Iterator[Path]:
    """Percorre arquivos portáveis, sem metadados nem links simbólicos."""
    for pasta, diretorios, arquivos in os.walk(raiz):
        atual = Path(pasta)
        diretorios[:] = sorted(
            nome
            for nome in diretorios
            if not nome.startswith(".")
            and nome.lower() not in _IGNORADOS
            and (atual / nome).resolve() == atual / nome
        )
        for nome in sorted(arquivos):
            arquivo = atual / nome
            if (
                not nome.startswith(".")
                and nome.lower() not in _IGNORADOS
                and arquivo.suffix.lower() not in {".pyc", ".pyo"}
                and not arquivo.is_symlink()
            ):
                yield arquivo


def _conferir_bases(raiz: Path, projeto, nomes_no_zip: list[str]) -> None:
    """Toda fonte `caminho:` precisa de ao menos 1 arquivo que entre no .zip.

    Sem isso a base some em silêncio (pasta de saída, pasta oculta, arquivo
    ignorado) e o professor recebe "base inacessível".
    """
    for base in projeto.dados:
        for fonte in base.fontes:
            if fonte.caminho is None:
                continue
            alvo = caminho_interno(raiz, fonte.caminho).relative_to(raiz).as_posix()
            if alvo in nomes_no_zip:
                continue
            prefixo = "" if alvo == "." else alvo + "/"
            dentro = [nome[len(prefixo):] for nome in nomes_no_zip if nome.startswith(prefixo)]
            if not candidatos(dentro, base.arquivo):
                if not (raiz / alvo).exists():
                    raise ErroManifesto(
                        f"A base {base.nome!r} ({fonte.caminho}) não existe na pasta da entrega. "
                        "Coloque o arquivo em dados/ ou corrija o caminho no entrega.yaml."
                    )
                raise ErroManifesto(
                    f"A base {base.nome!r} ({fonte.caminho}) não entraria no .zip (pasta de saída, "
                    "pasta oculta ou arquivo ignorado). Mova o arquivo para dados/ e ajuste o caminho no entrega.yaml."
                )
            try:
                selecionar_nome(dentro, base.arquivo)  # o mesmo seletor do avaliador: 2 candidatos é erro lá
            except ErroFonte as erro:
                raise ErroManifesto(f"A base {base.nome!r} ({fonte.caminho}): {erro}") from erro


def empacotar(raiz: Path, destino: Path) -> Path:
    """Gera um ZIP limpo, sem substituir um arquivo parcial em caso de erro."""
    raiz = raiz.resolve()
    destino = destino.resolve()
    projeto = ler(raiz)
    saidas = [caminho_interno(raiz, saida) for saida in projeto.saidas]
    # O notebook executado é saída do `entrega run`, não do aluno.
    # Fica fora só aqui: executor._artefatos usa arquivos_projeto para achá-lo.
    incluidos = [
        arquivo
        for arquivo in arquivos_projeto(raiz)
        if arquivo != destino
        and not arquivo.name.lower().endswith(".executado.ipynb")
        and not any(arquivo.is_relative_to(saida) for saida in saidas)
    ]
    _conferir_bases(raiz, projeto, [a.relative_to(raiz).as_posix() for a in incluidos])
    with NamedTemporaryFile(
        prefix=".entrega-", suffix=".zip", dir=destino.parent, delete=False
    ) as stream:
        temporario = Path(stream.name)
    try:
        with ZipFile(temporario, "w", compression=ZIP_DEFLATED) as zipado:
            for arquivo in incluidos:
                zipado.write(arquivo, arquivo.relative_to(raiz))
        temporario.replace(destino)
    finally:
        temporario.unlink(missing_ok=True)
    return destino


@contextmanager
def abrir_projeto(origem: str | Path) -> Iterator[Path]:
    valor = str(origem)
    if not valor.startswith(("http://", "https://")):
        local = Path(origem).expanduser().resolve()
        if local.is_dir():
            yield local
            return
        if not local.is_file() or local.suffix.lower() != ".zip":
            raise ErroFonte(
                f"Origem inválida: {local}. Informe uma pasta, um ZIP ou um repositório GitHub."
            )
    with TemporaryDirectory(prefix="entrega-projeto-") as pasta:
        temporario = Path(pasta)
        if valor.startswith(("http://", "https://")):
            host = urlsplit(valor).hostname
            if host in {"github.com", "www.github.com"} and not urlsplit(
                valor
            ).path.endswith(".zip"):
                valor = github_repositorio(valor)
            local = baixar_http(valor, temporario, "projeto.zip")
        raiz = temporario / "projeto"
        raiz.mkdir()
        extrair_zip(local, raiz)
        if (raiz / NOME_MANIFESTO).is_file():
            yield raiz
            return
        manifestos = list(raiz.glob(f"*/{NOME_MANIFESTO}"))
        if len(manifestos) != 1:
            raise ErroFonte(
                f"O ZIP deve conter um único {NOME_MANIFESTO} na raiz ou em uma pasta de primeiro nível."
            )
        yield manifestos[0].parent
