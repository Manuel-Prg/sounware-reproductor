#!/bin/bash
# Obtener el directorio absoluto donde reside este script
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# 1. Validar dependencias del sistema
if ! python3 -c "import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1'); gi.require_version('Gst', '1.0'); import dbus" &>/dev/null; then
    echo " Error: Faltan dependencias del sistema o bindings de Python (GTK4, Libadwaita, GStreamer, PyGObject o DBus)."
    echo "Por favor, instala las dependencias necesarias para tu distribución:"
    echo ""
    echo "En Fedora Linux:"
    echo "  sudo dnf install python3-gobject python3-cairo python3-dbus gtk4 libadwaita \\"
    echo "                   gstreamer1-plugins-base gstreamer1-plugins-good \\"
    echo "                   gstreamer1-plugins-bad-free gstreamer1-plugins-ugly-free"
    echo ""
    echo "En Ubuntu/Debian:"
    echo "  sudo apt install python3-gi python3-gi-cairo python3-dbus gir1.2-gtk-4.0 gir1.2-adw-1 \\"
    echo "                   gstreamer1.0-plugins-base gstreamer1.0-plugins-good \\"
    echo "                   gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly \\"
    echo "                   gstreamer1.0-libav"
    echo ""
    exit 1
fi

# 2. Configurar entorno virtual si no existe
if [ ! -d "$DIR/.venv" ]; then
    echo " Configurando el entorno virtual (.venv)..."
    python3 -m venv --system-site-packages "$DIR/.venv"
    if [ $? -ne 0 ]; then
        echo " Error al crear el entorno virtual."
        exit 1
    fi
    echo " Instalando dependencias de Python (mutagen, requests)..."
    "$DIR/.venv/bin/pip" install --upgrade pip
    "$DIR/.venv/bin/pip" install mutagen requests
fi

# 3. Ajustar backend/renderer según el entorno gráfico en Wayland
DESKTOP_ENV="${XDG_CURRENT_DESKTOP:-}"
SESSION_TYPE="${XDG_SESSION_TYPE:-}"
if [ "$SESSION_TYPE" = "wayland" ]; then
    if [[ "$DESKTOP_ENV" =~ (niri|Niri) ]] || [ -n "${NIRI_SOCKET:-}" ]; then
        echo " Detectado Niri en Wayland. Usando Wayland nativo con GSK_RENDERER=gl."
        export GDK_BACKEND="${GDK_BACKEND:-wayland}"
        export GSK_RENDERER="${GSK_RENDERER:-gl}"
    elif [[ "$DESKTOP_ENV" =~ (GNOME|gnome|Unity|Pantheon) ]]; then
        export GDK_BACKEND="${GDK_BACKEND:-wayland}"
    elif [[ "$DESKTOP_ENV" =~ (KDE|plasma|Plasma|Hyprland|hyprland|sway|Sway|qtile|Qtile) ]]; then
        echo " Detectado $DESKTOP_ENV en Wayland. Usando GDK_BACKEND=x11 para evitar problemas de clics en ventanas modales y doble decoración."
        export GDK_BACKEND="${GDK_BACKEND:-x11}"
    fi
fi

# 4. Mostrar estado del backend (Rust nativo vs fallback Python) y ejecutar
PYTHONPATH="$DIR/src" "$DIR/.venv/bin/python" -c "from soundwave.core.rust_bridge import get_backend_info; print(' [Backend]', get_backend_info())"
PYTHONPATH="$DIR/src" "$DIR/.venv/bin/python" -m soundwave "$@"
