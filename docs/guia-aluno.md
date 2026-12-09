# Guia do Aluno — Entrega Fácil

Este guia explica como preparar, conferir e entregar sua atividade de programação ou análise de dados usando o `entrega-facil`. O objetivo é simples: você escreve seu código sem caminhos fixos do seu computador, declara onde a base de dados está hospedada e o professor consegue rodar tudo com um comando.

---

## Pré-requisitos

- Python **3.11 ou superior** instalado.
- [`uv`](https://docs.astral.sh/uv/) instalado (por exemplo, `pip install --user uv`; o `entrega` encontra o `uv` automaticamente mesmo quando ele não está no `PATH`).
- Pacote `entrega` instalado no seu ambiente (não precisa de Git):

```bash
pip install https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip
```

*(Ou rode sem instalar nada usando `uvx`: `uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega --help`. Para a versão mais recente sem Git, troque para `.../archive/refs/heads/main.zip`; para quem tem Git, vale `git+https://github.com/LuKeTempestt/entrega-facil`; se você clonou o repositório localmente, use `pip install -e .`.)*

---

## Fluxo em 4 passos

```text
1. entrega init       -> cria entrega.yaml e estrutura inicial
2. Escrever o código  -> carrega a base com dados.carregar("nome")
3. entrega check      -> confere manifesto, dependências, base e caminhos absolutos
4. entrega empacotar  -> gera o .zip pronto para enviar (ou suba no GitHub)
```

### Passo 1 — Criar o manifesto (`entrega init`)

Dentro da pasta do seu trabalho, rode (ou passe o caminho da pasta com `entrega init minha-pasta`):

```bash
entrega init
```

O comando faz perguntas rápidas (seu nome, matrícula, atividade, versão do Python, arquivo de entrada e fontes de dados), sugere automaticamente as bibliotecas em `requirements.txt` a partir dos seus `import`s e cria `entrega.yaml` na raiz da pasta.

Exemplo de interação e saída real:

```text
Nome do aluno: Maria Clara Silva
Matrícula: 20260142
Atividade: Impacto de IA e redes sociais no sono, saúde mental e notas
Versão do Python [3.11]: 3.11
Arquivo de entrada [analise.py]: analise.py
Adicionar uma base de dados? [y/N]: y
Nome da base: estudantes
Link, caminho relativo ou kaggle:dono/base: kaggle:debayank2024/ai-and-social-media-impact-student-health-and-grades
Adicionar outra fonte para a mesma base? [y/N]: n
Glob para selecionar arquivo em ZIP ou pasta: *.csv
Adicionar uma base de dados? [y/N]: n
Dependências sugeridas em requirements.txt: matplotlib, pandas.
Manifesto criado em .../entrega.yaml.
```

Você também pode editar o `entrega.yaml` direto no editor. Ele segue este formato:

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
    sha256: null                 # opcional: valida a integridade do arquivo
saidas:
  - resultados/
```

Liste todas as bibliotecas externas que seu código importa em `requirements.txt` (uma por linha):

```text
pandas>=2.0,<4.0
matplotlib>=3.8,<4.0
```

---

### Passo 2 — Carregar os dados sem caminhos absolutos

Nunca escreva caminhos como `C:\Users\maria\Downloads\dados.csv` ou `/home/maria/base.csv`. Eles só existem no seu computador e quebram quando o professor executa sua entrega.

Em vez disso, use a API do pacote `entrega`:

```python
from pathlib import Path
from entrega import dados

# Carrega direto como DataFrame do pandas (detecta CSV, TSV, XLSX, JSON, Parquet ou ZIP)
df = dados.carregar("estudantes")

# Precisa do caminho do arquivo (por exemplo, para ler com outra biblioteca)?
caminho_arquivo = dados.caminho("estudantes")

# Salve gráficos e tabelas sempre em caminho relativo
pasta_saida = Path("resultados")
pasta_saida.mkdir(parents=True, exist_ok=True)
df.describe().to_csv(pasta_saida / "resumo.csv")
```

O nome `"estudantes"` deve bater exatamente com o campo `nome:` no seu `entrega.yaml`.

> **Dica para scripts com gráficos (`matplotlib`):** adicione `import matplotlib; matplotlib.use("Agg")` no início de arquivos `.py` antes de importar `matplotlib.pyplot`. Assim os gráficos são salvos mesmo em servidores sem tela (Docker, Linux ou CI). Em notebooks `.ipynb`, você pode usar `plt.show()` normalmente e também salvar com `fig.savefig("resultados/grafico.png")`.

Veja uma entrega completa funcionando em [`exemplos/ai-social-media/`](../exemplos/ai-social-media/).

---

### Usando com Jupyter Notebook ou Google Colab

Se você desenvolve sua atividade no **Jupyter Notebook** local ou no **Google Colab**:

1. **Para rodar células durante o desenvolvimento:** instale o pacote `entrega` no seu ambiente local (`pip install https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip`) para evitar `ModuleNotFoundError: No module named 'entrega'` ao executar células direto no Jupyter.
2. **No `entrega.yaml`:** coloque `entrada: analise.ipynb` (o nome do seu notebook).
3. **Limpe comandos específicos do Colab antes de entregar:**
   - **Não deixe `!pip install ...` nem `%pip install ...`** nas células do notebook entregue — declare todas as bibliotecas em `requirements.txt`.
   - **Não use `from google.colab import drive; drive.mount(...)`** nem caminhos `/content/drive/...` — carregue a base com `dados.carregar("...")` e salve gráficos em `Path("resultados")`.
4. **Conferência final:** rode `entrega check` e `entrega run .` antes de enviar. O `entrega run` executa o notebook da primeira à última célula e salva a cópia executada em `<nome>.executado.ipynb` (que é ignorada automaticamente pelo `entrega empacotar`).

---

### Passo 3 — Conferir antes de enviar (`entrega check`)

Antes de enviar, rode a verificação automática na raiz da sua pasta (ou `entrega check minha-pasta`; aceita também `--timeout-preparo SEGUNDOS` se a instalação das bibliotecas for lenta):

```bash
entrega check
```

O `entrega check` valida sem executar seu código:

1. Se `entrega.yaml` está bem formatado e se o arquivo de `entrada` (`analise.py` ou `analise.ipynb`) existe.
2. Se o seu código contém caminhos absolutos (como `C:/Users/...`, `/Users/...`, `/home/...` ou `/content/...`) — reportados como `Aviso:`.
3. Testa **todas** as fontes listadas em `fontes:` para cada base em `dados:` (revalidando as remotas quando há rede): emite `Aviso:` para cada fonte que falhar e só retorna `Erro:` (código de saída `1`) se **nenhuma** fonte da base funcionar. *(Já o `entrega run` para na primeira fonte que funciona.)*
4. Cria um ambiente novo e leve com `uv` (recebendo só o núcleo de leitura de dados + suas `dependencias`, 11 pacotes em uma entrega CSV típica) e testa se algum `import` externo do seu código ficou de fora — reportado como `Aviso:`.

Saída real quando todas as fontes estão acessíveis e não há pendências:

```text
Verificação concluída.
```

Se alguma fonte secundária falhar (por exemplo, um espelho no GitHub com URL errada ou ainda não publicada), o `entrega check` emite um `Aviso:` no `stderr` e ainda aprova com código `0` se outra fonte funcionar (saída real medida):

```text
Aviso: Base 'estudantes', fonte indisponível: raw.githubusercontent.com: Servidor respondeu com HTTP 404.
Verificação concluída.
```

*(Erros também vão para o `stderr` como `Erro: ...`; se nenhuma fonte de uma base funcionar, o comando sai com código `1`.)*

Para testar a execução completa exatamente como o professor vai rodar (criando um venv novo com `uv`, baixando a base e executando o código):

```bash
entrega run .
```

*(Opções úteis: `--dados estudantes=dados/amostra_estudantes.csv` para testar com outra base, `--timeout 300` para alterar o limite de execução de 600 s e `--timeout-preparo 600` para alterar o limite de instalação de 300 s. Se faltar alguma biblioteca em `requirements.txt`, o próprio núcleo já acusa `erro_dependencia`.)*

Saída real ao final da execução:

```text
Arquivo gerado: .../resultados/burnout_sono_saude_notas.png
Arquivo gerado: .../resultados/correlacoes.csv
Arquivo gerado: .../resultados/correlacoes_ia_redes_saude.png
Arquivo gerado: .../resultados/redes_ia_vs_notas_sono.png
Arquivo gerado: .../resultados/resumo.txt
Arquivo gerado: .../resultados/resumo_burnout.csv
Execução concluída.
```

*(Quando `entrada` é um notebook `.ipynb`, o `entrega run` também gera `<nome>.executado.ipynb` com as células já rodadas.)*

---

### Passo 4 — Empacotar e enviar (`entrega empacotar`)

Gere o arquivo `.zip` da sua atividade e **anexe esse `.zip` na Tarefa do Microsoft Teams** *(Moodle ou Google Classroom: anexe o mesmo `.zip`)*:

```bash
entrega empacotar
# ou escolhendo o nome/caminho do arquivo:
entrega empacotar --saida Maria_Clara_Silva_20260142.zip
```

Por padrão, o `.zip` é criado na pasta pai com o nome da pasta da entrega (ex.: `ai-social-media.zip`). Saída real:

```text
ZIP criado em .../ai-social-media.zip.
```

O comando exclui automaticamente pastas e arquivos desnecessários ou sensíveis (arquivos/pastas ocultos como `.venv` e `.git`, `venv`, `env`, `__pycache__`, `node_modules`, `kaggle.json` e os arquivos já gerados dentro de `saidas:`, como `resultados/`).

---

## Onde hospedar a base de dados

Você não precisa (e para bases grandes, não deve) enviar o arquivo de dados dentro do `.zip` ou do Git. Declare a fonte em `entrega.yaml` escolhendo qualquer uma das opções abaixo — ou combine mais de uma como reserva (fallback).

### 1. Kaggle (recomendado para bases públicas do Kaggle)

Use o identificador `autor/nome-do-dataset` que aparece na URL do Kaggle.

Por exemplo, para `https://www.kaggle.com/datasets/debayank2024/ai-and-social-media-impact-student-health-and-grades`:

```yaml
dados:
  - nome: estudantes
    fontes:
      - kaggle: debayank2024/ai-and-social-media-impact-student-health-and-grades
    arquivo: "*.csv"
```

- **Por que usar:** o arquivo fica sempre atualizado na origem e o `entrega` descompacta o `.zip` automaticamente usando o padrão em `arquivo:`.
- **Competições do Kaggle:** também funcionam usando a URL completa da competição (`https://www.kaggle.com/competitions/<nome-da-competicao>`) em `url:` ou `kaggle:`.
- **Atenção:** competições ou bases privadas do Kaggle exigem aceitar as regras/termos no site e configurar o token `KAGGLE_API_TOKEN` (ou salvar em `~/.kaggle/access_token`). Se usar uma base restrita, adicione uma segunda fonte (Google Drive ou GitHub) como reserva.

### 2. Google Drive

Ideal para bases próprias, planilhas da disciplina ou arquivos maiores que 25 MB.

1. Faça upload do arquivo (`.csv`, `.xlsx`, `.parquet`, `.zip` etc.) para o Google Drive.
2. Clique com o botão direito no arquivo e escolha **Compartilhar**.
3. Em **Acesso geral**, troque de *Restrito* para **Qualquer pessoa com o link** (papel **Leitor**).
4. Clique em **Copiar link** e cole no `entrega.yaml`:

```yaml
dados:
  - nome: estudantes
    fontes:
      - url: https://drive.google.com/file/d/SEU_ID_DO_ARQUIVO/view?usp=sharing
    arquivo: "*.csv"
```

> **Erro mais comum:** esquecer o arquivo como **Restrito**. Se o professor não tiver permissão de leitura sem login, o download falha com `base_inacessivel`. Sempre teste o link em uma **aba anônima** do navegador antes de entregar!

### 3. GitHub (arquivos pequenos e médios)

Ideal para bases até **25 MB** (upload direto pelo navegador) ou até **100 MB** (via `git push`, limite do GitHub sem LFS).

1. Suba o arquivo em um repositório **público** do GitHub.
2. Abra o arquivo no GitHub e copie a URL da página (`blob/main/...`) ou clique em **Raw** para copiar a URL direta (`raw.githubusercontent.com/...`).

```yaml
# Exemplo genérico (modelo) — troque seu-usuario/seu-repo pelo seu repositório público:
dados:
  - nome: estudantes
    fontes:
      - url: https://raw.githubusercontent.com/seu-usuario/seu-repo/main/dados/estudantes.csv
```

*(Modelo ilustrativo: substitua `seu-usuario/seu-repo` pelo endereço do seu repositório público. URLs normais do GitHub com `/blob/main/...` também funcionam no contrato, mas a URL `raw.githubusercontent.com` evita redirecionamentos extras.)*

### 4. Como pegar o link certo da base de dados em cada plataforma

| Plataforma | Link aceito em `entrega.yaml` | O que o aluno precisa conferir |
|---|---|---|
| **Kaggle (dataset)** | `kaggle: dono/dataset` ou `url: https://www.kaggle.com/datasets/dono/dataset` | Bases públicas baixam sem login; bases privadas exigem `KAGGLE_API_TOKEN` ou `~/.kaggle/access_token`. |
| **Kaggle (competição)** | `url: https://www.kaggle.com/competitions/<slug>` | Requer entrar no Kaggle, aceitar as regras da competição e configurar `KAGGLE_API_TOKEN` ou `~/.kaggle/access_token`. |
| **Google Drive** | `url: https://drive.google.com/file/d/<ID>/view?usp=sharing` (ou link da pasta `/drive/folders/<ID>` com `arquivo:`) | Compartilhamento em **"Qualquer pessoa com o link"** (Leitor). |
| **Google Sheets** | `url: https://docs.google.com/spreadsheets/d/<ID>/edit?usp=sharing` (com ou sem `#gid=...`) | Compartilhamento em **"Qualquer pessoa com o link"** (Leitor); convertido automaticamente para CSV (preservando a aba `gid`). |
| **GitHub** | `url: https://github.com/<u/r>/blob/main/dados/x.csv` ou `raw.githubusercontent.com/...` | Repositório **público**; links `/blob/` e arquivos LFS são resolvidos automaticamente. |
| **Hugging Face** | `url: https://huggingface.co/datasets/<dono>/<repo>/blob/main/arquivo.csv` (ou `/resolve/main/...`) | Dataset **público**; `/blob/` é convertido automaticamente para `/resolve/`. |
| **Dropbox** | `url: https://www.dropbox.com/scl/fi/<id>/dados.csv?rlkey=<chave>&dl=0` | Link compartilhado público; `dl=0` é trocado por `dl=1` automaticamente preservando `rlkey`. |
| **Zenodo** | `url: https://zenodo.org/records/<ID>/files/<arquivo>?download=1` | **Não cole** a página do registro (`/records/<ID>`); abra a seção **Files** e copie o link de download do arquivo. |
| **OneDrive / SharePoint** | URL direta em `onedrive.live.com` ou `*.sharepoint.com` com acesso público | **Atenção em contas universitárias:** links do OneDrive/SharePoint institucional costumam exigir login (*"Somente pessoas na sua organização"*) e falham com `base_inacessivel`. Além disso, links curtos `1drv.ms` não funcionam. Prefira Kaggle, Google Drive ("Qualquer pessoa com o link") ou GitHub público. |
| **Microsoft Teams / Moodle / Google Classroom** | *(não suportado diretamente para bases)* | Links internos (`sharepoint.com` privado, `pluginfile.php`, `classroom.google.com`) **exigem login** e retornam página HTML. Suba a base em uma das opções públicas acima (ou peça ao professor para rodar com `--dados`). |

Qualquer outra URL HTTP/HTTPS pública que devolva o arquivo diretamente (portais de dados abertos, `.csv`, `.parquet`, `.zip` etc.) também funciona em `url:`:

```yaml
dados:
  - nome: dados_abertos
    fontes:
      - url: https://dados.gov.br/exemplo/conjunto.csv
```

### 5. Arquivo local dentro da entrega (`caminho:`)

Use apenas para arquivos pequenos (por exemplo, até alguns megabytes) ou como amostra de reserva caso a internet esteja indisponível:

```yaml
dados:
  - nome: estudantes
    fontes:
      - caminho: dados/amostra_estudantes.csv
```

Use sempre **caminho relativo à raiz da entrega**, nunca `C:\...` ou `/home/...`.

### Combinando fontes (fallback automático)

Você pode listar várias fontes na mesma base. O `entrega` tenta na ordem e para na primeira que funcionar:

```yaml
dados:
  - nome: estudantes
    fontes:
      - kaggle: debayank2024/ai-and-social-media-impact-student-health-and-grades
      - url: https://drive.google.com/file/d/SEU_ID_DO_ARQUIVO/view?usp=sharing
      - caminho: dados/amostra_estudantes.csv
    arquivo: "*.csv"
```

---

## Checklist rápido antes de enviar

- [ ] `entrega.yaml` está na raiz da pasta com seu nome, matrícula, `entrada` e `dependencias`.
- [ ] Todo carregamento de dados usa `dados.carregar("...")` ou `dados.caminho("...")`.
- [ ] Nenhum caminho absoluto (`C:\Users\...`, `/Users/...`, `/home/...`) aparece no código.
- [ ] Todas as bibliotecas importadas estão em `requirements.txt` (ou `pyproject.toml`).
- [ ] Se a base estiver no Google Drive, o link abre em **aba anônima** ("Qualquer pessoa com o link").
- [ ] `entrega check` passou sem erros e `entrega run .` gerou os arquivos esperados em `resultados/`.
