"""`entrega avaliar ENTREGA` — linha de comando do professor, para UMA entrega.

O CLI principal (entrega/cli.py) liga este parser com `registrar(subparsers)`.
Também roda sozinho: python -m entrega.avaliador ENTREGA [opções]
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import webbrowser
from pathlib import Path

from entrega.erros import ErroEntrega

AJUDA = "Avalia o .zip de um aluno e gera o relatório."
EXEMPLOS = """exemplos:
  entrega avaliar ana_silva.zip
  entrega avaliar ana_silva.zip --docker
  entrega avaliar ana_silva.zip --testes testes_professor/ --timeout 300
  entrega avaliar ana_silva.zip --dados estudantes=C:/bases/estudantes.csv
  entrega avaliar https://github.com/aluno/atividade

ENTREGA é UM .zip, UMA pasta de aluno ou UM link (GitHub, Google Drive ou .zip na web).
O relatório vai para relatorio_<nome>/ na pasta atual (relatorio_<nome>_2 se já existir)
e abre no navegador ao final. Para o próximo aluno, rode de novo com o .zip dele.
"""
# Decisão do João (0.1.2): o padrão continua sem Docker, com este aviso só no terminal.
AVISO_SEM_DOCKER = (
    "Aviso: sem --docker, o código do aluno roda com as permissões da sua conta; "
    "para entrega de origem desconhecida, use --docker."
)
VAR_NAO_ABRIR = "ENTREGA_NAO_ABRIR"


def configurar(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
    p.add_argument("entrega", metavar="ENTREGA", help="o .zip do aluno, a pasta dele ou um link (GitHub, Drive, .zip na web)")
    p.add_argument("--saida", "-o", metavar="PASTA",
                   help="pasta do relatório (padrão: relatorio_<nome da entrega> na pasta atual, sem apagar outro)")
    p.add_argument("--nao-abrir", action="store_true",
                   help=f"não abre o relatório no navegador ao final (o mesmo que {VAR_NAO_ABRIR}=1)")
    p.add_argument("--testes", metavar="PASTA", help="pasta com testes pytest do professor (avançado)")
    p.add_argument("--timeout", type=float, default=600, metavar="S",
                   help="segundos para o código do aluno rodar (padrão: 600)")
    p.add_argument("--timeout-preparo", type=float, default=None, metavar="S",
                   help="prazo da instalação das dependências (padrão: ENTREGA_TIMEOUT_PREPARO ou 300); vale também no --docker")
    p.add_argument("--docker", action="store_true", help="roda a entrega em contêiner sem rede, sem root e com limites")
    p.add_argument("--cpus", default="1", metavar="N", help="limite de CPU no modo --docker (padrão: 1)")
    p.add_argument("--memoria", default="2g", metavar="M", help="limite de memória no modo --docker (padrão: 2g)")
    p.add_argument("--dados", action="append", default=[], metavar="NOME=VALOR",
                   help="troca a base NOME por um caminho ou URL (pode repetir)")
    p.set_defaults(func=executar_cli)
    return p


def registrar(subparsers) -> argparse.ArgumentParser:
    p = subparsers.add_parser("avaliar", help=AJUDA, description=AJUDA, epilog=EXEMPLOS,
                              formatter_class=argparse.RawDescriptionHelpFormatter)
    return configurar(p)


def nome_padrao(base: Path, ident: str) -> Path:
    nome = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", ident).strip(" .-") or "entrega"
    return base / f"relatorio_{nome}"


def pasta_livre(destino: Path) -> Path:
    """A pasta pedida se estiver livre (ou vazia); senão _2, _3...: nunca sobrescreve o relatório de outro aluno."""
    candidata, n = destino, 2
    while candidata.exists() and (not candidata.is_dir() or any(candidata.iterdir())):
        candidata, n = destino.with_name(f"{destino.name}_{n}"), n + 1
    return candidata


def _abrir_no_navegador(html: Path) -> None:
    try:
        webbrowser.open(html.resolve().as_uri())
    except Exception:  # noqa: BLE001 - sem navegador (servidor, Colab): o caminho já foi impresso
        pass


def executar_cli(args: argparse.Namespace) -> int:
    try:
        from .avaliar import Config, avaliar_entrega
        from .coleta import entrega_unica
        from .relatorio import gerar_html
    except ImportError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2

    prazo = args.timeout_preparo
    if prazo is not None:
        if not (0 < prazo < float("inf")):
            print("--timeout-preparo precisa ser um número de segundos maior que zero.", file=sys.stderr)
            return 2
        # Canal combinado com o núcleo: ele lê ENTREGA_TIMEOUT_PREPARO no preparo;
        # o modo --docker repassa a variável ao contêiner.
        os.environ["ENTREGA_TIMEOUT_PREPARO"] = str(prazo)

    try:
        item = entrega_unica(args.entrega)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    dados = {}
    for par in args.dados:
        if "=" not in par:
            print(f"--dados espera NOME=VALOR, recebi: {par}", file=sys.stderr)
            return 2
        nome, valor = (parte.strip() for parte in par.split("=", 1))
        if not nome or not valor:
            # Vazio viraria a pasta do professor e poderia pegar outro CSV.
            print(f"--dados espera NOME=VALOR com os dois preenchidos, recebi: {par!r}", file=sys.stderr)
            return 2
        if not re.match(r"https?://", valor, re.IGNORECASE):
            if args.docker:
                print("--dados com arquivo do seu computador não funciona no --docker (o contêiner não vê seus "
                      "arquivos). Use um link (URL) ou rode sem --docker.", file=sys.stderr)
                return 2
            # Relativo à pasta onde o professor rodou o comando, não à entrega extraída.
            valor = str(Path(valor).expanduser().resolve())
        dados[nome] = valor
    testes = Path(args.testes) if args.testes else None
    if testes and not testes.is_dir():
        print(f"Pasta de testes não encontrada: {testes}", file=sys.stderr)
        return 2
    saida = pasta_livre(Path(args.saida).resolve() if args.saida else nome_padrao(Path.cwd(), item.ident))
    if not args.docker:
        print(AVISO_SEM_DOCKER, file=sys.stderr, flush=True)
    cfg = Config(saida=saida, timeout=args.timeout, testes=testes.resolve() if testes else None, docker=args.docker,
                 cpus=args.cpus, memoria=args.memoria, dados=dados)
    try:
        reg = avaliar_entrega(item, cfg)
    except (FileNotFoundError, ValueError, RuntimeError, ErroEntrega) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    html = gerar_html(reg, cfg, saida / "relatorio.html", titulo=reg.atividade or None)
    print(f"Relatório: {html}")
    if not (args.nao_abrir or os.environ.get(VAR_NAO_ABRIR, "").strip() not in {"", "0"}):
        _abrir_no_navegador(html)
    return 0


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
