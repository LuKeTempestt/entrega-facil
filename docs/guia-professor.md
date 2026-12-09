# Guia do Professor — Entrega Fácil

Este guia explica como corrigir uma entrega ou uma turma inteira sem instalar bibliotecas na mão e sem caçar a base de dados do aluno.

---

## Entrega pelo Microsoft Teams

1. **Aluno:** roda `entrega empacotar` na pasta do trabalho e **anexa o arquivo `.zip` gerado** na Tarefa (*Assignment*) do Microsoft Teams.
2. **Professor:** abre a entrega do aluno no Teams, baixa o `.zip` e roda com 1 comando (ou arrasta o `.zip` para cima de `avaliar.cmd`, ou sobe no Google Colab com `ENVIAR_ARQUIVOS_ZIP`):

```bash
entrega avaliar Maria_Clara_Silva.zip
```

> **Bases no OneDrive/SharePoint da universidade:** links de contas universitárias do Microsoft 365 costumam exigir login institucional (*"Somente pessoas na sua organização"*) e falham com `base_inacessivel`. Oriente os alunos a hospedar a **base de dados** no Kaggle, Google Drive ("Qualquer pessoa com o link") ou GitHub público — ou rode com `--dados nome=minha_copia.csv`.

*(Moodle ou Google Classroom: baixe o `.zip` do aluno — ou a pasta de envios — e passe ao `entrega avaliar` do mesmo jeito.)*

---

## Comece aqui (para quem nunca abriu um terminal)

### 1. Sem instalar nada no computador (Google Colab)

[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/LuKeTempestt/entrega-facil/blob/main/modelos/colab/abrir_entrega.ipynb)

1. Clique em **Abrir no Colab** e entre com sua conta Google.
2. **Se baixou o `.zip` do aluno no Microsoft Teams:** marque `ENVIAR_ARQUIVOS_ZIP`. *(Se recebeu links do GitHub/Drive, cole em `LINK_DA_ENTREGA`.)*
3. Clique em **▶**. Na 1ª vez, o Google mostra *"Este notebook não é de autoria do Google"* — clique em **Executar assim mesmo**.
4. Se marcou `ENVIAR_ARQUIVOS_ZIP`, clique em **Escolher arquivos** e selecione o `.zip` do aluno.
5. Você verá `Instalando entrega (cerca de 1 minuto)...` e, logo abaixo, o relatório HTML com status, gráficos e logs (mais os caminhos de `relatorio.html` e `relatorio.csv`).

### 2. Pelos lançadores prontos (instalam o `uv` sozinhos e abrem o relatório)

Os lançadores instalam o `uv` automaticamente se faltar, ativam `UV_SYSTEM_CERTS=1` e abrem `relatorio.html` no navegador ao terminar.

#### No Windows (`avaliar.cmd`)

