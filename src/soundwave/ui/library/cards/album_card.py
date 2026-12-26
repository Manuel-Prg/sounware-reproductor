import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Adw, Gdk, GdkPixbuf, Pango, GLib, Gio

from pathlib import Path
from typing import Optional
import hashlib

from soundwave.library.database.database import UNKNOWN_ARTIST
from soundwave.library.metadata.album_art import get_art_path, CACHE_DIR as ART_CACHE_DIR


def _load_scaled_texture(path: Path, size: int = 120) -> Optional[Gdk.Texture]:
    try:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), size, size, False)
        if pixbuf:
            return Gdk.Texture.new_for_pixbuf(pixbuf)
    except Exception as e:
        print(f"Error loading scaled texture from {path}: {e}")
    return None


def build_album_card_widget(view, album: dict) -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.set_size_request(148, -1)
    box.add_css_class("album-card")
    box.set_halign(Gtk.Align.CENTER)
    box.set_valign(Gtk.Align.START)
    box.set_hexpand(False)

    overlay = Gtk.Overlay()
    overlay.set_size_request(132, 132)
    overlay.set_halign(Gtk.Align.CENTER)
    overlay.set_valign(Gtk.Align.CENTER)
    overlay.set_hexpand(False)
    overlay.set_vexpand(False)

    art_texture = None
    rep_id = album.get("representative_song_id")
    if rep_id is not None:
        for ext in (".jpg", ".png"):
            cached = ART_CACHE_DIR / f"{rep_id}{ext}"
            if cached.exists():
                art_texture = _load_scaled_texture(cached, 136)
                if art_texture:
                    break
        if not art_texture:
            try:
                art_path = get_art_path(rep_id, view.db)
                if art_path and art_path.exists():
                    art_texture = _load_scaled_texture(art_path, 136)
            except Exception as e:
                print(f"Error getting art path for {rep_id}: {e}")

    view_mode = getattr(view, "_album_view_mode", "circle")

    if view_mode == "grid":
        clip_box = Gtk.Box()
        clip_box.add_css_class("album-cover-clip")
        clip_box.set_overflow(Gtk.Overflow.HIDDEN)
        clip_box.set_size_request(132, 132)
        clip_box.set_halign(Gtk.Align.CENTER)
        clip_box.set_valign(Gtk.Align.CENTER)

        if art_texture:
            img = Gtk.Picture.new_for_paintable(art_texture)
            img.set_size_request(132, 132)
            img.set_content_fit(Gtk.ContentFit.COVER)
            img.set_halign(Gtk.Align.CENTER)
            img.set_valign(Gtk.Align.CENTER)
            img.set_hexpand(False)
            img.set_vexpand(False)
            img.add_css_class("album-cover-container")
            clip_box.append(img)
        else:
            fallback = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            fallback.set_size_request(132, 132)
            fallback.set_halign(Gtk.Align.CENTER)
            fallback.set_valign(Gtk.Align.CENTER)
            fallback.set_hexpand(False)
            fallback.set_vexpand(False)
            fallback.add_css_class("album-fallback-square")
            
            initials = album["album"][:2] if album["album"] else "?"
            lbl = Gtk.Label(label=initials.upper())
            lbl.set_halign(Gtk.Align.CENTER)
            lbl.set_valign(Gtk.Align.CENTER)
            lbl.set_hexpand(True)
            lbl.set_vexpand(True)
            fallback.append(lbl)
            
            colors = ["#FF512F", "#3cba92", "#ee0979", "#11998e", "#E94057", "#9733EE", "#1f4037", "#00c6ff"]
            h = int(hashlib.md5(album["album"].encode("utf-8")).hexdigest(), 16)
            bg_color = colors[h % len(colors)]
            
            provider = Gtk.CssProvider()
            provider.load_from_string(f".album-fallback-square {{ background-color: {bg_color}; }}")
            fallback.get_style_context().add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            clip_box.append(fallback)
        overlay.set_child(clip_box)
    else:
        avatar = Adw.Avatar(size=132, text=album["album"], show_initials=True)
        if art_texture:
            avatar.set_custom_image(art_texture)
        avatar.set_halign(Gtk.Align.CENTER)
        overlay.set_child(avatar)

    play_btn = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
    play_btn.set_css_classes(["album-play-btn", "circular"])
    play_btn.set_halign(Gtk.Align.CENTER)
    play_btn.set_valign(Gtk.Align.CENTER)
    play_btn.set_size_request(44, 44)
    
    def on_play_clicked(btn, a=album):
        album_songs = view.db.get_songs_by_album(a["album"], a.get("album_artist", ""))
        if album_songs:
            first = album_songs[0]
            for cb in view._play_song_cbs:
                cb(first, album_songs)
                
    play_btn.connect("clicked", on_play_clicked)
    overlay.add_overlay(play_btn)

    box.append(overlay)

    title = Gtk.Label(label=album["album"])
    title.set_ellipsize(Pango.EllipsizeMode.END)
    title.set_max_width_chars(16)
    title.set_lines(1)
    title.set_xalign(0.5)
    title.add_css_class("album-card-title")
    box.append(title)

    artist_name = album.get("album_artist", "")
    if artist_name == UNKNOWN_ARTIST:
        artist_name = "Artista desconocido"
    artist = Gtk.Label(label=artist_name)
    artist.set_ellipsize(Pango.EllipsizeMode.END)
    artist.set_max_width_chars(18)
    artist.set_lines(1)
    artist.set_xalign(0.5)
    artist.add_css_class("album-card-subtitle")
    box.append(artist)

    gesture = Gtk.GestureClick()
    gesture.set_button(0)
    gesture.connect("pressed", lambda g, n, x, y, a=album: _on_album_card_pressed(view, g, n, x, y, a))
    box.add_controller(gesture)

    return box


