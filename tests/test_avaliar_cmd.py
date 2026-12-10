"""professor/avaliar.cmd entrega o nome do .zip intacto ao `entrega avaliar` (m39).

Antes, com EnableDelayedExpansion, "!" e "^" sumiam: "Relatório final! (1).zip" virava
"Relatório final (1).zip", que pode ser o .zip de OUTRO aluno. Roda o .cmd de verdade, com
o uvx real e ENTREGA_ORIGEM apontando para este repositório (nada é baixado do GitHub).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile

import pytest

from _apoio import PROJETO

CMD = PROJETO / "professor" / "avaliar.cmd"

pytestmark = [
    pytest.mark.skipif(sys.platform != "win32", reason="avaliar.cmd só roda no Windows"),
    pytest.mark.skipif(shutil.which("uvx") is None, reason="não verifiquei: uvx não está no PATH"),
]


def _rodar(tmp_path, linha: str, entrada: bytes | None = None, sem_pausa: bool = True):
    env = {**os.environ, "ENTREGA_ORIGEM": str(PROJETO), "ENTREGA_NAO_ABRIR": "1", "UV_SYSTEM_CERTS": "1"}
    if sem_pausa:
        env["ENTREGA_SEM_PAUSA"] = "1"
    else:
        env.pop("ENTREGA_SEM_PAUSA", None)
    r = subprocess.run(linha, cwd=tmp_path, env=env, capture_output=True, input=entrada, timeout=600)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


@pytest.mark.parametrize("nome", [
    "Relatório final! (1).zip",
    "Olá^ mundo!!.zip",
    "a & b.zip",
    "nota 100% de 50%.zip",
    "x %NAO_EXISTE_XYZ% y.zip",  # variável inexistente: o cmd /c não expande
])
def test_nome_com_caracteres_especiais_chega_intacto(tmp_path, nome):
    rc, _, erro = _rodar(tmp_path, f'cmd.exe /d /s /c ""{CMD}" "{nome}""')
    assert rc == 2
    assert f"Erro: Arquivo ou pasta não encontrado: {nome}" in erro, erro[-600:]


def test_zip_real_com_exclamacao_e_avaliado(tmp_path):
    nome = "Relatório final! (1).zip"
    with zipfile.ZipFile(tmp_path / nome, "w") as z:
        z.writestr("main.py", "print('rodei o certo')\n")
    rc, saida, erro = _rodar(tmp_path, f'cmd.exe /d /s /c ""{CMD}" "{nome}""')
    assert rc == 0, erro[-800:]
    assert "Avaliando Relatório final! (1).zip (venv uv)" in saida
    html = tmp_path / "relatorio_Relatório final! (1)" / "relatorio.html"
    assert "rodei o certo" in html.read_text(encoding="utf-8")


def test_caminho_colado_com_aspas_e_exclamacao(tmp_path):
    """Sem argumento, o .cmd pergunta o caminho; "Copiar como caminho" do Explorador traz aspas."""
    # Sem acento de propósito: pela entrada redirecionada o cmd lê na página de código da máquina
    # (no runner do GitHub não é cp850; o console real lê Unicode). Acentos no nome já são
    # cobertos pelos testes que passam o nome como argumento.
    colado = f'"{tmp_path}\\Relatorio final! (1).zip"\r\n\r\n'.encode("ascii")
    rc, saida, erro = _rodar(tmp_path, f'cmd.exe /d /s /c ""{CMD}""', entrada=colado, sem_pausa=False)
    assert rc == 2
    assert f"Arquivo ou pasta não encontrado: {tmp_path}\\Relatorio final! (1).zip" in erro, erro[-600:]
