@echo off
rem Avalia entregas de alunos com um comando (Windows).
rem   .\avaliar.cmd aluno.zip                    (.zip baixado do Microsoft Teams)
rem   .\avaliar.cmd pasta_com_zips               (pasta com varios .zip ou lista.txt)
rem   .\avaliar.cmd aluno.zip --docker --testes testes\
rem Tambem aceita arrastar um .zip, pasta ou lista.txt para cima deste arquivo.
rem Todas as opcoes: .\avaliar.cmd --help
rem Se o uv nao existir, instala pelo instalador oficial (https://astral.sh/uv).
rem Variaveis opcionais:
rem   ENTREGA_ORIGEM     de onde instalar o pacote (padrao: zip da versao v0.1.2 no GitHub, sem Git)
rem   UV_SYSTEM_CERTS    1 (padrao) usa as CAs do Windows (redes/antivirus que interceptam HTTPS)
rem   ENTREGA_NAO_ABRIR  1 evita abrir o relatorio.html no navegador ao final
rem   ENTREGA_SEM_PAUSA  1 evita aguardar Enter ao final (para uso automatizado)
setlocal EnableDelayedExpansion
if not defined ENTREGA_ORIGEM set "ENTREGA_ORIGEM=https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip"
if not defined UV_SYSTEM_CERTS set "UV_SYSTEM_CERTS=1"

rem Detecta se foi aberto por duplo clique ou arrastando arquivo no Explorador (/c + nome do script).
set "JANELA_PROPRIA="
if not defined ENTREGA_SEM_PAUSA (
  echo !CMDCMDLINE! | find /i "/c" >nul && (
    echo !CMDCMDLINE! | find /i "%~nx0" >nul && set "JANELA_PROPRIA=1"
  )
)

set "ALVO_INTERATIVO="
if "%~1"=="" (
  if defined ENTREGA_SEM_PAUSA (
    echo Uso: .\avaliar.cmd ^<entrega.zip_ou_pasta^> [opcoes] 1>&2
    echo Ajuda completa: .\avaliar.cmd --help 1>&2
    set "CODIGO=2"
    goto finalizar
  )
  echo.
  echo === Entrega Facil ===
  echo Arraste o .zip do aluno ^(ou uma pasta de .zip / lista.txt^) para cima de avaliar.cmd,
  echo ou cole o caminho abaixo e aperte Enter ^(deixe vazio para sair^):
  echo.
  set /p "ALVO_INTERATIVO=Pasta ou arquivo: "
  if "!ALVO_INTERATIVO!"=="" (
    set "CODIGO=2"
    goto finalizar
  )
)

where uvx >nul 2>nul
if not errorlevel 1 goto rodar
call :procurar_uv
if defined ACHOU_UV goto rodar

echo uv nao encontrado; instalando pelo instalador oficial (https://astral.sh/uv)...
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
call :procurar_uv
if defined ACHOU_UV goto rodar
echo Nao consegui instalar o uv. Instale manualmente: https://docs.astral.sh/uv/getting-started/installation/ 1>&2
set "CODIGO=1"
goto finalizar

:rodar
set "PASTA_SAIDA=relatorio_entregas"
if defined ALVO_INTERATIVO (
  uvx --from "%ENTREGA_ORIGEM%" entrega avaliar "!ALVO_INTERATIVO!"
  set "CODIGO=!ERRORLEVEL!"
) else (
  call :descobrir_saida %*
  uvx --from "%ENTREGA_ORIGEM%" entrega avaliar %*
  set "CODIGO=!ERRORLEVEL!"
)

if "!CODIGO!"=="0" if not defined ENTREGA_NAO_ABRIR (
  if exist "!PASTA_SAIDA!\relatorio.html" (
    start "" "!PASTA_SAIDA!\relatorio.html"
  )
)

:finalizar
if defined JANELA_PROPRIA (
  echo.
  pause
)
for /f "delims=" %%E in ("!CODIGO!") do (
  endlocal
  exit /b %%E
)

:descobrir_saida
set "PROX_SAIDA="
:loop_saida
if "%~1"=="" exit /b 0
if defined PROX_SAIDA (
  set "PASTA_SAIDA=%~1"
  set "PROX_SAIDA="
) else if /i "%~1"=="-o" (
  set "PROX_SAIDA=1"
) else if /i "%~1"=="--saida" (
  set "PROX_SAIDA=1"
) else (
  set "ARG=%~1"
  if /i "!ARG:~0,8!"=="--saida=" set "PASTA_SAIDA=!ARG:~8!"
)
shift
goto loop_saida

:procurar_uv
rem Mesma ordem do instalador oficial: UV_INSTALL_DIR, XDG_BIN_HOME, %USERPROFILE%\.local\bin.
set "ACHOU_UV="
for %%D in ("%UV_INSTALL_DIR%" "%XDG_BIN_HOME%" "%USERPROFILE%\.local\bin") do (
  if not defined ACHOU_UV if not "%%~D"=="" if exist "%%~D\uvx.exe" (
    set "ACHOU_UV=1"
    set "PATH=%%~D;%PATH%"
  )
)
exit /b 0
