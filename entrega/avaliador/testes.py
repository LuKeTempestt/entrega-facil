"""Testes do professor (pytest) rodados no mesmo ambiente isolado da entrega."""

from __future__ import annotations

import shutil
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from ._processo import ambiente_base, comando_uv, executar


@dataclass
class ResultadoTestes:
    total: int = 0
    passou: int = 0
    falhou: int = 0
    erros: int = 0
    pulados: int = 0
    falhas: list[dict] = field(default_factory=list)  # {"teste": ..., "mensagem": ...}
    log: str = ""
    estourou_tempo: bool = False

    @property
    def resumo(self) -> str:
        if self.estourou_tempo:
            return "timeout"
        if not self.total:
            return "nenhum teste coletado"
        return f"{self.passou}/{self.total}"


def ler_junit(xml: Path) -> ResultadoTestes:
    r = ResultadoTestes()
    if not xml.exists():
        return r
    raiz = ET.parse(xml).getroot()
    for caso in raiz.iter("testcase"):
        r.total += 1
        nome = f"{caso.get('classname', '')}::{caso.get('name', '')}".strip(":")
        if caso.find("failure") is not None:
            r.falhou += 1
            el = caso.find("failure")
        elif caso.find("error") is not None:
            r.erros += 1
            el = caso.find("error")
        elif caso.find("skipped") is not None:
            r.pulados += 1
            continue
        else:
            r.passou += 1
            continue
        r.falhas.append({"teste": nome, "mensagem": (el.get("message") or el.text or "").strip()[:2000]})
    return r


def comando_pytest(python: str, pasta_testes: str, junit: str) -> list[str]:
    return [
        python, "-m", "pytest", pasta_testes, "-q", "-rA",
        "-p", "no:cacheprovider", f"--junitxml={junit}", f"--rootdir={pasta_testes}",
    ]


def rodar_testes(
    python: Path,
    pasta_entrega: Path,
    pasta_testes: Path,
    *,
    env_dados: dict[str, str],
    timeout: float,
    trabalho: Path,
) -> ResultadoTestes:
    """Instala pytest no venv da entrega e roda uma CÓPIA dos testes do professor."""
    inst = executar([*comando_uv(), "pip", "install", "--quiet", "--python", str(python), "pytest"], env=ambiente_base(), timeout=600)
    if inst.returncode != 0:
        return ResultadoTestes(log="Não consegui instalar pytest no ambiente da entrega:\n" + inst.stderr)
    copia = trabalho / "testes_professor"
    if copia.exists():
        shutil.rmtree(copia)
    shutil.copytree(pasta_testes, copia, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    junit = trabalho / "junit.xml"
    junit.unlink(missing_ok=True)
    env = ambiente_base(env_dados)
    env["PYTHONPATH"] = str(pasta_entrega)
    env["ENTREGA_PASTA"] = str(pasta_entrega)
    s = executar(comando_pytest(str(python), str(copia), str(junit)), cwd=pasta_entrega, env=env, timeout=timeout)
    r = ler_junit(junit)
    r.log = s.stdout + ("\n" + s.stderr if s.stderr.strip() else "")
    r.estourou_tempo = s.estourou_tempo
    return r
