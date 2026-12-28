"""Metadatos de navegación, constantes y constructores visuales reutilizables de Ajustes."""

from __future__ import annotations

from dataclasses import dataclass
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk


@dataclass(frozen=True)
class SettingsNavItem:
    key: str
    category: str
    title: str
    subtitle: str
    icon_name: str
    badge_class: str
    keywords: tuple[str, ...]


ACCENT_COLORS: tuple[tuple[str, str, str], ...] = (
    ("Verde Soundwave", "#1DB954", "swatch-green"),
    ("Azul Cobalto", "#3584e4", "swatch-blue"),
    ("Púrpura", "#9141ac", "swatch-purple"),
    ("Rojo Carmesí", "#e01b24", "swatch-red"),
    ("Naranja Ámbar", "#ff7800", "swatch-orange"),
    ("Turquesa Teal", "#16a085", "swatch-teal"),
    ("Rosa Neón", "#e01b84", "swatch-pink"),
    ("Grafito", "#777777", "swatch-gray"),
)

NAV_ITEMS: tuple[SettingsNavItem, ...] = (
    SettingsNavItem(
        key="appearance",
        category="EXPERIENCIA",
        title="Apariencia",
        subtitle="Tema visual, color de acento e integración con el escritorio",
        icon_name="applications-graphics-symbolic",
        badge_class="badge-purple",
        keywords=("tema", "claro", "oscuro", "sistema", "color", "acento", "kde", "plasma", "widget", "guia"),
    ),
    SettingsNavItem(
        key="playback",
        category="EXPERIENCIA",
        title="Reproducción",
        subtitle="Motor DSP 64-bit, ecualizador, ReplayGain y transiciones",
        icon_name="multimedia-volume-control-symbolic",
        badge_class="badge-blue",
        keywords=("audio", "replaygain", "crossfade", "gapless", "pausa", "ecualizador", "bandas", "dsp", "rust"),
    ),
    SettingsNavItem(
        key="library",
        category="COLECCIÓN",
        title="Librería local",
        subtitle="Carpetas monitoreadas, carátulas y listas M3U8 / PLS",
        icon_name="folder-music-symbolic",
        badge_class="badge-teal",
        keywords=("biblioteca", "carpetas", "escanear", "caratulas", "portadas", "listas", "playlists", "m3u8", "pls"),
    ),
    SettingsNavItem(
        key="sync",
        category="COLECCIÓN",
        title="Sincronización",
        subtitle="Respaldo de valoraciones e historial por carpeta local o WebDAV",
        icon_name="emblem-synchronizing-symbolic",
        badge_class="badge-orange",
        keywords=("sincronizacion", "syncthing", "webdav", "nube", "respaldo", "local"),
    ),
    SettingsNavItem(
        key="connections",
        category="COLECCIÓN",
        title="Conexiones",
        subtitle="Scrobbling automático y estadísticas de cuenta en Last.fm",
        icon_name="network-wireless-symbolic",
        badge_class="badge-pink",
        keywords=("last.fm", "lastfm", "scrobble", "api", "oauth", "estadisticas", "cuenta"),
    ),
    SettingsNavItem(
        key="shortcuts",
        category="SISTEMA",
        title="Atajos de teclado",
        subtitle=" Combinaciones rápidas para controlar el reproductor",
        icon_name="input-keyboard-symbolic",
        badge_class="badge-amber",
        keywords=("atajos", "teclado", "espacio", "ctrl", "pantalla completa", "mini", "letras"),
    ),
    SettingsNavItem(
        key="about",
        category="SISTEMA",
        title="Acerca de",
        subtitle="Versión, motor nativo, créditos, soporte y licencia",
        icon_name="help-about-symbolic",
        badge_class="badge-slate",
        keywords=("acerca", "version", "autor", "ko-fi", "github", "licencia", "mit", "rust"),
    ),
)

SHORTCUT_GROUPS: tuple[tuple[str, tuple[tuple[str, tuple[str, ...]], ...]], ...] = (
    (
        "Reproducción y DSP",
        (
            ("Reproducir / Pausar pista actual", ("Espacio",)),
            ("Siguiente canción", ("Ctrl", "→")),
            ("Canción anterior", ("Ctrl", "←")),
            ("Abrir ecualizador gráfico / paramétrico", ("Ctrl", "E")),
        ),
    ),
    (
        "Navegación y Vistas",
        (
            ("Enfocar búsqueda en la biblioteca", ("Ctrl", "F")),
            ("Limpiar texto de búsqueda", ("Esc",)),
            ("Alternar barra lateral de navegación", ("Ctrl", "B")),
            ("Cambiar a modo Mini-Reproductor", ("Ctrl", "M")),
            ("Abrir ventana de Ajustes", ("Ctrl", ",")),
            ("Alternar pantalla completa", ("F11",)),
        ),
    ),
)


def filter_nav_keys(query: str) -> list[str]:
    """Filtra las secciones de Ajustes por título, subtítulo o palabras clave."""
    norm = query.strip().lower()
    if not norm:
        return [item.key for item in NAV_ITEMS]
    matched: list[str] = []
    for item in NAV_ITEMS:
        haystack = " ".join(
            (item.title, item.subtitle, item.category, " ".join(item.keywords))
        ).lower()
        if norm in haystack:
            matched.append(item.key)
    return matched


def build_nav_badge(icon_name: str, badge_class: str, size: int = 28) -> Gtk.Box:
    badge = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
    badge.set_size_request(size, size)
    badge.set_halign(Gtk.Align.CENTER)
    badge.set_valign(Gtk.Align.CENTER)
    badge.add_css_class("settings-nav-badge")
    badge.add_css_class(badge_class)

    icon = Gtk.Image.new_from_icon_name(icon_name)
    icon.set_pixel_size(15 if size <= 30 else 18)
    icon.set_hexpand(True)
    icon.set_vexpand(True)
    icon.set_halign(Gtk.Align.CENTER)
    icon.set_valign(Gtk.Align.CENTER)
    badge.append(icon)
    return badge


def build_page_hero(
    icon_name: str,
    badge_class: str,
    title: str,
    subtitle: str,
    trailing_widget: Gtk.Widget | None = None,
) -> Adw.PreferencesGroup:
    group = Adw.PreferencesGroup()
    card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    card.add_css_class("settings-hero-card")
    card.set_valign(Gtk.Align.CENTER)

    card.append(build_nav_badge(icon_name, badge_class, size=38))

    text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    text_col.set_hexpand(True)
    text_col.set_valign(Gtk.Align.CENTER)

    t_lbl = Gtk.Label(label=title)
    t_lbl.add_css_class("settings-hero-title")
    t_lbl.set_xalign(0)
    text_col.append(t_lbl)

    s_lbl = Gtk.Label(label=subtitle.strip())
    s_lbl.add_css_class("settings-hero-subtitle")
    s_lbl.set_xalign(0)
    s_lbl.set_wrap(True)
    text_col.append(s_lbl)

    card.append(text_col)
    if trailing_widget is not None:
        trailing_widget.set_valign(Gtk.Align.CENTER)
        card.append(trailing_widget)

    group.add(card)
    return group
