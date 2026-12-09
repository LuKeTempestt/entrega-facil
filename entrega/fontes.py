"""Fallback de fontes na ordem declarada no manifesto."""

from collections.abc import Iterator
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from entrega import cache
from entrega.arquivos import selecionar_arquivo
from entrega.erros import BaseInacessivel, ErroFonte, ErroManifesto
from entrega.manifesto import Base, Fonte, caminho_interno


def _local(origem: Path, base: Base, sha256: str | None) -> Path:
    if origem.is_file() and origem.suffix.lower() != ".zip":
        cache.verificar(origem, sha256)
        return origem
    # Uma pasta sem ZIP não precisa de cache nem de escrita para localizar seus dados.
    if not origem.exists():
        raise ErroFonte(f"Arquivo ou pasta não encontrado: {origem}.")
    with cache.temporario() as pasta:
        arquivo = selecionar_arquivo(origem, base.arquivo, pasta)
        cache.verificar(arquivo, sha256)
        return cache.guardar(arquivo) if arquivo.is_relative_to(pasta) else arquivo


def _resolver(
    fonte: Fonte, base: Base, raiz: Path, sha256: str | None, *, revalidar: bool = False
) -> Path:
    if fonte.caminho is not None:
        return _local(caminho_interno(raiz, fonte.caminho), base, sha256)
    endereco = fonte.kaggle or fonte.url or ""
    chave = repr((fonte.kaggle is not None, endereco, base.arquivo, sha256))
    offline = cache.modo_offline()
    existente = cache.buscar(chave) if offline or not revalidar else None
    if existente is not None:
        try:
            cache.verificar(existente, sha256)
        except ErroFonte:
            existente = None
        if existente is not None:
            return existente
    if offline:
        raise ErroFonte(
            "A fonte remota ainda não está no cache. Prepare a entrega com rede primeiro."
        )
    from entrega.remotas import baixar_kaggle, baixar_url, pasta_drive

    with cache.temporario() as pasta:
        destino = pasta / "download"
        destino.mkdir()
        if fonte.kaggle is not None:
            origem = baixar_kaggle(endereco, destino)
        else:
            origem = (
                baixar_url(endereco, destino, arquivo=base.arquivo)
                if pasta_drive(endereco)
                else baixar_url(endereco, destino)
            )
        arquivo = selecionar_arquivo(origem, base.arquivo, pasta / "extraido")
        cache.verificar(arquivo, sha256)
        return cache.guardar(arquivo, chave)


def resolver(base: Base, raiz: Path, override: str | None = None) -> Path:
    """Retorna um arquivo utilizável ou agrega as falhas das fontes."""
    if override is not None:
        try:
            if not override.strip():
                raise ErroFonte("O valor da substituição está vazio.")
            if override.startswith(("http://", "https://")):
                return _resolver(Fonte(url=override), base, raiz, None)
            caminho = Path(override).expanduser()
            return _local((raiz / caminho).resolve(), base, None)
        except (ErroFonte, ErroManifesto, OSError, ValueError) as erro:
            raise BaseInacessivel(
                f"Base {base.nome!r}, substituição inválida: {erro}"
            ) from erro

    falhas = []
    for resultado in tentar_fontes(base, raiz):
        if isinstance(resultado, Path):
            return resultado
        falhas.append(resultado)
    raise BaseInacessivel(f"Base {base.nome!r} inacessível: " + " | ".join(falhas))


def tentar_fontes(
    base: Base, raiz: Path, *, revalidar: bool = False
) -> Iterator[Path | str]:
    """Percorre as fontes em ordem, retornando o arquivo ou o diagnóstico de cada uma."""
    for fonte in base.fontes:
        try:
            yield _resolver(fonte, base, raiz, base.sha256, revalidar=revalidar)
        except (ErroFonte, ErroManifesto, OSError, ValueError) as erro:
            rotulo = fonte.kaggle or fonte.caminho or urlsplit(fonte.url or "").hostname
            yield f"{rotulo}: {erro}"


def normalizar_url_dados(url: str) -> tuple[str, str | None]:
    """Converte páginas de arquivos de dados em URLs de download."""
    partes = urlsplit(url)
    host = partes.hostname or ""
    segmentos = partes.path.strip("/").split("/")
    if (
        host == "docs.google.com"
        and len(segmentos) == 4
        and segmentos[:2] == ["spreadsheets", "d"]
        and segmentos[3] == "edit"
    ):
        query = dict(parse_qsl(partes.query))
        gid = query.get("gid", dict(parse_qsl(partes.fragment)).get("gid"))
        parametros = {"format": "csv"}
        if gid is not None:
            parametros["gid"] = gid
        if "resourcekey" in query:
            parametros["resourcekey"] = query["resourcekey"]
        csv_url = urlunsplit(
            partes._replace(
                path=f"/spreadsheets/d/{segmentos[2]}/export",
                query=urlencode(parametros),
                fragment="",
            )
        )
        return csv_url, "planilha.csv"
    if host == "huggingface.co":
        marcador = 3 if segmentos[0] in {"datasets", "spaces"} else 2
        if len(segmentos) >= marcador + 3 and segmentos[marcador] == "blob":
            segmentos[marcador] = "resolve"
            return urlunsplit(
                partes._replace(path="/" + "/".join(segmentos), fragment="")
            ), None
    if (
        host in {"zenodo.org", "www.zenodo.org", "sandbox.zenodo.org"}
        and len(segmentos) == 2
        and segmentos[0] in {"record", "records"}
    ):
        raise ErroFonte(
            "O link do Zenodo é a página de um registro. Abra a seção Files e copie o link de download do arquivo desejado."
        )
    if host == "1drv.ms":
        raise ErroFonte(
            "Use a URL direta de download no OneDrive. O link curto 1drv.ms abre a página de compartilhamento."
        )
    return url, None
