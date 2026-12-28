"""Pruebas de arquitectura modular, búsqueda y validación CSS de Ajustes."""

from __future__ import annotations

from pathlib import Path
import unittest

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from soundwave.ui.settings import (
    AboutPage,
    AppearancePage,
    ConnectionsPage,
    LibraryPage,
    PlaybackPage,
    SettingsDialog,
    ShortcutsPage,
    SyncPage,
)
from soundwave.ui.settings.styles import SETTINGS_CSS
from soundwave.ui.settings.widgets import ACCENT_COLORS, NAV_ITEMS, filter_nav_keys


class TestSettingsModularArchitecture(unittest.TestCase):
    def test_settings_facade_and_page_classes(self):
        self.assertTrue(issubclass(SettingsDialog, Adw.Window))
        pages = (
            AppearancePage,
            PlaybackPage,
            LibraryPage,
            SyncPage,
            ConnectionsPage,
            ShortcutsPage,
            AboutPage,
        )
        for cls in pages:
            self.assertTrue(issubclass(cls, Adw.PreferencesPage), cls.__name__)
        self.assertEqual(len(NAV_ITEMS), 7)
        self.assertEqual(len(ACCENT_COLORS), 8)

    def test_settings_search_filtering(self):
        self.assertEqual(len(filter_nav_keys("")), 7)
        self.assertEqual(filter_nav_keys("replaygain"), ["playback"])
        self.assertEqual(filter_nav_keys("acento"), ["appearance"])
        self.assertEqual(filter_nav_keys("m3u8"), ["library"])
        self.assertEqual(filter_nav_keys("webdav"), ["sync"])
        self.assertEqual(filter_nav_keys("last.fm"), ["connections"])
        self.assertEqual(filter_nav_keys("teclado"), ["shortcuts"])
        self.assertEqual(filter_nav_keys("ko-fi"), ["about"])
        self.assertEqual(filter_nav_keys("sin-resultado-xyz"), [])

    def test_settings_css_parses_cleanly_in_gtk4(self):
        errors: list[str] = []
        provider = Gtk.CssProvider()
        provider.connect(
            "parsing-error",
            lambda _p, _sec, err: errors.append(str(err)),
        )
        provider.load_from_string(SETTINGS_CSS)
        self.assertEqual(errors, [], f"Errores CSS en SETTINGS_CSS: {errors}")

    def test_settings_modules_stay_within_line_budget(self):
        settings_dir = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "soundwave"
            / "ui"
            / "settings"
        )
        self.assertFalse(
            (settings_dir / "general_page.py").exists(),
            "El monolito general_page.py no debe existir tras la modularización",
        )
        py_files = list(settings_dir.glob("*.py"))
        self.assertGreaterEqual(len(py_files), 11)
        for py_file in py_files:
            lines = len(py_file.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(
                lines,
                320,
                f"{py_file.name} excede el presupuesto modular ({lines} > 320 líneas)",
            )


if __name__ == "__main__":
    unittest.main()
