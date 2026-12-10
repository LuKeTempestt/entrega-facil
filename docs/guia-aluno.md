# Guia do Aluno — Entrega Fácil

Este guia explica como preparar, conferir e empacotar sua atividade de Python ou Ciência de Dados em um `.zip` que o professor consegue rodar em 1 passo, sem instalar bibliotecas na mão nem procurar sua base de dados.

> **Regra da base de dados:** o professor só consegue baixar sua base automaticamente se ela vier **dentro do `.zip`** (`caminho:`) ou em um **link aberto declarado no `entrega.yaml`**. Links privados (como Drive restrito ou OneDrive/SharePoint institucional) e bases não declaradas não têm como ser achados.

---

## Pré-requisitos

- Python **3.11 ou superior**, internet no primeiro uso e [`uv`](https://docs.astral.sh/uv/) (`pip install --user uv`; o `entrega` encontra o `uv` mesmo fora do `PATH`).
- **Como abrir o terminal na pasta da sua atividade:**
  - **Windows:** abra a pasta no Explorador de Arquivos, clique na barra de endereço lá em cima, digite `cmd` e aperte Enter.
  - **macOS / Linux:** clique com o botão direito sobre a pasta e escolha **Novo Terminal na Pasta** (Mac) ou **Abrir no Terminal** (Linux).
  - *(Em redes de universidade com proxy HTTPS/`UnknownIssuer`, rode antes `$env:UV_SYSTEM_CERTS = "1"` no PowerShell ou `export UV_SYSTEM_CERTS=1` no Linux/macOS.)*
- Instale o pacote `entrega` (não precisa de Git):

```bash
pip install https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip
```

*(Ou rode sem instalar via `uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip entrega --help`.)*

---

## Fluxo em 4 passos

### Passo 1 — Criar o manifesto (`entrega init`)

Na pasta do seu trabalho, rode `entrega init`. O comando pergunta seu nome, matrícula, atividade, versão do Python, arquivo de entrada e fontes de dados, sugere as bibliotecas em `requirements.txt` e cria `entrega.yaml`.

- **Base do Kaggle no `entrega init`:** quando pedir *"Link, caminho relativo ou kaggle:dono/base"*, digite `kaggle:` seguido do `dono/nome-da-base` que aparece na URL (ex.: `kaggle:debayank2024/ai-and-social-media-impact-student-health-and-grades`) ou cole a URL completa do dataset no Kaggle. Se a base vier em `.zip`, informe o padrão (ex.: `*.csv`); se for arquivo solto, aperte Enter.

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
    arquivo: "*.csv"             # qual arquivo abrir se a fonte vier em .zip ou pasta
    sha256: null                 # opcional: valida integridade (deixe null se combinar base completa + amostra)
saidas:
  - resultados/
```

Liste todas as bibliotecas externas em `requirements.txt` (uma por linha, ex.: `pandas>=2.0,<4.0`).

### Passo 2 — Carregar os dados sem caminhos absolutos

Nunca escreva caminhos como `C:\Users\maria\Downloads\dados.csv` ou `/home/maria/base.csv`. Use a API do pacote `entrega`:

```python
from pathlib import Path
from entrega import dados

# Devolve um DataFrame do pandas (detecta .csv, .tsv, .xlsx, .json, .parquet ou .zip)
df = dados.carregar("estudantes")

# Precisa do arquivo bruto (imagem, áudio, SQLite, texto)? Use dados.caminho:
caminho_arquivo = dados.caminho("estudantes")

# Salve gráficos e tabelas sempre em caminho relativo
pasta_saida = Path("resultados")
pasta_saida.mkdir(parents=True, exist_ok=True)
df.describe().to_csv(pasta_saida / "resumo.csv")
```

O nome `"estudantes"` deve bater exatamente com `nome:` no `entrega.yaml`. Em scripts `.py` com `matplotlib`, adicione `import matplotlib; matplotlib.use("Agg")` antes de importar `matplotlib.pyplot`. Veja um exemplo completo em [`exemplos/ai-social-media/`](../exemplos/ai-social-media/).

#### Se você usa Jupyter Notebook ou Google Colab

1. Instale o `entrega` no ambiente local (`pip install ...`) para rodar células durante o desenvolvimento.
2. Coloque `entrada: analise.ipynb` no `entrega.yaml`.
3. **Antes de entregar, limpe comandos de Colab:** não deixe `!pip install` / `%pip install` (coloque as bibliotecas em `requirements.txt`) nem `google.colab.drive.mount(...)` / caminhos `/content/drive/...`.
4. O executor roda o notebook da primeira à última célula e coleta gráficos salvos em `resultados/` ou exibidos via `plt.show()`.

### Passo 3 — Conferir antes de enviar (`entrega check` e `entrega run .`)

```bash
entrega check
entrega run .
```

- `entrega check` valida `entrega.yaml`, avisa sobre caminhos absolutos ou `!pip`/`google.colab`, testa **todas** as fontes em `fontes:` (emite `Aviso:` para cada fonte indisponível e só falha com código `1` se **nenhuma** funcionar) e checa `import`s faltando em `requirements.txt`.
- `entrega run .` simula a execução completa em um `venv` novo (opções: `--dados nome=caminho.csv`, `--timeout 300`, `--timeout-preparo 600`). Em notebooks, gera `<nome>.executado.ipynb` (ignorado automaticamente ao empacotar).

### Passo 4 — Empacotar e anexar no Microsoft Teams (`entrega empacotar`)

Gere o `.zip` e **anexe esse arquivo na Tarefa do Microsoft Teams** *(Moodle ou Google Classroom: anexe o mesmo `.zip`)*:

```bash
entrega empacotar
# ou escolhendo o nome do arquivo:
entrega empacotar --saida Maria_Clara_Silva_20260142.zip
```

O comando cria o `.zip` limpo na pasta pai, excluindo automaticamente `.venv`, `.git`, `venv`, `__pycache__`, `node_modules`, `kaggle.json`, `*.executado.ipynb` e os arquivos gerados em `saidas:` (como `resultados/`).

> **Use sempre `entrega init` + `entrega empacotar`:** é o caminho certo para garantir que o `entrega.yaml` (com suas fontes de dados, versão do Python e arquivo de entrada) vá no `.zip` — compactar a pasta na mão sem `entrega.yaml` não baixa bases externas nem roda projetos com mais de um `.py`/`.ipynb`.

---

## Onde hospedar a base de dados

Você não precisa (e para bases grandes, não deve) colocar o arquivo de dados dentro do `.zip`. Declare a fonte em `entrega.yaml` — ou combine mais de uma fonte na mesma base (o `entrega` tenta na ordem e para na primeira que funcionar).

| Plataforma | Como declarar em `entrega.yaml` | O que conferir antes de entregar |
|---|---|---|
| **Kaggle (dataset)** | `kaggle: dono/dataset` ou `url: https://www.kaggle.com/datasets/dono/dataset` | Bases públicas baixam sem login; bases privadas exigem `KAGGLE_API_TOKEN` ou `~/.kaggle/access_token`. |
| **Kaggle (competição)** | `url: https://www.kaggle.com/competitions/<slug>` | Exige aceitar as regras no Kaggle e configurar `KAGGLE_API_TOKEN` ou `~/.kaggle/access_token`. |
| **Google Drive** | `url: https://drive.google.com/file/d/<ID>/view?usp=sharing` (ou `/drive/folders/<ID>` com `arquivo:`) | Compartilhar como **"Qualquer pessoa com o link"** (Leitor). **Teste em aba anônima!** |
| **Google Sheets** | `url: https://docs.google.com/spreadsheets/d/<ID>/edit?usp=sharing` (com ou sem `#gid=...`) | Compartilhar como **"Qualquer pessoa com o link"** (Leitor); exportado para CSV automaticamente preservando a aba `gid`. |
| **GitHub** | `url: https://github.com/<u/r>/blob/main/dados/x.csv` ou `raw.githubusercontent.com/...` | Repositório **público** (até 25 MB pelo navegador ou 100 MB via `git push`); `/blob/` e LFS são resolvidos automaticamente. |
| **Hugging Face** | `url: https://huggingface.co/datasets/<dono>/<repo>/blob/main/arquivo.csv` (ou `/resolve/main/...`) | Dataset **público**; `/blob/` vira `/resolve/` automaticamente. |
| **Dropbox** | `url: https://www.dropbox.com/scl/fi/<id>/dados.csv?rlkey=<chave>&dl=0` | Link público; `dl=0` vira `dl=1` automaticamente preservando `rlkey`. |
| **Zenodo** | `url: https://zenodo.org/records/<ID>/files/<arquivo>?download=1` | **Não cole** a página `/records/<ID>`; copie o link de download do arquivo na seção **Files**. |
| **OneDrive / SharePoint** | URL direta em `onedrive.live.com` ou `*.sharepoint.com` com acesso público | **Contas universitárias costumam exigir login** (*"Somente pessoas na sua organização"*) e falham com `base_inacessivel`; links curtos `1drv.ms` também não funcionam. Prefira Kaggle, Drive ou GitHub público. |
| **Arquivo local** | `caminho: dados/amostra.csv` | Só para arquivos pequenos ou amostra de reserva; sempre caminho relativo à raiz da entrega. |
| **Teams / Moodle / Classroom** | *(não suportado como fonte de dados)* | Links internos exigem login e devolvem HTML; use uma das opções públicas acima. |

*(Qualquer outra URL HTTP/HTTPS pública que devolva o arquivo diretamente também funciona em `url:`.)*

---

## Checklist rápido antes de enviar

- [ ] `entrega.yaml` está na raiz com nome, matrícula, `entrada`, `dependencias` e fontes da base.
- [ ] Todo carregamento usa `dados.carregar("...")` ou `dados.caminho("...")`, sem caminhos absolutos (`C:\Users\...`, `/home/...`, `/content/...`).
- [ ] Todas as bibliotecas importadas estão em `requirements.txt` (sem `!pip install` no notebook).
- [ ] Se a base estiver no Drive/Sheets/GitHub, o link abre em **aba anônima** sem pedir login.
- [ ] `entrega check` passou sem erros e `entrega run .` gerou os arquivos esperados em `resultados/`.
- [ ] O `.zip` foi gerado com `entrega empacotar` e anexado na Tarefa do Microsoft Teams.
