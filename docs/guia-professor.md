# Guia do Professor — Entrega Fácil

Este guia explica como rodar e avaliar o `.zip` entregue por um aluno — sem instalar bibliotecas na mão nem procurar a base de dados — e repetir o mesmo fluxo para o próximo aluno.

---

## Fluxo no Microsoft Teams

1. **Aluno:** roda `entrega empacotar` na pasta do trabalho e **anexa o `.zip` gerado** na Tarefa (*Assignment*) do Microsoft Teams.
2. **Professor:** baixa o `.zip` daquele aluno no Teams, avalia com 1 passo abaixo e repete para o próximo aluno. Cada execução grava em sua própria pasta (`relatorio_<nome>/`), sem apagar o aluno anterior.

*(Moodle ou Google Classroom: baixe o `.zip` do aluno e passe ao `entrega avaliar` do mesmo jeito.)*

> **Limite da base de dados:** o avaliador encontra a base automaticamente apenas se ela vier **dentro do `.zip`** ou em um **link aberto declarado no `entrega.yaml`** (Kaggle, Drive com *"Qualquer pessoa com o link"*, GitHub público, Sheets, Hugging Face, Dropbox, Zenodo ou URL direta). Se o link de uma base declarada for privado (como OneDrive/SharePoint universitário), troque com `--dados nome=minha_copia.csv`; base não declarada não tem como ser achada nem substituída. O primeiro uso precisa de internet (para baixar o `uv`, a ferramenta, dependências e bases online).

---

## Como avaliar 1 entrega (3 formas)

### 1. Google Colab (sem instalar nada no computador)

[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/LuKeTempestt/entrega-facil/blob/main/modelos/colab/abrir_entrega.ipynb)

1. Clique em **Abrir no Colab** e entre na sua conta Google.
2. Para o `.zip` do aluno, **marque `ENVIAR_ARQUIVOS_ZIP` e deixe o link vazio** *(ou cole 1 link em `LINK_DA_ENTREGA` com a caixa desmarcada)* e clique em **▶**.
3. Na 1ª vez, o Google mostra *"Este notebook não é de autoria do Google"* — clique em **Executar assim mesmo**.
4. O relatório HTML (status, saída, gráficos e testes) aparece na própria página. O código roda na máquina descartável do Colab; não monte seu Google Drive se não precisar ler testes dele. *(Campos opcionais no formulário: `TROCAR_BASE`, `PASTA_DE_TESTES`, `TEMPO_LIMITE_SEGUNDOS` e `INSTALAR_DE`. Se alterar `INSTALAR_DE` para trocar de versão, reinicie a sessão em **Ambiente de execução → Reiniciar sessão**, pois o notebook reaproveita a instalação já carregada.)*

### 2. Pelos lançadores prontos (instalam o `uv` sozinhos)

Os lançadores instalam o `uv` automaticamente se faltar e ativam `UV_SYSTEM_CERTS=1`.

