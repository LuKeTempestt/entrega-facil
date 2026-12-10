"""Obtenção do código de UMA entrega: o .zip do aluno, a pasta dele ou um link
(GitHub, Google Drive ou .zip na web). O professor repete o comando para o próximo aluno.
"""

from __future__ import annotations

import re
import shutil
import stat
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from entrega import arquivos

from ._processo import ambiente_base, executar, remover

LIMITE_DOWNLOAD_BYTES = 2 * 1024**3  # 2 GiB recebidos por download da coleta
INATIVIDADE_DOWNLOAD_S = 60  # sem receber bytes por esse tempo: desiste
PRAZO_DOWNLOAD_S = 3600  # prazo total alto (um .zip grande numa rede lenta demora)
_BLOCO_DOWNLOAD = 1024 * 1024
IGNORAR_COPIA = shutil.ignore_patterns(".venv*", "__pycache__", ".git", "node_modules", ".ipynb_checkpoints")


class EntregaInacessivel(Exception):
    """Não foi possível obter o código da entrega."""


@dataclass
class Entrega:
    ident: str  # nome do .zip/pasta (sem extensão) ou rótulo derivado do link
    origem: str  # link ou caminho


def _rotulo(origem: str) -> str:
    o = origem.rstrip("/")
    github = re.match(
        r"https?://(?:www\.)?github\.com/([^/#?]+)/([^/#?]+)"
        r"(?:/(?:tree|blob)/[^/#?]+/([^?#]+))?",
        o,
        re.IGNORECASE,
    )
    if github:
        dono, repo, caminho = github.groups()
        raiz = f"{dono}/{repo.removesuffix('.git')}"
        return f"{raiz}/{caminho.rstrip('/')}" if caminho else raiz
    m = re.search(r"(?:/d/|/folders/|[?&]id=)([\w-]+)", o)
    if "drive.google.com" in o and m:
        return f"drive-{m.group(1)[:10]}"
    return Path(o.split("?")[0]).stem or o


def entrega_unica(entrega: str) -> Entrega:
    """UM .zip, UMA pasta de aluno (sempre 1 entrega) ou UM link.

    Erro de uso (caminho inexistente, arquivo que não é .zip) levanta
    FileNotFoundError/ValueError antes de criar qualquer relatório.
    """
    url = entrega.strip()
    if re.match(r"https?://", url, re.IGNORECASE):
        return Entrega(_rotulo(url), url)
    # Caminho local exatamente como recebido: " trabalho.zip" e "trabalho.zip" são alunos diferentes.
    o = entrega
    p = Path(o).expanduser()
    if not p.exists():
        raise FileNotFoundError(f"Arquivo ou pasta não encontrado: {o}")
    if p.is_dir():
        return Entrega(p.resolve().name, str(p))
    if p.suffix.lower() == ".zip":
        return Entrega(p.stem, str(p))
    raise ValueError(f"{p.name} não é um .zip. Informe o .zip do aluno, a pasta dele ou um link.")


# --------------------------------------------------------------------------- obtenção

def extrair_zip(arq: Path, destino: Path) -> None:
    """Extrai com proteção contra zip-slip, links simbólicos e zip-bomba."""
    destino.mkdir(parents=True, exist_ok=True)
    raiz = destino.resolve()
    try:
        zf = zipfile.ZipFile(arq)
    except zipfile.BadZipFile as exc:
        raise EntregaInacessivel(f"Arquivo .zip inválido: {arq.name}") from exc
    with zf:
        limite_bytes, limite_arquivos = arquivos.limites_zip()
        membros = zf.infolist()
        if len(membros) > limite_arquivos:
            raise EntregaInacessivel(arquivos.mensagem_zip_arquivos(len(membros), limite_arquivos))
        if sum(m.file_size for m in membros) > limite_bytes:
            raise EntregaInacessivel(arquivos.mensagem_zip_grande(limite_bytes))
        restante, vistos = limite_bytes, set()
        for m in membros:
            if stat.S_ISLNK(m.external_attr >> 16):
                continue
            alvo = (destino / m.filename).resolve()
            if not alvo.is_relative_to(raiz):
                raise EntregaInacessivel(f"Zip com caminho perigoso: {m.filename!r}")
            if alvo in vistos:
                raise EntregaInacessivel(f"Zip com entrada repetida: {m.filename!r}")
            vistos.add(alvo)
            if m.is_dir():
                alvo.mkdir(parents=True, exist_ok=True)
                continue
            alvo.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(m) as src, open(alvo, "wb") as dst:
                while bloco := src.read(1024 * 1024):
                    restante -= len(bloco)
                    if restante < 0:
                        raise EntregaInacessivel(arquivos.mensagem_zip_grande(limite_bytes))
                    dst.write(bloco)


def _baixar(url: str, arq: Path) -> Path:
    """Baixa com teto de bytes, prazo de INATIVIDADE e prazo total; sem parciais."""
    req = urllib.request.Request(url, headers={"User-Agent": "entrega-avaliador"})
    inicio = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=INATIVIDADE_DOWNLOAD_S) as resp, open(arq, "wb") as f:
            anunciado = resp.headers.get("Content-Length")
            if anunciado and anunciado.isdigit() and int(anunciado) > LIMITE_DOWNLOAD_BYTES:
                raise EntregaInacessivel(
                    f"Download grande demais ({int(anunciado):,} bytes anunciados, teto 2 GiB): {url}"
                )
            recebidos = 0
            while bloco := resp.read(_BLOCO_DOWNLOAD):
                recebidos += len(bloco)
                if recebidos > LIMITE_DOWNLOAD_BYTES:
                    raise EntregaInacessivel(f"Download passou de 2 GiB: {url}")
                if time.monotonic() - inicio > PRAZO_DOWNLOAD_S:
                    raise EntregaInacessivel(
                        f"Download passou do prazo total de {PRAZO_DOWNLOAD_S // 60} min: {url}"
                    )
                f.write(bloco)
    except EntregaInacessivel:
        arq.unlink(missing_ok=True)
        raise
    except TimeoutError as exc:
        arq.unlink(missing_ok=True)
        raise EntregaInacessivel(
            f"Download parado: sem receber dados por {INATIVIDADE_DOWNLOAD_S} s ({url})."
        ) from exc
    except OSError as exc:
        arq.unlink(missing_ok=True)
        raise EntregaInacessivel(f"Falha ao baixar {url}: {exc}") from exc
    return arq


