"""Gestión visual de listas de reproducción, reordenamiento de pistas y acciones CRUD."""

from __future__ import annotations

import hashlib

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from soundwave.ui.components.utils import clear_container
from soundwave.ui.library.cards.playlist_card import build_playlist_card_widget
from soundwave.ui.library.library_dialogs import CreatePlaylistDialog
from soundwave.ui.library.song_object import SongObject


class LibraryPlaylistsMixin:
    def _build_playlists_view(self):
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self._playlists_flow = Gtk.FlowBox()
        self._playlists_flow.set_max_children_per_line(6)
        self._playlists_flow.set_min_children_per_line(1)
        self._playlists_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self._playlists_flow.set_homogeneous(True)
        self._playlists_flow.set_column_spacing(16)
        self._playlists_flow.set_row_spacing(16)
        self._playlists_flow.set_halign(Gtk.Align.FILL)
        self._playlists_flow.set_valign(Gtk.Align.START)
        self._playlists_flow.add_css_class("playlists-grid")
        scrolled.set_child(self._playlists_flow)

        self._playlists_stack = Gtk.Stack()
        self._playlists_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._playlists_stack.set_vexpand(True)

        self._playlists_empty = Adw.StatusPage()
        self._playlists_empty.set_icon_name("playlist-symbolic")
        self._playlists_empty.set_title("Sin listas de reproducción")
        self._playlists_empty.set_description("Crea tu primera lista para organizar tu música.")

        create_btn = Gtk.Button(label="Crear lista")
        create_btn.add_css_class("suggested-action")
        create_btn.set_halign(Gtk.Align.CENTER)
        create_btn.connect("clicked", lambda _b: self._on_create_playlist_clicked())
        self._playlists_empty.set_child(create_btn)

        self._playlists_stack.add_named(scrolled, "content")
        self._playlists_stack.add_named(self._playlists_empty, "empty")
        self._playlists_stack.set_visible_child_name("content")
        self._stack.add_named(self._playlists_stack, "playlists")

    def _populate_playlists(self):
        clear_container(self._playlists_flow)
        playlists = self.db.get_playlists()

        if not playlists:
            self._playlists_stack.set_visible_child_name("empty")
            return
        self._playlists_stack.set_visible_child_name("content")

        for pl in playlists:
            self._playlists_flow.append(build_playlist_card_widget(self, pl))

    def _resolve_playlist_songs(self, song_ids: list[int]):
        if hasattr(self.db, "get_songs_by_ids"):
            return self.db.get_songs_by_ids(song_ids)
        return [s for sid in song_ids if (s := self.db.get_song(sid)) is not None]

    def _show_playlist_songs(self, plist):
        songs = self._resolve_playlist_songs(plist.song_ids)

        if self._current_view_id == "playlists" and self._current_playlist_id is None:
            self._previous_view_id = "playlists"
        if hasattr(self, "_back_btn"):
            self._back_btn.set_visible(True)
        self._title_label.set_label(f"Lista: {plist.name}")

        self._current_playlist_id = plist.id
        if hasattr(self, "_songs_filter_bar"):
            self._songs_filter_bar.set_visible(False)
        self._playlist_pos_cache = {sid: idx for idx, sid in enumerate(plist.song_ids)}
        self._playlist_pos_cache_id = plist.id
        self._song_sort_criteria = "playlist"
        self._song_sort_order = "asc"
        self._all_songs = list(songs)

        self._set_songs_empty_state(
            "playlist-symbolic",
            "Lista vacía",
            "Usa el botón «+ Lista» del navbar o el menú de cualquier canción para añadir pistas.",
        )
        self._splice_songs_store([SongObject(s) for s in self._all_songs])

        self._stack.set_visible_child_name("songs")
        if hasattr(self, "_sort_btn"):
            self._sort_btn.set_visible(True)
            self._update_sort_popover_content()

    def move_playlist_song(self, song_id: int, delta: int) -> bool:
        """Mueve una canción delta posiciones (-1 subir, +1 bajar) en la lista activa."""
        pid = getattr(self, "_current_playlist_id", None)
        if pid is None or not self._all_songs:
            return False
        cur_idx = next((i for i, s in enumerate(self._all_songs) if s.id == song_id), -1)
        if cur_idx < 0:
            return False
        return self.move_playlist_song_to_index(song_id, cur_idx + delta)

    def move_playlist_song_to_index(self, song_id: int, target_index: int) -> bool:
        """Reubica song_id en target_index dentro de la lista activa y persiste el orden."""
        pid = getattr(self, "_current_playlist_id", None)
        if pid is None or not self._all_songs:
            return False
        cur_idx = next((i for i, s in enumerate(self._all_songs) if s.id == song_id), -1)
        if cur_idx < 0:
            return False
        clamped_idx = max(0, min(len(self._all_songs) - 1, int(target_index)))
        if clamped_idx == cur_idx:
            return False

        # Asegurar orden manual de lista al reordenar
        self._song_sort_criteria = "playlist"
        self._song_sort_order = "asc"

        song = self._all_songs.pop(cur_idx)
        self._all_songs.insert(clamped_idx, song)

        ordered_ids = [s.id for s in self._all_songs if s.id is not None]
        self.db.reorder_playlist(pid, ordered_ids)
        self._playlist_pos_cache = {sid: idx for idx, sid in enumerate(ordered_ids)}
        self._playlist_pos_cache_id = pid
        self._views_dirty.add("playlists")

        self._splice_songs_store([SongObject(s) for s in self._all_songs])
        self._songs_selection.set_selected(clamped_idx)
        return True

    def remove_song_from_active_playlist(self, song_id: int) -> None:
        pid = getattr(self, "_current_playlist_id", None)
        if pid is None:
            return
        self.db.remove_from_playlist(pid, song_id)
        self._all_songs = [s for s in self._all_songs if s.id != song_id]
        ordered_ids = [s.id for s in self._all_songs if s.id is not None]
        self._playlist_pos_cache = {sid: idx for idx, sid in enumerate(ordered_ids)}
        self._views_dirty.add("playlists")
        self._splice_songs_store([SongObject(s) for s in self._all_songs])
        self.add_toast(Adw.Toast.new("Canción quitada de la lista"))

    def _on_playlist_play(self, plist):
        songs = self._resolve_playlist_songs(plist.song_ids)
        if songs:
            for cb in self._play_song_cbs:
                cb(songs[0], songs)

    def _on_create_playlist_clicked(self):
        def on_created(name: str):
            self.db.create_playlist(name)
            self.add_toast(Adw.Toast.new(f"Lista «{name}» creada"))
            self._populate_playlists()
            root = self.get_native()
            if root and hasattr(root, "_refresh_sidebar_counts"):
                root._refresh_sidebar_counts()

        CreatePlaylistDialog(self.get_native(), on_created).present()

    def _create_playlist_and_add_song(self, name: str, song_id: int):
        playlist_id = self.db.create_playlist(name)
        self.db.add_to_playlist(playlist_id, song_id)
        if hasattr(self, "_views_dirty"):
            self._views_dirty.add("playlists")
        self.add_toast(Adw.Toast.new(f"Lista «{name}» creada y canción añadida"))
        if self._current_view_id == "playlists":
            self._populate_playlists()
        root = self.get_native()
        if root and hasattr(root, "_refresh_sidebar_counts"):
            root._refresh_sidebar_counts()
