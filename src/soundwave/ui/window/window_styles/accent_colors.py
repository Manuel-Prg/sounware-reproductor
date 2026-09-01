from gi.repository import Gtk
from soundwave.library.config.config import load_settings
from .css_template import APP_CSS_TEMPLATE

HOVER_COLORS = {
    "#1DB954": "#1ED760",
    "#3584e4": "#4a90e2",
    "#9141ac": "#a352be",
    "#e01b24": "#ec2f38",
    "#ff7800": "#ff8c1a",
    "#f6d32d": "#f8dc4b",
    "#16a085": "#1abc9c",
    "#e01b84": "#eb2f96",
    "#777777": "#888888",
}


def get_accent_colors(accent_hex: str | None = None) -> tuple[str, str, str, str, str]:
    if accent_hex is None:
        settings = load_settings()
        accent_hex = settings.get("accent_color", "#1DB954")

    hover_hex = HOVER_COLORS.get(accent_hex, accent_hex)
    hex_clean = accent_hex.lstrip("#")
    r = int(hex_clean[0:2], 16)
    g = int(hex_clean[2:4], 16)
    b = int(hex_clean[4:6], 16)
    shadow_30 = f"rgba({r}, {g}, {b}, 0.3)"
    shadow_40 = f"rgba({r}, {g}, {b}, 0.4)"
    shadow_45 = f"rgba({r}, {g}, {b}, 0.45)"
    return accent_hex, hover_hex, shadow_30, shadow_40, shadow_45


def build_app_css(accent_hex: str | None = None) -> str:
    accent_hex, hover_hex, shadow_30, shadow_40, shadow_45 = get_accent_colors(accent_hex)
    css = APP_CSS_TEMPLATE
    css = css.replace("ACCENT_HEX_PLACEHOLDER", accent_hex)
    css = css.replace("ACCENT_HOVER_PLACEHOLDER", hover_hex)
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
    accent_hex, hover_hex, shadow_30, shadow_40, shadow_45 = get_accent_colors(accent_hex)
    accent_css = f"""
        @define-color accent_bg_color {accent_hex};
        @define-color accent_color {accent_hex};
        @define-color accent_fg_color #ffffff;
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
