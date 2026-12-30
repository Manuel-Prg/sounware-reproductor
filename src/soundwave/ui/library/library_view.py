"""LibraryView — vista principal de la biblioteca musical con navegación superior de 5 pestañas."""

from __future__ import annotations

from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

from soundwave.library.database.database import Database, Song
from soundwave.player.engine import Player
from soundwave.ui.library.library_album_details import LibraryAlbumDetailsMixin
from soundwave.ui.library.library_cards import LibraryCardsMixin
from soundwave.ui.library.library_grid_views import LibraryGridViewsMixin
from soundwave.ui.library.library_menus import LibraryMenusMixin
from soundwave.ui.library.library_playlists import LibraryPlaylistsMixin
from soundwave.ui.library.library_populate import LibraryPopulateMixin
from soundwave.ui.library.library_queue_view import LibraryQueueViewMixin
from soundwave.ui.library.library_smart_view import LibrarySmartViewMixin
from soundwave.ui.library.library_songs_view import LibrarySongsViewMixin
from soundwave.ui.library.library_sorting import LibrarySortingMixin
from soundwave.ui.library.song_object import SongObject
from soundwave.ui.library.songs_filter_bar import SongsFilterBarMixin
from soundwave.ui.library.top_navbar import TopNavHeaderMixin

PlaySongCallback = Callable[[Song, list[Song]], None]
QueueSongCallback = Callable[[Song], None]


