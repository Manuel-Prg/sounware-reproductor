"""Página de Conexiones: integración OAuth, scrobbling y estadísticas de Last.fm."""

from __future__ import annotations

import threading
from typing import Optional
import webbrowser
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

from .widgets import build_page_hero


class ConnectionsPage(Adw.PreferencesPage):
    def __init__(self, parent_window, settings_dialog, lastfm):
        super().__init__()
        self.parent_window = parent_window
        self.settings_dialog = settings_dialog
        self.lastfm = lastfm

        self._api_key_timeout = None
        self._api_secret_timeout = None
        self._oauth_token: Optional[str] = None
        self._recent_rows: list[Adw.ActionRow] = []

        self.set_title("Conexiones")
        self.set_icon_name("network-wireless-symbolic")

        self._status_pill = Gtk.Label(label="Desconectado")
        self._status_pill.add_css_class("settings-status-pill")

        self.add(
            build_page_hero(
                "network-wireless-symbolic",
                "badge-pink",
                "Conexiones (Last.fm)",
                "Envía tus scrobbles en tiempo real y consulta tu actividad reciente en Last.fm.",
                trailing_widget=self._status_pill,
            )
        )

        lastfm_group = Adw.PreferencesGroup()
        lastfm_group.set_title("Cuenta y Credenciales API")
        lastfm_group.set_description(
            "Obtén tu API Key gratuita en last.fm/api/account/create para vincular tu perfil"
        )
        self.add(lastfm_group)

        self.status_row = Adw.ActionRow()
        self.status_row.set_title("Estado de la sesión")
        lastfm_group.add(self.status_row)

        self.api_key_row = Adw.EntryRow()
        self.api_key_row.set_title("API Key")
        self.api_key_row.set_text(self.lastfm.api_key or "")
        lastfm_group.add(self.api_key_row)

        self.api_secret_row = Adw.PasswordEntryRow()
        self.api_secret_row.set_title("API Secret")
        self.api_secret_row.set_text(self.lastfm.api_secret or "")
        lastfm_group.add(self.api_secret_row)

        actions_row = Adw.ActionRow()
        actions_row.set_title("Vinculación con Last.fm")
        actions_row.set_subtitle("Guarda tus claves y autoriza Soundwave en el navegador")

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_box.set_valign(Gtk.Align.CENTER)

        self.save_api_btn = Gtk.Button(label="Guardar claves")
        self.save_api_btn.connect("clicked", self._on_save_api_credentials)
        btn_box.append(self.save_api_btn)

        self.oauth_btn = Gtk.Button(label="Autorizar en Last.fm")
        self.oauth_btn.add_css_class("suggested-action")
        self.oauth_btn.connect("clicked", self._on_oauth_start)
        btn_box.append(self.oauth_btn)

        self.disconnect_btn = Gtk.Button(label="Desconectar")
        self.disconnect_btn.add_css_class("destructive-action")
        self.disconnect_btn.connect("clicked", self._on_lastfm_disconnect)
        btn_box.append(self.disconnect_btn)

        actions_row.add_suffix(btn_box)
        lastfm_group.add(actions_row)

        self.complete_oauth_row = Adw.ActionRow()
        self.complete_oauth_row.set_title("Confirmar autorización web")
        self.complete_oauth_row.set_subtitle(
            "Haz clic en «Completar» una vez que apruebes el acceso en tu navegador"
        )
        self.complete_oauth_btn = Gtk.Button(label="Completar")
        self.complete_oauth_btn.set_valign(Gtk.Align.CENTER)
        self.complete_oauth_btn.add_css_class("suggested-action")
        self.complete_oauth_btn.connect("clicked", self._on_oauth_complete)
        self.complete_oauth_row.add_suffix(self.complete_oauth_btn)
        self.complete_oauth_row.set_visible(False)
        lastfm_group.add(self.complete_oauth_row)

        self.stats_group = Adw.PreferencesGroup()
        self.stats_group.set_title("Estadísticas de Last.fm")
        self.stats_group.set_visible(False)
        self.add(self.stats_group)

        self.play_count_row = Adw.ActionRow()
        self.play_count_row.set_title("Scrobbles totales")
        self.play_count_row.set_subtitle("Cargando…")
        refresh_btn = Gtk.Button(label="Actualizar")
        refresh_btn.set_valign(Gtk.Align.CENTER)
        refresh_btn.connect("clicked", self._on_refresh_stats)
        self.play_count_row.add_suffix(refresh_btn)
        self.stats_group.add(self.play_count_row)

        self.recent_group = Adw.PreferencesGroup()
        self.recent_group.set_title("Últimas canciones registradas")
        self.recent_group.set_visible(False)
        self.add(self.recent_group)

        self.api_key_row.connect("notify::text", self._on_api_key_changed)
        self.api_secret_row.connect("notify::text", self._on_api_secret_changed)
        self._update_lastfm_ui()

    def _update_lastfm_ui(self) -> None:
        if self.lastfm.connected:
            user = self.lastfm.username or "Usuario"
            self.status_row.set_subtitle(f"Sesión activa como {user}")
            self._status_pill.set_text(f"● {user}")
            self._status_pill.add_css_class("connected")
            self.api_key_row.set_sensitive(False)
            self.api_secret_row.set_sensitive(False)
            self.save_api_btn.set_visible(False)
            self.oauth_btn.set_visible(False)
            self.complete_oauth_row.set_visible(False)
            self.disconnect_btn.set_visible(True)
            self.stats_group.set_visible(True)
            self.recent_group.set_visible(True)
            self._load_lastfm_stats()
        else:
            self._status_pill.set_text("○ Desconectado")
            self._status_pill.remove_css_class("connected")
            if not self.lastfm.configured:
                self.status_row.set_subtitle("Introduce tu API Key y API Secret para comenzar")
                self.oauth_btn.set_sensitive(False)
            else:
                self.status_row.set_subtitle("Credenciales listas · Falta autorizar cuenta")
                self.oauth_btn.set_sensitive(True)
            self.api_key_row.set_sensitive(True)
            self.api_secret_row.set_sensitive(True)
            self.save_api_btn.set_visible(True)
            self.oauth_btn.set_visible(True)
            self.complete_oauth_row.set_visible(False)
            self.disconnect_btn.set_visible(False)
            self.stats_group.set_visible(False)
            self.recent_group.set_visible(False)

    def _on_api_key_changed(self, row, _pspec) -> None:
        if self._api_key_timeout:
            GLib.source_remove(self._api_key_timeout)

        def save():
            self.lastfm.api_key = row.get_text().strip()
            self.lastfm._save_config()
            self._update_lastfm_ui()
            self._api_key_timeout = None
            return False

        self._api_key_timeout = GLib.timeout_add(300, save)

    def _on_api_secret_changed(self, row, _pspec) -> None:
        if self._api_secret_timeout:
            GLib.source_remove(self._api_secret_timeout)

        def save():
            self.lastfm.api_secret = row.get_text().strip()
            self.lastfm._save_config()
            self._update_lastfm_ui()
            self._api_secret_timeout = None
            return False

        self._api_secret_timeout = GLib.timeout_add(300, save)

    def _on_save_api_credentials(self, _btn) -> None:
        self.lastfm.api_key = self.api_key_row.get_text().strip()
        self.lastfm.api_secret = self.api_secret_row.get_text().strip()
        self.lastfm._save_config()
        self._update_lastfm_ui()
        self.settings_dialog.add_toast("Credenciales de API guardadas correctamente")

    def _on_oauth_start(self, _btn) -> None:
        if not self.lastfm.configured:
            self.settings_dialog._show_error("Primero configura la API Key y API Secret.")
            return
        self.oauth_btn.set_sensitive(False)
        self.status_row.set_subtitle("Solicitando token de autorización…")

        def get_token():
            token = self.lastfm.get_auth_token()
            GLib.idle_add(self._on_token_received, token)

        threading.Thread(target=get_token, daemon=True).start()

    def _on_token_received(self, token: Optional[str]) -> None:
        if token:
            self._oauth_token = token
            webbrowser.open(
                f"https://www.last.fm/api/auth/?api_key={self.lastfm.api_key}&token={token}"
            )
            self.status_row.set_subtitle("Autoriza en el navegador y pulsa «Completar»")
            self.oauth_btn.set_visible(False)
            self.complete_oauth_row.set_visible(True)
        else:
            self.oauth_btn.set_sensitive(True)
            self.status_row.set_subtitle("Error al solicitar token")
            self.settings_dialog._show_error(
                "No se pudo obtener el token. Verifica tu API Key y Secret."
            )

    def _on_oauth_complete(self, _btn) -> None:
        if not self._oauth_token:
            self.settings_dialog._show_error("Inicia la autorización nuevamente.")
            return
        self.complete_oauth_btn.set_sensitive(False)
        self.status_row.set_subtitle("Verificando autorización…")

        def complete_auth():
            ok = self.lastfm.complete_auth(self._oauth_token)
            GLib.idle_add(self._on_oauth_complete_done, ok)

        threading.Thread(target=complete_auth, daemon=True).start()

    def _on_oauth_complete_done(self, success: bool) -> None:
        self.complete_oauth_btn.set_sensitive(True)
        if success:
            self._oauth_token = None
            self._update_lastfm_ui()
            self.settings_dialog.add_toast("Conectado a Last.fm correctamente")
        else:
            self.status_row.set_subtitle("Autorización pendiente o rechazada")
            self.settings_dialog._show_error(
                "Asegúrate de haber aprobado el acceso en tu navegador."
            )

    def _on_lastfm_disconnect(self, _btn) -> None:
        self.lastfm.disconnect()
        self._update_lastfm_ui()
        self.settings_dialog.add_toast("Cuenta de Last.fm desconectada")

    def _load_lastfm_stats(self) -> None:
        if not self.lastfm.connected:
            return

        def load_stats():
            try:
                info = self.lastfm.get_user_info()
                tracks = self.lastfm.get_recent_tracks(limit=5)
                GLib.idle_add(self._update_stats_display, info, tracks)
            except Exception as exc:
                print(f"[Settings] Error loading Last.fm stats: {exc}")
                GLib.idle_add(
                    self.play_count_row.set_subtitle, "Error al cargar estadísticas"
                )

        threading.Thread(target=load_stats, daemon=True).start()

    def _update_stats_display(self, user_info: Optional[dict], recent_tracks: list) -> None:
        if user_info:
            self.play_count_row.set_subtitle(
                f"{user_info.get('playcount', '0')} reproducciones registradas"
            )
        for row in self._recent_rows:
            try:
                self.recent_group.remove(row)
            except Exception:
                pass
        self._recent_rows = []

        if not recent_tracks:
            empty = Adw.ActionRow(title="Sin canciones recientes")
            empty.set_sensitive(False)
            self.recent_group.add(empty)
            self._recent_rows.append(empty)
            return

        for track in recent_tracks:
            row = Adw.ActionRow()
            row.set_title(track.get("name", "Desconocido"))
            row.set_subtitle(track.get("artist", {}).get("name", "Desconocido"))
            row.add_prefix(Gtk.Image.new_from_icon_name("audio-x-generic-symbolic"))
            self.recent_group.add(row)
            self._recent_rows.append(row)

    def _on_refresh_stats(self, _btn) -> None:
        self.play_count_row.set_subtitle("Actualizando…")
        self._load_lastfm_stats()
        self.settings_dialog.add_toast("Estadísticas actualizadas")
