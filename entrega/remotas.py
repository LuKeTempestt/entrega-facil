"""Downloads de arquivos e resolução de URLs de provedores."""

import ssl
from concurrent.futures import ThreadPoolExecutor
from email.message import Message
from functools import cache
from math import isfinite
from os import environ
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit, urlunsplit

import anyio
import httpx2
import truststore
from anyio.lowlevel import checkpoint
from entrega.arquivos import selecionar_nome
from entrega.erros import ErroFonte
from entrega.fontes import normalizar_url_dados
from entrega.portabilidade import nome_reservado

_TETO_BYTES = "ENTREGA_DOWNLOAD_MAX_BYTES"
_TETO_TEMPO = "ENTREGA_DOWNLOAD_TIMEOUT"
_TETO_INATIVIDADE = "ENTREGA_DOWNLOAD_IDLE_TIMEOUT"


class _LimiteDownload(ErroFonte):
    """O download excedeu o orçamento configurado."""


class _ErroTLS(ErroFonte):
    """Falha no certificado ou no proxy da rede."""


@cache
def configurar_tls() -> None:
    """Usa as autoridades confiáveis do sistema antes de carregar os SDKs."""
    truststore.inject_into_ssl()


def _falha_tls(erro: BaseException) -> bool:
    while erro is not None:
        if isinstance(erro, (ssl.SSLError, httpx2.ProxyError)) or type(
            erro
        ).__name__ in {"SSLError", "ProxyError"}:
            return True
        if any(
            indicio in str(erro).lower()
            for indicio in (
                "certificate_verify_failed",
                "certificate verify failed",
                "sslcertverificationerror",
                "sslerror",
                "proxyerror",
            )
        ):
            return True
        erro = erro.__cause__ or erro.__context__
    return False


def _mensagem_tls(provedor: str) -> str:
    return (
        f"{provedor}: falha no certificado HTTPS ou no proxy da rede. "
        "Confirme o proxy e a autoridade certificadora confiável com a TI."
    )


def _parametro(url: str, nome: str, valor: str) -> str:
    partes = urlsplit(url)
    parametros = [
        (chave, item) for chave, item in parse_qsl(partes.query) if chave != nome
    ]
    return urlunsplit(
        partes._replace(query=urlencode([*parametros, (nome, valor)]), fragment="")
    )


def _basename(nome: str) -> str:
    return nome.replace(chr(92), "/").rsplit("/", 1)[-1]


def _nome_download(resposta: httpx2.Response, sugerido: str | None) -> str:
    mensagem = Message()
    mensagem["Content-Disposition"] = resposta.headers.get("content-disposition", "")
    nome = _basename(mensagem.get_filename() or sugerido or unquote(resposta.url.path))
    if not nome or nome in {".", ".."} or nome_reservado(nome):
        return "dados"
    return nome


def _limites() -> tuple[int, float, float]:
    try:
        maximo = int(environ.get(_TETO_BYTES, str(2 * 1024**3)))
        prazo = float(environ.get(_TETO_TEMPO, "3600"))
        inatividade = float(environ.get(_TETO_INATIVIDADE, "60"))
    except ValueError as erro:
        raise ErroFonte(
            f"Informe limites positivos em {_TETO_BYTES}, {_TETO_TEMPO} e {_TETO_INATIVIDADE}."
        ) from erro
    if maximo <= 0 or any(not isfinite(p) or p <= 0 for p in (prazo, inatividade)):
        raise ErroFonte(
            f"Informe limites positivos e finitos em {_TETO_BYTES}, {_TETO_TEMPO} e {_TETO_INATIVIDADE}."
        )
    return maximo, prazo, inatividade


