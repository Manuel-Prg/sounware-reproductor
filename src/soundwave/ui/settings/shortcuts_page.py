"""Página de referencia visual de Atajos de Teclado."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from .widgets import SHORTCUT_GROUPS, build_page_hero


class ShortcutsPage(Adw.PreferencesPage):
    def __init__(self, parent_window, settings_dialog):
        super().__init__()
        self.parent_window = parent_window
        self.settings_dialog = settings_dialog

        self.set_title("Atajos de teclado")
        self.set_icon_name("input-keyboard-symbolic")

        self.add(
            build_page_hero(
                "input-keyboard-symbolic",
                "badge-amber",
                "Atajos de teclado",
                "Controla la reproducción, búsqueda, ecualización y paneles sin levantar las manos del teclado.",
            )
        )

        for group_title, entries in SHORTCUT_GROUPS:
            group = Adw.PreferencesGroup()
            group.set_title(group_title)

            for action_label, keys in entries:
                row = Adw.ActionRow()
                row.set_title(action_label)

                keys_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
                keys_box.set_valign(Gtk.Align.CENTER)

                for idx, key_txt in enumerate(keys):
                    if idx > 0:
                        plus = Gtk.Label(label="+")
                        plus.add_css_class("dim-label")
                        keys_box.append(plus)
                    pill = Gtk.Label(label=key_txt)
                    pill.add_css_class("settings-kbd-pill")
                    keys_box.append(pill)

                row.add_suffix(keys_box)
                group.add(row)

            self.add(group)
