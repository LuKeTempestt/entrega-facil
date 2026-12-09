"""`entrega avaliar <lista>` — linha de comando do professor.

Para o Codex ligar no CLI principal:
    from entrega.avaliador.cli import registrar
    registrar(subparsers)          # cria o subcomando "avaliar"
Também roda sozinho: python -m entrega.avaliador <lista> [opções]
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from entrega.erros import ErroEntrega

AJUDA = "Roda muitas entregas de alunos em isolamento e gera relatório HTML + CSV."
EXEMPLOS = """exemplos:
  entrega avaliar links.txt
  entrega avaliar turma.csv --testes testes_professor/ --timeout 300
  entrega avaliar pasta_com_zips/ --docker --cpus 2 --memoria 4g
  entrega avaliar entregas/ --dados estudantes=C:/bases/estudantes.csv

A lista pode ser: .txt (um link ou caminho por linha; "Nome; link" também vale),
.csv (colunas aluno/nome e link/url), pasta com .zip ou pasta com uma subpasta por aluno.
"""
# Decisão do João (0.1.2): o padrão continua sem Docker, com este aviso só no terminal.
AVISO_SEM_DOCKER = (
    "Aviso: sem --docker, o código dos alunos roda com as permissões da sua conta; "
    "para entregas de origem desconhecida, use --docker."
)


def configurar(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
    p.add_argument("lista", help="arquivo .txt/.csv com links, pasta com .zip ou pasta com subpastas")
    p.add_argument("--saida", "-o", default="relatorio_entregas", help="pasta do relatório (padrão: relatorio_entregas)")
    p.add_argument("--testes", help="pasta com testes pytest do professor")
    p.add_argument("--timeout", type=float, default=600, help="segundos por entrega (padrão: 600)")
    p.add_argument("--docker", action="store_true", help="roda cada entrega em contêiner sem rede, sem root e com limites")
    p.add_argument("--cpus", default="1", help="limite de CPU no modo --docker (padrão: 1)")
    p.add_argument("--memoria", default="2g", help="limite de memória no modo --docker (padrão: 2g)")
    p.add_argument("--paralelo", "-j", type=int, default=1, help="quantas entregas ao mesmo tempo (padrão: 1)")
    p.add_argument("--dados", action="append", default=[], metavar="NOME=VALOR",
                   help="troca a base NOME por um caminho ou URL em todas as entregas (pode repetir)")
    p.add_argument("--titulo", help="título do relatório (padrão: atividade do primeiro entrega.yaml)")
    p.add_argument("--manter-ambientes", action="store_true", help="não apaga os venvs depois de avaliar")
    p.add_argument("--timeout-preparo", type=float, default=None, metavar="SEGUNDOS",
                   help="prazo da instalação das dependências (padrão: ENTREGA_TIMEOUT_PREPARO ou 300); vale também no --docker")
    p.set_defaults(func=executar_cli)
    return p


def registrar(subparsers) -> argparse.ArgumentParser:
    # conflict_handler="resolve": o CLI do núcleo (entrega/cli.py) também
    # declara --timeout-preparo neste subparser; os dois gravam a mesma variável.
    p = subparsers.add_parser("avaliar", help=AJUDA, description=AJUDA, epilog=EXEMPLOS,
                              formatter_class=argparse.RawDescriptionHelpFormatter, conflict_handler="resolve")
    return configurar(p)


def executar_cli(args: argparse.Namespace) -> int:
    try:
        from .avaliar import Config, avaliar_lista
        from .relatorio import escrever_csv, gerar_html
    except ImportError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2

    prazo = getattr(args, "timeout_preparo", None)
    if prazo is not None:
        if not (0 < prazo < float("inf")):
            print("--timeout-preparo precisa ser um número de segundos maior que zero.", file=sys.stderr)
            return 2
        # Canal combinado com o núcleo: ele lê ENTREGA_TIMEOUT_PREPARO no preparo;
        # o modo --docker repassa a variável ao contêiner.
        os.environ["ENTREGA_TIMEOUT_PREPARO"] = str(prazo)

    dados = {}
    for par in args.dados:
        if "=" not in par:
            print(f"--dados espera NOME=VALOR, recebi: {par}", file=sys.stderr)
            return 2
        nome, valor = par.split("=", 1)
        dados[nome.strip()] = valor.strip()
    testes = Path(args.testes) if args.testes else None
    if testes and not testes.is_dir():
        print(f"Pasta de testes não encontrada: {testes}", file=sys.stderr)
        return 2
    saida = Path(args.saida).resolve()
    if not args.docker:
        print(AVISO_SEM_DOCKER, file=sys.stderr, flush=True)
    cfg = Config(saida=saida, timeout=args.timeout, testes=testes.resolve() if testes else None, docker=args.docker,
                 cpus=args.cpus, memoria=args.memoria, paralelo=args.paralelo, dados=dados,
                 manter_ambientes=args.manter_ambientes)
    try:
        registros = avaliar_lista(args.lista, cfg)
    except (FileNotFoundError, ValueError, RuntimeError, ErroEntrega) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    titulo = args.titulo or _titulo(cfg)
    html = gerar_html(registros, cfg, saida / "relatorio.html", titulo=titulo)
    csv = escrever_csv(registros, saida / "relatorio.csv", cfg)
    ok = sum(r.status == "ok" for r in registros)
    print(f"\n{ok}/{len(registros)} entregas ok.\nRelatório: {html}\nPlanilha:  {csv}")
    return 0


def _titulo(cfg) -> str | None:
    try:
        import yaml
    except ImportError:
        return None
    for man in sorted((cfg.saida / "_trabalho").glob("*/codigo/**/entrega.yaml")):
        try:
            atividade = (yaml.safe_load(man.read_text(encoding="utf-8")) or {}).get("atividade")
        except Exception:  # noqa: BLE001
            continue
        if atividade:
            return str(atividade)
    return None


def main(argv: list[str] | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="entrega avaliar", description=AJUDA, epilog=EXEMPLOS,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    configurar(p)
    args = p.parse_args(argv)
    return args.func(args)
