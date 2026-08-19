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

    echo "✅ Soundwave Plasmoid instalado correctamente."
    echo "🔄 Actualizando el servicio Plasmashell..."
    systemctl --user restart plasma-plasmashell.service 2>/dev/null || (kstart plasmashell &)
    echo "🚀 Plasmashell actualizado."
    echo "💡 Si tenías el widget fallido guardado en el panel, remuévelo y vuelve a añadir 'Soundwave' desde 'Añadir Widgets'."
else
    echo "⚠️  kpackagetool6 no se encontró en el sistema. Asegúrate de estar en KDE Plasma 6."
    exit 1
fi
