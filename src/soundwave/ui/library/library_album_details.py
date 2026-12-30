"""Pestaña rediseñada de detalle de Álbum, Artista y Género con portada cuadrada, pistas numeradas y acciones."""

from __future__ import annotations

import random

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Adw, Gdk, GdkPixbuf, GLib, Gtk, Pango

from soundwave.library.database.database import Song, UNKNOWN_ALBUM, UNKNOWN_ARTIST
from soundwave.ui.components.art_cache import load_representative_art_texture
from soundwave.ui.components.utils import clear_container


def _format_collection_duration(songs: list[Song]) -> str:
    total_sec = int(sum(s.duration for s in songs if s.duration))
    mins, secs = divmod(total_sec, 60)
    hrs, mins = divmod(mins, 60)
    if hrs > 0:
        return f"{hrs} h {mins} min"
    return f"{mins} min {secs} s"


class LibraryAlbumDetailsMixin:
    def _build_album_details_view(self):
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(1040)
        clamp.set_tightening_threshold(760)

        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        main_box.set_margin_start(24)
        main_box.set_margin_end(24)
        main_box.set_margin_top(20)
        main_box.set_margin_bottom(56)

        # Hero Header Card con portada cuadrada redondeada (156x156)
        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=24)
        header_box.set_css_classes(["album-details-hero"])
        self._album_hero_box = header_box

        self._album_cover_clip = Gtk.Box()
        self._album_cover_clip.add_css_class("album-details-cover")
        self._album_cover_clip.set_overflow(Gtk.Overflow.HIDDEN)
        self._album_cover_clip.set_size_request(156, 156)
        self._album_cover_clip.set_halign(Gtk.Align.START)
        self._album_cover_clip.set_valign(Gtk.Align.CENTER)

        self._album_cover_pic = Gtk.Picture()
        self._album_cover_pic.set_size_request(156, 156)
        self._album_cover_pic.set_can_shrink(True)
        self._album_cover_pic.set_content_fit(Gtk.ContentFit.COVER)
        self._album_cover_clip.append(self._album_cover_pic)

        self._album_cover_fallback = Gtk.Label(label="♪")
        self._album_cover_fallback.add_css_class("album-details-cover-fallback")
        self._album_cover_fallback.set_size_request(156, 156)
        self._album_cover_fallback.set_halign(Gtk.Align.FILL)
        self._album_cover_fallback.set_valign(Gtk.Align.FILL)
        self._album_cover_fallback.set_visible(False)
        self._album_cover_clip.append(self._album_cover_fallback)
        header_box.append(self._album_cover_clip)

        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        info_box.set_valign(Gtk.Align.CENTER)
        info_box.set_hexpand(True)

        self._album_details_type_label = Gtk.Label(label="ÁLBUM", xalign=0)
        self._album_details_type_label.add_css_class("album-details-type")
        info_box.append(self._album_details_type_label)

        self._album_details_title = Gtk.Label(label="", xalign=0)
        self._album_details_title.set_wrap(True)
        self._album_details_title.set_ellipsize(Pango.EllipsizeMode.END)
        self._album_details_title.set_lines(2)
        self._album_details_title.add_css_class("album-details-title")
        info_box.append(self._album_details_title)

        self._album_details_artist = Gtk.Label(label="", xalign=0)
        self._album_details_artist.add_css_class("album-details-artist")
        info_box.append(self._album_details_artist)

        self._album_details_meta = Gtk.Label(label="", xalign=0)
        self._album_details_meta.add_css_class("album-details-meta")
        info_box.append(self._album_details_meta)

        buttons_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        buttons_box.set_margin_top(10)

        play_btn = Gtk.Button()
        play_btn.add_css_class("eq-save-primary-btn")
        play_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        play_inner.append(Gtk.Image.new_from_icon_name("media-playback-start-symbolic"))
        play_inner.append(Gtk.Label(label="Reproducir"))
        play_btn.set_child(play_inner)
        play_btn.connect("clicked", self._on_album_details_play_clicked)
        buttons_box.append(play_btn)

        shuffle_btn = Gtk.Button()
        shuffle_btn.add_css_class("eq-chip-btn")
        shuf_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        shuf_inner.append(Gtk.Image.new_from_icon_name("media-playlist-shuffle-symbolic"))
        shuf_inner.append(Gtk.Label(label="Aleatorio"))
        shuffle_btn.set_child(shuf_inner)
        shuffle_btn.connect("clicked", self._on_album_details_shuffle_clicked)
        buttons_box.append(shuffle_btn)

        add_pl_btn = Gtk.Button()
        add_pl_btn.add_css_class("eq-chip-btn")
        pl_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        pl_inner.append(Gtk.Image.new_from_icon_name("list-add-symbolic"))
        self._album_add_pl_lbl = Gtk.Label(label="Agregar a lista…")
        pl_inner.append(self._album_add_pl_lbl)
        add_pl_btn.set_child(pl_inner)
        add_pl_btn.set_tooltip_text("Agregar todas las canciones mostradas a una lista")
        add_pl_btn.connect("clicked", self._on_album_details_add_playlist_clicked)
        buttons_box.append(add_pl_btn)

        info_box.append(buttons_box)
        header_box.append(info_box)
        main_box.append(header_box)

        self._album_details_list = Gtk.ListBox()
        self._album_details_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._album_details_list.set_css_classes(["songs-list"])
        self._album_details_list.connect("row-activated", self._on_song_activated)
        main_box.append(self._album_details_list)

        clamp.set_child(main_box)
        scrolled.set_child(clamp)
        self._stack.add_named(scrolled, "album_details")

    def set_album_details_compact(self, is_narrow: bool) -> None:
        if not hasattr(self, "_album_hero_box"):
            return
        self._album_hero_box.set_orientation(
            Gtk.Orientation.VERTICAL if is_narrow else Gtk.Orientation.HORIZONTAL
        )
        self._album_cover_clip.set_halign(
            Gtk.Align.CENTER if is_narrow else Gtk.Align.START
        )
        if hasattr(self, "_album_add_pl_lbl"):
            self._album_add_pl_lbl.set_label("Lista…" if is_narrow else "Agregar a lista…")

    def _populate_detail_view(
        self,
        header_title: str,
        eyebrow: str,
        main_title: str,
        subtitle: str,
        meta_text: str,
        songs: list[Song],
        show_track_numbers: bool = True,
    ) -> None:
        self._previous_view_id = (
            self._current_view_id
            if self._current_view_id not in ("album_details",)
            else getattr(self, "_previous_view_id", "albums")
        )
        self._current_playlist_id = None
        if hasattr(self, "_back_btn"):
            self._back_btn.set_visible(True)
        if hasattr(self, "_sort_btn"):
            self._sort_btn.set_visible(False)

        self._title_label.set_label(header_title)
        self._album_details_type_label.set_label(eyebrow)
        self._album_details_title.set_label(main_title)
        self._album_details_artist.set_label(subtitle)
        self._album_details_artist.set_visible(bool(subtitle))
        self._album_details_meta.set_label(meta_text)

        art_texture = None
        for s in songs:
            art_texture = load_representative_art_texture(
                self.db, s, size=312, preserve_aspect=True
            )
            if art_texture is not None:
                break

        if art_texture is not None:
            self._album_cover_pic.set_paintable(art_texture)
            self._album_cover_pic.set_visible(True)
            self._album_cover_fallback.set_visible(False)
        else:
            self._album_cover_pic.set_paintable(None)
            self._album_cover_pic.set_visible(False)
            initials = (main_title[:2] if main_title else "♪").upper()
            self._album_cover_fallback.set_label(initials)
            self._album_cover_fallback.set_visible(True)

        clear_container(self._album_details_list)
        discs = sorted({int(s.disc_number or 1) for s in songs})
        multi_disc = show_track_numbers and len(discs) > 1
        last_disc = None

        for idx, s in enumerate(songs, start=1):
            cur_disc = int(s.disc_number or 1)
            if multi_disc and cur_disc != last_disc:
                last_disc = cur_disc
                disc_row = Gtk.ListBoxRow()
                disc_row.set_selectable(False)
                disc_row.set_activatable(False)
                d_lbl = Gtk.Label(label=f"DISCO {cur_disc}", xalign=0)
                d_lbl.add_css_class("album-disc-header")
                disc_row.set_child(d_lbl)
                self._album_details_list.append(disc_row)

            row = self._build_song_row(s)
            if show_track_numbers:
                num = s.track_number if (s.track_number and s.track_number > 0) else idx
                num_lbl = Gtk.Label(label=f"{num:02d}")
                num_lbl.add_css_class("song-track-num")
                num_lbl.set_size_request(28, -1)
                num_lbl.set_xalign(0.5)
                row.add_prefix(num_lbl)
            if s.id == self._current_song_id:
                row.add_css_class("now-playing-row")
            self._album_details_list.append(row)

        self._album_details_songs = songs
        self._all_songs = songs
        self._stack.set_visible_child_name("album_details")

    def _show_album_songs(self, album: dict):
        self._show_album_details(album)

    def _show_album_details(self, album: dict):
        songs = self.db.get_songs_by_album(album["album"], album.get("album_artist", ""))
        if not songs:
            return
        album_name = album.get("album", UNKNOWN_ALBUM)
        artist_name = album.get("album_artist", "")
        if (not artist_name or artist_name == UNKNOWN_ARTIST) and songs:
            artist_name = songs[0].display_artist

        count_str = f"{len(songs)} canción" if len(songs) == 1 else f"{len(songs)} canciones"
        year = next((s.year for s in songs if getattr(s, "year", 0)), None)
        dur_str = _format_collection_duration(songs)
        meta = f"{year} · {count_str} · {dur_str}" if year else f"{count_str} · {dur_str}"

        self._populate_detail_view(
            f"Álbum: {album_name}", "ÁLBUM", album_name, artist_name, meta, songs, True
        )

    def _on_album_details_play_clicked(self, _btn):
        songs = getattr(self, "_album_details_songs", None)
        if songs:
            for cb in self._play_song_cbs:
                cb(songs[0], songs)

    def _on_album_details_shuffle_clicked(self, _btn):
        songs = getattr(self, "_album_details_songs", None)
        if songs:
            shuffled = list(songs)
            random.shuffle(shuffled)
            for cb in self._play_song_cbs:
                cb(shuffled[0], shuffled)

    def _on_album_details_add_playlist_clicked(self, _btn):
        songs = getattr(self, "_album_details_songs", None)
        if songs and hasattr(self, "open_add_to_playlist_dialog"):
            self.open_add_to_playlist_dialog(songs)

    def _on_album_clicked(self, album: dict):
        self._show_album_details(album)

    def _on_artist_selected_name(self, artist_name: str):
        songs = self.db.get_songs_by_artist(artist_name)
        if not songs:
            return
        albums = {s.display_album for s in songs if s.display_album}
        alb_str = f"{len(albums)} álbum" if len(albums) == 1 else f"{len(albums)} álbumes"
        cnt_str = f"{len(songs)} canción" if len(songs) == 1 else f"{len(songs)} canciones"
        meta = f"{cnt_str} · {_format_collection_duration(songs)}"
        self._populate_detail_view(
            f"Artista: {artist_name}", "ARTISTA", artist_name, alb_str, meta, songs, False
        )

    def _on_genre_selected(self, genre: str):
        songs = self.db.get_songs_by_genre(genre)
        if not songs:
            return
        cnt_str = f"{len(songs)} canción" if len(songs) == 1 else f"{len(songs)} canciones"
        meta = f"{cnt_str} · {_format_collection_duration(songs)}"
        self._populate_detail_view(
            f"Género: {genre}", "GÉNERO", genre, "", meta, songs, False
        )
