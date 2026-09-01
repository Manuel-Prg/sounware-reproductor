import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Pango
import hashlib
from soundwave.library.database.database import NO_GENRE


def build_genre_card_widget(view, g: dict) -> Gtk.Widget:
    overlay = Gtk.Overlay()
    overlay.add_css_class("genre-card")
    overlay.set_valign(Gtk.Align.START)
    
    genre_name = g["genre"]
    genre_hash = int(hashlib.md5(genre_name.encode("utf-8")).hexdigest(), 16)
    gradient_idx = genre_hash % 8
    
    if genre_name == NO_GENRE or genre_name == "Sin género":
        overlay.add_css_class("genre-card-no-genre")
    else:
        overlay.add_css_class(f"genre-card-grad-{gradient_idx}")
        
    overlay.set_size_request(160, 110)
    
    icon = Gtk.Image.new_from_icon_name("folder-music-symbolic")
    icon.set_pixel_size(64)
    icon.set_halign(Gtk.Align.END)
    icon.set_valign(Gtk.Align.END)
    icon.add_css_class("genre-card-bg-icon")
    overlay.add_overlay(icon)
    
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    content.set_margin_start(12)
    content.set_margin_end(12)
    content.set_margin_top(12)
    content.set_margin_bottom(12)
    content.set_valign(Gtk.Align.FILL)
    
    name_label = Gtk.Label(label=genre_name)
    name_label.set_ellipsize(Pango.EllipsizeMode.END)
    name_label.set_max_width_chars(14)
    name_label.set_xalign(0)
    name_label.add_css_class("genre-card-name")
    content.append(name_label)

    count_label = Gtk.Label(label=f"{g['count']} canciones")
    count_label.set_xalign(0)
    count_label.add_css_class("genre-card-count")
    content.append(count_label)
    
    overlay.set_child(content)

    gesture = Gtk.GestureClick()
    gesture.connect("pressed", lambda gesture, n_press, x, y, name=genre_name: view._on_genre_selected(name))
    overlay.add_controller(gesture)

    return overlay
