"""Panel lateral de letras con tipografía editorial amplia y desenfoque progresivo de profundidad."""

import math
from pathlib import Path
import threading
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk, Pango

from soundwave.library.database.database import Song
from soundwave.library.lyrics.lyrics import LyricsLine, LyricsResult, get_lyrics_with_source
from soundwave.ui.components.utils import clear_container

SeekCallback = Callable[[int], None]


class LyricsView(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add_css_class("lyrics-side-panel")
        self._lyrics: list[LyricsLine] = []
        self._labels: list[Gtk.Label] = []
        self._is_synced = False
        self._song: Optional[Song] = None
        self._current_index = -1
        self._loading = False
        self._first_update = True
        self._seek_cb: Optional[SeekCallback] = None
        self._close_cb: Optional[Callable[[], None]] = None
        self._scroll_anim_id = 0
        self._load_seq = 0
        self._setup_ui()

    def set_seek_callback(self, cb: SeekCallback):
        self._seek_cb = cb

    def set_close_callback(self, cb: Callable[[], None]):
        self._close_cb = cb

    def _setup_ui(self):
        # Barra superior minimalista con estado sutil y botón X
        self._header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._header_box.add_css_class("lyrics-panel-header")

        self._mode_badge = Gtk.Label(label="")
        self._mode_badge.add_css_class("lyrics-badge")
        self._mode_badge.set_valign(Gtk.Align.CENTER)
        self._mode_badge.set_visible(False)
        self._header_box.append(self._mode_badge)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        self._header_box.append(spacer)

        self._close_btn = Gtk.Button.new_from_icon_name("window-close-symbolic")
        self._close_btn.set_css_classes(["flat", "circular", "lyrics-icon-btn"])
        self._close_btn.set_tooltip_text("Cerrar panel de letras")
        self._close_btn.connect(
            "clicked",
            lambda _b: self._close_cb() if self._close_cb else self.set_visible(False),
        )
        self._header_box.append(self._close_btn)
        self.append(self._header_box)

        # Contenedor Overlay con scroll de letras + botón flotante inferior derecho
        body_overlay = Gtk.Overlay()
        body_overlay.set_vexpand(True)
        body_overlay.set_hexpand(True)

        self._scrolled = Gtk.ScrolledWindow()
        self._scrolled.set_vexpand(True)
        self._scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self._flow = Gtk.FlowBox()
        self._flow.set_max_children_per_line(1)
        self._flow.set_min_children_per_line(1)
        self._flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self._flow.set_hexpand(True)
        self._flow.set_halign(Gtk.Align.FILL)
        self._flow.set_valign(Gtk.Align.START)
        self._flow.set_row_spacing(22)
        self._flow.set_margin_top(28)
        self._flow.set_margin_bottom(84)
        self._flow.set_margin_start(24)
        self._flow.set_margin_end(24)
        self._scrolled.set_child(self._flow)
        body_overlay.set_child(self._scrolled)

        self._placeholder = Gtk.Label(label="Selecciona una canción\npara ver su letra")
        self._placeholder.set_halign(Gtk.Align.CENTER)
        self._placeholder.set_valign(Gtk.Align.CENTER)
        self._placeholder.set_justify(Gtk.Justification.CENTER)
        self._placeholder.add_css_class("lyrics-placeholder")
        body_overlay.add_overlay(self._placeholder)

        self._reload_btn = Gtk.Button.new_from_icon_name("applications-internet-symbolic")
        self._reload_btn.set_css_classes(["circular", "lyrics-floating-btn"])
        self._reload_btn.set_tooltip_text("Volver a buscar letras en línea")
        self._reload_btn.set_halign(Gtk.Align.END)
        self._reload_btn.set_valign(Gtk.Align.END)
        self._reload_btn.set_margin_end(18)
        self._reload_btn.set_margin_bottom(18)
        self._reload_btn.set_visible(False)
        self._reload_btn.connect("clicked", lambda _b: self._on_reload_clicked())
        body_overlay.add_overlay(self._reload_btn)

        self.append(body_overlay)

    def load_song(self, song: Optional[Song], force_reload: bool = False):
        if not song:
            self._load_seq += 1
            self._loading = False
            self._song = None
            self._clear_lyrics()
            self._placeholder.set_label("Selecciona una canción\npara ver su letra")
            self._placeholder.set_visible(True)
            self._mode_badge.set_visible(False)
            self._reload_btn.set_visible(False)
            return

        if (
            not force_reload
            and self._song is not None
            and self._song.id == song.id
            and self._song.filepath == song.filepath
            and (self._loading or bool(self._lyrics))
        ):
            return

        self._load_seq += 1
        req_seq = self._load_seq
        self._song = song
        self._clear_lyrics()
        self._placeholder.set_label("Buscando letras…")
        self._placeholder.set_visible(True)
        self._mode_badge.set_text("Buscando…")
        self._mode_badge.set_visible(True)
        self._reload_btn.set_visible(False)
        self._loading = True

        artist = song.display_artist
        title = song.display_title
        album = song.display_album
        duration = int(song.duration)
        song_path = Path(song.filepath) if song.filepath else None

        def fetch():
            result = get_lyrics_with_source(artist, title, album, duration, song_path)
            GLib.idle_add(self._on_lyrics_loaded, req_seq, result)

        threading.Thread(target=fetch, daemon=True).start()

    def _on_reload_clicked(self):
        if self._song:
            from soundwave.library.lyrics.lyrics import CACHE_DIR, _get_cache_key

            cache_key = _get_cache_key(
                self._song.display_artist,
                self._song.display_title,
                Path(self._song.filepath) if self._song.filepath else None,
            )
            target = CACHE_DIR / f"{cache_key}.lrc"
            if target.exists():
                try:
                    target.unlink()
                except Exception:
                    pass
            self.load_song(self._song, force_reload=True)

    def _on_lyrics_loaded(self, req_seq: int, result: Optional[LyricsResult]):
        if req_seq != self._load_seq:
            return False
        self._loading = False
        self._lyrics = result.lines if result else []
        self._first_update = True
        self._reload_btn.set_visible(True)

        if not self._lyrics:
            self._mode_badge.set_visible(False)
            self._placeholder.set_label("No se encontraron letras\npara esta canción")
            self._placeholder.set_visible(True)
            return

        self._is_synced = bool(result.is_synced) if result else any(
            line.timestamp_ms > 0 for line in self._lyrics
        )
        prov = f" · {result.provider}" if (result and result.provider) else ""
        self._mode_badge.set_text(
            f"Sincronizadas{prov}" if self._is_synced else f"Letra estática{prov}"
        )
        self._mode_badge.set_visible(True)
        self._placeholder.set_visible(False)

        initial_cls = (
            ["lyrics-line", "lyrics-line-inactive"]
            if self._is_synced
            else ["lyrics-line", "lyrics-line-static"]
        )

        for line in self._lyrics:
            label = Gtk.Label(label=line.text)
            label.set_wrap(True)
            label.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
            label.set_max_width_chars(22)
            label.set_xalign(0.0)
            label.set_yalign(0.5)
            label.set_halign(Gtk.Align.FILL)
            label.set_valign(Gtk.Align.CENTER)
            label.set_justify(Gtk.Justification.LEFT)
            label.set_hexpand(True)
            label.set_css_classes(initial_cls)

            if self._is_synced:
                click_gesture = Gtk.GestureClick.new()
                ts = line.timestamp_ms
                click_gesture.connect(
                    "pressed",
                    lambda _g, _n, _x, _y, target_ts=ts: self._on_line_clicked(target_ts),
                )
                label.add_controller(click_gesture)
                label.set_cursor_from_name("pointer")

            self._flow.append(label)
            self._labels.append(label)

    def _on_line_clicked(self, timestamp_ms: int):
        if self._seek_cb and timestamp_ms >= 0:
            self._seek_cb(timestamp_ms)

    def update_position(self, position_ms: int):
        if not self._lyrics or not self._is_synced:
            return

        if self._first_update:
            idx = -1
            min_diff = float("inf")
            for i, line in enumerate(self._lyrics):
                diff = abs(position_ms - line.timestamp_ms)
                if diff < min_diff:
                    min_diff = diff
                    idx = i
            self._first_update = False
        else:
            idx = -1
            for i, line in enumerate(self._lyrics):
                if position_ms >= line.timestamp_ms:
                    idx = i

        if idx == self._current_index:
            return
        self._current_index = idx

        for i, label in enumerate(self._labels):
            dist = abs(i - idx)
            if dist == 0:
                label.set_css_classes(["lyrics-line", "lyrics-line-active"])
            elif dist == 1:
                label.set_css_classes(["lyrics-line", "lyrics-line-near"])
            else:
                label.set_css_classes(["lyrics-line", "lyrics-line-inactive"])

        if 0 <= idx < len(self._labels):
            self._scroll_to_label(self._labels[idx])

    def _scroll_to_label(self, label: Gtk.Label):
        """Posiciona la línea activa en el tercio superior del panel con animación suave."""

        def do_scroll():
            if not label or not label.get_mapped():
                return False
            child = label.get_parent()
            if child is None or not child.get_mapped():
                return False
            adj = self._scrolled.get_vadjustment()
            if adj is None:
                return False
            alloc = child.get_allocation()
            if alloc.height <= 0:
                return False
            page = adj.get_page_size()
            upper = adj.get_upper()
            max_bound = max(0.0, upper - page)
            anchor_y = page * 0.30
            target_value = max(0.0, min(alloc.y - anchor_y + (alloc.height * 0.35), max_bound))
            self._animate_scroll_to(target_value)
            return False

        GLib.idle_add(do_scroll)

    def _animate_scroll_to(self, target_value: float):
        adj = self._scrolled.get_vadjustment()
        if not adj:
            return
        start_value = adj.get_value()
        page = adj.get_page_size()
        upper = adj.get_upper()
        max_bound = max(0.0, upper - page)
        target_value = max(0.0, min(target_value, max_bound))

        if abs(start_value - target_value) < 1.0:
            adj.set_value(target_value)
            return

        if self._scroll_anim_id:
            GLib.source_remove(self._scroll_anim_id)
            self._scroll_anim_id = 0

        steps = 15
        step_count = 0

        def step():
            nonlocal step_count
            step_count += 1
            t = step_count / steps
            ease = 1.0 - math.pow(1.0 - t, 3)
            adj.set_value(start_value + (target_value - start_value) * ease)
            if step_count >= steps:
                self._scroll_anim_id = 0
                return GLib.SOURCE_REMOVE
            return GLib.SOURCE_CONTINUE

        self._scroll_anim_id = GLib.timeout_add(16, step)

    def _clear_lyrics(self):
        if self._scroll_anim_id:
            GLib.source_remove(self._scroll_anim_id)
            self._scroll_anim_id = 0
        clear_container(self._flow)
        self._lyrics = []
        self._labels = []
        self._is_synced = False
        self._current_index = -1
