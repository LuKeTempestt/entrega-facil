"""Cache de arquivos por conteúdo e índice de fontes remotas."""

from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import file_digest, sha256
from os import environ
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from entrega.erros import ErroFonte


def raiz_cache() -> Path:
    override = environ.get("ENTREGA_CACHE")
    return (
        Path(override).expanduser().resolve()
        if override
        else Path.home() / ".cache" / "entrega"
    )


def modo_offline() -> bool:
    return environ.get("UV_OFFLINE", "").lower() in {"1", "true", "yes", "on"}


def hash_arquivo(arquivo: Path) -> str:
    with arquivo.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verificar(arquivo: Path, esperado: str | None) -> None:
    if esperado:
        real = hash_arquivo(arquivo)
        if real != esperado.lower():
            raise ErroFonte(
                f"SHA-256 divergente para {arquivo.name}: esperado {esperado}, obtido {real}."
            )


@contextmanager
def temporario() -> Iterator[Path]:
    raiz = raiz_cache()
    raiz.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".parcial-", dir=raiz) as pasta:
        yield Path(pasta)


def _indice(chave: str) -> Path:
    return raiz_cache() / "fontes" / sha256(chave.encode()).hexdigest()


def buscar(chave: str) -> Path | None:
    indice = _indice(chave)
    try:
        relativo = Path(indice.read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        return None
    if len(relativo.parts) != 2 or relativo.is_absolute() or ".." in relativo.parts:
        return None
    caminho = raiz_cache() / relativo
    return caminho if caminho.is_file() else None


def guardar(arquivo: Path, chave: str | None = None) -> Path:
    raiz = raiz_cache()
    digest = hash_arquivo(arquivo)
    destino = raiz / digest / arquivo.name
    conteudo_presente = destino.is_file() and (
        arquivo.resolve() == destino.resolve() or hash_arquivo(destino) == digest
    )
    if conteudo_presente and (chave is None or buscar(chave) == destino):
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    with temporario() as pasta:
        if not conteudo_presente:
            copia = pasta / "conteudo"
            copyfile(arquivo, copia)
            verificar(copia, digest)
            copia.replace(destino)
        if chave is not None:
            indice = _indice(chave)
            indice.parent.mkdir(parents=True, exist_ok=True)
            ponteiro = pasta / "indice"
            ponteiro.write_text(destino.relative_to(raiz).as_posix(), encoding="utf-8")
            ponteiro.replace(indice)
    return destino
