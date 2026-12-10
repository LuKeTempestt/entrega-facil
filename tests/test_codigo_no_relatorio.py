"""m39b (G): o código do aluno aparece no relatório para o professor corrigir sem abrir o .zip.

entrega/avaliador/avaliar.py:ler_codigo + relatorio.py:_codigo — dono: Claude Code.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from entrega.avaliador import cli
from entrega.avaliador.avaliar import LIMITE_CODIGO, MAX_ARQUIVOS_CODIGO, Config, Registro, ler_codigo
from entrega.avaliador.relatorio import gerar_html


def _arquivos(raiz: Path, membros: dict[str, str]) -> Path:
    for nome, conteudo in membros.items():
        (raiz / nome).parent.mkdir(parents=True, exist_ok=True)
        (raiz / nome).write_text(conteudo, encoding="utf-8")
    return raiz


def test_entrada_primeiro_depois_os_outros_py(tmp_path):
    _arquivos(tmp_path, {
        "main.py": "import util\n", "util.py": "X = 1\n", "pacote/b.py": "B = 2\n",
        ".oculto/c.py": "nao\n", "__pycache__/d.py": "nao\n", "venv/Lib/site-packages/e.py": "nao\n",
        "dados/base.csv": "id\n1\n", "leia-me.txt": "nao",
    })
    assert ler_codigo(tmp_path, "main.py") == [
        ("main.py", "import util\n"), ("pacote/b.py", "B = 2\n"), ("util.py", "X = 1\n"),
    ]


def test_notebook_mostra_so_as_celulas_de_codigo(tmp_path):
    nb = {"cells": [
        {"cell_type": "markdown", "metadata": {}, "source": ["# Título do aluno"]},
        {"cell_type": "code", "metadata": {}, "execution_count": 1, "source": ["import pandas as pd\n", "df = 1"],
         "outputs": [{"output_type": "stream", "name": "stdout", "text": "saida antiga"}]},
    ]}
    _arquivos(tmp_path, {"analise.ipynb": json.dumps(nb), "extra.py": "Y = 3\n"})
    assert ler_codigo(tmp_path, "analise.ipynb") == [
        ("analise.ipynb", "import pandas as pd\ndf = 1"), ("extra.py", "Y = 3\n"),
    ]


def test_arquivo_grande_e_cortado_com_aviso(tmp_path):
    _arquivos(tmp_path, {"main.py": "x = 1  # comentário\n" * 20000})  # ~400 KB
    ((_, texto),) = ler_codigo(tmp_path, "main.py")
    assert len(texto.encode("utf-8")) < LIMITE_CODIGO + 200
    assert texto.endswith(f"[cortado: o arquivo tem {(tmp_path / 'main.py').stat().st_size // 1024} KB; "
                          f"aqui só os primeiros {LIMITE_CODIGO // 1024} KB]")


def test_muitos_arquivos_avisa_quantos_ficaram_de_fora(tmp_path):
    _arquivos(tmp_path, {f"m{i:02d}.py": f"N = {i}\n" for i in range(MAX_ARQUIVOS_CODIGO + 5)})
    lidos = ler_codigo(tmp_path, "")
    assert len(lidos) == MAX_ARQUIVOS_CODIGO + 1
    assert lidos[-1] == ("", "… e mais 5 arquivos .py não mostrados.")


def test_entrada_fora_da_entrega_nao_e_lida(tmp_path):
    (tmp_path / "segredo.py").write_text("SENHA = 1\n", encoding="utf-8")
    entrega = _arquivos(tmp_path / "entrega", {"main.py": "print(1)\n"})
    assert ler_codigo(entrega, "../segredo.py") == [("main.py", "print(1)\n")]


def test_html_escapa_recolhe_e_anonimiza(tmp_path):
    reg = Registro(ident="ana", origem="ana.zip", slug="ana", status="ok", codigo=[
        ("main.py", "print('<script>alert(1)</script>')\nopen(r'C:\\Users\\aluna_x\\base.csv')\n"),
    ])
    html = gerar_html(reg, Config(saida=tmp_path), tmp_path / "relatorio.html").read_text(encoding="utf-8")
    assert '<details class="log codigo"><summary>Código do aluno <span>1 arquivo</span></summary>' in html
    assert "<script>alert" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "aluna_x" not in html  # caminho da máquina do aluno vira ~ (privacidade.py)


@pytest.fixture
def host_pronto():
    from entrega.avaliador import executor

    executor.preparar_host()


def test_codigo_entregue_aparece_mesmo_se_o_aluno_o_altera_ao_rodar(tmp_path, monkeypatch, host_pronto):
    """O relatório mostra o código lido ANTES de rodar, não o que sobrou depois."""
    monkeypatch.chdir(tmp_path)
    with zipfile.ZipFile(tmp_path / "bruno.zip", "w") as z:
        z.writestr("main.py", "# versao entregue\nopen(__file__, 'w').write('# apagado')\nprint('rodou')\n")
    assert cli.main(["bruno.zip", "--timeout", "120"]) == 0
    html = (tmp_path / "relatorio_bruno" / "relatorio.html").read_text(encoding="utf-8")
    assert "# versao entregue" in html and "rodou" in html
