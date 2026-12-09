"""Execução de subprocessos com timeout que mata a árvore inteira de processos.

`subprocess.run(timeout=...)` só mata o filho direto; se o código do aluno
abrir subprocessos (ou o próprio `uv`/`python` abrir), eles ficariam vivos.
"""

from __future__ import annotations

import os
import shutil
import signal
import stat
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

LIMITE_LOG = 200_000  # caracteres guardados por fluxo (stdout/stderr)


@dataclass
class Saida:
    returncode: int | None
    stdout: str
    stderr: str
    duracao_s: float
    estourou_tempo: bool


def _cortar(texto: str, limite: int = LIMITE_LOG) -> str:
    if len(texto) <= limite:
        return texto
    metade = limite // 2
    omitidos = len(texto) - limite
    return f"{texto[:metade]}\n\n[... {omitidos} caracteres omitidos ...]\n\n{texto[-metade:]}"


def _matar_arvore(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        proc.kill()
    except OSError:
        pass


def executar(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: float | None = None,
) -> Saida:
    """Roda `cmd`, captura stdout/stderr (UTF-8, erros substituídos) e aplica timeout."""
    extra: dict = {}
    if sys.platform == "win32":
        extra["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        extra["start_new_session"] = True
    inicio = time.monotonic()
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        **extra,
    )
    estourou = False
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        estourou = True
        _matar_arvore(proc)
        try:
            out, err = proc.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            out, err = b"", b""
    duracao = time.monotonic() - inicio
    return Saida(
        returncode=None if estourou else proc.returncode,
        stdout=_cortar((out or b"").decode("utf-8", errors="replace")),
        stderr=_cortar((err or b"").decode("utf-8", errors="replace")),
        duracao_s=duracao,
        estourou_tempo=estourou,
    )


def comando_uv() -> list[str]:
    """Executável do uv.

    1. variável `UV`: o `uv run` e o `uvx` a exportam com o caminho do próprio
       binário, mesmo quando o uv não está no PATH (ex.: lançador que instalou
       o uv numa pasta própria);
    2. o localizador do núcleo (`entrega.ambiente._localizar_uv`: PATH, ao lado
       do Python, módulo `uv`, scripts do usuário), que erra com mensagem em pt-BR.
    """
    exe = os.environ.get("UV")
    if exe and Path(exe).is_file():
        return [exe]
    from entrega.ambiente import _localizar_uv

    return [_localizar_uv()]


def remover(caminho: Path) -> None:
    """rmtree que também apaga arquivos somente-leitura (comuns em .git no Windows)."""
    def _forcar(func, alvo, _exc):
        # Somente-leitura (Windows) ou link simbólico criado pelo Linux do
        # contêiner (lib64 do venv), que o Windows não abre mas consegue apagar.
        try:
            os.chmod(alvo, stat.S_IWRITE)
        except OSError:
            pass
        for tentativa in (func, os.unlink, os.rmdir):
            try:
                tentativa(alvo)
                return
            except OSError:
                continue

    if not os.path.lexists(caminho):
        return
    if sys.version_info >= (3, 12):
        shutil.rmtree(caminho, onexc=_forcar)
    else:
        shutil.rmtree(caminho, onerror=_forcar)
    if os.path.lexists(caminho):
        shutil.rmtree(caminho, ignore_errors=True)


def ambiente_base(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Ambiente mínimo e previsível para rodar código do aluno."""
    env = dict(os.environ)
    # Não herdar venvs/pythonpath do professor.
    for chave in ("VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME", "CONDA_PREFIX"):
        env.pop(chave, None)
    env.update(
        {
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
            "MPLBACKEND": "Agg",
            "PYTHONDONTWRITEBYTECODE": "1",
            # Redes de universidade costumam interceptar TLS: o uv aceita a CA do sistema.
            "UV_SYSTEM_CERTS": env.get("UV_SYSTEM_CERTS", "1"),
            "UV_LINK_MODE": env.get("UV_LINK_MODE", "copy"),
        }
    )
    if extra:
        env.update(extra)
    return env


def resumir_erro(texto: str) -> str:
    """Linha mais informativa de uma mensagem de erro (para a coluna 'mensagem')."""
    linhas = [l.strip() for l in str(texto).splitlines() if l.strip()]
    for l in linhas:
        if l.lower().startswith(("error:", "erro:")) or "No solution found" in l:
            return l[:300].strip()
    for l in reversed(linhas):
        if "Error" in l or "Exception" in l:
            return l[:300].strip()
    return (linhas[0] if linhas else "")[:300]
