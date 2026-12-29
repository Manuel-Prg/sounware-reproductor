"""Menú contextual compacto de canción (con posicionamiento inteligente anti-desborde) y modal de listas."""

from __future__ import annotations

from typing import Optional, Sequence

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Graphene, Gtk

from soundwave.library.database.database import Song
from soundwave.ui.library.library_dialogs import (
    AddToPlaylistDialog,
    CreatePlaylistDialog,
)


def _make_menu_button(icon_name: str, label_text: str, destructive: bool = False) -> Gtk.Button:
    btn = Gtk.Button()
    btn.set_halign(Gtk.Align.FILL)
    btn.add_css_class("flat")
    btn.add_css_class("song-context-item")
    if destructive:
        btn.add_css_class("destructive-action")

    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    icon = Gtk.Image.new_from_icon_name(icon_name)
    icon.set_pixel_size(16)
    row.append(icon)

    lbl = Gtk.Label(label=label_text, xalign=0.0)
    lbl.set_hexpand(True)
    row.append(lbl)
    btn.set_child(row)
    return btn


class LibraryMenusMixin:
    def open_add_to_playlist_dialog(
        self, songs_or_song: Optional[Song | Sequence[Song]] = None
    ) -> None:
        """Abre el modal centrado para agregar pistas a una lista o crear una nueva."""
        target_songs: list[Song] = []
        if isinstance(songs_or_song, Song):
            target_songs = [songs_or_song]
        elif songs_or_song is not None:
            target_songs = [s for s in songs_or_song if isinstance(s, Song)]
        else:
            # 1. Canción seleccionada en la vista activa o canción en reproducción
            sel_item = (
                self._songs_selection.get_selected_item()
                if hasattr(self, "_songs_selection")
                else None
            )
            if sel_item is not None and getattr(sel_item, "song", None) is not None:
                target_songs = [sel_item.song]
            elif self.player and self.player.get_current_song() is not None:
                target_songs = [self.player.get_current_song()]

        parent = self.get_native()
        if not target_songs:
            # Si no hay pista activa ni seleccionada, abrir directamente Crear Lista
            dialog = CreatePlaylistDialog(parent, self._on_navbar_playlist_created)
            dialog.present()
            return

        def on_playlist_updated(_msg: str):
            if hasattr(self, "_views_dirty"):
                self._views_dirty.add("playlists")
            if getattr(self, "_current_view_id", "") == "playlists":
                self._populate_playlists()
            elif getattr(self, "_current_playlist_id", None) is not None:
                for pl in self.db.get_playlists():
                    if pl.id == self._current_playlist_id:
                        self._show_playlist_songs(pl)
                        break
            if parent and hasattr(parent, "_refresh_sidebar_counts"):
                parent._refresh_sidebar_counts()

        dlg = AddToPlaylistDialog(parent, self.db, target_songs, on_changed=on_playlist_updated)
        dlg.present()

    def _on_navbar_playlist_created(self, name: str) -> None:
        self.db.create_playlist(name)
        if hasattr(self, "_views_dirty"):
            self._views_dirty.add("playlists")
        self.add_toast(Adw.Toast.new(f"Lista «{name}» creada"))
        if getattr(self, "_current_view_id", "") == "playlists":
            self._populate_playlists()
        parent = self.get_native()
        if parent and hasattr(parent, "_refresh_sidebar_counts"):
            parent._refresh_sidebar_counts()

    def _show_song_menu(self, btn: Gtk.Widget, song: Song) -> None:
        popover = Gtk.Popover()
        popover.set_parent(btn)
        popover.set_has_arrow(True)
        popover.set_autohide(True)

        # Si el botón está en el tercio inferior de la ventana, abrir hacia ARRIBA para no salir de la pestaña
        native = self.get_native()
        if native is not None and btn.get_mapped():
            ok, pt = btn.compute_point(native, Graphene.Point().init(0.0, 0.0))
            win_h = native.get_height()
            if ok and win_h > 0 and pt.y > (win_h * 0.62):
                popover.set_position(Gtk.PositionType.TOP)
            else:
                popover.set_position(Gtk.PositionType.BOTTOM)

        popover.connect("closed", lambda p: p.unparent())

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        box.add_css_class("song-context-box")
        box.set_size_request(236, -1)

        play_next_btn = _make_menu_button("media-skip-forward-symbolic", "Reproducir a continuación")
        play_next_btn.connect(
            "clicked",
            lambda _b: (
                self.player.play_next(song),
                self.add_toast(Adw.Toast.new(f"«{song.display_title}» sonará a continuación")),
                popover.popdown(),
            ),
        )
        box.append(play_next_btn)

        add_queue_btn = _make_menu_button("list-add-symbolic", "Añadir a la cola")
        add_queue_btn.connect(
            "clicked",
            lambda _b: (
                self.player.add_to_queue(song),
                self.add_toast(Adw.Toast.new(f"Añadida «{song.display_title}» a la cola")),
                popover.popdown(),
            ),
        )
        box.append(add_queue_btn)

        sep1 = Gtk.Separator()
        sep1.set_margin_top(3)
        sep1.set_margin_bottom(3)
        box.append(sep1)

        add_pl_btn = _make_menu_button("playlist-symbolic", "Agregar a lista…")
        add_pl_btn.connect(
            "clicked",
            lambda _b: (popover.popdown(), self.open_add_to_playlist_dialog(song)),
        )
        box.append(add_pl_btn)

        # Acciones contextuales extra cuando estamos dentro de una lista de reproducción
        cur_pid = getattr(self, "_current_playlist_id", None)
        if cur_pid is not None and hasattr(self, "move_playlist_song"):
            sep2 = Gtk.Separator()
            sep2.set_margin_top(3)
            sep2.set_margin_bottom(3)
            box.append(sep2)

            up_btn = _make_menu_button("go-up-symbolic", "Subir posición")
            up_btn.connect(
                "clicked",
                lambda _b: (popover.popdown(), self.move_playlist_song(song.id, -1)),
            )
            box.append(up_btn)

            down_btn = _make_menu_button("go-down-symbolic", "Bajar posición")
            down_btn.connect(
                "clicked",
                lambda _b: (popover.popdown(), self.move_playlist_song(song.id, 1)),
            )
            box.append(down_btn)

            rm_btn = _make_menu_button("user-trash-symbolic", "Quitar de esta lista", destructive=True)
            rm_btn.connect(
                "clicked",
                lambda _b: (popover.popdown(), self.remove_song_from_active_playlist(song.id)),
            )
            box.append(rm_btn)

        popover.set_child(box)
        popover.popup()

    def add_toast(self, toast) -> None:
        if isinstance(toast, str):
            toast = Adw.Toast.new(toast)
        self._toast_overlay.add_toast(toast)
