import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, Gdk, GObject
from typing import Optional
from soundwave.library.database.database import Song


def build_song_row_widget(view, song: Song, playlist_id: Optional[int] = None) -> Adw.ActionRow:
    row = Adw.ActionRow()
    row.add_css_class("song-row")
    row.set_activatable(True)
    row.set_title(GLib.markup_escape_text(song.display_title))
    row.set_subtitle(GLib.markup_escape_text(f"{song.display_artist} · {song.display_album}"))
    
    fav_btn = Gtk.Button.new_from_icon_name("emblem-favorite-symbolic")
    fav_btn.set_valign(Gtk.Align.CENTER)
    fav_btn.set_css_classes(["flat", "circular"])
    
    if song.rating >= 4:
        fav_btn.add_css_class("song-fav-active")
    else:
        fav_btn.add_css_class("song-fav-inactive")
        
    def on_fav_clicked(btn, s=song):
        if s.rating >= 4:
            view.db.update_rating(s.id, 0)
            s.rating = 0
            btn.remove_css_class("song-fav-active")
            btn.add_css_class("song-fav-inactive")
        else:
            view.db.update_rating(s.id, 5)
            s.rating = 5
            btn.remove_css_class("song-fav-inactive")
            btn.add_css_class("song-fav-active")
            
    fav_btn.connect("clicked", on_fav_clicked)
    row.add_suffix(fav_btn)

    menu_btn = Gtk.Button.new_from_icon_name("view-more-symbolic")
    menu_btn.set_valign(Gtk.Align.CENTER)
    menu_btn.set_css_classes(["flat", "circular"])
    menu_btn.set_tooltip_text("Más opciones")
    menu_btn.connect("clicked", lambda b, s=song: view._show_song_menu(b, s))
    row.add_suffix(menu_btn)

    if playlist_id is not None:
        handle_img = Gtk.Image.new_from_icon_name("list-drag-handle-symbolic")
        handle_img.set_valign(Gtk.Align.CENTER)
        handle_img.add_css_class("dim-label")
        row.add_prefix(handle_img)
        
        drag_source = Gtk.DragSource.new()
        drag_source.set_actions(Gdk.DragAction.MOVE)
        
        def on_drag_prepare(source, x, y, r=row):
            view._dragged_row = r
            return Gdk.ContentProvider.new_for_value("row")
        drag_source.connect("prepare", on_drag_prepare)
        
        def on_drag_cancel(source, drag, reason):
            view._dragged_row = None
            return False
        drag_source.connect("drag-cancel", on_drag_cancel)
        
        handle_img.add_controller(drag_source)
        
        drop_target = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
        
        def on_enter(target, x, y, target_row=row):
            dragged_row = getattr(view, "_dragged_row", None)
            if dragged_row and dragged_row != target_row:
                listbox = target_row.get_parent()
                if listbox:
                    target_idx = target_row.get_index()
                    listbox.remove(dragged_row)
                    listbox.insert(dragged_row, target_idx)
            return Gdk.DragAction.MOVE
        drop_target.connect("enter", on_enter)
        
        def on_drop(target, value, x, y, target_row=row):
            listbox = target_row.get_parent()
            if listbox:
                song_ids = []
                child = listbox.get_first_child()
                while child:
                    s = getattr(child, "_song", None)
                    if s:
                        song_ids.append(s.id)
                    child = child.get_next_sibling()
                
                view.db.reorder_playlist(playlist_id, song_ids)
                view._playlist_pos_cache = {sid: idx for idx, sid in enumerate(song_ids)}
                view._playlist_pos_cache_id = playlist_id
                
                new_all_songs = []
                for sid in song_ids:
                    s = view.db.get_song(sid)
                    if s:
                        new_all_songs.append(s)
                view._all_songs = new_all_songs
                
                view._dragged_row = None
                return True
            return False
        drop_target.connect("drop", on_drop)
        row.add_controller(drop_target)

        remove_btn = Gtk.Button.new_from_icon_name("list-remove-symbolic")
        remove_btn.set_valign(Gtk.Align.CENTER)
        remove_btn.set_css_classes(["flat", "circular"])
        remove_btn.set_tooltip_text("Quitar de esta lista")
        
        def on_remove_clicked(btn, pid=playlist_id, sid=song.id):
            view.db.remove_from_playlist(pid, sid)
            toast = Adw.Toast.new("Canción quitada de la lista")
            view.add_toast(toast)
            updated_pl = None
            for pl in view.db.get_playlists():
                if pl.id == pid:
                    updated_pl = pl
                    break
            if updated_pl:
                view._show_playlist_songs(updated_pl)
            else:
                view.show_view("playlists")
                
        remove_btn.connect("clicked", on_remove_clicked)
        row.add_suffix(remove_btn)

    if song.duration:
        m, s = divmod(int(song.duration), 60)
        row.add_suffix(Gtk.Label(label=f"{m}:{s:02d}"))

    row._song = song
    return row
