"""Comandos de preparação, validação e execução de entregas."""

import argparse
import os
import sys
from importlib.metadata import version
from pathlib import Path
from urllib.parse import urlsplit

import typer
import yaml
from entrega.erros import ErroEntrega, ErroManifesto
from entrega.executor import preparar_e_rodar
from entrega.projeto import empacotar as criar_zip

from entrega import ambiente, inspecao, manifesto

app = typer.Typer(no_args_is_help=True, add_completion=False)


@app.callback(invoke_without_command=True)
def opcoes_globais(
    versao: bool = typer.Option(
        False, "--version", is_eager=True, help="Mostra a versão instalada."
    ),
) -> None:
    """Prepara, executa e avalia entregas acadêmicas."""
    if versao:
        typer.echo(f"entrega {version('entrega')}")
        raise typer.Exit()


def _raiz(pasta: Path | None) -> Path:
    return pasta.resolve() if pasta else manifesto.localizar().parent


def _falhar(erro: ErroEntrega | OSError) -> None:
    typer.echo(str(erro), err=True)
    raise typer.Exit(1)


def _fontes(valor: str) -> dict[str, str]:
    if valor.startswith("kaggle:"):
        return {"kaggle": valor.removeprefix("kaggle:").strip()}
    partes = urlsplit(valor)
    if partes.hostname in {"kaggle.com", "www.kaggle.com"} and partes.path.startswith(
        "/datasets/"
    ):
        return {"kaggle": partes.path.removeprefix("/datasets/").strip("/")}
    if partes.scheme in {"http", "https"}:
        return {"url": valor}
    return {"caminho": valor}


def _assistente_dados() -> list[dict[str, str | list[dict[str, str]]]]:
    bases = []
    while typer.confirm("Adicionar uma base de dados?", default=False):
        nome = typer.prompt("Nome da base")
        fontes = [_fontes(typer.prompt("Link, caminho relativo ou kaggle:dono/base"))]
        while typer.confirm("Adicionar outra fonte para a mesma base?", default=False):
            fontes.append(
                _fontes(typer.prompt("Link, caminho relativo ou kaggle:dono/base"))
            )
        glob = typer.prompt(
            "Glob para selecionar arquivo em ZIP ou pasta",
            default="",
            show_default=False,
        )
        base = {"nome": nome, "fontes": fontes}
        if glob:
            base["arquivo"] = glob
        bases.append(base)
    return bases


@app.command()
def init(pasta: Path = typer.Argument(Path("."))) -> None:
    """Cria o manifesto e sugere dependências a partir dos imports."""
    raiz = pasta.resolve()
    caminho = raiz / manifesto.NOME_MANIFESTO
    if caminho.exists():
        _falhar(ErroManifesto(f"Já existe um manifesto em {caminho}."))
    if not raiz.is_dir():
        _falhar(ErroManifesto(f"Pasta da entrega não encontrada: {raiz}."))
    requisitos = raiz / "requirements.txt"
    pyproject = raiz / "pyproject.toml"
    arquivo_deps = (
        pyproject.name
        if pyproject.is_file() and not requisitos.exists()
        else requisitos.name
    )
    entradas = sorted([*raiz.glob("*.py"), *raiz.glob("*.ipynb")])
    sugestao = (
        "main.py" if (raiz / "main.py").is_file() or not entradas else entradas[0].name
    )
    conteudo = {
        "aluno": {
            "nome": typer.prompt("Nome do aluno"),
            "matricula": typer.prompt("Matrícula"),
        },
        "atividade": typer.prompt("Atividade"),
        "python": typer.prompt("Versão do Python", default="3.11"),
        "entrada": typer.prompt("Arquivo de entrada", default=sugestao),
        "dependencias": arquivo_deps,
        "dados": _assistente_dados(),
        "saidas": ["resultados/"],
    }
    try:
        manifesto.Manifesto.model_validate(conteudo)
        imports = inspecao.adivinhar_dependencias(raiz)
        if arquivo_deps == requisitos.name and not requisitos.exists():
            with requisitos.open("x", encoding="utf-8") as stream:
                stream.writelines(f"{item}\n" for item in imports)
            typer.echo(
                f"Dependências sugeridas em {requisitos.name}: {', '.join(imports) or 'nenhuma'}."
            )
        elif imports:
            typer.echo(
                f"Revise os imports detectados nas dependências: {', '.join(imports)}."
            )
        with caminho.open("x", encoding="utf-8") as stream:
            yaml.safe_dump(conteudo, stream, allow_unicode=True, sort_keys=False)
    except (ErroEntrega, OSError) as erro:
        _falhar(erro)
    typer.echo(f"Manifesto criado em {caminho}.")


