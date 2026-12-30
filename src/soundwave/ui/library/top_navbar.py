"""Barra de navegación superior responsiva con 5 pestañas tipo píldora en el HeaderBar."""

from __future__ import annotations

from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

TOP_NAV_TABS: tuple[tuple[str, str, str], ...] = (
    ("all", "Canciones", "audio-x-generic-symbolic"),
    ("albums", "Álbumes", "media-optical-symbolic"),
    ("artists", "Artistas", "avatar-default-symbolic"),
    ("playlists", "Listas", "playlist-symbolic"),
    ("queue", "Cola", "view-list-symbolic"),
)


class TopNavHeaderMixin:
    """Construye y adapta el HeaderBar unificado de 5 pestañas a cualquier ancho de pantalla."""

    def _build_header(self) -> None:
        self._show_settings_cbs: list[Callable[[], None]] = []
        self._nav_buttons: dict[str, Gtk.Button] = {}
        self._nav_labels: dict[str, Gtk.Label] = {}
        self._active_nav_tab: str = "all"
        self._responsive_tier: str = "wide"  # "wide" | "medium" | "narrow"
        self._syncing_search_text: bool = False

        self._header = Adw.HeaderBar()
        self._header.add_css_class("green-deck-header")
        self._header.set_show_start_title_buttons(False)
        self._header.set_show_end_title_buttons(True)

        # ── Izquierda: Volver + "+ Lista" ───────────────────────────────────
        self._back_btn = Gtk.Button.new_from_icon_name("go-previous-symbolic")
        self._back_btn.add_css_class("flat")
        self._back_btn.add_css_class("circular")
        self._back_btn.set_valign(Gtk.Align.CENTER)
        self._back_btn.set_tooltip_text("Volver")
        self._back_btn.connect("clicked", lambda _b: self._on_back_clicked())
        self._back_btn.set_visible(False)
        self._header.pack_start(self._back_btn)

        self._navbar_add_pl_btn = Gtk.Button()
        self._navbar_add_pl_btn.add_css_class("navbar-playlist-btn")
        self._navbar_add_pl_btn.set_valign(Gtk.Align.CENTER)
        nav_pl_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        nav_pl_box.append(Gtk.Image.new_from_icon_name("list-add-symbolic"))
        self._navbar_add_pl_lbl = Gtk.Label(label="Lista")
        nav_pl_box.append(self._navbar_add_pl_lbl)
        self._navbar_add_pl_btn.set_child(nav_pl_box)
        self._navbar_add_pl_btn.set_tooltip_text("Agregar canción a una lista de reproducción")
        self._navbar_add_pl_btn.connect("clicked", lambda _b: self.open_add_to_playlist_dialog())
        self._header.pack_start(self._navbar_add_pl_btn)

        self._create_playlist_btn = Gtk.Button.new_from_icon_name("folder-new-symbolic")
        self._create_playlist_btn.add_css_class("flat")
        self._create_playlist_btn.add_css_class("circular")
        self._create_playlist_btn.set_valign(Gtk.Align.CENTER)
        self._create_playlist_btn.set_tooltip_text("Crear nueva lista vacía")
        self._create_playlist_btn.connect("clicked", lambda _b: self._on_create_playlist_clicked())
        self._create_playlist_btn.set_visible(False)
        self._header.pack_start(self._create_playlist_btn)

        self._title_label = Gtk.Label(label="Canciones")

        # ── Centro: Selector de 5 píldoras adaptables ───────────────────────
        nav_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        nav_bar.add_css_class("top-nav-bar")
        nav_bar.set_valign(Gtk.Align.CENTER)

        self._queue_nav_badge = Gtk.Label(label="")
        self._queue_nav_badge.add_css_class("top-nav-badge")
        self._queue_nav_badge.set_visible(False)

        for view_id, label_txt, icon_name in TOP_NAV_TABS:
            btn = Gtk.Button()
            btn.add_css_class("top-nav-pill")
            btn.set_tooltip_text(label_txt)
            if view_id == "all":
                btn.add_css_class("active")

            inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            inner.set_valign(Gtk.Align.CENTER)
            ico = Gtk.Image.new_from_icon_name(icon_name)
            ico.set_pixel_size(15)
            inner.append(ico)

            lbl = Gtk.Label(label=label_txt)
            inner.append(lbl)
            self._nav_labels[view_id] = lbl

            if view_id == "queue":
                inner.append(self._queue_nav_badge)

            btn.set_child(inner)
            btn.connect("clicked", lambda _b, vid=view_id: self._on_top_nav_clicked(vid))
            nav_bar.append(btn)
            self._nav_buttons[view_id] = btn

        self._header.set_title_widget(nav_bar)

        # ── Derecha: Ajustes (engranaje) + Buscador adaptable + Herramientas
        self._settings_btn = Gtk.Button.new_from_icon_name("settings-gear-symbolic")
        self._settings_btn.add_css_class("flat")
        self._settings_btn.add_css_class("circular")
        self._settings_btn.set_valign(Gtk.Align.CENTER)
        self._settings_btn.set_tooltip_text("Ajustes (Ctrl+,)")
        self._settings_btn.connect("clicked", lambda _b: self._emit_show_settings())
        self._header.pack_end(self._settings_btn)

        self._search_toggle_btn = Gtk.ToggleButton()
        self._search_toggle_btn.set_icon_name("edit-find-symbolic")
        self._search_toggle_btn.add_css_class("flat")
        self._search_toggle_btn.add_css_class("circular")
        self._search_toggle_btn.set_valign(Gtk.Align.CENTER)
        self._search_toggle_btn.set_tooltip_text("Buscar música (Ctrl+F)")
        self._search_toggle_btn.set_visible(False)
        self._header.pack_end(self._search_toggle_btn)

        self.search_entry = Gtk.SearchEntry()
        self.search_entry.add_css_class("pill-search-entry")
        self.search_entry.set_valign(Gtk.Align.CENTER)
        self.search_entry.set_placeholder_text("Buscar música…")
        self.search_entry.set_width_chars(12)
        self.search_entry.set_max_width_chars(20)
        self._header.pack_end(self.search_entry)

        self._sort_btn = Gtk.MenuButton()
        self._sort_btn.set_icon_name("view-sort-ascending-symbolic")
        self._sort_btn.add_css_class("flat")
        self._sort_btn.set_valign(Gtk.Align.CENTER)
        self._sort_btn.set_tooltip_text("Ordenar")
        self._sort_popover = Gtk.Popover()
        self._sort_btn.set_popover(self._sort_popover)
        self._header.pack_end(self._sort_btn)

        self._album_view_mode_btn = Gtk.MenuButton()
        self._album_view_mode_btn.set_icon_name("view-grid-symbolic")
        self._album_view_mode_btn.add_css_class("flat")
        self._album_view_mode_btn.set_valign(Gtk.Align.CENTER)
        self._album_view_mode_btn.set_tooltip_text("Modo de vista para álbumes")
        self._album_view_mode_popover = Gtk.Popover()
        self._album_view_mode_btn.set_popover(self._album_view_mode_popover)
        self._album_view_mode_btn.set_visible(False)
        self._header.pack_end(self._album_view_mode_btn)

        self.append(self._header)

        # Barra de búsqueda colapsable para pantallas estrechas (<= 680px)
        self._compact_search_revealer = Gtk.Revealer()
        self._compact_search_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        compact_wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        compact_wrap.set_margin_start(14)
        compact_wrap.set_margin_end(14)
        compact_wrap.set_margin_top(6)
        compact_wrap.set_margin_bottom(4)

        self._compact_search_entry = Gtk.SearchEntry()
        self._compact_search_entry.add_css_class("pill-search-entry")
        self._compact_search_entry.set_hexpand(True)
        self._compact_search_entry.set_placeholder_text("Buscar canciones, artistas, álbumes…")
        compact_wrap.append(self._compact_search_entry)
        self._compact_search_revealer.set_child(compact_wrap)
        self.append(self._compact_search_revealer)

        self._wire_responsive_search_sync()

    def _wire_responsive_search_sync(self) -> None:
        def on_main_changed(entry: Gtk.SearchEntry):
            if self._syncing_search_text:
                return
            self._syncing_search_text = True
            self._compact_search_entry.set_text(entry.get_text())
            self._syncing_search_text = False

        def on_compact_changed(entry: Gtk.SearchEntry):
            if self._syncing_search_text:
                return
            self._syncing_search_text = True
            self.search_entry.set_text(entry.get_text())
            self._syncing_search_text = False

        def on_toggle(btn: Gtk.ToggleButton):
            active = btn.get_active() and self._responsive_tier == "narrow"
            self._compact_search_revealer.set_reveal_child(active)
            if active:
                self._compact_search_entry.grab_focus()

        self.search_entry.connect("search-changed", on_main_changed)
        self._compact_search_entry.connect("search-changed", on_compact_changed)
        self._search_toggle_btn.connect("toggled", on_toggle)

    def focus_library_search(self) -> None:
        if self._responsive_tier == "narrow":
            self._search_toggle_btn.set_active(True)
            self._compact_search_revealer.set_reveal_child(True)
            self._compact_search_entry.grab_focus()
        else:
            self.search_entry.grab_focus()

    def set_responsive_tier(self, tier: str) -> None:
        """Adapta el HeaderBar y subcomponentes a 'wide', 'medium' o 'narrow'."""
        self._responsive_tier = tier
        is_wide = tier == "wide"
        is_narrow = tier == "narrow"

        self._navbar_add_pl_lbl.set_visible(is_wide)
        self.search_entry.set_visible(not is_narrow)
        self.search_entry.set_width_chars(13 if is_wide else 9)
        self._search_toggle_btn.set_visible(is_narrow)
        if not is_narrow:
            self._compact_search_revealer.set_reveal_child(False)
        elif self._search_toggle_btn.get_active() or bool(self.search_entry.get_text()):
            self._search_toggle_btn.set_active(True)
            self._compact_search_revealer.set_reveal_child(True)

        self._apply_nav_pill_labels()
        if hasattr(self, "set_filter_bar_compact"):
            self.set_filter_bar_compact(not is_wide)
        if hasattr(self, "set_album_details_compact"):
            self.set_album_details_compact(is_narrow)

    def _apply_nav_pill_labels(self) -> None:
        for vid, lbl in self._nav_labels.items():
            if self._responsive_tier == "wide":
                lbl.set_visible(True)
            elif self._responsive_tier == "medium":
                lbl.set_visible(vid == self._active_nav_tab)
            else:
                lbl.set_visible(False)

    def connect_show_settings(self, cb: Callable[[], None]) -> None:
        self._show_settings_cbs.append(cb)

    def _emit_show_settings(self) -> None:
        for cb in self._show_settings_cbs:
            cb()

    def _on_top_nav_clicked(self, view_id: str) -> None:
        if self.search_entry.get_text():
            self.search_entry.set_text("")
        root = self.get_native()
        if root is not None and hasattr(root, "switch_main_view"):
            root.switch_main_view(view_id)
        else:
            self.show_view(view_id)

    def sync_top_nav_active(self, view_id: str) -> None:
        active_tab = view_id
        if view_id == "album_details":
            prev = getattr(self, "_previous_view_id", "albums")
            active_tab = prev if prev in self._nav_buttons else "albums"
        elif view_id not in self._nav_buttons:
            active_tab = "all"

        self._active_nav_tab = active_tab
        for vid, btn in self._nav_buttons.items():
            if vid == active_tab:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")
        self._apply_nav_pill_labels()

    def update_queue_badge(self, count: int) -> None:
        if not hasattr(self, "_queue_nav_badge"):
            return
        if count > 0:
            self._queue_nav_badge.set_text(str(count))
            self._queue_nav_badge.set_visible(True)
        else:
            self._queue_nav_badge.set_text("")
            self._queue_nav_badge.set_visible(False)
