import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gst, GLib

from typing import Optional, Callable
from pathlib import Path
import random
import re

from soundwave.core.rust_bridge import (
    is_rust_enabled,
    rust_compute_replaygain_volume,
    rust_parse_spectrum_structure,
)
from soundwave.library.database.database import Song
from soundwave.player.queue_manager import QueueManager, RepeatMode
from .types import (
    PlayerState, PlaybackPosition,
    StateChangeCallback, SongChangeCallback, PositionCallback, EosCallback,
)
from .pipeline import (
    DspChain,
    create_playbin_element,
    attach_dsp_chain_to_playbin,
    compute_dsp_snapshot,
    apply_dsp_snapshot_to_chains,
)

_SPECTRUM_BRACES_RE = re.compile(r'magnitude=(?:\([a-zA-Z]+\))?{([^}]+)}')
_SPECTRUM_FLOAT_RE = re.compile(r'magnitude=\(float\)([-0-9.]*)')


class Player:
    def __init__(self):
        Gst.init(None)
        self._playbin1: Optional[Gst.Element] = None
        self._playbin2: Optional[Gst.Element] = None
        self._playbin:  Optional[Gst.Element] = None
        self._eq1: Optional[Gst.Element] = None
        self._eq2: Optional[Gst.Element] = None
        self._spec1: Optional[Gst.Element] = None
        self._spec2: Optional[Gst.Element] = None
        self._dsp1: Optional[DspChain] = None
        self._dsp2: Optional[DspChain] = None
        self._state      = PlayerState.STOPPED
        self._current_song: Optional[Song] = None
        self._queue_manager = QueueManager()
        self._volume:    float      = 1.0
        self._equalizer: Optional[Gst.Element] = None
        self._spectrum:  Optional[Gst.Element] = None
        
        from soundwave.library.config.config import load_settings
        from soundwave.player.equalizer import BAND_MODES, DEFAULT_PARAMETRIC_BANDS
        settings = load_settings()
        self._equalizer_mode: str = settings.get("equalizer_mode", "graphic")
        if self._equalizer_mode not in ("graphic", "parametric"):
            self._equalizer_mode = "graphic"
        self._equalizer_n_bands: int = settings.get("equalizer_n_bands", 10)
        if self._equalizer_n_bands not in BAND_MODES:
            self._equalizer_n_bands = 10
        raw_bands = settings.get("equalizer_bands", [0.0] * self._equalizer_n_bands)
        if len(raw_bands) != self._equalizer_n_bands:
            raw_bands = (list(raw_bands) + [0.0] * self._equalizer_n_bands)[:self._equalizer_n_bands]
        self._equalizer_bands: list[float] = list(raw_bands)
        self._parametric_bands: list[dict] = settings.get(
            "equalizer_parametric_bands",
            [dict(b) for b in DEFAULT_PARAMETRIC_BANDS],
        )
        self._equalizer_enabled: bool = settings.get("equalizer_enabled", True)
        self._equalizer_preamp: float = float(settings.get("equalizer_preamp", 0.0))
        self._tone_bass: float = float(settings.get("equalizer_bass", 0.0))
        self._tone_treble: float = float(settings.get("equalizer_treble", 0.0))
        self._stereo_balance: float = float(settings.get("equalizer_balance", 0.0))
        self._auto_headroom: bool = bool(settings.get("equalizer_auto_headroom", True))
        self._peak_limiter: bool = bool(settings.get("equalizer_peak_limiter", True))
        self._compressor_enabled: bool = bool(settings.get("equalizer_compressor", False))
        self._last_dsp_snapshot: Optional[dict] = None
        self._replaygain_mode: str = settings.get("replaygain_mode", "track")
        self._crossfade_duration: float = settings.get("crossfade_duration", 0)
        self._gapless_enabled: bool = settings.get("gapless_enabled", True)

        self._state_callbacks:    list[StateChangeCallback] = []
        self._song_callbacks:     list[SongChangeCallback]  = []
        self._position_callbacks: list[PositionCallback]    = []
        self._eos_callbacks:      list[EosCallback]         = []
        self._spectrum_callbacks: list[Callable[[list[float]], None]] = []
        self._queue_callbacks:    list[Callable[[list[Song]], None]] = []
        self._volume_callbacks:   list[Callable[[float]], None] = []
        self._missing_file_callbacks: list[Callable[[Song], None]] = []

        self._position_timer: Optional[int] = None
        self._crossfade_timer_id: Optional[int] = None
        self._crossfade_fade_out_timer: Optional[int] = None
        self._crossfade_fade_in_timer: Optional[int] = None
        self._crossfade_volume_step: float = 0.0
        self._crossfade_steps_remaining: int = 0
        self._crossfade_target_volume: float = 1.0
        self._crossfade_triggered: bool = False
        self._next_song: Optional[Song] = None
        self._gapless_advanced: bool = False

        self._build_pipeline()

    # --- Pipeline ---

    def _create_playbin(self, name: str) -> Gst.Element:
        return create_playbin_element(name, self._volume, self._on_bus_message, self._on_about_to_finish)

    def _build_pipeline(self):
        self._playbin1 = self._create_playbin("playbin1")
        self._playbin2 = self._create_playbin("playbin2")
        self._playbin = self._playbin1

        self._dsp1 = attach_dsp_chain_to_playbin(self._playbin1, "equalizer1", "spectrum1")
        self._dsp2 = attach_dsp_chain_to_playbin(self._playbin2, "equalizer2", "spectrum2")
        self._eq1, self._spec1 = self._dsp1.eq, self._dsp1.spec
        self._eq2, self._spec2 = self._dsp2.eq, self._dsp2.spec

        self._equalizer = self._eq1
        self._spectrum = self._spec1

        self._apply_equalizer_gains()

    def get_dsp_snapshot(self, curve_samples: int = 200) -> dict:
        snap = compute_dsp_snapshot(
            enabled=self._equalizer_enabled,
            eq_mode=getattr(self, "_equalizer_mode", "graphic"),
            graphic_n_bands=self._equalizer_n_bands,
            graphic_gains=self._equalizer_bands,
            parametric_bands=getattr(self, "_parametric_bands", []),
            preamp_db=getattr(self, "_equalizer_preamp", 0.0),
            bass_db=getattr(self, "_tone_bass", 0.0),
            treble_db=getattr(self, "_tone_treble", 0.0),
            balance=getattr(self, "_stereo_balance", 0.0),
            auto_headroom=getattr(self, "_auto_headroom", True),
            peak_limiter=getattr(self, "_peak_limiter", True),
            compressor=getattr(self, "_compressor_enabled", False),
            curve_samples=curve_samples,
        )
        self._last_dsp_snapshot = snap
        return snap

    def _apply_equalizer_gains(self):
        snap = self.get_dsp_snapshot(curve_samples=160)
        apply_dsp_snapshot_to_chains(
            (self._dsp1, self._dsp2),
            snap,
            self._equalizer_enabled,
            self._equalizer_bands,
            self._equalizer_n_bands,
        )

    # --- Public API ---

    def _get_inactive_playbin(self) -> Optional[Gst.Element]:
        if not self._playbin1 or not self._playbin2:
            return None
        return self._playbin2 if self._playbin == self._playbin1 else self._playbin1

    def _shutdown_playbin(self, pb: Optional[Gst.Element]):
        if pb is None:
            return
        try:
            pb.set_property("volume", 0.0)
        except Exception:
            pass
        pb.set_state(Gst.State.NULL)
        try:
            pb.set_property("uri", "")
        except Exception:
            pass

    def play_file(self, song: Song):
        self._stop_position_timer()
        self._gapless_advanced = False
        self._reset_crossfade_state()
        self._next_song = None

        self._shutdown_playbin(self._get_inactive_playbin())
        self._playbin.set_state(Gst.State.NULL)
        self._playbin.set_property("uri", Path(song.filepath).resolve().as_uri())
        self._current_song = song

        self._apply_volume_with_gain()
        self._playbin.set_state(Gst.State.PLAYING)

        self._start_position_timer()
        self._emit_song()

    def play_pause(self):
        if self._state == PlayerState.STOPPED and self._queue_manager.queue:
            self.play_index(self._queue_manager.current_index if self._queue_manager.current_index >= 0 else 0)
            return
        if self._state == PlayerState.PLAYING:
            self.pause()
        elif self._state == PlayerState.PAUSED:
            self.resume()

    def pause(self):
        if self._state == PlayerState.PLAYING:
            self._finish_crossfade_immediately()
            self._shutdown_playbin(self._get_inactive_playbin())
            if self._playbin:
                self._playbin.set_state(Gst.State.PAUSED)

    def resume(self):
        if self._state == PlayerState.PAUSED:
            self._shutdown_playbin(self._get_inactive_playbin())
            if self._playbin:
                self._apply_volume_with_gain()
                self._playbin.set_state(Gst.State.PLAYING)

    def play(self):
        if self._state == PlayerState.PAUSED:
            self.resume()
        elif self._state == PlayerState.STOPPED and self._queue_manager.queue:
            self.play_index(self._queue_manager.current_index if self._queue_manager.current_index >= 0 else 0)

    def stop(self):
        self._stop_position_timer()
        self._reset_crossfade_state()
        self._shutdown_playbin(self._playbin1)
        self._shutdown_playbin(self._playbin2)
        self._set_state(PlayerState.STOPPED)
        self._emit_position(PlaybackPosition(0, 0))

    def next(self):
        if not self._queue_manager.queue:
            return
        if self._queue_manager.repeat_mode == RepeatMode.ONE and self._current_song:
            self.play_file(self._current_song)
            return
        next_idx = self._queue_manager.get_next_index()
        if next_idx == -1:
            self.stop()
            return
        self.play_index(next_idx)

    def previous(self):
        if not self._queue_manager.queue:
            return
        pos = self.get_position()
        if pos and pos.current_seconds > 3:
            self.seek(0)
            return
        prev_idx = self._queue_manager.get_previous_index()
        if prev_idx == -1:
            return
        self.play_index(prev_idx)

    def seek(self, position_ns: int):
        if self._playbin and self._state != PlayerState.STOPPED:
            self._playbin.seek_simple(
                Gst.Format.TIME,
                Gst.SeekFlags.FLUSH | Gst.SeekFlags.KEY_UNIT,
                position_ns,
            )
            if self._state == PlayerState.PAUSED:
                pos = self.get_position()
                if pos:
                    self._emit_position(PlaybackPosition(current=max(0, position_ns), duration=pos.duration))

    def seek_seconds(self, seconds: float):
        self.seek(int(seconds * 1e9))

    def set_volume(self, volume: float):
        self._volume = max(0.0, min(1.0, volume))
        if self._crossfade_timer_id is not None:
            self._finish_crossfade_immediately()
        else:
            self._apply_volume_with_gain()
        for cb in self._volume_callbacks:
            cb(self._volume)

    def get_volume(self) -> float:
        return self._volume

    def _apply_volume_with_gain(self):
        if not self._playbin:
            return
        self._playbin.set_property("volume", self._get_target_volume_for_song(self._current_song))

    # --- Queue ---

    def set_queue(self, songs: list[Song], start_index: int = 0):
        song = self._queue_manager.set_queue(songs, start_index)
        if song:
            self.play_file(song)
        self._emit_queue()

    def play_index(self, index: int):
        song = self._queue_manager.play_index(index)
        if song:
            self.play_file(song)

    def add_to_queue(self, song: Song):
        self._queue_manager.add_to_queue(song)
        self._emit_queue()

    def play_next(self, song: Song):
        self._queue_manager.play_next(song, self._current_song)
        self._emit_queue()

    def reorder_queue(self, songs: list[Song]):
        self._queue_manager.reorder_queue(songs, self._current_song)
        self._emit_queue()

    def remove_from_queue(self, index: int):
        self._queue_manager.remove_from_queue(index)
        self._emit_queue()

    def clear_queue(self):
        self._queue_manager.clear_queue()
        self._emit_queue()

    def get_queue(self) -> list[Song]:
        return self._queue_manager.queue

    def get_current_index(self) -> int:
        return self._queue_manager.current_index

    # --- Repeat / Shuffle ---

    def set_repeat_mode(self, mode: RepeatMode):
        self._queue_manager.repeat_mode = mode

    def get_repeat_mode(self) -> RepeatMode:
        return self._queue_manager.repeat_mode

    def toggle_shuffle(self):
        self._queue_manager.toggle_shuffle(self._current_song)
        self._emit_queue()

    def get_shuffle(self) -> bool:
        return self._queue_manager.shuffle

    # --- Equalizer ---

    def set_equalizer_bands(self, bands: list[float], n_bands: int = 10):
        from soundwave.player.equalizer import BAND_MODES
        if n_bands not in BAND_MODES:
            n_bands = 10
        
        self._equalizer_n_bands = n_bands
        self._equalizer_bands = list(bands)
        
        from soundwave.library.config.config import save_setting
        save_setting("equalizer_bands", self._equalizer_bands)
        save_setting("equalizer_n_bands", self._equalizer_n_bands)

        self._apply_equalizer_gains()

    def get_equalizer_bands(self) -> list[float]:
        return list(self._equalizer_bands)

    def set_equalizer_enabled(self, enabled: bool):
        self._equalizer_enabled = enabled
        from soundwave.library.config.config import save_setting
        save_setting("equalizer_enabled", enabled)

        self._apply_equalizer_gains()

    def get_equalizer_enabled(self) -> bool:
        return self._equalizer_enabled

    def set_equalizer_preamp(self, preamp: float):
        from soundwave.player.equalizer import clamp_gain
        self._equalizer_preamp = clamp_gain(preamp)
        from soundwave.library.config.config import save_setting
        save_setting("equalizer_preamp", self._equalizer_preamp)
        self._apply_equalizer_gains()

    def get_equalizer_preamp(self) -> float:
        return getattr(self, "_equalizer_preamp", 0.0)

    def get_eq_mode(self) -> str:
        return getattr(self, "_equalizer_mode", "graphic")

    def set_eq_mode(self, mode: str):
        if mode not in ("graphic", "parametric"):
            mode = "graphic"
        self._equalizer_mode = mode
        from soundwave.library.config.config import save_setting
        save_setting("equalizer_mode", mode)
        self._apply_equalizer_gains()

    def get_parametric_bands(self) -> list[dict]:
        return [dict(b) for b in getattr(self, "_parametric_bands", [])]

    def set_parametric_bands(self, bands: list[dict]):
        self._parametric_bands = [dict(b) for b in bands]
        from soundwave.library.config.config import save_setting
        save_setting("equalizer_parametric_bands", self._parametric_bands)
        self._apply_equalizer_gains()

    def get_tone_bass(self) -> float:
        return float(getattr(self, "_tone_bass", 0.0))

    def set_tone_bass(self, bass_db: float):
        self._tone_bass = max(-12.0, min(12.0, float(bass_db)))
        from soundwave.library.config.config import save_setting
        save_setting("equalizer_bass", self._tone_bass)
        self._apply_equalizer_gains()

    def get_tone_treble(self) -> float:
        return float(getattr(self, "_tone_treble", 0.0))

    def set_tone_treble(self, treble_db: float):
        self._tone_treble = max(-12.0, min(12.0, float(treble_db)))
        from soundwave.library.config.config import save_setting
        save_setting("equalizer_treble", self._tone_treble)
        self._apply_equalizer_gains()

    def get_stereo_balance(self) -> float:
        return float(getattr(self, "_stereo_balance", 0.0))

    def set_stereo_balance(self, balance: float):
        self._stereo_balance = max(-1.0, min(1.0, float(balance)))
        from soundwave.library.config.config import save_setting
        save_setting("equalizer_balance", self._stereo_balance)
        self._apply_equalizer_gains()

    def get_auto_headroom(self) -> bool:
        return bool(getattr(self, "_auto_headroom", True))

    def set_auto_headroom(self, enabled: bool):
        self._auto_headroom = bool(enabled)
        from soundwave.library.config.config import save_setting
        save_setting("equalizer_auto_headroom", self._auto_headroom)
        self._apply_equalizer_gains()

    def get_peak_limiter(self) -> bool:
        return bool(getattr(self, "_peak_limiter", True))

    def set_peak_limiter(self, enabled: bool):
        self._peak_limiter = bool(enabled)
        from soundwave.library.config.config import save_setting
        save_setting("equalizer_peak_limiter", self._peak_limiter)
        self._apply_equalizer_gains()

    def get_compressor_enabled(self) -> bool:
        return bool(getattr(self, "_compressor_enabled", False))

    def set_compressor_enabled(self, enabled: bool):
        self._compressor_enabled = bool(enabled)
        from soundwave.library.config.config import save_setting
        save_setting("equalizer_compressor", self._compressor_enabled)
        self._apply_equalizer_gains()

    # --- State queries ---

    def get_state(self) -> PlayerState:
        return self._state

    def get_current_song(self) -> Optional[Song]:
        return self._current_song

    def get_position(self) -> Optional[PlaybackPosition]:
        if not self._playbin or self._state == PlayerState.STOPPED:
            return None
        ok, current  = self._playbin.query_position(Gst.Format.TIME)
        _,  duration = self._playbin.query_duration(Gst.Format.TIME)
        if ok:
            return PlaybackPosition(current=current, duration=max(0, duration))
        return None

    # --- Callbacks ---

    def _sync_spectrum_posting(self):
        active = bool(self._spectrum_callbacks)
        for spec_el in (self._spec1, self._spec2):
            if spec_el is not None:
                try:
                    spec_el.set_property("post-messages", active)
                except Exception:
                    pass

    def connect_state(self,    cb: StateChangeCallback): self._state_callbacks.append(cb)
    def connect_song(self,     cb: SongChangeCallback):  self._song_callbacks.append(cb)
    def connect_position(self, cb: PositionCallback):    self._position_callbacks.append(cb)
    def connect_eos(self,      cb: EosCallback):         self._eos_callbacks.append(cb)
    def connect_spectrum(self, cb: Callable[[list[float]], None]):
        if cb not in self._spectrum_callbacks:
            self._spectrum_callbacks.append(cb)
        self._sync_spectrum_posting()
    def connect_queue(self,    cb: Callable[[list[Song]], None]): self._queue_callbacks.append(cb)
    def connect_volume(self,   cb: Callable[[float], None]):      self._volume_callbacks.append(cb)
    def connect_missing_file(self, cb: Callable[[Song], None]):   self._missing_file_callbacks.append(cb)

    def disconnect_spectrum(self, cb: Callable[[list[float]], None]):
        if cb in self._spectrum_callbacks:
            self._spectrum_callbacks.remove(cb)
        self._sync_spectrum_posting()

    def disconnect_song(self, cb: SongChangeCallback):
        if cb in self._song_callbacks:
            self._song_callbacks.remove(cb)

    def disconnect_queue(self, cb: Callable[[list[Song]], None]):
        if cb in self._queue_callbacks:
            self._queue_callbacks.remove(cb)

    def disconnect_all(self):
        self._state_callbacks.clear()
        self._song_callbacks.clear()
        self._position_callbacks.clear()
        self._eos_callbacks.clear()
        self._spectrum_callbacks.clear()
        self._queue_callbacks.clear()
        self._sync_spectrum_posting()

    # --- Internal ---

    def _get_target_volume_for_song(self, song: Optional[Song]) -> float:
        if song and is_rust_enabled():
            t_gain = float(getattr(song, "replaygain_track_gain", 0.0) or 0.0)
            a_gain = float(getattr(song, "replaygain_album_gain", 0.0) or 0.0)
            vol = rust_compute_replaygain_volume(self._volume, self._replaygain_mode, t_gain, a_gain)
            if vol is not None:
                return vol
        factor = 1.0
        if song:
            mode = self._replaygain_mode
            if mode == "track":
                gain = getattr(song, "replaygain_track_gain", 0.0)
                if gain != 0.0:
                    factor = 10 ** (gain / 20.0)
            elif mode == "album":
                gain = getattr(song, "replaygain_album_gain", 0.0)
                if gain == 0.0:
                    gain = getattr(song, "replaygain_track_gain", 0.0)
                if gain != 0.0:
                    factor = 10 ** (gain / 20.0)
        return self._volume * factor

    def set_gapless_enabled(self, enabled: bool):
        self._gapless_enabled = enabled
        from soundwave.library.config.config import save_setting
        save_setting("gapless_enabled", enabled)

    def get_gapless_enabled(self) -> bool:
        return self._gapless_enabled

    def _reset_crossfade_state(self):
        self._cancel_crossfade_timers()
        self._crossfade_triggered = False
        self._shutdown_playbin(self._get_inactive_playbin())
        if self._playbin:
            self._apply_volume_with_gain()

    def _finish_crossfade_immediately(self):
        self._cancel_crossfade_timers()
        self._crossfade_triggered = False
        self._shutdown_playbin(self._get_inactive_playbin())
        if self._playbin:
            self._apply_volume_with_gain()

    def _on_about_to_finish(self, playbin):
        if playbin != self._playbin:
            return
        if self._crossfade_duration > 0:
            return
            
        if not self._gapless_enabled:
            return
            
        if self._queue_manager.repeat_mode == RepeatMode.ONE and self._current_song:
            GLib.idle_add(lambda: self.play_file(self._current_song))
            return
            
        next_idx = self._queue_manager.get_next_index()
        if next_idx == -1:
            return
                
        song = self._queue_manager.queue[next_idx]
        self._queue_manager.current_index = next_idx
        self._next_song = song
        playbin.set_property("uri", Path(song.filepath).resolve().as_uri())
        self._gapless_advanced = True

    def _on_stream_start(self):
        if self._next_song:
            self._current_song = self._next_song
            self._next_song = None
            GLib.idle_add(lambda: self._emit_song())
            self._apply_volume_with_gain()
        self._gapless_advanced = False

    def _cancel_crossfade_timers(self):
        if self._crossfade_timer_id is not None:
            GLib.source_remove(self._crossfade_timer_id)
            self._crossfade_timer_id = None
        if self._crossfade_fade_out_timer is not None:
            GLib.source_remove(self._crossfade_fade_out_timer)
            self._crossfade_fade_out_timer = None
        if self._crossfade_fade_in_timer is not None:
            GLib.source_remove(self._crossfade_fade_in_timer)
            self._crossfade_fade_in_timer = None

    def _trigger_crossfade_transition(self, duration: float):
        if self._crossfade_timer_id is not None:
            self._finish_crossfade_immediately()

        next_idx = self._queue_manager.get_next_index()
        if next_idx == -1:
            self._crossfade_triggered = False
            return
                
        next_song = self._queue_manager.queue[next_idx]
        
        active_playbin = self._playbin
        inactive_playbin = self._get_inactive_playbin()
        if inactive_playbin is None or active_playbin is None:
            self._crossfade_triggered = False
            return
        
        inactive_playbin.set_state(Gst.State.NULL)
        inactive_playbin.set_property("uri", Path(next_song.filepath).resolve().as_uri())
        inactive_playbin.set_property("volume", 0.0)
        
        self._apply_equalizer_gains()
        
        self._playbin = inactive_playbin
        self._queue_manager.current_index = next_idx
        self._current_song = next_song
        
        self._start_crossfade_timer(active_playbin, inactive_playbin, duration)
        inactive_playbin.set_state(Gst.State.PLAYING)
        self._emit_song()

    def _start_crossfade_timer(self, fade_out_playbin, fade_in_playbin, duration: float):
        self._cancel_crossfade_timers()
        
        total_steps = int(duration * 10)
        if total_steps <= 0:
            self._shutdown_playbin(fade_out_playbin)
            self._crossfade_triggered = False
            self._apply_volume_with_gain()
            return
            
        target_volume = self._get_target_volume_for_song(self._current_song)
        start_volume_out = fade_out_playbin.get_property("volume")
        
        step_out = start_volume_out / total_steps
        step_in = target_volume / total_steps
        
        steps_remaining = total_steps
        
        def crossfade_step():
            nonlocal steps_remaining
            steps_remaining -= 1
            
            if steps_remaining <= 0:
                self._shutdown_playbin(fade_out_playbin)
                if self._playbin == fade_in_playbin:
                    fade_in_playbin.set_property("volume", target_volume)
                self._crossfade_timer_id = None
                self._crossfade_triggered = False
                return False
                
            vol_out = max(0.0, fade_out_playbin.get_property("volume") - step_out)
            fade_out_playbin.set_property("volume", vol_out)
            
            if self._playbin == fade_in_playbin:
                vol_in = min(target_volume, fade_in_playbin.get_property("volume") + step_in)
                fade_in_playbin.set_property("volume", vol_in)
                
            return True
            
        self._crossfade_timer_id = GLib.timeout_add(100, crossfade_step)

    def _on_bus_message(self, bus, message):
        t = message.type
        active_bus = self._playbin.get_bus() if self._playbin else None
        
        if bus == active_bus:
            if t == Gst.MessageType.EOS:
                self._on_eos()
            elif t == Gst.MessageType.STREAM_START:
                self._on_stream_start()
            elif t == Gst.MessageType.ERROR:
                err, debug = message.parse_error()
                print(f"[GStreamer] Error: {err} — {debug}")
                current = self.get_current_song()
                if current and current.filepath and not Path(current.filepath).exists():
                    for cb in getattr(self, "_missing_file_callbacks", []):
                        try:
                            cb(current)
                        except Exception as e:
                            print(f"[Player] Error en callback de archivo no encontrado: {e}")
                self.next()
            elif t == Gst.MessageType.STATE_CHANGED:
                if message.src == self._playbin:
                    _, new, _ = message.parse_state_changed()
                    if new == Gst.State.PLAYING:
                        self._set_state(PlayerState.PLAYING)
                    elif new == Gst.State.PAUSED:
                        if self._crossfade_timer_id is None:
                            self._set_state(PlayerState.PAUSED)
            elif t == Gst.MessageType.ELEMENT:
                struct = message.get_structure()
                if struct and struct.get_name() == "spectrum":
                    if not self._spectrum_callbacks:
                        return
                    try:
                        magnitudes = struct.get_value("magnitude")
                        if magnitudes:
                            if hasattr(magnitudes, "get_size"):
                                m_list = [magnitudes.get_nth(i) for i in range(magnitudes.get_size())]
                            elif isinstance(magnitudes, (list, tuple)):
                                m_list = magnitudes
                            else:
                                try:
                                    m_list = [magnitudes[i] for i in range(len(magnitudes))]
                                except Exception:
                                    m_list = list(magnitudes)
                            self._emit_spectrum(m_list)
                    except (TypeError, ValueError, IndexError):
                        struct_str = struct.to_string()
                        if is_rust_enabled():
                            m_list = rust_parse_spectrum_structure(struct_str)
                            if m_list:
                                self._emit_spectrum(m_list)
                                return
                        match = _SPECTRUM_BRACES_RE.search(struct_str)
                        if not match:
                            match = _SPECTRUM_FLOAT_RE.search(struct_str)
                            if match:
                                try:
                                    val_str = match.group(1)
                                    if val_str:
                                        self._emit_spectrum([float(val_str)])
                                except Exception:
                                    pass
                                return
                        if match:
                            try:
                                m_list = [float(x.strip()) for x in match.group(1).split(',') if x.strip()]
                                if m_list:
                                    self._emit_spectrum(m_list)
                            except Exception:
                                pass
                    except Exception:
                        pass
        else:
            if t == Gst.MessageType.EOS:
                self._shutdown_playbin(message.src)

    def _on_eos(self):
        self._emit_eos()
        if self._gapless_advanced:
            self._gapless_advanced = False
        else:
            self.next()

    def _set_state(self, state: PlayerState):
        if self._state == state:
            return
        self._state = state
        if state == PlayerState.PLAYING:
            self._start_position_timer()
        elif state in (PlayerState.STOPPED, PlayerState.PAUSED):
            self._finish_crossfade_immediately()
            if state == PlayerState.PAUSED:
                pos = self.get_position()
                if pos:
                    self._emit_position(pos)
            self._stop_position_timer()
        for cb in self._state_callbacks:
            cb(state)

    def _emit_song(self):
        for cb in self._song_callbacks:
            cb(self._current_song)

    def _emit_position(self, pos: PlaybackPosition):
        for cb in self._position_callbacks:
            cb(pos)

    def _emit_eos(self):
        for cb in self._eos_callbacks:
            cb()

    def _emit_spectrum(self, magnitudes: list[float]):
        for cb in self._spectrum_callbacks:
            cb(magnitudes)

    def _emit_queue(self):
        q = self.get_queue()
        for cb in self._queue_callbacks:
            try:
                cb(q)
            except Exception as e:
                print(f"[Player] Error emitting queue: {e}")

    def _start_position_timer(self):
        if self._position_timer is not None:
            return
        self._position_timer = GLib.timeout_add(180, self._poll_position)

    def _stop_position_timer(self):
        if self._position_timer:
            GLib.source_remove(self._position_timer)
            self._position_timer = None

    def _poll_position(self) -> bool:
        if self._state != PlayerState.PLAYING:
            self._position_timer = None
            return False
        pos = self.get_position()
        if pos:
            self._emit_position(pos)
            if (
                self._crossfade_duration > 0
                and not self._crossfade_triggered
                and pos.duration_seconds > 0
            ):
                effective_crossfade = min(self._crossfade_duration, pos.duration_seconds / 2.0)
                remaining_seconds = pos.duration_seconds - pos.current_seconds
                if remaining_seconds <= effective_crossfade:
                    self._crossfade_triggered = True
                    self._trigger_crossfade_transition(effective_crossfade)
        return True

    def destroy(self):
        self._stop_position_timer()
        self._cancel_crossfade_timers()
        if self._playbin1:
            self._playbin1.set_state(Gst.State.NULL)
        if self._playbin2:
            self._playbin2.set_state(Gst.State.NULL)
        self.disconnect_all()