def build_album_list_row_widget(view, album: dict) -> Adw.ActionRow:
    row = Adw.ActionRow()
    row.set_activatable(True)
    row.set_title(GLib.markup_escape_text(album["album"]))
    
    artist_name = album.get("album_artist", "")
    if artist_name == UNKNOWN_ARTIST:
        artist_name = "Artista desconocido"
    row.set_subtitle(GLib.markup_escape_text(artist_name))
    
    art_texture = None
    rep_id = album.get("representative_song_id")
    if rep_id is not None:
        for ext in (".jpg", ".png"):
            cached = ART_CACHE_DIR / f"{rep_id}{ext}"
            if cached.exists():
                try:
                    art_texture = Gdk.Texture.new_from_filename(str(cached))
                    break
                except Exception:
                    pass
        if not art_texture:
            try:
                art_path = get_art_path(rep_id, view.db)
                if art_path and art_path.exists():
                    try:
                        art_texture = Gdk.Texture.new_from_filename(str(art_path))
                    except Exception:
                        art_texture = None
            except Exception:
                pass
                
    thumbnail = Gtk.Box()
    thumbnail.set_size_request(40, 40)
    thumbnail.set_halign(Gtk.Align.CENTER)
    thumbnail.set_valign(Gtk.Align.CENTER)
    
    if art_texture:
        img = Gtk.Picture.new_for_paintable(art_texture)
        img.set_size_request(40, 40)
        img.set_content_fit(Gtk.ContentFit.COVER)
        thumbnail.append(img)
        thumbnail.add_css_class("album-list-thumb")
    else:
        initials = album["album"][:1] if album["album"] else "?"
        lbl = Gtk.Label(label=initials.upper())
        thumbnail.append(lbl)
        thumbnail.add_css_class("album-list-thumb-fallback")
        
        colors = ["#FF512F", "#3cba92", "#ee0979", "#11998e", "#E94057", "#9733EE", "#1f4037", "#00c6ff"]
        h = int(hashlib.md5(album["album"].encode("utf-8")).hexdigest(), 16)
        bg_color = colors[h % len(colors)]
        
        provider = Gtk.CssProvider()
        provider.load_from_string(f".album-list-thumb-fallback {{ background-color: {bg_color}; }}")
        thumbnail.get_style_context().add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        
    row.add_prefix(thumbnail)
    
    song_count = album.get("song_count") or 0
    count_lbl = Gtk.Label(label=f"{song_count} canciones" if song_count != 1 else "1 canción")
    count_lbl.add_css_class("dim-label")
    row.add_suffix(count_lbl)
    
    play_btn = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
    play_btn.set_valign(Gtk.Align.CENTER)
    play_btn.set_css_classes(["flat", "circular"])
    play_btn.set_tooltip_text("Reproducir álbum")
    
    def on_play_clicked(btn, a=album):
        album_songs = view.db.get_songs_by_album(a["album"], a.get("album_artist", ""))
        if album_songs:
            first = album_songs[0]
            for cb in view._play_song_cbs:
                cb(first, album_songs)
                
    play_btn.connect("clicked", on_play_clicked)
    row.add_suffix(play_btn)
    
    row.connect("activated", lambda r, a=album: view._on_album_clicked(a))
    
    gesture = Gtk.GestureClick()
    gesture.set_button(3)
    gesture.connect("pressed", lambda g, n, x, y, a=album: _show_album_context_menu(view, g, a))
    row.add_controller(gesture)
    
    row._album = album
    return row


