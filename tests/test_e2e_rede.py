# -*- coding: utf-8 -*-
"""E2e marcados com @pytest.mark.rede: a MESMA entrega-exemplo vinda de
zip local, de repositório GitHub e de link do Drive.

Rodar com:  python -m pytest tests/ -m rede
Sem rede:   python -m pytest tests/ -m "not rede"

URLs medidas em 2026-12-08 (rede real deste PC):
- https://raw.githubusercontent.com/mwaskom/seaborn-data/master/tips.csv
  -> HTTP 200 em ~1,5s, 245 linhas (header + 244), colunas total_bill,tip,sex,...
- link blob equivalente do GitHub também responde 200.
- Drive: sem link público de teste não dá para verificar de verdade ->
  defina ENTREGA_TESTE_DRIVE_URL=https://drive.google.com/file/d/<ID>/view
  (arquivo público) e o teste roda; sem a variável ele pula e diz "não verifiquei".
"""
import io
import os
import zipfile

import pytest

from _apoio import CSV_UTF8, manifesto

pytestmark = pytest.mark.rede

GITHUB_RAW = "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/tips.csv"
GITHUB_BLOB = "https://github.com/mwaskom/seaborn-data/blob/master/tips.csv"


def _zip_bytes(membros: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in membros.items():
            z.writestr(nome, conteudo)
    return buf.getvalue()


def test_e2e_mesma_entrega_vinda_de_zip_local(dados, fabrica_entrega):
    # `caminho:` só aceita relativo à entrega (medido no manifesto), então o zip
    # vai dentro da própria entrega.
    fabrica_entrega(
        manifesto([{"caminho": "base.zip"}], arquivo="*.csv"),
        {"base.zip": _zip_bytes({"estudantes.csv": CSV_UTF8})},
    )
    df = dados.carregar("estudantes")
    assert list(df.columns) == ["nome", "idade", "cidade"]
    assert len(df) == 2


def test_e2e_mesma_entrega_vinda_de_github_raw(dados, fabrica_entrega):
    fabrica_entrega(manifesto([{"url": GITHUB_RAW}], arquivo="*"))
    df = dados.carregar("estudantes")
    assert "total_bill" in df.columns
    assert len(df) == 244  # medido em 2026-12-08: tips.csv tem 244 linhas de dados


def test_e2e_mesma_entrega_vinda_de_github_link_blob(dados, fabrica_entrega):
    # link "humano" (blob) deve ser normalizado para raw e entregar o mesmo arquivo
    fabrica_entrega(manifesto([{"url": GITHUB_BLOB}], arquivo="*"))
    df = dados.carregar("estudantes")
    assert "total_bill" in df.columns
    assert len(df) == 244


def test_e2e_mesma_entrega_vinda_de_link_do_drive(dados, fabrica_entrega):
    url = os.environ.get("ENTREGA_TESTE_DRIVE_URL", "").strip()
    if not url:
        pytest.skip(
            "não verifiquei e2e Drive real: não há link público de teste configurado. "
            "Defina ENTREGA_TESTE_DRIVE_URL=https://drive.google.com/file/d/<ID>/view "
            "com arquivo público para rodar este teste."
        )
    fabrica_entrega(manifesto([{"url": url}], arquivo="*"))
    df = dados.carregar("estudantes")
    assert len(df) > 0
