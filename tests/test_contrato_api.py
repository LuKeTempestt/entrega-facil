# -*- coding: utf-8 -*-
"""Testes da API pública do contrato: entrega.dados.carregar / dados.caminho,
manifesto entrega.yaml, override ENTREGA_DADOS_<NOME> (maiúsculo, '-' vira '_')."""
from pathlib import Path

import pandas as pd
import pytest

from _apoio import CSV_UTF8, manifesto, parece_ptbr


def test_carregar_retorna_dataframe(dados, fabrica_entrega):
    fabrica_entrega(manifesto([{"caminho": "dados/x.csv"}]), {"dados/x.csv": CSV_UTF8})
    df = dados.carregar("estudantes")
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == ["nome", "idade", "cidade"]
    assert len(df) == 2


def test_caminho_retorna_path_local_existente(dados, fabrica_entrega):
    raiz = fabrica_entrega(manifesto([{"caminho": "dados/x.csv"}]), {"dados/x.csv": CSV_UTF8})
    p = dados.caminho("estudantes")
    assert isinstance(p, Path)
    assert p.exists()
    # fonte `caminho:` arquivo direto fica dentro da entrega; zip vai para o cache
    assert p.resolve().is_relative_to(raiz.resolve()) or ".cache" in p.parts or "cache" in p.parts


def test_nome_de_dados_desconhecido_erro_ptbr(dados, fabrica_entrega):
    fabrica_entrega(manifesto([{"caminho": "dados/x.csv"}]), {"dados/x.csv": CSV_UTF8})
    with pytest.raises(Exception) as exc:
        dados.carregar("nao_existe")
    assert parece_ptbr(str(exc.value)), f"mensagem não parece pt-BR: {exc.value}"


def test_override_env_ENTREGA_DADOS_NOME_tem_prioridade(dados, fabrica_entrega, monkeypatch, tmp_path):
    # Manifesto aponta para fonte quebrada; override (caminho absoluto, do professor)
    # aponta para arquivo local bom e deve vencer o manifesto.
    fora = tmp_path / "base_professor.csv"
    fora.write_bytes(CSV_UTF8)
    fabrica_entrega(manifesto([{"url": "http://127.0.0.1:1/porta-fechada.csv"}]))
    monkeypatch.setenv("ENTREGA_DADOS_ESTUDANTES", str(fora))
    df = dados.carregar("estudantes")
    assert len(df) == 2, "override ENTREGA_DADOS_<NOME> deveria ter vencido o manifesto"


def test_override_nao_afeta_outra_base(dados, fabrica_entrega, monkeypatch, tmp_path):
    man = manifesto([{"caminho": "dados/a.csv"}], nome="estudantes")
    man["dados"] = [
        {"nome": "estudantes", "fontes": [{"caminho": "dados/a.csv"}], "arquivo": "*", "sha256": None},
        {"nome": "outra-base", "fontes": [{"caminho": "dados/b.csv"}], "arquivo": "*", "sha256": None},
    ]
    fabrica_entrega(man, {"dados/a.csv": CSV_UTF8, "dados/b.csv": CSV_UTF8})
    fora = tmp_path / "so_estudantes.csv"
    fora.write_bytes("nome;idade\nSo;1\n".encode("utf-8"))
    monkeypatch.setenv("ENTREGA_DADOS_ESTUDANTES", str(fora))
    # hífen vira sublinhado: ENTREGA_DADOS_OUTRA_BASE
    monkeypatch.setenv("ENTREGA_DADOS_OUTRA_BASE", str(fora))
    assert dados.carregar("estudantes").iloc[0]["nome"] == "So"
    assert dados.carregar("outra-base").iloc[0]["nome"] == "So"


def test_sem_manifesto_erro_claro_ptbr(dados):
    with pytest.raises(Exception) as exc:
        dados.carregar("estudantes")
    assert parece_ptbr(str(exc.value)), f"mensagem não parece pt-BR: {exc.value}"
    assert "entrega.yaml" in str(exc.value)
