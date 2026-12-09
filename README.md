# Entrega Fácil

Ferramenta para atividades universitárias de Python e Ciência de Dados: o **aluno** declara dependências e fontes de dados em um único arquivo (`entrega.yaml`) e o **professor** roda uma entrega ou a turma inteira em isolamento — sem instalar bibliotecas na mão e sem caçar arquivos de dados.

Funciona com **qualquer base de dados** hospedada em **qualquer lugar** (Kaggle, Google Drive, GitHub, URL direta ou arquivo local), com troca de base em tempo de execução via `--dados` ou `ENTREGA_DADOS_<NOME>`.

---

## Professor: 1 comando

Corrija entregas sem instalar bibliotecas na mão e sem procurar a base de dados do aluno.

### Opção 1 — Sem instalar nada (no navegador)

[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/LuKeTempestt/entrega-facil/blob/main/modelos/colab/abrir_entrega.ipynb)

1. Clique em **Abrir no Colab** acima.
2. Cole o link da entrega do aluno em `LINK_DA_ENTREGA` (ou vários links, um por linha).
3. Clique em **▶**.
4. Você verá `Instalando entrega (cerca de 1 minuto)...` e, logo abaixo, o relatório com status, gráficos e logs.

### Opção 2 — Em 1 comando no terminal (sem precisar de Git)

Não precisa de Git instalado: o comando baixa o `.zip` da versão fixa **`v0.1.1`** para avaliar toda a turma do mesmo jeito.

1. Salve os links em `lista.txt` (um por linha) ou reúna os `.zip` em uma pasta.
2. Rode este comando (precisa apenas do [`uv`](https://docs.astral.sh/uv/)):

```bash
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.1.zip entrega avaliar lista.txt
```

3. Ao terminar, você verá na tela:

```text
28/30 entregas ok.
Relatório: relatorio_entregas/relatorio.html
Planilha:  relatorio_entregas/relatorio.csv
```

4. Abra `relatorio_entregas/relatorio.html` no navegador ou `relatorio.csv` direto no Excel em português.

*(Alternativas: para a **versão mais recente** sem Git, troque a URL por `https://github.com/LuKeTempestt/entrega-facil/archive/refs/heads/main.zip`; para quem **já tem Git instalado**, também vale `uvx --from git+https://github.com/LuKeTempestt/entrega-facil entrega avaliar lista.txt`.)*

### Opção 3 — Pelos lançadores prontos (instala até o `uv` sozinho)

Os scripts [`professor/avaliar.cmd`](professor/avaliar.cmd) (Windows) e [`professor/avaliar.sh`](professor/avaliar.sh) (Linux/macOS) já instalam o `uv` automaticamente se ele não existir e ativam `UV_SYSTEM_CERTS=1`:

1. Baixe `professor/avaliar.cmd` (Windows) ou `professor/avaliar.sh` (Linux/macOS).
2. Rode passando sua lista ou pasta de `.zip` (aceita todas as opções do `entrega avaliar`, como `--docker` e `--testes`):

```bash
# Windows (Prompt de Comando ou PowerShell)
professor/avaliar.cmd lista.txt

# Linux / macOS
./professor/avaliar.sh lista.txt
```

3. Ao terminar, você verá o mesmo resumo com os caminhos de `relatorio_entregas/relatorio.html` e `relatorio_entregas/relatorio.csv`. *(Se precisar rodar a partir de uma cópia local do projeto, defina `ENTREGA_ORIGEM=.`.)*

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

Passo a passo completo (incluindo como hospedar a base no Kaggle, Google Drive ou GitHub): **[Guia do Aluno](docs/guia-aluno.md)**.

---

### Para o professor

```bash
# Rodar uma entrega avulsa (repositório GitHub, .zip ou pasta local)
entrega run exemplos/ai-social-media

# Avaliar uma turma inteira (GitHub, Google Drive, .zip ou pastas) e gerar relatorio.html + relatorio.csv
entrega avaliar lista.txt --timeout 300

# Rodar com isolamento em Docker (3 fases: baixar sem código do aluno -> preparar sem gravar em caches compartilhados -> rodar sem rede)
entrega avaliar lista.txt --docker --cpus 1 --memoria 2g

# Trocar a base de dados sem editar o código do aluno
entrega avaliar lista.txt --dados estudantes=bases/prova_oculta.csv
```

Sem instalar globalmente (comando medido via `uv`):

```bash
python -m uv run --no-project --python 3.11 --with-editable . --with uv python -m entrega.avaliador lista.txt --timeout 300
```

O `relatorio.csv` sai em **UTF-8 com BOM**, separador `;` e vírgula decimal nos tempos (abre direto no Excel em português; no Google Sheets, importe com separador `;`). Tanto o `relatorio.html` quanto o `relatorio.csv` anonimizam caminhos da máquina do professor (`<entrega>`, `<relatório>`, `<testes>`, `<temp>`, `~`) e origens locais (`ana`, `ana.zip`), podendo ser compartilhados com a turma.

Sem instalar Python na sua máquina? Clique em [**Abrir no Colab**](https://colab.research.google.com/github/LuKeTempestt/entrega-facil/blob/main/modelos/colab/abrir_entrega.ipynb) (notebook [`modelos/colab/abrir_entrega.ipynb`](modelos/colab/abrir_entrega.ipynb)) ou use [`.devcontainer/devcontainer.json`](.devcontainer/devcontainer.json) no VS Code / GitHub Codespaces.

- **Status oficiais no relatório:** `ok`, `erro_dependencia` (pacote faltando no `requirements.txt` já é detectado diretamente pelo núcleo), `base_inacessivel`, `entrega_inacessivel` (rótulo *código inacessível*), `timeout`, `erro_execucao`.
- **Ambiente leve e configurável:** o venv do aluno instala só o mínimo do núcleo de leitura de dados (redução de 77 para 11 pacotes em entregas CSV; preparo local com mediana de 2,7 s → 1,0 s, medido com cache aquecido). O `uv` é encontrado automaticamente mesmo instalado com `pip install --user uv` (fora do `PATH`), e o prazo de instalação pode ser ajustado com `ENTREGA_TIMEOUT_PREPARO` (ou `--timeout-preparo`, padrão `300` s).

- **Segurança no `--docker` e imagens por versão:** roda em 3 fases (`baixar`, `preparar`, `rodar`), isolando até entregas maliciosas entre alunos (5 entregas em 68 s com cache quente; 87–103 s na 1ª vez). Cada versão usa a tag `entrega-avaliador:<versão>-<hash>` (~940 MB; limpe versões antigas com `docker images entrega-avaliador` e `docker image rm entrega-avaliador:<tag>`). Veja também os riscos aceitos em **[Guia do Professor](docs/guia-professor.md)**.

Passo a passo completo (incluindo redes com interceptação HTTPS via `UV_SYSTEM_CERTS=1` / `ENTREGA_CA_EXTRA`) e solução de problemas: **[Guia do Professor](docs/guia-professor.md)**, **[FAQ](docs/faq.md)** e histórico de versões em **[CHANGELOG.md](CHANGELOG.md)**.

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
        E1["GitHub / Google Drive /\n.zip do Moodle"]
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

## Licença

Código sob a [licença MIT](LICENSE). A amostra de dados em `exemplos/ai-social-media/dados/` vem de uma base do Kaggle em domínio público (CC0).
