"""Downloads de arquivos e resolução de URLs de provedores."""

from email.message import Message
from pathlib import Path
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit, urlunsplit

import gdown
import httpx2
import kagglehub
from gdown.exceptions import DownloadError
from kagglehub.exceptions import KaggleApiHTTPError
from requests.exceptions import RequestException

from entrega.arquivos import selecionar_nome
from entrega.erros import ErroFonte
from entrega.portabilidade import nome_reservado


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


def baixar_http(url: str, pasta: Path, sugerido: str | None = None) -> Path:
    try:
        with (
            httpx2.Client(
                http2=True,
                follow_redirects=True,
                timeout=httpx2.Timeout(30, connect=10),
            ) as cliente,
            cliente.stream("GET", url) as resposta,
        ):
            resposta.raise_for_status()
            tipo = resposta.headers.get("content-type", "")
            if "text/html" in tipo.lower():
                raise ErroFonte(
                    "O link retornou uma página HTML. Confira a permissão e use um link de download."
                )
            destino = pasta / _nome_download(resposta, sugerido)
            with destino.open("wb") as saida:
                for bloco in resposta.iter_bytes():
                    saida.write(bloco)
            return destino
    except httpx2.HTTPStatusError as erro:
        raise ErroFonte(
            f"Servidor respondeu com HTTP {erro.response.status_code}."
        ) from erro
    except (httpx2.HTTPError, httpx2.InvalidURL) as erro:
        raise ErroFonte(f"Falha no download ({type(erro).__name__}).") from erro


def baixar_kaggle(handle: str, pasta: Path) -> Path:
    if handle.startswith("https://www.kaggle.com/datasets/"):
        handle = urlsplit(handle).path.removeprefix("/datasets/").strip("/")
    try:
        return Path(
            kagglehub.dataset_download(handle, output_dir=str(pasta / "kaggle"))
        )
    except (KaggleApiHTTPError, RequestException, OSError, ValueError) as erro:
        resposta = getattr(erro, "response", None)
        status = getattr(resposta, "status_code", None)
        if status in {401, 403, 404} or isinstance(erro, OSError):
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
    if host in {"1drv.ms", "onedrive.live.com"} or host.endswith(".sharepoint.com"):
        return baixar_http(_parametro(url, "download", "1"), pasta)
    arquivo = baixar_http(url, pasta)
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
