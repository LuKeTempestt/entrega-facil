# Entrega Fácil

Ferramenta para atividades universitárias de Python e Ciência de Dados: o **aluno** declara dependências e fontes de dados em um único arquivo (`entrega.yaml`) e o **professor** roda uma entrega ou a turma inteira em isolamento — sem instalar bibliotecas na mão e sem caçar arquivos de dados.

Funciona com **qualquer base de dados** hospedada em **qualquer lugar** (Kaggle, Google Drive, Google Sheets, GitHub, Hugging Face, Dropbox, Zenodo, OneDrive/SharePoint, URL direta ou arquivo local), com troca de base em tempo de execução via `--dados` ou `ENTREGA_DADOS_<NOME>`.

---

## Professor: comece em 1 passo (sem saber terminal)

Corrija entregas sem instalar bibliotecas na mão e sem procurar a base de dados do aluno.

### Opção 1 — Sem instalar nada no computador (Google Colab)

[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/LuKeTempestt/entrega-facil/blob/main/modelos/colab/abrir_entrega.ipynb)

1. Clique em **Abrir no Colab** acima e entre com sua conta Google.
2. **Se baixou o `.zip` do aluno no Microsoft Teams:** marque a caixa `ENVIAR_ARQUIVOS_ZIP`. *(Se recebeu links de GitHub/Drive, cole em `LINK_DA_ENTREGA`.)*
3. Clique no botão **▶** da célula.
4. Na primeira vez, o Google mostra o aviso *"Este notebook não é de autoria do Google"* — clique em **Executar assim mesmo**.
5. Se marcou `ENVIAR_ARQUIVOS_ZIP`, clique em **Escolher arquivos** e selecione o `.zip` do aluno.
6. Você verá `Instalando entrega (cerca de 1 minuto)...` e, logo abaixo, o relatório com status, gráficos e logs.

### Opção 2 — Lançador pronto (instala o `uv` sozinho e abre o relatório no navegador)

