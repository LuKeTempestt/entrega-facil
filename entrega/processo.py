"""Captura de saída e timeout do processo de execução."""

import os
import signal
import subprocess
from pathlib import Path


def executar(
    comando: list[str],
    cwd: Path,
    env: dict[str, str],
    timeout: float,
) -> subprocess.CompletedProcess[str]:
    """Encerra a árvore do processo filho quando o prazo expira."""
    with subprocess.Popen(
        comando,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
        start_new_session=os.name != "nt",
    ) as processo:
        try:
            stdout, stderr = processo.communicate(timeout=timeout)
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
                stdout, stderr = processo.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                processo.kill()
                raise erro from None
            raise subprocess.TimeoutExpired(
                comando, timeout, output=stdout, stderr=stderr
            ) from erro
    return subprocess.CompletedProcess(comando, processo.returncode, stdout, stderr)
