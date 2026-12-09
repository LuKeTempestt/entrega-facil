"""Captura de saída e timeout do processo de execução."""

import os
import signal
import subprocess
import threading
from pathlib import Path

LIMITE_LOG = 200_000  # bytes guardados por fluxo (stdout/stderr)
_BLOCO = 64 * 1024


def _ler_limitado(fluxo, limite: int) -> tuple[bytes, int]:
    """Lê até o fim descartando o excedente; devolve (guardado, total recebido)."""
    partes: list[bytes] = []
    total = 0
    while bloco := fluxo.read(_BLOCO):
        if total < limite:
            partes.append(bloco[: limite - total])
        total += len(bloco)
    return b"".join(partes), total


def _texto(dados: bytes, total: int) -> str:
    texto = dados.decode("utf-8", errors="replace")
    if total > len(dados):
        texto += f"\n[... {total - len(dados)} bytes omitidos ...]"
    return texto


def executar(
    comando: list[str],
    cwd: Path,
    env: dict[str, str],
    timeout: float,
) -> subprocess.CompletedProcess[str]:
    """Encerra a árvore do processo filho quando o prazo expira.

    Os fluxos são lidos continuamente (sem deadlock) e guardados até LIMITE_LOG
    por fluxo; o resto é descartado, não acumulado em memória.
    """
    with subprocess.Popen(
        comando,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding=None,
        start_new_session=os.name != "nt",
    ) as processo:
        saidas: dict[str, tuple[bytes, int]] = {}

        def coletar(nome: str, fluxo) -> None:
            saidas[nome] = _ler_limitado(fluxo, LIMITE_LOG)

        leitores = [
            threading.Thread(target=coletar, args=(nome, fluxo), daemon=True)
            for nome, fluxo in (("stdout", processo.stdout), ("stderr", processo.stderr))
        ]
        for leitor in leitores:
            leitor.start()
        try:
            processo.wait(timeout=timeout)
        except subprocess.TimeoutExpired as erro:
            if os.name == "nt":
                try:
                    subprocess.run(
                        [
                            str(
                                Path(os.environ.get("SYSTEMROOT", r"C:\Windows"))
                                / "System32/taskkill.exe"
                            ),
                            "/PID",
                            str(processo.pid),
                            "/T",
                            "/F",
                        ],
                        capture_output=True,
                        timeout=5,
                        check=False,
                    )
                except (OSError, subprocess.TimeoutExpired):
                    processo.kill()
            else:
                try:
                    os.killpg(processo.pid, signal.SIGKILL)
                except ProcessLookupError:
                    processo.kill()
            try:
                processo.wait(timeout=2)
            except subprocess.TimeoutExpired:
                processo.kill()
            for leitor in leitores:
                leitor.join(timeout=2)
            stdout, total_out = saidas.get("stdout", (b"", 0))
            stderr, total_err = saidas.get("stderr", (b"", 0))
            raise subprocess.TimeoutExpired(
                comando,
                timeout,
                output=_texto(stdout, total_out),
                stderr=_texto(stderr, total_err),
            ) from erro
        for leitor in leitores:
            leitor.join(timeout=5)
    stdout, total_out = saidas.get("stdout", (b"", 0))
    stderr, total_err = saidas.get("stderr", (b"", 0))
    return subprocess.CompletedProcess(
        comando, processo.returncode, _texto(stdout, total_out), _texto(stderr, total_err)
    )
