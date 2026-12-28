"""Ventana principal de Ajustes de dos columnas con búsqueda instantánea."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from soundwave.core.rust_bridge import is_rust_enabled
from .about_page import AboutPage
from .appearance_page import AppearancePage
from .connections_page import ConnectionsPage
from .library_page import LibraryPage
from .playback_page import PlaybackPage
from .shortcuts_page import ShortcutsPage
from .styles import ensure_settings_css_loaded
from .sync_page import SyncPage
from .widgets import NAV_ITEMS, SettingsNavItem, build_nav_badge, filter_nav_keys


class SettingsDialog(Adw.Window):
    """Ventana modal de Ajustes con barra lateral categorizada y paneles modulares."""

    def __init__(self, parent_window, lastfm, initial_section: str = "appearance"):
        super().__init__(transient_for=parent_window, modal=True)
        ensure_settings_css_loaded()
        self.add_css_class("settings-window")

        self.parent_window = parent_window
        self.lastfm = lastfm
        self._active_key = ""
        self._nav_buttons: dict[str, Gtk.Button] = {}
        self._category_headers: dict[str, Gtk.Label] = {}
        self._items_by_key: dict[str, SettingsNavItem] = {
            item.key: item for item in NAV_ITEMS
        }

        self.set_title("Ajustes")
        self.set_default_size(920, 650)

        self._toast_overlay = Adw.ToastOverlay()
        self.set_content(self._toast_overlay)

        root_split = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root_split.append(self._build_sidebar())
        root_split.append(self._build_content_pane())
        self._toast_overlay.set_child(root_split)

        self._setup_shortcuts()
        target = initial_section if initial_section in self._items_by_key else "appearance"
        self.select_section(target)

    def _build_sidebar(self) -> Gtk.Box:
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        sidebar.add_css_class("settings-sidebar")
        sidebar.set_size_request(252, -1)

        sb_header = Adw.HeaderBar()
        sb_header.add_css_class("settings-sidebar-header")
        sb_header.set_show_end_title_buttons(False)
        sb_header.set_show_start_title_buttons(False)

        title_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title_box.append(Gtk.Image.new_from_icon_name("preferences-system-symbolic"))
        hdr_lbl = Gtk.Label(label="Ajustes")
        hdr_lbl.add_css_class("heading")
        title_box.append(hdr_lbl)
        sb_header.set_title_widget(title_box)
        sidebar.append(sb_header)

        search_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        search_wrap.set_margin_start(14)
        search_wrap.set_margin_end(14)
        search_wrap.set_margin_bottom(10)

        self._search_entry = Gtk.SearchEntry()
        self._search_entry.add_css_class("settings-search")
        self._search_entry.set_placeholder_text("Buscar en ajustes…")
        self._search_entry.connect("search-changed", self._on_search_changed)
        search_wrap.append(self._search_entry)
        sidebar.append(search_wrap)

        nav_scroll = Gtk.ScrolledWindow()
        nav_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        nav_scroll.set_vexpand(True)

        nav_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        nav_list.set_margin_start(12)
        nav_list.set_margin_end(12)
        nav_list.set_margin_bottom(12)

        seen_categories: set[str] = set()
        for item in NAV_ITEMS:
            if item.category not in seen_categories:
                seen_categories.add(item.category)
                cat_lbl = Gtk.Label(label=item.category)
                cat_lbl.add_css_class("settings-nav-section-lbl")
                cat_lbl.set_xalign(0)
                nav_list.append(cat_lbl)
                self._category_headers[item.category] = cat_lbl

            btn = Gtk.Button()
            btn.add_css_class("flat")
            btn.add_css_class("settings-nav-btn")

            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row_box.append(build_nav_badge(item.icon_name, item.badge_class, size=28))

            lbl = Gtk.Label(label=item.title)
            lbl.add_css_class("settings-nav-title")
            lbl.set_xalign(0)
            lbl.set_hexpand(True)
            row_box.append(lbl)

            btn.set_child(row_box)
            btn.connect("clicked", lambda _b, k=item.key: self.select_section(k))
            nav_list.append(btn)
            self._nav_buttons[item.key] = btn

        self._empty_search_lbl = Gtk.Label(label="Sin coincidencias")
        self._empty_search_lbl.add_css_class("dim-label")
        self._empty_search_lbl.set_margin_top(18)
        self._empty_search_lbl.set_visible(False)
        nav_list.append(self._empty_search_lbl)

        nav_scroll.set_child(nav_list)
        sidebar.append(nav_scroll)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        footer.add_css_class("settings-engine-pill")
        footer.set_margin_start(14)
        footer.set_margin_end(14)
        footer.set_margin_top(6)
        footer.set_margin_bottom(14)
        footer.append(Gtk.Image.new_from_icon_name("speedometer-symbolic"))
        engine_txt = (
            "Motor Rust DSP 64-bit activo"
            if is_rust_enabled()
            else "Motor Python GStreamer"
        )
        eng_lbl = Gtk.Label(label=engine_txt)
        eng_lbl.set_xalign(0)
        eng_lbl.set_hexpand(True)
        footer.append(eng_lbl)
        sidebar.append(footer)

        return sidebar

    def _build_content_pane(self) -> Gtk.Box:
        pane = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        pane.set_hexpand(True)
        pane.set_vexpand(True)

        content_hdr = Adw.HeaderBar()
        content_hdr.add_css_class("settings-content-header")
        content_hdr.set_show_start_title_buttons(False)

        self._header_title = Adw.WindowTitle(title="Apariencia", subtitle="")
        content_hdr.set_title_widget(self._header_title)
        pane.append(content_hdr)

        self._stack = Gtk.Stack()
        self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._stack.set_transition_duration(160)
        self._stack.set_hexpand(True)
        self._stack.set_vexpand(True)

        self.appearance_page = AppearancePage(self.parent_window, self)
        self.playback_page = PlaybackPage(self.parent_window, self)
        self.library_page = LibraryPage(self.parent_window, self)
        self.sync_page = SyncPage(self.parent_window, self)
        self.connections_page = ConnectionsPage(self.parent_window, self, self.lastfm)
        self.shortcuts_page = ShortcutsPage(self.parent_window, self)
        self.about_page = AboutPage(self.parent_window, self)

        pages = (
            ("appearance", self.appearance_page),
            ("playback", self.playback_page),
            ("library", self.library_page),
            ("sync", self.sync_page),
            ("connections", self.connections_page),
            ("shortcuts", self.shortcuts_page),
            ("about", self.about_page),
        )
        for key, widget in pages:
            self._stack.add_named(widget, key)

        pane.append(self._stack)
        return pane

    def select_section(self, key: str) -> None:
        if key not in self._items_by_key:
            return
        self._active_key = key
        self._stack.set_visible_child_name(key)
        item = self._items_by_key[key]
        self._header_title.set_title(item.title)
        self._header_title.set_subtitle(item.subtitle.strip())

        for k, btn in self._nav_buttons.items():
            if k == key:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        visible_keys = set(filter_nav_keys(entry.get_text()))
        visible_categories: set[str] = set()

        for item in NAV_ITEMS:
            is_vis = item.key in visible_keys
            self._nav_buttons[item.key].set_visible(is_vis)
            if is_vis:
                visible_categories.add(item.category)

        for cat, hdr in self._category_headers.items():
            hdr.set_visible(cat in visible_categories)

        self._empty_search_lbl.set_visible(len(visible_keys) == 0)
        if visible_keys and self._active_key not in visible_keys:
            for item in NAV_ITEMS:
                if item.key in visible_keys:
                    self.select_section(item.key)
                    break

    def _setup_shortcuts(self) -> None:
        ctrl = Gtk.ShortcutController()
        ctrl.set_scope(Gtk.ShortcutScope.MANAGED)
        self.add_controller(ctrl)

        esc_shortcut = Gtk.Shortcut.new(
            Gtk.ShortcutTrigger.parse_string("Escape"),
            Gtk.CallbackAction.new(lambda *_a: (self.close(), True)[1]),
        )
        find_shortcut = Gtk.Shortcut.new(
            Gtk.ShortcutTrigger.parse_string("<Control>f"),
            Gtk.CallbackAction.new(
                lambda *_a: (self._search_entry.grab_focus(), True)[1]
            ),
        )
        ctrl.add_shortcut(esc_shortcut)
        ctrl.add_shortcut(find_shortcut)

    def add_toast(self, message_or_toast) -> None:
        if isinstance(message_or_toast, Adw.Toast):
            toast = message_or_toast
        else:
            toast = Adw.Toast.new(str(message_or_toast))
        self._toast_overlay.add_toast(toast)

    def _show_error(self, message: str) -> None:
        self.add_toast(message)
