# Perguntas Frequentes (FAQ) — Entrega Fácil

Respostas diretas para as dúvidas mais comuns de alunos e professores.

---

## Para alunos

### 1. Preciso saber Docker ou linha de comando avançada para usar?

Não. Você só precisa de três comandos: `entrega init`, `entrega check` e `entrega empacotar` (e, para testar antes de enviar, `entrega run .`). O Docker é totalmente opcional e fica do lado do professor.

### 2. Posso entregar um notebook Jupyter (`.ipynb`) em vez de um script `.py`?

Sim. No `entrega.yaml`, basta colocar `entrada: analise.ipynb`. No código das células, carregue os dados do mesmo jeito:

```python
from entrega import dados
df = dados.carregar("estudantes")
```

O executor roda o notebook do início ao fim (em ordem, da primeira à última célula) e coleta tanto os arquivos salvos em `resultados/` quanto os gráficos exibidos com `plt.show()`.

### 3. Quais formatos de base de dados são suportados?

O `dados.carregar("nome")` detecta automaticamente o formato do arquivo e devolve um `DataFrame` do `pandas`:

- `.csv` e `.tsv`
- `.xlsx` (Excel)
- `.json`
- `.parquet`
- `.zip` contendo qualquer um dos formatos acima (use `arquivo: "*.csv"` no `entrega.yaml` para dizer qual arquivo abrir dentro do zip).

Se você precisar ler um formato diferente (imagens, áudio, banco SQLite, texto bruto), use `caminho = dados.caminho("nome")`, que devolve o `Path` local do arquivo já baixado.

### 4. Por que não posso usar `C:\Users\meu_nome\Downloads\dados.csv`?

Porque essa pasta só existe no seu computador. Quando o professor roda sua entrega em outra máquina (ou em Linux/Docker/Colab), o código falha com `FileNotFoundError`. Sempre leia bases com `dados.carregar(...)` / `dados.caminho(...)` e salve saídas em caminhos relativos como `Path("resultados")`.

### 5. Onde devo hospedar minha base de dados?

- **Base do Kaggle:** use `kaggle: autor/nome-do-dataset` (ou `url: https://www.kaggle.com/competitions/<slug>` para competições, que exigem aceite de regras e `KAGGLE_API_TOKEN` / `~/.kaggle/access_token`).
- **Google Drive ou Google Sheets:** altere o compartilhamento para **"Qualquer pessoa com o link"** (Leitor) e cole o link normal (planilhas do Google Sheets são exportadas para CSV automaticamente).
- **GitHub ou Hugging Face:** cole o link público do arquivo (`/blob/main/...` ou direto) — ambos são convertidos automaticamente para download.
- **Dropbox, Zenodo ou OneDrive/SharePoint:** Dropbox (`?dl=0`) converte automaticamente para `dl=1`; no Zenodo copie o link do arquivo na seção **Files** (`?download=1`); no OneDrive/SharePoint **contas universitárias costumam exigir login institucional** (*"Somente pessoas na sua organização"*) e links curtos `1drv.ms` não funcionam — prefira Kaggle, Google Drive ("Qualquer pessoa com o link") ou GitHub público.
- **Microsoft Teams, Moodle e Google Classroom:** links internos exigem login e **não funcionam** como fonte de dados em `entrega.yaml` — hospede a base em uma das plataformas públicas acima ou use uma amostra pequena local (`caminho: dados/amostra.csv`).

Veja a tabela completa por plataforma em [`guia-aluno.md`](guia-aluno.md).

### 6. Preciso colocar `sha256` no `entrega.yaml`?

Não é obrigatório — pode deixar `sha256: null`. Preencher o hash SHA-256 é útil quando você quer garantir que o arquivo baixado pelo professor é byte a byte idêntico ao que você usou. Se você combinar uma base completa online com uma amostra reduzida local como reserva, mantenha `sha256: null` para não reprovar a amostra local.

---

## Para professores

### 7. Se 50 alunos usarem a mesma base do Kaggle ou do Drive, ela será baixada 50 vezes?

Não. Os arquivos baixados ficam em cache local em `~/.cache/entrega/<sha>`. Na segunda entrega em diante, o `entrega` reutiliza o arquivo já salvo em disco. No modo `--docker`, o cache é montado como volume compartilhado (somente leitura durante a execução do código do aluno).

### 8. Como testo todos os alunos usando uma base diferente (por exemplo, uma base oculta de avaliação)?

Sem alterar nada nos arquivos dos alunos. Passe `--dados` no comando ou defina a variável de ambiente `ENTREGA_DADOS_<NOME>`:

```bash
entrega avaliar lista.txt --dados estudantes=bases/prova_oculta.csv
```

```bash
# Linux/macOS (no Windows PowerShell: $env:ENTREGA_DADOS_ESTUDANTES = "bases/prova_oculta.csv")
ENTREGA_DADOS_ESTUDANTES=bases/prova_oculta.csv entrega avaliar lista.txt
```

O override tem prioridade sobre todas as fontes declaradas no `entrega.yaml`.

### 9. Rodar código de alunos na minha máquina é seguro? E posso compartilhar o relatório com a turma?

O código de alunos nunca deve ser considerado confiável. O `entrega avaliar` oferece dois níveis de isolamento:

