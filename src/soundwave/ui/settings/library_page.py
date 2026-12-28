"""Página de Librería Local: carpetas monitoreadas, carátulas y listas M3U8/PLS."""

from __future__ import annotations

from pathlib import Path
import threading
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

from soundwave.library.config.config import load_settings, save_setting
from .playlist_io import prompt_export_playlist, prompt_import_playlist
from .widgets import build_page_hero


class LibraryPage(Adw.PreferencesPage):
    def __init__(self, parent_window, settings_dialog):
        super().__init__()
        self.parent_window = parent_window
        self.settings_dialog = settings_dialog
        self._folder_rows: list[Adw.PreferencesRow] = []

        self.set_title("Librería local")
        self.set_icon_name("folder-music-symbolic")

        self._stats_pill = Gtk.Label(label="")
        self._stats_pill.add_css_class("settings-status-pill")
        self._refresh_stats_pill()

        self.add(
            build_page_hero(
                "folder-music-symbolic",
                "badge-teal",
                "Librería local",
                "Administra las carpetas escaneadas, la descarga de portadas y el intercambio de playlists.",
                trailing_widget=self._stats_pill,
            )
        )

        self.library_group = Adw.PreferencesGroup()
        self.library_group.set_title("Carpetas de música")
        self.library_group.set_description(
            "Soundwave vigila automáticamente cambios en estas ubicaciones"
        )
        self.add(self.library_group)
        self._build_folder_rows()

        self.add(self._build_artwork_group())
        self.add(self._build_playlists_group())

    def _refresh_stats_pill(self) -> None:
        dirs = load_settings().get("music_directories", [])
        song_count = 0
        db = getattr(self.parent_window, "db", None)
        if db and hasattr(db, "get_all_songs"):
            try:
                song_count = len(db.get_all_songs())
            except Exception:
                song_count = 0
        self._stats_pill.set_text(f"{song_count} pistas · {len(dirs)} carpetas")

    def _build_folder_rows(self) -> None:
        for row in self._folder_rows:
            try:
                self.library_group.remove(row)
            except Exception:
                pass
        self._folder_rows = []

        actions_row = Adw.ActionRow()
        actions_row.set_title("Gestionar ubicaciones")
        actions_row.set_subtitle("Agrega nuevos directorios o actualiza los archivos existentes")

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_box.set_valign(Gtk.Align.CENTER)

        rescan_btn = Gtk.Button(label="Re-escanear")
        rescan_btn.connect("clicked", self._on_rescan_clicked)
        btn_box.append(rescan_btn)

        add_btn = Gtk.Button(label="Añadir carpetas…")
        add_btn.add_css_class("suggested-action")
        add_btn.connect("clicked", self._on_scan_clicked)
        btn_box.append(add_btn)

        actions_row.add_suffix(btn_box)
        self.library_group.add(actions_row)
        self._folder_rows.append(actions_row)

        dirs = load_settings().get("music_directories", [])
        if not dirs:
            empty_row = Adw.ActionRow()
            empty_row.set_title("Aún no has agregado carpetas")
            empty_row.set_subtitle("Haz clic en «Añadir carpetas…» para indexar tu colección")
            empty_row.set_sensitive(False)
            self.library_group.add(empty_row)
            self._folder_rows.append(empty_row)
            return

        for folder_path in dirs:
            row = Adw.ActionRow()
            p = Path(folder_path)
            row.set_title(p.name or folder_path)
            mounted = p.exists()
            if mounted:
                row.set_subtitle(folder_path)
                row.add_prefix(Gtk.Image.new_from_icon_name("folder-music-symbolic"))
            else:
                row.set_subtitle(f"{folder_path} (No montada / Desconectada)")
                row.add_prefix(Gtk.Image.new_from_icon_name("folder-remote-symbolic"))

            del_btn = Gtk.Button.new_from_icon_name("user-trash-symbolic")
            del_btn.set_valign(Gtk.Align.CENTER)
            del_btn.set_tooltip_text("Quitar carpeta de la biblioteca")
            del_btn.add_css_class("flat")
            del_btn.add_css_class("destructive-action")
            del_btn.connect(
                "clicked", lambda _b, path=folder_path: self._on_remove_folder(path)
            )
            row.add_suffix(del_btn)

            self.library_group.add(row)
            self._folder_rows.append(row)

    def _build_artwork_group(self) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup()
        group.set_title("Carátulas de álbumes")
        group.set_description("Completa portadas faltantes automáticamente o bajo demanda")

        art_row = Adw.SwitchRow()
        art_row.set_title("Descargar carátulas faltantes automáticamente")
        art_row.set_subtitle("Consulta portadas en línea cuando un archivo local no incluye imagen")
        art_row.set_active(bool(load_settings().get("download_missing_art", False)))
        art_row.connect(
            "notify::active",
            lambda r, _p: save_setting("download_missing_art", r.get_active()),
        )
        group.add(art_row)

        self.batch_art_row = Adw.ActionRow()
        self.batch_art_row.set_title("Buscar carátulas faltantes ahora")
        self.batch_art_row.set_subtitle("Ejecuta una búsqueda en segundo plano para toda la biblioteca")
        self.batch_art_btn = Gtk.Button(label="Buscar ahora")
        self.batch_art_btn.set_valign(Gtk.Align.CENTER)
        self.batch_art_btn.connect("clicked", self._on_batch_art_clicked)
        self.batch_art_row.add_suffix(self.batch_art_btn)
        group.add(self.batch_art_row)
        return group

    def _build_playlists_group(self) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup()
        group.set_title("Listas de reproducción (.m3u8 / .pls)")
        group.set_description("Importa o exporta listas compatibles con otros reproductores")

        multi_row = Adw.SwitchRow()
        multi_row.set_title("Exportar formatos adicionales basados en archivos (.pls)")
        multi_row.set_subtitle("Genera un archivo .pls complementario junto al .m3u8 principal")
        multi_row.set_active(bool(load_settings().get("export_file_based_playlists", False)))
        multi_row.connect(
            "notify::active",
            lambda r, _p: save_setting("export_file_based_playlists", r.get_active()),
        )
        group.add(multi_row)

        io_row = Adw.ActionRow()
        io_row.set_title("Transferencia de listas")
        io_row.set_subtitle("Importa archivos .m3u/.m3u8 o exporta tus listas actuales")

        io_btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        io_btns.set_valign(Gtk.Align.CENTER)

        imp_btn = Gtk.Button(label="Importar…")
        imp_btn.connect(
            "clicked",
            lambda _b: prompt_import_playlist(self.parent_window, self.settings_dialog),
        )
        io_btns.append(imp_btn)

        exp_btn = Gtk.Button(label="Exportar…")
        exp_btn.connect(
            "clicked",
            lambda _b: prompt_export_playlist(self.parent_window, self.settings_dialog),
        )
        io_btns.append(exp_btn)

        io_row.add_suffix(io_btns)
        group.add(io_row)
        return group

    def _on_remove_folder(self, folder_path: str) -> None:
        dirs = list(load_settings().get("music_directories", []))
        if folder_path in dirs:
            dirs.remove(folder_path)
            save_setting("music_directories", dirs)
            self._build_folder_rows()
            self._refresh_stats_pill()
            self.settings_dialog.add_toast(f"Carpeta eliminada: {Path(folder_path).name}")
            if hasattr(self.parent_window, "_start_folder_watcher"):
                self.parent_window._start_folder_watcher()

    def _on_scan_clicked(self, _btn) -> None:
        self.settings_dialog.close()
        self.parent_window._open_folder_picker()

    def _on_rescan_clicked(self, _btn) -> None:
        self.settings_dialog.close()
        if hasattr(self.parent_window, "_start_rescan"):
            self.parent_window._start_rescan()

    def _on_batch_art_clicked(self, _btn) -> None:
        self.batch_art_btn.set_sensitive(False)
        self.batch_art_btn.set_label("Buscando…")
        self.batch_art_row.set_subtitle("Descargando carátulas en segundo plano…")
        db_path = self.parent_window.db.db_path

        def run_batch():
            try:
                from soundwave.library.database.database import Database
                from soundwave.library.metadata.album_art import (
                    download_and_cache_album_art,
                    get_art_path,
                )

                thread_db = Database(db_path)
                try:
                    downloaded = 0
                    for song in thread_db.get_all_songs():
                        if song.id is None:
                            continue
                        existing = get_art_path(song.id, thread_db)
                        if existing and existing.exists():
                            continue
                        if download_and_cache_album_art(song.id, thread_db):
                            downloaded += 1
                finally:
                    thread_db.close()
                GLib.idle_add(self._on_batch_art_complete, downloaded)
            except Exception as exc:
                print(f"[Settings] Error en descarga de carátulas: {exc}")
                GLib.idle_add(self._on_batch_art_complete, -1)

        threading.Thread(target=run_batch, daemon=True).start()

    def _on_batch_art_complete(self, downloaded: int) -> None:
        self.batch_art_btn.set_sensitive(True)
        self.batch_art_btn.set_label("Buscar ahora")
        if downloaded < 0:
            self.batch_art_row.set_subtitle("Error al descargar carátulas.")
        elif downloaded == 0:
            self.batch_art_row.set_subtitle("Todas las canciones ya cuentan con carátula.")
        else:
            self.batch_art_row.set_subtitle(
                f"¡Completado! {downloaded} carátula(s) nueva(s) descargada(s)."
            )
            if hasattr(self.parent_window, "_library_view"):
                GLib.idle_add(self.parent_window._library_view.refresh)
