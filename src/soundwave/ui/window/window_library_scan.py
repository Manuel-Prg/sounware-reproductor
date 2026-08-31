"""Escaneo de biblioteca y arrastrar y soltar."""

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, Gio, Gdk

from pathlib import Path


class WindowLibraryScanMixin:
    def _setup_drag_drop(self):
        target_type = Gdk.FileList if hasattr(Gdk, "FileList") else Gio.File
        drop_target = Gtk.DropTarget.new(target_type, Gdk.DragAction.COPY)
        drop_target.connect("accept", self._on_drag_accept)
        drop_target.connect("drop", self._on_drag_drop)
        self.add_controller(drop_target)

    def _on_drag_accept(self, drop_target, drop):
        return True

    def _on_drag_drop(self, drop_target, value, x, y):
        if not value:
            return False
        
        gfiles = []
        if hasattr(Gdk, "FileList") and isinstance(value, Gdk.FileList):
            gfiles = value.get_files()
        elif isinstance(value, Gio.File):
            gfiles = [value]
        
        if not gfiles:
            return False
        
        directories = []
        for file in gfiles:
            path_str = file.get_path()
            if not path_str:
                continue
            p = Path(path_str)
            if p.is_dir():
                if p not in directories:
                    directories.append(p)
            elif p.suffix.lower() in (".mp3", ".flac", ".ogg", ".m4a", ".wav", ".wma", ".opus"):
                parent = p.parent
                if parent not in directories:
                    directories.append(parent)
        
        if directories:
            self._start_scan(directories)
            return True
        return False

    def _check_library(self):
        stats = self.db.get_stats()
        if stats["total_songs"] == 0:
            self._show_welcome_dialog()
        else:
            self._refresh_library()

    def _show_welcome_dialog(self):
        dialog = Adw.AlertDialog(
            heading="¡Bienvenido a Soundwave!",
            body="Tu biblioteca está vacía. ¿Quieres escanear tus carpetas de música?",
        )
        dialog.add_response("cancel", "Ahora no")
        dialog.add_response("scan", "Escanear música")
        dialog.set_response_appearance("scan", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("scan")
        dialog.connect("response", self._on_welcome_response)
        dialog.present(self)

    def _on_welcome_response(self, dialog, response):
        if response == "scan":
            self._show_scan_dialog()

    def _show_scan_dialog(self):
        dialog = Adw.AlertDialog(
            heading="Seleccionar carpeta(s)",
            body="Elige una o más carpetas donde tengas tu música.",
        )
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("browse", "Seleccionar carpeta(s)")
        dialog.set_response_appearance("browse", Adw.ResponseAppearance.SUGGESTED)
        dialog.connect("response", self._on_scan_response)
        dialog.present(self)

    def _on_scan_response(self, dialog, response):
        if response == "browse":
            self._open_folder_picker()

    def _open_folder_picker(self):
        if hasattr(Gtk, "FileDialog"):
            dialog = Gtk.FileDialog.new()
            dialog.set_title("Seleccionar carpeta(s) de música")

            def on_folders_selected(dialog, result, *args):
                try:
                    files_list = dialog.select_multiple_folders_finish(result)
                    if files_list:
                        paths = []
                        for i in range(files_list.get_n_items()):
                            gfile = files_list.get_item(i)
                            if gfile and gfile.get_path():
                                paths.append(Path(gfile.get_path()))
                        if paths:
                            self._start_scan(paths)
                except GLib.Error as e:
                    try:
                        file = dialog.select_folder_finish(result)
                        if file and file.get_path():
                            self._start_scan([Path(file.get_path())])
                    except Exception:
                        print("Selección de carpetas cancelada o fallida:", e)

            if hasattr(dialog, "select_multiple_folders"):
                dialog.select_multiple_folders(self, None, on_folders_selected)
            else:
                def on_single_folder(dialog, result, *args):
                    try:
                        file = dialog.select_folder_finish(result)
                        if file and file.get_path():
                            self._start_scan([Path(file.get_path())])
                    except GLib.Error as e:
                        print("Selección de carpeta cancelada:", e)
                dialog.select_folder(self, None, on_single_folder)
        else:
            dialog = Gtk.FileChooserNative.new(
                title="Seleccionar carpeta(s) de música",
                parent=self,
                action=Gtk.FileChooserAction.SELECT_FOLDER,
                accept_label="Seleccionar",
                cancel_label="Cancelar"
            )
            dialog.set_select_multiple(True)
            self._file_chooser = dialog

            def on_response(dialog, response_id):
                if response_id == Gtk.ResponseType.ACCEPT:
                    files_list = dialog.get_files()
                    paths = []
                    if files_list:
                        for i in range(files_list.get_n_items()):
                            gfile = files_list.get_item(i)
                            if gfile and gfile.get_path():
                                paths.append(Path(gfile.get_path()))
                    if paths:
                        self._start_scan(paths)
                self._file_chooser = None

            dialog.connect("response", on_response)
            dialog.show()

    # ─── Scan progress tracking ────────────────────────────────────────────
    _scan_background: bool = False   # True when the scan dialog was dismissed
    _scan_dialog = None

    def _start_scan(self, directory: Path | list[Path]):
        if isinstance(directory, Path):
            directories = [directory]
        else:
            directories = list(directory)

        if not directories:
            return

        from soundwave.library.config.config import load_settings, save_setting
        settings = load_settings()
        dirs = settings.get("music_directories", [])
        
        added_new = False
        for d in directories:
            try:
                dir_str = str(d.resolve(strict=False))
            except Exception:
                dir_str = str(d)
            if dir_str not in dirs:
                dirs.append(dir_str)
                added_new = True

        if added_new:
            save_setting("music_directories", dirs)

        heading_text = f"Escaneando {len(directories)} carpeta(s)..." if len(directories) > 1 else "Escaneando..."

        self._scan_background = False
        self._scan_dialog = Adw.AlertDialog(
            heading=heading_text,
            body="Buscando archivos de música...",
        )
        self._scan_dialog.add_response("background", "Escanear en segundo plano")
        self._scan_dialog.add_response("cancel", "Cancelar")
        self._scan_dialog.set_response_appearance("background", Adw.ResponseAppearance.SUGGESTED)
        self._scan_dialog.connect("response", self._on_scan_dialog_response)
        self._scan_dialog.present(self)

        def scan_task():
            try:
                added, skipped = self.scanner.scan_directories(
                    directories,
                    progress_cb=lambda done, total, msg: GLib.idle_add(
                        lambda d=done, t=total, m=msg: self._update_scan_progress(d, t, m)
                    )
                )
                removed = self.scanner.remove_missing_files()
                GLib.idle_add(lambda: self._on_scan_complete(added, skipped, removed))
            except Exception as e:
                print(f"[Scan] Error: {e}")
                GLib.idle_add(lambda: self._on_scan_error(str(e)))

        import threading
        thread = threading.Thread(target=scan_task, daemon=True)
        thread.start()

    def _on_scan_dialog_response(self, dialog, response):
        if response == "background":
            # User wants to navigate freely — dismiss dialog, keep scanning
            self._scan_background = True
            try:
                dialog.close()
            except Exception:
                pass
            self._scan_dialog = None
            self.add_toast("Escaneando en segundo plano…")
        elif response == "cancel":
            self.scanner.cancel()
            self._scan_dialog = None

    def _update_scan_progress(self, done: int, total: int, msg: str):
        if self._scan_dialog and not self._scan_background:
            try:
                self._scan_dialog.set_body(f"{done}/{total} — {msg}")
            except Exception:
                pass
        return False

    def _on_scan_complete(self, added: int, skipped: int, removed: int = 0):
        if self._scan_dialog:
            try:
                self._scan_dialog.close()
                self._scan_dialog = None
            except Exception:
                pass
        self._scan_background = False
        self._refresh_library()
        self._show_stats_notification(added)
        self._start_folder_watcher()
        msg = f"Escaneo completo: {added} canciones añadidas/actualizadas"
        if removed > 0:
            msg += f" ({removed} obsoletas eliminadas)"
        toast = Adw.Toast.new(msg)
        toast.set_timeout(4)
        self._player_bar.add_toast(toast)

    def _on_scan_error(self, error_msg: str):
        if self._scan_dialog:
            try:
                self._scan_dialog.close()
                self._scan_dialog = None
            except Exception:
                pass
        self._scan_background = False
        toast = Adw.Toast.new(f"Error al escanear: {error_msg}")
        toast.set_timeout(5)
        self._player_bar.add_toast(toast)

    def _show_stats_notification(self, added: int):
        stats = self.db.get_stats()
        msg = f"{stats['total_songs']} canciones, {stats['total_artists']} artistas, {stats['total_albums']} álbumes"
        toast = Adw.Toast.new(msg)
        toast.set_timeout(3)
        self._player_bar.add_toast(toast)

    # ─── Re-scan ───────────────────────────────────────────────────────────

    def _start_rescan(self):
        from soundwave.library.config.config import load_settings
        settings = load_settings()
        dirs = settings.get("music_directories", [])
        if not dirs:
            toast = Adw.Toast.new("No hay carpetas configuradas en la biblioteca.")
            toast.set_timeout(3)
            self._player_bar.add_toast(toast)
            return

        directories = [Path(d) for d in dirs if Path(d).exists()]
        if not directories:
            toast = Adw.Toast.new("Ninguna de las carpetas configuradas existe en el disco.")
            toast.set_timeout(3)
            self._player_bar.add_toast(toast)
            return

        self._scan_background = False
        self._scan_dialog = Adw.AlertDialog(
            heading="Re-escaneando biblioteca...",
            body="Buscando cambios en tus carpetas de música...",
        )
        self._scan_dialog.add_response("background", "Escanear en segundo plano")
        self._scan_dialog.add_response("cancel", "Cancelar")
        self._scan_dialog.set_response_appearance("background", Adw.ResponseAppearance.SUGGESTED)
        self._scan_dialog.connect("response", self._on_scan_dialog_response)
        self._scan_dialog.present(self)

        def scan_task():
            try:
                added, skipped = self.scanner.scan_directories(
                    directories,
                    progress_cb=lambda done, total, msg: GLib.idle_add(
                        lambda d=done, t=total, m=msg: self._update_scan_progress(d, t, m)
                    )
                )
                removed = self.scanner.remove_missing_files()
                GLib.idle_add(lambda: self._on_rescan_complete(added, removed))
            except Exception as e:
                print(f"[Rescan] Error: {e}")
                GLib.idle_add(lambda: self._on_scan_error(str(e)))

        import threading
        thread = threading.Thread(target=scan_task, daemon=True)
        thread.start()

    def _on_rescan_complete(self, added: int, removed: int):
        if self._scan_dialog:
            try:
                self._scan_dialog.close()
                self._scan_dialog = None
            except Exception:
                pass
        self._scan_background = False

        msg = f"Re-escaneo completo: {added} añadidas/actualizadas"
        if removed > 0:
            msg += f", {removed} eliminadas"
        toast = Adw.Toast.new(msg)
        toast.set_timeout(4)
        self._player_bar.add_toast(toast)

        self._refresh_library()
        self._show_stats_notification(added)
        self._start_folder_watcher()
