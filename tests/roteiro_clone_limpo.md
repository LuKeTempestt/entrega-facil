# Roteiro de clone limpo — publicação (QA)

**Quando rodar:** só depois que o Maestro avisar que o push foi feito em
<https://github.com/LuKeTempestt/entrega-facil> **e que a tag `v0.1.2` existe**
(a origem padrão dos lançadores `professor/avaliar.*` é o zip dessa tag).
Não rodar antes: o repositório público ainda não existe (verificado em 2026-12-08).

**Objetivo:** provar que um professor de fora, numa pasta vazia, sem este clone
de trabalho e **sem Git instalado**, instala o pacote pelo zip oficial da tag,
roda o exemplo e avalia uma turma mista (link do GitHub + pasta local + zip) —
inclusive pelos lançadores `professor/avaliar.cmd` e `professor/avaliar.sh`.

**Pré-requisitos:** internet. Nesta máquina o AdGuard intercepta HTTPS: use
`UV_SYSTEM_CERTS=1` (já é o padrão dos lançadores; no Linux/macOS não precisa).
O caminho principal usa `uvx`; se `uv` não estiver no PATH, os lançadores o
instalam pelo instalador oficial — comportamento esperado, anotar quando ocorrer.

Origem oficial (mesma de `professor/avaliar.cmd:13` e `professor/avaliar.sh:14`):

```text
https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip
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
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega --version
```

Esperado: `entrega 0.1.2`. Conferir também a ajuda:

```powershell
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega --help
```

Esperado: subcomandos `init`, `check`, `run`, `empacotar`, `avaliar`.

### 2. Baixar o repositório pela mesma tag (sem git) e rodar o exemplo

```powershell
Invoke-WebRequest https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip -OutFile repo.zip
Expand-Archive repo.zip -DestinationPath repo
Set-Location "$pasta/repo/entrega-facil-0.1.2"
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega check exemplos/ai-social-media
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega run exemplos/ai-social-media --timeout 300
```

Esperado no `run`: status `ok`, saídas do exemplo em
`exemplos/ai-social-media/resultados/`. A base tenta Kaggle primeiro e cai no
espelho `raw.githubusercontent.com` ou no `dados/amostra_estudantes.csv` local
(sem credenciais Kaggle o fallback precisa funcionar — anotar qual fonte foi
usada na saída). Se o Kaggle falhar E o raw falhar, é bug de publicação:
registrar a mensagem exata.

### 3. Avaliar turma mista: link do GitHub + pasta local + zip

Ainda em `$pasta/repo/entrega-facil-0.1.2`:

```powershell
# zip da entrega do exemplo, gerado pelo próprio pacote:
uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega empacotar exemplos/ai-social-media --saida "$pasta/exemplo.zip"

$lista = @"
github; https://github.com/LuKeTempestt/entrega-facil/tree/v0.1.2/exemplos/ai-social-media
local; $pasta/repo/entrega-facil-0.1.2/exemplos/ai-social-media
zip; $pasta/exemplo.zip
"@
Set-Content -Path "$pasta/lista.txt" -Value $lista -Encoding utf8

uvx --from https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip entrega avaliar "$pasta/lista.txt" -o "$pasta/relatorio" --timeout 300
```

Esperado: `relatorio/relatorio.html` + `relatorio/relatorio.csv` gerados, uma
linha por entrega (github, local, zip). As 3 devem dar `ok`; sem credenciais
Kaggle, o fallback para o espelho/local resolve.

### 4. Lançadores do professor com a origem padrão

**Não definir `ENTREGA_ORIGEM`** — o teste é justamente o padrão (zip v0.1.2).

Windows, em `$pasta/repo/entrega-facil-0.1.2`:

```powershell
professor/avaliar.cmd "$pasta/lista.txt" -o "$pasta/relatorio-cmd" --timeout 300
```

Linux/macOS (ou Git Bash/WSL no Windows):

```bash
sh professor/avaliar.sh "$pasta/lista.txt" -o "$pasta/relatorio-sh" --timeout 300
```

Esperado nos dois: usam o zip da tag v0.1.2 sem precisar de Git; se `uv` não
estiver no PATH, instalam pelo instalador oficial de `astral.sh` (anotar se
aconteceu). Se a máquina de teste não tiver bash, marcar o `.sh` como
"não verificado" em vez de pular em silêncio.

### Critérios de aceite do lote (valem para os 3 relatórios)

- [ ] `relatorio.csv` abre no Excel pt-BR: UTF-8 com BOM, separador `;`.
- [ ] `relatorio.html` mostra as 3 entregas e **não** contém `C:\Users` nem
  `C:/Users` (procurar no arquivo: `Select-String -Path "$pasta/relatorio/relatorio.html" -Pattern "Users"`).
- [ ] Nenhuma das 3 entregas derruba o lote (uma falha vira status, não traceback).

---

## ALTERNATIVA — git+https (exige Git instalado)

Mesmo roteiro, trocando a origem do pacote:

```powershell
uvx --from git+https://github.com/LuKeTempestt/entrega-facil entrega --version
uvx --from git+https://github.com/LuKeTempestt/entrega-facil entrega avaliar "$pasta/lista.txt" -o "$pasta/relatorio-git" --timeout 300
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
