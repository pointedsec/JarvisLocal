#!/usr/bin/env bash
# install.sh – Instalación rápida y garantizada de JarvisLocal
# Compatible con x86-64 y ARM64 (Orange Pi, Raspberry Pi) en Debian/Ubuntu.
#
# Uso:
#   chmod +x install.sh
#   ./install.sh

set -euo pipefail

PYTHON=${PYTHON:-python3}
VENV_DIR="${VENV_DIR:-.venv}"

echo "=============================================="
echo "  JarvisLocal – Script de instalación"
echo "=============================================="
echo ""

# ── Requisitos del sistema ──────────────────────────────────────────────────
echo "[1/6] Instalando dependencias del sistema..."
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends \
    python3 python3-pip python3-venv \
    portaudio19-dev ffmpeg curl build-essential \
    > /dev/null
echo "  ✓ Dependencias del sistema instaladas."
echo ""

# ── Entorno virtual ─────────────────────────────────────────────────────────
echo "[2/6] Creando entorno virtual en '${VENV_DIR}'..."
"$PYTHON" -m venv "$VENV_DIR"
# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"
pip install --upgrade pip --quiet
echo "  ✓ Entorno virtual listo."
echo ""

# ── Detectar arquitectura ────────────────────────────────────────────────────
ARCH=$(uname -m)
echo "[3/6] Detectando arquitectura: ${ARCH}"

# Intentar instalar onnxruntime (necesario para piper-tts y el backend ONNX
# de openwakeword).  En ARM64 el paquete estándar funciona en pip >= 23.
echo "  → Intentando instalar onnxruntime..."
if pip install "onnxruntime>=1.16.0" --quiet 2>/dev/null; then
    echo "  ✓ onnxruntime instalado correctamente."
    OWW_FRAMEWORK="onnx"
else
    echo "  ⚠ onnxruntime no disponible para esta plataforma."
    echo "    Instalando tflite-runtime como alternativa para openwakeword..."
    pip install tflite-runtime --quiet || true
    echo "  ✓ tflite-runtime instalado (o ya presente)."
    OWW_FRAMEWORK="tflite"
fi
echo ""

# ── Dependencias Python ──────────────────────────────────────────────────────
echo "[4/6] Instalando dependencias Python desde requirements.txt..."
pip install -r requirements.txt --quiet
echo ""
echo "  → Instalando el paquete en modo editable..."
pip install -e . --quiet
echo "  ✓ Paquete instalado."
echo ""

# ── Modelos de openwakeword ──────────────────────────────────────────────────
echo "[5/6] Descargando modelos internos de openwakeword (melspectrogram, etc.)..."
python -c "import openwakeword; openwakeword.utils.download_models()"
echo "  ✓ Modelos de openwakeword descargados."
echo ""

# ── Modelo de voz español ────────────────────────────────────────────────────
echo "[6/6] Descargando modelo Piper TTS en español (si falta)..."
bash download_spanish_model.sh
echo ""

# ── Configurar inference_framework en config.ini ────────────────────────────
if [ -f config.ini ] && [ "$OWW_FRAMEWORK" = "tflite" ]; then
    echo "  → Detectado ARM sin onnxruntime: configurando inference_framework=tflite en config.ini..."
    if grep -q "^inference_framework" config.ini; then
        sed -i "s/^inference_framework.*/inference_framework = tflite/" config.ini
    else
        # Añadir bajo [Models] si no existe la clave
        sed -i '/^\[Models\]/a inference_framework = tflite' config.ini
    fi
    echo "  ✓ config.ini actualizado."
fi
echo ""

echo "=============================================="
echo "  Instalación completada."
echo ""
echo "  Backend de openwakeword: ${OWW_FRAMEWORK}"
echo ""
echo "  Para iniciar el asistente:"
echo "    source ${VENV_DIR}/bin/activate"
echo "    python run.py"
echo "  o bien:"
echo "    ${VENV_DIR}/bin/ollama-voice-assistant"
echo ""
echo "  Recuerda configurar tu API key de Groq en config.ini:"
echo "    groq_api_key = <tu_clave>"
echo "=============================================="