1. Baixe o arquivo puro: [**avaliar.cmd**](https://raw.githubusercontent.com/LuKeTempestt/entrega-facil/v0.1.2/professor/avaliar.cmd) (botão direito → **Salvar link como...**; também em [`professor/avaliar.cmd`](../professor/avaliar.cmd)).
2. Salve `avaliar.cmd` junto do **`.zip` baixado do Teams** (ou de uma pasta com vários `.zip`).
3. **Sem terminal:** arraste o `.zip` (ou a pasta) para cima de `avaliar.cmd` — ou dê **duplo clique**, cole o caminho e aperte Enter. A janela não fecha sozinha no fim e o `relatorio.html` abre no navegador.
4. **Pelo terminal:** abra a pasta no Explorador de Arquivos, clique na barra de endereço lá em cima, digite `cmd`, aperte Enter e rode (com **ponto e barra invertida** `.\` no início):

```bat
.\avaliar.cmd aluno.zip
```

*(Com vários arquivos numa pasta: `.\avaliar.cmd pasta_com_zips`. Na raiz do repositório clonado: `professor\avaliar.cmd aluno.zip`.)*

#### No macOS ou Linux (`avaliar.sh`)

1. Baixe o arquivo puro: [**avaliar.sh**](https://raw.githubusercontent.com/LuKeTempestt/entrega-facil/v0.1.2/professor/avaliar.sh) (botão direito → **Salvar link como...**; também em [`professor/avaliar.sh`](../professor/avaliar.sh)).
2. Abra o terminal na pasta (Mac: botão direito na pasta → **Novo Terminal na Pasta**; Linux: botão direito → **Abrir no Terminal**).
3. Na 1ª vez, dê permissão e rode:

```bash
chmod +x avaliar.sh
./avaliar.sh aluno.zip
```

4. Sem `uv`, você verá `uv não encontrado; instalando pelo instalador oficial (https://astral.sh/uv)...`; ao fim, `relatorio.html` abre no navegador (`open` no Mac, `xdg-open` no Linux). *(Aceita todas as opções de `entrega avaliar`: `--help`, `--docker`, `--testes`, `--dados`.)*

### 3. Em 1 comando direto no terminal (usando `uvx`, sem Git)

Usa o `.zip` da versão fixa **`v0.1.2`** (sem precisar de Git):

1. Se ainda não tem o `uv`, instale em 1 comando:
   - **Windows (PowerShell):** `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   - **macOS / Linux:** `curl -LsSf https://astral.sh/uv/install.sh | sh`
2. Abra o terminal na pasta onde está o `.zip` do aluno (ou uma pasta de `.zip`) e rode:

```bash
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega avaliar aluno.zip
```

3. Ao terminar, você verá:

```text
1/1 entregas ok.
Relatório: relatorio_entregas/relatorio.html
Planilha:  relatorio_entregas/relatorio.csv
```

4. Dê clique duplo em `relatorio_entregas/relatorio.html` (abre no navegador) ou em `relatorio_entregas/relatorio.csv` (abre direto no Excel em português).

*(Alternativas: passe `pasta_com_zips` ou `lista.txt` no lugar de `aluno.zip`; para a versão mais recente sem Git, troque para `.../archive/refs/heads/main.zip`; para quem já tem Git, vale `git+https://github.com/LuKeTempestt/entrega-facil`. Em redes com interceptação HTTPS/`UnknownIssuer`, rode antes `$env:UV_SYSTEM_CERTS = "1"` no PowerShell ou `export UV_SYSTEM_CERTS=1` no Linux/macOS.)*

> **Aviso de segurança (modo padrão vs `--docker`):** por padrão (sem `--docker`), cada entrega roda em um ambiente Python isolado (`venv`), mas **com as permissões da sua conta de usuário** — escolha feita para ser simples e rápida em turmas conhecidas. Para entregas de origem desconhecida ou código não confiável, use `--docker` (veja **Opção 3B** abaixo).

---

## Pré-requisitos (para rodar localmente)

- Python **3.11 ou superior** e [`uv`](https://docs.astral.sh/uv/) (por exemplo, `pip install --user uv`; o núcleo encontra o `uv` automaticamente mesmo fora do `PATH`).
- **Sem instalar no Python:** use `uvx` (passo 3 acima) ou os lançadores.
- **Instalando o pacote `entrega`:** `pip install https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip` *(ou `pip install -e .` num clone local; no desenvolvimento, `python -m uv run --no-project --python 3.11 --with-editable . --with uv python -m entrega.avaliador ...`)*.
- Opcional (recomendado para entregas desconhecidas): **Docker**. *(Zero instalação: **Colab** ou **Devcontainer/Codespaces** abaixo.)*

---

## Três jeitos de rodar as entregas

### Jeito 1 — Rodar uma entrega avulsa (`entrega run`)

Use para conferir rapidamente a entrega de um aluno (pasta local, arquivo `.zip`, link direto para `.zip` ou repositório GitHub; para links de entrega no Google Drive, use `entrega avaliar`):

```bash
# Link de repositório no GitHub
entrega run https://github.com/aluno/trabalho-dados

# Arquivo .zip de um aluno baixado do Microsoft Teams
entrega run entregas/Maria_Clara_Silva_20260142.zip

# Pasta local (por exemplo, o projeto-modelo deste repositório), com limite de 5 min
entrega run exemplos/ai-social-media --timeout 300
```

Opções disponíveis (`entrega run --help`, conferidas em `entrega/cli.py`):

- `--dados NOME=CAMINHO-OU-URL`: substitui a base declarada no `entrega.yaml` (pode repetir).
- `--timeout SEGUNDOS`: prazo máximo de execução em segundos (padrão `600`; retorna código `124` se estourar).
- `--timeout-preparo SEGUNDOS`: prazo máximo da instalação de dependências via `uv pip install` (precedência: `--timeout-preparo` > variável `ENTREGA_TIMEOUT_PREPARO` > padrão `300` s).

O que o comando faz automaticamente:

1. Baixa ou descompacta a entrega em uma área de trabalho isolada.
2. Lê `entrega.yaml` e cria um ambiente virtual leve com `uv` usando as bibliotecas de `requirements.txt` (ou `pyproject.toml`) + o núcleo enxuto de leitura de dados (apenas **11 pacotes** numa entrega CSV comum — contra 77 antes — e ~1,0 s de preparo mediano com cache aquecido, baixando extras como `openpyxl`, `pyarrow` ou `nbclient` só quando a entrega usa `.xlsx`, `.parquet` ou `.ipynb`).
3. Resolve a base declarada em `dados:` usando o cache compartilhado em `~/.cache/entrega/` (se vários alunos usarem a mesma base, ela é baixada **uma única vez**).
4. Executa o arquivo de `entrada` (`.py` ou `.ipynb`), classifica automaticamente `ModuleNotFoundError`/`ImportError` como `erro_dependencia`, imprime cada `Arquivo gerado: ...` em `saidas:` (como `resultados/`) e encerra com `Execução concluída.`.

---

### Jeito 2 — Avaliar a turma inteira em lote (`entrega avaliar`)

Quando você tem dezenas de entregas, use `entrega avaliar <lista>` (também funciona direto via `python -m entrega.avaliador <lista>`).

#### Formatos aceitos para `<lista>`

1. **Um `.zip` individual** — por exemplo, o `.zip` de um aluno baixado do Microsoft Teams.
2. **Pasta com arquivos `.zip` ou com subpastas** — uma pasta com vários `.zip` (ou uma subpasta por aluno com seu `entrega.yaml`). A extração bloqueia *zip-slip*, links simbólicos e *zip-bomb* acima de 2 GiB ou 20.000 arquivos.
3. **Arquivo `.txt`** — um link ou caminho por linha (linhas com `#` são ignoradas; aceita `Nome; link` ou tabulação).
4. **Arquivo `.csv`** — vírgula, ponto e vírgula ou tabulação, com colunas `aluno`/`nome` e `link`/`url`.

#### Comandos principais

```bash
# Um .zip baixado do Microsoft Teams
entrega avaliar Maria_Clara_Silva.zip

# Pasta com vários .zip, testes pytest, limite de 5 min e 4 execuções em paralelo
entrega avaliar pasta_com_zips/ --testes testes_professor/ --timeout 300 --paralelo 4

# Salvando em pasta específica e com título personalizado
entrega avaliar lista.txt --saida correcao_p1 --titulo "Atividade 1 - Dados"

# Sem o subcomando principal (pacote instalado ou ambiente efêmero via uv):
python -m entrega.avaliador aluno.zip --timeout 300
python -m uv run --no-project --python 3.11 --with-editable . --with uv python -m entrega.avaliador aluno.zip --timeout 300
```

#### Opções disponíveis no `entrega avaliar`

*(Conferidas em `entrega/avaliador/cli.py` e `entrega/cli.py`.)*

| Opção | Padrão | Para que serve |
|---|---|---|
| `lista` | *(obrigatório)* | Um `.zip`, pasta com `.zip`, pasta com subpastas ou arquivo `.txt`/`.csv`. |
| `--saida`, `-o` | `relatorio_entregas` | Pasta onde serão salvos `relatorio.html`, `relatorio.csv` e `figuras/`. |
| `--testes` | — | Pasta com testes `pytest` do professor rodados em cópia isolada após o código do aluno. |
| `--timeout` | `600` | Tempo máximo (em segundos) por entrega (encerra toda a árvore de processos ao estourar). |
| `--timeout-preparo` | `300` (ou `ENTREGA_TIMEOUT_PREPARO`) | Prazo da instalação de dependências (`uv pip install`, em segundos); vale no modo local, no `python -m entrega.avaliador` e também no `--docker`. |
| `--docker` | desligado | Roda cada entrega em contêiner sem rede, sem root e com limites de CPU/RAM. |
| `--cpus` | `1` | Limite de CPU por contêiner no modo `--docker`. |
| `--memoria` | `2g` | Limite de memória por contêiner no modo `--docker`. |
| `--paralelo`, `-j` | `1` | Quantidade de entregas executadas ao mesmo tempo. |
| `--dados NOME=VALOR` | — | Troca a base `NOME` por um caminho ou URL em todas as entregas (pode repetir). |
| `--titulo` | atividade do 1º `entrega.yaml` | Título exibido no topo do relatório HTML. |
| `--manter-ambientes` | desligado | Não apaga os ambientes virtuais depois de avaliar (útil para depuração). |

> **Variável `ENTREGA_TIMEOUT_PREPARO`:** o limite padrão do `uv pip install` é `300` s. Para pacotes pesados (como `torch`), aumente com `--timeout-preparo 900` ou `ENTREGA_TIMEOUT_PREPARO=900` (precedência: `--timeout-preparo` > variável > `300` s). Vale também no `--docker`: a variável vai ao contêiner só na fase de preparo e, se estourar, sai como `erro_dependencia` (ex.: `"A instalação com uv excedeu 0.001 s."`).

#### O que sai no relatório

Ao final, o comando imprime o resumo no terminal (uma entrega com falha nunca derruba o restante do lote):

```text
28/30 entregas ok.
Relatório: relatorio_entregas/relatorio.html
Planilha:  relatorio_entregas/relatorio.csv
```

- **`relatorio.html`**: arquivo único autocontido (figuras embutidas em base64, filtros por status, campo de busca, logs recolhíveis e layout legível no celular). Mostra tempo de execução, `stdout`/`stderr`, resultado dos testes `pytest` e gráficos salvos em `resultados/` ou exibidos via `plt.show()`.
- **`relatorio.csv`**: planilha em **UTF-8 com BOM**, separador **ponto e vírgula (`;`)** e **vírgula decimal** nos tempos — abre direto no **Excel em português** com acentos e números preservados. No **Google Sheets**, importe escolhendo separador `;` (**Arquivo → Importar → Separador personalizado: `;`**).
- **Privacidade — seguro para compartilhar com a turma:** antes de gravar `relatorio.html` e `relatorio.csv`, o avaliador anonimiza automaticamente os dados da máquina do professor. Origens locais viram apenas o nome da pasta ou arquivo (`ana`, `ana.zip`; URLs continuam intactas), e caminhos absolutos em mensagens, `stdout`, `stderr`, logs/falhas do `pytest`, saídas e identificadores são trocados por `<entrega>` (ou `<trabalho>`), `<relatório>`, `<testes>`, `<temp>` e `~`. Você pode publicar o relatório para a turma sem expor seu nome de usuário nem as pastas do seu computador.

#### Status oficiais do relatório e o que fazer em cada caso

| Status oficial | Rótulo no relatório | O que significa | O que o professor faz |
|---|---|---|---|
| `ok` | `ok` | Código rodou até o fim dentro do tempo limite e gerou as saídas esperadas. | Revisar gráficos/tabelas no `relatorio.html` e conferir o placar do `pytest` (se usou `--testes`). |
| `erro_dependencia` | `erro de dependência` | Faltou alguma biblioteca em `requirements.txt` (`ModuleNotFoundError`/`ImportError`, já classificado diretamente pelo núcleo em scripts e notebooks) ou houve erro/estouro de prazo ao instalar dependências. | Abrir o `stderr` no relatório para confirmar o pacote faltando; se o erro foi por instalação lenta, aumente `ENTREGA_TIMEOUT_PREPARO` (ou `--timeout-preparo`). |
| `base_inacessivel` | `base inacessível` | Nenhuma fonte em `dados:` pôde ser baixada/aberta (ex.: Drive restrito, URL 404, Kaggle sem acesso ou `sha256` divergente). | Pedir ao aluno para corrigir a permissão/link **ou** rodar imediatamente com sua cópia local usando `--dados nome=caminho.csv`. |
| `entrega_inacessivel` | `código inacessível` | Não foi possível obter o código da entrega (repositório GitHub privado/inexistente, link quebrado ou `.zip` corrompido/bloqueado). | Conferir o link na `lista.txt`/`.csv` e solicitar ao aluno um link público ou `.zip` válido. |
| `timeout` | `timeout` | O código excedeu `--timeout` e teve todos os processos encerrados automaticamente. | Conferir o `stdout` parcial no relatório: se for loop infinito ou `input()`, apontar ao aluno; se o modelo for legitimamente pesado, reexecutar com `--timeout` maior. |
| `erro_execucao` | `erro de execução` | O código do aluno lançou exceção durante a execução (ex.: `FileNotFoundError` por caminho absoluto, `KeyError`, erro de sintaxe ou lógica). | Ler o traceback no relatório. Se usou `--dados` para trocar a base, conferir antes se os nomes de coluna batem com o combinado na atividade. |

---

### Jeito 3 — Google Colab, Docker ou Devcontainer

#### Opção 3A — Google Colab (zero instalação)

Abra [`modelos/colab/abrir_entrega.ipynb`](../modelos/colab/abrir_entrega.ipynb) no [**Google Colab**](https://colab.research.google.com/github/LuKeTempestt/entrega-facil/blob/main/modelos/colab/abrir_entrega.ipynb) (passo a passo no topo deste guia). Campos do formulário na célula **`▶ Abrir e rodar a entrega`**:

- **`ENVIAR_ARQUIVOS_ZIP`**: marque para subir o `.zip` do aluno baixado do Microsoft Teams (aparece o botão **Escolher arquivos**).
- **`LINK_DA_ENTREGA`**: cole link(s) de GitHub, Drive ou `.zip` (um por linha ou separados por vírgula).
- **`PASTA_DE_TESTES`** *(opcional)*: pasta com testes `pytest` (só monte seu Google Drive se precisar ler testes de lá).
- **`TROCAR_BASE`** *(opcional)*: substitui a base no formato `nome=link_ou_caminho`.
- **`TEMPO_LIMITE_SEGUNDOS`**: limite por entrega (padrão `600`).
- **`INSTALAR_DE`**: pacote instalado pelo Colab (padrão `git+https://github.com/LuKeTempestt/entrega-facil@v0.1.2`; também aceita `.../archive/refs/tags/v0.1.2.zip` ou `.../archive/refs/heads/main.zip`).

O código do aluno roda na máquina descartável do Colab e salva `relatorio.html` e `relatorio.csv` em `/content/avaliacao/relatorio/`. *(Na 1ª execução, clique em **Executar assim mesmo** no aviso "Este notebook não é de autoria do Google".)*

#### Opção 3B — Modo `--docker` (segurança e isolamento entre alunos)

Código enviado por alunos deve ser tratado como **não confiável**. O modo `--docker` separa cada entrega em **3 fases** dentro de contêineres com usuário não-root (`uid 1000` no Windows ou seu próprio usuário no Linux/macOS), `--cap-drop ALL`, `no-new-privileges`, `--pids-limit 512`, `--cpus` (padrão `1`) e `--memoria` (padrão `2g`):

1. **`baixar` (com rede e sem código do aluno):** baixa a base de dados, o Python pedido e os pacotes prontos (wheels) para os volumes compartilhados (`entrega-cache-dados`, `entrega-python` e `entrega-wheelhouse`), sem executar código nem `setup.py` do aluno.
2. **`preparar` (com rede, sem alterar nada compartilhado):** instala as dependências do aluno em um volume `/venv` próprio da entrega (apagado ao final), com todos os caches compartilhados montados **somente leitura** e cache do `uv` descartável em `/tmp/uv-cache`.
3. **`rodar` (sem rede):** executa o código do aluno com `--network none` e caches somente leitura.

**Na prática:** uma entrega maliciosa não afeta o computador do professor nem contamina a entrega de outro aluno (validado com uma entrega "veneno" que tentava alterar os caches compartilhados — nenhum outro aluno foi afetado).

```bash
entrega avaliar lista.txt --docker --cpus 1 --memoria 2g --timeout 300
```

- **Tempo medido:** lote de 5 entregas em **68 s** com cache quente (preparo de 5,4 a 8,0 s por entrega); na **1ª vez** (cache vazio), o mesmo lote leva de **87 a 103 s**.
- **Imagem por versão e limpeza de disco:** cada versão do pacote (ou mudança de certificados/rede) gera uma imagem própria com a tag `entrega-avaliador:<versão>-<hash>` (definida em [`entrega/avaliador/docker/Dockerfile`](../entrega/avaliador/docker/Dockerfile), empacotada no wheel para funcionar até via `uvx`). Versões antigas não são apagadas sozinhas e ocupam cerca de **940 MB cada**. Para listar e remover imagens antigas:

```bash
docker images entrega-avaliador
docker image rm entrega-avaliador:<tag>
```

#### Riscos aceitos (o que vale saber antes de usar)

- **Lançadores (`professor/avaliar.cmd` e `professor/avaliar.sh`):** se o `uv` não estiver instalado, eles usam os instaladores oficiais do `uv` (`irm ... | iex` no Windows e `curl ... | sh` no Linux/macOS) **sem verificação de checksum**. Se preferir, instale o `uv` manualmente antes de rodar o lançador.
- **Tags no GitHub:** a tag `v0.1.2` fixa a versão para a turma, mas uma tag do GitHub pode ser movida pelo dono do repositório.
- **Arquiteturas ainda não testadas:** o fluxo ainda **não foi testado em `arm64` / macOS** (validado em Windows x64 e Linux Debian bookworm).

#### Opção 3C — Devcontainer / GitHub Codespaces

O repositório traz [`.devcontainer/devcontainer.json`](../.devcontainer/devcontainer.json) e [`.devcontainer/pos-criacao.sh`](../.devcontainer/pos-criacao.sh) prontos para **VS Code** (*Reabrir no contêiner*) ou **GitHub Codespaces** (mínimo de 2 CPUs e 4 GB de RAM):

1. Abra o repositório no VS Code (com a extensão Dev Containers) ou crie um Codespace no GitHub.
2. O ambiente sobe com Python 3.11 (`mcr.microsoft.com/devcontainers/python:1-3.11-bookworm`), extensões Python/Jupyter/YAML e suporte a **docker-in-docker** (permitindo rodar até `entrega avaliar --docker` lá dentro).
3. O script `.devcontainer/pos-criacao.sh` instala `uv` e o pacote `entrega` automaticamente. Ao terminar, o terminal já fica pronto para rodar `entrega avaliar lista.txt` (ou `python -m entrega.avaliador lista.txt`).

---

## Trocar a base de dados ("funciona com qualquer base")

Você pode rodar o código de um aluno (ou da turma toda) usando **outra base de dados** — por exemplo, uma base local já baixada, uma base menor para teste rápido ou uma base oculta de avaliação — **sem alterar uma única linha do código ou do `entrega.yaml` do aluno**.

O nome usado no override deve corresponder ao campo `nome:` do `entrega.yaml` (em maiúsculas para variável de ambiente). Por exemplo, para `nome: estudantes`:

### Pelo parâmetro `--dados` (mais prático)

```bash
# Uma entrega
entrega run exemplos/ai-social-media --dados estudantes=bases/estudantes_prova.csv

# Turma inteira com arquivo local
entrega avaliar lista.txt --dados estudantes=bases/estudantes_prova.csv

# Turma inteira com outra URL (GitHub, Drive ou link direto)
entrega avaliar lista.txt --dados estudantes=https://exemplo.edu.br/dados/estudantes_2026.csv

# Mais de uma base na mesma atividade: repita --dados
entrega avaliar lista.txt --dados treino=bases/treino.csv --dados teste=bases/teste_oculto.csv
```

### Pela variável de ambiente `ENTREGA_DADOS_<NOME>`

Útil em scripts de correção, CI ou notebooks. O nome vai em **MAIÚSCULAS** (trocando hífens por `_`, se houver).

**Windows (PowerShell):**

```powershell
$env:ENTREGA_DADOS_ESTUDANTES = "C:/bases/estudantes_prova.csv"
entrega avaliar lista.txt
Remove-Item Env:ENTREGA_DADOS_ESTUDANTES
```

**Linux / macOS / bash:**

```bash
ENTREGA_DADOS_ESTUDANTES=/dados/estudantes_prova.csv entrega avaliar lista.txt
```

**Ordem de prioridade:**

1. `--dados nome=valor` (prioridade máxima)
2. Variável de ambiente `ENTREGA_DADOS_<NOME>`
3. Lista `fontes:` do `entrega.yaml` do aluno (tentadas na ordem até uma funcionar)

---

## Solução de problemas

### Rede de universidade / antivírus que intercepta HTTPS (`invalid peer certificate: UnknownIssuer`)

Redes corporativas, laboratórios de universidade e alguns antivírus inspecionam tráfego HTTPS usando um certificado raiz (CA) próprio. Os downloads de dados (Kaggle, Google Drive e HTTP) já usam automaticamente os certificados confiáveis do sistema via `truststore`. Para o `uv` (que pode acusar `invalid peer certificate: UnknownIssuer` nessas redes): *(em redes sem interceptação HTTPS, nenhuma configuração extra é necessária.)*

- **No computador local (modo `uv`):** defina `UV_SYSTEM_CERTS=1` antes de rodar o comando, para que o `uv` confie nos certificados do sistema operacional:

  ```powershell
  # Windows (PowerShell)
  $env:UV_SYSTEM_CERTS = "1"
  entrega avaliar lista.txt
  ```

  ```bash
  # Linux / macOS
  UV_SYSTEM_CERTS=1 entrega avaliar lista.txt
  ```

- **No modo `--docker`:**
  - **Windows:** o próprio `entrega avaliar --docker` exporta automaticamente as CAs confiáveis do Windows para o contexto de build da imagem.
  - **Linux / macOS (ou CA manual):** defina a variável `ENTREGA_CA_EXTRA=/caminho/ca.crt` (arquivo `.crt` em formato PEM) antes de rodar `entrega avaliar --docker`.

### Outros problemas comuns

| Problema / Sintoma | Causa provável | Como resolver |
|---|---|---|
| `base_inacessivel` (Drive ou OneDrive/SharePoint) | No Google Drive o link ficou como **Restrito** (ou pasta sem `gdown`); no OneDrive/SharePoint universitário o link exige login institucional ("Somente pessoas na sua organização"). | Peça ao aluno para usar "Qualquer pessoa com o link" (ou hospedar no Kaggle/GitHub) **ou** rode imediatamente com `--dados nome=caminho.csv`. |
| `base_inacessivel` (Kaggle) | Base privada ou competição que exige aceite de regras, ou Kaggle fora do ar. | Aceite as regras na sua conta do Kaggle e configure `KAGGLE_API_TOKEN` (ou `~/.kaggle/access_token`), ou use `--dados nome=caminho.csv` com a base já baixada. |
| `base_inacessivel` (hash / `sha256`) | O arquivo baixado mudou em relação ao `sha256` declarado no `entrega.yaml`. | Verifique se a fonte foi atualizada ou rode com `--dados` apontando para a cópia validada. |
| `entrega_inacessivel` | Repositório privado no GitHub, link expirado ou `.zip` corrompido/bloqueado por segurança. | Teste o link em uma aba anônima e confirme com o aluno o envio válido. |
| `erro_dependencia` | Falta alguma biblioteca no `requirements.txt` do aluno (`ModuleNotFoundError`/`ImportError`, detectado direto pelo núcleo), versão incompatível com Python 3.11+ ou instalação estourou o prazo padrão de `300` s. | Veja o detalhe no `relatorio.html` (aba `stderr`). Se a instalação de pacotes pesados expirou por tempo, aumente `ENTREGA_TIMEOUT_PREPARO` (ou `--timeout-preparo`). |
| `timeout` | Loop infinito, treino muito demorado ou chamada a `input()` esperando teclado. | Aumente `--timeout` se o trabalho for legitimamente pesado, ou confira no `stdout` parcial onde travou. |
| `erro_execucao` | Caminho absoluto no código do aluno (`FileNotFoundError`), coluna esperada inexistente na base substituta ou bug de lógica. | Leia o traceback completo no `relatorio.html`. Se usou `--dados`, confira se a base substituta tem os mesmos nomes de coluna. |
| `Erro: ... falta a dependência 'gdown'` (sai com código `2`) | Você rodou `python -m entrega.avaliador` em um Python que enxerga a pasta do projeto, mas sem as dependências do pacote `entrega` instaladas. | Instale o pacote com `pip install -e .` ou rode com `python -m uv run --no-project --python 3.11 --with-editable . --with uv python -m entrega.avaliador lista.txt`. |
| `Não encontrei uv no PATH` | O `uv` não está instalado neste computador (o núcleo já procura no `PATH`, ao lado do Python, via `uv.find_uv_bin()` e na pasta de scripts `--user`). | Instale o `uv` (`pip install --user uv` ou instalador oficial) ou rode com `--with uv` no `uv run`. |
| Modo `--docker` falha ao iniciar | Docker Desktop / daemon parado ou falha na construção inicial da imagem. | Inicie o Docker e verifique `docker info`. Para avaliar sem Docker (em ambiente controlado), remova a flag `--docker`. |
| Colab não instala o pacote `entrega` | O endereço em `INSTALAR_DE` está incorreto ou o repositório ainda não está público no GitHub. | Confirme que `INSTALAR_DE` aponta para `git+https://github.com/LuKeTempestt/entrega-facil@v0.1.2` (ou `https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip` / fork público do curso). |
| Gráficos não aparecem no relatório | O script não salvou na pasta declarada em `saidas:` nem chamou `plt.show()`, ou sobrescreveu o backend do `matplotlib` sem checar `MPLBACKEND`. | Oriente o aluno a salvar em `resultados/` (caminho relativo) ou usar `plt.show()` no notebook. |
| Colunas coladas ao abrir `relatorio.csv` no Google Sheets | O `relatorio.csv` usa UTF-8 com BOM, separador `;` e vírgula decimal para abrir direto no Excel em português. | No Excel pt-BR, basta abrir diretamente com clique duplo. No **Google Sheets**, use **Arquivo → Importar** e selecione separador personalizado `;`. |
