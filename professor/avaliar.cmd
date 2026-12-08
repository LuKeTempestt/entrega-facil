@echo off
rem Avalia entregas de alunos com um comando (Windows).
rem   avaliar.cmd lista.txt                       (venv uv por entrega)
rem   avaliar.cmd pasta_com_zips --docker --testes testes\
rem Todas as opcoes: avaliar.cmd --help
rem Se o uv nao existir, instala pelo instalador oficial (https://astral.sh/uv).
rem Variaveis opcionais:
rem   ENTREGA_ORIGEM  de onde instalar o pacote (padrao: zip da versao v0.1.0 no GitHub, sem precisar de Git;
rem                   aceita outra tag, .../archive/refs/heads/main.zip, pasta local ou git+https:// se tiver Git)
rem   UV_SYSTEM_CERTS 1 (padrao) usa as CAs do Windows (redes/antivirus que
rem                   interceptam HTTPS)
setlocal
if not defined ENTREGA_ORIGEM set "ENTREGA_ORIGEM=https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.0.zip"
if not defined UV_SYSTEM_CERTS set "UV_SYSTEM_CERTS=1"

where uvx >nul 2>nul
if not errorlevel 1 goto rodar
call :procurar_uv
if defined ACHOU_UV goto rodar

echo uv nao encontrado; instalando pelo instalador oficial (https://astral.sh/uv)...
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
call :procurar_uv
if defined ACHOU_UV goto rodar
echo Nao consegui instalar o uv. Instale manualmente: https://docs.astral.sh/uv/getting-started/installation/ 1>&2
exit /b 1

:rodar
uvx --from "%ENTREGA_ORIGEM%" entrega avaliar %*
exit /b %ERRORLEVEL%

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
