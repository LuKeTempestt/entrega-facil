"""Gera abrir_entrega.ipynb (rodar de novo depois de editar CELULA)."""
import json
from pathlib import Path

CELULA = r'''#@title ▶ Abrir e rodar a entrega { display-mode: "form" }
#@markdown Cole o link da entrega (GitHub, Google Drive ou .zip). Vários links: um por linha ou separados por vírgula.
LINK_DA_ENTREGA = ""  #@param {type:"string"}
#@markdown Opcional: pasta com testes pytest (ex.: `/content/drive/MyDrive/testes_atv2`; monte o Drive antes).
PASTA_DE_TESTES = ""  #@param {type:"string"}
#@markdown Opcional: trocar a base de todas as entregas, no formato `nome=link_ou_caminho`.
TROCAR_BASE = ""  #@param {type:"string"}
TEMPO_LIMITE_SEGUNDOS = 600  #@param {type:"integer"}
#@markdown De onde instalar o pacote `entrega` (não mude, a não ser que o curso use outro endereço).
INSTALAR_DE = "git+https://github.com/LuKeTempestt/entrega-facil@v0.1.1"  #@param {type:"string"}

import os, re, subprocess, sys
from pathlib import Path

if not LINK_DA_ENTREGA.strip():
    raise SystemExit("Cole o link da entrega no campo LINK_DA_ENTREGA e rode de novo.")

# 1) Instala uv + entrega (uma vez por sessão do Colab).
try:
    import entrega.avaliador  # noqa: F401
except ImportError:
    print("Instalando entrega (cerca de 1 minuto)...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv", INSTALAR_DE], check=True)

# 2) Monta a lista e roda a avaliação, cada entrega em uma venv própria.
links = [l.strip() for l in re.split(r"[\n,]+", LINK_DA_ENTREGA) if l.strip()]
trabalho = Path("/content/avaliacao" if Path("/content").exists() else "avaliacao")
trabalho.mkdir(parents=True, exist_ok=True)
(trabalho / "lista.txt").write_text("\n".join(links) + "\n", encoding="utf-8")
cmd = [sys.executable, "-m", "entrega.avaliador", str(trabalho / "lista.txt"),
       "--saida", str(trabalho / "relatorio"), "--timeout", str(TEMPO_LIMITE_SEGUNDOS)]
if PASTA_DE_TESTES.strip():
    cmd += ["--testes", PASTA_DE_TESTES.strip()]
if TROCAR_BASE.strip():
    cmd += ["--dados", TROCAR_BASE.strip()]
subprocess.run(cmd, check=False)

# 3) Mostra o relatório aqui mesmo (logs, gráficos e testes de cada entrega).
relatorio = trabalho / "relatorio" / "relatorio.html"
if relatorio.exists():
    from IPython.display import HTML, display
    display(HTML(relatorio.read_text(encoding="utf-8")))
    print(f"Relatório: {relatorio}  |  Planilha: {relatorio.with_suffix('.csv')}")
else:
    print("O relatório não foi gerado; veja as mensagens acima.")
'''

INTRO = """# Abrir entrega de aluno

Rode a célula abaixo (▶). Ela instala o `entrega`, baixa o código do link, instala as dependências do aluno, encontra a base de dados e roda tudo com tempo limite.

No fim aparece o relatório: situação (ok, erro de dependência, base inacessível, timeout, erro de execução), saída do programa, gráficos e, se você indicar, o resultado dos seus testes.

O código do aluno roda nesta máquina do Colab, que é descartável. Não monte seu Google Drive se não precisar dos testes que estão nele."""


def celula_codigo(fonte: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {"cellView": "form"},
            "outputs": [], "source": fonte.splitlines(keepends=True)}


nb = {
    "nbformat": 4,
    "nbformat_minor": 0,
    "metadata": {"colab": {"provenance": [], "name": "abrir_entrega.ipynb"},
                 "kernelspec": {"name": "python3", "display_name": "Python 3"},
                 "language_info": {"name": "python"}},
    "cells": [
        {"cell_type": "markdown", "metadata": {}, "source": INTRO.splitlines(keepends=True)},
        celula_codigo(CELULA),
    ],
}
destino = Path(__file__).with_name("abrir_entrega.ipynb")
destino.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("gerado:", destino)
