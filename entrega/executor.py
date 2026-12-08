"""Interface de preparação e execução usada pelo CLI e pelo avaliador."""

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from shutil import copy2
from subprocess import TimeoutExpired
from tempfile import TemporaryDirectory, mkdtemp
from time import monotonic
from typing import Literal, Self

from entrega import ambiente, cache, fontes, manifesto, processo
from entrega.erros import BaseInacessivel, ErroDependencia, ErroEntrega, ErroManifesto
from entrega.manifesto import Manifesto, caminho_interno, variavel_dados
from entrega.projeto import abrir_projeto, arquivos_projeto

Status = Literal[
    "ok", "erro_dependencia", "base_inacessivel", "timeout", "erro_execucao"
]
_FIGURAS = frozenset({".png", ".jpg", ".jpeg", ".svg", ".pdf", ".webp", ".gif"})


@dataclass(frozen=True, slots=True)
class Preparo:
    python: Path
    env: dict[str, str]
    manifesto: Manifesto
    entrada: Path
    raiz: Path
    _temporario: TemporaryDirectory[str] | None = None

    def fechar(self) -> None:
        """Libera o ambiente virtual temporário criado pelo núcleo."""
        if self._temporario is not None:
            self._temporario.cleanup()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.fechar()


@dataclass(frozen=True, slots=True)
class ResultadoExecucao:
    status: Status
    returncode: int | None
    stdout: str
    stderr: str
    duracao_s: float
    mensagem: str
    arquivos_gerados: list[Path]


Resultado = ResultadoExecucao


def resolver_bases(
    projeto: Manifesto, raiz: Path, dados: Mapping[str, str] | None = None
) -> dict[str, str]:
    """Converte todas as bases em variáveis de ambiente com caminhos absolutos."""
    fornecidos = dados or {}
    desconhecidos = fornecidos.keys() - {base.nome for base in projeto.dados}
    if desconhecidos:
        raise BaseInacessivel(
            "Bases desconhecidas em --dados: " + ", ".join(sorted(desconhecidos))
        )
    resolvidos: dict[str, str] = {}
    for base in projeto.dados:
        variavel = variavel_dados(base.nome)
        override = fornecidos.get(base.nome, os.environ.get(variavel))
        arquivo = fontes.resolver(base, raiz, override)
        try:
            resolvidos[variavel] = str(cache.guardar(arquivo).resolve())
        except (ErroEntrega, OSError) as erro:
            raise BaseInacessivel(
                f"Não foi possível guardar a base {base.nome!r} no cache: {erro}"
            ) from erro
    return resolvidos


def preparar(
    pasta: Path,
    *,
    dados: Mapping[str, str] | None = None,
    venv: Path | None = None,
    timeout_preparo: float | None = None,
) -> Preparo:
    """Valida os caminhos, resolve todas as bases e prepara o ambiente uv."""
    raiz = pasta.resolve()
    projeto = manifesto.ler(raiz / manifesto.NOME_MANIFESTO)
    entrada = caminho_interno(raiz, projeto.entrada)
    if not entrada.is_file():
        raise ErroManifesto(f"Entrada não encontrada: {projeto.entrada}.")
    dados_efetivos = dict(dados or {})
    if cache.modo_offline() and venv is not None and (venv / "pyvenv.cfg").is_file():
        # O avaliador repassa o override original e os caminhos preparados ao contêiner sem rede.
        for base in projeto.dados:
            valor = os.environ.get(variavel_dados(base.nome))
            if valor:
                local = Path(valor).resolve()
                if local.is_file() and local.is_relative_to(
                    cache.raiz_cache().resolve()
                ):
                    dados_efetivos[base.nome] = str(local)
    env = resolver_bases(projeto, raiz, dados_efetivos)
    temporario = TemporaryDirectory(prefix="entrega-venv-") if venv is None else None
    destino = (
        Path(temporario.name) / "venv"
        if temporario is not None
        else Path(venv).resolve()
    )
    try:
        python = ambiente.criar_ambiente(
            projeto,
            raiz,
            destino,
            arquivos=map(Path, env.values()),
            timeout_preparo=timeout_preparo,
        )
    except (ErroEntrega, OSError):
        if temporario is not None:
            temporario.cleanup()
        raise
    return Preparo(python, env, projeto, entrada, raiz, temporario)


def _artefatos(preparo: Preparo, notebook: Path) -> dict[Path, tuple[int, int]]:
    saidas = [
        caminho_interno(preparo.raiz, saida) for saida in preparo.manifesto.saidas
    ]
    itens = {}
    for arquivo in arquivos_projeto(preparo.raiz):
        if (
            arquivo == notebook
            or arquivo.suffix.lower() in _FIGURAS
            or any(arquivo.is_relative_to(saida) for saida in saidas)
        ):
            try:
                medida = arquivo.stat()
            except FileNotFoundError:
                continue
            itens[arquivo] = (medida.st_mtime_ns, medida.st_size)
    return itens


