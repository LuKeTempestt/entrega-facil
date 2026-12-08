# -*- coding: utf-8 -*-
"""Resolvedores de fonte (contrato: fontes tentadas em ordem, normalização de
links Drive/GitHub/Dropbox/OneDrive, fallback, cache e sha256).

Estratégia medida na implementação real (2026-12-08): o cliente HTTP é `httpx2`
(`entrega.remotas.baixar_http`), então:
- URLs genéricas são servidas por um HTTP real local (fixture `httpserver`,
  pytest-httpserver) — funciona com qualquer cliente HTTP;
- normalização de provedores é testada com monkeypatch espiando
  `remotas.baixar_http` / `remotas.gdown.download` (sem rede, determinístico).
"""
from pathlib import Path

import pytest
from werkzeug.wrappers import Response

from _apoio import CSV_UTF8, manifesto, parece_ptbr, sha256_bytes


def test_url_localhost_baixa_via_http_real(dados, fabrica_entrega, httpserver):
    httpserver.expect_request("/dados.csv").respond_with_data(CSV_UTF8, content_type="text/csv")
    fabrica_entrega(manifesto([{"url": httpserver.url_for("/dados.csv")}]))
    df = dados.carregar("estudantes")
    assert list(df.columns) == ["nome", "idade", "cidade"]
    assert sum(1 for req, _ in httpserver.log if req.path == "/dados.csv") == 1


def test_fallback_tenta_fontes_em_ordem_ate_uma_funcionar(dados, fabrica_entrega, httpserver):
    httpserver.expect_request("/falha.csv").respond_with_response(Response(status=404))
    httpserver.expect_request("/boa.csv").respond_with_data(CSV_UTF8, content_type="text/csv")
    fabrica_entrega(
        manifesto(
            [
                {"url": httpserver.url_for("/falha.csv")},
                {"url": httpserver.url_for("/boa.csv")},
                {"caminho": "dados/local.csv"},
            ]
        ),
        {"dados/local.csv": b"nome;idade\nLocal;99\n"},
    )
    df = dados.carregar("estudantes")
    assert list(df["nome"]) == ["Ana", "João"], "deveria ter caído na 2ª fonte"
    chamadas = [req.path for req, _ in httpserver.log]
    assert chamadas == ["/falha.csv", "/boa.csv"], f"ordem de fallback errada: {chamadas}"


def test_todas_fontes_falham_erro_ptbr_agregando_falhas(dados, fabrica_entrega, httpserver):
    httpserver.expect_request("/falha.csv").respond_with_response(Response(status=500))
    fabrica_entrega(
        manifesto([{"url": httpserver.url_for("/falha.csv")}, {"caminho": "dados/faltando.csv"}])
    )
    with pytest.raises(Exception) as exc:
        dados.carregar("estudantes")
    msg = str(exc.value)
    assert parece_ptbr(msg), f"mensagem não parece pt-BR: {msg}"
    assert "inacessível" in msg.lower() or "falha" in msg.lower()


def test_kaggle_falha_e_cai_no_caminho_local(monkeypatch, dados, fabrica_entrega):
    """Sem credenciais o kaggle deve virar ErroFonte tratado e o fallback seguir."""
    from entrega import remotas
    from entrega.erros import ErroFonte

    def fake_kaggle(handle, pasta):
        raise ErroFonte("Kaggle (401). Confira o identificador e a permissão.")

    monkeypatch.setattr(remotas, "baixar_kaggle", fake_kaggle)
    fabrica_entrega(
        manifesto([{"kaggle": "debayank2024/x"}, {"caminho": "dados/x.csv"}]),
        {"dados/x.csv": CSV_UTF8},
    )
    assert len(dados.carregar("estudantes")) == 2


def _espiar_baixar_http(monkeypatch, tmp_path):
    from entrega import remotas

    chamadas = []

    def fake(url, pasta, sugerido=None):
        chamadas.append(url)
        destino = Path(pasta) / "baixado.csv"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(CSV_UTF8)
        return destino

    monkeypatch.setattr(remotas, "baixar_http", fake)
    return chamadas


