"""Hoja de estilos Glassmorphism modular e idempotente para la ventana de Ajustes."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk

_SETTINGS_CSS_LOADED = False

SETTINGS_CSS = """
.settings-window {
    background-color: @window_bg_color;
}

.settings-sidebar {
    min-width: 252px;
    background-color: alpha(currentColor, 0.025);
    border-right: 1px solid alpha(currentColor, 0.08);
}

.settings-sidebar-header {
    background: transparent;
    background-color: transparent;
    box-shadow: none;
    border-bottom: none;
}

.settings-content-header {
    background: transparent;
    background-color: transparent;
    box-shadow: none;
    border-bottom: 1px solid alpha(currentColor, 0.06);
}

.settings-search {
    border-radius: 9999px;
    min-height: 34px;
    padding: 0 10px;
    background-color: alpha(currentColor, 0.055);
    border: 1px solid alpha(currentColor, 0.09);
}

.settings-search:focus-within {
    border-color: alpha(@accent_bg_color, 0.65);
    box-shadow: 0 0 0 2px alpha(@accent_bg_color, 0.16);
}

.settings-nav-section-lbl {
    font-size: 10.5px;
    font-weight: 800;
    letter-spacing: 1.1px;
    color: alpha(currentColor, 0.45);
    margin-top: 10px;
    margin-bottom: 3px;
    margin-left: 10px;
}

.settings-nav-btn {
    border-radius: 11px;
    padding: 7px 10px;
    background: transparent;
    border: 1px solid transparent;
    font-weight: 600;
    transition: background-color 0.16s ease, border-color 0.16s ease;
}

.settings-nav-btn:hover {
    background-color: alpha(currentColor, 0.055);
}

.settings-nav-btn.active {
    background-color: alpha(@accent_bg_color, 0.15);
    border-color: alpha(@accent_bg_color, 0.34);
    font-weight: 700;
}

.settings-nav-btn.active .settings-nav-title {
    color: @window_fg_color;
}

.settings-nav-badge {
    min-width: 28px;
    min-height: 28px;
    border-radius: 8px;
    color: #ffffff;
}

.settings-nav-badge image {
    color: #ffffff;
}

.badge-purple { background-image: linear-gradient(135deg, #9b4dca, #6f35b8); }
.badge-blue   { background-image: linear-gradient(135deg, #3b82f6, #1d4ed8); }
.badge-teal   { background-image: linear-gradient(135deg, #14b8a6, #0f766e); }
.badge-orange { background-image: linear-gradient(135deg, #f97316, #c2410c); }
.badge-pink   { background-image: linear-gradient(135deg, #ec4899, #be185d); }
.badge-amber  { background-image: linear-gradient(135deg, #eab308, #b45309); }
.badge-slate  { background-image: linear-gradient(135deg, #64748b, #334155); }

.settings-engine-pill {
    border-radius: 10px;
    padding: 8px 12px;
    background-color: alpha(@accent_bg_color, 0.11);
    border: 1px solid alpha(@accent_bg_color, 0.24);
    font-size: 11.5px;
    font-weight: 700;
    color: @accent_bg_color;
}

.settings-hero-card {
    border-radius: 16px;
    padding: 16px 20px;
    background-color: alpha(currentColor, 0.035);
    background-image: linear-gradient(
        135deg,
        alpha(@accent_bg_color, 0.12) 0%,
        alpha(currentColor, 0.02) 100%
    );
    border: 1px solid alpha(currentColor, 0.08);
}

.settings-hero-title {
    font-size: 19px;
    font-weight: 800;
    letter-spacing: -0.2px;
}

.settings-hero-subtitle {
    font-size: 12.5px;
    color: alpha(currentColor, 0.62);
}

.settings-window list.boxed-list {
    background-color: alpha(currentColor, 0.032);
    border: 1px solid alpha(currentColor, 0.08);
    border-radius: 15px;
    box-shadow: none;
}

.settings-theme-card {
    border-radius: 13px;
    padding: 12px 14px;
    background-color: alpha(currentColor, 0.035);
    border: 1.5px solid alpha(currentColor, 0.09);
    transition: all 0.16s ease;
}

.settings-theme-card:hover {
    background-color: alpha(currentColor, 0.065);
    border-color: alpha(@accent_bg_color, 0.42);
}

.settings-theme-card.active {
    background-color: alpha(@accent_bg_color, 0.14);
    border-color: @accent_bg_color;
    box-shadow: 0 4px 14px alpha(@accent_bg_color, 0.18);
}

.settings-swatch-btn {
    min-width: 36px;
    min-height: 36px;
    padding: 0;
    border-radius: 9999px;
    border: 2px solid rgba(255, 255, 255, 0.22);
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}

.settings-swatch-btn:hover {
    transform: scale(1.12);
}

.settings-swatch-btn.active {
    border: 2.5px solid #ffffff;
    box-shadow: 0 0 0 2px @accent_bg_color, 0 4px 12px rgba(0, 0, 0, 0.35);
    transform: scale(1.10);
}

.swatch-green  { background-color: #1DB954; }
.swatch-blue   { background-color: #3584e4; }
.swatch-purple { background-color: #9141ac; }
.swatch-red    { background-color: #e01b24; }
.swatch-orange { background-color: #ff7800; }
.swatch-teal   { background-color: #16a085; }
.swatch-pink   { background-color: #e01b84; }
.swatch-gray   { background-color: #777777; }

.settings-status-pill {
    border-radius: 9999px;
    padding: 4px 11px;
    font-size: 11.5px;
    font-weight: 700;
    background-color: alpha(currentColor, 0.08);
}

.settings-status-pill.connected {
    background-color: alpha(#1DB954, 0.18);
    color: #2ee56d;
    border: 1px solid alpha(#1DB954, 0.35);
}

.settings-kbd-pill {
    border-radius: 7px;
    padding: 3px 9px;
    font-size: 11.5px;
    font-weight: 800;
    font-family: monospace;
    background-color: alpha(currentColor, 0.08);
    border: 1px solid alpha(currentColor, 0.16);
    box-shadow: 0 2px 0 alpha(currentColor, 0.12);
}

.about-logo-card {
    background-color: alpha(currentColor, 0.04);
    border: 1px solid alpha(currentColor, 0.09);
    border-radius: 18px;
    padding: 16px 28px;
}

.about-logo {
    border-radius: 12px;
}

.about-logo-sep {
    color: alpha(currentColor, 0.45);
    font-weight: 800;
    font-size: 20px;
}
"""


def ensure_settings_css_loaded() -> None:
    """Registra el proveedor CSS de Ajustes una única vez en el display activo."""
    global _SETTINGS_CSS_LOADED
    if _SETTINGS_CSS_LOADED:
        return
    display = Gdk.Display.get_default()
    if display is None:
        return
    provider = Gtk.CssProvider()
    provider.load_from_string(SETTINGS_CSS)
    Gtk.StyleContext.add_provider_for_display(
        display,
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )
    _SETTINGS_CSS_LOADED = True
