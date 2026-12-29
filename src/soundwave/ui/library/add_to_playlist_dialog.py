"""Modal Libadwaita para agregar o quitar canciones de listas de reproducción existentes o nuevas."""

from __future__ import annotations

import hashlib
from typing import Callable, Optional, Sequence

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Pango

from soundwave.library.database.database import Song
from soundwave.ui.components.art_cache import load_random_playlist_art_texture


def add_escape_close(window: Gtk.Window) -> None:
    ctrl = Gtk.ShortcutController()
    ctrl.set_scope(Gtk.ShortcutScope.MANAGED)
    ctrl.add_shortcut(
        Gtk.Shortcut.new(
            Gtk.ShortcutTrigger.parse_string("Escape"),
            Gtk.CallbackAction.new(lambda *_a: (window.close(), True)[1]),
        )
    )
    window.add_controller(ctrl)


def build_playlist_mini_badge(
    name: str,
    size: int = 34,
    db=None,
    playlist_id: Optional[int] = None,
    song_ids: Optional[Sequence[int]] = None,
) -> Gtk.Box:
    badge = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
    badge.set_size_request(size, size)
    badge.set_valign(Gtk.Align.CENTER)
    badge.set_overflow(Gtk.Overflow.HIDDEN)
    badge.add_css_class("playlist-icon-container")

    tex = (
        load_random_playlist_art_texture(db, playlist_id, song_ids, size=size * 2)
        if (db is not None and song_ids)
        else None
    )
    if tex is not None:
        pic = Gtk.Picture.new_for_paintable(tex)
        pic.set_size_request(size, size)
        pic.set_can_shrink(True)
        pic.set_content_fit(Gtk.ContentFit.COVER)
        badge.append(pic)
        return badge

    idx = int(hashlib.md5(name.encode("utf-8")).hexdigest(), 16) % 8
    badge.add_css_class(f"playlist-icon-grad-{idx}")

    img = Gtk.Image.new_from_icon_name("playlist-symbolic")
    img.set_pixel_size(16)
    img.set_hexpand(True)
    img.set_vexpand(True)
    img.set_halign(Gtk.Align.CENTER)
    img.set_valign(Gtk.Align.CENTER)
    badge.append(img)
    return badge


