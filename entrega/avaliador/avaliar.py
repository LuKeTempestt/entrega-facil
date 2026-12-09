"""Orquestra a avaliação em lote: obter código → preparar → rodar → testes → relatório."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from . import executor
from ._processo import executar, remover, resumir_erro
from .coleta import EntregaInacessivel, ItemLista, ler_lista, obter
from .imagem import construir_imagem, imagem_docker
from .testes import ResultadoTestes, ler_junit, rodar_testes

GANCHOS = Path(__file__).with_name("_ganchos")
EXT_FIGURA = {".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp"}

STATUS_ROTULO = {
    "ok": "ok",
    "erro_dependencia": "erro de dependência",
    "base_inacessivel": "base inacessível",
    "timeout": "timeout",
    "erro_execucao": "erro de execução",
    "entrega_inacessivel": "código inacessível",
}


@dataclass
class Config:
    saida: Path
    timeout: float = 600
    testes: Path | None = None
    docker: bool = False
    cpus: str = "1"
    memoria: str = "2g"
    paralelo: int = 1
    dados: dict[str, str] = field(default_factory=dict)
    manter_ambientes: bool = False


@dataclass
class Registro:
    ident: str
    origem: str
    slug: str
    status: str = "erro_execucao"
    mensagem: str = ""
    aluno: str = ""
    matricula: str = ""
    duracao_s: float = 0.0  # execução do código do aluno
    preparo_s: float = 0.0  # obter código + ambiente + dados
    stdout: str = ""
    stderr: str = ""
    figuras: list[str] = field(default_factory=list)  # relativos à pasta do relatório
    saidas: list[str] = field(default_factory=list)  # relativos à raiz da entrega
    testes: ResultadoTestes | None = None
    isolamento: str = "uv"

    @property
    def status_rotulo(self) -> str:
        return STATUS_ROTULO.get(self.status, self.status)


def _slug(texto: str, usados: set[str]) -> str:
    base = re.sub(r"[^A-Za-z0-9._-]+", "-", texto).strip("-.").lower()[:48] or "entrega"
    slug, n = base, 2
    while slug in usados:
        slug, n = f"{base}-{n}", n + 1
    usados.add(slug)
    return slug


def _manifesto_basico(pasta: Path) -> dict:
    arq = next((p for p in (pasta / "entrega.yaml", pasta / "entrega.yml") if p.exists()), None)
    if not arq:
        return {}
    try:
        import yaml

        return yaml.safe_load(arq.read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001
        return {}


def _coletar_figuras(reg: Registro, codigo: Path, gerados: list[Path], pasta_fig: Path, cfg: Config) -> None:
    destino = cfg.saida / "figuras" / reg.slug
    candidatos: list[Path] = sorted(pasta_fig.glob("*.png")) if pasta_fig.exists() else []
    for p in gerados:
        p = Path(p)
        if p.suffix.lower() in EXT_FIGURA:
            candidatos.append(p)
        elif p.suffix == ".ipynb":
            candidatos += _figuras_notebook(p, pasta_fig)
        try:
            reg.saidas.append(p.relative_to(codigo).as_posix())
        except ValueError:
            reg.saidas.append(p.name)
    vistos: set[str] = set()  # mesma imagem salva pelo aluno e capturada no plt.show()
    for i, p in enumerate(candidatos):
        if not p.exists() or p.stat().st_size == 0:
            continue
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if digest in vistos:
            continue
        vistos.add(digest)
        nome = f"{i:02d}_{p.name}"
        destino.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, destino / nome)
        reg.figuras.append((destino / nome).relative_to(cfg.saida).as_posix())


def _figuras_notebook(nb: Path, pasta_fig: Path) -> list[Path]:
    import base64

    try:
        dados = json.loads(nb.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    achadas = []
    for ci, cel in enumerate(dados.get("cells", [])):
        for oi, out in enumerate(cel.get("outputs", []) or []):
            png = (out.get("data") or {}).get("image/png")
            if png:
                pasta_fig.mkdir(parents=True, exist_ok=True)
                arq = pasta_fig / f"nb_celula{ci:03d}_{oi}.png"
                arq.write_bytes(base64.b64decode("".join(png) if isinstance(png, list) else png))
                achadas.append(arq)
    return achadas


# --------------------------------------------------------------------------- modo uv

def _avaliar_uv(reg: Registro, codigo: Path, trabalho: Path, cfg: Config) -> None:
    pasta_fig = trabalho / "figuras"
    t0 = time.monotonic()
    try:
        preparo = executor.preparar(codigo, dados=cfg.dados, venv=trabalho / "venv")
    except executor.BaseInacessivel as exc:
        reg.status, reg.mensagem, reg.stderr = "base_inacessivel", _primeira(exc), str(exc)
        return
    except executor.ErroDependencia as exc:
        reg.status, reg.mensagem, reg.stderr = "erro_dependencia", _primeira(exc), str(exc)
        return
    except Exception as exc:  # noqa: BLE001
        reg.status, reg.mensagem, reg.stderr = "erro_execucao", f"{type(exc).__name__}: {exc}", str(exc)
        return
    finally:
        reg.preparo_s += time.monotonic() - t0
    try:
        preparo.env.update(
            {"PYTHONPATH": str(GANCHOS), "MPLBACKEND": "module://_entrega_mpl", "ENTREGA_FIGURAS": str(pasta_fig)}
        )
        r = executor.rodar(preparo, timeout=cfg.timeout)
        reg.status, reg.mensagem = r.status, r.mensagem
        reg.stdout, reg.stderr, reg.duracao_s = r.stdout, r.stderr, r.duracao_s
        _coletar_figuras(reg, codigo, list(r.arquivos_gerados), pasta_fig, cfg)
        if cfg.testes:
            env_dados = {k: v for k, v in preparo.env.items() if k.startswith("ENTREGA_")}
            reg.testes = rodar_testes(
                Path(preparo.python), codigo, cfg.testes, env_dados=env_dados, timeout=cfg.timeout, trabalho=trabalho
            )
    finally:
        executor.fechar(preparo)


def refinar_status(reg: Registro) -> None:
    """Só o que o executor não cobre: a mensagem de `erro_execucao`.

    Import faltando -> erro_dependencia já vem classificado pelo núcleo
    (entrega/executor.py, última linha do stderr). Aqui só trocamos
    a mensagem genérica "A entrada saiu com código N." pela linha do erro e
    limpamos a mensagem de sucesso.
    """
    if reg.status == "ok":
        reg.mensagem = ""
        return
    if reg.status == "erro_execucao" and not reg.mensagem.startswith("Erro do avaliador") and (reg.stderr or "").strip():
        reg.mensagem = resumir_erro(reg.stderr) or reg.mensagem


def _primeira(exc: BaseException) -> str:
    return resumir_erro(str(exc)) or type(exc).__name__


# --------------------------------------------------------------------------- modo docker

def docker_disponivel() -> str | None:
    """Devolve None se o Docker responde, senão a mensagem de erro."""
    if not shutil.which("docker"):
        return "comando `docker` não encontrado"
    s = executar(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=30)
    return None if s.returncode == 0 else (s.stderr.strip() or "Docker não respondeu")


# Caches compartilhados entre entregas (volumes Docker nomeados). Só a fase "baixar",
# que não executa código do aluno, grava neles; preparo e execução os veem só leitura.
VOLUMES_COMPARTILHADOS = {
    "entrega-cache-dados": "/home/aluno/.cache/entrega",
    "entrega-python": "/home/aluno/.cache/uv/python",
    "entrega-wheelhouse": "/wheelhouse",
}
# Fases em série no host: o wheelhouse e o cache de dados têm um escritor por vez.
_TRAVA_BAIXAR = threading.Lock()


def _docker_run(nome: str, trabalho: Path, cfg: Config, *, fase: str, args: list[str], timeout: float,
                volume_venv: str | None, dados: dict[str, str] | None = None):
    """fase: "baixar" (rede, sem código do aluno, grava caches compartilhados),
    "preparar" (rede, builds do aluno, caches só leitura) ou "rodar" (sem rede)."""
    usuario = "1000:1000" if sys.platform == "win32" else f"{os.getuid()}:{os.getgid()}"
    grava_compartilhado = fase == "baixar"
    cmd = [
        "docker", "run", "--rm", "--name", nome,
        "--user", usuario,
        "--cpus", cfg.cpus, "--memory", cfg.memoria, "--memory-swap", cfg.memoria,
        "--pids-limit", "512", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        # A fase baixar só lê a entrega (manifesto e requirements).
        "-v", f"{trabalho.resolve()}:/work{':ro' if fase == 'baixar' else ''}",
        "-e", "ENTREGA_DADOS_JSON=" + json.dumps(dados if dados is not None else cfg.dados),
        # Cache do uv sempre privado e descartado com o contêiner.
        "-e", "UV_CACHE_DIR=/tmp/uv-cache",
    ]
    for volume, destino in VOLUMES_COMPARTILHADOS.items():
        cmd += ["-v", f"{volume}:{destino}{'' if grava_compartilhado else ':ro'}"]
    if volume_venv:
        cmd += ["-v", f"{volume_venv}:/venv"]
    if fase == "preparar":
        # Wheels já baixados do PyPI pela fase baixar: o uv os usa sem baixar de novo.
        cmd += ["-e", "UV_FIND_LINKS=/wheelhouse", "-e", "UV_PYTHON_DOWNLOADS=never"]
        prazo_preparo = os.environ.get("ENTREGA_TIMEOUT_PREPARO")
        if prazo_preparo:
            cmd += ["-e", f"ENTREGA_TIMEOUT_PREPARO={prazo_preparo}"]
    if fase == "rodar":
        cmd += ["--network", "none", "-e", "UV_OFFLINE=1"]
    if cfg.testes and fase != "baixar":
        cmd += ["-v", f"{cfg.testes.resolve()}:/testes:ro"]
    cmd += [imagem_docker(), "python", "-m", "entrega.avaliador._conteiner", *args]
    s = executar(cmd, timeout=timeout)
    if s.estourou_tempo:
        executar(["docker", "rm", "-f", nome], timeout=60)
    return s


def _fase_baixar(nome: str, trabalho: Path, cfg: Config) -> dict:
    with _TRAVA_BAIXAR:
        s = _docker_run(nome + "-b", trabalho, cfg, fase="baixar", args=["baixar"], timeout=_prazo_fase_preparo(),
                        volume_venv=None)
    for linha in reversed((s.stdout or "").splitlines()):
        if linha.startswith("{"):
            try:
                return json.loads(linha)
            except ValueError:
                break
    return {"ok": True, "dados": {}, "aviso": resumir_erro(s.stderr or "") or "fase baixar sem resposta"}


def _avaliar_docker(reg: Registro, codigo: Path, trabalho: Path, cfg: Config) -> None:
    reg.isolamento = "docker"
    if codigo != trabalho / "codigo":
        # O contêiner espera /work/codigo.
        shutil.move(str(codigo), str(trabalho / "_raiz"))
        remover(trabalho / "codigo")
        shutil.move(str(trabalho / "_raiz"), str(trabalho / "codigo"))
        codigo = trabalho / "codigo"
    nome = f"entrega-{reg.slug[:30]}-{uuid.uuid4().hex[:6]}"
    volume_venv = nome + "-venv"  # um volume por entrega, apagado no fim
    try:
        _avaliar_docker_fases(reg, codigo, trabalho, cfg, nome, volume_venv)
    finally:
        executar(["docker", "volume", "rm", "-f", volume_venv], timeout=120)


def _prazo_fase_preparo() -> float:
    """Limite do contêiner de preparo: nunca menor que o prazo de instalação pedido."""
    try:
        pedido = float(os.environ.get("ENTREGA_TIMEOUT_PREPARO", "0"))
    except ValueError:
        pedido = 0.0
    return max(1800.0, pedido + 600.0)


def _avaliar_docker_fases(reg: Registro, codigo: Path, trabalho: Path, cfg: Config, nome: str, volume_venv: str) -> None:
    t0 = time.monotonic()
    baixado = _fase_baixar(nome, trabalho, cfg)
    if not baixado.get("ok"):
        reg.preparo_s += time.monotonic() - t0
        reg.status = baixado.get("status", "base_inacessivel")
        reg.stderr = baixado.get("mensagem", "")
        reg.mensagem = _primeira(Exception(reg.stderr))
        return
    # Bases já no cache compartilhado (só leitura daqui em diante) entram como override.
    dados = {**baixado.get("dados", {}), **cfg.dados}
    s1 = _docker_run(nome + "-p", trabalho, cfg, fase="preparar", args=["preparar"], timeout=_prazo_fase_preparo(),
                     volume_venv=volume_venv, dados=dados)
    reg.preparo_s += time.monotonic() - t0
    estado_arq = trabalho / "estado.json"
    if not estado_arq.exists():
        reg.status, reg.mensagem = "erro_dependencia", "O contêiner de preparo falhou."
        reg.stderr = s1.stdout + s1.stderr
        return
    estado = json.loads(estado_arq.read_text(encoding="utf-8"))
    if not estado.get("ok"):
        reg.status = estado.get("status", "erro_dependencia")
        reg.stderr = estado.get("mensagem", "")
        reg.mensagem = _primeira(Exception(reg.stderr))
        return
    t1 = time.monotonic()
    s2 = _docker_run(nome + "-r", trabalho, cfg, fase="rodar", args=["rodar", str(cfg.timeout)], timeout=cfg.timeout * 2 + 120,
                     volume_venv=volume_venv, dados=dados)
    res_arq = trabalho / "resultado.json"
    if s2.estourou_tempo or not res_arq.exists():
        reg.status = "timeout" if s2.estourou_tempo else "erro_execucao"
        reg.mensagem = "Tempo limite estourado." if s2.estourou_tempo else "O contêiner terminou sem resultado (falta de memória?)."
        reg.stderr = s2.stdout + s2.stderr
        reg.duracao_s = time.monotonic() - t1
        return
    r = json.loads(res_arq.read_text(encoding="utf-8"))
    reg.status, reg.mensagem = r.get("status", "erro_execucao"), r.get("mensagem", "")
    reg.stdout, reg.stderr, reg.duracao_s = r.get("stdout", ""), r.get("stderr", ""), float(r.get("duracao_s") or 0)
    if s2.returncode == 137 and reg.status != "ok":
        reg.mensagem = (reg.mensagem + " (processo morto: limite de memória?)").strip()
    gerados = [codigo / Path(p).relative_to("/work/codigo") for p in r.get("arquivos_gerados", []) if p.startswith("/work/codigo")]
    _coletar_figuras(reg, codigo, gerados, trabalho / "figuras", cfg)
    if cfg.testes and ((trabalho / "junit.xml").exists() or r.get("testes_log")):
        reg.testes = ler_junit(trabalho / "junit.xml")
        reg.testes.log = r.get("testes_log", "")
        reg.testes.estourou_tempo = bool(r.get("testes_timeout"))


# --------------------------------------------------------------------------- lote

def avaliar_item(item: ItemLista, slug: str, cfg: Config) -> Registro:
    reg = Registro(ident=item.ident, origem=item.origem, slug=slug, isolamento="docker" if cfg.docker else "uv")
    trabalho = cfg.saida / "_trabalho" / slug
    remover(trabalho)
    trabalho.mkdir(parents=True)
    t0 = time.monotonic()
    try:
        codigo = obter(item, trabalho / "codigo")
    except Exception as exc:  # noqa: BLE001 - qualquer falha na coleta vira status; o lote continua
        detalhe = _primeira(exc)
        if isinstance(exc, EntregaInacessivel):
            mensagem = detalhe
        else:
            mensagem = f"Não foi possível obter a entrega ({type(exc).__name__}): {detalhe}"
        if "SSL" in type(exc).__name__ or "certificate" in str(exc).lower():
            mensagem += (
                " Falha de certificado ao baixar: tente de novo, use UV_SYSTEM_CERTS=1"
                " ou peça ao aluno um .zip."
            )
        reg.status, reg.mensagem = "entrega_inacessivel", mensagem
        reg.stderr = (str(exc) + "\n" + traceback.format_exc()).strip()
        return reg
    finally:
        reg.preparo_s = time.monotonic() - t0
    man = _manifesto_basico(codigo)
    aluno = man.get("aluno") or {}
    if isinstance(aluno, dict):
        reg.aluno, reg.matricula = str(aluno.get("nome") or ""), str(aluno.get("matricula") or "")
    try:
        (_avaliar_docker if cfg.docker else _avaliar_uv)(reg, codigo, trabalho, cfg)
        refinar_status(reg)
    except Exception as exc:  # noqa: BLE001 - uma entrega nunca derruba o lote
        reg.status, reg.mensagem = "erro_execucao", f"Erro do avaliador: {type(exc).__name__}: {exc}"
        reg.stderr = (reg.stderr + "\n" + traceback.format_exc()).strip()
    if not cfg.manter_ambientes:
        try:
            remover(trabalho / "venv")
        except OSError:
            pass  # sobra de disco não é motivo para perder o resultado
    return reg


def avaliar_lista(lista: Path | str, cfg: Config, progresso=print) -> list[Registro]:
    itens = ler_lista(lista)
    if not itens:
        raise ValueError(f"Nenhuma entrega encontrada em {lista}")
    cfg.saida.mkdir(parents=True, exist_ok=True)
    if cfg.docker:
        erro = docker_disponivel()
        if erro:
            raise RuntimeError(f"--docker pedido, mas o Docker não está disponível: {erro}")
        construir_imagem()
    usados: set[str] = set()
    pares = [(it, _slug(it.ident, usados)) for it in itens]
    executor.preparar_host()
    progresso(f"{len(itens)} entrega(s) | isolamento: {'docker' if cfg.docker else 'venv uv'} | executor: {executor.ORIGEM}")

    def um(par):
        item, slug = par
        reg = avaliar_item(item, slug, cfg)
        progresso(f"  [{reg.status_rotulo:>20}] {reg.ident}  ({reg.preparo_s + reg.duracao_s:.1f}s)")
        return reg

    with ThreadPoolExecutor(max_workers=max(1, cfg.paralelo)) as pool:
        return list(pool.map(um, pares))
