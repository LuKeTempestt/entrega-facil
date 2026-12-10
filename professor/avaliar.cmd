@echo off
rem Avalia a entrega de um aluno com um comando (Windows).
rem   .\avaliar.cmd aluno.zip                    (.zip baixado do Microsoft Teams)
rem   .\avaliar.cmd aluno.zip --docker --testes testes\
rem Tambem aceita arrastar o .zip do aluno para cima deste arquivo.
rem Todas as opcoes: .\avaliar.cmd --help
rem Se o uv nao existir, instala pelo instalador oficial (https://astral.sh/uv).
rem Variaveis opcionais:
rem   ENTREGA_ORIGEM     de onde instalar o pacote (padrao: zip da versao v0.2.0 no GitHub, sem Git)
rem   UV_SYSTEM_CERTS    1 (padrao) usa as CAs do Windows (redes/antivirus que interceptam HTTPS)
rem   ENTREGA_NAO_ABRIR  1 evita abrir o relatorio.html no navegador ao final
rem   ENTREGA_SEM_PAUSA  1 evita aguardar Enter ao final (para uso automatizado)
rem Sem expansao atrasada no geral: "!" e "^" no nome do .zip chegam intactos ao uvx.
rem Ela so liga nos dois trechos que leem texto livre, sem passar argumentos.
setlocal DisableDelayedExpansion
if not defined ENTREGA_ORIGEM set "ENTREGA_ORIGEM=https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.2.0.zip"
if not defined UV_SYSTEM_CERTS set "UV_SYSTEM_CERTS=1"

rem Detecta se foi aberto por duplo clique ou arrastando arquivo no Explorador (/c + nome do script).
set "JANELA_PROPRIA="
if defined ENTREGA_SEM_PAUSA goto ver_alvo
setlocal EnableDelayedExpansion
set "LINHA=!CMDCMDLINE!"
set "J="
if /i not "!LINHA:/c =!"=="!LINHA!" if /i not "!LINHA:%~nx0=!"=="!LINHA!" set "J=1"
endlocal & set "JANELA_PROPRIA=%J%"

:ver_alvo
set "ALVO_INTERATIVO="
if not "%~1"=="" goto achar_uv
if defined ENTREGA_SEM_PAUSA (
  echo Uso: .\avaliar.cmd ^<aluno.zip^> [opcoes] 1>&2
  echo Ajuda completa: .\avaliar.cmd --help 1>&2
  set "CODIGO=2"
  goto finalizar
)
echo.
echo === Entrega Facil ===
echo Arraste o .zip do aluno para cima de avaliar.cmd,
echo ou cole o caminho abaixo e aperte Enter (deixe vazio para sair):
echo.
set /p "ALVO_INTERATIVO=Caminho do .zip: "
if defined ALVO_INTERATIVO goto achar_uv
set "CODIGO=2"
goto finalizar

:achar_uv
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
if defined ALVO_INTERATIVO goto rodar_digitado
uvx --from "%ENTREGA_ORIGEM%" entrega avaliar %*
set "CODIGO=%ERRORLEVEL%"
goto finalizar

:rodar_digitado
rem Caminho colado: tira as aspas que o Explorador poe em "Copiar como caminho".
setlocal EnableDelayedExpansion
set "ALVO_INTERATIVO=!ALVO_INTERATIVO:"=!"
uvx --from "!ENTREGA_ORIGEM!" entrega avaliar "!ALVO_INTERATIVO!"
endlocal & set "CODIGO=%ERRORLEVEL%"

:finalizar
if defined JANELA_PROPRIA (
  echo.
  pause
)
endlocal & exit /b %CODIGO%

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
