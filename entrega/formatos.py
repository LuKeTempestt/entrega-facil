"""Leitura em DataFrame pandas dos formatos tabulares suportados."""

import csv
import re
from pathlib import Path

import pandas as pd

from entrega.erros import ErroFormato


def _delimitador(sample: str) -> str:
    linhas = [linha for linha in sample.splitlines() if linha.strip()][:30]
    try:
        return csv.Sniffer().sniff("\n".join(linhas), delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _ler_csv(caminho: Path, separador: str | None) -> pd.DataFrame:
    with caminho.open("rb") as stream:
        prefixo = stream.read(4)
    if prefixo.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
        encodings = ("utf-32",)
    elif prefixo.startswith((b"\xff\xfe", b"\xfe\xff")):
        encodings = ("utf-16",)
    else:
        encodings = ("utf-8-sig", "latin-1")
    for encoding in encodings:
        try:
            with caminho.open(encoding=encoding) as stream:
                amostra = stream.read(65536)
            return pd.read_csv(
                caminho, encoding=encoding, sep=separador or _delimitador(amostra)
            )
        except UnicodeDecodeError as erro:
            if encoding == encodings[-1]:
                raise ErroFormato(f"Codificação inválida em {caminho.name}.") from erro
    raise ErroFormato(f"Codificação inválida em {caminho.name}.")


def motor_opcional(caminho: Path) -> str | None:
    """Identifica o motor de leitura necessário antes de criar o ambiente."""
    extensao = caminho.suffix.lower()
    if extensao == ".xlsx":
        return "openpyxl"
    if extensao == ".parquet":
        return "pyarrow"
    if extensao not in {".csv", ".tsv", ".json", ".jsonl", ".ndjson"}:
        with caminho.open("rb") as stream:
            if stream.read(4) == b"PAR1":
                return "pyarrow"
    return None


def carregar(caminho: Path) -> pd.DataFrame:
    extensao = caminho.suffix.lower()
    try:
        if extensao in {".csv", ".tsv"}:
            return _ler_csv(caminho, "\t" if extensao == ".tsv" else None)
        if extensao == ".xlsx":
            return pd.read_excel(caminho, engine="openpyxl")
        if extensao in {".json", ".jsonl", ".ndjson"}:
            try:
                return pd.read_json(caminho, lines=extensao != ".json")
            except ValueError:
                if extensao != ".json":
                    raise
                return pd.read_json(caminho, lines=True)
        if extensao == ".parquet":
            return pd.read_parquet(caminho)
        with caminho.open("rb") as stream:
            amostra = stream.read(65536)
        if amostra.startswith(b"PAR1"):
            return pd.read_parquet(caminho)
        if re.match(rb"\s*[\[{]", amostra):
            return pd.read_json(caminho)
        if (
            _delimitador(amostra.decode("latin-1")) in {";", "\t", "|"}
            or b"," in amostra.split(b"\n", 1)[0]
        ):
            return _ler_csv(caminho, None)
    except (ImportError, OSError, ValueError) as erro:
        raise ErroFormato(f"Não foi possível ler {caminho.name}: {erro}") from erro
    raise ErroFormato(
        f"Formato desconhecido para {caminho.name}. Use CSV, TSV, XLSX, JSON ou Parquet."
    )
