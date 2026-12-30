"""Mixin: vista virtualizada de canciones (Gtk.ListView + Gio.ListStore) con reordenamiento en listas."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk

from soundwave.library.database.database import Song
from soundwave.ui.library.song_list_row import bind_virtual_song_row, build_virtual_song_row
from soundwave.ui.library.song_object import SongObject


class LibrarySongsViewMixin:
    def _build_songs_view(self):
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self._songs_store = Gio.ListStore(item_type=SongObject)
        self._songs_selection = Gtk.SingleSelection(model=self._songs_store)
        self._songs_selection.set_autoselect(False)
        self._songs_selection.set_can_unselect(True)

        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self._song_item_setup)
        factory.connect("bind", self._song_item_bind)
        factory.connect("unbind", self._song_item_unbind)

        self._songs_list_view = Gtk.ListView(model=self._songs_selection, factory=factory)
        self._songs_list_view.set_css_classes(["songs-list"])
        self._songs_list_view.set_single_click_activate(True)
        self._songs_list_view.connect("activate", self._on_listview_activated)
        scrolled.set_child(self._songs_list_view)

        self._songs_stack = Gtk.Stack()
        self._songs_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._songs_stack.set_vexpand(True)

        self._songs_empty_page = Adw.StatusPage()
        self._songs_empty_page.set_icon_name("folder-music-symbolic")
        self._songs_empty_page.set_title("Tu biblioteca está vacía")
        self._songs_empty_page.set_description("Añade tu carpeta de música para empezar a reproducir.")
        self._songs_empty_add_btn = Gtk.Button(label="Añadir música")
        self._songs_empty_add_btn.add_css_class("suggested-action")
        self._songs_empty_add_btn.set_halign(Gtk.Align.CENTER)
        self._songs_empty_add_btn.connect("clicked", lambda _b: self._open_folder_picker_from_view())
        self._songs_empty_page.set_child(self._songs_empty_add_btn)

        self._songs_stack.add_named(scrolled, "list")
        self._songs_stack.add_named(self._songs_empty_page, "empty")
        self._songs_stack.set_visible_child_name("list")

        songs_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        songs_page.set_vexpand(True)
        songs_page.set_hexpand(True)
        if hasattr(self, "_build_songs_filter_bar"):
            songs_page.append(self._build_songs_filter_bar())
        songs_page.append(self._songs_stack)
        self._stack.add_named(songs_page, "songs")

        self._songs_store.connect("items-changed", self._update_songs_empty_state)
        self._songs_list = self._songs_list_view

    def _build_search_view(self):
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self._search_store = Gio.ListStore(item_type=SongObject)
        search_sel = Gtk.SingleSelection(model=self._search_store)
        search_sel.set_autoselect(False)
        search_sel.set_can_unselect(True)
        self._search_selection = search_sel

        search_factory = Gtk.SignalListItemFactory()
        search_factory.connect("setup", self._song_item_setup)
        search_factory.connect("bind", self._search_item_bind)
        search_factory.connect("unbind", self._song_item_unbind)

        self._search_list_view = Gtk.ListView(model=search_sel, factory=search_factory)
        self._search_list_view.set_css_classes(["songs-list"])
        self._search_list_view.set_single_click_activate(True)
        self._search_list_view.connect("activate", self._on_search_listview_activated)
        scrolled.set_child(self._search_list_view)

        self._search_stack = Gtk.Stack()
        self._search_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._search_stack.set_vexpand(True)

        self._search_empty_page = Adw.StatusPage()
        self._search_empty_page.set_icon_name("edit-find-symbolic")
        self._search_empty_page.set_title("Sin resultados")
        self._search_empty_page.set_description("No se encontraron canciones que coincidan con tu búsqueda.")

        self._search_stack.add_named(scrolled, "list")
        self._search_stack.add_named(self._search_empty_page, "empty")
        self._search_stack.set_visible_child_name("list")
        self._stack.add_named(self._search_stack, "search")

        self._search_store.connect("items-changed", self._update_search_empty_state)
        self._search_list = self._search_list_view

    def _open_folder_picker_from_view(self):
        native = self.get_native()
        if native and hasattr(native, "_open_folder_picker"):
            native._open_folder_picker()

    def _set_songs_empty_state(self, icon_name, title, subtitle, show_add_btn=False):
        self._songs_empty_page.set_icon_name(icon_name)
        self._songs_empty_page.set_title(GLib.markup_escape_text(title))
        self._songs_empty_page.set_description(GLib.markup_escape_text(subtitle))
        self._songs_empty_add_btn.set_visible(show_add_btn)

    def _set_search_empty_state(self, icon_name, title, subtitle):
        self._search_empty_page.set_icon_name(icon_name)
        self._search_empty_page.set_title(GLib.markup_escape_text(title))
        self._search_empty_page.set_description(GLib.markup_escape_text(subtitle))

    def _update_songs_empty_state(self, *_args):
        child = "empty" if self._songs_store.get_n_items() == 0 else "list"
        self._songs_stack.set_visible_child_name(child)

    def _update_search_empty_state(self, *_args):
        child = "empty" if self._search_store.get_n_items() == 0 else "list"
        self._search_stack.set_visible_child_name(child)

    def _splice_songs_store(self, objects):
        self._songs_store.splice(0, self._songs_store.get_n_items(), objects)
        self._update_songs_empty_state()

    def _splice_search_store(self, objects):
        self._search_store.splice(0, self._search_store.get_n_items(), objects)
        self._update_search_empty_state()

    def _song_item_setup(self, _factory, list_item):
        list_item.set_child(self._build_song_row_widget())

    def _song_item_bind(self, _factory, list_item):
        song_obj = list_item.get_item()
        if song_obj is not None:
            self._bind_song_row(
                list_item.get_child(),
                song_obj.song,
                position=int(list_item.get_position()),
                allow_playlist_reorder=True,
            )

    def _search_item_bind(self, _factory, list_item):
        song_obj = list_item.get_item()
        if song_obj is not None:
            self._bind_song_row(
                list_item.get_child(),
                song_obj.song,
                position=int(list_item.get_position()),
                allow_playlist_reorder=False,
            )

    def _song_item_unbind(self, _factory, list_item):
        row = list_item.get_child()
        if row and hasattr(row, "_cleanup"):
            row._cleanup()

    def _build_song_row_widget(self) -> Gtk.Box:
        return build_virtual_song_row(self)

    def _bind_song_row(
        self,
        row: Gtk.Box,
        song: Song,
        position: int = 0,
        allow_playlist_reorder: bool = False,
    ):
        bind_virtual_song_row(
            self,
            row,
            song,
            position=position,
            allow_playlist_reorder=allow_playlist_reorder,
        )

    def _on_listview_activated(self, _listview, position: int):
        item = self._songs_store.get_item(position)
        if item is None:
            return
        queue = [obj.song for obj in self._songs_store]
        for cb in self._play_song_cbs:
            cb(item.song, queue)

    def _on_search_listview_activated(self, _listview, position: int):
        item = self._search_store.get_item(position)
        if item is None:
            return
        queue = [obj.song for obj in self._search_store]
        for cb in self._play_song_cbs:
            cb(item.song, queue)

    def _on_song_activated(self, listbox, row):
        song = getattr(row, "_song", None)
        if song is None and hasattr(row, "get_child") and row.get_child():
            song = getattr(row.get_child(), "_song", None)
        if song is None:
            return
        queue = []
        child = listbox.get_first_child()
        while child:
            s = getattr(child, "_song", None)
            if s is None and hasattr(child, "get_child") and child.get_child():
                s = getattr(child.get_child(), "_song", None)
            if s:
                queue.append(s)
            child = child.get_next_sibling()
        for cb in self._play_song_cbs:
            cb(song, queue or self._all_songs)