- **Windows:** baixe direto [`avaliar.cmd`](https://raw.githubusercontent.com/LuKeTempestt/entrega-facil/v0.1.2/professor/avaliar.cmd) (clique com o botão direito → *Salvar link como...* — arquivo puro, não a página do GitHub; também em [`professor/avaliar.cmd`](professor/avaliar.cmd)).
  - **Sem usar terminal:** arraste o **`.zip` do aluno baixado do Microsoft Teams** (ou uma pasta com vários `.zip`) para cima do arquivo `avaliar.cmd` — ou dê duplo clique nele e cole o caminho. A janela não fecha sozinha e abre o `relatorio.html` automaticamente no navegador.
  - **Pelo terminal na pasta:** abra a pasta no Explorador de Arquivos, clique na barra de endereço lá em cima, digite `cmd` e aperte Enter. Depois digite:

```bat
.\avaliar.cmd aluno.zip
```

- **macOS / Linux:** baixe direto [`avaliar.sh`](https://raw.githubusercontent.com/LuKeTempestt/entrega-facil/v0.1.2/professor/avaliar.sh) (também em [`professor/avaliar.sh`](professor/avaliar.sh)).
  - No Mac, clique com o botão direito na pasta onde salvou o arquivo e escolha **Novo Terminal na Pasta** (no Linux: *Abrir no Terminal*).
  - Na 1ª vez, dê permissão com `chmod +x avaliar.sh` e rode:

```bash
./avaliar.sh aluno.zip
```

*(Também aceita uma pasta com vários `.zip` ou `lista.txt`, além de `--docker` e `--testes`. O `relatorio.html` abre automaticamente via navegador.)*

### Opção 3 — 1 comando direto no terminal (sem precisar de Git)

No **Microsoft Teams**, o aluno roda `entrega empacotar` e anexa o `.zip` na tarefa; você baixa o `.zip` daquele aluno e roda 1 comando. *(Moodle ou Google Classroom: baixe o `.zip` ou a pasta de envios e passe da mesma forma.)* O comando usa a versão fixa **`v0.1.2`** sem precisar de Git.

1. Se ainda não tem o `uv`, instale em 1 comando:
   - **Windows (PowerShell):** `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   - **macOS / Linux:** `curl -LsSf https://astral.sh/uv/install.sh | sh`
2. Abra o terminal na pasta onde está o `.zip` do aluno e rode:

```bash
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega avaliar aluno.zip
```

3. Ao terminar, você verá na tela:

```text
1/1 entregas ok.
Relatório: relatorio_entregas/relatorio.html
Planilha:  relatorio_entregas/relatorio.csv
```

4. Dê clique duplo em `relatorio_entregas/relatorio.html` (abre no navegador) ou em `relatorio_entregas/relatorio.csv` (abre direto no Excel em português).

*(Alternativas: passe uma pasta com vários `.zip` ou `lista.txt` no lugar de `aluno.zip`; para a **versão mais recente** sem Git, troque a URL por `https://github.com/LuKeTempestt/entrega-facil/archive/refs/heads/main.zip`; para quem **já tem Git**, também vale `uvx --from git+https://github.com/LuKeTempestt/entrega-facil entrega avaliar aluno.zip`. Veja o passo a passo completo em [`docs/guia-professor.md`](docs/guia-professor.md#entrega-pelo-microsoft-teams).)*

> **Aviso de segurança:** no modo padrão (sem Docker), o código do aluno roda em um ambiente Python separado (`venv`), mas **com as permissões da sua conta** — mais simples e rápido para turmas conhecidas. Para entregas de origem desconhecida ou avaliação em escala, adicione `--docker` (isola rede, arquivos do computador e caches entre alunos).

---

## Em 30 segundos

### Para o aluno

```bash
# 1. Na pasta da atividade, gere o manifesto entrega.yaml
entrega init

# 2. No seu código (analise.py ou analise.ipynb), carregue a base sem caminho absoluto:
#    from entrega import dados
#    df = dados.carregar("estudantes")

# 3. Confira todas as fontes, dependências e caminhos absolutos, depois gere o .zip (opcional: --saida entrega.zip)
entrega check
entrega empacotar
```

Passo a passo completo (incluindo Jupyter/Colab e tabela de links por plataforma): **[Guia do Aluno](docs/guia-aluno.md)**.

---

### Recursos principais para o professor

Com o `entrega` instalado (ou trocando `entrega` pelo comando `uvx` acima):

```bash
# Rodar uma entrega avulsa (repositório GitHub, .zip ou pasta local)
entrega run exemplos/ai-social-media

# Avaliar o .zip de um aluno baixado do Microsoft Teams (ou pasta com vários .zip / lista.txt / .csv)
entrega avaliar aluno.zip --timeout 300

# Rodar com isolamento em Docker (recomendado para entregas desconhecidas)
entrega avaliar aluno.zip --docker --cpus 1 --memoria 2g

# Trocar a base de dados sem editar o código do aluno (útil também se a base só existir no OneDrive institucional)
entrega avaliar aluno.zip --dados estudantes=bases/prova_oculta.csv
```

- **Relatório pronto para compartilhar:** `relatorio.csv` sai em **UTF-8 com BOM**, separador `;` e vírgula decimal (abre direto no Excel pt-BR; no Google Sheets, importe com `;`). Tanto o `relatorio.html` quanto o `relatorio.csv` anonimizam caminhos da máquina do professor (`<entrega>`, `<relatório>`, `<testes>`, `<temp>`, `~`) e origens locais (`ana`, `ana.zip`).
- **Status oficiais:** `ok`, `erro_dependencia` (detectado direto pelo núcleo), `base_inacessivel`, `entrega_inacessivel` (rótulo *código inacessível*), `timeout`, `erro_execucao`.
- **Segurança no `--docker`:** roda em 3 fases (`baixar`, `preparar`, `rodar`), isolando até entregas maliciosas entre alunos (5 entregas em 68 s com cache quente; 87–103 s na 1ª vez). Cada versão usa a tag `entrega-avaliador:<versão>-<hash>` (~940 MB; limpe antigas com `docker images entrega-avaliador` e `docker image rm entrega-avaliador:<tag>`).

Passo a passo completo (incluindo Colab, Docker, Devcontainer, redes com HTTPS interceptado e riscos aceitos): **[Guia do Professor](docs/guia-professor.md)**, **[FAQ](docs/faq.md)** e histórico de versões em **[CHANGELOG.md](CHANGELOG.md)**.

---

## Como funciona o fluxo

```mermaid
flowchart LR
    subgraph Aluno["Lado do Aluno"]
        A1["Código (.py ou .ipynb)\ndados.carregar('estudantes')"]
        A2["entrega.yaml +\nrequirements.txt"]
        A3["entrega check &\nentrega empacotar"]
        A1 --> A3
        A2 --> A3
    end

    subgraph Entrega["Envio"]
        E1[".zip na Tarefa do\nMicrosoft Teams"]
    end

    subgraph Professor["Lado do Professor"]
        P1["entrega run / entrega avaliar /\nColab / Docker"]
        P2{"Override de base?\n(--dados ou\nENTREGA_DADOS_*)"}
        P3["Cache local\n~/.cache/entrega/"]
        P4["Fontes em ordem:\nKaggle -> Drive -> GitHub\n-> URL -> Local"]
        P5["Execução isolada\n(uv/venv ou Docker sem rede)\n+ timeout + pytest"]
        P6["resultados/ +\nrelatorio.html & relatorio.csv"]
    end

    A3 --> E1 --> P1 --> P2
    P2 -->|"Sim"| P5
    P2 -->|"Não"| P3
    P3 -->|"Miss"| P4 --> P3
    P3 -->|"Hit"| P5
    P5 --> P6
```

---

## Contrato da entrega

Toda entrega traz um arquivo `entrega.yaml` na raiz:

```yaml
aluno:
  nome: "Maria Clara Silva"
  matricula: "20260142"
atividade: "Impacto do uso de IA e redes sociais no sono, saúde mental e notas"
python: "3.11"
entrada: analise.py              # ou analise.ipynb
dependencias: requirements.txt   # ou pyproject.toml
dados:
  - nome: estudantes
    fontes:                      # tentadas em ordem até uma funcionar
      - kaggle: debayank2024/ai-and-social-media-impact-student-health-and-grades
      - url: https://raw.githubusercontent.com/LuKeTempestt/entrega-facil/main/exemplos/ai-social-media/dados/amostra_estudantes.csv
      - caminho: dados/amostra_estudantes.csv
    arquivo: "*.csv"
    sha256: null
saidas:
  - resultados/
```

No código do aluno:

- `dados.carregar("estudantes")` retorna um `DataFrame` do `pandas` (detectando CSV, TSV, XLSX, JSON, Parquet ou ZIP).
- `dados.caminho("estudantes")` retorna um `pathlib.Path` local do arquivo resolvido.

---

## Exemplo pronto incluído

A pasta [`exemplos/ai-social-media/`](exemplos/ai-social-media/) traz uma entrega completa de aluno usando a base pública do Kaggle [**AI & Social Media Impact: Student Health & Grades**](https://www.kaggle.com/datasets/debayank2024/ai-and-social-media-impact-student-health-and-grades) (`AI_SocialMedia_Student_Health_Dataset_clean.csv`):

- **Base real medida:** 15.000 linhas × 14 colunas, 0 valores nulos, 0 linhas duplicadas. Licença verificada na página e API do Kaggle: [**CC0: Public Domain**](https://creativecommons.org/publicdomain/zero/1.0/) (permite redistribuição da amostra).
- **Arquivos da entrega:** `entrega.yaml` (com fontes Kaggle + URL GitHub raw apontando para `amostra_estudantes.csv` neste repositório + amostra local estratificada de 300 linhas), `requirements.txt`, `analise.py` e `analise.ipynb`.
- **Análise e saídas em `resultados/`:** correlação entre uso diário de redes sociais/IA e sono, saúde mental, isolamento social e notas; médias por nível de burnout (`Low` a `Severe`); 3 gráficos PNG, 2 tabelas CSV e `resumo.txt`.

---

## Estrutura do projeto

```text
entrega-facil/
├── entrega/                  # Pacote principal (manifesto, fontes, cache, CLI)
│   └── avaliador/            # Avaliação em lote, isolamento (uv/Docker + Dockerfile embutido) e relatório HTML/CSV
├── exemplos/
│   └── ai-social-media/      # Entrega-modelo completa (.py + .ipynb + entrega.yaml)
├── docs/
│   ├── guia-aluno.md         # Passo a passo para preparar, hospedar a base e entregar
│   ├── guia-professor.md     # Rodar 1 entrega, avaliar turma, Colab/Docker e override de base
│   └── faq.md                # Dúvidas frequentes de alunos e professores
├── .devcontainer/
│   ├── devcontainer.json     # Ambiente pronto para VS Code / Codespaces (com docker-in-docker)
│   └── pos-criacao.sh        # Instala uv e o pacote entrega automaticamente
├── professor/
│   ├── avaliar.cmd           # Lançador 1-comando para Windows (instala uv se precisar)
│   └── avaliar.sh            # Lançador 1-comando para Linux/macOS (instala uv se precisar)
├── modelos/colab/
│   └── abrir_entrega.ipynb   # Formulário pronto no Google Colab
└── tests/                    # Suíte automatizada de testes
```

## Para desenvolvedores e testes locais

A partir de um clone local do repositório:

```bash
# Instalar em modo editável
pip install -e .

# Ou rodar o avaliador sem instalar no Python global (ambiente efêmero via uv)
python -m uv run --no-project --python 3.11 --with-editable . --with uv python -m entrega.avaliador lista.txt --timeout 300

# Rodar a suíte de testes
UV_SYSTEM_CERTS=1 python -m uv run --no-project --with-editable . --with uv --with pytest --with pytest-httpserver --with pyarrow python -m pytest tests/ -q
```

*(Para testar os lançadores apontando para o clone local, defina `ENTREGA_ORIGEM=.`. O venv do aluno instala apenas 11 pacotes em entregas CSV comuns — mediana de 1,0 s com cache aquecido — e o prazo de instalação é configurável via `ENTREGA_TIMEOUT_PREPARO` / `--timeout-preparo`.)*

## Licença

Código sob a [licença MIT](LICENSE). A amostra de dados em `exemplos/ai-social-media/dados/` vem de uma base do Kaggle em domínio público (CC0).
