"""Tira do relatório os caminhos da máquina do professor.

O relatório pode ser compartilhado com a turma: não pode mostrar o nome de
usuário, a pasta temporária nem onde o professor guarda as entregas. URLs
(GitHub, Drive) ficam como estão.
"""

from __future__ import annotations

import copy
import os
import re
import tempfile
from dataclasses import replace
from pathlib import Path

from .avaliar import Config, Registro

_URL = re.compile(r"^[a-z][a-z0-9+.-]*://", re.IGNORECASE)
# Restos genéricos: pasta do usuário no Windows (unidade + Users + nome), /home/<nome>, /Users/<nome>.
_HOME_WINDOWS = re.compile(r"[A-Za-z]:(?:\\\\|\\|/)+Users(?:\\\\|\\|/)+[^\\/\s'\"<>:;|]+", re.IGNORECASE)
_HOME_POSIX = re.compile(r"(?<![\w.])/(?:home|Users)/[^/\s'\"<>:;|]+")


def origem_publica(origem: str) -> str:
    """URL fica; caminho local vira só o nome (ana, ana.zip)."""
    o = (origem or "").strip()
    if _URL.match(o):
        return o
    nome = Path(o.rstrip("/\\")).name or Path(o.replace("\\", "/").rstrip("/")).name
    return nome or "entrega local"


def _variantes(caminho: Path | str) -> set[str]:
    bruto = str(caminho).rstrip("/\\")
    if not bruto:
        return set()
    barra = bruto.replace("\\", "/")
    return {v for v in (bruto, barra, barra.replace("/", "\\"), barra.replace("/", "\\\\")) if len(v) > 3}


def _regras(registros: list[Registro], cfg: Config | None, saida: Path | None) -> list[tuple[re.Pattern, str]]:
    pares: list[tuple[str, str]] = []
    base = cfg.saida if cfg else saida
    for r in registros:
        if base:
            pares += [(v, "<entrega>") for v in _variantes(Path(base) / "_trabalho" / r.slug / "codigo")]
            pares += [(v, "<trabalho>") for v in _variantes(Path(base) / "_trabalho" / r.slug)]
        if r.origem and not _URL.match(r.origem.strip()):
            pares += [(v, origem_publica(r.origem)) for v in _variantes(r.origem)]
    if base:
        pares += [(v, "<relatório>") for v in _variantes(base)]
    if cfg and cfg.testes:
        pares += [(v, "<testes>") for v in _variantes(cfg.testes)]
    pares += [(v, "<temp>") for v in _variantes(tempfile.gettempdir())]
    pares += [(v, "~") for v in _variantes(Path.home())]
    # Mais longos primeiro: o caminho da entrega vence o prefixo do home.
    pares.sort(key=lambda p: len(p[0]), reverse=True)
    vistos: set[str] = set()
    regras = []
    for alvo, troca in pares:
        if alvo.lower() in vistos:
            continue
        vistos.add(alvo.lower())
        regras.append((re.compile(re.escape(alvo), re.IGNORECASE if os.name == "nt" else 0), troca))
    return regras


def _limpar(texto: str, regras) -> str:
    if not texto:
        return texto
    for padrao, troca in regras:
        texto = padrao.sub(lambda _m, t=troca: t, texto)
    texto = _HOME_WINDOWS.sub("~", texto)
    return _HOME_POSIX.sub("~", texto)


def anonimizar(registros: list[Registro], cfg: Config | None = None, saida: Path | None = None) -> list[Registro]:
    """Cópias dos registros prontas para HTML/CSV (os originais não mudam)."""
    regras = _regras(registros, cfg, saida)
    limpos = []
    for r in registros:
        testes = None
        if r.testes is not None:
            testes = copy.deepcopy(r.testes)
            testes.log = _limpar(testes.log, regras)
            testes.falhas = [
                {"teste": _limpar(f.get("teste", ""), regras), "mensagem": _limpar(f.get("mensagem", ""), regras)}
                for f in testes.falhas
            ]
        limpos.append(
            replace(
                r,
                origem=origem_publica(r.origem),
                ident=_limpar(r.ident, regras),
                mensagem=_limpar(r.mensagem, regras),
                stdout=_limpar(r.stdout, regras),
                stderr=_limpar(r.stderr, regras),
                saidas=[_limpar(s, regras) for s in r.saidas],
                testes=testes,
            )
        )
    return limpos
