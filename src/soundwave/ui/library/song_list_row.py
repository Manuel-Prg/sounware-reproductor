"""Constructor y binder de filas virtualizadas para Gtk.ListView con soporte de reordenamiento."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, GObject, Gtk, Pango

from soundwave.library.database.database import Song


def build_virtual_song_row(owner) -> Gtk.Box:
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    row.add_css_class("song-row")
    row.set_margin_top(4)
    row.set_margin_bottom(4)
    row.set_margin_start(10)
    row.set_margin_end(10)

    pl_prefix = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    pl_prefix.set_valign(Gtk.Align.CENTER)
    pl_prefix.set_visible(False)

    drag_icon = Gtk.Image.new_from_icon_name("list-drag-handle-symbolic")
    drag_icon.add_css_class("playlist-drag-handle")
    drag_icon.set_tooltip_text("Arrastra para cambiar de posición")
    pl_prefix.append(drag_icon)

    pos_lbl = Gtk.Label(label="01")
    pos_lbl.add_css_class("song-track-num")
    pos_lbl.set_size_request(24, -1)
    pos_lbl.set_xalign(0.5)
    pl_prefix.append(pos_lbl)
    row.append(pl_prefix)

    text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    text_box.set_hexpand(True)
    text_box.set_valign(Gtk.Align.CENTER)

    title_lbl = Gtk.Label(xalign=0.0)
    title_lbl.add_css_class("title")
    title_lbl.set_ellipsize(Pango.EllipsizeMode.END)

    subtitle_lbl = Gtk.Label(xalign=0.0)
    subtitle_lbl.add_css_class("subtitle")
    subtitle_lbl.add_css_class("dim-label")
    subtitle_lbl.set_ellipsize(Pango.EllipsizeMode.END)

    text_box.append(title_lbl)
    text_box.append(subtitle_lbl)
    row.append(text_box)

    pl_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
    pl_actions.set_valign(Gtk.Align.CENTER)
    pl_actions.set_visible(False)

    up_btn = Gtk.Button.new_from_icon_name("go-up-symbolic")
    up_btn.set_css_classes(["flat", "circular", "playlist-reorder-btn"])
    up_btn.set_tooltip_text("Subir posición")
    pl_actions.append(up_btn)

    down_btn = Gtk.Button.new_from_icon_name("go-down-symbolic")
    down_btn.set_css_classes(["flat", "circular", "playlist-reorder-btn"])
    down_btn.set_tooltip_text("Bajar posición")
    pl_actions.append(down_btn)

    rm_btn = Gtk.Button.new_from_icon_name("list-remove-symbolic")
    rm_btn.set_css_classes(["flat", "circular", "playlist-reorder-btn"])
    rm_btn.set_tooltip_text("Quitar de esta lista")
    pl_actions.append(rm_btn)
    row.append(pl_actions)

    fav_btn = Gtk.Button.new_from_icon_name("emblem-favorite-symbolic")
    fav_btn.set_valign(Gtk.Align.CENTER)
    fav_btn.set_css_classes(["flat", "circular"])
    row.append(fav_btn)

    menu_btn = Gtk.Button.new_from_icon_name("view-more-symbolic")
    menu_btn.set_valign(Gtk.Align.CENTER)
    menu_btn.set_css_classes(["flat", "circular"])
    menu_btn.set_tooltip_text("Más opciones")
    row.append(menu_btn)

    dur_lbl = Gtk.Label(label="")
    dur_lbl.add_css_class("dim-label")
    dur_lbl.set_valign(Gtk.Align.CENTER)
    dur_lbl.set_size_request(38, -1)
    dur_lbl.set_xalign(1.0)
    row.append(dur_lbl)

    _attach_reorder_dnd(owner, row)

    row._pl_prefix = pl_prefix
    row._pos_lbl = pos_lbl
    row._pl_actions = pl_actions
    row._up_btn = up_btn
    row._down_btn = down_btn
    row._rm_btn = rm_btn
    row._fav_btn = fav_btn
    row._menu_btn = menu_btn
    row._dur_lbl = dur_lbl
    row._title_lbl = title_lbl
    row._subtitle_lbl = subtitle_lbl
    row._row_pos = 0
    row._reorder_active = False
    row._cleanup = lambda: None
    return row


def _attach_reorder_dnd(owner, row: Gtk.Box) -> None:
    drag_src = Gtk.DragSource.new()
    drag_src.set_actions(Gdk.DragAction.MOVE)
    drag_src.connect(
        "prepare",
        lambda _s, _x, _y, r=row: (
            Gdk.ContentProvider.new_for_value(int(r._song.id))
            if getattr(r, "_reorder_active", False) and getattr(r, "_song", None)
            else None
        ),
    )
    row.add_controller(drag_src)

    drop_tgt = Gtk.DropTarget.new(GObject.TYPE_INT, Gdk.DragAction.MOVE)
    drop_tgt.connect(
        "drop",
        lambda _t, val, _x, _y, r=row: (
            owner.move_playlist_song_to_index(int(val), int(r._row_pos))
            if getattr(r, "_reorder_active", False)
            else False
        ),
    )
    row.add_controller(drop_tgt)


def bind_virtual_song_row(
    owner,
    row: Gtk.Box,
    song: Song,
    position: int = 0,
    allow_playlist_reorder: bool = False,
) -> None:
    if hasattr(row, "_cleanup") and row._cleanup:
        try:
            row._cleanup()
        except Exception:
            pass

    row._title_lbl.set_markup(f"<b>{GLib.markup_escape_text(song.display_title)}</b>")
    row._subtitle_lbl.set_text(f"{song.display_artist} · {song.display_album}")
    row._row_pos = position

    if song.id == owner._current_song_id:
        row.add_css_class("now-playing-row")
    else:
        row.remove_css_class("now-playing-row")

    in_playlist = allow_playlist_reorder and (getattr(owner, "_current_playlist_id", None) is not None)
    manual_order = in_playlist and getattr(owner, "_song_sort_criteria", "title") == "playlist"
    total_items = owner._songs_store.get_n_items()

    row._reorder_active = manual_order
    row._pl_prefix.set_visible(in_playlist)
    row._pl_actions.set_visible(in_playlist)
    if in_playlist:
        row._pos_lbl.set_text(f"{position + 1:02d}")
        row._up_btn.set_sensitive(manual_order and position > 0)
        row._down_btn.set_sensitive(manual_order and position < (total_items - 1))

    fav_btn = row._fav_btn
    if song.rating >= 4:
        fav_btn.remove_css_class("song-fav-inactive")
        fav_btn.add_css_class("song-fav-active")
    else:
        fav_btn.remove_css_class("song-fav-active")
        fav_btn.add_css_class("song-fav-inactive")

    def on_fav_clicked(btn, s=song):
        new_r = 0 if s.rating >= 4 else 5
        owner.db.update_rating(s.id, new_r)
        s.rating = new_r
        btn.remove_css_class("song-fav-active" if new_r == 0 else "song-fav-inactive")
        btn.add_css_class("song-fav-inactive" if new_r == 0 else "song-fav-active")

    sig_ids = [
        (fav_btn, fav_btn.connect("clicked", on_fav_clicked)),
        (row._menu_btn, row._menu_btn.connect("clicked", lambda b, s=song: owner._show_song_menu(b, s))),
    ]
    if in_playlist:
        sig_ids.extend(
            [
                (row._up_btn, row._up_btn.connect("clicked", lambda _b, sid=song.id: owner.move_playlist_song(sid, -1))),
                (row._down_btn, row._down_btn.connect("clicked", lambda _b, sid=song.id: owner.move_playlist_song(sid, 1))),
                (row._rm_btn, row._rm_btn.connect("clicked", lambda _b, sid=song.id: owner.remove_song_from_active_playlist(sid))),
            ]
        )

    if song.duration:
        m, s_rem = divmod(int(song.duration), 60)
        row._dur_lbl.set_label(f"{m}:{s_rem:02d}")
    else:
        row._dur_lbl.set_label("")

    row._song = song

    def cleanup():
        for widget, hid in sig_ids:
            try:
                widget.disconnect(hid)
            except Exception:
                pass
        row._song = None

    row._cleanup = cleanup
