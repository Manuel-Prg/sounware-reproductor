"""Diálogos modales rediseñados (Libadwaita Glassmorphism) para crear, gestionar y exportar listas."""

from __future__ import annotations

from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from soundwave.ui.library.add_to_playlist_dialog import (
    AddToPlaylistDialog,
    add_escape_close,
    build_playlist_mini_badge,
)

__all__ = ["AddToPlaylistDialog", "CreatePlaylistDialog", "ExportPlaylistDialog"]


class CreatePlaylistDialog(Adw.Window):
    """Modal estilizado para crear una nueva lista de reproducción."""

    def __init__(self, parent_window, callback: Callable[[str], None]):
        super().__init__(transient_for=parent_window, modal=True)
        self.set_title("Nueva lista de reproducción")
        self.set_default_size(400, 230)
        self.set_resizable(False)
        self.callback = callback
        add_escape_close(self)

        toolbar_view = Adw.ToolbarView()
        self.set_content(toolbar_view)

        header = Adw.HeaderBar()
        header.add_css_class("green-deck-header")
        toolbar_view.add_top_bar(header)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        body.set_margin_start(22)
        body.set_margin_end(22)
        body.set_margin_top(16)
        body.set_margin_bottom(20)

        hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        hero.append(build_playlist_mini_badge("Soundwave", size=40))

        hero_txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        hero_txt.set_valign(Gtk.Align.CENTER)
        t_lbl = Gtk.Label(label="Organiza tu colección", xalign=0)
        t_lbl.add_css_class("heading")
        s_lbl = Gtk.Label(label="Elige un nombre descriptivo para tu nueva lista", xalign=0)
        s_lbl.add_css_class("caption")
        s_lbl.add_css_class("dim-label")
        hero_txt.append(t_lbl)
        hero_txt.append(s_lbl)
        hero.append(hero_txt)
        body.append(hero)

        self.entry = Gtk.Entry()
        self.entry.add_css_class("playlist-modal-entry")
        self.entry.set_placeholder_text("Ej. Favoritas de rock, Para programar…")
        self.entry.connect("activate", lambda _e: self._on_create())
        self.entry.connect("changed", self._on_text_changed)
        body.append(self.entry)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_box.set_halign(Gtk.Align.END)
        btn_box.set_margin_top(4)

        cancel_btn = Gtk.Button(label="Cancelar")
        cancel_btn.add_css_class("eq-chip-btn")
        cancel_btn.connect("clicked", lambda _b: self.close())
        btn_box.append(cancel_btn)

        self.create_btn = Gtk.Button(label="Crear lista")
        self.create_btn.add_css_class("eq-save-primary-btn")
        self.create_btn.set_sensitive(False)
        self.create_btn.connect("clicked", lambda _b: self._on_create())
        btn_box.append(self.create_btn)

        body.append(btn_box)
        toolbar_view.set_content(body)

    def _on_text_changed(self, entry: Gtk.Entry) -> None:
        self.create_btn.set_sensitive(bool(entry.get_text().strip()))

    def _on_create(self) -> None:
        name = self.entry.get_text().strip()
        if name:
            self.callback(name)
            self.close()


class ExportPlaylistDialog(Adw.Window):
    """Modal estilizado para elegir qué lista exportar a M3U8/PLS."""

    def __init__(self, parent_window, playlists, callback):
        super().__init__(transient_for=parent_window, modal=True)
        self.set_title("Exportar lista de reproducción")
        self.set_default_size(390, 210)
        self.set_resizable(False)
        self.playlists = playlists
        self.callback = callback
        add_escape_close(self)

        toolbar_view = Adw.ToolbarView()
        self.set_content(toolbar_view)

        header = Adw.HeaderBar()
        header.add_css_class("green-deck-header")
        toolbar_view.add_top_bar(header)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.set_margin_start(22)
        box.set_margin_end(22)
        box.set_margin_top(16)
        box.set_margin_bottom(20)

        label = Gtk.Label(label="Selecciona la lista que deseas exportar:", xalign=0)
        label.add_css_class("heading")
        box.append(label)

        names = [pl.name for pl in playlists]
        self.dropdown = Gtk.DropDown(model=Gtk.StringList.new(names))
        box.append(self.dropdown)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_box.set_halign(Gtk.Align.END)

        cancel_btn = Gtk.Button(label="Cancelar")
        cancel_btn.add_css_class("eq-chip-btn")
        cancel_btn.connect("clicked", lambda _b: self.close())
        btn_box.append(cancel_btn)

        export_btn = Gtk.Button(label="Exportar…")
        export_btn.add_css_class("eq-save-primary-btn")
        export_btn.connect("clicked", lambda _b: self._on_export())
        btn_box.append(export_btn)

        box.append(btn_box)
        toolbar_view.set_content(box)

    def _on_export(self) -> None:
        selected_idx = self.dropdown.get_selected()
        if 0 <= selected_idx < len(self.playlists):
            self.callback(self.playlists[selected_idx])
        self.close()
