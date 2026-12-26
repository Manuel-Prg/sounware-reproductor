#!/usr/bin/env bash
set -euo pipefail

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
VENV_DIR="${DIR}/.venv"
MANIFEST="${DIR}/rust/soundwave_core/Cargo.toml"

if ! command -v cargo >/dev/null 2>&1; then
    echo "❌ Error: No se encontró 'cargo' (toolchain de Rust)."
    echo ""
    echo "Instálalo en Fedora con:"
    echo "  sudo dnf install rust cargo"
    echo ""
    echo "O mediante rustup:"
    echo "  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh"
    exit 1
fi

if [ ! -d "${VENV_DIR}" ]; then
    echo "📦 Creando entorno virtual (.venv)..."
    python3 -m venv --system-site-packages "${VENV_DIR}"
fi

if ! "${VENV_DIR}/bin/python" -c "import maturin" >/dev/null 2>&1; then
    echo "📦 Instalando maturin en .venv..."
    "${VENV_DIR}/bin/pip" install --upgrade maturin
fi

echo "🦀 Compilando soundwave_core en modo release (PyO3 abi3)..."
export PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1
VIRTUAL_ENV="${VENV_DIR}" "${VENV_DIR}/bin/maturin" develop --release --manifest-path "${MANIFEST}"

echo "✅ Verificando extensión nativa:"
PYTHONPATH="${DIR}/src" "${VENV_DIR}/bin/python" -c "from soundwave.core.rust_bridge import get_backend_info; print('   Backend activo ->', get_backend_info())"
