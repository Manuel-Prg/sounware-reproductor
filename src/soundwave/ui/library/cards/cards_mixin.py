import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, Gio, Gdk, GObject

from pathlib import Path
from typing import Optional

from soundwave.library.database.database import Song, UNKNOWN_ARTIST, NO_GENRE
from soundwave.library.metadata.album_art import get_art_path, CACHE_DIR as ART_CACHE_DIR
from .song_row import build_song_row_widget
from .album_card import build_album_card_widget, build_album_list_row_widget, prompt_custom_cover_dialog
from .artist_card import build_artist_card_widget
from .genre_card import build_genre_card_widget


class LibraryCardsMixin:
    """Mixin que proporciona generadores de widgets para canciones, álbumes, artistas y géneros."""

    def _build_song_row(self, song: Song, playlist_id: Optional[int] = None) -> Adw.ActionRow:
        return build_song_row_widget(self, song, playlist_id)

    def _build_album_card(self, album: dict) -> Gtk.Box:
        return build_album_card_widget(self, album)

    def _build_album_list_row(self, album: dict) -> Gtk.ListBoxRow:
        return build_album_list_row_widget(self, album)

    def _build_artist_card(self, artist: dict) -> Gtk.Box:
        return build_artist_card_widget(self, artist)

    def _build_genre_card(self, g: dict) -> Gtk.Widget:
        return build_genre_card_widget(self, g)

    def _prompt_custom_cover(self, album: dict):
        prompt_custom_cover_dialog(self, album)
