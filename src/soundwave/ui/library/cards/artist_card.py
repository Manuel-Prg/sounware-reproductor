import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, Gdk, GdkPixbuf, Pango

from pathlib import Path
from typing import Optional

from soundwave.library.metadata.album_art import get_art_path, CACHE_DIR as ART_CACHE_DIR


def _load_scaled_texture(path: Path, size: int = 120) -> Optional[Gdk.Texture]:
    try:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), size, size, False)
        if pixbuf:
            return Gdk.Texture.new_for_pixbuf(pixbuf)
    except Exception as e:
        print(f"Error loading scaled texture from {path}: {e}")
    return None


def build_artist_card_widget(view, artist: dict) -> Gtk.Box:
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    card.set_size_request(140, -1)
    card.add_css_class("artist-card")
    card.set_halign(Gtk.Align.CENTER)
    card.set_valign(Gtk.Align.START)
    card.set_hexpand(False)

    art_texture = None
    rep_id = artist.get("representative_song_id")
    if rep_id is not None:
        for ext in (".jpg", ".png"):
            cached = ART_CACHE_DIR / f"{rep_id}{ext}"
            if cached.exists():
                art_texture = _load_scaled_texture(cached, 120)
                if art_texture:
                    break
        if not art_texture:
            try:
                art_path = get_art_path(rep_id, view.db)
                if art_path and art_path.exists():
                    art_texture = _load_scaled_texture(art_path, 120)
            except Exception as e:
                print(f"Error getting art path for {rep_id}: {e}")

    avatar = Adw.Avatar(size=120, text=artist["artist"], show_initials=True)
    if art_texture:
        avatar.set_custom_image(art_texture)

    avatar.set_halign(Gtk.Align.CENTER)
    card.append(avatar)

    name = Gtk.Label(label=artist["artist"])
    name.set_ellipsize(Pango.EllipsizeMode.END)
    name.set_max_width_chars(16)
    name.set_lines(1)
    name.set_xalign(0.5)
    name.add_css_class("artist-card-name")
    card.append(name)

    subtitle_text = f"{artist['album_count']} álb. · {artist['song_count']} canc."
    subtitle = Gtk.Label(label=subtitle_text)
    subtitle.set_ellipsize(Pango.EllipsizeMode.END)
    subtitle.set_max_width_chars(18)
    subtitle.set_lines(1)
    subtitle.set_xalign(0.5)
    subtitle.add_css_class("artist-card-subtitle")
    card.append(subtitle)

    gesture = Gtk.GestureClick()
    gesture.connect("pressed", lambda g, n, x, y, name=artist["artist"]: view._on_artist_selected_name(name))
    card.add_controller(gesture)

    return card