- **Windows (`avaliar.cmd`):**
  1. Baixe o arquivo puro: [**avaliar.cmd**](https://raw.githubusercontent.com/LuKeTempestt/entrega-facil/v0.2.0/professor/avaliar.cmd) (botão direito → **Salvar link como...**; também em [`professor/avaliar.cmd`](../professor/avaliar.cmd)).
  2. **Sem terminal:** arraste o `.zip` do aluno para cima de `avaliar.cmd` — ou dê **duplo clique**, cole o caminho e aperte Enter. A janela não fecha sozinha e o `relatorio.html` abre no navegador.
  3. **Pelo terminal:** abra a pasta no Explorador, clique na barra de endereço, digite `cmd`, aperte Enter e rode (com ponto e barra invertida `.\` no início):

```bat
.\avaliar.cmd aluno.zip
```

- **macOS / Linux (`avaliar.sh`):**
  1. Baixe [**avaliar.sh**](https://raw.githubusercontent.com/LuKeTempestt/entrega-facil/v0.2.0/professor/avaliar.sh) (também em [`professor/avaliar.sh`](../professor/avaliar.sh)).
  2. Abra o terminal na pasta (Mac: botão direito → *Novo Terminal na Pasta*; Linux: *Abrir no Terminal*) e rode:

```bash
chmod +x avaliar.sh
./avaliar.sh aluno.zip
```

### 3. Em 1 comando direto no terminal (`uvx`, sem Git)

1. Se ainda não tem o `uv`, instale em 1 comando:
   - **Windows (PowerShell):** `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   - **macOS / Linux:** `curl -LsSf https://astral.sh/uv/install.sh | sh`
2. Abra o terminal na pasta onde baixou o `.zip` do aluno e rode:

```bash
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip entrega avaliar aluno.zip
```

3. O que você deve ver na tela (o `relatorio.html` abre automaticamente no navegador):

```text
Avaliando aluno.zip (venv uv)
aluno: ok (10,6 s)
Relatório: .../relatorio_aluno/relatorio.html
```

*(Alternativas: para a versão mais recente sem Git, troque a URL por `.../archive/refs/heads/main.zip`; com Git instalado, vale `git+https://github.com/LuKeTempestt/entrega-facil`; com o pacote instalado via `pip install`, rode direto `entrega avaliar aluno.zip` ou `python -m entrega.avaliador aluno.zip`. Requer Python 3.11+.)*

> **Aviso de segurança:** sem `--docker`, o código do aluno roda em um ambiente Python isolado (`venv`), mas **com as permissões da sua conta**. Para entrega de origem desconhecida ou código não confiável, adicione `--docker`.

---

## O comando `entrega avaliar` e suas opções

`entrega avaliar` aceita **uma única entrega** por execução: um **`.zip`**, uma **pasta de um aluno** (mesmo sem `entrega.yaml`, sempre tratada como 1 entrega) ou um **link** (GitHub, Google Drive ou `.zip` na web). Se o arquivo ou a pasta não existir, sai com erro no terminal e código `2`, sem gerar relatório.

| Opção | Padrão | Para que serve |
|---|---|---|
| `ENTREGA` | *(obrigatório)* | Um `.zip`, uma pasta de um aluno ou um link (GitHub, Drive ou `.zip`). |
| `--saida`, `-o` | `relatorio_<nome>/` | Pasta do relatório (se já existir, cria `_2`, `_3`… para nunca apagar outro aluno). |
| `--nao-abrir` | desligado | Não abre o `relatorio.html` no navegador ao terminar (também via `ENTREGA_NAO_ABRIR=1`). |
| `--dados NOME=VALOR` | — | Troca a base `NOME` por um caminho local ou URL (pode repetir). |
| `--timeout` | `600` | Tempo máximo de execução em segundos (encerra toda a árvore de processos). |
| `--timeout-preparo` | `300` (ou `ENTREGA_TIMEOUT_PREPARO`) | Prazo da instalação de dependências (`uv pip install`); vale também no `--docker`. |
| `--docker` | desligado | Roda a entrega em contêiner sem rede, sem root e com limites de CPU/RAM. |
| `--cpus` / `--memoria` | `1` / `2g` | Limites de CPU e RAM no modo `--docker`. |
| `--testes` | — | *(Avançado)* Pasta com testes `pytest` (`test_*.py`) rodados após o código do aluno. |

- **Cache compartilhado entre execuções:** bases baixadas ficam salvas em `~/.cache/entrega/`. Quando você repetir o comando para o próximo aluno que usa a mesma base do Kaggle ou Drive, ela é reutilizada sem baixar de novo.

---

## O relatório HTML e os status

Cada avaliação gera `relatorio_<nome>/relatorio.html` (arquivo único autocontido, aberto direto no navegador com o detalhe da entrega já expandido, gráficos embutidos e logs). Os caminhos do computador do professor são anonimizados automaticamente (`<entrega>`, `<relatório>`, `<testes>`, `<temp>` e `~`), permitindo devolver a página ao aluno sem vazar dados da sua máquina.

| Status | Rótulo | Significado e o que fazer |
|---|---|---|
| `ok` | `ok` | Rodou até o fim dentro do prazo. Confira os gráficos, saídas e o placar do `pytest` (se usou `--testes`). |
| `erro_dependencia` | `erro de dependência` | Falta biblioteca em `requirements.txt` (`ModuleNotFoundError`/`ImportError`) ou instalação falhou/excedeu `--timeout-preparo`. Veja o `stderr` no relatório. |
| `base_inacessivel` | `base inacessível` | Nenhuma fonte em `dados:` abriu (Drive restrito, OneDrive institucional, 404, Kaggle restrito ou `sha256` diferente). Peça ao aluno para corrigir ou rode com `--dados nome=copia.csv`. |
| `entrega_inacessivel` | `código inacessível` | Não foi possível abrir a entrega (link quebrado, `.zip` corrompido/bloqueado ou `.zip` sem `entrega.yaml` fora da regra abaixo). Leia o diagnóstico (`Motivo:`) e peça reenvio. |
| `timeout` | `timeout` | Estourou `--timeout` (loop infinito, `input()` ou cálculo longo). Confira a saída parcial ou aumente `--timeout`. |
| `erro_execucao` | `erro de execução` | Exceção no código do aluno (`FileNotFoundError` por caminho absoluto, `KeyError`, erro de sintaxe/lógica). Leia o traceback no relatório. |

### Se o aluno mandar um `.zip` sem `entrega.yaml`

- **Quando roda sozinho:** se houver **exatamente 1 `.py` ou `.ipynb`** na raiz (pasta-mãe única é aberta; ocultos, `__MACOSX` e `__pycache__` são ignorados), **sem** `pyproject.toml`/`environment.yml`, **sem** importar o pacote `entrega` e dentro dos limites de leitura (2 MB por `.py`, 20 MB por `.ipynb`), o avaliador executa com Python `3.11`, instala `requirements.txt` se existir e usa os dados que vieram no `.zip` (no modo `uv` e no `--docker`).
- **Marca no relatório:** o HTML exibe `sem entrega.yaml: entrada <arquivo>, Python 3.11, requirements.txt` (ou `sem requirements.txt`).
- **Quando pede reenvio:** se alguma condição falhar, sai como `entrega_inacessivel` com `"Entrega sem entrega.yaml: o aluno não usou entrega empacotar. Peça que rode entrega init e envie de novo. Motivo: ..."`.

---

## Trocar a base de dados (`--dados` ou `ENTREGA_DADOS_<NOME>`)

Você pode rodar o código do aluno com outra base (ex.: cópia local já baixada ou base oculta de avaliação) sem editar o código dele. O nome deve bater com `nome:` no `entrega.yaml`:

```bash
# Arquivo local ou URL (repita --dados se houver mais de uma base)
entrega avaliar aluno.zip --dados estudantes=bases/estudantes_prova.csv
entrega avaliar aluno.zip --dados estudantes=https://exemplo.edu.br/dados/estudantes.csv
```

Também funciona pela variável de ambiente `ENTREGA_DADOS_<NOME>` em maiúsculas (`$env:ENTREGA_DADOS_ESTUDANTES = "C:/bases/prova.csv"` no PowerShell; `ENTREGA_DADOS_ESTUDANTES=/dados/prova.csv` no Linux/macOS). Prioridade: `--dados` > `ENTREGA_DADOS_<NOME>` > `fontes:` do `entrega.yaml`.

---

## Isolamento com `--docker` e riscos aceitos

Para entregas de origem desconhecida, adicione `--docker` (`entrega avaliar aluno.zip --docker --cpus 1 --memoria 2g`). O contêiner roda sem root (`--cap-drop ALL`, `no-new-privileges`, `--pids-limit 512`) em **3 fases**: `baixar` (com rede, sem código do aluno, grava caches compartilhados), `preparar` (instala dependências em `/venv` descartável com caches só leitura) e `rodar` (`--network none`). Cada versão gera uma imagem `entrega-avaliador:<versão>-<hash>` (~940 MB); limpe versões antigas com `docker images entrega-avaliador` e `docker image rm entrega-avaliador:<tag>`.

**Riscos aceitos:** (1) os lançadores usam os instaladores oficiais do `uv` (`irm|iex` / `curl|sh`) sem checksum — instale o `uv` manualmente antes se preferir; (2) tags no GitHub podem ser movidas pelo dono do repositório; (3) o fluxo ainda não foi testado em `arm64`/macOS (validado em Windows x64 e Linux Debian).

---

## Solução de problemas

- **Rede de universidade / antivírus que intercepta HTTPS (`UnknownIssuer`):** downloads de dados já usam os certificados do sistema via `truststore`. Para o `uv`, defina `UV_SYSTEM_CERTS=1` (os lançadores já ativam isso). No `--docker`, o Windows exporta as CAs automaticamente; no Linux/macOS, defina `ENTREGA_CA_EXTRA=/caminho/ca.crt`.
- **`base_inacessivel` no Drive ou OneDrive/SharePoint:** Drive precisa estar como *"Qualquer pessoa com o link"*; OneDrive/SharePoint universitário exige login institucional. Peça link aberto (Kaggle/Drive/GitHub) ou rode com `--dados nome=copia.csv`.
- **`base_inacessivel` no Kaggle (base privada/competição):** aceite as regras no site e configure `KAGGLE_API_TOKEN` (ou `~/.kaggle/access_token`), ou use `--dados`.
- **`erro_dependencia` por instalação lenta (ex.: `torch`):** aumente com `--timeout-preparo 900` ou `ENTREGA_TIMEOUT_PREPARO=900`.
- **`Não encontrei uv no PATH`:** instale com `pip install --user uv` ou o instalador oficial (o núcleo procura `uv` mesmo fora do `PATH`).
- **Gráficos não aparecem no HTML:** oriente o aluno a salvar em `resultados/` (caminho relativo) ou chamar `plt.show()`.