def test_github_blob_normaliza_para_raw(monkeypatch, tmp_path):
    from entrega import remotas

    chamadas = _espiar_baixar_http(monkeypatch, tmp_path)
    remotas.baixar_url("https://github.com/u/r/blob/main/dados/x.csv", tmp_path)
    assert chamadas == ["https://raw.githubusercontent.com/u/r/main/dados/x.csv"], chamadas


def test_github_repositorio_normaliza_para_zip_codeload(monkeypatch, tmp_path):
    from entrega import remotas

    chamadas = _espiar_baixar_http(monkeypatch, tmp_path)
    remotas.baixar_url("https://github.com/u/r", tmp_path)
    assert chamadas == ["https://codeload.github.com/u/r/zip/HEAD"], chamadas


def test_dropbox_dl0_normaliza_para_dl1(monkeypatch, tmp_path):
    from entrega import remotas

    chamadas = _espiar_baixar_http(monkeypatch, tmp_path)
    remotas.baixar_url("https://www.dropbox.com/s/xyz789/dados.csv?dl=0", tmp_path)
    assert len(chamadas) == 1 and "dl=1" in chamadas[0] and "dl=0" not in chamadas[0], chamadas


def test_onedrive_normaliza_para_download1(monkeypatch, tmp_path):
    from entrega import remotas

    chamadas = _espiar_baixar_http(monkeypatch, tmp_path)
    remotas.baixar_url("https://1drv.ms/x/abc123", tmp_path)
    assert len(chamadas) == 1 and "download=1" in chamadas[0], chamadas


def test_drive_file_view_normaliza_para_uc_id(monkeypatch, tmp_path):
    from entrega import remotas

    chamadas = {}

    def fake_download(url=None, output=None, **kw):
        chamadas["url"] = url
        arq = tmp_path / "do_drive.csv"
        arq.write_bytes(CSV_UTF8)
        return str(arq)

    monkeypatch.setattr(remotas.gdown, "download", fake_download)
    remotas.baixar_url("https://drive.google.com/file/d/ABC123/view?usp=sharing", tmp_path)
    assert "drive.google.com/uc" in chamadas["url"], chamadas
    assert "id=ABC123" in chamadas["url"], chamadas


def test_cache_evita_segunda_chamada_de_rede(dados, fabrica_entrega, httpserver, home_isolado):
    httpserver.expect_request("/dados.csv").respond_with_data(CSV_UTF8, content_type="text/csv")
    fabrica_entrega(manifesto([{"url": httpserver.url_for("/dados.csv")}]))
    dados.carregar("estudantes")
    dados.carregar("estudantes")
    n = sum(1 for req, _ in httpserver.log if req.path == "/dados.csv")
    assert n == 1, f"segunda carga deveria vir do cache, mas houve {n} chamadas HTTP"
    cache = home_isolado / ".cache" / "entrega"
    assert cache.exists() and any(p.is_file() for p in cache.rglob("*")), (
        f"cache não foi criado em {cache}"
    )


def test_sha256_correto_aceito(dados, fabrica_entrega):
    fabrica_entrega(
        manifesto([{"caminho": "dados/x.csv"}], sha256=sha256_bytes(CSV_UTF8)),
        {"dados/x.csv": CSV_UTF8},
    )
    assert len(dados.carregar("estudantes")) == 2


def test_sha256_errado_bloqueia_com_erro_ptbr(dados, fabrica_entrega):
    fabrica_entrega(
        manifesto([{"caminho": "dados/x.csv"}], sha256="0" * 64),
        {"dados/x.csv": CSV_UTF8},
    )
    with pytest.raises(Exception) as exc:
        dados.carregar("estudantes")
    msg = str(exc.value).lower()
    assert "sha" in msg or "divergente" in msg, f"erro não cita sha256: {exc.value}"
    assert parece_ptbr(str(exc.value))


def test_sha256_tambem_valida_download_de_url(dados, fabrica_entrega, httpserver):
    httpserver.expect_request("/dados.csv").respond_with_data(CSV_UTF8, content_type="text/csv")
    fabrica_entrega(
        manifesto([{"url": httpserver.url_for("/dados.csv")}], sha256="f" * 64),
    )
    with pytest.raises(Exception) as exc:
        dados.carregar("estudantes")
    assert "sha" in str(exc.value).lower() or "divergente" in str(exc.value).lower()
