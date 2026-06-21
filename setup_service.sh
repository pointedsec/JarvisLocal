#!/usr/bin/env bash
# setup_service.sh – Instala JarvisLocal como servicio systemd
# Compatible con servicios de usuario (recomendado para audio/PulseAudio)
# y servicios de sistema (requiere root y un usuario/grupo definidos).
#
# Uso:
#   chmod +x setup_service.sh
#   ./setup_service.sh                # servicio de usuario
#   sudo ./setup_service.sh --system  # servicio de sistema

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_NAME="jarvislocal"
SERVICE_TEMPLATE="${SCRIPT_DIR}/jarvislocal.service"

MODE="user"
SERVICE_USER="${SUDO_USER:-${USER}}"
SERVICE_GROUP="$(id -gn "${SERVICE_USER}" 2>/dev/null || echo "${SERVICE_USER}")"
START_NOW=false

# ── Parseo de argumentos ────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
    case "$1" in
        --system)
            MODE="system"
            shift
            ;;
        --user)
            MODE="user"
            shift
            ;;
        --start)
            START_NOW=true
            shift
            ;;
        --help|-h)
            echo "Uso: $0 [--system|--user] [--start]"
            echo ""
            echo "Opciones:"
            echo "  --user    Instala como servicio de usuario (por defecto)."
            echo "  --system  Instala como servicio de sistema (requiere root)."
            echo "  --start   Inicia el servicio tras instalarlo."
            exit 0
            ;;
        *)
            echo "Opción desconocida: $1" >&2
            echo "Usa '$0 --help' para ver la ayuda." >&2
            exit 1
            ;;
    esac
done

# ── Validaciones ────────────────────────────────────────────────────────────
if [[ ! -f "${SERVICE_TEMPLATE}" ]]; then
    echo "Error: No se encuentra la plantilla del servicio: ${SERVICE_TEMPLATE}" >&2
    exit 1
fi

# Detectar entorno virtual (.venv tiene prioridad sobre venv)
if [[ -d "${SCRIPT_DIR}/.venv" ]]; then
    VENV_DIR="${SCRIPT_DIR}/.venv"
elif [[ -d "${SCRIPT_DIR}/venv" ]]; then
    VENV_DIR="${SCRIPT_DIR}/venv"
else
    echo "Error: No se encuentra el entorno virtual en ${SCRIPT_DIR}/.venv ni ${SCRIPT_DIR}/venv" >&2
    echo "Ejecuta primero: ./install.sh" >&2
    exit 1
fi

EXECUTABLE="${VENV_DIR}/bin/ollama-voice-assistant"
if [[ ! -x "${EXECUTABLE}" ]]; then
    echo "⚠ No se encuentra el entrypoint instalado: ${EXECUTABLE}" >&2
    echo "  Se usará run.py como fallback." >&2
    EXECUTABLE="${VENV_DIR}/bin/python ${SCRIPT_DIR}/run.py"
fi

# ── Determinar rutas y permisos según el modo ───────────────────────────────
if [[ "${MODE}" == "system" ]]; then
    if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
        echo "Error: el modo --system requiere ejecutar el script como root (usa sudo)." >&2
        exit 1
    fi
    SERVICE_DIR="/etc/systemd/system"
    WANTED_BY="multi-user.target"
    SERVICE_FILE="${SERVICE_DIR}/${SERVICE_NAME}.service"
else
    SERVICE_DIR="${HOME}/.config/systemd/user"
    WANTED_BY="default.target"
    SERVICE_FILE="${SERVICE_DIR}/${SERVICE_NAME}.service"
fi

# ── Generar archivo de servicio ─────────────────────────────────────────────
echo "=============================================="
echo "  JarvisLocal – Instalación del servicio"
echo "=============================================="
echo ""
echo "Modo:        ${MODE}"
echo "Directorio:  ${SCRIPT_DIR}"
echo "Entorno:     ${VENV_DIR}"
echo "Ejecutable:  ${EXECUTABLE}"
if [[ "${MODE}" == "system" ]]; then
    echo "Usuario:     ${SERVICE_USER}"
    echo "Grupo:       ${SERVICE_GROUP}"
fi
echo "Destino:     ${SERVICE_FILE}"
echo ""

mkdir -p "${SERVICE_DIR}"

# Copiamos la plantilla y sustituimos placeholders
sed -e "s|##PROJECT_DIR##|${SCRIPT_DIR}|g" \
    -e "s|##VENV_DIR##|${VENV_DIR}|g" \
    -e "s|##EXECUTABLE##|${EXECUTABLE}|g" \
    -e "s|##WANTED_BY##|${WANTED_BY}|g" \
    "${SERVICE_TEMPLATE}" > "${SERVICE_FILE}"

# En servicio de sistema añadimos el usuario/grupo bajo el que correrá
if [[ "${MODE}" == "system" ]]; then
    sed -i "/^\[Service\]/a User=${SERVICE_USER}\nGroup=${SERVICE_GROUP}" "${SERVICE_FILE}"
fi

echo "✓ Archivo de servicio creado."

# ── Recargar systemd y habilitar el servicio ────────────────────────────────
echo ""
echo "[1/3] Recargando daemon de systemd..."
if [[ "${MODE}" == "system" ]]; then
    systemctl daemon-reload
else
    systemctl --user daemon-reload
fi
echo "  ✓ Daemon recargado."

echo ""
echo "[2/3] Habilitando el servicio para que arranque automáticamente..."
if [[ "${MODE}" == "system" ]]; then
    systemctl enable "${SERVICE_NAME}.service"
else
    # Los servicios de usuario persistentes requieren que esté permitido el linger
    if ! loginctl show-user "${USER}" --property=Linger | grep -q "yes"; then
        echo "  ⚠ Aviso: el servicio de usuario no arrancará automáticamente tras un reinicio"
        echo "           hasta que no actives 'linger' para este usuario."
        echo "           Ejecuta manualmente:"
        echo ""
        echo "             sudo loginctl enable-linger ${USER}"
        echo ""
    fi
    systemctl --user enable "${SERVICE_NAME}.service"
fi
echo "  ✓ Servicio habilitado."

echo ""
echo "[3/3] Verificando estado del servicio..."
if [[ "${MODE}" == "system" ]]; then
    systemctl status "${SERVICE_NAME}.service" --no-pager || true
else
    systemctl --user status "${SERVICE_NAME}.service" --no-pager || true
fi

# ── Iniciar ahora (opcional) ────────────────────────────────────────────────
if [[ "${START_NOW}" == true ]]; then
    echo ""
    echo "Iniciando el servicio ahora..."
    if [[ "${MODE}" == "system" ]]; then
        systemctl start "${SERVICE_NAME}.service"
    else
        systemctl --user start "${SERVICE_NAME}.service"
    fi
    echo "  ✓ Servicio iniciado."
fi

echo ""
echo "=============================================="
echo "  Servicio instalado correctamente."
echo ""
if [[ "${MODE}" == "system" ]]; then
    echo "  Comandos de gestión:"
    echo "    sudo systemctl start   ${SERVICE_NAME}"
    echo "    sudo systemctl stop    ${SERVICE_NAME}"
    echo "    sudo systemctl status  ${SERVICE_NAME}"
    echo "    sudo journalctl -u ${SERVICE_NAME} -f"
else
    echo "  Comandos de gestión:"
    echo "    systemctl --user start   ${SERVICE_NAME}"
    echo "    systemctl --user stop    ${SERVICE_NAME}"
    echo "    systemctl --user status  ${SERVICE_NAME}"
    echo "    journalctl --user-unit ${SERVICE_NAME} -f"
fi
echo "=============================================="
