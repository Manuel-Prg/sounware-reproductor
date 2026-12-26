#!/usr/bin/env bash
set -euo pipefail

APP_NAME="Soundwave"
APP_ID="io.github.manuelprz.Soundwave"
BUILD_DIR="$(pwd)/build-appimage"
APPDIR="${BUILD_DIR}/AppDir"

rm -rf "${BUILD_DIR}"
mkdir -p "${APPDIR}/usr/bin" "${APPDIR}/usr/lib" "${APPDIR}/usr/share/applications"
mkdir -p "${APPDIR}/usr/share/icons/hicolor/256x256/apps"
mkdir -p "${APPDIR}/usr/share/icons/hicolor/512x512/apps"
mkdir -p "${APPDIR}/usr/share/soundwave"

# 1. Descargar linuxdeploy
wget -q -O "${BUILD_DIR}/linuxdeploy" \
  "https://github.com/linuxdeploy/linuxdeploy/releases/download/continuous/linuxdeploy-x86_64.AppImage"
chmod +x "${BUILD_DIR}/linuxdeploy"

# 2. Copiar código fuente, directorio data y crear venv
cp -r src/soundwave "${APPDIR}/usr/bin/soundwave"
cp -r data "${APPDIR}/usr/share/soundwave/data"
cp -r data "${APPDIR}/usr/bin/soundwave/data"

python3 -m venv "${APPDIR}/usr/python"
"${APPDIR}/usr/python/bin/pip" install mutagen pydbus dbus-python PyGObject requests --no-cache-dir

# 2b. Compilar e integrar el backend nativo en Rust (soundwave_core) si cargo está disponible
if command -v cargo >/dev/null 2>&1; then
    echo "Compilando soundwave_core (Rust) para AppImage..."
    "${APPDIR}/usr/python/bin/pip" install maturin --no-cache-dir
    PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1 "${APPDIR}/usr/python/bin/pip" install ./rust/soundwave_core --no-build-isolation --no-cache-dir
else
    echo "Aviso: 'cargo' no encontrado; el AppImage usará el backend Python de respaldo."
fi

# 3. Desktop file e íconos (requeridos por linuxdeploy y KDE Plasma/freedesktop)
cat > "${APPDIR}/usr/share/applications/${APP_ID}.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=${APP_NAME}
Comment=Reproductor de música moderno para Linux
Exec=soundwave
Icon=${APP_ID}
Categories=AudioVideo;Audio;Music;Player;
MimeType=audio/mpeg;audio/flac;audio/ogg;audio/x-m4a;audio/wav;audio/aac;audio/opus;
Terminal=false
StartupNotify=true
StartupWMClass=${APP_ID}
EOF

# Copiar íconos en temas de sistema hicolor y directorio raíz de AppDir
cp data/icons/icono-light-256.png "${APPDIR}/usr/share/icons/hicolor/256x256/apps/${APP_ID}.png"
cp data/icons/icono-dark.png "${APPDIR}/usr/share/icons/hicolor/512x512/apps/${APP_ID}.png"
cp data/icons/icono-light-256.png "${APPDIR}/${APP_ID}.png"
cp data/icons/icono-light-256.png "${APPDIR}/.DirIcon"

# 4. AppRun: arranca el venv y carga las libs y datos empaquetados
cat > "${APPDIR}/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "${0}")")"
export LD_LIBRARY_PATH="${HERE}/usr/lib:${LD_LIBRARY_PATH:-}"
export GI_TYPELIB_PATH="${HERE}/usr/lib/girepository-1.0"
export PYTHONPATH="${HERE}/usr/bin:${PYTHONPATH:-}"
export SOUNDWAVE_DATA_DIR="${HERE}/usr/share/soundwave/data"
export XDG_DATA_DIRS="${HERE}/usr/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"

# Ajustar backend/renderer según el entorno gráfico en Wayland (respetando variables definidas por el usuario)
DESKTOP_ENV="${XDG_CURRENT_DESKTOP:-}"
if [ "${XDG_SESSION_TYPE:-}" = "wayland" ]; then
    if [[ "${DESKTOP_ENV}" =~ (niri|Niri) ]] || [ -n "${NIRI_SOCKET:-}" ]; then
        export GDK_BACKEND="${GDK_BACKEND:-wayland}"
        export GSK_RENDERER="${GSK_RENDERER:-gl}"
    elif [[ "${DESKTOP_ENV}" =~ (GNOME|gnome|Unity|Pantheon) ]]; then
        export GDK_BACKEND="${GDK_BACKEND:-wayland}"
    elif [[ "${DESKTOP_ENV}" =~ (KDE|plasma|Plasma|Hyprland|hyprland|sway|Sway|qtile|Qtile) ]]; then
        export GDK_BACKEND="${GDK_BACKEND:-x11}"
    fi
fi

exec "${HERE}/usr/python/bin/python3" -m soundwave "$@"
EOF
chmod +x "${APPDIR}/AppRun"

export GST_PLUGIN_PATH="${APPDIR}/usr/lib/gstreamer-1.0"
export GST_PLUGIN_SYSTEM_PATH_1_0="${APPDIR}/usr/lib/gstreamer-1.0"

# 5. Eliminar AppImage anterior para evitar conflictos de versiones
rm -f "$(pwd)"/Soundwave-*.AppImage "$(pwd)"/build-appimage/Soundwave-*.AppImage 2>/dev/null || true

# 6. linuxdeploy detecta y empaqueta las dependencias automáticamente
export ARCH=x86_64
"${BUILD_DIR}/linuxdeploy" \
  --appdir "${APPDIR}" \
  --desktop-file "${APPDIR}/usr/share/applications/${APP_ID}.desktop" \
  --icon-file "${APPDIR}/usr/share/icons/hicolor/256x256/apps/${APP_ID}.png" \
  --output appimage

# Mover el AppImage generado al directorio build para mantener el proyecto ordenado
mv -f "$(pwd)"/Soundwave-*.AppImage "${BUILD_DIR}/" 2>/dev/null || true
echo "AppImage generado en ${BUILD_DIR}/"