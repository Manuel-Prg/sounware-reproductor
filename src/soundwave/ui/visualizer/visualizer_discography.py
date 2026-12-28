"""Modal glassmorphic maestro-detalle para la discografía del artista en el visualizador."""

import html
from pathlib import Path
from typing import Optional

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Adw, Pango, Gdk, GdkPixbuf

from soundwave.library.database.database import Song
from soundwave.library.metadata.album_art import get_art_path, CACHE_DIR as ART_CACHE_DIR
from soundwave.ui.components.utils import clear_container


def extract_main_artist(artist_name: str) -> str:
    if not artist_name:
        return ""
    delimiters = [
        " feat.", " feat ", " ft.", " ft ", " featuring ", " FEAT.", " FEAT ", " FT.", " FT ",
        " & ", " / ", " vs.", " vs ", ", ", " Feat.", " Feat "
    ]
    main = artist_name
    for delim in delimiters:
        if delim in main:
            main = main.split(delim)[0]
    return main.strip()


def _clean_text(text: str) -> str:
    if not text:
        return ""
    return html.unescape(text).strip()


def _load_album_thumb_texture(db, songs: list[Song], size: int = 52) -> Optional[Gdk.Texture]:
    rep_song = next((s for s in songs if s.has_embedded_art and s.id is not None), None)
    if rep_song is None:
        rep_song = next((s for s in songs if s.id is not None), None)
    if rep_song is None or rep_song.id is None:
        return None

    art_file: Optional[Path] = None
    for ext in (".jpg", ".png"):
        cand = ART_CACHE_DIR / f"{rep_song.id}{ext}"
        if cand.exists():
            art_file = cand
            break
    if art_file is None:
        try:
            art_file = get_art_path(rep_song.id, db)
        except Exception:
            art_file = None

    if art_file and art_file.exists():
        try:
            pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(art_file), size * 2, size * 2, True)
            if pix:
                return Gdk.Texture.new_for_pixbuf(pix)
        except Exception:
            pass
    return None


