import os
from pathlib import Path
from typing import Optional

def get_data_dir() -> Path:
    """Retorna la ruta absoluta del directorio 'data' de la aplicación en cualquier entorno."""
    # 1. Variable de entorno implícita o explícita
    env_dir = os.environ.get("SOUNDWAVE_DATA_DIR")
    if env_dir and os.path.isdir(env_dir):
        return Path(env_dir)

    # 2. Si estamos dentro de un AppImage (APPDIR)
    appdir = os.environ.get("APPDIR")
    if appdir:
        candidates = [
            Path(appdir) / "usr" / "share" / "soundwave" / "data",
            Path(appdir) / "usr" / "bin" / "soundwave" / "data",
        ]
        for candidate in candidates:
            if candidate.is_dir():
                return candidate

    # 3. Relativo al paquete soundwave instalado o en ejecución
    package_dir = Path(__file__).resolve().parents[1]  # src/soundwave
    candidates = [
        package_dir / "data",
        package_dir.parent.parent / "data",  # Raíz del repo git (ej. .../sounware-reproductor/data)
        package_dir.parent / "data",
    ]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate

    # 4. Ubicación estándar del sistema en Linux
    system_data = Path("/usr/share/soundwave/data")
    if system_data.is_dir():
        return system_data

    # Fallback por defecto a la raíz del repositorio
    return package_dir.parent.parent / "data"


def get_icon_path(filename: str) -> Path:
    """Retorna la ruta absoluta de un ícono dentro de data/icons/."""
    data_dir = get_data_dir()
    return data_dir / "icons" / filename
