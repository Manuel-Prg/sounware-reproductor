"""Barra integrada y responsiva de filtros rápidos (Listas Inteligentes + Géneros) en Canciones."""

from __future__ import annotations

from typing import Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from soundwave.library.database.database import NO_GENRE, Song
from soundwave.library.playlists.smart_playlist import evaluate_rules
from soundwave.ui.components.utils import clear_container

SMART_FILTERS: tuple[tuple[str, str, Optional[str], Optional[dict]], ...] = (
    ("all", "Todas", None, None),
    ("favorites", "Favoritos", "emblem-favorite-symbolic", {"rating_min": 4}),
    ("recent", "Recién añadido", "document-open-recent-symbolic", {"recent": True}),
    ("most_played", "Más escuchadas", "starred-symbolic", {"most_played": True}),
)


class SongsFilterBarMixin:
    """Integra Listas Inteligentes y Géneros como píldoras adaptables sobre Canciones."""

    def _init_songs_filter_state(self) -> None:
        self._active_smart_filter: str = "all"
        self._active_genre_filter: Optional[str] = None
        self._smart_chip_btns: dict[str, Gtk.Button] = {}

    def _build_songs_filter_bar(self) -> Gtk.Box:
        if not hasattr(self, "_active_smart_filter"):
            self._init_songs_filter_state()

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bar.add_css_class("songs-filter-bar")

        # Contenedor desplazable horizontal para que nunca bloquee pantallas pequeñas
        chips_scroll = Gtk.ScrolledWindow()
        chips_scroll.add_css_class("songs-filter-scroll")
        chips_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        chips_scroll.set_hexpand(True)
        chips_scroll.set_propagate_natural_height(True)

        chips_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        chips_row.set_valign(Gtk.Align.CENTER)

        for fid, label_txt, icon_name, _rules in SMART_FILTERS:
            btn = Gtk.Button()
            btn.add_css_class("filter-chip-btn")
            if fid == self._active_smart_filter:
                btn.add_css_class("active")

            if icon_name:
                inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
                ico = Gtk.Image.new_from_icon_name(icon_name)
                ico.set_pixel_size(13)
                inner.append(ico)
                inner.append(Gtk.Label(label=label_txt))
                btn.set_child(inner)
            else:
                btn.set_label(label_txt)

            btn.connect("clicked", lambda _b, k=fid: self._on_smart_filter_selected(k))
            chips_row.append(btn)
            self._smart_chip_btns[fid] = btn

        sep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        sep.set_margin_start(2)
        sep.set_margin_end(2)
        sep.set_margin_top(5)
        sep.set_margin_bottom(5)
        chips_row.append(sep)

        self._genre_filter_btn = Gtk.MenuButton()
        self._genre_filter_btn.add_css_class("filter-chip-btn")
        self._genre_btn_label = Gtk.Label(label="Género: Todos")
        g_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        g_ico = Gtk.Image.new_from_icon_name("folder-music-symbolic")
        g_ico.set_pixel_size(13)
        g_inner.append(g_ico)
        g_inner.append(self._genre_btn_label)
        g_arrow = Gtk.Image.new_from_icon_name("pan-down-symbolic")
        g_arrow.set_pixel_size(12)
        g_inner.append(g_arrow)
        self._genre_filter_btn.set_child(g_inner)

        self._genre_popover = Gtk.Popover()
        self._genre_popover.set_has_arrow(True)
        self._genre_popover_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self._genre_popover_box.add_css_class("song-context-box")
        g_scroll = Gtk.ScrolledWindow()
        g_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        g_scroll.set_propagate_natural_height(True)
        g_scroll.set_max_content_height(320)
        g_scroll.set_min_content_width(210)
        g_scroll.set_child(self._genre_popover_box)
        self._genre_popover.set_child(g_scroll)
        self._genre_filter_btn.set_popover(self._genre_popover)
        self._genre_popover.connect("show", lambda *_a: self._rebuild_genre_popover())
        chips_row.append(self._genre_filter_btn)

        self._clear_filters_btn = Gtk.Button.new_from_icon_name("edit-clear-symbolic")
        self._clear_filters_btn.add_css_class("flat")
        self._clear_filters_btn.add_css_class("circular")
        self._clear_filters_btn.set_tooltip_text("Limpiar filtros activos")
        self._clear_filters_btn.set_visible(False)
        self._clear_filters_btn.connect("clicked", lambda _b: self.reset_songs_filters())
        chips_row.append(self._clear_filters_btn)

        chips_scroll.set_child(chips_row)
        bar.append(chips_scroll)

        self._filter_count_label = Gtk.Label(label="")
        self._filter_count_label.add_css_class("caption")
        self._filter_count_label.add_css_class("dim-label")
        self._filter_count_label.set_valign(Gtk.Align.CENTER)
        bar.append(self._filter_count_label)

        self._play_filtered_btn = Gtk.Button()
        self._play_filtered_btn.add_css_class("filter-chip-btn")
        self._play_filtered_btn.set_valign(Gtk.Align.CENTER)
        p_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        p_ico = Gtk.Image.new_from_icon_name("media-playback-start-symbolic")
        p_ico.set_pixel_size(13)
        p_box.append(p_ico)
        self._play_filtered_lbl = Gtk.Label(label="Reproducir")
        p_box.append(self._play_filtered_lbl)
        self._play_filtered_btn.set_child(p_box)
        self._play_filtered_btn.set_tooltip_text("Reproducir las canciones visibles")
        self._play_filtered_btn.connect("clicked", lambda _b: self._on_play_filtered_songs())
        bar.append(self._play_filtered_btn)

        self._songs_filter_bar = bar
        return bar

    def set_filter_bar_compact(self, compact: bool) -> None:
        if hasattr(self, "_filter_count_label"):
            self._filter_count_label.set_visible(not compact)
        if hasattr(self, "_play_filtered_lbl"):
            self._play_filtered_lbl.set_visible(not compact)

    def _on_smart_filter_selected(self, filter_id: str) -> None:
        self._active_smart_filter = filter_id
        self._sync_filter_bar_ui()
        self._populate_songs()

    def _on_genre_filter_selected(self, genre_name: Optional[str]) -> None:
        self._active_genre_filter = genre_name
        self._genre_popover.popdown()
        self._sync_filter_bar_ui()
        self._populate_songs()

    def reset_songs_filters(self) -> None:
        self._active_smart_filter = "all"
        self._active_genre_filter = None
        self._sync_filter_bar_ui()
        self._populate_songs()

    def _sync_filter_bar_ui(self) -> None:
        if not hasattr(self, "_smart_chip_btns"):
            return
        for fid, btn in self._smart_chip_btns.items():
            if fid == self._active_smart_filter:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")

        if self._active_genre_filter:
            self._genre_btn_label.set_text(f"Género: {self._active_genre_filter}")
            self._genre_filter_btn.add_css_class("active")
        else:
            self._genre_btn_label.set_text("Género: Todos")
            self._genre_filter_btn.remove_css_class("active")

        has_filter = (self._active_smart_filter != "all") or (self._active_genre_filter is not None)
        self._clear_filters_btn.set_visible(has_filter)

    def _query_filtered_songs(self) -> tuple[list[Song], bool]:
        smart_id = getattr(self, "_active_smart_filter", "all")
        genre_sel = getattr(self, "_active_genre_filter", None)

        rules = next((r for fid, _l, _i, r in SMART_FILTERS if fid == smart_id), None)
        preserve_smart_order = smart_id in {"recent", "most_played"}
        songs = evaluate_rules(self.db, rules) if rules else self.db.get_all_songs()

        if genre_sel:
            target = genre_sel.strip().lower()
            no_genre_low = NO_GENRE.lower()
            songs = [
                s
                for s in songs
                if ((s.genre or "").strip().lower() or no_genre_low) == target
            ]
        return songs, preserve_smart_order

    def _update_filter_bar_summary(self, count: int) -> None:
        if hasattr(self, "_filter_count_label"):
            self._filter_count_label.set_text(
                f"{count} canción" if count == 1 else f"{count} canciones"
            )
        if hasattr(self, "_play_filtered_btn"):
            self._play_filtered_btn.set_sensitive(count > 0)

    def _on_play_filtered_songs(self) -> None:
        if self._all_songs:
            for cb in self._play_song_cbs:
                cb(self._all_songs[0], list(self._all_songs))

    def _rebuild_genre_popover(self) -> None:
        clear_container(self._genre_popover_box)
        all_songs = self.db.get_all_songs()
        counts: dict[str, int] = {}
        for s in all_songs:
            g = (s.genre or "").strip() or NO_GENRE
            counts[g] = counts.get(g, 0) + 1

        def add_option(label_txt: str, count_num: int, val: Optional[str]):
            btn = Gtk.Button()
            btn.add_css_class("flat")
            btn.add_css_class("song-context-item")
            if val == self._active_genre_filter:
                btn.add_css_class("active")

            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            lbl = Gtk.Label(label=label_txt, xalign=0.0)
            lbl.set_hexpand(True)
            row.append(lbl)
            cnt = Gtk.Label(label=str(count_num))
            cnt.add_css_class("caption")
            cnt.add_css_class("dim-label")
            row.append(cnt)
            btn.set_child(row)
            btn.connect("clicked", lambda _b, v=val: self._on_genre_filter_selected(v))
            self._genre_popover_box.append(btn)

        add_option("Todos los géneros", len(all_songs), None)
        if counts:
            sep = Gtk.Separator()
            sep.set_margin_top(3)
            sep.set_margin_bottom(3)
            self._genre_popover_box.append(sep)
            for g_name in sorted(counts.keys(), key=lambda x: (x == NO_GENRE, x.lower())):
                add_option(g_name, counts[g_name], g_name)
