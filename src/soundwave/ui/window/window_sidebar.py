"""Mixin de compatibilidad para navegación superior (reemplaza el antiguo menú lateral desplegable)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional


class WindowSidebarMixin:
    """Mantiene métodos públicos compatibles delegando el estado a la nueva barra superior."""

    def set_sidebar_artwork_from_path(self, _art_path: Optional[Path]) -> None:
        return None
