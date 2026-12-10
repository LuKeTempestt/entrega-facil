"""Relatório de UMA entrega: um HTML autocontido (figuras embutidas), com o detalhe aberto."""

from __future__ import annotations

import base64
import html
import mimetypes
from datetime import datetime
from pathlib import Path

from .avaliar import Config, Registro
from .privacidade import anonimizar

LIMITE_EMBUTIR = 3 * 1024 * 1024  # figuras maiores que isso ficam como link


def _nome(r: Registro) -> str:
    return r.aluno or r.ident


def _e(x) -> str:
    return html.escape(str(x), quote=True)


def _tempo(s: float) -> str:
    if s < 60:
        return f"{s:.1f} s"
    return f"{int(s // 60)} min {int(s % 60):02d} s"


def _dimensoes_png(bruto: bytes) -> tuple[int, int] | None:
    """Largura e altura do cabeçalho IHDR (evita o layout pular ao carregar)."""
    if bruto[:8] != b"\x89PNG\r\n\x1a\n" or len(bruto) < 24:
        return None
    return int.from_bytes(bruto[16:20], "big"), int.from_bytes(bruto[20:24], "big")


def _img(saida: Path, rel: str) -> str:
    p = saida / rel
    if not p.exists():
        return ""
    if p.stat().st_size > LIMITE_EMBUTIR:
        return f'<a class="fig fig--link" href="{_e(rel)}">{_e(p.name)} (abrir)</a>'
    tipo = mimetypes.guess_type(p.name)[0] or "image/png"
    bruto = p.read_bytes()
    dim = _dimensoes_png(bruto)
    attrs = f' width="{dim[0]}" height="{dim[1]}"' if dim else ""
    dados = base64.b64encode(bruto).decode()
    return (
        f'<figure class="fig"><a href="data:{tipo};base64,{dados}" target="_blank" rel="noopener">'
        f'<img loading="lazy"{attrs} alt="Figura gerada: {_e(p.name)}" src="data:{tipo};base64,{dados}"></a>'
        f"<figcaption>{_e(p.name.split('_', 1)[-1])}</figcaption></figure>"
    )


def _log(titulo: str, texto: str, aberto: bool = False) -> str:
    if not texto.strip():
        return f'<p class="vazio">{_e(titulo)}: nada foi impresso.</p>'
    linhas = texto.count("\n") + 1
    return (
        f'<details class="log"{" open" if aberto else ""}><summary>{_e(titulo)} <span>{linhas} {"linha" if linhas == 1 else "linhas"}</span></summary>'
        f"<pre>{_e(texto)}</pre></details>"
    )


def _frase(r: Registro) -> str:
    if r.status == "ok":
        return f"{_nome(r)}: a entrega rodou até o fim."
    return f"{_nome(r)}: a entrega não rodou até o fim ({r.status_rotulo})."


def _frase_testes(passou: int, total: int) -> str:
    if total == 1:
        return "o teste passou" if passou else "o teste não passou"
    if passou == 0:
        return f"nenhum dos {total} passou"
    if passou == total:
        return f"todos os {total} passaram"
    return f"{passou} de {total} {'passou' if passou == 1 else 'passaram'}"


