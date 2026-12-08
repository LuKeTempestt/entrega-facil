# -*- coding: utf-8 -*-
"""Detecção de formato pelo contrato: csv (;, vírgula, latin-1), tsv, xlsx, json,
parquet, zip com glob em `arquivo:`.

`caminho:` no manifesto aceita só caminho relativo à entrega (medido em
manifesto.caminho_relativo), então os zips são colocados dentro da entrega.
"""
import io
import json
import zipfile

import pandas as pd
import pytest

from _apoio import CSV_LATIN1, CSV_TSV, CSV_UTF8, CSV_VIRGULA, manifesto, parece_ptbr


def _zip_bytes(membros: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in membros.items():
            z.writestr(nome, conteudo)
    return buf.getvalue()


def _entrega_com(fabrica_entrega, nome_arquivo, conteudo, glob="*"):
    return fabrica_entrega(manifesto([{"caminho": nome_arquivo}], arquivo=glob), {nome_arquivo: conteudo})


def test_csv_ponto_e_virgula_utf8(dados, fabrica_entrega):
    _entrega_com(fabrica_entrega, "dados/x.csv", CSV_UTF8)
    df = dados.carregar("estudantes")
    assert list(df.columns) == ["nome", "idade", "cidade"]
    assert df.iloc[0]["cidade"] == "São Paulo"


def test_csv_ponto_e_virgula_latin1(dados, fabrica_entrega):
    _entrega_com(fabrica_entrega, "dados/x.csv", CSV_LATIN1)
    df = dados.carregar("estudantes")
    assert "João" in list(df["nome"]), f"latin-1 não decodificado: {list(df['nome'])}"


def test_csv_virgula(dados, fabrica_entrega):
    _entrega_com(fabrica_entrega, "dados/x.csv", CSV_VIRGULA)
    df = dados.carregar("estudantes")
    assert list(df.columns) == ["nome", "idade"]
    assert len(df) == 2


def test_tsv(dados, fabrica_entrega):
    _entrega_com(fabrica_entrega, "dados/x.tsv", CSV_TSV)
    df = dados.carregar("estudantes")
    assert list(df.columns) == ["nome", "idade"]


def test_xlsx(dados, fabrica_entrega):
    pytest.importorskip("openpyxl")
    buf = io.BytesIO()
    pd.DataFrame({"nome": ["Ana", "João"], "idade": [21, 20]}).to_excel(buf, index=False)
    _entrega_com(fabrica_entrega, "dados/x.xlsx", buf.getvalue())
    df = dados.carregar("estudantes")
    assert list(df["nome"]) == ["Ana", "João"]


def test_json_records(dados, fabrica_entrega):
    corpo = json.dumps([{"nome": "Ana", "idade": 21}, {"nome": "João", "idade": 20}]).encode("utf-8")
    _entrega_com(fabrica_entrega, "dados/x.json", corpo)
    df = dados.carregar("estudantes")
    assert len(df) == 2 and "nome" in df.columns


def test_parquet(dados, fabrica_entrega):
    pytest.importorskip("pyarrow")
    buf = io.BytesIO()
    pd.DataFrame({"nome": ["Ana"], "idade": [21]}).to_parquet(buf, index=False)
    _entrega_com(fabrica_entrega, "dados/x.parquet", buf.getvalue())
    df = dados.carregar("estudantes")
    assert df.iloc[0]["nome"] == "Ana"


def test_zip_com_glob_escolhe_arquivo_certo(dados, fabrica_entrega):
    fabrica_entrega(
        manifesto([{"caminho": "pacote.zip"}], arquivo="estudantes_*.csv"),
        {"pacote.zip": _zip_bytes({"dados/estudantes_2026.csv": CSV_UTF8, "leiame.txt": b"texto"})},
    )
    df = dados.carregar("estudantes")
    assert len(df) == 2 and list(df.columns) == ["nome", "idade", "cidade"]


def test_zip_com_varios_csv_glob_distingue(dados, fabrica_entrega):
    fabrica_entrega(
        manifesto([{"caminho": "pacote.zip"}], arquivo="estudantes.csv"),
        {"pacote.zip": _zip_bytes({"antigo.csv": b"nome;idade\nVelho;1\n", "estudantes.csv": CSV_UTF8})},
    )
    df = dados.carregar("estudantes")
    assert list(df["nome"]) == ["Ana", "João"]


def test_zip_glob_ambiguo_erro_ptbr(dados, fabrica_entrega):
    fabrica_entrega(
        manifesto([{"caminho": "pacote.zip"}], arquivo="*.csv"),
        {"pacote.zip": _zip_bytes({"a.csv": CSV_UTF8, "b.csv": CSV_UTF8})},
    )
    with pytest.raises(Exception) as exc:
        dados.carregar("estudantes")
    assert parece_ptbr(str(exc.value)), f"mensagem não parece pt-BR: {exc.value}"


def test_zip_glob_sem_correspondencia_erro_ptbr(dados, fabrica_entrega):
    fabrica_entrega(
        manifesto([{"caminho": "pacote.zip"}], arquivo="*.parquet"),
        {"pacote.zip": _zip_bytes({"dados/x.csv": CSV_UTF8})},
    )
    with pytest.raises(Exception) as exc:
        dados.carregar("estudantes")
    assert parece_ptbr(str(exc.value)), f"mensagem não parece pt-BR: {exc.value}"


def test_formato_desconhecido_erro_ptbr(dados, fabrica_entrega):
    _entrega_com(fabrica_entrega, "dados/x.bin", b"\x00\x01\x02\x03\xff")
    with pytest.raises(Exception) as exc:
        dados.carregar("estudantes")
    assert parece_ptbr(str(exc.value)), f"mensagem não parece pt-BR: {exc.value}"
