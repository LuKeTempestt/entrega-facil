"""Leitura da lista de entregas e obtenção do código de cada aluno.

Aceita: arquivo .txt/.csv com links (GitHub, Google Drive, link direto para .zip)
ou caminhos locais; pasta com .zip; pasta com subpastas (uma por aluno); um .zip.
"""

from __future__ import annotations

import csv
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
PRAZO_DOWNLOAD_S = 3600  # prazo total alto (o .zip da turma numa rede lenta demora)
_BLOCO_DOWNLOAD = 1024 * 1024
IGNORAR_COPIA = shutil.ignore_patterns(".venv*", "__pycache__", ".git", "node_modules", ".ipynb_checkpoints")


class EntregaInacessivel(Exception):
    """Não foi possível obter o código da entrega."""


@dataclass
class ItemLista:
    ident: str  # nome do aluno ou rótulo derivado do link/arquivo
    origem: str  # link ou caminho


# --------------------------------------------------------------------------- lista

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


def _linhas_txt(arq: Path) -> list[ItemLista]:
    itens = []
    for linha in arq.read_text(encoding="utf-8-sig").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        partes = [p.strip() for p in re.split(r"\t|;|,(?=\s*(?:https?://|[A-Za-z]:\\|/|\.))", linha, maxsplit=1)]
        if len(partes) == 2 and partes[1]:
            itens.append(ItemLista(partes[0], partes[1]))
        else:
            itens.append(ItemLista(_rotulo(linha), linha))
    return itens


def _linhas_csv(arq: Path) -> list[ItemLista]:
    texto = arq.read_text(encoding="utf-8-sig")
    try:
        dialeto = csv.Sniffer().sniff(texto[:4096], delimiters=",;\t")
    except csv.Error:
        dialeto = csv.excel
    linhas = list(csv.reader(texto.splitlines(), dialeto))
    if not linhas:
        return []
    cab = [c.strip().lower() for c in linhas[0]]
    col_link = next((i for i, c in enumerate(cab) if c in {"link", "url", "entrega", "repositorio", "repositório", "caminho"}), None)
    col_nome = next((i for i, c in enumerate(cab) if c in {"aluno", "nome", "estudante", "matricula", "matrícula"}), None)
    corpo = linhas[1:] if col_link is not None else linhas
    itens = []
    for lin in corpo:
        if not any(c.strip() for c in lin):
            continue
        if col_link is not None:
            link = lin[col_link].strip() if col_link < len(lin) else ""
        else:
            link = next((c.strip() for c in lin if re.match(r"https?://", c.strip())), lin[-1].strip())
        if not link:
            continue
        nome = lin[col_nome].strip() if col_nome is not None and col_nome < len(lin) else _rotulo(link)
        itens.append(ItemLista(nome or _rotulo(link), link))
    return itens


def ler_lista(lista: Path | str) -> list[ItemLista]:
    p = Path(lista)
    if p.is_dir():
        if (p / "entrega.yaml").exists():
            return [ItemLista(p.name, str(p))]
        itens = [ItemLista(z.stem, str(z)) for z in sorted(p.glob("*.zip"))]
        itens += [
            ItemLista(d.name, str(d))
            for d in sorted(p.iterdir())
            if d.is_dir() and not d.name.startswith((".", "_"))
        ]
        return itens
    if p.suffix.lower() == ".zip":
        return [ItemLista(p.stem, str(p))]
    if p.suffix.lower() == ".csv":
        return _linhas_csv(p)
    if p.exists():
        return _linhas_txt(p)
    raise FileNotFoundError(f"Lista de entregas não encontrada: {p}")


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


def obter(item: ItemLista, destino: Path) -> Path:
    """Coloca o código da entrega em `destino` (cópia descartável) e devolve a raiz."""
    if destino.exists():
        remover(destino)
    destino.mkdir(parents=True)
    o = item.origem.strip()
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
            shutil.copytree(p, destino, dirs_exist_ok=True, ignore=IGNORAR_COPIA)
        else:
            extrair_zip(p, destino)
    return _achar_raiz(destino)