def _detalhe(r: Registro, saida: Path) -> str:
    partes = []
    if r.mensagem and r.status != "ok":
        partes.append(f'<p class="diagnostico">{_e(r.mensagem)}</p>')
    meta = [f"<dt>Origem</dt><dd><code>{_e(r.origem)}</code></dd>"]
    if r.aluno and r.aluno != r.ident:
        meta.append(f"<dt>Entrega</dt><dd>{_e(r.ident)}</dd>")
    if r.matricula:
        meta.append(f"<dt>Matrícula</dt><dd>{_e(r.matricula)}</dd>")
    if r.sem_manifesto:
        meta.append(f"<dt>Manifesto</dt><dd>{_e(r.sem_manifesto)}</dd>")
    meta.append(f"<dt>Execução</dt><dd>{_tempo(r.duracao_s) if r.duracao_s else '—'}</dd>")
    meta.append(f"<dt>Preparo</dt><dd>{_tempo(r.preparo_s)} (código, ambiente e dados)</dd>")
    meta.append(f"<dt>Isolamento</dt><dd>{'contêiner Docker sem rede' if r.isolamento == 'docker' else 'venv uv própria'}</dd>")
    partes.append(f'<dl class="meta">{"".join(meta)}</dl>')
    if r.figuras:
        partes.append('<h2>Gráficos gerados</h2><div class="figs">' + "".join(_img(saida, f) for f in r.figuras) + "</div>")
    if r.saidas:
        itens = "".join(f"<li><code>{_e(s)}</code></li>" for s in r.saidas[:60])
        extra = f"<li>… e mais {len(r.saidas) - 60}</li>" if len(r.saidas) > 60 else ""
        partes.append(f'<h2>Arquivos criados ou alterados</h2><ul class="saidas">{itens}{extra}</ul>')
    if r.testes is not None:
        t = r.testes
        partes.append(f"<h2>Testes do professor · {_frase_testes(t.passou, t.total)}</h2>")
        if t.falhas:
            partes.append(
                '<ul class="falhas">'
                + "".join(f"<li><b>{_e(f['teste'])}</b><pre>{_e(f['mensagem'])}</pre></li>" for f in t.falhas)
                + "</ul>"
            )
        partes.append(_log("Saída do pytest", t.log))
    partes.append(_log("Saída padrão (stdout)", r.stdout))
    partes.append(_log("Erros (stderr)", r.stderr, aberto=r.status != "ok" and bool(r.stderr.strip())))
    partes.append(_codigo(r.codigo))
    return "".join(partes)


def _codigo(arquivos: list[tuple[str, str]]) -> str:
    """Código do aluno escapado, recolhido; o professor abre para corrigir sem abrir o .zip."""
    if not arquivos:
        return ""
    n = sum(1 for nome, _ in arquivos if nome)
    corpo = "".join(
        f'<h3><code>{_e(nome)}</code></h3><pre>{_e(texto)}</pre>' if nome else f'<p class="vazio">{_e(texto)}</p>'
        for nome, texto in arquivos
    )
    return (
        f'<details class="log codigo"><summary>Código do aluno <span>{n} {"arquivo" if n == 1 else "arquivos"}</span>'
        f"</summary>{corpo}</details>"
    )


def gerar_html(reg: Registro, cfg: Config, destino: Path, titulo: str | None = None) -> Path:
    # Sem caminhos da máquina do professor: ele pode devolver a página ao aluno (privacidade.py).
    r = anonimizar(reg, cfg)
    config = [
        f"isolamento: {'Docker (sem rede, {} CPU, {} RAM)'.format(cfg.cpus, cfg.memoria) if cfg.docker else 'venv uv'}",
        f"tempo limite: {_tempo(cfg.timeout)}",
        f"testes: {cfg.testes.name if cfg.testes else 'não usados'}",
    ]
    if cfg.dados:
        config.append("bases trocadas: " + ", ".join(cfg.dados))
    doc = PAGINA.format(
        titulo=_e(titulo or "Relatório da entrega"),
        quando=_e(datetime.now().strftime("%d/%m/%Y às %H:%M")),
        frase=_e(_frase(r)),
        status=_e(r.status),
        rotulo=_e(r.status_rotulo),
        config="".join(f"<li>{_e(c)}</li>" for c in config),
        detalhe=_detalhe(r, cfg.saida),
        css=CSS,
    )
    destino.write_text(doc, encoding="utf-8")
    return destino


