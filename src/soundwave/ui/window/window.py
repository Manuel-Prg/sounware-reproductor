import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, Gio, Gdk

from pathlib import Path
from typing import Optional

from soundwave.library.database.database import Database, Song
from soundwave.library.scanner.scanner import MusicScanner
from soundwave.library.metadata.album_art import get_art_path
from soundwave.player.engine import Player, PlayerState
from soundwave.ui.player.player_bar import PlayerBar
from soundwave.ui.library.library_view import LibraryView
from soundwave.ui.components.search_bar import SearchBar
from soundwave.ui.player.equalizer import EqualizerDialog
from soundwave.ui.player.mini_player import MiniPlayer
from soundwave.ui.settings import SettingsDialog
from soundwave.ui.lyrics_view import LyricsView
from soundwave.ui.window.window_styles import setup_window_css
from soundwave.ui.window.window_sidebar import WindowSidebarMixin
from soundwave.ui.window.window_library_scan import WindowLibraryScanMixin
from soundwave.ui.window.window_shortcuts import WindowShortcutsMixin


class SoundwaveWindow(Adw.ApplicationWindow, WindowSidebarMixin, WindowLibraryScanMixin, WindowShortcutsMixin):
    def __init__(self, app: Adw.Application, db: Database, player: Player):
        super().__init__(application=app)

        self.db = db
        self.player = player
        self.scanner = MusicScanner(db)
        self._scanner_cancellable: Optional[Gio.Cancellable] = None
        self._current_queue: list[Song] = []
        self._current_queue_source: str = "all"
        self._lastfm = None
        self._scrobbled_song_id: Optional[int] = None
        self._watcher = None
        self._current_accent: Optional[str] = None

        self.set_title("Soundwave")
        self.set_default_size(1100, 720)
        self.set_size_request(410, 480)
        self._responsive_tier = "wide"
        self._setup_css()

        # Full-window glassmorphism overlay for continuous background blur
        self._window_overlay = Gtk.Overlay()

        self._window_bg_picture = Gtk.Picture()
        self._window_bg_picture.set_can_shrink(True)
        self._window_bg_picture.set_content_fit(Gtk.ContentFit.COVER)
        self._window_bg_picture.set_hexpand(True)
        self._window_bg_picture.set_vexpand(True)
        self._window_bg_picture.add_css_class("app-bg-image")
        self._window_overlay.set_child(self._window_bg_picture)

        self._window_bg_dimmer = Gtk.Box()
        self._window_bg_dimmer.set_hexpand(True)
        self._window_bg_dimmer.set_vexpand(True)
        self._window_bg_dimmer.add_css_class("app-bg-dimmer")
        self._window_overlay.add_overlay(self._window_bg_dimmer)

        # Main layout: vertical box
        self._main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self._main_box.set_hexpand(True)
        self._main_box.set_vexpand(True)
        self._window_overlay.add_overlay(self._main_box)

        self.set_content(self._window_overlay)

        # Library view (main content with top 5-pill HeaderBar)
        self._current_view = "all"
        self._library_view = LibraryView(db, player)
        self._library_view.connect_play_song(self._on_play_song)
        self._library_view.connect_queue_song(self._on_queue_song)
        self._library_view.connect_exit_visualizer(self.exit_visualizer)
        self._library_view.connect_show_settings(self._on_show_settings)
        self._library_view.search_entry.connect("search-changed", self._on_search_changed)

        # Lyrics panel overlaid on the right side so Visualizer stays 100% centered
        self._lyrics_view = LyricsView()
        self._lyrics_view.set_visible(False)
        self._lyrics_view.set_size_request(390, -1)
        self._lyrics_view.set_halign(Gtk.Align.END)
        self._lyrics_view.set_valign(Gtk.Align.FILL)
        self._lyrics_view.set_vexpand(True)
        self._lyrics_view.set_hexpand(False)
        self._lyrics_view.set_seek_callback(self._on_lyrics_seek)
        self._lyrics_view.set_close_callback(self._on_toggle_lyrics)

        # Content overlay fills 100% of window width (no collapsible sidebar drawer)
        self._library_view.set_hexpand(True)
        self._library_view.set_vexpand(True)
        self._content_overlay = Gtk.Overlay()
        self._content_overlay.set_hexpand(True)
        self._content_overlay.set_vexpand(True)
        self._content_overlay.set_child(self._library_view)
        self._content_overlay.add_overlay(self._lyrics_view)
        self._main_box.append(self._content_overlay)

        # Player bar at bottom
        self._player_bar = PlayerBar(player, db, self._lastfm)
        self._player_bar.set_vexpand(False)
        self._player_bar.set_valign(Gtk.Align.END)
        self._player_bar.connect_toggle_mini(self._on_toggle_mini)
        self._player_bar.connect_show_equalizer(self._on_show_equalizer)
        self._player_bar.connect_toggle_fullscreen(self._toggle_fullscreen)
        self._player_bar.connect_toggle_sidebar(self._toggle_sidebar)
        self._player_bar.connect_navigate_album(self._on_toggle_visualizer)
        self._player_bar.connect_toggle_lyrics(self._on_toggle_lyrics)
        self._player_bar.connect_add_to_playlist(
            lambda: self._library_view.open_add_to_playlist_dialog(
                self.player.get_current_song()
            )
        )
        self._main_box.append(self._player_bar)

        # Mini player (hidden initially)
        self._mini_player = MiniPlayer(player)
        self._mini_player.connect_restore_window(self._on_restore_from_mini)

        # Set up drag and drop
        self._setup_drag_drop()

        # Set up keyboard shortcuts & responsive breakpoints
        self._setup_shortcuts()
        self._setup_responsive_breakpoints()

        # Scan directory picker on startup (onboarding checked first)
        GLib.idle_add(self._check_onboarding)

        # Connect player signals for MPRIS last.fm integration
        self.player.connect_song(self._on_player_song_changed)
        self.player.connect_position(self._on_player_position_changed)
        self.player.connect_queue(self._on_player_queue_changed)
        self.player.connect_missing_file(self._on_missing_file_encountered)

        # Sync fullscreen button state when window state changes
        self.connect("notify::fullscreened", self._on_fullscreen_changed)

        # Configurar y arrancar FolderWatcher para directorios de música
        self._start_folder_watcher()
        self._run_silent_background_scan()
        self._start_unmounted_folder_poller()
        self.connect("destroy", self._on_destroy)

        # Prompt user on first run about auto album art download & KDE Plasma widget
        GLib.idle_add(self._maybe_prompt_art_download)
        GLib.idle_add(self._maybe_prompt_plasma_widget)

    def apply_accent_color(self, hex_code: str):
        self._current_accent = hex_code
        self._setup_css(hex_code)
        if getattr(self, "_accent_css_provider", None) is not None:
            self._update_accent_css(hex_code)
        if hasattr(self, "_player_bar") and self._player_bar is not None:
            self._player_bar.apply_accent_color(hex_code)
        vis_view = getattr(getattr(self, "_library_view", None), "_visualizer_view", None)
        if vis_view is not None and hasattr(vis_view, "apply_accent_color"):
            vis_view.apply_accent_color(hex_code)

    def _setup_css(self, accent_hex: Optional[str] = None):
        provider = getattr(self, "_css_provider", None)
        self._css_provider = setup_window_css(self, provider, accent_hex)

    def _update_accent_css(self, accent_hex: Optional[str] = None):
        from soundwave.ui.window.window_styles import update_accent_colors_css
        provider = getattr(self, "_accent_css_provider", None)
        self._accent_css_provider = update_accent_colors_css(self, provider, accent_hex)

    def _apply_dynamic_theme(self, _art_path: Optional[Path] = None):
        """Mantiene siempre el color de acento elegido por el usuario (sin teñir widgets con la carátula)."""
        from soundwave.library.config.config import load_settings
        base_accent = load_settings().get("accent_color", "#1DB954")
        if base_accent != self._current_accent:
            self.apply_accent_color(base_accent)

    def _build_toolbar_view(self) -> Adw.ToolbarView:
        tv = Adw.ToolbarView()
        return tv


    def _refresh_library(self):
        self._library_view.refresh()
        self._refresh_sidebar_counts()

    def _refresh_sidebar_counts(self):
        if hasattr(self, "_library_view") and hasattr(self._library_view, "update_queue_badge"):
            self._library_view.update_queue_badge(len(self.player.get_queue()))

    # --- Top navigation ---
    def switch_main_view(self, view_id: str):
        self._current_view = view_id
        self._sync_lyrics_layout_margin()
        self._library_view.show_view(view_id)

    def _on_sidebar_row_activated(self, _listbox, row):
        view_id = getattr(row, "_view_id", "all")
        self.switch_main_view(view_id)

    # --- Search ---
    def _on_search_changed(self, entry):
        query = entry.get_text().strip()
        if query:
            results = self.db.search_songs(query)
            self._library_view.show_search_results(results)
        else:
            self._library_view.show_view(self._current_view)

    # --- Playback ---
    def _on_play_song(self, song: Song, queue: list[Song]):
        self._current_queue = queue
        self.player.set_queue(queue, queue.index(song))

    def _on_queue_song(self, song: Song):
        self.player.add_to_queue(song)

    def _on_player_position_changed(self, pos):
        if self._lyrics_view.get_visible():
            self._lyrics_view.update_position(int(pos.current // 1_000_000))
        self._check_scrobble(pos)

    def _check_scrobble(self, pos):
        duration_s = pos.duration_seconds
        if duration_s <= 0 or pos.current_seconds < min(duration_s * 0.5, 240.0):
            return
        song = self.player.get_current_song()
        if not song or song.id == self._scrobbled_song_id:
            return
        self.db.update_play_count(song.id)
        if self._lastfm and self._lastfm.connected:
            self._lastfm.scrobble(
                song.display_artist,
                song.display_title,
                song.display_album,
                int(song.duration),
            )
        self._scrobbled_song_id = song.id

    def _on_player_queue_changed(self, queue):
        GLib.idle_add(self._refresh_sidebar_counts)

    def set_window_artwork_from_path(self, art_path: Optional[Path]):
        if hasattr(self, "_window_bg_picture"):
            if art_path and art_path.exists():
                try:
                    from gi.repository import GdkPixbuf
                    pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(art_path), 160, 160, True)
                    texture = Gdk.Texture.new_for_pixbuf(pixbuf)
                    self._window_bg_picture.set_paintable(texture)
                    self._window_bg_picture.set_visible(True)
                except Exception as e:
                    print(f"[Window] Error cargando fondo borroso: {e}")
                    self._window_bg_picture.set_paintable(None)
                    self._window_bg_picture.set_visible(False)
            else:
                self._window_bg_picture.set_paintable(None)
                self._window_bg_picture.set_visible(False)

    def _on_player_song_changed(self, song: Optional[Song]):
        self._scrobbled_song_id = None
        if song and self._lastfm and self._lastfm.connected:
            self._lastfm.now_playing(
                song.display_artist, song.display_title, song.display_album,
                int(song.duration)
            )
        self._library_view.highlight_song(song)
        art_path = get_art_path(song.id, self.db) if (song and song.id is not None) else None
        self._player_bar.set_artwork_from_path(art_path)
        self.set_sidebar_artwork_from_path(art_path)
        self.set_window_artwork_from_path(art_path)
        self._apply_dynamic_theme(art_path)
        self._mini_player.set_artwork_from_path(art_path)
        if self._lyrics_view.get_visible() and song:
            self._lyrics_view.load_song(song)

        # If no cover found and auto-download is enabled, fetch it in the background
        if song and song.id is not None and art_path is None:
            from soundwave.library.config.config import load_settings
            if load_settings().get("download_missing_art", False):
                self._start_art_download_for_song(song.id)

        if not song and self._current_view == "visualizer":
            self.exit_visualizer()

    # --- Mini player ---
    def _on_toggle_mini(self):
        if self._mini_player.get_visible():
            self._on_restore_from_mini()
        else:
            self.set_visible(False)
            self._mini_player.set_visible(True)
            self._mini_player.present()

    def _on_restore_from_mini(self):
        self._mini_player.set_visible(False)
        self.set_visible(True)
        self.present()

    # --- Fullscreen ---
    def _toggle_fullscreen(self):
        if self.is_fullscreen():
            self.unfullscreen()
        else:
            self.fullscreen()

    def _on_fullscreen_changed(self, *args):
        self._player_bar.set_fullscreen_state(self.is_fullscreen())

    # --- Legacy sidebar hook (no-op with top navbar) ---
    def _toggle_sidebar(self):
        return None

    def enter_visualizer(self):
        if not self.player.get_current_song() or self._current_view == "visualizer":
            return
        self._previous_view = self._current_view if self._current_view != "visualizer" else "all"
        self._current_view = "visualizer"
        self._sync_lyrics_layout_margin()
        self._library_view.show_view("visualizer")

    def exit_visualizer(self):
        if self._current_view != "visualizer":
            return
        valid_general_tabs = {"all", "albums", "artists", "playlists", "queue"}
        target_view = getattr(self, "_previous_view", "all")
        if target_view not in valid_general_tabs:
            target_view = "all"
        self.switch_main_view(target_view)

    def _on_toggle_visualizer(self):
        if self._current_view == "visualizer":
            self.exit_visualizer()
        else:
            self.enter_visualizer()

    def _on_escape_pressed(self):
        if self._current_view == "visualizer":
            vis = getattr(self._library_view, "_visualizer_view", None)
            if vis is not None and getattr(vis, "_show_discography", False):
                vis._close_discography()
                return
            self.exit_visualizer()
            return
        self._library_view.search_entry.set_text("")

    # --- Navigation from player bar ---
    def _on_navigate_to_album(self):
        song = self.player.get_current_song()
        if not song:
            return
        album_name = song.display_album
        album_artist = song.album_artist or song.artist or ""
        albums = self.db.get_albums()
        for a in albums:
            if a["album"] == album_name and (
                not album_artist or a.get("album_artist", "") == album_artist
            ):
                self._library_view._show_album_details(a)
                break

    # --- Responsive Breakpoints ---
    def _setup_responsive_breakpoints(self):
        self._bp_medium_active = False
        self._bp_narrow_active = False

        def recompute_tier():
            if self._bp_narrow_active:
                tier = "narrow"
            elif self._bp_medium_active:
                tier = "medium"
            else:
                tier = "wide"
            if tier == self._responsive_tier:
                return
            self._responsive_tier = tier
            self._library_view.set_responsive_tier(tier)
            self._player_bar.set_responsive_tier(tier)
            self._lyrics_view.set_size_request(390 if tier == "wide" else 300, -1)
            self._sync_lyrics_layout_margin()

        bp_med = Adw.Breakpoint.new(
            Adw.BreakpointCondition.parse("max-width: 960sp and min-width: 701sp")
        )
        bp_med.connect("apply", lambda *_a: (setattr(self, "_bp_medium_active", True), recompute_tier()))
        bp_med.connect("unapply", lambda *_a: (setattr(self, "_bp_medium_active", False), recompute_tier()))
        self.add_breakpoint(bp_med)

        bp_nar = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 700sp"))
        bp_nar.connect("apply", lambda *_a: (setattr(self, "_bp_narrow_active", True), recompute_tier()))
        bp_nar.connect("unapply", lambda *_a: (setattr(self, "_bp_narrow_active", False), recompute_tier()))
        self.add_breakpoint(bp_nar)

    # --- Lyrics ---
    def _sync_lyrics_layout_margin(self):
        """En el Visualizador o en pantallas compactas el panel flota sin restar ancho a la lista."""
        is_vis = getattr(self, "_current_view", "all") == "visualizer"
        is_compact = getattr(self, "_responsive_tier", "wide") != "wide"
        if is_vis or is_compact:
            self._library_view.set_margin_end(0)
        else:
            self._library_view.set_margin_end(390 if self._lyrics_view.get_visible() else 0)

    def _on_toggle_lyrics(self):
        visible = not self._lyrics_view.get_visible()
        self._lyrics_view.set_visible(visible)
        self._sync_lyrics_layout_margin()
        if hasattr(self._player_bar, "set_lyrics_active"):
            self._player_bar.set_lyrics_active(visible)
        if visible and self.player.get_current_song():
            self._lyrics_view.load_song(self.player.get_current_song())

    def _on_lyrics_seek(self, timestamp_ms: int):
        if self.player:
            self.player.seek(int(timestamp_ms) * 1_000_000)

    def _on_missing_file_encountered(self, song):
        try:
            self.db.remove_song(song.id)
            GLib.idle_add(self._refresh_library)
            GLib.idle_add(lambda: self._player_bar.add_toast(
                Adw.Toast.new(f"Archivo no encontrado (eliminado): {song.display_title}")
            ))
        except Exception as e:
            print(f"[Window] Error eliminando canción faltante: {e}")

    # --- Equalizer ---
    def _on_show_equalizer(self):
        dialog = EqualizerDialog(self.player, self)
        dialog.present()

    # --- Settings ---
    def _on_show_settings(self):
        dialog = SettingsDialog(self, self._lastfm)
        dialog.present()

    def set_lastfm(self, lastfm):
        self._lastfm = lastfm
        self._player_bar.set_lastfm(lastfm)

    def get_player_bar(self):
        return self._player_bar

    # --- Folder Watcher & Destructor ---
    def _start_folder_watcher(self):
        from soundwave.library.scanner.watcher import FolderWatcher
        from soundwave.library.config.config import load_settings

        if self._watcher:
            self._watcher.stop()

        def on_watcher_event(filepath: Path, event: str):
            print(f"[Watcher] Evento de sistema de archivos '{event}': {filepath}")
            if event in ("created", "modified"):
                self.scanner.scan_single_file(filepath)
            elif event == "deleted":
                self.db.remove_song_by_path(str(filepath))
            
            # Refrescar biblioteca en la UI
            GLib.idle_add(self._refresh_library)

        self._watcher = FolderWatcher(on_watcher_event)
        
        settings = load_settings()
        dirs = settings.get("music_directories", [])
        watch_paths = [Path(d) for d in dirs if Path(d).exists()]
        if watch_paths:
            self._watcher.start_watching(watch_paths)

    def _run_silent_background_scan(self):
        from soundwave.library.config.config import load_settings
        settings = load_settings()
        dirs = settings.get("music_directories", [])
        if not dirs:
            return
        
        directories = [Path(d) for d in dirs if Path(d).exists()]
        if not directories:
            return

        def scan_task():
            try:
                # Silent scan in the background
                added, skipped = self.scanner.scan_directories(directories)
                removed = self.scanner.remove_missing_files()
                if added > 0 or removed > 0:
                    GLib.idle_add(self._refresh_library)
            except Exception as e:
                if "closed database" in str(e).lower():
                    pass
                else:
                    print(f"[Silent Startup Scan] Error: {e}")

        import threading
        thread = threading.Thread(target=scan_task, daemon=True)
        thread.start()

    def _start_unmounted_folder_poller(self):
        from soundwave.library.config.config import load_settings
        self._known_available_dirs: set[str] = set()
        settings = load_settings()
        dirs = settings.get("music_directories", [])
        for d in dirs:
            p = Path(d)
            if p.exists():
                try:
                    self._known_available_dirs.add(str(p.resolve(strict=False)))
                except Exception:
                    self._known_available_dirs.add(str(p))

        GLib.timeout_add_seconds(8, self._check_unmounted_folders)

    def _check_unmounted_folders(self) -> bool:
        try:
            from soundwave.library.config.config import load_settings
            settings = load_settings()
            dirs = settings.get("music_directories", [])
            
            newly_detected = False
            for d in dirs:
                p = Path(d)
                if p.exists():
                    try:
                        resolved_str = str(p.resolve(strict=False))
                    except Exception:
                        resolved_str = str(p)
                        
                    if resolved_str not in self._known_available_dirs:
                        self._known_available_dirs.add(resolved_str)
                        newly_detected = True

            if newly_detected:
                print("[USB Auto-Detect] Memoria USB / carpeta montada detectada. Re-escaneando...")
                self._run_silent_background_scan()
                self._start_folder_watcher()
        except Exception as e:
            print(f"[USB Auto-Detect] Error en verificación: {e}")
        return True

    def _on_destroy(self, *args):
        if self._watcher:
            self._watcher.stop()

    # ──────────────────────────────────────────────────────────
    # Album art auto-download
    # ──────────────────────────────────────────────────────────

    def _maybe_prompt_art_download(self):
        from soundwave.library.config.config import load_settings, save_setting
        settings = load_settings()
        if "download_missing_art" in settings:
            return False  # Already configured, no prompt needed

        dialog = Adw.MessageDialog(transient_for=self, modal=True)
        dialog.set_heading("Descargar carátulas faltantes")
        dialog.set_body(
            "¿Deseas que Soundwave busque automáticamente en internet las carátulas "
            "de álbumes que no las tengan en tus archivos?\n\n"
            "También puedes activar o desactivar esto más tarde desde Ajustes."
        )
        dialog.add_response("no", "No, gracias")
        dialog.add_response("yes", "Sí, buscar")
        dialog.set_response_appearance("yes", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("yes")
        dialog.set_close_response("no")

        def on_response(dialog, response):
            enabled = response == "yes"
            save_setting("download_missing_art", enabled)
            if enabled:
                self.add_toast("Descarga de carátulas activada. Se buscará al reproducir canciones.")
            dialog.destroy()

        dialog.connect("response", on_response)
        dialog.present()
        return False  # Don't repeat

    def _maybe_prompt_plasma_widget(self):
        import os
        from pathlib import Path
        from soundwave.library.config.config import load_settings, save_setting

        is_kde = "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "")
        if not is_kde:
            return False

        settings = load_settings()
        if settings.get("plasma_widget_prompted", False):
            return False

        installed_path = Path.home() / ".local/share/plasma/plasmoids/org.soundwave.player"
        if installed_path.exists():
            return False

        toast = Adw.Toast.new("¡Soundwave incluye un widget de escritorio para KDE Plasma 6!")
        toast.set_button_label("Instalar")

        def on_install_toast_clicked(toast):
            try:
                from soundwave.services.plasmoid_installer import install_plasmoid
                ok, msg = install_plasmoid()
                if ok:
                    self.add_toast("Widget instalado. Agrégalo desde 'Añadir Widgets' en KDE.")
                else:
                    print(f"[Plasma Widget] Error al instalar: {msg}")
                save_setting("plasma_widget_prompted", True)
            except Exception as e:
                print(f"[Plasma Widget] Error al instalar: {e}")

        toast.connect("button-clicked", on_install_toast_clicked)
        self.add_toast(toast)
        save_setting("plasma_widget_prompted", True)
        return False

    def _start_art_download_for_song(self, song_id: int):
        import threading
        db_path = self.db.db_path

        def do_download():
            try:
                from soundwave.library.metadata.album_art import download_and_cache_album_art
                from soundwave.library.database.database import Database
                thread_db = Database(db_path)
                try:
                    art_path = download_and_cache_album_art(song_id, thread_db)
                finally:
                    thread_db.close()
                if art_path and art_path.exists():
                    GLib.idle_add(self._on_art_downloaded_for_song, song_id, art_path)
            except Exception as e:
                print(f"[Window] Error descargando carátula: {e}")
        threading.Thread(target=do_download, daemon=True).start()

    def _on_art_downloaded_for_song(self, song_id: int, art_path):
        current_song = self.player.get_current_song()
        if current_song and current_song.id == song_id:
            self._player_bar.set_artwork_from_path(art_path)
            self.set_sidebar_artwork_from_path(art_path)
            self.set_window_artwork_from_path(art_path)
            self._apply_dynamic_theme(art_path)
            self._mini_player.set_artwork_from_path(art_path)
            if getattr(self._library_view, "_visualizer_view", None) is not None:
                self._library_view._visualizer_view.update_song(current_song)
        self._library_view._populate_albums()
        return False

    def add_toast(self, message):
        if isinstance(message, Adw.Toast):
            toast = message
            label = toast.get_title()
        else:
            toast = Adw.Toast.new(str(message))
            toast.set_timeout(4)
            label = message
        try:
            self._library_view._toast_overlay.add_toast(toast)
        except Exception as e:
            print(f"[Toast] {label} (no se pudo mostrar: {e})")

    def refresh_current_artwork(self):
        song = self.player.get_current_song()
        if song and song.id is not None:
            from soundwave.library.metadata.album_art import get_art_path
            art_path = get_art_path(song.id, self.db)
            self._player_bar.set_artwork_from_path(art_path)
            self.set_sidebar_artwork_from_path(art_path)
            self.set_window_artwork_from_path(art_path)
            self._apply_dynamic_theme(art_path)
            self._mini_player.set_artwork_from_path(art_path)
            if getattr(self._library_view, "_visualizer_view", None) is not None:
                self._library_view._visualizer_view.update_song(song)

    def _check_onboarding(self):
        from soundwave.library.config.config import load_settings
        settings = load_settings()
        if not settings.get("onboarding_completed", False):
            from soundwave.ui.window.onboarding import OnboardingWindow
            dialog = OnboardingWindow(self)
            dialog.present()
        else:
            self._check_library()
        return False
