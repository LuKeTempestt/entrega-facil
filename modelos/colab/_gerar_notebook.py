"""Gera abrir_entrega.ipynb (rodar de novo depois de editar CELULA)."""
import json
from pathlib import Path

CELULA = r'''#@title ▶ Abrir e rodar a entrega { display-mode: "form" }
#@markdown Cole um link da entrega (GitHub, Google Drive ou .zip na web) ou use o envio abaixo.
LINK_DA_ENTREGA = ""  #@param {type:"string"}
#@markdown Marque esta caixa para enviar o `.zip` do aluno baixado do Microsoft Teams. Deixe o campo de link vazio.
ENVIAR_ARQUIVOS_ZIP = False  #@param {type:"boolean"}
#@markdown Opcional: pasta com testes pytest (ex.: `/content/drive/MyDrive/testes_atv2`; monte o Drive antes).
PASTA_DE_TESTES = ""  #@param {type:"string"}
#@markdown Opcional: trocar a base desta entrega, no formato `nome=link_ou_caminho`.
TROCAR_BASE = ""  #@param {type:"string"}
TEMPO_LIMITE_SEGUNDOS = 600  #@param {type:"integer"}
#@markdown De onde instalar o pacote `entrega` (não mude, a não ser que o curso use outro endereço).
INSTALAR_DE = "git+https://github.com/LuKeTempestt/entrega-facil@v0.2.0"  #@param {type:"string"}

import shutil
import subprocess
import sys
from pathlib import Path

trabalho = Path("/content/avaliacao" if Path("/content").exists() else "avaliacao").absolute()
saida = trabalho / "relatorio"

entrada = LINK_DA_ENTREGA.strip()
if bool(entrada) == ENVIAR_ARQUIVOS_ZIP:
    raise SystemExit("Cole um link ou marque o envio de um .zip. Escolha apenas uma opção.")

if ENVIAR_ARQUIVOS_ZIP:
    try:
        from google.colab import files
    except ImportError as exc:
        raise SystemExit("O envio de arquivos só funciona no Google Colab.") from exc
    print("Clique em 'Escolher arquivos' e selecione o .zip do aluno.")
    enviados = files.upload()
    if len(enviados) != 1:
        raise SystemExit("Selecione exatamente um arquivo .zip.")
    nome, conteudo = next(iter(enviados.items()))
    if Path(nome).suffix.lower() != ".zip":
        raise SystemExit("Selecione um arquivo com extensão .zip.")
    pasta_zips = trabalho / "zips_enviados"
    pasta_zips.mkdir(parents=True, exist_ok=True)
    destino = pasta_zips / Path(nome).name
    destino.write_bytes(conteudo)
    entrada = str(destino)
elif len(entrada.split()) != 1 or not entrada.startswith(("https://", "http://")):
    raise SystemExit("Cole um único link HTTP ou HTTPS em LINK_DA_ENTREGA.")

# 1) Instala uv + entrega (uma vez por sessão do Colab).
try:
    import entrega.avaliador  # noqa: F401
except ImportError:
    print("Instalando entrega (cerca de 1 minuto)...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv", INSTALAR_DE], check=True)

# 2) Limpa a saída anterior e roda a avaliação desta entrega.
if saida.exists():
    shutil.rmtree(saida)
cmd = [sys.executable, "-m", "entrega", "avaliar", entrada, "--nao-abrir",
       "--saida", str(saida), "--timeout", str(TEMPO_LIMITE_SEGUNDOS)]
if PASTA_DE_TESTES.strip():
    cmd += ["--testes", PASTA_DE_TESTES.strip()]
if TROCAR_BASE.strip():
    cmd += ["--dados", TROCAR_BASE.strip()]
resultado = subprocess.run(cmd, check=False)

# 3) Mostra o relatório gerado pela avaliação atual.
relatorio = saida / "relatorio.html"
if resultado.returncode == 0 and relatorio.is_file():
    from IPython.display import HTML, display
    display(HTML(relatorio.read_text(encoding="utf-8")))
    print(f"Relatório: {relatorio}")
else:
    print("O relatório não foi gerado; veja as mensagens acima.")
'''

INTRO = """# Abrir entrega de aluno

Rode a célula abaixo (**▶**). Ela instala o `entrega`, recebe o `.zip` do aluno (ou baixa de um link), instala as dependências, encontra a base de dados e roda tudo com tempo limite.

> **Aviso do Google na primeira execução:** o Colab mostra a janela *"Este notebook não é de autoria do Google"* — clique em **Executar assim mesmo**.

- **Se baixou o `.zip` do aluno no Microsoft Teams:** marque `ENVIAR_ARQUIVOS_ZIP` e clique em **▶** — aparecerá o botão **Escolher arquivos** para subir o `.zip` do seu computador.
- **Se recebeu um link (GitHub, Google Drive ou `.zip` na web):** cole em `LINK_DA_ENTREGA` e deixe a caixa de envio desmarcada.

No fim aparece o relatório: situação (ok, erro de dependência, base inacessível, código inacessível, timeout, erro de execução), saída do programa, gráficos e, se você indicar, o resultado dos seus testes.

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
