"""Barra lateral de la ventana principal."""

from pathlib import Path
from typing import Optional

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, Gdk


from soundwave.core.assets import get_icon_path


class WindowSidebarMixin:
    def _build_sidebar(self) -> Gtk.Widget:
        sidebar_overlay = Gtk.Overlay()
        sidebar_overlay.set_size_request(240, -1)
        sidebar_overlay.add_css_class("navigation-sidebar")

        # Background dimmer layer over window blur
        self._sidebar_bg_dimmer = Gtk.Box()
        self._sidebar_bg_dimmer.set_hexpand(True)
        self._sidebar_bg_dimmer.set_vexpand(True)
        self._sidebar_bg_dimmer.add_css_class("sidebar-bg-dimmer")
        sidebar_overlay.set_child(self._sidebar_bg_dimmer)

        sidebar_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        sidebar_box.set_hexpand(True)
        sidebar_box.set_vexpand(True)

        header = Adw.HeaderBar()
        header.add_css_class("green-deck-header")
        header.set_show_start_title_buttons(False)
        header.set_show_end_title_buttons(False)
        header.set_title_widget(Gtk.Label(label=""))  # Clear center title

        # Pack brand (Logo + Title) on the left (start)
        brand_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        brand_box.set_valign(Gtk.Align.CENTER)
        brand_box.set_margin_start(10)

        self._sidebar_logo_picture = Gtk.Picture()
        self._sidebar_logo_picture.set_size_request(24, 24)
        self._sidebar_logo_picture.set_can_shrink(True)
        self._sidebar_logo_picture.set_content_fit(Gtk.ContentFit.CONTAIN)
        brand_box.append(self._sidebar_logo_picture)

        self._update_sidebar_logo()
        style_manager = Adw.StyleManager.get_default()
        style_manager.connect("notify::dark", lambda *args: self._update_sidebar_logo())

        title_label = Gtk.Label(label="Soundwave")
        title_label.add_css_class("sidebar-brand-title")
        title_label.set_halign(Gtk.Align.START)
        brand_box.append(title_label)

        header.pack_start(brand_box)

        # Pack collapse and settings buttons on the right (end)
        collapse_btn = Gtk.Button.new_from_icon_name("sidebar-hide-symbolic")
        collapse_btn.set_css_classes(["flat", "circular"])
        collapse_btn.set_tooltip_text("Colapsar barra lateral")
        collapse_btn.connect("clicked", lambda b: self._toggle_sidebar())
        header.pack_end(collapse_btn)

        settings_btn = Gtk.Button.new_from_icon_name("preferences-system-symbolic")
        settings_btn.set_css_classes(["flat", "circular"])
        settings_btn.set_tooltip_text("Ajustes")
        settings_btn.connect("clicked", lambda b: self._on_show_settings())
        header.pack_end(settings_btn)

        sidebar_box.append(header)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        sidebar_box.append(scrolled)

        self._sidebar_list = Gtk.ListBox()
        self._sidebar_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._sidebar_list.set_css_classes(["sidebar-list"])
        scrolled.set_child(self._sidebar_list)

        items = [
            ("audio-x-generic-symbolic", "Todas las canciones", "all"),
            ("list-drag-handle-symbolic", "Cola de reproducción", "queue"),
            ("media-optical-symbolic", "Álbumes", "albums"),
            ("avatar-default-symbolic", "Artistas", "artists"),
            ("folder-music-symbolic", "Géneros", "genres"),
            ("view-list-symbolic", "Listas Inteligentes", "smart"),
            ("playlist-symbolic", "Listas de reproducción", "playlists"),
        ]
        self._sidebar_count_labels = {}
        for icon_name, label, view_id in items:
            row = Adw.ActionRow()
            row.set_activatable(True)
            row.set_title(label)
            icon = Gtk.Image.new_from_icon_name(icon_name)
            icon.set_pixel_size(18)
            row.add_prefix(icon)
            row.set_css_classes(["sidebar-row"])
            row._view_id = view_id

            # Create a pill suffix badge for the count (auto-hidden when empty)
            count_label = Gtk.Label()
            count_label.add_css_class("sidebar-badge")
            count_label.set_valign(Gtk.Align.CENTER)
            count_label.set_margin_end(4)
            count_label.set_visible(False)
            count_label.connect(
                "notify::label",
                lambda lbl, _pspec: lbl.set_visible(bool(lbl.get_text().strip())),
            )
            row.add_suffix(count_label)
            self._sidebar_count_labels[view_id] = count_label

            self._sidebar_list.append(row)

        def _sidebar_header_func(row, _before):
            vid = getattr(row, "_view_id", "")
            if vid == "all":
                hdr = Gtk.Label(label="EXPLORAR")
                hdr.set_xalign(0.0)
                hdr.set_css_classes(["sidebar-section-label", "sidebar-section-first"])
                row.set_header(hdr)
            elif vid == "smart":
                hdr = Gtk.Label(label="COLECCIONES")
                hdr.set_xalign(0.0)
                hdr.set_css_classes(["sidebar-section-label"])
                row.set_header(hdr)
            else:
                row.set_header(None)

        self._sidebar_list.set_header_func(_sidebar_header_func)
        self._sidebar_list.connect("row-activated", self._on_sidebar_row_activated)

        # Select first
        first = self._sidebar_list.get_row_at_index(0)
        if first:
            def _select_initial():
                if self._sidebar_list.get_mapped():
                    self._sidebar_list.select_row(first)
                return False
            GLib.idle_add(_select_initial)
            self._current_view = "all"

        sidebar_overlay.add_overlay(sidebar_box)
        return sidebar_overlay

    def _update_sidebar_logo(self):
        if not hasattr(self, "_sidebar_logo_picture"):
            return
        style_manager = Adw.StyleManager.get_default()
        is_dark = style_manager.get_dark()

        logo_name = "icono-dark.png" if is_dark else "icono-light-256.png"
        logo_path = get_icon_path(logo_name)
        if not logo_path.exists():
            logo_path = get_icon_path("icono-light.png") if not is_dark else get_icon_path("icono-light-256.png")

        if logo_path.exists():
            try:
                texture = Gdk.Texture.new_from_filename(str(logo_path))
                self._sidebar_logo_picture.set_paintable(texture)
            except Exception as e:
                print(f"[Sidebar] Error updating logo: {e}")

    def set_sidebar_artwork_from_path(self, art_path: Optional[Path]):
        if hasattr(self, "_sidebar_bg_picture"):
            if art_path and art_path.exists():
                try:
                    texture = Gdk.Texture.new_from_filename(str(art_path))
                    self._sidebar_bg_picture.set_paintable(texture)
                    self._sidebar_bg_picture.set_visible(True)
                except Exception:
                    self._sidebar_bg_picture.set_paintable(None)
                    self._sidebar_bg_picture.set_visible(False)
            else:
                self._sidebar_bg_picture.set_paintable(None)
                self._sidebar_bg_picture.set_visible(False)