def _build_cover_thumb(texture: Optional[Gdk.Texture], size: int = 44, radius_cls: str = "discography-thumb") -> Gtk.Box:
    clip = Gtk.Box()
    clip.add_css_class(radius_cls)
    clip.set_overflow(Gtk.Overflow.HIDDEN)
    clip.set_size_request(size, size)
    clip.set_halign(Gtk.Align.CENTER)
    clip.set_valign(Gtk.Align.CENTER)

    if texture is not None:
        pic = Gtk.Picture.new_for_paintable(texture)
        pic.set_size_request(size, size)
        pic.set_content_fit(Gtk.ContentFit.COVER)
        clip.append(pic)
    else:
        fb = Gtk.Box()
        fb.add_css_class("discography-thumb-fallback")
        fb.set_size_request(size, size)
        fb.set_hexpand(True)
        fb.set_vexpand(True)
        icon = Gtk.Image.new_from_icon_name("media-optical-symbolic")
        icon.set_pixel_size(max(16, size // 2))
        icon.set_halign(Gtk.Align.CENTER)
        icon.set_valign(Gtk.Align.CENTER)
        icon.set_hexpand(True)
        icon.set_vexpand(True)
        fb.append(icon)
        clip.append(fb)
    return clip


def _format_total_duration(songs: list[Song]) -> str:
    total_secs = int(sum(max(0.0, float(s.duration or 0.0)) for s in songs))
    if total_secs <= 0:
        return ""
    mins = total_secs // 60
    if mins >= 60:
        h, m = divmod(mins, 60)
        return f"{h} h {m} min"
    return f"{max(1, mins)} min"


class VisualizerDiscographyMixin:
    def _on_visualizer_key_pressed(self, controller, keyval, keycode, state):
        if keyval == Gdk.KEY_Escape:
            if getattr(self, "_show_discography", False):
                self._close_discography()
                return True
            if hasattr(self, "_emit_close"):
                self._emit_close()
                return True
        return False

    def _close_discography(self):
        self._show_discography = False
        self._discography_revealer.set_reveal_child(False)
        self._discography_revealer.set_visible(False)
        if hasattr(self, "_drawing_area") and self._drawing_area:
            self._drawing_area.queue_draw()

    def _on_artist_clicked(self, gesture, n_press, x, y):
        if not self._current_artist:
            return
        if getattr(self, "_show_discography", False):
            self._close_discography()
            return

        self._show_discography = True
        self._populate_discography()
        self._discography_revealer.set_visible(True)
        self._discography_revealer.set_reveal_child(True)

    def _populate_discography(self):
        clear_container(self._discography_box)

        if not self._current_artist:
            return

        main_artist = _clean_text(extract_main_artist(self._current_artist))
        if not main_artist:
            return

        all_songs = self.db.get_all_songs()
        songs: list[Song] = []
        for s in all_songs:
            s_main = extract_main_artist(s.artist)
            s_album_main = extract_main_artist(s.album_artist)
            if s_main == main_artist or s_album_main == main_artist:
                songs.append(s)

        if not songs:
            return

        songs.sort(key=lambda s: ((s.album or "").lower(), s.disc_number or 1, s.track_number or 0))

        albums: dict[str, list[Song]] = {}
        for s in songs:
            album_name = _clean_text(s.display_album)
            albums.setdefault(album_name, []).append(s)

        # Ordenar álbumes por año (más recientes o cronológico limpio) manteniendo orden alfabético de respaldo
        sorted_albums: list[tuple[str, list[Song]]] = sorted(
            albums.items(),
            key=lambda kv: (
                -(max((x.year or 0) for x in kv[1]) or 0),
                kv[0].lower(),
            ),
        )

        current_song = self._player.get_current_song()
        current_id = current_song.id if current_song else None
        current_album_name = _clean_text(current_song.display_album) if current_song else ""

        num_albums = len(sorted_albums)
        total_songs = len(songs)
        is_multi_album = num_albums > 1

        clamp = Adw.Clamp()
        clamp.set_maximum_size(780 if is_multi_album else 520)
        clamp.set_tightening_threshold(560 if is_multi_album else 400)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.set_css_classes(["discography-modal-card"])
        card.set_size_request(720 if is_multi_album else 460, -1)
        card.set_overflow(Gtk.Overflow.HIDDEN)

        # ── Top Modal Header ──────────────────────────────────────────────────
        top_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        top_header.add_css_class("discography-modal-header")

        avatar_badge = Gtk.Box()
        avatar_badge.add_css_class("discography-artist-badge")
        avatar_badge.set_size_request(36, 36)
        avatar_badge.set_valign(Gtk.Align.CENTER)
        art_icon = Gtk.Image.new_from_icon_name("avatar-default-symbolic")
        art_icon.set_pixel_size(18)
        art_icon.set_halign(Gtk.Align.CENTER)
        art_icon.set_valign(Gtk.Align.CENTER)
        art_icon.set_hexpand(True)
        art_icon.set_vexpand(True)
        avatar_badge.append(art_icon)
        top_header.append(avatar_badge)

        title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        title_col.set_hexpand(True)
        title_col.set_valign(Gtk.Align.CENTER)

        title_lbl = Gtk.Label(label=main_artist)
        title_lbl.add_css_class("discography-header-title")
        title_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        title_lbl.set_xalign(0)
        title_col.append(title_lbl)

        sub_txt = (
            f"{num_albums} álbum{'es' if num_albums != 1 else ''} · "
            f"{total_songs} canción{'es' if total_songs != 1 else ''}"
        )
        sub_lbl = Gtk.Label(label=sub_txt)
        sub_lbl.add_css_class("discography-header-subtitle")
        sub_lbl.set_xalign(0)
        title_col.append(sub_lbl)
        top_header.append(title_col)

        play_all_btn = Gtk.Button()
        play_all_btn.add_css_class("discography-play-pill")
        play_all_btn.set_valign(Gtk.Align.CENTER)
        play_all_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        play_all_inner.append(Gtk.Image.new_from_icon_name("media-playback-start-symbolic"))
        play_all_inner.append(Gtk.Label(label="Reproducir todo"))
        play_all_btn.set_child(play_all_inner)
        play_all_btn.connect("clicked", lambda _b: self._on_disco_song_clicked(songs[0], songs))
        top_header.append(play_all_btn)

        close_btn = Gtk.Button.new_from_icon_name("window-close-symbolic")
        close_btn.set_css_classes(["flat", "circular", "discography-close-btn"])
        close_btn.set_valign(Gtk.Align.CENTER)
        close_btn.set_tooltip_text("Cerrar (Esc)")
        close_btn.connect("clicked", lambda _b: self._close_discography())
        top_header.append(close_btn)

        card.append(top_header)

        # ── Body (Master-Detail for multiple albums, Compact Detail for 1 album)
        body_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        body_row.set_hexpand(True)

        detail_pane = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        detail_pane.set_hexpand(True)
        detail_pane.add_css_class("discography-detail-pane")

        album_textures: dict[str, Optional[Gdk.Texture]] = {
            alb_name: _load_album_thumb_texture(self.db, alb_songs, 52)
            for alb_name, alb_songs in sorted_albums
        }

        def render_album_detail(album_name: str, album_songs: list[Song]):
            clear_container(detail_pane)

            # Album Hero Subheader
            alb_hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            alb_hero.add_css_class("discography-album-hero")

            alb_hero.append(_build_cover_thumb(album_textures.get(album_name), 52, "discography-hero-thumb"))

            alb_meta_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            alb_meta_col.set_hexpand(True)
            alb_meta_col.set_valign(Gtk.Align.CENTER)

            alb_title_lbl = Gtk.Label(label=album_name)
            alb_title_lbl.add_css_class("discography-detail-album-title")
            alb_title_lbl.set_xalign(0)
            alb_title_lbl.set_wrap(True)
            alb_title_lbl.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
            alb_title_lbl.set_lines(2)
            alb_title_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            alb_meta_col.append(alb_title_lbl)

            year_val = max((x.year or 0) for x in album_songs)
            dur_str = _format_total_duration(album_songs)
            meta_parts = []
            if year_val > 0:
                meta_parts.append(str(year_val))
            meta_parts.append(f"{len(album_songs)} pista{'s' if len(album_songs) != 1 else ''}")
            if dur_str:
                meta_parts.append(dur_str)

            alb_sub_lbl = Gtk.Label(label=" · ".join(meta_parts))
            alb_sub_lbl.add_css_class("discography-detail-album-meta")
            alb_sub_lbl.set_xalign(0)
            alb_meta_col.append(alb_sub_lbl)
            alb_hero.append(alb_meta_col)

            if is_multi_album:
                play_alb_btn = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
                play_alb_btn.set_css_classes(["circular", "discography-album-play-btn"])
                play_alb_btn.set_size_request(36, 36)
                play_alb_btn.set_valign(Gtk.Align.CENTER)
                play_alb_btn.set_tooltip_text(f"Reproducir {album_name}")
                play_alb_btn.connect(
                    "clicked",
                    lambda _b, s_list=album_songs: self._on_disco_song_clicked(s_list[0], s_list),
                )
                alb_hero.append(play_alb_btn)

            detail_pane.append(alb_hero)

            # Bounded Scrollable Tracklist (handles 27+ tracks without stretching UI)
            tracks_scroll = Gtk.ScrolledWindow()
            tracks_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            tracks_scroll.set_propagate_natural_height(True)
            tracks_scroll.set_max_content_height(300)
            if is_multi_album or len(album_songs) > 6:
                tracks_scroll.set_min_content_height(min(300, max(180, len(album_songs) * 36)))

            listbox = Gtk.ListBox()
            listbox.set_selection_mode(Gtk.SelectionMode.NONE)
            listbox.add_css_class("discography-listbox")

            distinct_discs = {s.disc_number or 1 for s in album_songs}
            multi_disc = len(distinct_discs) > 1
            last_disc = None

            for idx, s in enumerate(album_songs):
                disc_no = s.disc_number or 1
                if multi_disc and disc_no != last_disc:
                    last_disc = disc_no
                    disc_hdr_row = Gtk.ListBoxRow()
                    disc_hdr_row.set_activatable(False)
                    disc_hdr_row.set_selectable(False)
                    disc_lbl = Gtk.Label(label=f"DISCO {disc_no}")
                    disc_lbl.set_xalign(0)
                    disc_lbl.add_css_class("discography-disc-divider")
                    disc_hdr_row.set_child(disc_lbl)
                    listbox.append(disc_hdr_row)

                song_row = Gtk.ListBoxRow()
                song_row.add_css_class("discography-song-row")
                is_current = s.id == current_id
                if is_current:
                    song_row.add_css_class("discography-song-row-current")

                song_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                song_box.set_margin_top(6)
                song_box.set_margin_bottom(6)
                song_box.set_margin_start(10)
                song_box.set_margin_end(12)

                track_num = s.track_number or (idx + 1)
                if is_current:
                    lead_widget = Gtk.Image.new_from_icon_name("audio-volume-high-symbolic")
                    lead_widget.set_pixel_size(14)
                    lead_widget.set_size_request(24, -1)
                    lead_widget.add_css_class("discography-song-icon-current")
                else:
                    lead_widget = Gtk.Label(label=f"{track_num}")
                    lead_widget.add_css_class("discography-song-number")
                    lead_widget.set_size_request(24, -1)
                    lead_widget.set_xalign(1.0)
                song_box.append(lead_widget)

                clean_title = _clean_text(s.display_title)
                song_lbl = Gtk.Label(label=clean_title)
                song_lbl.set_xalign(0)
                song_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                song_lbl.set_hexpand(True)
                song_lbl.set_tooltip_text(clean_title)
                song_lbl.add_css_class("discography-song-title")
                if is_current:
                    song_lbl.add_css_class("discography-song-title-current")
                song_box.append(song_lbl)

                if s.duration:
                    m, sec = divmod(int(s.duration), 60)
                    dur_lbl = Gtk.Label(label=f"{m}:{sec:02d}")
                    dur_lbl.add_css_class("discography-song-duration")
                    if is_current:
                        dur_lbl.add_css_class("discography-song-duration-current")
                    song_box.append(dur_lbl)

                song_row.set_child(song_box)
                song_row.set_cursor(Gdk.Cursor.new_from_name("pointer"))

                row_gesture = Gtk.GestureClick()
                row_gesture.connect(
                    "pressed",
                    lambda _g, _n, _x, _y, song=s, queue_list=album_songs: self._on_disco_song_clicked(
                        song, queue_list
                    ),
                )
                song_row.add_controller(row_gesture)
                listbox.append(song_row)

            tracks_scroll.set_child(listbox)
            detail_pane.append(tracks_scroll)

        # Determinar álbum inicialmente seleccionado (el que está sonando o el primero)
        initial_idx = 0
        for i, (alb_name, _alb_songs) in enumerate(sorted_albums):
            if alb_name == current_album_name:
                initial_idx = i
                break

        if is_multi_album:
            albums_scroll = Gtk.ScrolledWindow()
            albums_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            albums_scroll.set_size_request(248, -1)
            albums_scroll.set_propagate_natural_height(True)
            albums_scroll.set_max_content_height(376)
            albums_scroll.add_css_class("discography-albums-sidebar")

            albums_listbox = Gtk.ListBox()
            albums_listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
            albums_listbox.add_css_class("discography-albums-list")

            for i, (alb_name, alb_songs) in enumerate(sorted_albums):
                alb_row = Gtk.ListBoxRow()
                alb_row.add_css_class("discography-album-nav-row")
                alb_row._album_idx = i

                row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                row_box.set_margin_top(6)
                row_box.set_margin_bottom(6)
                row_box.set_margin_start(8)
                row_box.set_margin_end(8)

                row_box.append(_build_cover_thumb(album_textures.get(alb_name), 42, "discography-thumb"))

                txt_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                txt_col.set_valign(Gtk.Align.CENTER)
                txt_col.set_hexpand(True)

                name_lbl = Gtk.Label(label=alb_name)
                name_lbl.set_xalign(0)
                name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                name_lbl.set_max_width_chars(19)
                name_lbl.set_tooltip_text(alb_name)
                name_lbl.add_css_class("discography-nav-title")
                txt_col.append(name_lbl)

                yr = max((x.year or 0) for x in alb_songs)
                sub_info = f"{yr} · {len(alb_songs)} pistas" if yr > 0 else f"{len(alb_songs)} pistas"
                cnt_lbl = Gtk.Label(label=sub_info)
                cnt_lbl.set_xalign(0)
                cnt_lbl.add_css_class("discography-nav-subtitle")
                txt_col.append(cnt_lbl)

                row_box.append(txt_col)

                if any(s.id == current_id for s in alb_songs):
                    playing_dot = Gtk.Image.new_from_icon_name("audio-volume-high-symbolic")
                    playing_dot.set_pixel_size(13)
                    playing_dot.set_valign(Gtk.Align.CENTER)
                    playing_dot.add_css_class("discography-song-icon-current")
                    row_box.append(playing_dot)

                alb_row.set_child(row_box)
                albums_listbox.append(alb_row)

            def on_album_selected(_lb, selected_row):
                if selected_row is None:
                    return
                idx = getattr(selected_row, "_album_idx", 0)
                alb_name, alb_songs = sorted_albums[idx]
                render_album_detail(alb_name, alb_songs)

            albums_listbox.connect("row-selected", on_album_selected)
            albums_scroll.set_child(albums_listbox)
            body_row.append(albums_scroll)

            target_row = albums_listbox.get_row_at_index(initial_idx)
            if target_row is not None:
                albums_listbox.select_row(target_row)
            else:
                render_album_detail(*sorted_albums[0])
        else:
            render_album_detail(*sorted_albums[0])

        body_row.append(detail_pane)
        card.append(body_row)
        clamp.set_child(card)
        self._discography_box.append(clamp)

    def _on_disco_song_clicked(self, song: Song, queue_songs: list[Song]):
        for cb in self._play_song_cbs:
            cb(song, queue_songs)
        # Refrescar el indicador de pista activa dentro del modal abierto
        if getattr(self, "_show_discography", False):
            self._populate_discography()
