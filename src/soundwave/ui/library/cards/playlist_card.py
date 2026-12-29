"""Tarjeta visual de Lista de Reproducción con portada cuadrada aleatoria y controles sin solapamiento."""

from __future__ import annotations

import hashlib

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Pango

from soundwave.ui.components.art_cache import (
    load_random_playlist_art_texture,
    resolve_random_playlist_cover_song_id,
)


def build_playlist_card_widget(view, pl) -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.set_size_request(156, -1)
    box.add_css_class("playlist-card")
    box.set_halign(Gtk.Align.CENTER)
    box.set_valign(Gtk.Align.START)
    box.set_hexpand(False)

    overlay = Gtk.Overlay()
    overlay.set_size_request(144, 144)
    overlay.set_halign(Gtk.Align.CENTER)
    overlay.set_valign(Gtk.Align.CENTER)
    overlay.set_hexpand(False)
    overlay.set_vexpand(False)

    clip_box = Gtk.Box()
    clip_box.add_css_class("playlist-cover-clip")
    clip_box.set_overflow(Gtk.Overflow.HIDDEN)
    clip_box.set_size_request(144, 144)
    clip_box.set_halign(Gtk.Align.CENTER)
    clip_box.set_valign(Gtk.Align.CENTER)

    art_texture = load_random_playlist_art_texture(view.db, pl.id, pl.song_ids, size=148)
    if art_texture is not None:
        pic = Gtk.Picture.new_for_paintable(art_texture)
        pic.set_size_request(144, 144)
        pic.set_can_shrink(True)
        pic.set_content_fit(Gtk.ContentFit.COVER)
        clip_box.append(pic)
    else:
        grad_idx = int(hashlib.md5(pl.name.encode("utf-8")).hexdigest(), 16) % 8
        fallback = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        fallback.set_size_request(144, 144)
        fallback.add_css_class("playlist-cover-fallback")
        fallback.add_css_class(f"playlist-icon-grad-{grad_idx}")

        icon_w = Gtk.Image.new_from_icon_name("playlist-symbolic")
        icon_w.set_pixel_size(38)
        icon_w.set_halign(Gtk.Align.CENTER)
        icon_w.set_valign(Gtk.Align.CENTER)
        icon_w.set_hexpand(True)
        icon_w.set_vexpand(True)
        fallback.append(icon_w)
        clip_box.append(fallback)

    overlay.set_child(clip_box)

    # Botón discreto de eliminar en la esquina superior derecha de la portada
    delete_btn = Gtk.Button.new_from_icon_name("user-trash-symbolic")
    delete_btn.set_css_classes(["playlist-delete-btn", "circular"])
    delete_btn.set_size_request(30, 30)
    delete_btn.set_halign(Gtk.Align.END)
    delete_btn.set_valign(Gtk.Align.START)
    delete_btn.set_margin_top(8)
    delete_btn.set_margin_end(8)
    delete_btn.set_tooltip_text("Eliminar lista")
    delete_btn.connect(
        "clicked",
        lambda _b, pid=pl.id, pname=pl.name: _delete_playlist(view, pid, pname),
    )
    overlay.add_overlay(delete_btn)

    # Botón de reproducción en la esquina inferior derecha de la portada
    play_btn = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
    play_btn.set_css_classes(["playlist-play-btn", "circular"])
    play_btn.set_size_request(42, 42)
    play_btn.set_halign(Gtk.Align.END)
    play_btn.set_valign(Gtk.Align.END)
    play_btn.set_margin_bottom(8)
    play_btn.set_margin_end(8)
    play_btn.set_tooltip_text("Reproducir lista")
    play_btn.connect("clicked", lambda _b, plist=pl: view._on_playlist_play(plist))
    overlay.add_overlay(play_btn)

    box.append(overlay)

    title = Gtk.Label(label=pl.name)
    title.set_ellipsize(Pango.EllipsizeMode.END)
    title.set_max_width_chars(17)
    title.set_lines(1)
    title.set_xalign(0.5)
    title.add_css_class("playlist-card-title")
    box.append(title)

    num_songs = len(pl.song_ids)
    desc_text = f"{num_songs} canción" if num_songs == 1 else f"{num_songs} canciones"
    subtitle = Gtk.Label(label=desc_text)
    subtitle.set_ellipsize(Pango.EllipsizeMode.END)
    subtitle.set_max_width_chars(18)
    subtitle.set_lines(1)
    subtitle.set_xalign(0.5)
    subtitle.add_css_class("playlist-card-subtitle")
    box.append(subtitle)

    gesture = Gtk.GestureClick()
    gesture.set_button(0)
    gesture.connect(
        "pressed",
        lambda g, _n, _x, _y, plist=pl: _on_card_pressed(view, g, plist),
    )
    box.add_controller(gesture)
    return box


def _delete_playlist(view, playlist_id: int, playlist_name: str) -> None:
    view.db.delete_playlist(playlist_id)
    view.add_toast(Adw.Toast.new(f"Lista «{playlist_name}» eliminada"))
    view._populate_playlists()
    root = view.get_native()
    if root and hasattr(root, "_refresh_sidebar_counts"):
        root._refresh_sidebar_counts()


def _on_card_pressed(view, gesture: Gtk.GestureClick, plist) -> None:
    btn = gesture.get_current_button()
    if btn == 1:
        view._show_playlist_songs(plist)
    elif btn == 3:
        _show_playlist_context_menu(view, gesture.get_widget(), plist)


def _show_playlist_context_menu(view, anchor: Gtk.Widget, plist) -> None:
    popover = Gtk.Popover()
    popover.set_parent(anchor)
    popover.set_has_arrow(True)

    menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    menu.add_css_class("song-context-box")

    open_btn = Gtk.Button(label="Abrir lista")
    open_btn.add_css_class("flat")
    open_btn.set_halign(Gtk.Align.FILL)
    open_btn.connect("clicked", lambda _b: (popover.popdown(), view._show_playlist_songs(plist)))
    menu.append(open_btn)

    if plist.song_ids:
        repick_btn = Gtk.Button(label="Otra carátula al azar")
        repick_btn.add_css_class("flat")
        repick_btn.set_halign(Gtk.Align.FILL)

        def on_repick(_b):
            popover.popdown()
            resolve_random_playlist_cover_song_id(
                view.db, plist.id, plist.song_ids, force_repick=True
            )
            view._populate_playlists()

        repick_btn.connect("clicked", on_repick)
        menu.append(repick_btn)

    del_btn = Gtk.Button(label="Eliminar lista")
    del_btn.add_css_class("flat")
    del_btn.add_css_class("destructive-action")
    del_btn.set_halign(Gtk.Align.FILL)
    del_btn.connect(
        "clicked",
        lambda _b: (popover.popdown(), _delete_playlist(view, plist.id, plist.name)),
    )
    menu.append(del_btn)

    popover.set_child(menu)
    popover.popup()
