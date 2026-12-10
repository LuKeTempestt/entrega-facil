"""Roda DENTRO do contêiner do modo --docker (não chamar no computador do professor).

    python -m entrega.avaliador._conteiner baixar     # fase 0, COM rede, sem código do aluno: caches compartilhados
    python -m entrega.avaliador._conteiner preparar   # fase 1, COM rede: venv e dependências (caches só leitura)
    python -m entrega.avaliador._conteiner rodar      # fase 2, SEM rede: código do aluno + testes

Layout em /work (montado do host): codigo/ (entrega), venv/, figuras/, estado.json, resultado.json, junit.xml.
Testes do professor (opcional) em /testes, somente leitura.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

from . import executor
from ._processo import ambiente_base, comando_uv, executar
from .testes import comando_pytest

WORK = Path(os.environ.get("ENTREGA_WORK", "/work"))
CODIGO = WORK / "codigo"
# Venv num volume Docker (não no bind mount /work): importar pandas a partir de
# uma pasta do Windows montada no contêiner é lento a ponto de estourar o timeout.
VENV = Path(os.environ.get("ENTREGA_VENV", "/venv/ambiente"))
TESTES = Path("/testes")
WHEELHOUSE = Path(os.environ.get("ENTREGA_WHEELHOUSE", "/wheelhouse"))


def _salvar(nome: str, dados: dict) -> None:
    (WORK / nome).write_text(json.dumps(dados, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def _dados_override() -> dict[str, str]:
    return json.loads(os.environ.get("ENTREGA_DADOS_JSON", "{}") or "{}")


# Linha de requirements aceita no wheelhouse compartilhado: só nome do PyPI + versão/marcador.
# URLs, caminhos locais, `-e`, `--index-url` etc. ficam de fora (só o preparo privado os vê).
_REQ_PYPI = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*(\[[A-Za-z0-9._,\s-]*\])?\s*([<>=!~][^@;]*)?(;[^@]*)?$")


def _requisitos_pypi(arquivo: Path) -> list[str]:
    linhas = []
    for bruta in arquivo.read_text(encoding="utf-8", errors="replace").splitlines():
        linha = bruta.split(" #")[0].strip()
        if linha and not linha.startswith("#") and _REQ_PYPI.match(linha):
            linhas.append(linha)
    return linhas


def _publicar_wheels(origem: Path, destino: Path) -> int:
    """Copia wheels novos para o wheelhouse compartilhado de forma atômica (nome temporário + replace)."""
    novos = 0
    for whl in origem.glob("*.whl"):
        alvo = destino / whl.name
        if alvo.exists():
            continue
        parcial = destino / f".{whl.name}.{os.getpid()}.parcial"
        shutil.copyfile(whl, parcial)
        os.replace(parcial, alvo)
        novos += 1
    return novos


def fase_baixar() -> int:
    """Fase 0, COM rede e SEM executar código do aluno; única que grava nos caches compartilhados.

    - dados declarados no manifesto (código do núcleo) -> cache de dados;
    - Python pedido no manifesto (`uv python install`) -> volume de Pythons;
    - wheels do PyPI (`pip download --only-binary :all:`: não roda setup.py) -> wheelhouse.
    A fase de preparo (que roda builds de sdist do aluno) vê tudo isso só para leitura.
    """
    from entrega import manifesto as mod_manifesto
    from entrega.executor import resolver_bases

    saida: dict = {"ok": True, "dados": {}, "wheels_novos": 0}
    env_uv = ambiente_base()
    try:
        projeto = mod_manifesto.ler(CODIGO / mod_manifesto.NOME_MANIFESTO)
    except Exception as exc:  # noqa: BLE001 - o preparo repete a leitura e informa o erro
        saida["aviso"] = f"{type(exc).__name__}: {exc}"
        print(json.dumps(saida))
        return 0
    try:
        env = resolver_bases(projeto, CODIGO.resolve(), _dados_override())
        saida["dados"] = {b.nome: env[mod_manifesto.variavel_dados(b.nome)] for b in projeto.dados}
    except executor.BaseInacessivel as exc:
        saida.update(ok=False, status="base_inacessivel", mensagem=str(exc))
        print(json.dumps(saida, ensure_ascii=False))
        return 0
    s = executar([*comando_uv(), "python", "find", projeto.python], env=env_uv, timeout=60)
    if s.returncode != 0:
        executar([*comando_uv(), "python", "install", projeto.python], env=env_uv, timeout=900)
    requisitos = CODIGO / projeto.dependencias
    pypi = _requisitos_pypi(requisitos) if requisitos.is_file() else []
    # Marcador por conjunto de requisitos + Python: alunos da mesma atividade repetem o mesmo
    # requirements, e aí nem o pip roda (só a fase baixar, confiável, grava aqui).
    chave = hashlib.sha256("\n".join([projeto.python.strip(), *sorted(pypi)]).encode()).hexdigest()[:24]
    marcador = WHEELHOUSE / ".feitos" / chave
    if pypi and WHEELHOUSE.is_dir() and not marcador.exists():
        tmp = Path(tempfile.mkdtemp(prefix="entrega-wheels-"))
        (tmp / "req.txt").write_text("\n".join(pypi) + "\n", encoding="utf-8")
        if projeto.python.strip() == f"{sys.version_info.major}.{sys.version_info.minor}":
            python_pip = sys.executable  # mesmo Python da imagem: o pip dela baixa as tags certas
        else:
            venv_pip = tmp / "pip"
            executar([*comando_uv(), "venv", "--quiet", "--seed", "--python", projeto.python, str(venv_pip)],
                     env=env_uv, timeout=300)
            python_pip = str(venv_pip / "bin" / "python")
        pip = [python_pip, "-m", "pip", "download", "--isolated", "--quiet", "--disable-pip-version-check",
               "--only-binary", ":all:", "--cert", "/etc/ssl/certs/ca-certificates.crt",
               "--find-links", str(WHEELHOUSE), "-d", str(tmp / "baixados"), "-r", str(tmp / "req.txt")]
        # Tudo já no wheelhouse? Então nem consulta o PyPI.
        s = executar([*pip, "--no-index"], cwd=tmp, env=env_uv, timeout=300)
        if s.returncode != 0:
            s = executar([*pip, "--index-url", "https://pypi.org/simple"], cwd=tmp, env=env_uv, timeout=900)
        saida["wheels_novos"] = _publicar_wheels(tmp / "baixados", WHEELHOUSE) if (tmp / "baixados").is_dir() else 0
        saida["wheels_ok"] = s.returncode == 0
        if s.returncode == 0:
            marcador.parent.mkdir(exist_ok=True)
            marcador.touch()
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps(saida, ensure_ascii=False))
    return 0


def fase_preparar() -> int:
    estado: dict = {"ok": False}
    try:
        preparo = executor.preparar(CODIGO, dados=_dados_override(), venv=VENV)
        estado.update(ok=True, env=dict(preparo.env), python=str(preparo.python), manifesto=preparo.manifesto)
        if TESTES.exists():
            s = executar([*comando_uv(), "pip", "install", "--quiet", "--python", str(preparo.python), "pytest"],
                         env=ambiente_base(), timeout=600)
            estado["pytest_instalado"] = s.returncode == 0
        executor.fechar(preparo)
    except executor.BaseInacessivel as exc:
        estado.update(status="base_inacessivel", mensagem=str(exc))
    except executor.ErroDependencia as exc:
        estado.update(status="erro_dependencia", mensagem=str(exc))
    except Exception as exc:  # noqa: BLE001
        estado.update(status="erro_execucao", mensagem=f"{type(exc).__name__}: {exc}", traceback=traceback.format_exc())
    _salvar("estado.json", estado)
    return 0


def fase_rodar(timeout: float) -> int:
    estado = json.loads((WORK / "estado.json").read_text(encoding="utf-8"))
    # Sem rede: dados já baixados entram como override e o uv não tenta a internet.
    os.environ.update(estado.get("env", {}))
    os.environ["UV_OFFLINE"] = "1"
    resultado: dict
    try:
        preparo = executor.preparar(CODIGO, dados=_dados_override(), venv=VENV)
        preparo.env.update(_ganchos_env())
        r = executor.rodar(preparo, timeout=timeout)
        resultado = {k: getattr(r, k) for k in ("status", "returncode", "stdout", "stderr", "duracao_s", "mensagem")}
        resultado["arquivos_gerados"] = [str(p) for p in r.arquivos_gerados]
        if TESTES.exists() and estado.get("pytest_instalado"):
            env = ambiente_base(dict(preparo.env))
            env["PYTHONPATH"] = str(CODIGO)
            env["ENTREGA_PASTA"] = str(CODIGO)
            junit = WORK / "junit.xml"
            s = executar(comando_pytest(str(preparo.python), str(TESTES), str(junit)), cwd=CODIGO, env=env, timeout=timeout)
            resultado["testes_log"] = s.stdout + "\n" + s.stderr
            resultado["testes_timeout"] = s.estourou_tempo
        executor.fechar(preparo)
    except Exception as exc:  # noqa: BLE001
        resultado = {"status": "erro_execucao", "mensagem": f"{type(exc).__name__}: {exc}", "stderr": traceback.format_exc(),
                     "stdout": "", "returncode": None, "duracao_s": 0.0}
    _salvar("resultado.json", resultado)
    return 0


def _ganchos_env() -> dict[str, str]:
    ganchos = Path(__file__).with_name("_ganchos")
    return {"PYTHONPATH": str(ganchos), "MPLBACKEND": "module://_entrega_mpl", "ENTREGA_FIGURAS": str(WORK / "figuras")}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["baixar"]:
        return fase_baixar()
    if argv[:1] == ["preparar"]:
        return fase_preparar()
    if argv[:1] == ["rodar"]:
        return fase_rodar(float(argv[1]) if len(argv) > 1 else 600)
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
