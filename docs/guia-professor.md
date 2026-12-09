# Guia do Professor — Entrega Fácil

Este guia explica como corrigir uma entrega ou uma turma inteira sem instalar bibliotecas na mão e sem caçar a base de dados do aluno.

---

## Comece aqui (o jeito mais simples)

### Sem instalar nada no computador (Google Colab)

[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/LuKeTempestt/entrega-facil/blob/main/modelos/colab/abrir_entrega.ipynb)

1. Clique no botão **Abrir no Colab** acima.
2. Cole o link da entrega do aluno em `LINK_DA_ENTREGA` (vários links: um por linha).
3. Clique no botão **▶** da célula.
4. O que você deve ver na tela: primeiro a mensagem `Instalando entrega (cerca de 1 minuto)...`; depois, o relatório HTML completo com status, gráficos e logs direto na página, mais o caminho do `relatorio.html` e do `relatorio.csv`.

### Em 1 comando no seu computador (usando `uvx`, sem Git)

Não precisa de Git instalado: o comando usa o `.zip` da versão fixa **`v0.1.1`** para avaliar toda a turma com a mesma versão.

1. Salve os links das entregas em um arquivo `lista.txt` (um link por linha) — ou coloque todos os `.zip` baixados do Moodle/Classroom em uma pasta `entregas/`.
2. Abra o terminal na pasta onde está `lista.txt`.
3. Rode exatamente este comando:

```bash
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.1.zip entrega avaliar lista.txt
```

4. O que você deve ver na tela ao terminar:

```text
28/30 entregas ok.
Relatório: relatorio_entregas/relatorio.html
Planilha:  relatorio_entregas/relatorio.csv
```

5. Dê clique duplo em `relatorio_entregas/relatorio.html` para ver os gráficos no navegador, ou em `relatorio_entregas/relatorio.csv` para abrir a planilha direto no Excel em português.

*(Alternativas: para a **versão mais recente** sem Git, use `https://github.com/LuKeTempestt/entrega-facil/archive/refs/heads/main.zip`; para quem **já tem Git instalado**, também funciona `uvx --from git+https://github.com/LuKeTempestt/entrega-facil entrega avaliar lista.txt`. Se a rede da sua universidade ou antivírus bloquear downloads HTTPS com `UnknownIssuer`, rode antes `$env:UV_SYSTEM_CERTS = "1"` no Windows PowerShell ou `export UV_SYSTEM_CERTS=1` no Linux/macOS.)*

### Pelos lançadores prontos (instalam o `uv` automaticamente)

Se você não quer instalar nem o `uv` na mão, use [`professor/avaliar.cmd`](../professor/avaliar.cmd) (Windows) ou [`professor/avaliar.sh`](../professor/avaliar.sh) (Linux/macOS). Eles instalam o `uv` pelo instalador oficial se ele ainda não existir e já ativam `UV_SYSTEM_CERTS=1`:

1. Abra o terminal na pasta onde salvou o lançador e o arquivo `lista.txt`.
2. Rode exatamente:

```bash
# Windows
professor/avaliar.cmd lista.txt

# Linux / macOS
./professor/avaliar.sh lista.txt
```

3. Na primeira vez sem `uv`, você verá `uv não encontrado; instalando pelo instalador oficial (https://astral.sh/uv)...`; em seguida o avaliador roda e mostra na tela os caminhos de `relatorio_entregas/relatorio.html` e `relatorio_entregas/relatorio.csv`. *(Todas as opções do `entrega avaliar` funcionam igual: `--help`, `--docker`, `--testes`, `--dados`.)*

---

## Pré-requisitos (para rodar localmente)

Para rodar localmente no seu computador:

