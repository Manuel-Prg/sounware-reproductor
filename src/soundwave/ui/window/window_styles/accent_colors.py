from gi.repository import Gtk
from soundwave.library.config.config import load_settings
from .css_template import APP_CSS_TEMPLATE

HOVER_COLORS = {
    "#1DB954": "#1ED760",
    "#3584e4": "#4a96f0",
    "#9141ac": "#a654c2",
    "#e01b24": "#f0323b",
    "#ff7800": "#ff8f26",
    "#f6d32d": "#f9de52",
    "#16a085": "#1db899",
    "#e01b84": "#f03598",
    "#777777": "#8c8c8c",
}


def _parse_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        return (29, 185, 84)
    try:
        return (
            int(cleaned[0:2], 16),
            int(cleaned[2:4], 16),
            int(cleaned[4:6], 16),
        )
    except ValueError:
        return (29, 185, 84)


def _lighten_hex(r: int, g: int, b: int, amount: float = 0.16) -> str:
    nr = min(255, int(r + (255 - r) * amount))
    ng = min(255, int(g + (255 - g) * amount))
    nb = min(255, int(b + (255 - b) * amount))
    return f"#{nr:02x}{ng:02x}{nb:02x}"


def _contrast_fg(r: int, g: int, b: int) -> str:
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return "#09090b" if luminance > 138 else "#ffffff"


def get_accent_colors(accent_hex: str | None = None) -> tuple[str, str, str, str, str, str]:
    if not accent_hex:
        settings = load_settings()
        accent_hex = settings.get("accent_color", "#1DB954")

    r, g, b = _parse_rgb(accent_hex)
    accent_norm = f"#{r:02x}{g:02x}{b:02x}"
    hover_hex = HOVER_COLORS.get(accent_hex) or HOVER_COLORS.get(accent_norm) or _lighten_hex(r, g, b)
    on_accent = _contrast_fg(r, g, b)
    shadow_30 = f"rgba({r}, {g}, {b}, 0.30)"
    shadow_40 = f"rgba({r}, {g}, {b}, 0.40)"
    shadow_45 = f"rgba({r}, {g}, {b}, 0.48)"
    return accent_hex, hover_hex, on_accent, shadow_30, shadow_40, shadow_45


def build_app_css(accent_hex: str | None = None) -> str:
    accent_hex, hover_hex, on_accent, shadow_30, shadow_40, shadow_45 = get_accent_colors(accent_hex)
    css = APP_CSS_TEMPLATE
    css = css.replace("ACCENT_HEX_PLACEHOLDER", accent_hex)
    css = css.replace("ACCENT_HOVER_PLACEHOLDER", hover_hex)
    css = css.replace("ACCENT_ON_PLACEHOLDER", on_accent)
    css = css.replace("ACCENT_SHADOW_30_PLACEHOLDER", shadow_30)
    css = css.replace("ACCENT_SHADOW_40_PLACEHOLDER", shadow_40)
    css = css.replace("ACCENT_SHADOW_45_PLACEHOLDER", shadow_45)
    return css


def setup_window_css(
    window,
    css_provider: Gtk.CssProvider | None = None,
    accent_hex: str | None = None,
) -> Gtk.CssProvider:
    if css_provider is None:
        css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            window.get_display(),
            css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_USER,
        )
    css_provider.load_from_string(build_app_css(accent_hex))
    return css_provider


def update_accent_colors_css(
    window,
    accent_provider: Gtk.CssProvider | None = None,
    accent_hex: str | None = None,
) -> Gtk.CssProvider:
    accent_hex, hover_hex, on_accent, shadow_30, shadow_40, shadow_45 = get_accent_colors(accent_hex)
    accent_css = f"""
        @define-color accent_bg_color {accent_hex};
        @define-color accent_color {accent_hex};
        @define-color accent_fg_color {on_accent};
        @define-color accent_on_color {on_accent};
        @define-color accent_hover_color {hover_hex};
        @define-color accent_shadow_30 {shadow_30};
        @define-color accent_shadow_40 {shadow_40};
        @define-color accent_shadow_45 {shadow_45};
    """
    if accent_provider is None:
        accent_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            window.get_display(),
            accent_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_USER + 10,
        )
    accent_provider.load_from_string(accent_css)
    return accent_provider
