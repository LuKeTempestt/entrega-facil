#!/usr/bin/env sh
# Avalia entregas de alunos com um comando (Linux/macOS).
#   ./avaliar.sh aluno.zip                        (.zip baixado do Microsoft Teams)
#   ./avaliar.sh pasta_com_zips                   (pasta com vários .zip ou lista.txt)
#   ./avaliar.sh aluno.zip --docker --testes testes/
# Todas as opções: ./avaliar.sh --help
# Se o uv não existir, instala pelo instalador oficial (https://astral.sh/uv).
# Variáveis opcionais:
#   ENTREGA_ORIGEM     de onde instalar o pacote (padrão: zip da versão v0.1.2 no GitHub, sem Git)
#   UV_SYSTEM_CERTS    1 (padrão) usa as CAs do sistema (redes/antivírus que interceptam HTTPS)
#   ENTREGA_NAO_ABRIR  1 evita abrir o relatorio.html no navegador ao final
set -eu

ORIGEM="${ENTREGA_ORIGEM:-https://github.com/LuKeTempestt/entrega-facil/archive/refs/tags/v0.1.2.zip}"
UV_SYSTEM_CERTS="${UV_SYSTEM_CERTS:-1}"
export UV_SYSTEM_CERTS

if [ "$#" -eq 0 ]; then
    echo "Uso: ./avaliar.sh <entrega.zip_ou_pasta> [opções]" >&2
    echo "Ajuda completa: ./avaliar.sh --help" >&2
    exit 2
fi

procurar_uv() {
    command -v uvx >/dev/null 2>&1 && return 0
    # Mesma ordem do instalador oficial: UV_INSTALL_DIR, XDG_BIN_HOME, ~/.local/bin.
    for pasta in "${UV_INSTALL_DIR:-}" "${XDG_BIN_HOME:-}" "$HOME/.local/bin"; do
        if [ -n "$pasta" ] && [ -x "$pasta/uvx" ]; then
            PATH="$pasta:$PATH"
            export PATH
            return 0
        fi
    done
    return 1
}

if ! procurar_uv; then
    echo "uv não encontrado; instalando pelo instalador oficial (https://astral.sh/uv)..." >&2
    if command -v curl >/dev/null 2>&1; then
        curl -LsSf https://astral.sh/uv/install.sh | sh
    elif command -v wget >/dev/null 2>&1; then
        wget -qO- https://astral.sh/uv/install.sh | sh
    else
        echo "Preciso de curl ou wget para instalar o uv: https://docs.astral.sh/uv/getting-started/installation/" >&2
        exit 1
    fi
    if ! procurar_uv; then
        echo "Não consegui instalar o uv. Instale manualmente: https://docs.astral.sh/uv/getting-started/installation/" >&2
        exit 1
    fi
fi

PASTA_SAIDA="relatorio_entregas"
PROX_SAIDA=""
for arg in "$@"; do
    if [ -n "$PROX_SAIDA" ]; then
        PASTA_SAIDA="$arg"
        PROX_SAIDA=""
    else
        case "$arg" in
            -o|--saida) PROX_SAIDA=1 ;;
            --saida=*) PASTA_SAIDA="${arg#--saida=}" ;;
        esac
    fi
done

set +e
uvx --from "$ORIGEM" entrega avaliar "$@"
CODIGO=$?
set -e

RELATORIO="$PASTA_SAIDA/relatorio.html"
if [ "$CODIGO" -eq 0 ] && [ -z "${ENTREGA_NAO_ABRIR:-}" ] && [ -f "$RELATORIO" ]; then
    if command -v open >/dev/null 2>&1; then
        open "$RELATORIO" >/dev/null 2>&1 || true
    elif command -v xdg-open >/dev/null 2>&1 && { [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; }; then
        xdg-open "$RELATORIO" >/dev/null 2>&1 &
    fi
fi

exit "$CODIGO"