CSS = """
:root{
  --papel:#F1F4F8; --quadro:#DFE5EE; --grafite:#1C2330; --cinza:#5B6474; --tinta:#3B2F80;
  --ok:#1E7A4C; --dep:#A65D00; --base:#17698A; --tempo:#6C5A9E; --exec:#B3261E; --cod:#5F6673;
  --raio:10px; --mono:"JetBrains Mono",ui-monospace,"Cascadia Mono",Consolas,monospace;
  --texto:"Archivo",system-ui,"Segoe UI",Roboto,sans-serif;
}
*{box-sizing:border-box}
body{margin:0;font:15px/1.5 var(--texto);color:var(--grafite);background:var(--papel)}
.folha{max-width:1080px;margin:0 auto;padding:40px 24px 80px}
/* Embutido em outra página (Colab/Jupyter, inclusive tema escuro): o body é do anfitrião e pode
   impor cor clara. A folha define fundo, cor e esquema próprios, e nada herda cor de fora. */
.folha{color-scheme:light;color:var(--grafite);background-color:var(--papel);text-align:left}
.folha :is(h1,h2,dt,dd,li,summary,code,b,small,pre){color:inherit}
header.topo,.corpo{background:#fff;border:1px solid var(--quadro);border-radius:var(--raio);padding:28px 32px 24px}
.corpo{margin-top:16px}
.rubrica{font:600 12px/1 var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--tinta);margin:0 0 14px}
h1{color:var(--grafite);text-wrap:balance;font-family:var(--texto);font-stretch:112%;font-weight:800;font-size:clamp(26px,4vw,40px);line-height:1.05;margin:0 0 8px;letter-spacing:-.01em}
.frase{font-size:18px;margin:0 0 12px;color:var(--grafite)}
.config{display:flex;flex-wrap:wrap;gap:6px 18px;list-style:none;margin:12px 0 0;padding:0;font:13px var(--mono);color:var(--cinza)}
.s-ok{--c:var(--ok)}.s-erro_dependencia{--c:var(--dep)}.s-base_inacessivel{--c:var(--base)}
.s-timeout{--c:var(--tempo)}.s-erro_execucao{--c:var(--exec)}.s-entrega_inacessivel{--c:var(--cod)}
.selo{display:inline-block;font:600 13px var(--texto);padding:3px 12px;border-radius:999px;color:color-mix(in srgb,var(--c) 72%,#000);background:color-mix(in srgb,var(--c) 10%,#fff);border:1px solid color-mix(in srgb,var(--c) 35%,#fff)}
.diagnostico{color:var(--grafite);margin:0 0 14px;padding:10px 14px;border-left:4px solid var(--exec);background:#FBF1F0;font:13px/1.45 var(--mono);white-space:pre-wrap;overflow-wrap:anywhere}
.meta{display:grid;grid-template-columns:max-content 1fr;gap:4px 16px;margin:0 0 14px;font-size:14px}
.meta dt{color:var(--cinza)}.meta dd{margin:0;overflow-wrap:anywhere}
h2{color:var(--grafite);font-size:14px;font-weight:700;margin:20px 0 8px;letter-spacing:.01em}
.figs{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}
.fig{margin:0;background:#fff;border:1px solid var(--quadro);border-radius:8px;padding:8px}
.fig img{width:100%;height:auto;display:block;border-radius:4px}
.fig figcaption{font:12px var(--mono);color:var(--cinza);margin-top:6px;overflow-wrap:anywhere}
.folha .fig--link{color:var(--tinta)}
.saidas,.falhas{margin:0;padding-left:18px;font-size:14px}
.falhas pre{white-space:pre-wrap;font:12px var(--mono);color:var(--exec);margin:4px 0 10px}
.log{margin:10px 0;border:1px solid var(--quadro);border-radius:8px;background:#FBFCFE}
.log summary{cursor:pointer;padding:8px 12px;font:600 13px var(--texto);touch-action:manipulation}
.log summary:focus-visible{outline:2px solid var(--tinta);outline-offset:2px}
.log summary span{font:12px var(--mono);color:var(--cinza);font-weight:400;margin-left:6px}
.log pre{margin:0;padding:12px;max-height:420px;overflow:auto;font:12px/1.5 var(--mono);background:#161B26;color:#E5E9F0;border-radius:0 0 8px 8px;white-space:pre-wrap;overflow-wrap:anywhere}
.vazio{font-size:13px;color:var(--cinza);margin:8px 0}
.codigo h3{font:600 13px var(--mono);margin:14px 12px 6px;overflow-wrap:anywhere}
.codigo pre{border-radius:0}
.codigo .vazio{margin:10px 12px}
footer{margin-top:24px;font:12px var(--mono);color:var(--cinza)}
@media print{body{background:#fff}.fig{break-inside:avoid}}
"""

PAGINA = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{titulo} · relatório da entrega</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..800&family=JetBrains+Mono:wght@400;600&display=swap">
<style>{css}</style>
</head>
<body>
<main class="folha">
  <header class="topo">
    <p class="rubrica">Avaliada em {quando}</p>
    <h1>{titulo}</h1>
    <p class="frase">{frase}</p>
    <span class="selo s-{status}">{rotulo}</span>
    <ul class="config">{config}</ul>
  </header>
  <section class="corpo" aria-label="Detalhe da entrega">{detalhe}</section>
  <footer>Gerado por <code>entrega avaliar</code>. Execução = tempo do código do aluno; o preparo (download, ambiente, dados) vem à parte.</footer>
</main>
</body>
</html>
"""
