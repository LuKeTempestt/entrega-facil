"""Relatório da avaliação: um HTML autocontido (figuras embutidas) + um CSV."""

from __future__ import annotations

import base64
import csv
import html
import mimetypes
from collections import Counter
from datetime import datetime
from pathlib import Path

from .avaliar import STATUS_ROTULO, Config, Registro
from .privacidade import anonimizar

# Símbolo de cada status: a situação não depende só da cor (WCAG 1.4.1).
SIMBOLO = {"ok": "✓", "erro_dependencia": "D", "base_inacessivel": "B", "timeout": "T",
           "erro_execucao": "✕", "entrega_inacessivel": "–"}
ORDEM_STATUS = ["ok", "erro_dependencia", "base_inacessivel", "timeout", "erro_execucao", "entrega_inacessivel"]
LIMITE_EMBUTIR = 3 * 1024 * 1024  # figuras maiores que isso ficam como link


def _nome(r: Registro) -> str:
    return r.aluno or r.ident


def _num(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")  # vírgula decimal: Excel pt-BR lê como número


def escrever_csv(registros: list[Registro], destino: Path, cfg: Config | None = None) -> Path:
    """CSV para abrir direto no Excel pt-BR: UTF-8 com BOM, separador `;`, vírgula decimal.

    Sem caminhos da máquina do professor (ver privacidade.py)."""
    registros = anonimizar(registros, cfg, saida=Path(destino).parent)
    campos = [
        "aluno", "matricula", "identificacao", "origem", "status", "mensagem",
        "tempo_execucao_s", "tempo_preparo_s", "testes_passou", "testes_total",
        "figuras", "saidas", "isolamento",
    ]
    with open(destino, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(campos)
        for r in registros:
            t = r.testes
            w.writerow([
                _nome(r), r.matricula, r.ident, r.origem, r.status_rotulo, r.mensagem,
                _num(r.duracao_s), _num(r.preparo_s),
                t.passou if t else "", t.total if t else "",
                len(r.figuras), " | ".join(r.saidas), r.isolamento,
            ])
    return destino


# --------------------------------------------------------------------------- HTML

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


def _celula_testes(r: Registro) -> str:
    t = r.testes
    if t is None:
        return '<span class="mudo">—</span>'
    if t.estourou_tempo:
        return '<span class="testes testes--ruim">timeout</span>'
    if not t.total:
        return '<span class="testes testes--ruim">0 coletados</span>'
    classe = "bom" if t.passou == t.total else ("meio" if t.passou else "ruim")
    largura = 100 * t.passou / t.total
    return (
        f'<span class="testes testes--{classe}"><span class="testes__barra"><i style="width:{largura:.0f}%"></i></span>'
        f"{t.passou}/{t.total}</span>"
    )


def _frase_rodaram(rodaram: int, total: int) -> str:
    """Resumo do topo com concordância de número (1 entrega, 1 de N, nenhuma)."""
    if total == 1:
        return "A entrega rodou até o fim." if rodaram else "A entrega não rodou até o fim."
    if rodaram == total:
        return f"Todas as {total} entregas rodaram."
    if rodaram == 0:
        return f"Nenhuma das {total} entregas rodou até o fim."
    verbo = "rodou" if rodaram == 1 else "rodaram"
    return f"{rodaram} de {total} entregas {verbo} até o fim."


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
    if r.matricula:
        meta.append(f"<dt>Matrícula</dt><dd>{_e(r.matricula)}</dd>")
    meta.append(f"<dt>Preparo</dt><dd>{_tempo(r.preparo_s)} (código, ambiente e dados)</dd>")
    meta.append(f"<dt>Isolamento</dt><dd>{'contêiner Docker sem rede' if r.isolamento == 'docker' else 'venv uv própria'}</dd>")
    partes.append(f'<dl class="meta">{"".join(meta)}</dl>')
    if r.figuras:
        partes.append('<h3>Gráficos gerados</h3><div class="figs">' + "".join(_img(saida, f) for f in r.figuras) + "</div>")
    if r.saidas:
        itens = "".join(f"<li><code>{_e(s)}</code></li>" for s in r.saidas[:60])
        extra = f"<li>… e mais {len(r.saidas) - 60}</li>" if len(r.saidas) > 60 else ""
        partes.append(f'<h3>Arquivos criados ou alterados</h3><ul class="saidas">{itens}{extra}</ul>')
    if r.testes is not None:
        t = r.testes
        partes.append(f"<h3>Testes do professor · {_frase_testes(t.passou, t.total)}</h3>")
        if t.falhas:
            partes.append(
                '<ul class="falhas">'
                + "".join(f"<li><b>{_e(f['teste'])}</b><pre>{_e(f['mensagem'])}</pre></li>" for f in t.falhas)
                + "</ul>"
            )
        partes.append(_log("Saída do pytest", t.log))
    partes.append(_log("Saída padrão (stdout)", r.stdout))
    partes.append(_log("Erros (stderr)", r.stderr, aberto=r.status not in {"ok"} and bool(r.stderr.strip())))
    return "".join(partes)


def gerar_html(registros: list[Registro], cfg: Config, destino: Path, titulo: str | None = None) -> Path:
    registros = anonimizar(registros, cfg)  # o HTML pode ser compartilhado com a turma
    cont = Counter(r.status for r in registros)
    total = len(registros)
    atividade = titulo or "Avaliação de entregas"
    agora = datetime.now().strftime("%d/%m/%Y às %H:%M")
    regs = sorted(registros, key=lambda r: (_nome(r).lower()))

    marcas = "".join(
        f'<a class="marca s-{r.status}" href="#e-{_e(r.slug)}" title="{_e(_nome(r))}: {_e(r.status_rotulo)}">'
        f'<span aria-hidden="true">{SIMBOLO.get(r.status, "?")}</span>'
        f'<span class="sr">{_e(_nome(r))}: {_e(r.status_rotulo)}</span></a>'
        for r in regs
    )
    filtros = ['<button type="button" class="filtro" aria-pressed="true" data-status="todos">Todas <b>{}</b></button>'.format(total)]
    for s in ORDEM_STATUS:
        if cont.get(s):
            filtros.append(
                f'<button type="button" class="filtro" aria-pressed="false" data-status="{s}">'
                f'<i class="ponto s-{s}" aria-hidden="true">{SIMBOLO[s]}</i>{_e(STATUS_ROTULO[s])} <b>{cont[s]}</b></button>'
            )

    linhas = []
    for r in regs:
        linhas.append(
            f'<details class="linha" id="e-{_e(r.slug)}" data-status="{r.status}" data-nome="{_e(_nome(r).lower())} {_e(r.ident.lower())}">'
            f'<summary><span class="c-aluno"><b>{_e(_nome(r))}</b>'
            + (f"<small>{_e(r.ident)}</small>" if r.aluno and r.aluno != r.ident else "")
            + f'</span><span class="c-status"><span class="selo s-{r.status}">{_e(r.status_rotulo)}</span></span>'
            f'<span class="c-tempo">{_tempo(r.duracao_s) if r.duracao_s else "—"}</span>'
            f'<span class="c-testes">{_celula_testes(r)}</span>'
            f'<span class="c-figs">{len(r.figuras) or "—"}</span>'
            f'<span class="c-seta" aria-hidden="true"></span></summary>'
            f'<div class="corpo">{_detalhe(r, cfg.saida)}</div></details>'
        )

    frase = _frase_rodaram(cont.get("ok", 0), total)
    config = [
        f"isolamento: {'Docker (sem rede, {} CPU, {} RAM)'.format(cfg.cpus, cfg.memoria) if cfg.docker else 'venv uv por entrega'}",
        f"tempo limite: {_tempo(cfg.timeout)}",
        f"testes: {cfg.testes.name if cfg.testes else 'não usados'}",
    ]
    if cfg.dados:
        config.append("bases trocadas: " + ", ".join(f"{k}" for k in cfg.dados))

    doc = PAGINA.format(
        titulo=_e(atividade),
        quando=_e(agora),
        frase=_e(frase),
        config="".join(f"<li>{_e(c)}</li>" for c in config),
        marcas=marcas,
        filtros="".join(filtros),
        linhas="".join(linhas),
        css=CSS,
        js=JS,
    )
    destino.write_text(doc, encoding="utf-8")
    return destino


CSS = """
:root{
  --papel:#F1F4F8; --quadro:#DFE5EE; --grafite:#1C2330; --cinza:#5B6474; --tinta:#3B2F80; --tinta-clara:#E6E2F6;
  --ok:#1E7A4C; --dep:#A65D00; --base:#17698A; --tempo:#6C5A9E; --exec:#B3261E; --cod:#5F6673;
  --raio:10px; --mono:"JetBrains Mono",ui-monospace,"Cascadia Mono",Consolas,monospace;
  --texto:"Archivo",system-ui,"Segoe UI",Roboto,sans-serif;
}
*{box-sizing:border-box}
body{margin:0;font:15px/1.5 var(--texto);color:var(--grafite);background:var(--papel);
  background-image:linear-gradient(var(--quadro) 1px,transparent 1px),linear-gradient(90deg,var(--quadro) 1px,transparent 1px);
  background-size:24px 24px;background-attachment:fixed}
.folha{max-width:1080px;margin:0 auto;padding:40px 24px 80px}
/* Embutido em outra página (Colab/Jupyter, inclusive tema escuro): o body é do anfitrião e pode
   impor cor clara. A folha define fundo, cor e esquema próprios, e nada herda cor de fora. */
.folha{color-scheme:light;color:var(--grafite);background-color:var(--papel);text-align:left;
  background-image:linear-gradient(var(--quadro) 1px,transparent 1px),linear-gradient(90deg,var(--quadro) 1px,transparent 1px);
  background-size:24px 24px;background-attachment:fixed}
.folha :is(h1,h2,h3,dt,dd,li,summary,code,b,small,pre){color:inherit}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
header.topo{background:#fff;border:1px solid var(--quadro);border-radius:var(--raio);padding:28px 32px 24px;box-shadow:0 1px 0 var(--quadro)}
.rubrica{font:600 12px/1 var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--tinta);margin:0 0 14px}
h1{color:var(--grafite);text-wrap:balance;font-family:var(--texto);font-stretch:112%;font-weight:800;font-size:clamp(26px,4vw,40px);line-height:1.05;margin:0 0 8px;letter-spacing:-.01em}
.frase{font-size:18px;margin:0 0 18px;color:var(--grafite)}
.config{display:flex;flex-wrap:wrap;gap:6px 18px;list-style:none;margin:0;padding:0;font:13px var(--mono);color:var(--cinza)}
/* diário: uma marca por aluno, na ordem da lista */
.diario{margin:24px 0 6px}
.diario__titulo{font:600 12px var(--mono);color:var(--cinza);margin:0 0 8px;display:flex;justify-content:space-between}
.marcas{display:grid;grid-template-columns:repeat(auto-fill,minmax(26px,1fr));gap:4px}
.marca{display:grid;place-items:center;min-height:26px;aspect-ratio:1;border-radius:5px;background:var(--c);color:#fff;font:700 13px/1 var(--texto);text-decoration:none;outline-offset:2px;transition:transform .12s;scroll-margin-top:16px}
.marca:hover{transform:scale(1.25)}
.marca:focus-visible{outline:2px solid var(--tinta)}
.s-ok{--c:var(--ok)}.s-erro_dependencia{--c:var(--dep)}.s-base_inacessivel{--c:var(--base)}
.s-timeout{--c:var(--tempo)}.s-erro_execucao{--c:var(--exec)}.s-entrega_inacessivel{--c:var(--cod)}
.barra-ferramentas{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:28px 0 12px}
.filtro{font:500 13px var(--texto);border:1px solid var(--quadro);background:#fff;color:var(--grafite);border-radius:999px;padding:6px 12px;cursor:pointer;display:inline-flex;gap:6px;align-items:center}
.filtro b{font-family:var(--mono);font-weight:600}
.filtro[aria-pressed=true]{background:var(--tinta);color:#fff;border-color:var(--tinta)}
.filtro:focus-visible,.busca:focus-visible,summary:focus-visible{outline:2px solid var(--tinta);outline-offset:2px}
.ponto{width:16px;height:16px;border-radius:4px;background:var(--c);color:#fff;display:inline-grid;place-items:center;font:700 10px/1 var(--texto);font-style:normal}
.filtro[aria-pressed=true] .ponto{box-shadow:0 0 0 2px #fff}
.busca{margin-left:auto;font:14px var(--texto);padding:7px 12px;border:1px solid #8A93A3;border-radius:8px;min-width:220px;background:#fff;color:var(--grafite)}
.busca::placeholder{color:var(--cinza);opacity:1}
.folha .fig--link{color:var(--tinta)}
.tabela{background:#fff;border:1px solid var(--quadro);border-radius:var(--raio);overflow:hidden}
.cab,.linha>summary{display:grid;grid-template-columns:minmax(0,2.2fr) 1.3fr .8fr 1.1fr .6fr 24px;gap:12px;align-items:center;padding:12px 18px}
.cab{font:600 11px var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--cinza);border-bottom:1px solid var(--quadro);background:#FAFBFD}
.linha{border-bottom:1px solid var(--quadro);scroll-margin-top:16px}
.filtro,.linha>summary,.log summary,.marca{touch-action:manipulation}
.linha:last-child{border-bottom:0}
.linha>summary{cursor:pointer;list-style:none}
.linha>summary::-webkit-details-marker{display:none}
.linha>summary:hover{background:#F7F8FC}
.linha[open]>summary{background:var(--tinta-clara)}
.linha:target>summary{box-shadow:inset 4px 0 0 var(--tinta)}
.c-aluno b{display:block;font-weight:600}
.c-aluno small{color:var(--cinza);font:12px var(--mono);overflow-wrap:anywhere}
.c-tempo,.c-figs{font:13px var(--mono);color:var(--cinza);font-variant-numeric:tabular-nums}
.c-seta::before{content:"";display:block;width:8px;height:8px;border-right:2px solid var(--cinza);border-bottom:2px solid var(--cinza);transform:rotate(-45deg);transition:transform .15s}
.linha[open] .c-seta::before{transform:rotate(45deg)}
.selo{display:inline-block;font:600 12px var(--texto);padding:3px 10px;border-radius:999px;color:color-mix(in srgb,var(--c) 72%,#000);background:color-mix(in srgb,var(--c) 10%,#fff);border:1px solid color-mix(in srgb,var(--c) 35%,#fff)}
.testes{display:inline-flex;align-items:center;gap:8px;font:13px var(--mono)}
.testes__barra{width:56px;height:6px;border-radius:3px;background:var(--quadro);overflow:hidden}
.testes__barra i{display:block;height:100%;background:var(--ok)}
.testes--meio .testes__barra i{background:var(--dep)}
.testes--ruim{color:var(--exec)}
.mudo{color:var(--cinza)}
.corpo{padding:6px 18px 22px 18px;border-top:1px dashed var(--quadro)}
.diagnostico{color:var(--grafite);margin:14px 0;padding:10px 14px;border-left:4px solid var(--exec);background:#FBF1F0;font:13px/1.45 var(--mono);white-space:pre-wrap;overflow-wrap:anywhere}
.meta{display:grid;grid-template-columns:max-content 1fr;gap:4px 16px;margin:14px 0;font-size:14px}
.meta dt{color:var(--cinza)}.meta dd{margin:0;overflow-wrap:anywhere}
h3{color:var(--grafite);font-size:13px;font-weight:700;margin:20px 0 8px;letter-spacing:.01em}
.figs{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}
.fig{margin:0;background:#fff;border:1px solid var(--quadro);border-radius:8px;padding:8px}
.fig img{width:100%;height:auto;display:block;border-radius:4px}
.fig figcaption{font:12px var(--mono);color:var(--cinza);margin-top:6px;overflow-wrap:anywhere}
.saidas,.falhas{margin:0;padding-left:18px;font-size:14px}
.falhas pre{white-space:pre-wrap;font:12px var(--mono);color:var(--exec);margin:4px 0 10px}
.log{margin:10px 0;border:1px solid var(--quadro);border-radius:8px;background:#FBFCFE}
.log summary{cursor:pointer;padding:8px 12px;font:600 13px var(--texto)}
.log summary span{font:12px var(--mono);color:var(--cinza);font-weight:400;margin-left:6px}
.log pre{margin:0;padding:12px;max-height:420px;overflow:auto;font:12px/1.5 var(--mono);background:#161B26;color:#E5E9F0;border-radius:0 0 8px 8px;white-space:pre-wrap;overflow-wrap:anywhere}
.vazio{font-size:13px;color:var(--cinza);margin:8px 0}
.nada{padding:28px;text-align:center;color:var(--cinza)}
footer{margin-top:24px;font:12px var(--mono);color:var(--cinza)}
@media (max-width:720px){
  .cab{display:none}
  .linha>summary{grid-template-columns:1fr auto;grid-template-areas:"a s" "t f"}
  .c-aluno{grid-area:a}.c-status{grid-area:s}.c-tempo{grid-area:t}.c-testes{grid-area:f}.c-figs,.c-seta{display:none}
  .busca{margin-left:0;width:100%}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
@media print{body{background:#fff}.barra-ferramentas,.c-seta,.log{display:none}.linha{break-inside:avoid}.fig{break-inside:avoid}}
"""

JS = """
(() => {
  const filtros = [...document.querySelectorAll('.filtro')];
  const linhas = [...document.querySelectorAll('.linha')];
  const busca = document.querySelector('.busca');
  const nada = document.querySelector('.nada');
  let status = 'todos';
  function aplicar(){
    const q = (busca.value || '').trim().toLowerCase();
    let visiveis = 0;
    for (const l of linhas){
      const ok = (status === 'todos' || l.dataset.status === status) && (!q || l.dataset.nome.includes(q));
      l.hidden = !ok; if (ok) visiveis++;
    }
    nada.hidden = visiveis > 0;
  }
  filtros.forEach(b => b.addEventListener('click', () => {
    status = b.dataset.status;
    filtros.forEach(x => x.setAttribute('aria-pressed', String(x === b)));
    aplicar();
  }));
  busca.addEventListener('input', aplicar);
  // Impressão: abre todas as entregas (diagnóstico, gráficos, testes) e restaura depois.
  let abertasAntes = [];
  addEventListener('beforeprint', () => {
    abertasAntes = linhas.filter(l => l.open);
    linhas.forEach(l => { l.open = true; });
  });
  addEventListener('afterprint', () => linhas.forEach(l => { l.open = abertasAntes.includes(l); }));
  document.querySelectorAll('.marca').forEach(m => m.addEventListener('click', () => {
    const alvo = document.querySelector(m.getAttribute('href'));
    if (alvo){ alvo.hidden = false; alvo.open = true; }
  }));
})();
"""

PAGINA = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{titulo} · relatório de entregas</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..800&family=JetBrains+Mono:wght@400;600&display=swap">
<style>{css}</style>
</head>
<body>
<main class="folha">
  <header class="topo">
    <p class="rubrica">Relatório de entregas · {quando}</p>
    <h1>{titulo}</h1>
    <p class="frase">{frase}</p>
    <ul class="config">{config}</ul>
    <section class="diario" aria-label="Situação de cada entrega">
      <p class="diario__titulo"><span>Uma marca por entrega, em ordem alfabética. Clique para abrir.</span></p>
      <div class="marcas">{marcas}</div>
    </section>
  </header>
  <div class="barra-ferramentas" role="toolbar" aria-label="Filtrar entregas">
    {filtros}
    <input class="busca" type="search" name="busca" autocomplete="off" spellcheck="false" placeholder="Buscar aluno ou link…" aria-label="Buscar aluno ou link">
  </div>
  <section class="tabela" aria-labelledby="titulo-entregas">
    <h2 class="sr" id="titulo-entregas">Entregas por aluno</h2>
    <div class="cab" aria-hidden="true"><span>Aluno</span><span>Situação</span><span>Tempo</span><span>Testes</span><span>Gráficos</span><span></span></div>
    {linhas}
    <p class="nada" role="status" hidden>Nenhuma entrega com esse filtro. Escolha “Todas” ou limpe a busca.</p>
  </section>
  <footer>Gerado por <code>entrega avaliar</code>. Tempo = execução do código do aluno; o preparo (download, ambiente, dados) aparece no detalhe.</footer>
</main>
<script>{js}</script>
</body>
</html>
"""
