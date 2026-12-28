"""Página de Sincronización: respaldo de metadatos mediante carpeta local o WebDAV."""

from __future__ import annotations

import threading
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

from soundwave.library.config.config import load_settings, save_setting
from .widgets import build_page_hero

_SYNC_MODES = ("none", "local", "webdav")


class SyncPage(Adw.PreferencesPage):
    def __init__(self, parent_window, settings_dialog):
        super().__init__()
        self.parent_window = parent_window
        self.settings_dialog = settings_dialog

        self.set_title("Sincronización")
        self.set_icon_name("emblem-synchronizing-symbolic")

        self.add(
            build_page_hero(
                "emblem-synchronizing-symbolic",
                "badge-orange",
                "Sincronización",
                "Mantén sincronizadas tus valoraciones, conteos de reproducción y listas entre equipos.",
            )
        )

        sync_group = Adw.PreferencesGroup()
        sync_group.set_title("Proveedor de sincronización")
        sync_group.set_description(
            "Elige entre una carpeta compartida (Syncthing, Nextcloud local) o un servidor WebDAV remoto"
        )
        self.add(sync_group)

        self._mode_row = Adw.ComboRow()
        self._mode_row.set_title("Modo de sincronización")
        self._mode_row.set_subtitle("Destino donde se leerá y guardará soundwave_sync.json")
        self._mode_row.set_model(
            Gtk.StringList.new(
                [
                    "Desactivado",
                    "Carpeta local compartida (ej. Syncthing)",
                    "Servidor WebDAV remoto",
                ]
            )
        )
        sync_group.add(self._mode_row)

        self.local_path_row = Adw.EntryRow()
        self.local_path_row.set_title("Ruta de la carpeta local")
        sync_group.add(self.local_path_row)

        self.webdav_url_row = Adw.EntryRow()
        self.webdav_url_row.set_title("URL del servidor WebDAV")
        sync_group.add(self.webdav_url_row)

        self.webdav_user_row = Adw.EntryRow()
        self.webdav_user_row.set_title("Usuario WebDAV")
        sync_group.add(self.webdav_user_row)

        self.webdav_pass_row = Adw.PasswordEntryRow()
        self.webdav_pass_row.set_title("Contraseña WebDAV")
        sync_group.add(self.webdav_pass_row)

        action_group = Adw.PreferencesGroup()
        action_group.set_title("Ejecución manual")
        self.add(action_group)

        self.trigger_row = Adw.ActionRow()
        self.trigger_row.set_title("Sincronizar biblioteca")
        self.trigger_row.set_subtitle("Fusiona cambios locales y remotos inmediatamente")
        self.sync_now_btn = Gtk.Button(label="Sincronizar ahora")
        self.sync_now_btn.set_valign(Gtk.Align.CENTER)
        self.sync_now_btn.add_css_class("suggested-action")
        self.sync_now_btn.connect("clicked", self._on_sync_now_clicked)
        self.trigger_row.add_suffix(self.sync_now_btn)
        action_group.add(self.trigger_row)

        settings = load_settings()
        cur_mode = settings.get("sync_mode", "none")
        self._mode_row.set_selected(
            _SYNC_MODES.index(cur_mode) if cur_mode in _SYNC_MODES else 0
        )
        self.local_path_row.set_text(settings.get("sync_local_path", ""))
        self.webdav_url_row.set_text(settings.get("sync_webdav_url", ""))
        self.webdav_user_row.set_text(settings.get("sync_webdav_user", ""))
        self.webdav_pass_row.set_text(settings.get("sync_webdav_password", ""))

        self._update_visibility()

        self._mode_row.connect("notify::selected", self._on_mode_changed)
        self.local_path_row.connect(
            "notify::text",
            lambda r, _p: save_setting("sync_local_path", r.get_text().strip()),
        )
        self.webdav_url_row.connect(
            "notify::text",
            lambda r, _p: save_setting("sync_webdav_url", r.get_text().strip()),
        )
        self.webdav_user_row.connect(
            "notify::text",
            lambda r, _p: save_setting("sync_webdav_user", r.get_text().strip()),
        )
        self.webdav_pass_row.connect(
            "notify::text",
            lambda r, _p: save_setting("sync_webdav_password", r.get_text().strip()),
        )

    def _update_visibility(self) -> None:
        sel = self._mode_row.get_selected()
        self.local_path_row.set_visible(sel == 1)
        self.webdav_url_row.set_visible(sel == 2)
        self.webdav_user_row.set_visible(sel == 2)
        self.webdav_pass_row.set_visible(sel == 2)
        self.trigger_row.set_sensitive(sel > 0)

    def _on_mode_changed(self, row, _pspec) -> None:
        sel = row.get_selected()
        mode = _SYNC_MODES[sel] if 0 <= sel < len(_SYNC_MODES) else "none"
        save_setting("sync_mode", mode)
        self._update_visibility()

    def _on_sync_now_clicked(self, _btn) -> None:
        settings = load_settings()
        mode = settings.get("sync_mode", "none")
        if mode == "none":
            return

        self.sync_now_btn.set_sensitive(False)
        self.trigger_row.set_subtitle("Sincronizando cambios en segundo plano…")

        def run_sync():
            success = False
            try:
                from soundwave.services.sync import (
                    sync_with_local_folder,
                    sync_with_webdav,
                )

                if mode == "local":
                    local_path = settings.get("sync_local_path", "")
                    if local_path:
                        success = sync_with_local_folder(
                            self.parent_window.db, local_path
                        )
                elif mode == "webdav":
                    url = settings.get("sync_webdav_url", "")
                    user = settings.get("sync_webdav_user", "")
                    passwd = settings.get("sync_webdav_password", "")
                    if url:
                        success = sync_with_webdav(
                            self.parent_window.db, url, user, passwd
                        )
            except Exception as exc:
                print(f"[Sync UI] Error ejecutando sincronización: {exc}")
            GLib.idle_add(self._on_sync_complete, success)

        threading.Thread(target=run_sync, daemon=True).start()

    def _on_sync_complete(self, success: bool) -> None:
        self.sync_now_btn.set_sensitive(True)
        if success:
            self.trigger_row.set_subtitle("Última sincronización completada con éxito")
            self.settings_dialog.add_toast("Sincronización completada con éxito")
        else:
            self.trigger_row.set_subtitle("No se pudo completar la sincronización; revisa la ruta o credenciales")
            self.settings_dialog._show_error("Error al sincronizar la biblioteca.")