- Python **3.11 ou superior**.
- [`uv`](https://docs.astral.sh/uv/) instalado (por exemplo, `pip install --user uv`; o núcleo encontra o `uv` automaticamente mesmo fora do `PATH`, procurando no `PATH`, ao lado do Python, via `uv.find_uv_bin()` e na pasta de scripts de usuário).
- **Jeito mais rápido (1 comando, sem Git e sem instalar nada no seu Python):**
  `uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.1.zip entrega avaliar lista.txt`
  *(Versão mais recente sem Git: `.../archive/refs/heads/main.zip`; para quem tem Git: `uvx --from git+https://github.com/LuKeTempestt/entrega-facil entrega avaliar lista.txt`.)*
- **Ou instalando o pacote `entrega`:** `pip install https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.1.zip` (para quem tem Git: `pip install git+https://github.com/LuKeTempestt/entrega-facil`; no repositório clonado localmente: `pip install -e .` ou `python -m uv run --no-project --python 3.11 --with-editable . --with uv python -m entrega.avaliador ...`).
- Opcional (recomendado para turmas reais): **Docker** para isolar código não confiável dos alunos.

> Se preferir **não instalar nada localmente**, vá direto para a opção **3A (Google Colab)** ou **3C (Devcontainer / GitHub Codespaces)**.

---

## Três jeitos de rodar as entregas

### Jeito 1 — Rodar uma entrega avulsa (`entrega run`)

Use para conferir rapidamente a entrega de um aluno (pasta local, arquivo `.zip`, link direto para `.zip` ou repositório GitHub; para links de entrega no Google Drive, use `entrega avaliar`):

```bash
# Link de repositório no GitHub
entrega run https://github.com/aluno/trabalho-dados

# Arquivo .zip baixado do Moodle/Classroom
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

1. **Arquivo `.txt`** — um link ou caminho por linha (linhas começando com `#` são ignoradas; também aceita `Nome; link` ou tabulação):

   ```text
   # Atividade 1 - Turma A
   Maria Clara Silva; https://github.com/mariaclara/atividade-1
   João Pedro Souza; https://drive.google.com/file/d/1AbCdEfGhIjKlMnOp/view?usp=sharing
   Ana Beatriz; entregas/ana_beatriz.zip
   ```

2. **Arquivo `.csv`** — exportado de formulário, Moodle ou Classroom (detecta vírgula, ponto e vírgula ou tabulação; reconhece colunas `aluno`/`nome`/`estudante`/`matricula` e `link`/`url`/`entrega`/`repositorio`/`caminho`):

   ```csv
   aluno,link
   Maria Clara Silva,https://github.com/mariaclara/atividade-1
   João Pedro Souza,entregas/joao_pedro.zip
   ```

3. **Pasta com arquivos `.zip`** — baixe todos os envios do Moodle/Classroom em uma pasta e passe a pasta diretamente (a extração bloqueia *zip-slip*, links simbólicos e *zip-bomb* acima de 2 GiB ou 20.000 arquivos).
4. **Pasta com subpastas** — uma subpasta por aluno, cada uma contendo seu `entrega.yaml` (ou um único `.zip` / pasta de entrega).

#### Comandos principais

```bash
# Avaliação básica (gera relatorio_entregas/relatorio.html e relatorio.csv)
entrega avaliar lista.txt

# Com testes automatizados (pytest), limite de 5 min por aluno e 4 execuções em paralelo
entrega avaliar turma.csv --testes testes_professor/ --timeout 300 --paralelo 4

# Salvando em pasta específica e com título personalizado
entrega avaliar pasta_com_zips/ --saida correcao_p1 --titulo "Atividade 1 - Dados"

# Também funciona sem o subcomando principal (com o pacote instalado):
python -m entrega.avaliador lista.txt --timeout 300

# Ou em ambiente efêmero via uv (sem instalar globalmente; recomendado no desenvolvimento):
python -m uv run --no-project --python 3.11 --with-editable . --with uv python -m entrega.avaliador lista.txt --timeout 300
```

#### Opções disponíveis no `entrega avaliar`

*(Conferidas em `entrega/avaliador/cli.py` e `entrega/cli.py`.)*

| Opção | Padrão | Para que serve |
|---|---|---|
| `lista` | *(obrigatório)* | Arquivo `.txt`/`.csv` com links, pasta com `.zip`, pasta com subpastas ou um `.zip`. |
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

> **Variável `ENTREGA_TIMEOUT_PREPARO` (instalações pesadas):** o limite padrão do `uv pip install` é `300` s. Para atividades com pacotes grandes (como `torch`) ou internet lenta, aumente o limite via `--timeout-preparo 900` (em `entrega check`, `entrega run`, `entrega avaliar` ou `python -m entrega.avaliador`) ou pela variável `ENTREGA_TIMEOUT_PREPARO` (precedência: `--timeout-preparo` > `ENTREGA_TIMEOUT_PREPARO` > `300` s):
>
> ```powershell
> # Windows (PowerShell)
> $env:ENTREGA_TIMEOUT_PREPARO = "900"
> entrega avaliar lista.txt
> ```
>
> ```bash
> # Linux / macOS
> ENTREGA_TIMEOUT_PREPARO=900 entrega avaliar lista.txt
> ```
>
> Também vale no modo `--docker`: a variável é repassada ao contêiner apenas na fase de preparo (com rede) e, se o prazo estourar, a entrega sai como `erro_dependencia` (por exemplo, `"A instalação com uv excedeu 0.001 s."`).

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

Use o notebook pronto [`modelos/colab/abrir_entrega.ipynb`](../modelos/colab/abrir_entrega.ipynb) para rodar entregas direto no navegador, sem instalar Python na sua máquina:

[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/LuKeTempestt/entrega-facil/blob/main/modelos/colab/abrir_entrega.ipynb)

1. Clique no botão **Abrir no Colab** acima (ou abra [`modelos/colab/abrir_entrega.ipynb`](../modelos/colab/abrir_entrega.ipynb) direto do GitHub).
2. Preencha os campos do formulário na célula **`▶ Abrir e rodar a entrega`**:
   - **`LINK_DA_ENTREGA`**: cole o link do GitHub, Google Drive ou `.zip` (vários links: um por linha ou separados por vírgula).
   - **`PASTA_DE_TESTES`** *(opcional)*: caminho da pasta de testes `pytest` (ex.: `/content/drive/MyDrive/testes_atv2`; só monte seu Google Drive se precisar ler testes de lá).
   - **`TROCAR_BASE`** *(opcional)*: substitui a base no formato `nome=link_ou_caminho`.
   - **`TEMPO_LIMITE_SEGUNDOS`**: limite em segundos por entrega (padrão `600`).
   - **`INSTALAR_DE`**: endereço de onde o Colab instala o pacote `entrega` (padrão no notebook: `git+https://github.com/LuKeTempestt/entrega-facil@v0.1.1`, versão fixa `v0.1.1`; também aceita `https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.1.zip` ou `.../archive/refs/heads/main.zip` para a versão mais recente).
3. Clique em **▶** para executar a célula. Ela instala `uv` e `entrega` (cerca de 1 minuto na primeira vez da sessão), executa `python -m entrega.avaliador`, exibe o `relatorio.html` dentro do próprio Colab e salva `relatorio.html` e `relatorio.csv` em `/content/avaliacao/relatorio/`.

> **Segurança no Colab:** o código do aluno roda na máquina descartável do Colab. Evite montar o seu Google Drive pessoal se não precisar de testes armazenados nele.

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
- **Tags no GitHub:** a tag `v0.1.1` fixa a versão para a turma, mas uma tag do GitHub pode ser movida pelo dono do repositório.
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

Redes corporativas, laboratórios de universidade e alguns antivírus inspecionam tráfego HTTPS usando um certificado raiz (CA) próprio. Quando isso acontece, `uv` ou `pip` falha com `invalid peer certificate: UnknownIssuer`. *(Em máquinas e redes sem interceptação HTTPS, nenhuma configuração extra é necessária.)*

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
| `base_inacessivel` (Google Drive) | O aluno deixou o link como **Restrito** em vez de "Qualquer pessoa com o link", ou enviou link de pasta sem `gdown` instalado. | Peça ao aluno para abrir o compartilhamento ou rode imediatamente com `--dados nome=caminho.csv`. |
| `base_inacessivel` (Kaggle) | Base restrita que exige login/aceite de regras ou Kaggle fora do ar. | Configure `~/.kaggle/kaggle.json` na sua máquina ou use `--dados nome=caminho.csv` com a base já baixada. |
| `base_inacessivel` (hash / `sha256`) | O arquivo baixado mudou em relação ao `sha256` declarado no `entrega.yaml`. | Verifique se a fonte foi atualizada ou rode com `--dados` apontando para a cópia validada. |
| `entrega_inacessivel` | Repositório privado no GitHub, link expirado ou `.zip` corrompido/bloqueado por segurança. | Teste o link em uma aba anônima e confirme com o aluno o envio válido. |
| `erro_dependencia` | Falta alguma biblioteca no `requirements.txt` do aluno (`ModuleNotFoundError`/`ImportError`, detectado direto pelo núcleo), versão incompatível com Python 3.11+ ou instalação estourou o prazo padrão de `300` s. | Veja o detalhe no `relatorio.html` (aba `stderr`). Se a instalação de pacotes pesados expirou por tempo, aumente `ENTREGA_TIMEOUT_PREPARO` (ou `--timeout-preparo`). |
| `timeout` | Loop infinito, treino muito demorado ou chamada a `input()` esperando teclado. | Aumente `--timeout` se o trabalho for legitimamente pesado, ou confira no `stdout` parcial onde travou. |
| `erro_execucao` | Caminho absoluto no código do aluno (`FileNotFoundError`), coluna esperada inexistente na base substituta ou bug de lógica. | Leia o traceback completo no `relatorio.html`. Se usou `--dados`, confira se a base substituta tem os mesmos nomes de coluna. |
| `Erro: ... falta a dependência 'gdown'` (sai com código `2`) | Você rodou `python -m entrega.avaliador` em um Python que enxerga a pasta do projeto, mas sem as dependências do pacote `entrega` instaladas. | Instale o pacote com `pip install -e .` ou rode com `python -m uv run --no-project --python 3.11 --with-editable . --with uv python -m entrega.avaliador lista.txt`. |
| `Não encontrei uv no PATH` | O `uv` não está instalado neste computador (o núcleo já procura no `PATH`, ao lado do Python, via `uv.find_uv_bin()` e na pasta de scripts `--user`). | Instale o `uv` (`pip install --user uv` ou instalador oficial) ou rode com `--with uv` no `uv run`. |
| Modo `--docker` falha ao iniciar | Docker Desktop / daemon parado ou falha na construção inicial da imagem. | Inicie o Docker e verifique `docker info`. Para avaliar sem Docker (em ambiente controlado), remova a flag `--docker`. |
| Colab não instala o pacote `entrega` | O endereço em `INSTALAR_DE` está incorreto ou o repositório ainda não está público no GitHub. | Confirme que `INSTALAR_DE` aponta para `git+https://github.com/LuKeTempestt/entrega-facil@v0.1.1` (ou `https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.1.zip` / fork público do curso). |
| Gráficos não aparecem no relatório | O script não salvou na pasta declarada em `saidas:` nem chamou `plt.show()`, ou sobrescreveu o backend do `matplotlib` sem checar `MPLBACKEND`. | Oriente o aluno a salvar em `resultados/` (caminho relativo) ou usar `plt.show()` no notebook. |
| Colunas coladas ao abrir `relatorio.csv` no Google Sheets | O `relatorio.csv` usa UTF-8 com BOM, separador `;` e vírgula decimal para abrir direto no Excel em português. | No Excel pt-BR, basta abrir diretamente com clique duplo. No **Google Sheets**, use **Arquivo → Importar** e selecione separador personalizado `;`. |