async def _baixar_http(url: str, pasta: Path, sugerido: str | None) -> Path:
    maximo, prazo, inatividade = _limites()
    parcial: Path | None = None
    try:
        with anyio.fail_after(prazo):
            contexto = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            cert, diretorio = environ.get("SSL_CERT_FILE"), environ.get("SSL_CERT_DIR")
            if cert or diretorio:
                contexto.load_verify_locations(cafile=cert, capath=diretorio)
            async with (
                httpx2.AsyncClient(
                    http2=True,
                    follow_redirects=True,
                    verify=contexto,
                    timeout=httpx2.Timeout(inatividade),
                    headers={"Accept-Encoding": "identity"},
                ) as cliente,
                cliente.stream("GET", url) as resposta,
            ):
                resposta.raise_for_status()
                declarado = resposta.headers.get("content-length", "")
                if (
                    declarado.isascii()
                    and declarado.isdecimal()
                    and int(declarado) > maximo
                ):
                    raise _LimiteDownload(
                        f"Download excede o limite de {maximo} bytes ({_TETO_BYTES})."
                    )
                if "text/html" in resposta.headers.get("content-type", "").lower():
                    raise ErroFonte(
                        "O link retornou uma página HTML. Confira a permissão e use um link de download."
                    )
                destino = pasta / _nome_download(resposta, sugerido)
                recebidos = 0
                with NamedTemporaryFile(
                    dir=pasta, prefix=".download-", suffix=".part", delete=False
                ) as saida:
                    parcial = Path(saida.name)
                    blocos = resposta.aiter_bytes()
                    while True:
                        with anyio.move_on_after(inatividade) as espera:
                            bloco = await anext(blocos, None)
                        if espera.cancelled_caught:
                            raise httpx2.ReadTimeout(
                                "Nenhum bloco recebido dentro do prazo de inatividade."
                            )
                        if bloco is None:
                            break
                        recebidos += len(bloco)
                        if recebidos > maximo:
                            raise _LimiteDownload(
                                f"Download excede o limite de {maximo} bytes ({_TETO_BYTES})."
                            )
                        saida.write(bloco)
                        await checkpoint()
        parcial.replace(destino)
        return destino
    except TimeoutError as erro:
        raise _LimiteDownload(
            f"Download excedeu o prazo total de {prazo:g} s. Aumente {_TETO_TEMPO} se necessário."
        ) from erro
    except httpx2.TimeoutException as erro:
        raise _LimiteDownload(
            f"Download excedeu o prazo de inatividade de {inatividade:g} s. "
            f"Aumente {_TETO_INATIVIDADE} se necessário."
        ) from erro
    except httpx2.HTTPStatusError as erro:
        raise ErroFonte(
            f"Servidor respondeu com HTTP {erro.response.status_code}."
        ) from erro
    except (httpx2.HTTPError, httpx2.InvalidURL, ssl.SSLError) as erro:
        if _falha_tls(erro):
            raise _ErroTLS(_mensagem_tls("Download")) from erro
        raise ErroFonte(f"Falha no download ({type(erro).__name__}).") from erro
    finally:
        if parcial is not None:
            parcial.unlink(missing_ok=True)


def baixar_http(url: str, pasta: Path, sugerido: str | None = None) -> Path:
    """Limita o tempo sem progresso e o prazo total da transferência HTTP."""
    # A thread permite chamar a API síncrona também de notebooks com loop ativo.
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(anyio.run, _baixar_http, url, pasta, sugerido).result()


