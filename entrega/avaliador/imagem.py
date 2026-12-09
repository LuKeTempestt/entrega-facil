"""Imagem Docker do modo `--docker`, construída a partir do pacote INSTALADO.

Funciona igual para quem clonou o repositório e para quem instalou com
`uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega ...`
(ou git+https://..., pasta local):

1. o Dockerfile é dado do pacote (entrega/avaliador/docker/Dockerfile);
2. a imagem instala o wheel do próprio pacote:
   - instalação normal (wheel/git): reempacota a distribuição instalada
     (arquivos do RECORD + dist-info, com RECORD novo);
   - checkout/editable: `uv build --wheel` na raiz do código-fonte;
3. as CAs da máquina (proxy/antivírus que intercepta HTTPS) entram num
   contexto temporário, nunca no pacote.

A tag é `entrega-avaliador:<versão>-<hash>` (hash do pacote + CAs, também no
rótulo `entrega.fontes`): cada versão/instalação tem a sua imagem e só a constrói uma vez.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import re
import os
import shutil
import ssl
import sys
import tempfile
import zipfile
from importlib.metadata import Distribution, PackageNotFoundError, distribution
from pathlib import Path, PurePosixPath

from ._processo import comando_uv, executar

PREFIXO_IMAGEM = "entrega-avaliador"
_TAG_ATUAL: str | None = None
DOCKERFILE = Path(__file__).with_name("docker") / "Dockerfile"
_DIST_INFO_DESCARTE = {"RECORD", "INSTALLER", "REQUESTED", "direct_url.json", "uv_cache.json"}


def pasta_pacote() -> Path:
    import entrega

    return Path(entrega.__file__).resolve().parent


def _distribuicao() -> Distribution | None:
    try:
        return distribution("entrega")
    except PackageNotFoundError:
        return None


def _editavel(dist: Distribution) -> bool:
    try:
        dados = json.loads(dist.read_text("direct_url.json") or "{}")
    except ValueError:
        return False
    return bool((dados.get("dir_info") or {}).get("editable"))


def _arquivos_do_pacote(dist: Distribution) -> list:
    return [f for f in (dist.files or []) if PurePosixPath(str(f).replace("\\", "/")).parts[:1] == ("entrega",)]


_SUFIXOS_TEXTO = {".py", ".pyi", ".txt", ".md", ".toml", ".yaml", ".yml", ".json", ".cfg", ".ini",
                  ".html", ".css", ".js", ".csv", ".sh", ".cmd", ".bat", ".ps1", ".typed", ".crt", ".pem"}


def _bytes_para_hash(arq: Path) -> bytes:
    """Bytes do arquivo; em texto, CRLF vira LF.

    Assim o checkout no Windows (core.autocrlf=true) e o zip da tag geram a
    mesma impressão digital, logo a mesma tag. Binários entram crus.
    """
    dados = arq.read_bytes()
    if arq.suffix.lower() in _SUFIXOS_TEXTO or arq.name == "Dockerfile":
        dados = dados.replace(b"\r\n", b"\n")
    return dados


def impressao_digital(certs: Path | None = None) -> str:
    """Hash dos arquivos do pacote em uso (código + Dockerfile) e das CAs exportadas."""
    h = hashlib.sha256()
    if certs is not None and (certs / "sistema.crt").is_file():
        h.update(_bytes_para_hash(certs / "sistema.crt"))
    raiz = pasta_pacote()
    for arq in sorted(raiz.rglob("*")):
        if arq.is_file() and "__pycache__" not in arq.parts and arq.suffix != ".pyc":
            h.update(arq.relative_to(raiz).as_posix().encode())
            h.update(_bytes_para_hash(arq))
    dist = _distribuicao()
    h.update((dist.version if dist else "fonte").encode())
    return h.hexdigest()[:16]


def _hash_record(dados: bytes) -> str:
    return "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(dados).digest()).rstrip(b"=").decode()


def _reempacotar(dist: Distribution, destino: Path) -> Path:
    """Wheel a partir da distribuição instalada (sem precisar do código-fonte)."""
    arquivos = []
    dist_info = None
    for f in dist.files or []:
        rel = str(f).replace("\\", "/")
        partes = PurePosixPath(rel).parts
        if not partes or partes[0] == ".." or "__pycache__" in partes or rel.endswith(".pyc"):
            continue
        if partes[0].endswith(".dist-info"):
            dist_info = partes[0]
            if partes[-1] in _DIST_INFO_DESCARTE:
                continue
        elif partes[0] != "entrega":
            continue
        arquivos.append((rel, Path(dist.locate_file(f))))
    if not dist_info or not any(r.startswith("entrega/") for r, _ in arquivos):
        raise RuntimeError("A instalação do pacote entrega não lista seus arquivos (RECORD ausente).")
    whl = destino / f"entrega-{dist.version}-py3-none-any.whl"
    record = io.StringIO()
    linhas = csv.writer(record, lineterminator="\n")
    with zipfile.ZipFile(whl, "w", zipfile.ZIP_DEFLATED) as z:
        for rel, origem in arquivos:
            dados = origem.read_bytes()
            z.writestr(rel, dados)
            linhas.writerow([rel, _hash_record(dados), len(dados)])
        linhas.writerow([f"{dist_info}/RECORD", "", ""])
        z.writestr(f"{dist_info}/RECORD", record.getvalue())
    return whl


def _construir_da_fonte(raiz: Path, destino: Path) -> Path:
    s = executar([*comando_uv(), "build", "--wheel", "--quiet", "--out-dir", str(destino), str(raiz)], timeout=900)
    rodas = sorted(destino.glob("entrega-*.whl"))
    if s.returncode != 0 or not rodas:
        raise RuntimeError("Não consegui gerar o wheel do entrega com `uv build`:\n" + s.stderr[-3000:])
    return rodas[-1]


def obter_wheel(destino: Path) -> Path:
    """Wheel do pacote em uso: reempacota a instalação ou constrói do código-fonte."""
    destino.mkdir(parents=True, exist_ok=True)
    dist = _distribuicao()
    fonte = pasta_pacote().parent
    # Só reempacota se a instalação é o próprio pacote em uso (não um entrega antigo
    # instalado ao lado de um checkout rodado com python -m).
    instalado_de_verdade = (
        dist is not None
        and not _editavel(dist)
        and bool(_arquivos_do_pacote(dist))
        and Path(dist.locate_file("entrega")).resolve() == pasta_pacote()
    )
    if instalado_de_verdade:
        return _reempacotar(dist, destino)
    if (fonte / "pyproject.toml").is_file():
        return _construir_da_fonte(fonte, destino)
    raise RuntimeError("Não encontrei o pacote entrega instalado nem o código-fonte com pyproject.toml.")


def _exportar_cas(destino: Path) -> int:
    """CAs confiadas por esta máquina, para o uv da imagem passar por proxy/antivírus.

    Windows: lojas ROOT e CA. Linux/macOS: o pacote de CAs padrão do OpenSSL
    (onde ficam as CAs de empresa/universidade instaladas no sistema).
    """
    destino.mkdir(parents=True, exist_ok=True)
    pems: list[str] = []
    extra = os.environ.get("ENTREGA_CA_EXTRA")
    if extra and Path(extra).is_file():
        pems.append(Path(extra).read_text(encoding="utf-8", errors="ignore"))
    if sys.platform == "win32":
        for loja in ("ROOT", "CA"):
            for der, codificacao, _uso in ssl.enum_certificates(loja):
                if codificacao == "x509_asn":
                    pems.append(ssl.DER_cert_to_PEM_cert(der))
    else:
        cafile = ssl.get_default_verify_paths().cafile
        if cafile and Path(cafile).is_file():
            pems.append(Path(cafile).read_text(encoding="utf-8", errors="ignore"))
    if pems:
        # Um bloco por linha (arquivo sem \n final não gruda no seguinte), sem repetição
        # e em ordem fixa: o Windows lista as lojas em ordem variável, e o conteúdo
        # entra na impressão digital da imagem.
        texto = "\n".join(sorted({p.strip() for p in pems})) + "\n"
        (destino / "sistema.crt").write_text(texto, encoding="ascii", errors="ignore")
    return len(pems)


def montar_contexto(pasta: Path) -> Path:
    """Contexto de build: Dockerfile + wheel/ + certs/."""
    shutil.copy2(DOCKERFILE, pasta / "Dockerfile")
    obter_wheel(pasta / "wheel")
    if not (pasta / "certs").is_dir():
        _exportar_cas(pasta / "certs")
    return pasta


def nome_da_tag(impressao: str) -> str:
    """entrega-avaliador:<versão>-<hash>: versões/instalações diferentes não trocam a imagem uma da outra."""
    dist = _distribuicao()
    versao = re.sub(r"[^A-Za-z0-9_.-]", "-", dist.version if dist else "fonte")
    return f"{PREFIXO_IMAGEM}:{versao}-{impressao[:12]}"


def imagem_docker() -> str:
    """Tag da imagem desta instalação (construída por construir_imagem)."""
    if _TAG_ATUAL is None:
        return construir_imagem()
    return _TAG_ATUAL


def construir_imagem(forcar: bool = False, avisar=print) -> str:
    """Garante a imagem desta instalação e devolve a tag."""
    global _TAG_ATUAL
    with tempfile.TemporaryDirectory(prefix="entrega-imagem-") as tmp:
        contexto = Path(tmp)
        # As CAs entram na impressão digital: trocar de rede/antivírus gera outra imagem.
        _exportar_cas(contexto / "certs")
        impressao = impressao_digital(contexto / "certs")
        tag = nome_da_tag(impressao)
        atual = executar(
            ["docker", "image", "inspect", "--format", '{{ index .Config.Labels "entrega.fontes" }}', tag],
            timeout=30,
        )
        if not forcar and atual.returncode == 0 and atual.stdout.strip() == impressao:
            _TAG_ATUAL = tag
            return tag
        avisar(f"Construindo imagem {tag} (primeira vez desta versão; leva alguns minutos)...")
        montar_contexto(contexto)
        s = executar(
            ["docker", "build", "-t", tag, "--label", f"entrega.fontes={impressao}", str(contexto)],
            timeout=1800,
        )
    if s.estourou_tempo:
        raise RuntimeError("A construção da imagem Docker passou de 30 minutos (rede lenta?). Tente de novo.")
    if s.returncode != 0:
        raise RuntimeError("Falha ao construir a imagem Docker:\n" + ((s.stderr or "") + (s.stdout or ""))[-4000:])
    _TAG_ATUAL = tag
    return tag
