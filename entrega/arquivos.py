"""Seleção de arquivos de dados e extração segura de ZIP."""

from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath
from shutil import copyfileobj
from stat import S_ISLNK
from zipfile import BadZipFile, ZipFile, ZipInfo

from entrega.erros import ErroFonte
from entrega.portabilidade import nome_reservado

EXTENSOES = frozenset(
    {".csv", ".tsv", ".xlsx", ".json", ".jsonl", ".ndjson", ".parquet", ".zip"}
)


def selecionar_nome(nomes: list[str], glob: str | None) -> str:
    padrao = glob.replace(chr(92), "/") if glob else None
    if padrao:
        candidatos = [
            nome
            for nome in nomes
            if fnmatchcase(nome, padrao)
            or ("/" not in padrao and fnmatchcase(PurePosixPath(nome).name, padrao))
            or (padrao.startswith("**/") and fnmatchcase(nome, padrao[3:]))
        ]
    else:
        candidatos = [
            nome for nome in nomes if PurePosixPath(nome).suffix.lower() in EXTENSOES
        ]
    if not candidatos:
        raise ErroFonte(
            f"Nenhum arquivo encontrado para {glob or 'os formatos suportados'}."
        )
    if len(candidatos) > 1:
        exemplos = ", ".join(sorted(candidatos)[:5])
        raise ErroFonte(
            f"Mais de um arquivo corresponde a {glob or 'formatos suportados'}: {exemplos}. Ajuste 'arquivo'."
        )
    return candidatos[0]


def _destino(raiz: Path, membro: ZipInfo) -> Path:
    nome = membro.filename.replace(chr(92), "/")
    partes = PurePosixPath(nome).parts
    if (
        not partes
        or nome.startswith("/")
        or any(p in {".", ".."} or nome_reservado(p) for p in partes)
        or S_ISLNK(membro.external_attr >> 16)
    ):
        raise ErroFonte(f"Entrada ZIP insegura: {membro.filename!r}.")
    destino = (raiz / nome).resolve()
    if not destino.is_relative_to(raiz.resolve()):
        raise ErroFonte(f"Entrada ZIP fora da pasta de extração: {membro.filename!r}.")
    return destino


def extrair_zip(arquivo: Path, raiz: Path) -> None:
    try:
        with ZipFile(arquivo) as zipado:
            vistos: set[Path] = set()
            for membro in zipado.infolist():
                destino = _destino(raiz, membro)
                if destino in vistos:
                    raise ErroFonte(f"Entrada ZIP repetida: {membro.filename!r}.")
                vistos.add(destino)
                if membro.is_dir():
                    destino.mkdir(parents=True, exist_ok=True)
                    continue
                destino.parent.mkdir(parents=True, exist_ok=True)
                with zipado.open(membro) as entrada, destino.open("xb") as saida:
                    copyfileobj(entrada, saida)
    except (BadZipFile, RuntimeError, OSError, NotImplementedError) as erro:
        raise ErroFonte(f"Não foi possível extrair {arquivo.name}: {erro}") from erro


def selecionar_arquivo(origem: Path, glob: str | None, temporario: Path) -> Path:
    if origem.is_dir():
        nomes = [
            item.relative_to(origem).as_posix()
            for item in origem.rglob("*")
            if item.is_file()
            and item.resolve().is_relative_to(origem.resolve())
            and not any(
                parte.startswith(".") for parte in item.relative_to(origem).parts
            )
        ]
        origem = origem / selecionar_nome(nomes, glob)
    if not origem.is_file():
        raise ErroFonte(f"Arquivo não encontrado: {origem}.")
    if origem.suffix.lower() != ".zip":
        return origem
    try:
        with ZipFile(origem) as zipado:
            membros = [
                m
                for m in zipado.infolist()
                if not m.is_dir() and not m.filename.startswith("__MACOSX/")
            ]
            nome = selecionar_nome([m.filename for m in membros], glob)
            membro = zipado.getinfo(nome)
            destino = _destino(temporario, membro)
            destino.parent.mkdir(parents=True, exist_ok=True)
            with zipado.open(membro) as entrada, destino.open("xb") as saida:
                copyfileobj(entrada, saida)
            return destino
    except (BadZipFile, RuntimeError, OSError, NotImplementedError) as erro:
        raise ErroFonte(f"Não foi possível ler {origem.name}: {erro}") from erro
