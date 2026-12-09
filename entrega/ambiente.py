"""Criação do ambiente de dependências com uv."""

import os
import shutil
import subprocess
import sys
import sysconfig
from collections.abc import Iterable, Iterator
from hashlib import sha256
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

from entrega import pacote
from entrega.erros import ErroDependencia
from entrega.manifesto import Manifesto, caminho_interno

VAR_TIMEOUT_PREPARO = "ENTREGA_TIMEOUT_PREPARO"


def prazo_instalacao(segundos: float | None = None) -> float:
    """Resolve o prazo por chamada, variável de ambiente ou padrão de 300 s."""
    valor = (
        segundos if segundos is not None else os.environ.get(VAR_TIMEOUT_PREPARO, "300")
    )
    try:
        prazo = float(valor)
    except ValueError:
        prazo = 0
    if not isfinite(prazo) or prazo <= 0:
        raise ErroDependencia(
            f"Informe um timeout de instalação positivo e finito em {VAR_TIMEOUT_PREPARO} ou no parâmetro."
        )
    return prazo


def _localizar_uv() -> str:
    executavel = shutil.which("uv")
    if executavel is not None:
        return executavel
    nome = "uv.exe" if os.name == "nt" else "uv"
    ao_lado = Path(sys.executable).with_name(nome)
    if ao_lado.is_file():
        return str(ao_lado)
    try:
        from uv import find_uv_bin

        return os.fspath(find_uv_bin())
    except (ImportError, OSError) as erro:
        # O uv run pode isolar o módulo da instalação de usuário do próprio uv.
        scripts_usuario = Path(
            sysconfig.get_path("scripts", scheme=sysconfig.get_preferred_scheme("user"))
        )
        instalado = scripts_usuario / nome
        if instalado.is_file():
            return str(instalado)
        raise ErroDependencia(
            "Não encontrei uv no PATH nem na instalação do Python. Instale uv e tente de novo."
        ) from erro


def _comando_uv(argumentos: list[str], raiz: Path, *, timeout: float = 300) -> None:
    uv = _localizar_uv()
    env = {
        chave: valor
        for chave, valor in os.environ.items()
        if chave not in {"PYTHONPATH", "PYTHONHOME"}
    }
    try:
        processo = subprocess.run(
            [uv, "--no-config", *argumentos],
            cwd=raiz,
            env=env,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as erro:
        operacao = (
            "A instalação" if argumentos[:2] == ["pip", "install"] else "A preparação"
        )
        raise ErroDependencia(f"{operacao} com uv excedeu {timeout:g} s.") from erro
    except OSError as erro:
        raise ErroDependencia(f"Falha ao preparar o ambiente com uv: {erro}") from erro
    if processo.returncode:
        detalhe = (processo.stderr or processo.stdout).strip()
        raise ErroDependencia(f"uv saiu com código {processo.returncode}: {detalhe}")


def criar_ambiente(
    manifesto: Manifesto,
    raiz: Path,
    venv: Path,
    *,
    arquivos: Iterable[Path] = (),
    timeout_preparo: float | None = None,
) -> Path:
    timeout = prazo_instalacao(timeout_preparo)
    dependencias = caminho_interno(raiz, manifesto.dependencias)
    if not dependencias.is_file():
        raise ErroDependencia(
            f"Arquivo de dependências não encontrado: {manifesto.dependencias}."
        )
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    marcador = venv / ".entrega-preparo"
    try:
        nome_wheel, wheel = pacote.wheel(manifesto.entrada, arquivos)
        chave = sha256(wheel)
        chave.update(str(dependencias).encode())
        chave.update(manifesto.python.encode())
        chave.update(dependencias.read_bytes())
        assinatura = chave.hexdigest()
        pronto = f"pronto:{assinatura}"
        pendente = f"pendente:{assinatura}"
        estado = marcador.read_text(encoding="utf-8") if marcador.is_file() else ""
        if (
            estado == pronto
            and python.is_file()
            and (venv / "pyvenv.cfg").is_file()
            and pip_da_venv(python).is_file()
        ):
            return python
        if (
            estado in {pronto, pendente}
            and python.is_file()
            and not pip_da_venv(python).is_file()
        ):
            # Venv desta mesma entrega criada sem pip (versão anterior, com
            # --manter-ambientes): completa o pip e reinstala por cima.
            _comando_uv(
                ["venv", "--seed", "--allow-existing", "--python", manifesto.python, str(venv)],
                raiz,
            )
            marcador.write_text(pendente, encoding="utf-8")
        elif estado != pendente or not python.is_file():
            if venv.exists() and (not venv.is_dir() or any(venv.iterdir())):
                raise ErroDependencia(
                    f"O ambiente {venv} possui outra configuração. Escolha uma pasta vazia."
                )
            # --seed: pip próprio na venv. Sem ele, um `!pip install` do
            # notebook cairia no pip do PATH e instalaria no Python global.
            _comando_uv(
                ["venv", "--seed", "--python", manifesto.python, str(venv)], raiz
            )
            marcador.write_text(pendente, encoding="utf-8")
        with TemporaryDirectory(prefix="entrega-wheel-") as pasta:
            distribuicao = Path(pasta) / nome_wheel
            distribuicao.write_bytes(wheel)
            _comando_uv(
                [
                    "pip",
                    "install",
                    "--python",
                    str(python),
                    "-r",
                    str(dependencias),
                    str(distribuicao),
                ],
                raiz,
                timeout=timeout,
            )
        temporario = marcador.with_suffix(".parcial")
        temporario.write_text(pronto, encoding="utf-8")
        temporario.replace(marcador)
    except OSError as erro:
        raise ErroDependencia(
            f"Não consegui preparar o ambiente {venv}: {erro}"
        ) from erro
    return python


def _env_permitido() -> Iterator[tuple[str, str]]:
    nomes = {
        "HOME",
        "USERPROFILE",
        "PATH",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
        "TMP",
        "TEMP",
        "TMPDIR",
        "LANG",
        "LC_ALL",
        "APPDATA",
        "LOCALAPPDATA",
    }
    return (
        (chave, valor) for chave, valor in os.environ.items() if chave.upper() in nomes
    )


def pip_da_venv(python: Path) -> Path:
    """pip instalado pelo `uv venv --seed`, ao lado do Python da venv."""
    return python.with_name("pip.exe" if os.name == "nt" else "pip")


def ambiente_execucao(python: Path) -> dict[str, str]:
    """Ambiente do processo do aluno e do kernel do notebook.

    A pasta de scripts da venv vem primeiro no PATH (o `!pip` acha o pip da
    venv) e PIP_REQUIRE_VIRTUALENV=1 faz qualquer outro pip recusar instalar
    fora de uma venv.
    """
    scripts = str(python.parent)
    resto = [
        pasta
        for pasta in os.environ.get("PATH", "").split(os.pathsep)
        if pasta and os.path.normcase(pasta) != os.path.normcase(scripts)
    ]
    env = dict(_env_permitido())
    env.update(
        IPYTHONDIR=str(python.parent.parent / ".ipython"),
        JUPYTER_RUNTIME_DIR=str(python.parent.parent / ".jupyter-runtime"),
        PIP_REQUIRE_VIRTUALENV="1",
        PYTHONNOUSERSITE="1",
        PYTHONUNBUFFERED="1",
        PYTHONUTF8="1",
        VIRTUAL_ENV=str(python.parent.parent),
        PATH=os.pathsep.join([scripts, *resto]),
    )
    return env
