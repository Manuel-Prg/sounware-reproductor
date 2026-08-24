#!/usr/bin/env bash
set -e

PLASMOID_DIR="plasmoid/org.soundwave.player"
PLUGIN_ID="org.soundwave.player"

echo "📦 Instalando/Actualizando Soundwave Plasmoid para KDE Plasma 6..."

# Clear all QML and Plasmashell caches
rm -rf ~/.cache/qmlcache/* ~/.cache/plasmashell* 2>/dev/null || true

if command -v kpackagetool6 &> /dev/null; then
    # Remove existing package if present to ensure clean reinstall
    kpackagetool6 --remove "$PLUGIN_ID" -t Plasma/Applet 2>/dev/null || true

    echo "✨ Instalando Plasmoid..."
    kpackagetool6 --install "$PLASMOID_DIR" -t Plasma/Applet
else
    echo "⚙️  kpackagetool6 no encontrado. Instalando mediante copia directa a ~/.local/share/plasma/plasmoids/..."
    DEST_DIR="$HOME/.local/share/plasma/plasmoids/$PLUGIN_ID"
    mkdir -p "$HOME/.local/share/plasma/plasmoids"
    rm -rf "$DEST_DIR"
    cp -r "$PLASMOID_DIR" "$DEST_DIR"
fi

echo "✅ Soundwave Plasmoid instalado correctamente."
echo "🔄 Actualizando el servicio Plasmashell..."
systemctl --user restart plasma-plasmashell.service 2>/dev/null || (kstart plasmashell &)
echo "🚀 Plasmashell actualizado."
echo "💡 Si tenías el widget guardado en el panel, vuelve a añadir 'Soundwave' desde 'Añadir Widgets' en KDE."
