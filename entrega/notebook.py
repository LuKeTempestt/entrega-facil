"""Executa o notebook com o kernel do ambiente uv."""

import sys
from pathlib import Path

import nbformat
from jupyter_client import KernelManager
from jupyter_client.kernelspec import KernelSpec, KernelSpecManager
from nbclient import NotebookClient


class KernelDoAmbiente(KernelSpecManager):
    def get_kernel_spec(self, kernel_name: str) -> KernelSpec:
        return KernelSpec(
            argv=[
                sys.executable,
                "-m",
                "ipykernel_launcher",
                "-f",
                "{connection_file}",
            ],
            display_name="Python da entrega",
            language="python",
        )


def executar(entrada: Path, saida: Path) -> None:
    notebook = nbformat.read(entrada, as_version=4)
    gerente = KernelManager(
        kernel_name="python3", kernel_spec_manager=KernelDoAmbiente()
    )
    cliente = NotebookClient(notebook, km=gerente, timeout=None)
    cliente.execute(cleanup_kc=True)
    for celula in notebook.cells:
        for output in celula.get("outputs", []):
            if output.output_type == "stream":
                print(
                    output.text,
                    end="",
                    file=sys.stderr if output.name == "stderr" else sys.stdout,
                )
    nbformat.write(notebook, saida)


if __name__ == "__main__":
    executar(Path(sys.argv[1]), Path(sys.argv[2]))
