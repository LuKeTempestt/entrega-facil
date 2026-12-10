# Roteiro de clone limpo — publicação (QA)

**Quando rodar:** só depois que o Maestro avisar que o push foi feito em
<https://github.com/LuKeTempestt/entrega-facil> **e que a tag `v0.2.0` existe**
(a origem padrão dos lançadores `professor/avaliar.*` é o zip dessa tag).
Não rodar antes: o repositório público ainda não existe (verificado em 2026-12-08).

**Objetivo:** provar que um professor de fora, numa pasta vazia, sem este clone
de trabalho e **sem Git instalado**, instala o pacote pelo zip oficial da tag,
roda o exemplo e avalia a entrega de UM aluno (o .zip, e de novo pelo link do
GitHub), inclusive pelos lançadores `professor/avaliar.cmd` e `professor/avaliar.sh`.

**Pré-requisitos:** internet. Nesta máquina o AdGuard intercepta HTTPS: use
`UV_SYSTEM_CERTS=1` (já é o padrão dos lançadores; no Linux/macOS não precisa).
O caminho principal usa `uvx`; se `uv` não estiver no PATH, os lançadores o
instalam pelo instalador oficial — comportamento esperado, anotar quando ocorrer.

Origem oficial (mesma de `professor/avaliar.cmd:13` e `professor/avaliar.sh:14`):

```text
https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip
```

---

## CAMINHO PRINCIPAL — comando oficial do professor (sem Git)

### 1. Pasta vazia + instalação direta pelo zip da tag

PowerShell:

```powershell
$pasta = Join-Path $env:TEMP "clone-limpo"
Remove-Item -Recurse -Force $pasta -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path $pasta | Out-Null
Set-Location $pasta
$env:UV_SYSTEM_CERTS = "1"
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip entrega --version
```

Esperado: `entrega 0.2.0`. Conferir também a ajuda:

```powershell
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip entrega --help
```

Esperado: subcomandos `init`, `check`, `run`, `empacotar`, `avaliar`.

### 2. Baixar o repositório pela mesma tag (sem git) e rodar o exemplo

```powershell
Invoke-WebRequest https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip -OutFile repo.zip
Expand-Archive repo.zip -DestinationPath repo
Set-Location "$pasta/repo/entrega-facil-0.2.0"
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip entrega check exemplos/ai-social-media
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip entrega run exemplos/ai-social-media --timeout 300
```

Esperado no `run`: status `ok`, saídas do exemplo em
`exemplos/ai-social-media/resultados/`. A base tenta Kaggle primeiro e cai no
espelho `raw.githubusercontent.com` ou no `dados/amostra_estudantes.csv` local
(sem credenciais Kaggle o fallback precisa funcionar — anotar qual fonte foi
usada na saída). Se o Kaggle falhar E o raw falhar, é bug de publicação:
registrar a mensagem exata.

### 3. Avaliar a entrega de um aluno: o .zip e depois o link

Ainda em `$pasta/repo/entrega-facil-0.2.0`:

```powershell
# zip da entrega do exemplo, gerado pelo próprio pacote (o que o aluno anexa no Teams):
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip entrega empacotar exemplos/ai-social-media --saida "$pasta/ana_silva.zip"

Set-Location $pasta
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip entrega avaliar ana_silva.zip --timeout 300 --nao-abrir
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip entrega avaliar https://github.com/LuKeTempestt/entrega-facil/tree/v0.2.0/exemplos/ai-social-media --timeout 300 --nao-abrir
```

Esperado: `relatorio_ana_silva/relatorio.html` (sem `relatorio.csv`) e, para o
link, uma segunda pasta `relatorio_LuKeTempestt-entrega-facil-exemplos-ai-social-media/`;
a primeira continua intacta. As duas devem dar `ok`; sem credenciais Kaggle, o
fallback para o espelho/local resolve. Terminal: `Avaliando ana_silva.zip (venv uv)`,
`ana_silva: ok (N,N s)` e `Relatório: <caminho>`.

### 4. Lançadores do professor com a origem padrão

**Não definir `ENTREGA_ORIGEM`** — o teste é justamente o padrão (zip v0.2.0).

Windows, em `$pasta/repo/entrega-facil-0.2.0`:

```powershell
professor/avaliar.cmd "$pasta/ana_silva.zip" -o "$pasta/relatorio-cmd" --timeout 300
```

Linux/macOS (ou Git Bash/WSL no Windows):

```bash
sh professor/avaliar.sh "$pasta/ana_silva.zip" -o "$pasta/relatorio-sh" --timeout 300
```

Esperado nos dois: usam o zip da tag v0.2.0 sem precisar de Git; se `uv` não
estiver no PATH, instalam pelo instalador oficial de `astral.sh` (anotar se
aconteceu). Se a máquina de teste não tiver bash, marcar o `.sh` como
"não verificado" em vez de pular em silêncio.

### Critérios de aceite (valem para cada relatório)

- [ ] `relatorio.html` mostra o aluno com o detalhe aberto e **não** contém `C:\Users` nem
  `C:/Users` (procurar no arquivo: `Select-String -Path "$pasta/relatorio_ana_silva/relatorio.html" -Pattern "Users"`).
- [ ] Uma falha da entrega vira status no relatório, não traceback.
- [ ] `entrega avaliar nao_existe.zip` sai com código 2 e não cria pasta `relatorio_*`.

---

## ALTERNATIVA — git+https (exige Git instalado)

Mesmo roteiro, trocando a origem do pacote:

```powershell
uvx --from git+https://github.com/LuKeTempestt/entrega-facil entrega --version
uvx --from git+https://github.com/LuKeTempestt/entrega-facil entrega avaliar "$pasta/ana_silva.zip" -o "$pasta/relatorio-git" --timeout 300 --nao-abrir
```

Serve para validar o branch `main` (o zip da tag valida a versão publicada).

## Registrar o resultado

Anotar em `notas/opencode.md` (fora do git): data, comando, tempo medido de cada
etapa, qual fonte de dados foi usada no exemplo, se os lançadores instalaram uv,
e qualquer falha com arquivo:linha. Se passar tudo, avisar o Maestro com
`maestri ask "Claude Code - Maestro" "<resumo medido>"`.

## Fora de escopo deste roteiro

- `entrega avaliar --docker`: só se o daemon Docker estiver de pé; marcar o
  resultado à parte.
- Kaggle real com credenciais: validação separada, não bloqueia a publicação.
