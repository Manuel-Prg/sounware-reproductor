"""Página de Apariencia: selector visual de tema, muestras de acento e integración de escritorio."""

from __future__ import annotations

from pathlib import Path
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from soundwave.library.config.config import apply_theme, load_settings, save_setting
from .widgets import ACCENT_COLORS, build_page_hero

_THEME_OPTIONS: tuple[tuple[str, str, str, str], ...] = (
    ("system", "Sistema", "Sigue el modo del escritorio", "computer-symbolic"),
    ("light", "Claro", "Interfaz luminosa de alto contraste", "weather-clear-symbolic"),
    ("dark", "Oscuro", "Cristal oscuro ideal para sesiones largas", "weather-clear-night-symbolic"),
)


class AppearancePage(Adw.PreferencesPage):
    def __init__(self, parent_window, settings_dialog):
        super().__init__()
        self.parent_window = parent_window
        self.settings_dialog = settings_dialog
        self._theme_buttons: dict[str, Gtk.Button] = {}
        self._swatch_buttons: dict[str, Gtk.Button] = {}

        self.set_title("Apariencia")
        self.set_icon_name("applications-graphics-symbolic")

        self.add(
            build_page_hero(
                "applications-graphics-symbolic",
                "badge-purple",
                "Apariencia",
                "Personaliza el tema visual, la paleta dinámica de acento y la integración con tu entorno.",
            )
        )

        self.add(self._build_theme_group())
        self.add(self._build_accent_group())
        self.add(self._build_desktop_group())

    def _detect_current_theme_key(self) -> str:
        saved = load_settings().get("theme")
        if saved in ("system", "light", "dark"):
            return saved
        scheme = Adw.StyleManager.get_default().get_color_scheme()
        if scheme in (Adw.ColorScheme.PREFER_LIGHT, Adw.ColorScheme.FORCE_LIGHT):
            return "light"
        if scheme in (Adw.ColorScheme.PREFER_DARK, Adw.ColorScheme.FORCE_DARK):
            return "dark"
        return "system"

    def _build_theme_group(self) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup()
        group.set_title("Tema de la interfaz")
        group.set_description("Elige cómo se adapta Soundwave a la iluminación de tu entorno")

        cards_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        cards_row.set_homogeneous(True)

        current_key = self._detect_current_theme_key()
        for key, label, desc, icon_name in _THEME_OPTIONS:
            btn = Gtk.Button()
            btn.add_css_class("flat")
            btn.add_css_class("settings-theme-card")
            if key == current_key:
                btn.add_css_class("active")

            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            col.set_halign(Gtk.Align.START)

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            top.append(Gtk.Image.new_from_icon_name(icon_name))
            t_lbl = Gtk.Label(label=label)
            t_lbl.add_css_class("heading")
            top.append(t_lbl)
            col.append(top)

            d_lbl = Gtk.Label(label=desc)
            d_lbl.add_css_class("caption")
            d_lbl.add_css_class("dim-label")
            d_lbl.set_xalign(0)
            d_lbl.set_wrap(True)
            col.append(d_lbl)

            btn.set_child(col)
            btn.connect("clicked", lambda _b, k=key: self._on_theme_selected(k))
            cards_row.append(btn)
            self._theme_buttons[key] = btn

        group.add(cards_row)
        return group

    def _on_theme_selected(self, theme_key: str) -> None:
        apply_theme(theme_key)
        save_setting("theme", theme_key)
        for key, btn in self._theme_buttons.items():
            if key == theme_key:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")

    def _build_accent_group(self) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup()
        group.set_title("Color de acento")
        group.set_description("Define el color base para controles activos, ondas e indicadores")

        row = Adw.ActionRow()
        row.set_title("Paleta principal")

        current_hex = load_settings().get("accent_color", "#1DB954")
        self._accent_name_lbl = row
        self._update_accent_subtitle(current_hex)

        swatches_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        swatches_box.set_valign(Gtk.Align.CENTER)

        for name, hex_code, css_cls in ACCENT_COLORS:
            btn = Gtk.Button()
            btn.add_css_class("settings-swatch-btn")
            btn.add_css_class(css_cls)
            btn.set_tooltip_text(f"{name} ({hex_code})")
            btn.set_valign(Gtk.Align.CENTER)

            check_img = Gtk.Image.new_from_icon_name("object-select-symbolic")
            check_img.set_pixel_size(14)
            is_active = hex_code.lower() == current_hex.lower()
            check_img.set_opacity(1.0 if is_active else 0.0)
            if is_active:
                btn.add_css_class("active")
            btn.set_child(check_img)

            btn.connect("clicked", lambda _b, h=hex_code: self._on_accent_selected(h))
            swatches_box.append(btn)
            self._swatch_buttons[hex_code] = btn

        row.add_suffix(swatches_box)
        group.add(row)
        return group

    def _update_accent_subtitle(self, hex_code: str) -> None:
        matched_name = hex_code
        for name, code, _ in ACCENT_COLORS:
            if code.lower() == hex_code.lower():
                matched_name = f"{name} · {code}"
                break
        self._accent_name_lbl.set_subtitle(matched_name)

    def _on_accent_selected(self, hex_code: str) -> None:
        save_setting("accent_color", hex_code)
        self._update_accent_subtitle(hex_code)
        for code, btn in self._swatch_buttons.items():
            is_sel = code.lower() == hex_code.lower()
            child = btn.get_child()
            if child is not None:
                child.set_opacity(1.0 if is_sel else 0.0)
            if is_sel:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")
        if hasattr(self.parent_window, "apply_accent_color"):
            self.parent_window.apply_accent_color(hex_code)

    def _build_desktop_group(self) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup()
        group.set_title("Escritorio y Bienvenida")
        group.set_description("Complementos del entorno gráfico y asistente inicial")

        widget_row = Adw.ActionRow()
        widget_row.set_title("Widget de escritorio Soundwave (KDE Plasma 6)")
        installed_path = Path.home() / ".local/share/plasma/plasmoids/org.soundwave.player"
        if installed_path.exists():
            widget_row.set_subtitle("Plasmoid instalado y listo para añadir al panel o escritorio")
            install_btn = Gtk.Button(label="Reinstalar")
        else:
            widget_row.set_subtitle("Controla la reproducción directamente desde el panel de KDE")
            install_btn = Gtk.Button(label="Instalar Widget")
            install_btn.add_css_class("suggested-action")

        install_btn.set_valign(Gtk.Align.CENTER)

        def on_install_clicked(_btn):
            try:
                from soundwave.services.plasmoid_installer import install_plasmoid

                ok, msg = install_plasmoid()
                if ok:
                    widget_row.set_subtitle(
                        "Plasmoid instalado y listo para añadir al panel o escritorio"
                    )
                    install_btn.set_label("Reinstalar")
                    install_btn.remove_css_class("suggested-action")
                    self.settings_dialog.add_toast(
                        "Widget de Soundwave instalado en KDE Plasma 6"
                    )
                else:
                    self.settings_dialog._show_error(f"Error al instalar widget: {msg}")
            except Exception as exc:
                self.settings_dialog._show_error(f"Error al instalar widget: {exc}")

        install_btn.connect("clicked", on_install_clicked)
        widget_row.add_suffix(install_btn)
        group.add(widget_row)

        onboarding_row = Adw.ActionRow()
        onboarding_row.set_title("Asistente de bienvenida")
        onboarding_row.set_subtitle("Vuelve a abrir el recorrido guiado de configuración inicial")
        onboarding_btn = Gtk.Button(label="Mostrar guía")
        onboarding_btn.set_valign(Gtk.Align.CENTER)
        onboarding_btn.connect("clicked", self._on_onboarding_clicked)
        onboarding_row.add_suffix(onboarding_btn)
        group.add(onboarding_row)
        return group

    def _on_onboarding_clicked(self, _btn) -> None:
        self.settings_dialog.close()
        from soundwave.ui.window.onboarding import OnboardingWindow

        OnboardingWindow(self.parent_window).present()