def baixar_kaggle(handle: str, pasta: Path) -> Path:
    configurar_tls()
    import kagglehub
    from kagglehub.exceptions import CredentialError, UnauthenticatedError
    from requests.exceptions import RequestException

    partes = urlsplit(handle)
    segmentos = partes.path.strip("/").split("/")
    competicao = (
        partes.hostname in {"kaggle.com", "www.kaggle.com"}
        and len(segmentos) >= 2
        and segmentos[0] == "competitions"
    )
    if competicao:
        handle = segmentos[1]
    elif (
        partes.hostname in {"kaggle.com", "www.kaggle.com"}
        and segmentos[0] == "datasets"
    ):
        handle = "/".join(segmentos[1:])
    try:
        baixar = (
            kagglehub.competition_download if competicao else kagglehub.dataset_download
        )
        return Path(baixar(handle, output_dir=str(pasta / "kaggle")))
    except (
        CredentialError,
        UnauthenticatedError,
        RequestException,
        OSError,
        ValueError,
    ) as erro:
        if _falha_tls(erro):
            raise _ErroTLS(_mensagem_tls("Kaggle")) from erro
        resposta = getattr(erro, "response", None)
        status = getattr(resposta, "status_code", None)
        falta_login = isinstance(erro, (CredentialError, UnauthenticatedError))
        if competicao and (
            falta_login or status in {401, 403, 404} or "rules" in str(erro).lower()
        ):
            detalhe = (
                "Abra a competição no Kaggle, entre na sua conta e aceite as regras. "
                "Configure KAGGLE_API_TOKEN ou ~/.kaggle/access_token para usar a mesma conta."
            )
        elif falta_login or status in {401, 403, 404}:
            detalhe = (
                "Confira o identificador e a permissão. Para bases privadas ou que exigem aceite, "
                "aceite os termos no Kaggle e configure KAGGLE_API_TOKEN ou ~/.kaggle/access_token."
            )
        else:
            detalhe = (
                "Confira o identificador, a conexão e a disponibilidade do Kaggle."
            )
        raise ErroFonte(
            f"Kaggle ({status or type(erro).__name__}). {detalhe}"
        ) from erro


def pasta_drive(url: str) -> bool:
    partes = urlsplit(url)
    return partes.hostname == "drive.google.com" and "folders" in partes.path.split("/")


def _drive_pasta(url: str, pasta: Path, arquivo: str | None) -> Path:
    import gdown

    itens = gdown.download_folder(
        url,
        output=str(pasta),
        quiet=True,
        use_cookies=False,
        timeout=(10, 30),
        skip_download=True,
    )
    por_nome = {item.path.replace(chr(92), "/"): item for item in itens}
    nome = selecionar_nome(list(por_nome), arquivo)
    nome_base = _basename(nome)
    if nome_base in {"", ".", ".."} or nome_reservado(nome_base):
        raise ErroFonte("A pasta do Drive contém um nome de arquivo inválido.")
    destino = pasta / nome_base
    gdown.download(
        id=por_nome[nome].id,
        output=str(destino),
        quiet=True,
        use_cookies=False,
        timeout=(10, 30),
    )
    return destino


def _drive(url: str, pasta: Path, arquivo: str | None) -> Path:
    configurar_tls()
    import gdown
    from gdown.exceptions import DownloadError
    from requests.exceptions import RequestException

    partes = urlsplit(url)
    segmentos = partes.path.strip("/").split("/")
    try:
        if "folders" in segmentos:
            return _drive_pasta(url, pasta, arquivo)
        identificador = dict(parse_qsl(partes.query)).get("id")
        if segmentos[:2] == ["file", "d"] and len(segmentos) >= 3:
            identificador = segmentos[2]
        if not identificador:
            raise ErroFonte(
                "Link do Drive sem ID de arquivo. Use o link de compartilhamento."
            )
        endereco = f"https://drive.google.com/uc?id={quote(identificador, safe='')}"
        resourcekey = dict(parse_qsl(partes.query)).get("resourcekey")
        if resourcekey:
            endereco = _parametro(endereco, "resourcekey", resourcekey)
        baixado = gdown.download(
            url=endereco,
            output=str(pasta) + "/",
            quiet=True,
            use_cookies=False,
            timeout=(10, 30),
        )
        if not baixado:
            raise ErroFonte("O Drive não retornou um arquivo para o link.")
        return Path(baixado)
    except (DownloadError, RequestException) as erro:
        if _falha_tls(erro):
            raise _ErroTLS(_mensagem_tls("Google Drive")) from erro
        raise ErroFonte(
            "Não foi possível baixar do Drive sem autenticação. Confira se qualquer pessoa com o link "
            "pode baixar o arquivo ou a pasta e se a cota do Drive está disponível. "
            "Para conteúdo privado, use um ZIP local ou configure outra fonte."
        ) from erro