@app.command()
def check(
    pasta: Path | None = typer.Argument(None),
    timeout_preparo: float | None = typer.Option(
        None, "--timeout-preparo", help="Prazo da instalação, em segundos."
    ),
) -> None:
    """Testa as bases e verifica imports em um ambiente novo."""
    try:
        avisos, erros = inspecao.verificar(
            _raiz(pasta), timeout_preparo=timeout_preparo
        )
    except (ErroEntrega, OSError) as erro:
        _falhar(erro)
        return
    for aviso in avisos:
        typer.echo(f"Aviso: {aviso}", err=True)
    for erro in erros:
        typer.echo(f"Erro: {erro}", err=True)
    if erros:
        raise typer.Exit(1)
    typer.echo("Verificação concluída.")


@app.command()
def run(
    origem: str | None = typer.Argument(None),
    dados: list[str] | None = typer.Option(
        None, "--dados", help="Substitui uma base: nome=caminho-ou-URL."
    ),
    timeout: float = typer.Option(
        600, min=0.01, help="Prazo da execução, em segundos."
    ),
    timeout_preparo: float | None = typer.Option(
        None, "--timeout-preparo", help="Prazo da instalação, em segundos."
    ),
) -> None:
    """Executa uma pasta, um ZIP ou um repositório GitHub em um venv novo."""
    overrides: dict[str, str] = {}
    for item in dados or []:
        nome, igual, valor = item.partition("=")
        if not igual or not nome.strip() or not valor.strip():
            raise typer.BadParameter(
                "Use --dados nome=caminho-ou-URL.", param_hint="--dados"
            )
        overrides[nome] = valor
    try:
        alvo = origem or str(_raiz(None))
    except ErroEntrega as erro:
        _falhar(erro)
        return
    resultado = preparar_e_rodar(
        alvo, overrides, timeout, timeout_preparo=timeout_preparo
    )
    if resultado.stdout:
        typer.echo(resultado.stdout, nl=False)
    if resultado.stderr:
        typer.echo(resultado.stderr, nl=False, err=True)
    for arquivo in resultado.arquivos_gerados:
        typer.echo(f"Arquivo gerado: {arquivo}")
    typer.echo(resultado.mensagem, err=resultado.status != "ok")
    if resultado.status != "ok":
        raise typer.Exit(124 if resultado.status == "timeout" else 1)


@app.command()
def empacotar(
    pasta: Path | None = typer.Argument(None),
    saida: Path | None = typer.Option(
        None, "--saida", "-o", help="Caminho do ZIP de entrega."
    ),
) -> None:
    """Cria um ZIP sem ambientes virtuais, caches e saídas geradas."""
    try:
        raiz = _raiz(pasta)
        destino = saida or raiz.parent / f"{raiz.name}.zip"
        if destino.suffix.lower() != ".zip":
            raise ErroManifesto("Use a extensão .zip para o destino.")
        typer.echo(f"ZIP criado em {criar_zip(raiz, destino)}.")
    except (ErroEntrega, OSError) as erro:
        _falhar(erro)


@app.command(
    context_settings={
        "allow_extra_args": True,
        "ignore_unknown_options": True,
        "help_option_names": [],
    }
)
def avaliar(ctx: typer.Context) -> None:
    """Avalia entregas em lote pelo módulo do professor."""
    try:
        from entrega.avaliador.cli import registrar
    except ModuleNotFoundError as erro:
        if erro.name not in {"entrega.avaliador", "entrega.avaliador.cli"}:
            raise
        typer.echo(
            "O módulo do avaliador está indisponível nesta instalação.", err=True
        )
        raise typer.Exit(1) from erro
    parser = argparse.ArgumentParser(prog="entrega")
    avaliar_parser = registrar(parser.add_subparsers(required=True))
    avaliar_parser.add_argument(
        "--timeout-preparo",
        type=float,
        help="Prazo da instalação com uv no modo local, em segundos.",
    )
    args = parser.parse_args(["avaliar", *ctx.args])
    if args.timeout_preparo is None:
        raise typer.Exit(args.func(args))
    try:
        prazo = ambiente.prazo_instalacao(args.timeout_preparo)
    except ErroEntrega as erro:
        avaliar_parser.error(str(erro))
    variavel = ambiente.VAR_TIMEOUT_PREPARO
    anterior = os.environ.get(variavel)
    os.environ[variavel] = str(prazo)
    try:
        codigo = args.func(args)
    finally:
        if anterior is None:
            os.environ.pop(variavel, None)
        else:
            os.environ[variavel] = anterior
    raise typer.Exit(codigo)


def _saida_utf8() -> None:
    """Acentos em UTF-8 também quando a saída vai para arquivo ou pipe no Windows (cp1252)."""
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def main() -> None:
    from entrega.remotas import configurar_tls

    configurar_tls()
    _saida_utf8()
    app()
