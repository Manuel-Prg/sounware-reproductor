"""Estilos CSS del visualizador."""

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
            font-size: 8.8pt;
            font-weight: 700;
            letter-spacing: 0.4px;
            font-feature-settings: "tnum";
            color: rgba(255, 255, 255, 0.78);
            background-color: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 9999px;
            padding: 3px 12px;
            margin-top: 6px;
        }
        .discography-section {
            background-color: rgba(16, 16, 20, 0.74);
            border: 1px solid rgba(255, 255, 255, 0.10);
            border-radius: 18px;
            padding: 18px;
            box-shadow: 0 12px 36px rgba(0, 0, 0, 0.45);
            transition: all 0.3s ease;
        }
        .discography-album-col {
            background-color: rgba(255, 255, 255, 0.03);
            border: 1px solid rgba(255, 255, 255, 0.06);
            border-radius: 14px;
            padding: 12px;
        }
        .discography-header-icon {
            color: #ffffff;
            opacity: 0.9;
        }
        .discography-header-title {
            font-size: 11pt;
            font-weight: 800;
            color: #ffffff;
        }
        .discography-header-subtitle {
            font-size: 8.5pt;
            color: rgba(255, 255, 255, 0.55);
        }
        .discography-listbox {
            background-color: transparent;
            border-radius: 12px;
        }
        .discography-album-icon {
            color: rgba(255, 255, 255, 0.75);
        }
        .discography-album-title {
            font-size: 9.5pt;
            font-weight: 700;
            color: rgba(255, 255, 255, 0.92);
            border-bottom: 1px solid rgba(255, 255, 255, 0.07);
            padding-bottom: 6px;
        }
        .discography-song-row {
            background-color: transparent;
            border-radius: 8px;
            margin: 2px 0;
            transition: background-color 0.15s ease;
        }
        .discography-song-row:hover {
            background-color: rgba(255, 255, 255, 0.08);
        }
        .discography-song-icon {
            color: rgba(255, 255, 255, 0.45);
        }
        .discography-song-title {
            font-size: 9pt;
            color: rgba(255, 255, 255, 0.84);
        }
        .discography-song-duration {
            font-size: 8.5pt;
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
