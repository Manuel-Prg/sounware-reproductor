import os
import shutil
import subprocess
from pathlib import Path
from typing import Tuple


def find_plasmoid_source_dir() -> Path:
    """Busca el directorio org.soundwave.player dentro del proyecto o paquete."""
    cur_file = Path(__file__).resolve()
    candidates = [
        cur_file.parents[3] / "plasmoid" / "org.soundwave.player",
        cur_file.parents[3] / "plasmoid",
        cur_file.parents[2] / "plasmoid" / "org.soundwave.player",
        cur_file.parents[1] / "plasmoid" / "org.soundwave.player",
        Path.home() / ".local/share/soundwave/plasmoid/org.soundwave.player",
    ]
    for c in candidates:
        if c.exists() and (c / "metadata.json").exists():
            return c
    return cur_file.parents[3] / "plasmoid" / "org.soundwave.player"


def install_plasmoid() -> Tuple[bool, str]:
    """
    Instala o actualiza el Plasmoid de Soundwave en KDE Plasma 6.
    Intenta kpackagetool6 primeramente, y fallback a copia directa en ~/.local/share/plasma/plasmoids.
    """
    src_dir = find_plasmoid_source_dir()
    if not src_dir.exists() or not (src_dir / "metadata.json").exists():
        return False, f"No se encontró la carpeta del plasmoid en {src_dir}"

    dest_dir = Path.home() / ".local/share/plasma/plasmoids/org.soundwave.player"

    success = False
    details = []

    # 1. Intentar kpackagetool6 si está disponible
    kpackage = shutil.which("kpackagetool6")
    if kpackage:
        try:
            # Eliminar versión previa silenciosamente
            subprocess.run([kpackage, "--remove", "org.soundwave.player", "-t", "Plasma/Applet"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            res = subprocess.run([kpackage, "--install", str(src_dir), "-t", "Plasma/Applet"],
                                 capture_output=True, text=True)
            if res.returncode == 0:
                success = True
                details.append("Instalado mediante kpackagetool6.")
            else:
                details.append(f"kpackagetool6 falló: {res.stderr.strip()}")
        except Exception as e:
            details.append(f"Excepción en kpackagetool6: {e}")

    # 2. Fallback: Copia directa de la carpeta a ~/.local/share/plasma/plasmoids
    if not success:
        try:
            dest_dir.parent.mkdir(parents=True, exist_ok=True)
            if dest_dir.exists():
                shutil.rmtree(dest_dir)
            shutil.copytree(src_dir, dest_dir)
            success = True
            details.append("Instalado mediante copia directa a ~/.local/share/plasma/plasmoids/.")
        except Exception as e:
            return False, f"Error copiando plasmoid: {e}"

    # 3. Limpiar la caché de QML y Plasmashell para asegurar recarga
    try:
        cache_dir = Path.home() / ".cache"
        qml_cache = cache_dir / "qmlcache"
        if qml_cache.exists():
            shutil.rmtree(qml_cache, ignore_errors=True)
        for p in cache_dir.glob("plasmashell*"):
            if p.is_file():
                p.unlink(missing_ok=True)
            elif p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
    except Exception as e:
        print(f"[PlasmoidInstaller] Aviso limpiando caché: {e}")

    # 4. Refrescar servicio Plasmashell si está activo
    try:
        if shutil.which("systemctl"):
            subprocess.run(["systemctl", "--user", "restart", "plasma-plasmashell.service"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

    return True, " ".join(details)