def _texto(valor: str | bytes | None) -> str:
    return (
        valor.decode("utf-8", errors="replace")
        if isinstance(valor, bytes)
        else (valor or "")
    )


def rodar(
    preparo: Preparo, *, timeout: float = 600, cwd: Path | None = None
) -> ResultadoExecucao:
    """Executa Python ou notebook com o interpretador do ambiente preparado."""
    inicio = monotonic()
    if not isfinite(timeout) or timeout <= 0:
        return ResultadoExecucao(
            "erro_execucao",
            None,
            "",
            "",
            0,
            "Informe um timeout positivo e finito.",
            [],
        )
    notebook = preparo.entrada.with_suffix(".executado.ipynb")
    anteriores = _artefatos(preparo, notebook)
    env = ambiente.ambiente_execucao(preparo.python) | preparo.env
    comando = [str(preparo.python), str(preparo.entrada)]
    if preparo.entrada.suffix.lower() == ".ipynb":
        comando = [
            str(preparo.python),
            "-m",
            "entrega.notebook",
            str(preparo.entrada),
            str(notebook),
        ]
    try:
        finalizado = processo.executar(comando, cwd or preparo.raiz, env, timeout)
    except TimeoutExpired as erro:
        return ResultadoExecucao(
            "timeout",
            None,
            _texto(erro.stdout),
            _texto(erro.stderr),
            monotonic() - inicio,
            f"A execução excedeu {timeout:g} s.",
            [],
        )
    except OSError as erro:
        return ResultadoExecucao(
            "erro_execucao", None, "", "", monotonic() - inicio, str(erro), []
        )

    atuais = _artefatos(preparo, notebook)
    gerados = sorted(
        arquivo
        for arquivo, estado in atuais.items()
        if anteriores.get(arquivo) != estado
    )
    codigo = finalizado.returncode
    stderr_limpo = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", finalizado.stderr)
    ultima_linha = stderr_limpo.rstrip().rsplit("\n", 1)[-1].strip()
    status: Status
    if codigo == 0:
        status, mensagem = "ok", "Execução concluída."
    elif re.match(r"^(?:ModuleNotFoundError|ImportError)(?::|$)", ultima_linha):
        status, mensagem = "erro_dependencia", ultima_linha
    else:
        status, mensagem = "erro_execucao", f"A entrada saiu com código {codigo}."
    return ResultadoExecucao(
        status,
        codigo,
        finalizado.stdout,
        finalizado.stderr,
        monotonic() - inicio,
        mensagem,
        gerados,
    )


def preparar_e_rodar(
    origem: str | Path,
    dados_override: Mapping[str, str] | None = None,
    timeout: float = 600,
    *,
    dados: Mapping[str, str] | None = None,
    venv: Path | None = None,
    timeout_preparo: float | None = None,
) -> ResultadoExecucao:
    """Aceita pasta, ZIP ou URL. A duração inclui a preparação."""
    inicio = monotonic()
    try:
        if dados_override is not None and dados is not None:
            raise ErroManifesto("Informe dados ou dados_override, uma vez.")
        with abrir_projeto(origem) as raiz:
            with preparar(
                raiz,
                dados=dados if dados is not None else dados_override,
                venv=venv,
                timeout_preparo=timeout_preparo,
            ) as preparo:
                resultado = rodar(preparo, timeout=timeout)
            gerados = resultado.arquivos_gerados
            if gerados and not Path(origem).expanduser().is_dir():
                pasta_resultado = Path(mkdtemp(prefix="entrega-resultados-"))
                preservados = []
                for arquivo in gerados:
                    destino = pasta_resultado / arquivo.relative_to(raiz)
                    destino.parent.mkdir(parents=True, exist_ok=True)
                    copy2(arquivo, destino)
                    preservados.append(destino)
                gerados = preservados
            return ResultadoExecucao(
                resultado.status,
                resultado.returncode,
                resultado.stdout,
                resultado.stderr,
                monotonic() - inicio,
                resultado.mensagem,
                gerados,
            )
    except ErroDependencia as erro:
        return ResultadoExecucao(
            "erro_dependencia", None, "", "", monotonic() - inicio, str(erro), []
        )
    except BaseInacessivel as erro:
        return ResultadoExecucao(
            "base_inacessivel", None, "", "", monotonic() - inicio, str(erro), []
        )
    except (ErroEntrega, OSError, ValueError) as erro:
        return ResultadoExecucao(
            "erro_execucao", None, "", "", monotonic() - inicio, str(erro), []
        )
