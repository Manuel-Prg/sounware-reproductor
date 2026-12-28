"""Página «Acerca de» rediseñada para los ajustes de Soundwave."""

from __future__ import annotations

import webbrowser
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Adw, Gdk, GdkPixbuf, Gtk

from soundwave.core.assets import get_icon_path
from soundwave.core.rust_bridge import is_rust_enabled
from .styles import ensure_settings_css_loaded


class AboutPage(Adw.PreferencesPage):
    def __init__(self, parent_window, settings_dialog):
        super().__init__()
        ensure_settings_css_loaded()
        self.parent_window = parent_window
        self.settings_dialog = settings_dialog

        self.set_title("Acerca de")
        self.set_icon_name("help-about-symbolic")

        self.add(self._build_hero_group())
        self.add(self._build_info_group())
        self.add(self._build_system_group())

        style_manager = Adw.StyleManager.get_default()
        style_manager.connect("notify::dark", self._on_theme_changed)
        self.update_theme_dependent_widgets()

    def _build_hero_group(self) -> Adw.PreferencesGroup:
        header_group = Adw.PreferencesGroup()

        header_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        header_box.set_margin_top(10)
        header_box.set_margin_bottom(8)
        header_box.set_halign(Gtk.Align.CENTER)
        header_group.add(header_box)

        logo_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=24)
        logo_card.add_css_class("about-logo-card")
        logo_card.set_halign(Gtk.Align.CENTER)
        logo_card.set_valign(Gtk.Align.CENTER)
        header_box.append(logo_card)

        app_logo_file = get_icon_path("icono-light-256.png")
        if not app_logo_file.exists():
            app_logo_file = get_icon_path("icono-dark.png")
        if app_logo_file.exists():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    str(app_logo_file), 72, 72, True
                )
                if pixbuf:
                    app_pic = Gtk.Picture.new_for_paintable(
                        Gdk.Texture.new_for_pixbuf(pixbuf)
                    )
                    app_pic.set_size_request(72, 72)
                    app_pic.add_css_class("about-logo")
                    logo_card.append(app_pic)
            except Exception as exc:
                print(f"[AboutPage] Error loading app logo: {exc}")

        sep_lbl = Gtk.Label(label="×")
        sep_lbl.add_css_class("about-logo-sep")
        sep_lbl.set_valign(Gtk.Align.CENTER)
        logo_card.append(sep_lbl)

        self.user_pic_widget = Gtk.Picture()
        self.user_pic_widget.set_size_request(72, 72)
        self.user_pic_widget.add_css_class("about-logo")
        logo_card.append(self.user_pic_widget)

        title_lbl = Gtk.Label()
        title_lbl.set_markup("<b>Soundwave</b>")
        title_lbl.add_css_class("title-1")
        title_lbl.set_margin_top(6)
        title_lbl.set_halign(Gtk.Align.CENTER)
        header_box.append(title_lbl)

        pills_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        pills_row.set_halign(Gtk.Align.CENTER)

        ver_pill = Gtk.Label(label="Versión 1.2.0")
        ver_pill.add_css_class("settings-status-pill")
        pills_row.append(ver_pill)

        rust_on = is_rust_enabled()
        core_txt = (
            "● Rust Core v0.2.0 · DSP 64-bit"
            if rust_on
            else "○ Python GStreamer Core"
        )
        core_pill = Gtk.Label(label=core_txt)
        core_pill.add_css_class("settings-status-pill")
        if rust_on:
            core_pill.add_css_class("connected")
        pills_row.append(core_pill)
        header_box.append(pills_row)

        desc_lbl = Gtk.Label(
            label="Reproductor de audio nativo de alta fidelidad para Linux,\n"
            "con interfaz GTK4/Libadwaita y motor DSP biquad en Rust."
        )
        desc_lbl.add_css_class("body")
        desc_lbl.add_css_class("dim-label")
        desc_lbl.set_wrap(True)
        desc_lbl.set_justify(Gtk.Justification.CENTER)
        desc_lbl.set_halign(Gtk.Align.CENTER)
        header_box.append(desc_lbl)

        return header_group

    def _build_info_group(self) -> Adw.PreferencesGroup:
        info_group = Adw.PreferencesGroup()
        info_group.set_title("Información y Comunidad")

        dev_row = Adw.ActionRow()
        dev_row.set_title("Desarrollador")
        dev_row.set_subtitle("Manuel Pérez (Manuel-Prg)")
        dev_row.add_prefix(Gtk.Image.new_from_icon_name("avatar-default-symbolic"))
        info_group.add(dev_row)

        kofi_row = Adw.ActionRow()
        kofi_row.set_title("Apoyar el proyecto en Ko-fi")
        kofi_row.set_subtitle("ko-fi.com/O5O2PX2PA")
        kofi_row.set_activatable(True)

        self.kofi_icon_img = Gtk.Image()
        kofi_icon_file = get_icon_path("kofi.png")
        if kofi_icon_file.exists():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    str(kofi_icon_file), 24, 24, True
                )
                if pixbuf:
                    self.kofi_icon_img.set_from_pixbuf(pixbuf)
            except Exception:
                self.kofi_icon_img.set_from_icon_name("emblem-favorite-symbolic")
        else:
            self.kofi_icon_img.set_from_icon_name("emblem-favorite-symbolic")
        kofi_row.add_prefix(self.kofi_icon_img)
        kofi_row.add_suffix(Gtk.Image.new_from_icon_name("window-new-symbolic"))
        kofi_row.connect(
            "activated", lambda _r: webbrowser.open("https://ko-fi.com/O5O2PX2PA")
        )
        info_group.add(kofi_row)

        github_row = Adw.ActionRow()
        github_row.set_title("Repositorio y código fuente")
        github_row.set_subtitle("github.com/Manuel-Prg/sounware-reproductor")
        github_row.set_activatable(True)
        self.github_icon_img = Gtk.Image()
        github_row.add_prefix(self.github_icon_img)
        github_row.add_suffix(Gtk.Image.new_from_icon_name("window-new-symbolic"))
        github_row.connect(
            "activated",
            lambda _r: webbrowser.open(
                "https://github.com/Manuel-Prg/sounware-reproductor"
            ),
        )
        info_group.add(github_row)
        return info_group

    def _build_system_group(self) -> Adw.PreferencesGroup:
        system_group = Adw.PreferencesGroup()
        system_group.set_title("Arquitectura y Licencia")

        tech_row = Adw.ActionRow()
        tech_row.set_title("Tecnologías")
        tech_row.set_subtitle("Rust (PyO3 + DSP 64-bit), Python, GTK4, Libadwaita, GStreamer")
        tech_row.add_prefix(Gtk.Image.new_from_icon_name("preferences-system-symbolic"))
        system_group.add(tech_row)

        wayland_row = Adw.ActionRow()
        wayland_row.set_title("Compatibilidad de Escritorio")
        wayland_row.set_subtitle("Wayland nativo (Niri, Hyprland, Sway, KDE Plasma 6, GNOME)")
        wayland_row.add_prefix(Gtk.Image.new_from_icon_name("video-display-symbolic"))
        system_group.add(wayland_row)

        license_row = Adw.ActionRow()
        license_row.set_title("Licencia")
        license_row.set_subtitle("Licencia MIT · Software Libre")
        license_row.add_prefix(
            Gtk.Image.new_from_icon_name("document-properties-symbolic")
        )
        system_group.add(license_row)
        return system_group

    def update_theme_dependent_widgets(self) -> None:
        is_dark = Adw.StyleManager.get_default().get_dark()

        user_logo_name = "icono_black.png" if is_dark else "icono_light.png"
        user_logo_file = get_icon_path(user_logo_name)
        if not user_logo_file.exists():
            user_logo_file = get_icon_path("icono_light.png")
        if user_logo_file.exists():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    str(user_logo_file), 72, 72, True
                )
                if pixbuf:
                    self.user_pic_widget.set_paintable(
                        Gdk.Texture.new_for_pixbuf(pixbuf)
                    )
            except Exception as exc:
                print(f"[AboutPage] Error updating user logo: {exc}")

        github_icon_name = (
            "GitHub_Invertocat_White_Clearspace.svg"
            if is_dark
            else "GitHub_Invertocat_Black_Clearspace.svg"
        )
        github_icon_file = get_icon_path(github_icon_name)
        if github_icon_file.exists():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    str(github_icon_file), 24, 24, True
                )
                if pixbuf:
                    self.github_icon_img.set_from_pixbuf(pixbuf)
            except Exception as exc:
                print(f"[AboutPage] Error updating GitHub icon: {exc}")

    def _on_theme_changed(self, _style_manager, _pspec) -> None:
        self.update_theme_dependent_widgets()
