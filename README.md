# Entrega Fácil

Ferramenta para atividades universitárias de Python e Ciência de Dados: o **aluno** declara dependências e a base de dados em `entrega.yaml` e entrega seu **`.zip`** no Microsoft Teams; o **professor** roda aquele `.zip` em isolamento — sem instalar bibliotecas na mão nem procurar a base — e repete o mesmo passo para o próximo aluno.

> **Limite da base de dados:** o programa funciona com qualquer base (Kaggle, Google Drive, Google Sheets, GitHub, Hugging Face, Dropbox, Zenodo, URL direta ou arquivo local), **desde que a base venha dentro do `.zip` ou em um link aberto declarado no `entrega.yaml`**. Para link privado de uma base declarada, use `--dados nome=copia.csv`; base não declarada não tem como ser achada nem substituída. O primeiro uso precisa de internet (para baixar a ferramenta, dependências e bases online).

---

## Professor: avaliar 1 aluno (sem saber terminal)

### Opção 1 — Google Colab (zero instalação)

[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/LuKeTempestt/entrega-facil/blob/main/modelos/colab/abrir_entrega.ipynb)

1. Clique em **Abrir no Colab** e entre na sua conta Google.
2. Para o `.zip` baixado do Microsoft Teams, **marque `ENVIAR_ARQUIVOS_ZIP` e deixe o link vazio** *(ou cole 1 link em `LINK_DA_ENTREGA` com a caixa desmarcada)* e clique em **▶**.
3. Na primeira vez, o Google mostra *"Este notebook não é de autoria do Google"* — clique em **Executar assim mesmo**.
4. O relatório HTML com status, saída e gráficos aparece na própria página.

### Opção 2 — Lançador pronto (instala o `uv` sozinho)

- **Windows:** baixe o arquivo puro [`avaliar.cmd`](https://raw.githubusercontent.com/LuKeTempestt/entrega-facil/v0.2.0/professor/avaliar.cmd) (botão direito → *Salvar link como...*; também em [`professor/avaliar.cmd`](professor/avaliar.cmd)).
  - **Sem terminal:** arraste o `.zip` do aluno para cima de `avaliar.cmd` (ou dê duplo clique e cole o caminho). A janela não fecha sozinha e o `relatorio.html` abre no navegador.
  - **Pelo terminal:** abra a pasta no Explorador, clique na barra de endereço, digite `cmd`, aperte Enter e rode:

```bat
.\avaliar.cmd aluno.zip
```

- **macOS / Linux:** baixe [`avaliar.sh`](https://raw.githubusercontent.com/LuKeTempestt/entrega-facil/v0.2.0/professor/avaliar.sh) (também em [`professor/avaliar.sh`](professor/avaliar.sh)), abra o terminal na pasta e rode:

```bash
chmod +x avaliar.sh
./avaliar.sh aluno.zip
```

### Opção 3 — 1 comando direto no terminal (sem Git)

1. Se ainda não tem o `uv`, instale em 1 comando:
   - **Windows (PowerShell):** `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   - **macOS / Linux:** `curl -LsSf https://astral.sh/uv/install.sh | sh`
2. Na pasta onde baixou o `.zip` do aluno no Microsoft Teams *(Moodle ou Google Classroom: baixe o `.zip` do aluno e passe igual)*, rode:

```bash
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip entrega avaliar aluno.zip
```

3. Saída no terminal (o `relatorio.html` abre sozinho no navegador e fica salvo em `relatorio_aluno/`, sem apagar alunos anteriores):

```text
Avaliando aluno.zip (venv uv)
aluno: ok (10,6 s)
Relatório: .../relatorio_aluno/relatorio.html
```

> **Aviso de segurança:** por padrão (sem `--docker`), o código do aluno roda em um `venv` separado, mas **com as permissões da sua conta**. Para entrega de origem desconhecida, adicione `--docker` (isola rede, arquivos do computador e limites de CPU/RAM).

Passo a passo completo (trocar a base com `--dados`, `.zip` sem `entrega.yaml`, `--docker`, redes com proxy HTTPS e testes `pytest`): **[Guia do Professor](docs/guia-professor.md)**.

---

## Aluno: preparar e entregar em 4 passos

```bash
# 1. Na pasta da atividade, gere entrega.yaml e requirements.txt
entrega init

# 2. No seu código (.py ou .ipynb), carregue a base sem caminho absoluto:
#    from entrega import dados
#    df = dados.carregar("estudantes")

# 3. Confira manifesto, dependências, links da base e caminhos absolutos
entrega check

# 4. Gere o .zip limpo e anexe na Tarefa do Microsoft Teams
entrega empacotar
```

Passo a passo completo (Jupyter/Colab e tabela de links por plataforma): **[Guia do Aluno](docs/guia-aluno.md)**.

---

## Exemplo pronto e estrutura

A pasta [`exemplos/ai-social-media/`](exemplos/ai-social-media/) traz uma entrega completa usando a base pública do Kaggle [**AI & Social Media Impact: Student Health & Grades**](https://www.kaggle.com/datasets/debayank2024/ai-and-social-media-impact-student-health-and-grades) (15.000 linhas × 14 colunas, 0 nulos, licença [CC0](https://creativecommons.org/publicdomain/zero/1.0/)).

```text
entrega-facil/
├── entrega/                  # Núcleo (manifesto, fontes, cache, CLI) e avaliador (venv/Docker + HTML)
├── exemplos/ai-social-media/ # Entrega-modelo completa (.py, .ipynb, entrega.yaml, amostra CC0)
├── docs/                     # guia-aluno.md e guia-professor.md
├── professor/                # Lançadores avaliar.cmd (Windows) e avaliar.sh (macOS/Linux)
├── modelos/colab/            # Notebook pronto abrir_entrega.ipynb para Google Colab
└── tests/                    # Suíte automatizada de testes
```

Histórico de versões em **[CHANGELOG.md](CHANGELOG.md)**. Código sob a [licença MIT](LICENSE); amostra em `exemplos/ai-social-media/dados/` em domínio público (CC0).
