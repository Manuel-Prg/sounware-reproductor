import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, Gdk, Pango

from pathlib import Path
from typing import Optional, Callable
import json
import threading

from soundwave.player.engine import Player, PlayerState, RepeatMode, PlaybackPosition
from soundwave.library.database.database import Song, Database
from soundwave.ui.components.utils import hex_to_rgb, format_time
from soundwave.ui.components.audio_badge import AudioFormatBadge
from soundwave.ui.components.waveform_widgets import WaveformProgressBar, CAIRO_SUPPORTED


ToggleMiniCallback = Callable[[], None]
ShowEqualizerCallback = Callable[[], None]
ToggleLyricsCallback = Callable[[], None]
NavigateAlbumCallback = Callable[[], None]
AddToPlaylistCallback = Callable[[], None]


class PlayerBar(Gtk.Overlay):
    def __init__(self, player: Player, db: Optional[Database] = None, lastfm=None):
        super().__init__()
        self._player = player
        self._db = db
        self._lastfm = lastfm
        self._toggle_mini_cbs: list[ToggleMiniCallback] = []
        self._show_eq_cbs: list[ShowEqualizerCallback] = []
        self._toggle_lyrics_cbs: list[ToggleLyricsCallback] = []
        self._navigate_album_cbs: list[NavigateAlbumCallback] = []
        self._add_to_playlist_cbs: list[AddToPlaylistCallback] = []
        self._toggle_fullscreen_cbs: list[Callable] = []
        self._toggle_sidebar_cbs: list[Callable] = []
        self._is_loved = False

        self.set_size_request(-1, 80)
        self.set_vexpand(False)
        self.set_valign(Gtk.Align.END)

        self._build_ui()
        self.apply_accent_color()
        self._update_shuffle_ui()
        self._update_repeat_icon(self._player.get_repeat_mode())

        self._player.connect_state(self._on_state_changed)
        self._player.connect_song(self._on_song_changed)
        self._player.connect_position(self._on_position_changed)
        self._player.connect_volume(self._on_volume_changed_from_engine)

    def _build_ui(self):
        self._bg_dimmer = Gtk.Box()
        self._bg_dimmer.set_hexpand(True)
        self._bg_dimmer.set_vexpand(True)
        self._bg_dimmer.add_css_class("player-bar-bg-dimmer")
        self.set_child(self._bg_dimmer)

        self._bar_box = Gtk.CenterBox()
        self._bar_box.set_css_classes(["player-bar"])
        self._bar_box.set_hexpand(True)
        self._bar_box.set_vexpand(False)
        self._bar_box.set_valign(Gtk.Align.CENTER)
        self.add_overlay(self._bar_box)

        # Left: album art + song info
        left_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        left_box.set_hexpand(False)
        left_box.set_size_request(230, -1)
        left_box.set_margin_start(6)
        left_box.set_margin_top(2)
        left_box.set_margin_bottom(2)
        left_box.set_valign(Gtk.Align.CENTER)

        art_gesture = Gtk.GestureClick()
        art_gesture.connect("pressed", lambda g, n, x, y: self._emit_navigate_album())

        self._art_box = Gtk.Overlay()
        self._art_box.set_css_classes(["player-bar-art"])
        self._art_box.set_overflow(Gtk.Overflow.HIDDEN)
        self._art_box.set_size_request(52, 52)
        self._art_box.set_halign(Gtk.Align.START)
        self._art_box.set_valign(Gtk.Align.CENTER)

        self._art_fallback = Gtk.Box()
        self._art_fallback.set_css_classes(["player-bar-art-fallback"])
        self._art_fallback.set_halign(Gtk.Align.FILL)
        self._art_fallback.set_valign(Gtk.Align.FILL)
        fallback_icon = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
        fallback_icon.set_pixel_size(26)
        fallback_icon.set_halign(Gtk.Align.CENTER)
        fallback_icon.set_valign(Gtk.Align.CENTER)
        self._art_fallback.append(fallback_icon)
        self._art_box.set_child(self._art_fallback)

        self._art_image = Gtk.Picture()
        self._art_image.set_can_shrink(True)
        self._art_image.set_content_fit(Gtk.ContentFit.COVER)
        self._art_image.set_halign(Gtk.Align.FILL)
        self._art_image.set_valign(Gtk.Align.FILL)
        self._art_image.add_css_class("player-bar-art-image")
        self._art_image.set_tooltip_text("Mostrar visualizador")
        try:
            display = Gdk.Display.get_default()
            cursor = Gdk.Cursor.new_from_name("pointer", None)
            self._art_image.set_cursor(cursor)
        except Exception:
            pass
        self._art_image.add_controller(art_gesture)
        self._art_box.add_overlay(self._art_image)
        left_box.append(self._art_box)

        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        info_box.set_valign(Gtk.Align.CENTER)

        self._title_label = Gtk.Label(label="Sin reproducción")
        self._title_label.set_ellipsize(Pango.EllipsizeMode.END)
        self._title_label.set_max_width_chars(24)
        self._title_label.set_xalign(0)
        self._title_label.set_css_classes(["player-bar-title"])
        info_box.append(self._title_label)

        self._artist_label = Gtk.Label(label="")
        self._artist_label.set_ellipsize(Pango.EllipsizeMode.END)
        self._artist_label.set_max_width_chars(26)
        self._artist_label.set_xalign(0)
        self._artist_label.set_css_classes(["player-bar-artist"])
        info_box.append(self._artist_label)

        left_box.append(info_box)

        self._fav_btn = Gtk.Button.new_from_icon_name("emblem-favorite-symbolic")
        self._fav_btn.set_valign(Gtk.Align.CENTER)
        self._fav_btn.set_css_classes(["flat", "circular", "song-fav-inactive"])
        self._fav_btn.set_tooltip_text("Añadir a favoritos")
        self._fav_btn.connect("clicked", self._on_fav_clicked)
        left_box.append(self._fav_btn)

        self._add_pl_btn = Gtk.Button.new_from_icon_name("list-add-symbolic")
        self._add_pl_btn.set_valign(Gtk.Align.CENTER)
        self._add_pl_btn.set_css_classes(["flat", "circular"])
        self._add_pl_btn.set_tooltip_text("Agregar a lista de reproducción")
        self._add_pl_btn.connect("clicked", lambda _b: self._emit_add_to_playlist())
        left_box.append(self._add_pl_btn)

        self._format_badge = AudioFormatBadge(compact=True)
        self._format_badge_wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self._format_badge_wrap.set_valign(Gtk.Align.CENTER)
        self._format_badge_wrap.append(self._format_badge)
        left_box.append(self._format_badge_wrap)
        self._responsive_tier = "wide"

        self._bar_box.set_start_widget(left_box)

        # Center: playback controls + wide responsive waveform scrubber
        center_clamp = Adw.Clamp()
        center_clamp.set_maximum_size(560)
        center_clamp.set_tightening_threshold(340)
        center_clamp.set_hexpand(True)
        center_clamp.set_valign(Gtk.Align.CENTER)

        center_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        center_box.set_hexpand(True)
        center_box.set_halign(Gtk.Align.FILL)
        center_box.set_valign(Gtk.Align.CENTER)

        controls_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        controls_box.set_halign(Gtk.Align.CENTER)
        controls_box.set_valign(Gtk.Align.CENTER)

        self._prev_button = Gtk.Button.new_from_icon_name("media-skip-backward-symbolic")
        self._prev_button.set_css_classes(["flat", "circular"])
        self._prev_button.set_valign(Gtk.Align.CENTER)
        self._prev_button.connect("clicked", lambda b: self._player.previous())
        self._prev_button.set_tooltip_text("Anterior (Ctrl+Left)")
        controls_box.append(self._prev_button)

        self._play_button = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
        self._play_button.set_css_classes(["play-button-main", "circular"])
        self._play_button.set_size_request(42, 42)
        self._play_button.set_valign(Gtk.Align.CENTER)
        self._play_button.connect("clicked", lambda b: self._on_play_pause())
        self._play_button.set_tooltip_text("Reproducir/Pausar (Space)")
        controls_box.append(self._play_button)

        self._next_button = Gtk.Button.new_from_icon_name("media-skip-forward-symbolic")
        self._next_button.set_css_classes(["flat", "circular"])
        self._next_button.set_valign(Gtk.Align.CENTER)
        self._next_button.connect("clicked", lambda b: self._player.next())
        self._next_button.set_tooltip_text("Siguiente (Ctrl+Right)")
        controls_box.append(self._next_button)

        center_box.append(controls_box)

        # Progress bar
        progress_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        progress_box.set_halign(Gtk.Align.FILL)
        progress_box.set_hexpand(True)
        progress_box.set_valign(Gtk.Align.CENTER)
        progress_box.set_size_request(140, -1)

        self._time_label = Gtk.Label(label="0:00")
        self._time_label.set_css_classes(["player-time-label"])
        self._time_label.set_xalign(1.0)
        self._time_label.set_valign(Gtk.Align.CENTER)
        progress_box.append(self._time_label)

        self._progress_scale = WaveformProgressBar(seek_callback=self._on_waveform_seek)
        self._progress_scale.set_size_request(96, 24)
        self._progress_scale.set_hexpand(True)
        self._progress_scale.set_valign(Gtk.Align.CENTER)
        self._progress_scale.set_sensitive(False)
        progress_box.append(self._progress_scale)

        self._duration_label = Gtk.Label(label="0:00")
        self._duration_label.set_css_classes(["player-time-label"])
        self._duration_label.set_xalign(0.0)
        self._duration_label.set_valign(Gtk.Align.CENTER)
        progress_box.append(self._duration_label)

        center_box.append(progress_box)
        center_clamp.set_child(center_box)
        self._bar_box.set_center_widget(center_clamp)

        # Right: volume + extras
        right_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        right_box.set_hexpand(False)
        right_box.set_margin_end(12)
        right_box.set_valign(Gtk.Align.CENTER)

        # Repeat button
        self._repeat_button = Gtk.Button.new_from_icon_name("media-playlist-repeat-symbolic")
        self._repeat_button.set_css_classes(["flat", "circular"])
        self._repeat_button.set_valign(Gtk.Align.CENTER)
        self._repeat_button.connect("clicked", lambda b: self._cycle_repeat_mode())
        self._repeat_button.set_tooltip_text("Repetición (Desactivado)")
        right_box.append(self._repeat_button)

        # Shuffle button
        self._shuffle_button = Gtk.Button.new_from_icon_name("media-playlist-shuffle-symbolic")
        self._shuffle_button.set_css_classes(["flat", "circular"])
        self._shuffle_button.set_valign(Gtk.Align.CENTER)
        self._shuffle_button.connect("clicked", lambda b: self._on_toggle_shuffle())
        self._shuffle_button.set_tooltip_text("Aleatorio")
        right_box.append(self._shuffle_button)

        # Lyrics button
        self._lyrics_button = Gtk.Button.new_from_icon_name("lyrics-quote-symbolic")
        self._lyrics_button.set_css_classes(["flat", "circular"])
        self._lyrics_button.set_valign(Gtk.Align.CENTER)
        self._lyrics_button.connect("clicked", lambda b: self._emit_toggle_lyrics())
        self._lyrics_button.set_tooltip_text("Letras")
        right_box.append(self._lyrics_button)

        # Equalizer button
        self._eq_button = Gtk.Button.new_from_icon_name("multimedia-equalizer-symbolic")
        self._eq_button.set_css_classes(["flat", "circular"])
        self._eq_button.set_valign(Gtk.Align.CENTER)
        self._eq_button.connect("clicked", lambda b: self._emit_show_equalizer())
        self._eq_button.set_tooltip_text("Ecualizador")
        right_box.append(self._eq_button)

        # Fullscreen button
        self._fs_button = Gtk.Button.new_from_icon_name("view-fullscreen-symbolic")
        self._fs_button.set_css_classes(["flat", "circular"])
        self._fs_button.set_valign(Gtk.Align.CENTER)
        self._fs_button.connect("clicked", lambda b: self._emit_toggle_fullscreen())
        self._fs_button.set_tooltip_text("Modo cine (F11)")
        right_box.append(self._fs_button)

        # Mini player button
        self._mini_button = Gtk.Button.new_from_icon_name("window-minimize-symbolic")
        self._mini_button.set_css_classes(["flat", "circular"])
        self._mini_button.set_valign(Gtk.Align.CENTER)
        self._mini_button.connect("clicked", lambda b: self._emit_toggle_mini())
        self._mini_button.set_tooltip_text("Mini reproductor (F9)")
        right_box.append(self._mini_button)

        # Botón antiguo de barra lateral oculto (reemplazado por navegación superior fija)
        self._sidebar_button = Gtk.Button.new_from_icon_name("sidebar-show-symbolic")
        self._sidebar_button.set_visible(False)

        # Volume button popover
        self._vol_btn = Gtk.Button.new_from_icon_name("audio-volume-high-symbolic")
        self._vol_btn.set_css_classes(["flat", "circular", "volume-button"])
        self._vol_btn.set_valign(Gtk.Align.CENTER)
        
        self._vol_popover = Gtk.Popover()
        vol_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        vol_box.set_margin_top(8)
        vol_box.set_margin_bottom(8)
        vol_box.set_margin_start(8)
        vol_box.set_margin_end(8)
        
        self._vol_scale = Gtk.Scale.new_with_range(Gtk.Orientation.VERTICAL, 0.0, 1.0, 0.02)
        self._vol_scale.set_size_request(-1, 120)
        self._vol_scale.set_inverted(True)
        self._vol_scale.set_value(self._player.get_volume())
        self._vol_scale.connect("change-value", self._on_volume_changed)
        vol_box.append(self._vol_scale)
        
        self._vol_popover.set_child(vol_box)
        
        vol_click = Gtk.GestureClick()
        vol_click.connect("pressed", self._on_vol_clicked)
        self._vol_btn.add_controller(vol_click)
        
        right_box.append(self._vol_btn)

        self._bar_box.set_end_widget(right_box)

    def _on_play_pause(self):
        st = self._player.get_state()
        if st == PlayerState.PLAYING:
            self._player.pause()
        elif st in (PlayerState.PAUSED, PlayerState.STOPPED):
            self._player.play()

    def _on_state_changed(self, state: PlayerState):
        GLib.idle_add(self._update_state_ui, state)

    def _update_state_ui(self, state: PlayerState):
        if state == PlayerState.PLAYING:
            self._play_button.set_icon_name("media-playback-pause-symbolic")
        else:
            self._play_button.set_icon_name("media-playback-start-symbolic")

    def _on_song_changed(self, song: Optional[Song]):
        GLib.idle_add(self._update_song_ui, song)
        GLib.idle_add(self._update_shuffle_ui)
        GLib.idle_add(lambda: self._update_repeat_icon(self._player.get_repeat_mode()))

    def _update_song_ui(self, song: Optional[Song]):
        self._is_loved = False
        if song is None:
            self._title_label.set_text("Sin reproducción")
            self._artist_label.set_text("")
            self._art_image.set_filename("")
            self._art_fallback.set_visible(True)
            self._fav_btn.set_css_classes(["flat", "circular", "song-fav-inactive"])
            self._progress_scale.set_sensitive(False)
            self._progress_scale.set_waveform([])
            self._format_badge.clear()
            return

        self._title_label.set_text(song.title or Path(song.filepath).stem)
        self._artist_label.set_text(song.artist or "Artista desconocido")
        self._progress_scale.set_sensitive(True)
        self._format_badge.update_from_song(song)

        if self._db and song.id:
            db_song = self._db.get_song(song.id)
            if db_song:
                self._is_loved = bool(getattr(db_song, "is_favorite", False))

        self._update_fav_btn_ui()

        if self._lastfm and self._lastfm.is_authenticated():
            def check_loved():
                loved = self._lastfm.is_track_loved(song.title, song.artist)
                if loved:
                    self._is_loved = True
                    GLib.idle_add(self._update_fav_btn_ui)
            threading.Thread(target=check_loved, daemon=True).start()

        # Update cover image & waveform
        from soundwave.library.metadata.album_art import get_art_path
        art_path = get_art_path(song, self._db)
        if art_path and Path(art_path).exists():
            self._art_image.set_filename(str(art_path))
            self._art_fallback.set_visible(False)
            self._update_bar_theme_colors(art_path)
        else:
            self._art_image.set_filename("")
            self._art_fallback.set_visible(True)
            self._reset_bar_theme_colors()

        if hasattr(song, "waveform_data") and song.waveform_data:
            try:
                wf = json.loads(song.waveform_data) if isinstance(song.waveform_data, str) else song.waveform_data
                self._progress_scale.set_waveform(wf)
            except Exception:
                self._progress_scale.set_waveform([])
        else:
            self._progress_scale.set_waveform([])

    def _update_fav_btn_state(self, song):
        if not song:
            self._is_loved = False
        else:
            self._is_loved = bool(getattr(song, "is_favorite", (getattr(song, "rating", 0) or 0) >= 4))
        self._update_fav_btn_ui()

    def _update_fav_btn_ui(self):
        if self._is_loved:
            self._fav_btn.set_css_classes(["flat", "circular", "song-fav-active"])
            self._fav_btn.set_tooltip_text("Quitar de favoritos")
        else:
            self._fav_btn.set_css_classes(["flat", "circular", "song-fav-inactive"])
            self._fav_btn.set_tooltip_text("Añadir a favoritos")

    def _on_fav_clicked(self, btn):
        song = self._player.get_current_song()
        if not song:
            return

        new_loved = not self._is_loved
        self._is_loved = new_loved
        self._update_fav_btn_ui()

        if self._db and song.id:
            self._db.set_song_favorite(song.id, new_loved)
            song.rating = 5 if new_loved else 0

        native = self.get_native()
        if native:
            lib_view = getattr(native, "_library_view", None)
            vis_view = getattr(lib_view, "_visualizer_view", None) if lib_view else None
            if vis_view and hasattr(vis_view, "_update_fav_btn_state"):
                vis_view._update_fav_btn_state(song)
            if hasattr(native, "_refresh_library"):
                GLib.idle_add(native._refresh_library)

        if self._lastfm and self._lastfm.is_authenticated():
            def sync_lastfm():
                if new_loved:
                    self._lastfm.love_track(song.title, song.artist)
                else:
                    self._lastfm.unlove_track(song.title, song.artist)
            threading.Thread(target=sync_lastfm, daemon=True).start()

    def _on_position_changed(self, pos: PlaybackPosition):
        GLib.idle_add(self._update_position_ui, pos)

    def _update_position_ui(self, pos: PlaybackPosition):
        if pos.duration_ns > 0:
            pct = float(pos.position_ns) / float(pos.duration_ns)
            self._progress_scale.set_progress(pct)
            t_txt = format_time(pos.position_ns)
            d_txt = format_time(pos.duration_ns)
            if self._time_label.get_text() != t_txt:
                self._time_label.set_text(t_txt)
            if self._duration_label.get_text() != d_txt:
                self._duration_label.set_text(d_txt)

    def _on_waveform_seek(self, progress: float):
        pos = self._player.get_position()
        if pos and pos.duration_ns > 0:
            target_ns = int(progress * pos.duration_ns)
            self._player.seek(target_ns)

    def _on_vol_clicked(self, gesture, n_press, x, y):
        self._vol_popover.set_parent(self._vol_btn)
        self._vol_popover.popup()

    def _on_volume_changed(self, scale, scroll, value):
        self._player.set_volume(value)
        self._update_vol_icon(value)

    def _on_volume_changed_from_engine(self, vol: float):
        GLib.idle_add(self._vol_scale.set_value, vol)
        GLib.idle_add(self._update_vol_icon, vol)

    def _update_vol_icon(self, vol: float):
        if vol <= 0.001:
            self._vol_btn.set_icon_name("audio-volume-muted-symbolic")
        elif vol < 0.33:
            self._vol_btn.set_icon_name("audio-volume-low-symbolic")
        elif vol < 0.66:
            self._vol_btn.set_icon_name("audio-volume-medium-symbolic")
        else:
            self._vol_btn.set_icon_name("audio-volume-high-symbolic")

    def _on_toggle_shuffle(self):
        self._player.toggle_shuffle()
        self._update_shuffle_ui()

    def _update_shuffle_ui(self):
        is_shuffled = self._player.get_shuffle()
        if is_shuffled:
            self._shuffle_button.set_css_classes(["flat", "circular", "player-btn-active"])
            self._shuffle_button.set_tooltip_text("Aleatorio (Activado)")
        else:
            self._shuffle_button.set_css_classes(["flat", "circular"])
            self._shuffle_button.set_tooltip_text("Aleatorio (Desactivado)")

    def _cycle_repeat_mode(self):
        cur = self._player.get_repeat_mode()
        nxt = RepeatMode.OFF
        if cur in (RepeatMode.OFF, RepeatMode.NONE):
            nxt = RepeatMode.ALL
        elif cur == RepeatMode.ALL:
            nxt = RepeatMode.ONE
        elif cur == RepeatMode.ONE:
            nxt = RepeatMode.OFF
        self._player.set_repeat_mode(nxt)
        self._update_repeat_icon(nxt)

    def _update_repeat_icon(self, mode: RepeatMode):
        if mode in (RepeatMode.OFF, RepeatMode.NONE):
            self._repeat_button.set_icon_name("media-playlist-repeat-symbolic")
            self._repeat_button.set_css_classes(["flat", "circular"])
            self._repeat_button.set_tooltip_text("Repetición (Desactivado)")
        elif mode == RepeatMode.ALL:
            self._repeat_button.set_icon_name("media-playlist-repeat-symbolic")
            self._repeat_button.set_css_classes(["flat", "circular", "player-btn-active"])
            self._repeat_button.set_tooltip_text("Repetir todo")
        elif mode == RepeatMode.ONE:
            self._repeat_button.set_icon_name("media-playlist-repeat-song-symbolic")
            self._repeat_button.set_css_classes(["flat", "circular", "player-btn-active"])
            self._repeat_button.set_tooltip_text("Repetir canción actual")

    def apply_accent_color(self, accent_hex: Optional[str] = None):
        if not accent_hex:
            from soundwave.library.config.config import load_settings
            accent_hex = load_settings().get("accent_color", "#1DB954")
        r, g, b = hex_to_rgb(accent_hex)
        self._progress_scale.set_accent_color(r, g, b)

    def _update_bar_theme_colors(self, _art_path: str = ""):
        self.apply_accent_color()

    def _reset_bar_theme_colors(self):
        self.apply_accent_color()

    def set_lastfm(self, lastfm):
        self._lastfm = lastfm
        if self._player.get_current_song():
            self._update_song_ui(self._player.get_current_song())

    def set_artwork_from_path(self, art_path: Optional[Path]):
        if art_path and art_path.exists():
            try:
                texture = Gdk.Texture.new_from_filename(str(art_path))
                self._art_image.set_paintable(texture)
                self._art_image.set_visible(True)
                self._art_fallback.set_visible(False)
                self._update_bar_theme_colors(str(art_path))
            except Exception:
                self._art_image.set_visible(False)
                self._art_fallback.set_visible(True)
                self._reset_bar_theme_colors()
        else:
            self._art_image.set_visible(False)
            self._art_fallback.set_visible(True)
            self._reset_bar_theme_colors()

    def set_lyrics_active(self, active: bool):
        if hasattr(self, "_lyrics_button") and self._lyrics_button:
            if active:
                self._lyrics_button.set_css_classes(["flat", "circular", "player-btn-active"])
            else:
                self._lyrics_button.set_css_classes(["flat", "circular"])

    def set_fullscreen_state(self, is_fullscreen: bool):
        if hasattr(self, "_fs_button") and self._fs_button:
            self._fs_button.set_icon_name("view-restore-symbolic" if is_fullscreen else "view-fullscreen-symbolic")

    def set_sidebar_state(self, is_sidebar_shown: bool):
        return None

    def set_responsive_tier(self, tier: str) -> None:
        """Adapta los controles de la barra inferior a 'wide', 'medium' o 'narrow'."""
        self._responsive_tier = tier
        is_wide = tier == "wide"
        is_narrow = tier == "narrow"

        self._format_badge_wrap.set_visible(is_wide)
        self._fs_button.set_visible(is_wide)
        self._mini_button.set_visible(is_wide)

        self._add_pl_btn.set_visible(not is_narrow)
        self._repeat_button.set_visible(not is_narrow)
        self._shuffle_button.set_visible(not is_narrow)

        art_px = 42 if is_narrow else 52
        self._art_box.set_size_request(art_px, art_px)
        title_chars = 24 if is_wide else (15 if tier == "medium" else 10)
        self._title_label.set_max_width_chars(title_chars)
        self._artist_label.set_max_width_chars(title_chars + 2)

    def add_toast(self, toast):
        root = self.get_root()
        if root and hasattr(root, "add_toast"):
            root.add_toast(toast)

    # Public callback connectors
    def connect_toggle_mini(self, cb: ToggleMiniCallback):
        self._toggle_mini_cbs.append(cb)

    def connect_show_equalizer(self, cb: ShowEqualizerCallback):
        self._show_eq_cbs.append(cb)

    def connect_toggle_lyrics(self, cb: ToggleLyricsCallback):
        self._toggle_lyrics_cbs.append(cb)

    def connect_navigate_album(self, cb: NavigateAlbumCallback):
        self._navigate_album_cbs.append(cb)

    def connect_add_to_playlist(self, cb: AddToPlaylistCallback):
        self._add_to_playlist_cbs.append(cb)

    def connect_toggle_fullscreen(self, cb: Callable):
        self._toggle_fullscreen_cbs.append(cb)

    def connect_toggle_sidebar(self, cb: Callable):
        self._toggle_sidebar_cbs.append(cb)

    def _emit_toggle_mini(self):
        for cb in self._toggle_mini_cbs:
            cb()

    def _emit_show_equalizer(self):
        for cb in self._show_eq_cbs:
            cb()

    def _emit_toggle_lyrics(self):
        for cb in self._toggle_lyrics_cbs:
            cb()

    def _emit_navigate_album(self):
        for cb in self._navigate_album_cbs:
            cb()

    def _emit_add_to_playlist(self):
        for cb in self._add_to_playlist_cbs:
            cb()

    def _emit_toggle_fullscreen(self):
        for cb in self._toggle_fullscreen_cbs:
            cb()

    def _emit_toggle_sidebar(self):
        for cb in self._toggle_sidebar_cbs:
            cb()