def github_repositorio(url: str) -> str:
    partes = urlsplit(url)
    segmentos = partes.path.strip("/").split("/")
    if partes.hostname not in {"github.com", "www.github.com"} or len(
        segmentos
    ) not in {2}:
        raise ErroFonte(
            "Informe a URL de um repositório GitHub ou um arquivo ZIP da entrega."
        )
    dono, repo = segmentos
    repo = repo.removesuffix(".git")
    if not dono or not repo:
        raise ErroFonte("URL de repositório GitHub inválida.")
    return f"https://codeload.github.com/{dono}/{repo}/zip/HEAD"


def _github_blob(url: str, pasta: Path) -> Path:
    _, dono, repo, _, recurso = urlsplit(url).path.split("/", 4)
    bruto = f"https://raw.githubusercontent.com/{dono}/{repo}/{recurso}"
    try:
        return baixar_url(bruto, pasta)
    except (_LimiteDownload, _ErroTLS):
        raise
    except ErroFonte:
        # O endpoint GitHub resolve refs que contêm barras e faz o redirect de LFS.
        return _github_lfs(
            baixar_http(f"https://github.com/{dono}/{repo}/raw/{recurso}", pasta)
        )


def _github_lfs(arquivo: Path) -> Path:
    with arquivo.open("rb") as stream:
        ponteiro = stream.read(256)
    if ponteiro.startswith(b"version https://git-lfs.github.com/spec/v1"):
        raise ErroFonte(
            "O GitHub devolveu apenas um ponteiro LFS. Use o link blob ou media.githubusercontent.com."
        )
    return arquivo


def baixar_url(url: str, pasta: Path, *, arquivo: str | None = None) -> Path:
    partes = urlsplit(url)
    host = partes.hostname or ""
    if partes.scheme not in {"https", "http"} or not host:
        raise ErroFonte("Informe uma URL HTTP ou HTTPS válida.")
    url, nome_sugerido = normalizar_url_dados(url)
    segmentos = partes.path.strip("/").split("/")
    if host in {"kaggle.com", "www.kaggle.com"} and segmentos[0] in {
        "datasets",
        "competitions",
    }:
        return baixar_kaggle(url, pasta)
    if host == "drive.google.com":
        return _drive(url, pasta, arquivo)
    if host in {"www.github.com", "github.com"}:
        segmentos = partes.path.strip("/").split("/")
        if len(segmentos) >= 5 and segmentos[2] == "blob":
            return _github_blob(url, pasta)
        if len(segmentos) == 2:
            return baixar_http(github_repositorio(url), pasta, "repositorio.zip")
    if host in {"dropbox.com", "www.dropbox.com"}:
        return baixar_http(_parametro(url, "dl", "1"), pasta)
    if host == "onedrive.live.com" or host.endswith(".sharepoint.com"):
        return baixar_http(_parametro(url, "download", "1"), pasta)
    arquivo = baixar_http(url, pasta, nome_sugerido)
    if host == "raw.githubusercontent.com":
        segmentos = partes.path.split("/", 3)
        if len(segmentos) != 4:
            raise ErroFonte("Link raw do GitHub incompleto.")
        _, dono, repo, recurso = segmentos
        with arquivo.open("rb") as stream:
            ponteiro = stream.read(256)
        if ponteiro.startswith(b"version https://git-lfs.github.com/spec/v1"):
            return _github_lfs(
                baixar_http(
                    f"https://media.githubusercontent.com/media/{dono}/{repo}/{recurso}",
                    pasta,
                )
            )
    return arquivo