class AddToPlaylistDialog(Adw.Window):
    """Modal centrado para agregar/quitar pistas en listas existentes o crear una nueva al vuelo."""

    def __init__(
        self,
        parent_window,
        db,
        songs: Sequence[Song],
        on_changed: Optional[Callable[[str], None]] = None,
    ):
        super().__init__(transient_for=parent_window, modal=True)
        self.db = db
        self.songs = [s for s in songs if s and s.id is not None]
        self.on_changed = on_changed
        self._filter_query = ""

        self.set_title("Agregar a lista de reproducción")
        self.set_default_size(450, 520)
        add_escape_close(self)

        self._toast_overlay = Adw.ToastOverlay()
        self.set_content(self._toast_overlay)

        toolbar_view = Adw.ToolbarView()
        self._toast_overlay.set_child(toolbar_view)

        header = Adw.HeaderBar()
        header.add_css_class("green-deck-header")
        toolbar_view.add_top_bar(header)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        outer.set_margin_start(20)
        outer.set_margin_end(20)
        outer.set_margin_top(14)
        outer.set_margin_bottom(18)

        outer.append(self._build_target_banner())
        outer.append(self._build_quick_create_row())

        self._search_entry = Gtk.SearchEntry()
        self._search_entry.add_css_class("pill-search-entry")
        self._search_entry.set_placeholder_text("Filtrar listas de reproducción…")
        self._search_entry.connect("search-changed", self._on_search_changed)
        outer.append(self._search_entry)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)

        self._list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scroll.set_child(self._list_box)
        outer.append(scroll)

        done_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        done_bar.set_halign(Gtk.Align.END)
        done_btn = Gtk.Button(label="Listo")
        done_btn.add_css_class("eq-save-primary-btn")
        done_btn.connect("clicked", lambda _b: self.close())
        done_bar.append(done_btn)
        outer.append(done_bar)

        toolbar_view.set_content(outer)
        self._populate_rows()

    def _build_target_banner(self) -> Gtk.Box:
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        card.add_css_class("playlist-target-banner")

        icon = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
        icon.set_pixel_size(22)
        card.append(icon)

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.set_hexpand(True)

        if len(self.songs) == 1:
            s = self.songs[0]
            title_txt = s.display_title
            sub_txt = f"{s.display_artist} · {s.display_album}"
        else:
            title_txt = f"{len(self.songs)} canciones seleccionadas"
            artists = {s.display_artist for s in self.songs if s.display_artist}
            sub_txt = next(iter(artists)) if len(artists) == 1 else "Varios artistas"

        t_lbl = Gtk.Label(label=title_txt, xalign=0)
        t_lbl.add_css_class("heading")
        t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        s_lbl = Gtk.Label(label=sub_txt, xalign=0)
        s_lbl.add_css_class("caption")
        s_lbl.add_css_class("dim-label")
        s_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        col.append(t_lbl)
        col.append(s_lbl)
        card.append(col)
        return card

    def _build_quick_create_row(self) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._new_entry = Gtk.Entry()
        self._new_entry.set_hexpand(True)
        self._new_entry.add_css_class("playlist-modal-entry")
        self._new_entry.set_placeholder_text("Crear nueva lista y añadir…")
        self._new_entry.connect("activate", lambda _e: self._on_quick_create())
        row.append(self._new_entry)

        create_btn = Gtk.Button()
        create_btn.add_css_class("eq-chip-btn")
        inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        inner.append(Gtk.Image.new_from_icon_name("list-add-symbolic"))
        inner.append(Gtk.Label(label="Crear"))
        create_btn.set_child(inner)
        create_btn.connect("clicked", lambda _b: self._on_quick_create())
        row.append(create_btn)
        return row

    def _on_quick_create(self) -> None:
        name = self._new_entry.get_text().strip()
        if not name:
            return
        pid = self.db.create_playlist(name)
        for s in self.songs:
            self.db.add_to_playlist(pid, s.id)
        self._new_entry.set_text("")
        self._populate_rows()
        msg = f"Lista «{name}» creada ({len(self.songs)} añadida{'s' if len(self.songs) != 1 else ''})"
        self._toast_overlay.add_toast(Adw.Toast.new(msg))
        if self.on_changed:
            self.on_changed(msg)

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        self._filter_query = entry.get_text().strip().lower()
        self._populate_rows()

    def _populate_rows(self) -> None:
        child = self._list_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self._list_box.remove(child)
            child = nxt

        playlists = self.db.get_playlists()
        self._search_entry.set_visible(len(playlists) >= 4 or bool(self._filter_query))

        filtered = [
            pl for pl in playlists if not self._filter_query or self._filter_query in pl.name.lower()
        ]
        if not filtered:
            empty = Gtk.Label(
                label="No tienes listas creadas todavía.\nEscribe un nombre arriba para crear la primera."
                if not playlists
                else "Ninguna lista coincide con el filtro."
            )
            empty.set_justify(Gtk.Justification.CENTER)
            empty.add_css_class("dim-label")
            empty.set_margin_top(28)
            empty.set_margin_bottom(28)
            self._list_box.append(empty)
            return

        target_ids = {s.id for s in self.songs}
        for pl in filtered:
            self._list_box.append(self._build_picker_row(pl, target_ids))

    def _build_picker_row(self, pl, target_ids: set[int]) -> Gtk.Box:
        all_present = bool(target_ids) and target_ids.issubset(set(pl.song_ids))

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.add_css_class("playlist-picker-row")
        row.set_valign(Gtk.Align.CENTER)
        row.append(
            build_playlist_mini_badge(
                pl.name,
                size=38,
                db=self.db,
                playlist_id=pl.id,
                song_ids=pl.song_ids,
            )
        )

        txt_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        txt_col.set_hexpand(True)
        txt_col.set_valign(Gtk.Align.CENTER)

        n_lbl = Gtk.Label(label=pl.name, xalign=0)
        n_lbl.add_css_class("heading")
        n_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        count = len(pl.song_ids)
        c_lbl = Gtk.Label(label=f"{count} canción" if count == 1 else f"{count} canciones", xalign=0)
        c_lbl.add_css_class("caption")
        c_lbl.add_css_class("dim-label")
        txt_col.append(n_lbl)
        txt_col.append(c_lbl)
        row.append(txt_col)

        toggle_btn = Gtk.Button(label="✓ Añadida" if all_present else "+ Añadir")
        toggle_btn.set_valign(Gtk.Align.CENTER)
        toggle_btn.add_css_class("eq-chip-btn")
        if all_present:
            toggle_btn.add_css_class("active")

        def on_toggle(_b, playlist=pl, was_in=all_present):
            if was_in and len(self.songs) == 1:
                self.db.remove_from_playlist(playlist.id, self.songs[0].id)
                msg = f"Quitada de «{playlist.name}»"
            else:
                for s in self.songs:
                    self.db.add_to_playlist(playlist.id, s.id)
                msg = f"Añadida a «{playlist.name}»"
            self._populate_rows()
            self._toast_overlay.add_toast(Adw.Toast.new(msg))
            if self.on_changed:
                self.on_changed(msg)

        toggle_btn.connect("clicked", on_toggle)
        row.append(toggle_btn)
        return row
