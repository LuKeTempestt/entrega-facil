"""Avalia UMA entrega: obter código → preparar → rodar → testes → relatório."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import time
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from . import executor
from ._processo import executar, remover, resumir_erro
from .coleta import Entrega, EntregaInacessivel, obter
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
    dados: dict[str, str] = field(default_factory=dict)


@dataclass
class Registro:
    ident: str
    origem: str
    slug: str
    status: str = "erro_execucao"
    mensagem: str = ""
    aluno: str = ""
    matricula: str = ""
    atividade: str = ""  # do entrega.yaml DESTA entrega: título do relatório
    duracao_s: float = 0.0  # execução do código do aluno
    preparo_s: float = 0.0  # obter código + ambiente + dados
    stdout: str = ""
    stderr: str = ""
    figuras: list[str] = field(default_factory=list)  # relativos à pasta do relatório
    saidas: list[str] = field(default_factory=list)  # relativos à raiz da entrega
    testes: ResultadoTestes | None = None
    isolamento: str = "uv"
    # Preenchido quando a entrega veio sem entrega.yaml e rodou pela regra do "óbvio".
    # Campo próprio: refinar_status limpa a mensagem no ok.
    sem_manifesto: str = ""
    # Código como o aluno entregou (lido antes de rodar), para o professor corrigir no relatório.
    codigo: list[tuple[str, str]] = field(default_factory=list)  # (caminho relativo, texto)

    @property
    def status_rotulo(self) -> str:
        return STATUS_ROTULO.get(self.status, self.status)


def _slug(texto: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", texto).strip("-.").lower()[:48] or "entrega"


def _manifesto_basico(pasta: Path) -> dict:
    arq = pasta / "entrega.yaml"  # o núcleo (manifesto.py) só lê este nome
    if not arq.exists():
        return {}
    try:
        import yaml

        return yaml.safe_load(arq.read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001
        return {}


# --------------------------------------------------------------------------- entrega sem entrega.yaml

# Mesmo padrão do `entrega init` (entrega/cli.py) e do Python-base da imagem Docker
# (entrega/avaliador/docker/Dockerfile:11), que assim não baixa outro Python.
PYTHON_SEM_MANIFESTO = "3.11"
# dados.carregar/dados.caminho exigem o manifesto: basta ver se o código importa o pacote entrega.
_IMPORTA_ENTREGA = re.compile(r"^[ \t]*(?:import[ \t]+entrega\b|from[ \t]+entrega(?:\.|[ \t]))", re.MULTILINE)
_PASTAS_IGNORADAS = {"__MACOSX", "__pycache__"}
_EXT_CODIGO = {".py", ".ipynb"}
# Orçamento de leitura da triagem (no host, antes de qualquer isolamento). Notebooks
# carregam figuras nas saídas, por isso têm folga maior.
_LIMITE_LEITURA = {".py": 2 * 1024 * 1024, ".ipynb": 20 * 1024 * 1024}


AVISO_YML = " Há um entrega.yml: renomeie para entrega.yaml."


class SemManifesto(Exception):
    """Entrega sem entrega.yaml que não dá para rodar sozinha."""


def _ignorado(p: Path, raiz: Path) -> bool:
    return any(parte.startswith(".") or parte in _PASTAS_IGNORADAS for parte in p.relative_to(raiz).parts)


def _e_codigo(p: Path) -> bool:
    """Mesma regra na seleção da entrada e na varredura: .py/.ipynb em qualquer caixa, arquivo comum."""
    return p.suffix.lower() in _EXT_CODIGO and p.is_file() and not p.is_symlink()


def _texto_de_codigo(p: Path) -> str:
    """Só o código: o .py inteiro ou as células de código do .ipynb (até o limite de leitura)."""
    limite = _LIMITE_LEITURA[p.suffix.lower()]
    with open(p, "rb") as f:
        bruto = f.read(limite + 1)
    if len(bruto) > limite:
        raise SemManifesto(f"{p.name} passa de {limite // (1024 * 1024)} MB")
    texto = bruto.decode("utf-8", errors="replace")
    if p.suffix.lower() != ".ipynb":
        return texto
    try:
        celulas = json.loads(texto).get("cells", [])
    except (ValueError, AttributeError):
        return ""  # notebook inválido: o executor mostra o erro de verdade
    partes = []
    for c in celulas if isinstance(celulas, list) else []:
        if isinstance(c, dict) and c.get("cell_type") == "code":
            fonte = c.get("source", "")
            partes.append("".join(map(str, fonte)) if isinstance(fonte, list) else str(fonte))
    return "\n".join(partes)


LIMITE_CODIGO = 200 * 1024  # por arquivo, no relatório
MAX_ARQUIVOS_CODIGO = 30
_PASTAS_DE_AMBIENTE = {"venv", "env", "site-packages"}  # bibliotecas, não código do aluno


def _trecho_de_codigo(p: Path) -> str:
    try:
        tamanho = p.stat().st_size
        if p.suffix.lower() == ".ipynb":
            bruto = _texto_de_codigo(p).encode("utf-8")
        else:
            with open(p, "rb") as f:
                bruto = f.read(LIMITE_CODIGO + 1)
    except (OSError, SemManifesto) as exc:
        return f"(não consegui ler este arquivo: {exc})"
    texto = bruto[:LIMITE_CODIGO].decode("utf-8", errors="replace").replace("\r\n", "\n")
    if len(bruto) > LIMITE_CODIGO:
        texto += f"\n\n… [cortado: o arquivo tem {tamanho // 1024} KB; aqui só os primeiros {LIMITE_CODIGO // 1024} KB]"
    return texto


def ler_codigo(raiz: Path, entrada: str) -> list[tuple[str, str]]:
    """A entrada (.py ou células de código do .ipynb) primeiro, depois os demais .py da entrega."""
    try:
        outros = sorted(
            (p for p in raiz.rglob("*.[pP][yY]") if _e_codigo(p) and not _ignorado(p, raiz)
             and not _PASTAS_DE_AMBIENTE.intersection(p.relative_to(raiz).parts)),
            key=lambda p: p.relative_to(raiz).as_posix().lower(),
        )
    except OSError:
        outros = []
    alvo = raiz / entrada if entrada else None
    if alvo is not None and not alvo.resolve().is_relative_to(raiz.resolve()):
        alvo = None  # entrada fora da entrega: o manifesto já reprova; aqui só não mostra
    arquivos = ([alvo] if alvo is not None and _e_codigo(alvo) else []) + [p for p in outros if p != alvo]
    lidos = [(p.relative_to(raiz).as_posix(), _trecho_de_codigo(p)) for p in arquivos[:MAX_ARQUIVOS_CODIGO]]
    if len(arquivos) > MAX_ARQUIVOS_CODIGO:
        lidos.append(("", f"… e mais {len(arquivos) - MAX_ARQUIVOS_CODIGO} arquivos .py não mostrados."))
    return lidos


def _criar_exclusivo(arquivo: Path, texto: str) -> None:
    """Cria sem sobrescrever nada (nem seguir symlink quebrado): modo "x" falha se o nome existe."""
    with open(arquivo, "x", encoding="utf-8", newline="\n") as f:
        f.write(texto)


def _motivo_sem_manifesto(codigo: Path) -> tuple[str, str]:
    """Devolve (entrada, "") se a entrega for óbvia, senão ("", condição que falhou)."""
    from entrega.erros import ErroManifesto
    from entrega.manifesto import caminho_interno, caminho_relativo

    entradas = sorted(p.name for p in codigo.iterdir() if _e_codigo(p) and not _ignorado(p, codigo))
    if len(entradas) != 1:
        if not entradas:
            return "", "nenhum arquivo .py ou .ipynb na raiz"
        return "", f"{len(entradas)} arquivos .py/.ipynb na raiz ({', '.join(entradas)})"
    entrada = entradas[0]
    try:
        # O manifesto tira espaços das pontas e trata "\" como separador: o nome precisa voltar igual.
        if entrada != entrada.strip() or caminho_relativo(entrada) != entrada:
            raise ErroManifesto(entrada)
        caminho_interno(codigo, entrada)
    except ErroManifesto:
        return "", f"o nome {entrada!r} não serve como entrada; peça para renomear o arquivo"
    for nome in ("pyproject.toml", "environment.yml", "environment.yaml"):
        if (codigo / nome).exists():
            return "", f"tem {nome}"
    requisitos = codigo / "requirements.txt"
    if requisitos.is_symlink() or (requisitos.exists() and not requisitos.is_file()):
        return "", "requirements.txt não é um arquivo comum"
    for p in sorted(codigo.rglob("*")):
        if not _ignorado(p, codigo) and _e_codigo(p):
            try:
                texto = _texto_de_codigo(p)
            except SemManifesto as exc:
                return "", str(exc)
            if _IMPORTA_ENTREGA.search(texto):
                local = p.relative_to(codigo).as_posix()
                return "", f"o código importa o pacote entrega ({local}), que exige o entrega.yaml"
    return entrada, ""


def preparar_sem_manifesto(codigo: Path) -> str:
    """Grava um entrega.yaml mínimo SÓ na cópia temporária, se a entrada for óbvia.

    Óbvio = exatamente 1 .py/.ipynb na raiz, sem pyproject.toml/environment.yml e
    sem importar o pacote entrega (dados.carregar/dados.caminho exigem o manifesto).
    Devolve a marca para o relatório; senão levanta SemManifesto com a condição que
    falhou. Qualquer erro de leitura ou enumeração vira motivo no relatório, nunca traceback.
    """
    import yaml

    from entrega import manifesto
    from entrega.erros import ErroManifesto

    try:
        entrada, motivo = _motivo_sem_manifesto(codigo)
        tem_requisitos = (codigo / "requirements.txt").is_file()
    except Exception as exc:  # noqa: BLE001 - erro de leitura/enumeração é diagnóstico da entrega
        entrada, tem_requisitos = "", False
        motivo = f"não consegui ler a entrega ({type(exc).__name__}: {exc})"
    if not motivo:
        dados = {
            # Campos só da ferramenta: nada inferido do aluno, do rótulo ou da origem.
            "aluno": {"nome": "", "matricula": ""},
            "atividade": "",  # vazio: o título do relatório (Registro.atividade) só vem de um manifesto real
            "python": PYTHON_SEM_MANIFESTO,
            "entrada": entrada,
            "dependencias": "requirements.txt",
            "dados": [],
            "saidas": [],
        }
        try:
            _criar_exclusivo(codigo / manifesto.NOME_MANIFESTO, yaml.safe_dump(dados, allow_unicode=True, sort_keys=False))
            if not tem_requisitos:
                _criar_exclusivo(codigo / "requirements.txt", "")  # vazio, só neste modo e com o caminho livre
            if manifesto.ler(codigo / manifesto.NOME_MANIFESTO).entrada != entrada:
                raise ErroManifesto("entrada mudou no round-trip")
        except FileExistsError as exc:
            motivo = f"{Path(exc.filename or '').name or 'arquivo'} já existe na cópia"
        except (ErroManifesto, OSError) as exc:
            motivo = f"não consegui montar o manifesto mínimo ({exc})"
    if motivo:
        raise SemManifesto(
            "Entrega sem entrega.yaml: o aluno não usou entrega empacotar. "
            f"Peça que rode entrega init e envie de novo. Motivo: {motivo}."
        )
    return (
        f"sem entrega.yaml: entrada {entrada}, Python {PYTHON_SEM_MANIFESTO}, "
        + ("requirements.txt" if tem_requisitos else "sem requirements.txt")
    )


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


# --------------------------------------------------------------------------- entrega

def avaliar_item(item: Entrega, slug: str, cfg: Config) -> Registro:
    reg = Registro(ident=item.ident, origem=item.origem, slug=slug, isolamento="docker" if cfg.docker else "uv")
    trabalho = cfg.saida / "_trabalho" / slug
    remover(trabalho)
    trabalho.mkdir(parents=True)
    t0 = time.monotonic()
    try:
        codigo = obter(item, trabalho / "codigo", fora=cfg.saida)
    except Exception as exc:  # noqa: BLE001 - qualquer falha na coleta vira status no relatório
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
    if not (codigo / "entrega.yaml").exists():
        # O núcleo só lê entrega.yaml: entrega.yml cai no modo sem manifesto, com o aviso.
        yml = (codigo / "entrega.yml").exists()
        try:
            reg.sem_manifesto = preparar_sem_manifesto(codigo) + (AVISO_YML if yml else "")
        except SemManifesto as exc:
            reg.status, reg.mensagem = "entrega_inacessivel", str(exc) + (AVISO_YML if yml else "")
            return reg
    man = _manifesto_basico(codigo)
    reg.codigo = ler_codigo(codigo, str(man.get("entrada") or ""))
    reg.atividade = str(man.get("atividade") or "")
    aluno = man.get("aluno") or {}
    if isinstance(aluno, dict):
        reg.aluno, reg.matricula = str(aluno.get("nome") or ""), str(aluno.get("matricula") or "")
    try:
        (_avaliar_docker if cfg.docker else _avaliar_uv)(reg, codigo, trabalho, cfg)
        refinar_status(reg)
    except Exception as exc:  # noqa: BLE001 - erro do avaliador vira status no relatório
        reg.status, reg.mensagem = "erro_execucao", f"Erro do avaliador: {type(exc).__name__}: {exc}"
        reg.stderr = (reg.stderr + "\n" + traceback.format_exc()).strip()
    try:
        remover(trabalho / "venv")
    except OSError:
        pass  # sobra de disco não é motivo para perder o resultado
    return reg


def avaliar_entrega(item: Entrega, cfg: Config, progresso=print) -> Registro:
    """Prepara o host (e a imagem, no --docker) e avalia a entrega, com 2 linhas no terminal."""
    if cfg.docker:
        erro = docker_disponivel()
        if erro:
            raise RuntimeError(f"--docker pedido, mas o Docker não está disponível: {erro}")
        construir_imagem()
    cfg.saida.mkdir(parents=True, exist_ok=True)  # só depois das checagens: erro não deixa pasta vazia
    executor.preparar_host()
    nome = item.origem if re.match(r"https?://", item.origem, re.IGNORECASE) else Path(item.origem).resolve().name
    progresso(f"Avaliando {nome} ({'docker' if cfg.docker else 'venv uv'})")
    reg = avaliar_item(item, _slug(item.ident), cfg)
    segundos = f"{reg.preparo_s + reg.duracao_s:.1f}".replace(".", ",")
    progresso(f"{reg.ident}: {reg.status_rotulo} ({segundos} s)")
    if reg.status != "ok" and reg.mensagem.strip():
        progresso("  " + reg.mensagem.strip().splitlines()[0])  # o motivo, também no terminal
    return reg