- **Modo padrão (sem Docker — venv isolado com `uv`):** isola as bibliotecas de cada aluno (apenas 11 pacotes em entregas CSV comuns, preparo local mediano de ~1,0 s) e impõe **timeout** (`--timeout`, padrão 600 s; prazo da instalação por `ENTREGA_TIMEOUT_PREPARO` / `--timeout-preparo`, padrão 300 s), além de proteger descompactação contra *zip-slip*, links simbólicos e *zip-bomb*. **Atenção:** nesse modo padrão, o código do aluno ainda roda **com as permissões da sua conta de usuário** — recomendado pela praticidade em turmas conhecidas.
- **Modo `--docker` (recomendado para entregas desconhecidas ou não confiáveis):** roda em **3 fases** — `baixar` (com rede, sem código do aluno, grava caches compartilhados), `preparar` (instala dependências do aluno sem poder alterar nada compartilhado, em volume `/venv` descartável) e `rodar` (**sem rede**, `--network none`, usuário não-root, `--cap-drop ALL`, `no-new-privileges`, `--pids-limit 512`, `--cpus` e `--memoria`). Uma entrega maliciosa não afeta o computador do professor nem outro aluno (lote de 5 entregas em 68 s com cache quente; 87 a 103 s na 1ª vez). Cada versão gera uma imagem `entrega-avaliador:<versão>-<hash>` (~940 MB); versões antigas podem ser limpas com `docker images entrega-avaliador` e `docker image rm entrega-avaliador:<tag>`.
- **Relatório anonimizado:** `relatorio.html` e `relatorio.csv` trocam origens locais apenas pelo nome (`ana`, `ana.zip`) e substituem caminhos da máquina do professor por `<entrega>`, `<relatório>`, `<testes>`, `<temp>` e `~`. Você pode compartilhar o relatório com a turma sem vazar seu nome de usuário ou diretórios locais.

### 10. O link do Google Drive de um aluno deu `base_inacessivel`. O que fazer?

Em 90% dos casos o aluno esqueceu o arquivo como **Restrito** em vez de **"Qualquer pessoa com o link"**. Você tem duas opções imediatas:

1. Pedir ao aluno que altere a permissão no Drive (o relatório HTML já marca o status `base_inacessivel`).
2. Se você já tem uma cópia da base da disciplina, rodar a avaliação com `--dados nome=caminho/local.csv` para não travar a correção.

### 11. Como funciona a entrega pelo Microsoft Teams?

O aluno roda `entrega empacotar` e anexa o `.zip` gerado na Tarefa do Microsoft Teams. O professor baixa o `.zip` daquele aluno e roda `entrega avaliar aluno.zip` (ou arrasta o `.zip` para cima de `avaliar.cmd`, ou sobe o `.zip` no Google Colab marcando `ENVIAR_ARQUIVOS_ZIP`). *(Moodle ou Google Classroom: baixe o `.zip` ou a pasta de envios e passe ao `entrega avaliar` do mesmo jeito.)* Veja em [`guia-professor.md`](guia-professor.md#entrega-pelo-microsoft-teams).

### 12. Posso avaliar entregas sem instalar nada (ou sem ter Git) no meu computador?

- **Zero instalação (no navegador):** abra [`modelos/colab/abrir_entrega.ipynb`](../modelos/colab/abrir_entrega.ipynb) diretamente no [**Google Colab**](https://colab.research.google.com/github/LuKeTempestt/entrega-facil/blob/main/modelos/colab/abrir_entrega.ipynb) — na primeira execução clique em **Executar assim mesmo** no aviso do Google; marque `ENVIAR_ARQUIVOS_ZIP` para subir o `.zip` do aluno (ou cole links em `LINK_DA_ENTREGA`). Também funciona no **GitHub Codespaces** usando [`.devcontainer/devcontainer.json`](../.devcontainer/devcontainer.json).
- **No seu computador sem Git:** baixe [`avaliar.cmd`](https://raw.githubusercontent.com/LuKeTempestt/entrega-facil/v0.1.2/professor/avaliar.cmd) (Windows — basta arrastar o `.zip` do aluno para cima do arquivo, ou rodar `.\avaliar.cmd aluno.zip`) ou [`avaliar.sh`](https://raw.githubusercontent.com/LuKeTempestt/entrega-facil/v0.1.2/professor/avaliar.sh) (macOS/Linux), ou rode `uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega avaliar aluno.zip`. Isso fixa a versão `v0.1.2` sem precisar de Git. Para a versão mais recente sem Git, troque para `.../archive/refs/heads/main.zip`; para quem já tem Git instalado, também funciona `git+https://github.com/LuKeTempestt/entrega-facil`.

### 13. A rede da universidade intercepta HTTPS e o `uv` ou Docker dá erro de certificado (`UnknownIssuer`). Como resolvo?

No host, rode com `UV_SYSTEM_CERTS=1` (os lançadores `professor/avaliar.cmd` e `professor/avaliar.sh` já ativam isso automaticamente). No modo `--docker`, no Windows o próprio `entrega avaliar --docker` exporta as CAs do sistema para o build da imagem automaticamente; no Linux/macOS, defina `ENTREGA_CA_EXTRA=/caminho/ca.crt`. Veja detalhes em [`guia-professor.md`](guia-professor.md).

### 14. Como funcionam os testes automatizados (`--testes`)?

Crie uma pasta com arquivos `test_*.py` em `pytest` verificando as saídas esperadas (por exemplo, se `resultados/resumo_burnout.csv` foi criado e tem as colunas certas) e passe `--testes pasta_testes/` no `entrega avaliar`. Os testes rodam no mesmo ambiente isolado logo após a entrega e o resultado entra direto no `relatorio.html` e no `relatorio.csv`.
