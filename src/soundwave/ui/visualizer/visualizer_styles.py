"""Estilos CSS del visualizador y del modal de discografía del artista."""

from gi.repository import Gtk, Gdk

VISUALIZER_CSS = """
        .visualizer-bg {
            background-color: #08080a;
        }
        .visualizer-bg-image {
            filter: blur(34px);
            opacity: 0.56;
        }
        .visualizer-bg-dimmer {
            background-color: rgba(10, 10, 14, 0.52);
            background-image: linear-gradient(
                160deg,
                rgba(255, 255, 255, 0.06) 0%,
                rgba(16, 16, 22, 0.20) 45%,
                rgba(0, 0, 0, 0.52) 100%
            );
        }
        .visualizer-art {
            border-radius: 20px;
            box-shadow: 0 20px 48px rgba(0, 0, 0, 0.58);
            background-color: #1e1e24;
            border: 1px solid rgba(255, 255, 255, 0.10);
            min-width: 308px;
            min-height: 308px;
        }
        .visualizer-art-image {
            border-radius: 20px;
            min-width: 308px;
            min-height: 308px;
        }
        .visualizer-title {
            font-size: 21pt;
            font-weight: 800;
            letter-spacing: -0.4px;
            color: #ffffff;
            text-shadow: 0 2px 10px rgba(0, 0, 0, 0.55);
            margin-top: 4px;
        }
        .visualizer-artist {
            font-size: 13pt;
            font-weight: 600;
            color: rgba(255, 255, 255, 0.76);
            text-shadow: 0 2px 6px rgba(0, 0, 0, 0.45);
            transition: color 0.18s ease;
        }
        .visualizer-artist:hover {
            color: #ffffff;
        }
        .visualizer-audio-info {
            font-size: 9pt;
            font-weight: 700;
            letter-spacing: 0.3px;
            font-feature-settings: "tnum";
            color: rgba(255, 255, 255, 0.86);
            background-color: rgba(255, 255, 255, 0.09);
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-radius: 9999px;
            padding: 4px 14px;
            margin-top: 6px;
        }

        /* ── Floating Top-Left Exit Pill ('Cerrar (Esc)') ───────────────── */
        .visualizer-exit-pill {
            background-color: rgba(34, 38, 46, 0.62);
            background-image: linear-gradient(
                180deg,
                rgba(255, 255, 255, 0.14) 0%,
                rgba(255, 255, 255, 0.04) 100%
            );
            border: 1px solid rgba(255, 255, 255, 0.24);
            border-radius: 9999px;
            padding: 3px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.38);
            transition: background-color 0.18s ease, border-color 0.18s ease;
        }
        .visualizer-exit-pill:hover {
            background-color: rgba(48, 54, 64, 0.78);
            border-color: rgba(255, 255, 255, 0.38);
        }
        .visualizer-exit-btn {
            min-width: 34px;
            min-height: 34px;
            padding: 0;
            border-radius: 9999px;
            color: #ffffff;
        }
        .visualizer-exit-btn:hover {
            background-color: rgba(255, 255, 255, 0.12);
        }

        /* ── Floating Artist Discography Modal Overlay ──────────────────── */
        .discography-modal-backdrop {
            background-color: rgba(6, 6, 10, 0.64);
        }
        .discography-modal-card {
            background-color: rgba(20, 20, 26, 0.94);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 20px;
            box-shadow: 0 24px 64px rgba(0, 0, 0, 0.68);
        }
        .discography-modal-header {
            padding: 14px 16px;
            background-color: rgba(255, 255, 255, 0.03);
            border-bottom: 1px solid rgba(255, 255, 255, 0.08);
        }
        .discography-artist-badge {
            border-radius: 9999px;
            background-color: rgba(255, 255, 255, 0.10);
            color: #ffffff;
        }
        .discography-header-title {
            font-size: 12.5pt;
            font-weight: 800;
            color: #ffffff;
        }
        .discography-header-subtitle {
            font-size: 9pt;
            color: rgba(255, 255, 255, 0.56);
        }
        .discography-play-pill {
            border-radius: 9999px;
            padding: 5px 14px;
            font-size: 9.5pt;
            font-weight: 700;
            background-color: rgba(255, 255, 255, 0.11);
            border: 1px solid rgba(255, 255, 255, 0.14);
            color: #ffffff;
            transition: background-color 0.18s ease, transform 0.18s ease;
        }
        .discography-play-pill:hover {
            background-color: rgba(255, 255, 255, 0.20);
            transform: scale(1.03);
        }
        .discography-close-btn {
            color: rgba(255, 255, 255, 0.75);
        }
        .discography-close-btn:hover {
            background-color: rgba(255, 255, 255, 0.12);
            color: #ffffff;
        }

        /* Left Album Navigator Sidebar */
        .discography-albums-sidebar {
            border-right: 1px solid rgba(255, 255, 255, 0.08);
            background-color: rgba(0, 0, 0, 0.18);
        }
        .discography-albums-list {
            padding: 8px;
            background-color: transparent;
        }
        .discography-album-nav-row {
            border-radius: 12px;
            margin: 2px 0;
            background-color: transparent;
            transition: background-color 0.16s ease;
        }
        .discography-album-nav-row:hover {
            background-color: rgba(255, 255, 255, 0.07);
        }
        .discography-album-nav-row:selected {
            background-color: rgba(255, 255, 255, 0.13);
        }
        .discography-nav-title {
            font-size: 9.8pt;
            font-weight: 700;
            color: #ffffff;
        }
        .discography-nav-subtitle {
            font-size: 8.3pt;
            color: rgba(255, 255, 255, 0.52);
            font-feature-settings: "tnum";
        }
        .discography-thumb {
            border-radius: 8px;
            background-color: rgba(255, 255, 255, 0.07);
        }
        .discography-hero-thumb {
            border-radius: 10px;
            box-shadow: 0 6px 16px rgba(0, 0, 0, 0.38);
            background-color: rgba(255, 255, 255, 0.08);
        }
        .discography-thumb-fallback {
            background-color: rgba(255, 255, 255, 0.08);
            color: rgba(255, 255, 255, 0.65);
        }

        /* Right Selected Album Detail & Scrollable Tracklist */
        .discography-detail-pane {
            padding: 0;
        }
        .discography-album-hero {
            padding: 12px 16px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.06);
            background-color: rgba(255, 255, 255, 0.015);
        }
        .discography-detail-album-title {
            font-size: 11.5pt;
            font-weight: 800;
            color: #ffffff;
        }
        .discography-detail-album-meta {
            font-size: 8.8pt;
            color: rgba(255, 255, 255, 0.55);
            font-feature-settings: "tnum";
        }
        .discography-album-play-btn {
            background-color: @accent_bg_color;
            color: @accent_on_color;
            border: none;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.35);
            transition: transform 0.18s ease, background-color 0.18s ease;
        }
        .discography-album-play-btn image {
            color: @accent_on_color;
        }
        .discography-album-play-btn:hover {
            background-color: @accent_hover_color;
            transform: scale(1.08);
        }
        .discography-listbox {
            background-color: transparent;
            padding: 6px 8px 10px 8px;
        }
        .discography-disc-divider {
            font-size: 8pt;
            font-weight: 800;
            letter-spacing: 1.2px;
            color: rgba(255, 255, 255, 0.42);
            padding: 8px 10px 2px 10px;
        }
        .discography-song-row {
            background-color: transparent;
            border-radius: 9px;
            margin: 1px 0;
            transition: background-color 0.15s ease;
        }
        .discography-song-row:hover {
            background-color: rgba(255, 255, 255, 0.08);
        }
        .discography-song-number {
            font-size: 9pt;
            font-feature-settings: "tnum";
            color: rgba(255, 255, 255, 0.42);
        }
        .discography-song-title {
            font-size: 9.8pt;
            font-weight: 500;
            color: rgba(255, 255, 255, 0.90);
        }
        .discography-song-duration {
            font-size: 8.8pt;
            font-feature-settings: "tnum";
            color: rgba(255, 255, 255, 0.48);
        }
        .discography-song-row-current {
            background-color: rgba(255, 255, 255, 0.10);
        }
        .discography-song-icon-current {
            color: #1db954;
        }
        .discography-song-title-current {
            color: #1db954;
            font-weight: 700;
        }
        .discography-song-duration-current {
            color: #1db954;
        }
"""


def load_visualizer_css():
    css_provider = Gtk.CssProvider()
    css_provider.load_from_data(VISUALIZER_CSS.encode("utf-8"))
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(),
        css_provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 10,
    )
