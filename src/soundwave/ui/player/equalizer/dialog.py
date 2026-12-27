"""Orquestador principal de la ventana del ecualizador DSP."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from soundwave.library.config.config import load_settings
from soundwave.player.engine import Player
from soundwave.player.equalizer import BANDS_BY_MODE, DEFAULT_PARAMETRIC_BANDS
from .bands_panel import EqualizerBandsMixin
from .chrome_panel import EqualizerChromeMixin
from .parametric_panel import EqualizerParametricMixin
from .presets_controller import EqualizerPresetsMixin
from .tone_dynamics_panel import EqualizerToneDynamicsMixin
from .widgets import (
    FILTER_KINDS,
    MAX_PARAMETRIC_BANDS,
    PARAM_GAIN_MAX,
    PARAM_GAIN_MIN,
    ParamNumberControl,
    _ParamNumberControl,
    _clamp_param_gain,
)

__all__ = [
    "EqualizerDialog",
    "ParamNumberControl",
    "_ParamNumberControl",
    "_clamp_param_gain",
    "FILTER_KINDS",
    "PARAM_GAIN_MIN",
    "PARAM_GAIN_MAX",
    "MAX_PARAMETRIC_BANDS",
]


class EqualizerDialog(
    Adw.Window,
    EqualizerChromeMixin,
    EqualizerBandsMixin,
    EqualizerParametricMixin,
    EqualizerToneDynamicsMixin,
    EqualizerPresetsMixin,
):
    """Ventana modal del ecualizador gráfico/paramétrico 64-bit Rust + controles DSP."""

    def __init__(self, player: Player, parent):
        super().__init__()
        self._player = player
        self.set_transient_for(parent)
        self.set_modal(True)
        self.set_title("Ecualizador")
        self.set_default_size(900, 760)

        self._loading_initial_state = True
        self._is_destroying = False

        self._eq_mode: str = player.get_eq_mode()
        self._band_mode: int = player._equalizer_n_bands
        if self._band_mode not in BANDS_BY_MODE:
            self._band_mode = 10
        self._bands: list[float] = list(player.get_equalizer_bands())
        self._parametric_bands: list[dict] = player.get_parametric_bands() or [
            dict(b) for b in DEFAULT_PARAMETRIC_BANDS
        ]

        self._preamp: float = player.get_equalizer_preamp()
        self._bass: float = player.get_tone_bass()
        self._treble: float = player.get_tone_treble()
        self._balance: float = player.get_stereo_balance()
        self._auto_headroom: bool = player.get_auto_headroom()
        self._peak_limiter: bool = player.get_peak_limiter()
        self._compressor: bool = player.get_compressor_enabled()

        self._sliders: list[Gtk.Scale] = []
        self._labels: list[Gtk.Label] = []
        self._param_controls: list[ParamNumberControl] = []
        self._band_mode_btns: dict[int, Gtk.Button] = {}
        self._eq_type_btns: dict[str, Gtk.Button] = {}
        self._preset_items: list[tuple[str, str]] = []

        self._build_ui()
        self._setup_initial_state()
        self.connect("destroy", self._on_destroy)

    def _build_ui(self):
        toolbar_view = Adw.ToolbarView()
        self.set_content(toolbar_view)
        toolbar_view.add_top_bar(self._build_header_bar())

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(880)
        clamp.set_tightening_threshold(660)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        outer.set_margin_top(18)
        outer.set_margin_bottom(28)
        outer.set_margin_start(22)
        outer.set_margin_end(22)

        outer.append(self._build_top_enable_row())
        outer.append(self._build_curve_section())
        outer.append(self._build_bands_section())
        outer.append(self._build_tone_section())
        outer.append(self._build_dynamics_section())

        self._rebuild_sliders()
        self._rebuild_parametric_rows()
        self._sync_mode_buttons()

        clamp.set_child(outer)
        scroll.set_child(clamp)
        toolbar_view.set_content(scroll)
        toolbar_view.add_bottom_bar(self._build_bottom_action_bar())

    def _refresh_dsp_feedback(self):
        snap = self._player.get_dsp_snapshot(curve_samples=220)
        eff_preamp = float(snap.get("effective_preamp_db", self._preamp))
        self._preamp_sub_lbl.set_text(
            f"Ganancia de entrada después del margen dinámico: {eff_preamp:+.1f} dB"
        )
        if self._eq_mode == "parametric":
            active_n = sum(1 for b in self._parametric_bands if b.get("enabled", True))
            mode_txt = f"Paramétrico ({active_n} filtros)"
        else:
            mode_txt = f"{self._band_mode} bandas"
        self._curve_summary_lbl.set_text(
            f"{mode_txt} · Preamp {self._preamp:+.1f} dB (efectivo {eff_preamp:+.1f} dB)"
        )
        self._curve_area.queue_draw()

    def _setup_initial_state(self):
        self._loading_initial_state = True

        enabled = self._player.get_equalizer_enabled()
        self._enable_check.set_active(enabled)
        self._enable_check.connect("toggled", self._on_enable_toggled)
        self._set_controls_sensitive(enabled)

        settings = load_settings()
        saved_hp = settings.get("equalizer_headphone_preset", "Ninguno")
        saved_preset = settings.get("equalizer_preset", "Personalizado")

        if saved_hp and saved_hp != "Ninguno":
            self._select_preset("headphone", saved_hp)
        elif saved_preset and saved_preset != "Personalizado":
            self._select_preset("genre", saved_preset)
            if self._preset_dropdown.get_selected() == 0:
                self._select_preset("user", saved_preset)

        self._loading_initial_state = False
        self._refresh_dsp_feedback()

    def _set_controls_sensitive(self, sensitive: bool):
        for widget in (
            self._bands_stack,
            self._band_count_seg,
            self._eq_type_seg,
            self._preset_dropdown,
            self._preamp_scale,
            self._bass_scale,
            self._treble_scale,
            self._balance_scale,
            self._headroom_check,
            self._limiter_check,
            self._compressor_check,
        ):
            widget.set_sensitive(sensitive)

    def _on_enable_toggled(self, chk: Gtk.CheckButton):
        if self._is_destroying or self._loading_initial_state:
            return
        state = chk.get_active()
        self._player.set_equalizer_enabled(state)
        self._set_controls_sensitive(state)
        self._refresh_dsp_feedback()

    def _on_destroy(self, _widget):
        self._is_destroying = True
