"""Paquete modular de la ventana de Ajustes de Soundwave."""

from .about_page import AboutPage
from .appearance_page import AppearancePage
from .connections_page import ConnectionsPage
from .dialog import SettingsDialog
from .library_page import LibraryPage
from .playback_page import PlaybackPage
from .shortcuts_page import ShortcutsPage
from .sync_page import SyncPage

__all__ = [
    "SettingsDialog",
    "AppearancePage",
    "PlaybackPage",
    "LibraryPage",
    "SyncPage",
    "ConnectionsPage",
    "ShortcutsPage",
    "AboutPage",
]
