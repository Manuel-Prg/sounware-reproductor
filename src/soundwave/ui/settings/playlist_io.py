"""Diálogos y operaciones de importación/exportación de listas M3U8 y PLS."""

from __future__ import annotations

from pathlib import Path
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk

from soundwave.library.config.config import load_settings


def prompt_import_playlist(parent_window, settings_dialog) -> None:
    """Abre el selector de archivos para importar una lista .m3u8 / .m3u."""
    if hasattr(Gtk, "FileDialog"):
        dialog = Gtk.FileDialog.new()
        dialog.set_title("Importar lista de reproducción")

        file_filter = Gtk.FileFilter()
        file_filter.set_name("Listas de reproducción M3U8/M3U (*.m3u8, *.m3u)")
        file_filter.add_pattern("*.m3u8")
        file_filter.add_pattern("*.m3u")

        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(file_filter)
        dialog.set_filters(filters)

        def on_selected(dlg, result):
            try:
                file = dlg.open_finish(result)
                if file and file.get_path():
                    _do_import_playlist(parent_window, settings_dialog, Path(file.get_path()))
            except GLib.Error as err:
                print("Importación cancelada o fallida:", err)

        dialog.open(settings_dialog, None, on_selected)
        return

    chooser = Gtk.FileChooserNative.new(
        title="Importar lista de reproducción",
        parent=settings_dialog,
        action=Gtk.FileChooserAction.OPEN,
        accept_label="Importar",
        cancel_label="Cancelar",
    )
    file_filter = Gtk.FileFilter()
    file_filter.set_name("Listas de reproducción M3U8/M3U (*.m3u8, *.m3u)")
    file_filter.add_pattern("*.m3u8")
    file_filter.add_pattern("*.m3u")
    chooser.add_filter(file_filter)

    def on_response(dlg, response_id):
        if response_id == Gtk.ResponseType.ACCEPT:
            file = dlg.get_file()
            if file and file.get_path():
                _do_import_playlist(parent_window, settings_dialog, Path(file.get_path()))

    chooser.connect("response", on_response)
    chooser.show()


def _do_import_playlist(parent_window, settings_dialog, path: Path) -> None:
    try:
        from soundwave.library.playlists.m3u8 import import_playlist_from_m3u8

        playlist_name = import_playlist_from_m3u8(parent_window.db, path)
        settings_dialog.add_toast(f"Lista «{playlist_name}» importada con éxito")
        if hasattr(parent_window, "_library_view"):
            GLib.idle_add(parent_window._library_view.refresh)
    except Exception as exc:
        print(f"[Import M3U8] Error: {exc}")
        settings_dialog._show_error(f"Error al importar: {exc}")


def prompt_export_playlist(parent_window, settings_dialog) -> None:
    """Muestra el selector de playlist y guarda el archivo .m3u8 (y .pls opcional)."""
    playlists = parent_window.db.get_playlists()
    if not playlists:
        settings_dialog._show_error(
            "No hay listas de reproducción en la biblioteca para exportar."
        )
        return

    from soundwave.ui.library.library_dialogs import ExportPlaylistDialog

    dialog = ExportPlaylistDialog(
        settings_dialog,
        playlists,
        lambda playlist: _prompt_save_destination(parent_window, settings_dialog, playlist),
    )
    dialog.present()


def _prompt_save_destination(parent_window, settings_dialog, playlist) -> None:
    if hasattr(Gtk, "FileDialog"):
        dialog = Gtk.FileDialog.new()
        dialog.set_title(f"Exportar lista '{playlist.name}'")
        dialog.set_initial_name(f"{playlist.name}.m3u8")

        file_filter = Gtk.FileFilter()
        file_filter.set_name("Lista de reproducción M3U8 (*.m3u8)")
        file_filter.add_pattern("*.m3u8")

        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(file_filter)
        dialog.set_filters(filters)

        def on_saved(dlg, result):
            try:
                file = dlg.save_finish(result)
                if file and file.get_path():
                    _do_export_playlist(
                        parent_window, settings_dialog, playlist, Path(file.get_path())
                    )
            except GLib.Error as err:
                print("Exportación cancelada o fallida:", err)

        dialog.save(settings_dialog, None, on_saved)
        return

    chooser = Gtk.FileChooserNative.new(
        title=f"Exportar lista '{playlist.name}'",
        parent=settings_dialog,
        action=Gtk.FileChooserAction.SAVE,
        accept_label="Guardar",
        cancel_label="Cancelar",
    )
    chooser.set_current_name(f"{playlist.name}.m3u8")
    file_filter = Gtk.FileFilter()
    file_filter.set_name("Lista de reproducción M3U8 (*.m3u8)")
    file_filter.add_pattern("*.m3u8")
    chooser.add_filter(file_filter)

    def on_response(dlg, response_id):
        if response_id == Gtk.ResponseType.ACCEPT:
            file = dlg.get_file()
            if file and file.get_path():
                _do_export_playlist(
                    parent_window, settings_dialog, playlist, Path(file.get_path())
                )

    chooser.connect("response", on_response)
    chooser.show()


def _do_export_playlist(parent_window, settings_dialog, playlist, path: Path) -> None:
    try:
        from soundwave.library.playlists.m3u8 import export_playlist_to_m3u8

        also_file_based = bool(load_settings().get("export_file_based_playlists", False))
        export_playlist_to_m3u8(
            parent_window.db,
            playlist.id,
            path,
            also_export_file_based=also_file_based,
        )
        msg = f"Lista «{playlist.name}» exportada con éxito"
        if also_file_based:
            msg += " (.m3u8 y .pls)"
        settings_dialog.add_toast(msg)
    except Exception as exc:
        print(f"[Export M3U8] Error: {exc}")
        settings_dialog._show_error(f"Error al exportar: {exc}")
