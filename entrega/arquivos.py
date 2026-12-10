"""Seleção de arquivos de dados e extração segura de ZIP."""

import os
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath
from stat import S_ISLNK
from zipfile import BadZipFile, ZipFile, ZipInfo

from entrega.erros import ErroFonte
from entrega.portabilidade import nome_reservado

EXTENSOES = frozenset(
    {".csv", ".tsv", ".xlsx", ".json", ".jsonl", ".ndjson", ".parquet", ".zip"}
)

# Cota comum aos ZIPs de código (avaliador/coleta.py) e de dados (aqui).
LIMITE_ZIP_BYTES = 2 * 1024**3  # 2 GiB descompactados
LIMITE_ZIP_ARQUIVOS = 20_000
_BLOCO_ZIP = 1024 * 1024


def limites_zip() -> tuple[int, int]:
    """Cotas dos ZIPs, ajustáveis por ENTREGA_ZIP_MAX_BYTES / ENTREGA_ZIP_MAX_ARQUIVOS."""

    def _valor(nome: str, padrao: int) -> int:
        try:
            valor = int(os.environ.get(nome, "").strip())
        except ValueError:  # ausente ou inválido: padrão
            return padrao
        return valor if valor > 0 else padrao

    return (
        _valor("ENTREGA_ZIP_MAX_BYTES", LIMITE_ZIP_BYTES),
        _valor("ENTREGA_ZIP_MAX_ARQUIVOS", LIMITE_ZIP_ARQUIVOS),
    )


def _gib(n: int) -> str:
    return f"{n / 1024**3:.1f}".replace(".", ",")


def mensagem_zip_grande(limite: int) -> str:
    return (
        f"ZIP grande demais depois de descompactado (passa de {_gib(limite)} GiB). "
        "Costuma ser pasta .venv, node_modules ou dados dentro do zip: use 'entrega empacotar', "
        "que deixa isso de fora, e coloque a base num link. "
        "Para aumentar: variável ENTREGA_ZIP_MAX_BYTES."
    )


def mensagem_zip_arquivos(quantidade: int, limite: int) -> str:
    return (
        f"ZIP com arquivos demais ({quantidade}, teto {limite}). "
        "Costuma ser pasta .venv, node_modules ou dados dentro do zip: use 'entrega empacotar', "
        "que deixa isso de fora, e coloque a base num link. "
        "Para aumentar: variável ENTREGA_ZIP_MAX_ARQUIVOS."
    )


def candidatos(nomes: list[str], glob: str | None) -> list[str]:
    """Nomes que o `arquivo:` da base (ou, sem ele, os formatos suportados) aceitam."""
    padrao = glob.replace(chr(92), "/") if glob else None
    if padrao:
        return [
            nome
            for nome in nomes
            if fnmatchcase(nome, padrao)
            or ("/" not in padrao and fnmatchcase(PurePosixPath(nome).name, padrao))
            or (padrao.startswith("**/") and fnmatchcase(nome, padrao[3:]))
        ]
    return [nome for nome in nomes if PurePosixPath(nome).suffix.lower() in EXTENSOES]


def selecionar_nome(nomes: list[str], glob: str | None) -> str:
    achados = candidatos(nomes, glob)
    if not achados:
        raise ErroFonte(
            f"Nenhum arquivo encontrado para {glob or 'os formatos suportados'}."
        )
    if len(achados) > 1:
        # Escolha documentada: falhar em vez de pegar o primeiro. A mensagem lista
        # todos os achados (até 10) para o professor saber o que ajustar.
        ordenados = sorted(achados)
        exemplos = ", ".join(ordenados[:10])
        if len(ordenados) > 10:
            exemplos += f" (+{len(ordenados) - 10})"
        raise ErroFonte(
            f"Mais de um arquivo corresponde a {glob or 'formatos suportados'}: {exemplos}. "
            "Use um padrão mais específico (ex.: '**/nome.csv' ou a subpasta) ou ajuste 'arquivo' no entrega.yaml."
        )
    return achados[0]


def _copiar_limitado(entrada, saida, restante: int) -> int:
    """Copia contando os bytes reais; estoura a cota mesmo se o ZIP declarar menos."""
    while bloco := entrada.read(_BLOCO_ZIP):
        restante -= len(bloco)
        if restante < 0:
            raise ErroFonte("ZIP grande demais depois de descompactado (> 2 GiB).")
        saida.write(bloco)
    return restante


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
            limite_bytes, limite_arquivos = limites_zip()
            membros = zipado.infolist()
            if len(membros) > limite_arquivos:
                raise ErroFonte(mensagem_zip_arquivos(len(membros), limite_arquivos))
            if sum(m.file_size for m in membros) > limite_bytes:
                raise ErroFonte(mensagem_zip_grande(limite_bytes))
            restante = limite_bytes
            vistos: set[Path] = set()
            for membro in membros:
                destino = _destino(raiz, membro)
                if destino in vistos:
                    raise ErroFonte(f"Entrada ZIP repetida: {membro.filename!r}.")
                vistos.add(destino)
                if membro.is_dir():
                    destino.mkdir(parents=True, exist_ok=True)
                    continue
                destino.parent.mkdir(parents=True, exist_ok=True)
                with zipado.open(membro) as entrada, destino.open("xb") as saida:
                    restante = _copiar_limitado(entrada, saida, restante)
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
            limite_bytes, limite_arquivos = limites_zip()
            todos = zipado.infolist()
            if len(todos) > limite_arquivos:
                raise ErroFonte(mensagem_zip_arquivos(len(todos), limite_arquivos))
            if sum(m.file_size for m in todos) > limite_bytes:
                raise ErroFonte(mensagem_zip_grande(limite_bytes))
            membros = [
                m
                for m in todos
                if not m.is_dir() and not m.filename.startswith("__MACOSX/")
            ]
            nome = selecionar_nome([m.filename for m in membros], glob)
            membro = zipado.getinfo(nome)
            destino = _destino(temporario, membro)
            destino.parent.mkdir(parents=True, exist_ok=True)
            with zipado.open(membro) as entrada, destino.open("xb") as saida:
                _copiar_limitado(entrada, saida, limite_bytes)
            return destino
    except (BadZipFile, RuntimeError, OSError, NotImplementedError) as erro:
        raise ErroFonte(f"Não foi possível ler {origem.name}: {erro}") from erro