def _git_clone(url: str, destino: Path) -> None:
    m = re.match(r"(https?://github\.com/[^/]+/[^/#?]+?)(?:\.git)?(?:/tree/([^/]+)(?:/(.*))?)?/?$", url)
    if not m:
        raise EntregaInacessivel(f"Link do GitHub não reconhecido: {url}")
    repo, ramo, sub = m.groups()
    alvo = destino / "_repo" if sub else destino
    cmd = ["git", "clone", "--depth", "1", "--quiet"]
    if ramo:
        cmd += ["--branch", ramo]
    env = ambiente_base({"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"})
    s = executar([*cmd, repo + ".git", str(alvo)], env=env, timeout=300)
    if s.returncode != 0:
        raise EntregaInacessivel(f"Não consegui clonar {repo} (privado, inexistente ou sem internet).\n{s.stderr.strip()}")
    if sub:
        shutil.move(str(alvo / sub), str(destino / "codigo"))
        shutil.rmtree(alvo, ignore_errors=True)


def _drive(url: str, destino: Path) -> None:
    if "/folders/" in url:
        try:
            import gdown  # type: ignore[import-not-found]
        except ImportError as exc:
            raise EntregaInacessivel(
                "Link de PASTA do Drive: instale `gdown` (pip install gdown) ou peça ao aluno um .zip / link de arquivo."
            ) from exc
        if not gdown.download_folder(url, output=str(destino), quiet=True):
            raise EntregaInacessivel("Não consegui baixar a pasta do Drive (está compartilhada como 'qualquer pessoa com o link'?).")
        return
    m = re.search(r"/d/([\w-]+)", url) or re.search(r"[?&]id=([\w-]+)", url)
    if not m:
        raise EntregaInacessivel(f"Link do Drive não reconhecido: {url}")
    arq = _baixar(f"https://drive.usercontent.google.com/download?id={m.group(1)}&export=download&confirm=t", destino / "_drive.bin")
    _abrir_baixado(arq, destino)


def _abrir_baixado(arq: Path, destino: Path) -> None:
    if zipfile.is_zipfile(arq):
        extrair_zip(arq, destino)
        arq.unlink()
        return
    cabeca = arq.read_bytes()[:512].lower()
    arq.unlink()
    if b"<html" in cabeca or b"<!doctype" in cabeca:
        raise EntregaInacessivel("O link devolveu uma página HTML, não um arquivo (privado ou exige login?).")
    raise EntregaInacessivel("O link não aponta para um .zip com o código.")


def _achar_raiz(pasta: Path) -> Path:
    """Desce até a pasta com entrega.yaml (zips costumam ter uma pasta-mãe)."""
    for prof in range(4):
        for cand in sorted(pasta.glob("/".join(["*"] * prof) + ("/" if prof else "") + "entrega.y*ml")):
            if ".venv" not in cand.parts and "__MACOSX" not in cand.parts:
                return cand.parent
    atual = pasta
    while True:
        filhos = [f for f in atual.iterdir() if f.name not in {"__MACOSX"} and not f.name.startswith(".")]
        if len(filhos) == 1 and filhos[0].is_dir():
            atual = filhos[0]
        else:
            return atual


def _ignorar_saida(origem: Path, fora: Path):
    """`entrega avaliar . --saida dados/relatorio`: só a subárvore exata da saída fica fora da cópia."""
    fora = fora.resolve()
    if not fora.is_relative_to(origem.resolve()) or fora == origem.resolve():
        return IGNORAR_COPIA

    def ignorar(pasta, nomes):
        ignorados = set(IGNORAR_COPIA(pasta, nomes))
        if Path(pasta).resolve() == fora.parent:
            ignorados.add(fora.name)
        return ignorados

    return ignorar


def obter(item: Entrega, destino: Path, fora: Path | None = None) -> Path:
    """Coloca o código da entrega em `destino` (cópia descartável) e devolve a raiz.

    `fora`: pasta do relatório, que pode estar dentro da pasta do aluno e não entra na cópia.
    """
    if destino.exists():
        remover(destino)
    destino.mkdir(parents=True)
    o = item.origem.strip() if re.match(r"\s*https?://", item.origem, re.IGNORECASE) else item.origem
    if re.match(r"https?://(www\.)?github\.com/", o):
        _git_clone(o, destino)
    elif "drive.google.com" in o:
        _drive(o, destino)
    elif re.match(r"https?://", o):
        _abrir_baixado(_baixar(o, destino / "_baixado.bin"), destino)
    else:
        p = Path(o).expanduser()
        if not p.exists():
            raise EntregaInacessivel(f"Caminho não existe: {p}")
        if p.is_dir():
            shutil.copytree(p, destino, dirs_exist_ok=True, ignore=_ignorar_saida(p, fora or destino))
        else:
            extrair_zip(p, destino)
    return _achar_raiz(destino)
