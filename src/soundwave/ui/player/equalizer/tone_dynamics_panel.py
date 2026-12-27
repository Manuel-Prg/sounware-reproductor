"""Secciones «Tono y estéreo» y «Dinámica» del ecualizador."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from soundwave.player.equalizer import clamp_gain
from .widgets import (
    build_dynamics_row,
    build_tone_row,
    format_balance,
    format_db,
)


class EqualizerToneDynamicsMixin:
    """Construye y sincroniza los controles de preamplificador, tono, balance y dinámica."""

    _format_db = staticmethod(format_db)
    _format_balance = staticmethod(format_balance)

    def _build_tone_section(self) -> Gtk.Box:
        tone_section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        tone_hdr = Gtk.Label(label="Tono y estéreo")
        tone_hdr.add_css_class("eq-section-title")
        tone_hdr.set_xalign(0)
        tone_section.append(tone_hdr)

        tone_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        tone_card.add_css_class("eq-settings-card")

        self._preamp_sub_lbl = Gtk.Label(
            label="Ganancia de entrada después del margen dinámico: 0.0 dB"
        )
        self._preamp_scale, self._preamp_val_lbl = build_tone_row(
            tone_card,
            "Preamplificador",
            self._preamp_sub_lbl,
            -15.0,
            15.0,
            0.1,
            self._preamp,
            format_db,
            self._on_preamp_changed,
            0.0,
        )
        self._bass_scale, self._bass_val_lbl = build_tone_row(
            tone_card,
            "Bajo",
            None,
            -12.0,
            12.0,
            0.5,
            self._bass,
            format_db,
            self._on_bass_changed,
            0.0,
        )
        self._treble_scale, self._treble_val_lbl = build_tone_row(
            tone_card,
            "Agudos",
            None,
            -12.0,
            12.0,
            0.5,
            self._treble,
            format_db,
            self._on_treble_changed,
            0.0,
        )
        self._balance_scale, self._balance_val_lbl = build_tone_row(
            tone_card,
            "Balance",
            None,
            -1.0,
            1.0,
            0.02,
            self._balance,
            format_balance,
            self._on_balance_changed,
            0.0,
        )

        tone_section.append(tone_card)
        return tone_section

    def _build_dynamics_section(self) -> Gtk.Box:
        dyn_section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        dyn_hdr = Gtk.Label(label="Dinámica")
        dyn_hdr.add_css_class("eq-section-title")
        dyn_hdr.set_xalign(0)
        dyn_section.append(dyn_hdr)

        dyn_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        dyn_card.add_css_class("eq-settings-card")

        self._headroom_check = build_dynamics_row(
            dyn_card,
            "Espacio libre automático",
            "Reduce la ganancia de entrada para dejar margen a las frecuencias realzadas.",
            self._auto_headroom,
            self._on_headroom_toggled,
        )
        self._limiter_check = build_dynamics_row(
            dyn_card,
            "Peak limiter",
            "Mantiene los picos por debajo de -0.5 dBFS para reducir el recorte digital.",
            self._peak_limiter,
            self._on_limiter_toggled,
        )
        self._compressor_check = build_dynamics_row(
            dyn_card,
            "Compresor",
            "Reduce la diferencia de volumen entre los pasajes suaves y los fuertes.",
            self._compressor,
            self._on_compressor_toggled,
        )

        dyn_section.append(dyn_card)
        return dyn_section

    def _on_preamp_changed(self, scale: Gtk.Scale, val_lbl: Gtk.Label):
        val = clamp_gain(scale.get_value())
        val_lbl.set_text(format_db(val))
        if self._is_destroying or self._loading_initial_state:
            return
        self._preamp = val
        self._player.set_equalizer_preamp(val)
        self._refresh_dsp_feedback()

    def _on_bass_changed(self, scale: Gtk.Scale, val_lbl: Gtk.Label):
        val = scale.get_value()
        val_lbl.set_text(format_db(val))
        if self._is_destroying or self._loading_initial_state:
            return
        self._bass = val
        self._player.set_tone_bass(val)
        self._refresh_dsp_feedback()

    def _on_treble_changed(self, scale: Gtk.Scale, val_lbl: Gtk.Label):
        val = scale.get_value()
        val_lbl.set_text(format_db(val))
        if self._is_destroying or self._loading_initial_state:
            return
        self._treble = val
        self._player.set_tone_treble(val)
        self._refresh_dsp_feedback()

    def _on_balance_changed(self, scale: Gtk.Scale, val_lbl: Gtk.Label):
        val = scale.get_value()
        val_lbl.set_text(format_balance(val))
        if self._is_destroying or self._loading_initial_state:
            return
        self._balance = val
        self._player.set_stereo_balance(val)

    def _on_headroom_toggled(self, chk: Gtk.CheckButton):
        if self._is_destroying or self._loading_initial_state:
            return
        self._auto_headroom = chk.get_active()
        self._player.set_auto_headroom(self._auto_headroom)
        self._refresh_dsp_feedback()

    def _on_limiter_toggled(self, chk: Gtk.CheckButton):
        if self._is_destroying or self._loading_initial_state:
            return
        self._peak_limiter = chk.get_active()
        self._player.set_peak_limiter(self._peak_limiter)
        self._refresh_dsp_feedback()

    def _on_compressor_toggled(self, chk: Gtk.CheckButton):
        if self._is_destroying or self._loading_initial_state:
            return
        self._compressor = chk.get_active()
        self._player.set_compressor_enabled(self._compressor)