class LibraryView(
    Gtk.Box,
    TopNavHeaderMixin,
    SongsFilterBarMixin,
    LibrarySongsViewMixin,
    LibraryQueueViewMixin,
    LibraryPopulateMixin,
    LibrarySmartViewMixin,
    LibraryGridViewsMixin,
    LibraryCardsMixin,
    LibraryPlaylistsMixin,
    LibraryMenusMixin,
    LibrarySortingMixin,
    LibraryAlbumDetailsMixin,
):
    def __init__(self, db: Database, player: Player):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.db = db
        self.player = player
        self.player.connect_queue(self._on_player_queue_changed)

        self._play_song_cbs: list[PlaySongCallback] = []
        self._queue_song_cbs: list[QueueSongCallback] = []
        self._exit_visualizer_cbs: list[Callable[[], None]] = []
        self._current_song_id: Optional[int] = None
        self._all_songs: list[Song] = []
        self._current_view_id: str = "all"

        self._song_sort_criteria = "title"
        self._song_sort_order = "asc"
        self._album_sort_criteria = "album"
        self._album_sort_order = "asc"
        self._current_playlist_id = None
        self._dragged_row = None
        self._playlist_pos_cache: dict = {}
        self._playlist_pos_cache_id = None

        from soundwave.library.config.config import load_settings

        settings = load_settings()
        self._album_view_mode = settings.get("album_view_mode", "circle")

        self._init_songs_filter_state()
        self._build_header()
        self._build_stack()

        self._views_dirty: set[str] = {
            "all",
            "albums",
            "artists",
            "genres",
            "smart",
            "playlists",
        }
        GLib.idle_add(self._initial_load)

    def _build_stack(self):
        self._stack = Gtk.Stack()
        self._stack.set_vexpand(True)
        self._stack.set_hexpand(True)
        self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)

        self._toast_overlay = Adw.ToastOverlay()
        self._toast_overlay.set_child(self._stack)
        self._toast_overlay.set_vexpand(True)
        self._toast_overlay.set_hexpand(True)
        self.append(self._toast_overlay)

        self._build_songs_view()
        self._build_queue_view()
        self._build_albums_view()
        self._build_album_details_view()
        self._build_artists_view()
        self._build_genres_view()
        self._build_search_view()
        self._build_smart_view()
        self._build_playlists_view()
        self._build_visualizer_view()

        self._stack.set_visible_child_name("songs")
        self._update_sort_popover_content()

    def connect_play_song(self, cb: PlaySongCallback):
        self._play_song_cbs.append(cb)

    def connect_queue_song(self, cb: QueueSongCallback):
        self._queue_song_cbs.append(cb)

    def connect_exit_visualizer(self, cb: Callable[[], None]):
        self._exit_visualizer_cbs.append(cb)

    def show_view(self, view_id: str):
        if self._visualizer_view and view_id != "visualizer":
            self._visualizer_view.on_hide()

        self._current_view_id = view_id
        self._current_playlist_id = None
        if self._song_sort_criteria == "playlist":
            self._song_sort_criteria = "title"

        self._header.set_visible(view_id != "visualizer")
        self._back_btn.set_visible(False)
        self._create_playlist_btn.set_visible(view_id == "playlists")
        self._sort_btn.set_visible(view_id in {"all", "albums", "playlists", "smart"})
        self._album_view_mode_btn.set_visible(view_id == "albums")
        self.sync_top_nav_active(view_id)
        self.update_queue_badge(len(self.player.get_queue()))

        self._title_label.set_label(
            {
                "all": "Canciones",
                "queue": "Cola de reproducción",
                "albums": "Álbumes",
                "artists": "Artistas",
                "genres": "Géneros",
                "smart": "Listas Inteligentes",
                "playlists": "Listas de reproducción",
                "visualizer": "Visualizador",
            }.get(view_id, "Soundwave")
        )

        needs_populate = (view_id == "queue") or (view_id in self._views_dirty)
        populate_map = {
            "all": (self._populate_songs, "songs"),
            "albums": (self._populate_albums, "albums"),
            "artists": (self._populate_artists, "artists"),
            "genres": (self._populate_genres, "genres"),
            "smart": (self._populate_smart, "smart"),
            "playlists": (self._populate_playlists, "playlists"),
        }

        if view_id == "all":
            if hasattr(self, "_songs_filter_bar"):
                has_filter = (
                    self._active_smart_filter != "all"
                    or self._active_genre_filter is not None
                )
                self._songs_filter_bar.set_visible(bool(self._all_songs) or has_filter)
            self._songs_empty_add_btn.set_visible(
                self._active_smart_filter == "all" and self._active_genre_filter is None
            )

        if view_id == "queue":
            self._stack.set_visible_child_name("queue")
            if needs_populate:
                GLib.idle_add(self._populate_queue)
        elif view_id == "visualizer":
            self._ensure_visualizer()
            if self._visualizer_view:
                self._visualizer_view.on_show()
            self._stack.set_visible_child_name("visualizer")
        elif view_id in populate_map:
            populate_fn, stack_name = populate_map[view_id]
            self._stack.set_visible_child_name(stack_name)
            if needs_populate:
                self._views_dirty.discard(view_id)
                GLib.idle_add(populate_fn)

        self._update_sort_popover_content()

    def show_search_results(self, results: list[Song]):
        if self._visualizer_view:
            self._visualizer_view.on_hide()
        self._title_label.set_label(f"Resultados: {len(results)}")
        self._current_playlist_id = None
        self._all_songs = results
        self._sort_songs_list()

        self._set_search_empty_state(
            "edit-find-symbolic",
            "Sin resultados",
            "No se encontraron canciones que coincidan con tu búsqueda.",
        )
        self._splice_search_store([SongObject(song) for song in self._all_songs])

        self._stack.set_visible_child_name("search")
        self._sort_btn.set_visible(True)
        self._update_sort_popover_content()

    def refresh(self):
        self._views_dirty = {"all", "albums", "artists", "genres", "smart", "playlists"}
        current = self._current_view_id
        refresh_map = {
            "all": self._populate_songs,
            "albums": self._populate_albums,
            "artists": self._populate_artists,
            "genres": self._populate_genres,
            "smart": self._populate_smart,
            "playlists": self._populate_playlists,
        }
        if current in refresh_map:
            refresh_map[current]()
            self._views_dirty.discard(current)
        self.update_queue_badge(len(self.player.get_queue()))

    def highlight_song(self, song: Optional[Song]):
        self._current_song_id = song.id if song else None
        if self._current_view_id == "queue":
            self._populate_queue()
        else:
            self._update_highlight()

    def _initial_load(self) -> bool:
        self._populate_songs()
        self._views_dirty.discard("all")
        self.update_queue_badge(len(self.player.get_queue()))
        return False

    def _on_back_clicked(self):
        if hasattr(self, "_previous_view_id") and self._previous_view_id:
            self.show_view(self._previous_view_id)

    def _update_highlight(self):
        for store, sel in (
            (self._songs_store, self._songs_selection),
            (self._search_store, self._search_selection),
        ):
            for i in range(store.get_n_items()):
                obj = store.get_item(i)
                if obj and obj.song.id == self._current_song_id:
                    sel.set_selected(i)
                    break
            else:
                sel.set_selected(Gtk.INVALID_LIST_POSITION)

        if hasattr(self, "_album_details_list") and self._album_details_list:
            if self._album_details_list.get_mapped():
                child = self._album_details_list.get_first_child()
                while child:
                    if isinstance(child, Gtk.ListBoxRow) and child.get_parent() == self._album_details_list:
                        if getattr(child, "_song", None) and child._song.id == self._current_song_id:
                            self._album_details_list.select_row(child)
                            break
                    child = child.get_next_sibling()

        if hasattr(self, "_queue_list") and self._queue_list:
            if self._queue_list.get_mapped():
                curr_idx = self.player.get_current_index()
                child = self._queue_list.get_first_child()
                while child:
                    if isinstance(child, Gtk.ListBoxRow) and child.get_parent() == self._queue_list:
                        if getattr(child, "_song", None) and child.get_index() == curr_idx:
                            self._queue_list.select_row(child)
                            break
                    child = child.get_next_sibling()