def _on_album_card_pressed(view, gesture, n_press, x, y, album):
    button = gesture.get_current_button()
    if button == 1:
        view._on_album_clicked(album)
    elif button == 3:
        _show_album_context_menu(view, gesture, album)


def _show_album_context_menu(view, gesture, album):
    popover = Gtk.Popover()
    popover.set_parent(gesture.get_widget())

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    
    play_btn = Gtk.Button(label="Reproducir álbum")
    play_btn.set_has_frame(False)
    play_btn.set_halign(Gtk.Align.START)
    play_btn.connect("clicked", lambda b: (popover.popdown(), view._on_album_clicked(album)))
    box.append(play_btn)

    change_cover_btn = Gtk.Button(label="Cambiar carátula...")
    change_cover_btn.set_has_frame(False)
    change_cover_btn.set_halign(Gtk.Align.START)
    change_cover_btn.connect("clicked", lambda b: (popover.popdown(), prompt_custom_cover_dialog(view, album)))
    box.append(change_cover_btn)

    popover.set_child(box)
    popover.popup()


def prompt_custom_cover_dialog(view, album):
    if hasattr(Gtk, "FileDialog"):
        dialog = Gtk.FileDialog.new()
        dialog.set_title("Seleccionar carátula para el álbum")
        
        filter_img = Gtk.FileFilter()
        filter_img.set_name("Imágenes")
        filter_img.add_mime_type("image/jpeg")
        filter_img.add_mime_type("image/png")
        
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(filter_img)
        dialog.set_filters(filters)

        def on_file_selected(dialog, result, *args):
            try:
                file = dialog.open_finish(result)
                if file:
                    _apply_custom_cover(view, album, Path(file.get_path()))
            except GLib.Error as e:
                print("Selección de carátula cancelada o fallida:", e)
        dialog.open(view.get_root(), None, on_file_selected)
    else:
        dialog = Gtk.FileChooserNative.new(
            title="Seleccionar carátula para el álbum",
            parent=view.get_root(),
            action=Gtk.FileChooserAction.OPEN,
            accept_label="Seleccionar",
            cancel_label="Cancelar"
        )
        filter_img = Gtk.FileFilter()
        filter_img.set_name("Imágenes")
        filter_img.add_mime_type("image/jpeg")
        filter_img.add_mime_type("image/png")
        dialog.add_filter(filter_img)

        view._file_chooser = dialog
        def on_response(dialog, response_id):
            if response_id == Gtk.ResponseType.ACCEPT:
                file = dialog.get_file()
                if file:
                    _apply_custom_cover(view, album, Path(file.get_path()))
            view._file_chooser = None
        dialog.connect("response", on_response)
        dialog.show()


def _apply_custom_cover(view, album, file_path: Path):
    try:
        img_bytes = file_path.read_bytes()
        songs = view.db.get_songs_by_album(album["album"], album.get("album_artist", ""))
        if not songs:
            return

        ART_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        for s in songs:
            if s.id is not None:
                cache_path = ART_CACHE_DIR / f"{s.id}.jpg"
                cache_path.write_bytes(img_bytes)
                from soundwave.library.metadata.album_art import _export_art_to_tmp
                _export_art_to_tmp(s.id, cache_path)

        first_song_path = Path(songs[0].filepath)
        album_dir = first_song_path.parent
        if album_dir.exists():
            local_cover = album_dir / "cover.jpg"
            try:
                local_cover.write_bytes(img_bytes)
            except Exception as e:
                print(f"No se pudo guardar la carátula local en {album_dir}: {e}")

        view._populate_albums()

        root = view.get_root()
        if root and hasattr(root, "add_toast"):
            root.add_toast("Carátula aplicada al álbum correctamente")
            
        if view.player.current_song:
            curr = view.player.current_song
            if curr.album == album["album"]:
                if root and hasattr(root, "refresh_current_artwork"):
                    root.refresh_current_artwork()
    except Exception as e:
        print(f"Error al aplicar la carátula personalizada: {e}")
