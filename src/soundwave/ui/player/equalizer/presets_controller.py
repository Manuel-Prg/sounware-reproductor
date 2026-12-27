"""Controlador de presets, perfiles completos, importación AutoEQ y guardado de configuración."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib

from soundwave.library.config.config import save_setting
from soundwave.player.equalizer import (
    BANDS_BY_MODE,
    DEFAULT_PARAMETRIC_BANDS,
    _interpolate_gains,
    clamp_gain,
    delete_user_preset,
    get_full_user_presets,
    get_preset,
    get_preset_names,
    get_user_presets,
)
from soundwave.player.headphone_presets import (
    delete_headphone_preset,
    get_headphone_preset,
    get_headphone_preset_names,
)
from .presets_modal import show_import_autoeq_dialog, show_save_preset_dialog


class EqualizerPresetsMixin:
    """Gestiona la carga, creación, eliminación, reseteo y persistencia de perfiles del EQ."""

    def _refresh_preset_dropdown(self):
        items: list[tuple[str, str]] = [("custom", "Personalizado")]
        labels: list[str] = ["Personalizado"]

        for p in get_preset_names():
            items.append(("genre", p))
            labels.append(p)

        seen_user: set[str] = set()
        for up in get_full_user_presets().keys():
            seen_user.add(up)
            items.append(("user", up))
            labels.append(f"★ {up}")
        for up in get_user_presets().keys():
            if up not in seen_user:
                items.append(("user", up))
                labels.append(f"★ {up}")

        for hp in get_headphone_preset_names():
            items.append(("headphone", hp))
            labels.append(f"🎧 {hp}")

        self._preset_items = items
        self._preset_dropdown.set_model(Gtk.StringList.new(labels))

    def _mark_custom_preset(self):
        if self._preset_dropdown.get_selected() != 0:
            self._loading_initial_state = True
            self._preset_dropdown.set_selected(0)
            self._loading_initial_state = False
        save_setting("equalizer_preset", "Personalizado")

    def _select_preset(self, target_kind: str, target_name: str):
        for i, (k, n) in enumerate(self._preset_items):
            if k == target_kind and n == target_name:
                self._loading_initial_state = True
                self._preset_dropdown.set_selected(i)
                self._loading_initial_state = False
                return

    def _apply_full_user_profile(self, name: str, prof: dict):
        self._loading_initial_state = True
        p_mode = prof.get("mode", "graphic")
        if p_mode in ("graphic", "parametric"):
            self._eq_mode = p_mode
            self._player.set_eq_mode(p_mode)
        if "n_bands" in prof and int(prof["n_bands"]) in BANDS_BY_MODE:
            self._band_mode = int(prof["n_bands"])
        if isinstance(prof.get("bands"), list):
            self._bands = list(prof["bands"])
            self._rebuild_sliders()
            self._player.set_equalizer_bands(self._bands, self._band_mode)
        if isinstance(prof.get("parametric_bands"), list) and prof["parametric_bands"]:
            self._parametric_bands = [dict(b) for b in prof["parametric_bands"]]
            self._rebuild_parametric_rows()
            self._player.set_parametric_bands(self._parametric_bands)
        if "preamp" in prof:
            self._preamp = float(prof["preamp"])
            self._preamp_scale.set_value(self._preamp)
            self._preamp_val_lbl.set_text(self._format_db(self._preamp))
            self._player.set_equalizer_preamp(self._preamp)
        if "bass" in prof:
            self._bass = float(prof["bass"])
            self._bass_scale.set_value(self._bass)
            self._bass_val_lbl.set_text(self._format_db(self._bass))
            self._player.set_tone_bass(self._bass)
        if "treble" in prof:
            self._treble = float(prof["treble"])
            self._treble_scale.set_value(self._treble)
            self._treble_val_lbl.set_text(self._format_db(self._treble))
            self._player.set_tone_treble(self._treble)
        self._loading_initial_state = False
        self._sync_mode_buttons()
        save_setting("equalizer_preset", name)
        save_setting("equalizer_headphone_preset", "Ninguno")
        self._refresh_dsp_feedback()

    def _on_preset_changed(self, dropdown: Gtk.DropDown, _pspec):
        if self._is_destroying or self._loading_initial_state:
            return
        sel = dropdown.get_selected()
        if sel == 0 or sel >= len(self._preset_items):
            save_setting("equalizer_preset", "Personalizado")
            return

        kind, name = self._preset_items[sel]
        full_profiles = get_full_user_presets()
        if kind == "user" and name in full_profiles:
            self._apply_full_user_profile(name, full_profiles[name])
            return

        if kind in ("genre", "user"):
            self._bands = get_preset(name, self._band_mode)
            save_setting("equalizer_preset", name)
            save_setting("equalizer_headphone_preset", "Ninguno")
        elif kind == "headphone":
            stored = get_headphone_preset(name)
            if stored is None:
                return
            stored_n = len(stored) if len(stored) in BANDS_BY_MODE else 10
            src_freqs = [f for _, f in BANDS_BY_MODE[stored_n]]
            dst_freqs = [f for _, f in BANDS_BY_MODE[self._band_mode]]
            self._bands = [
                round(clamp_gain(g), 2)
                for g in _interpolate_gains(src_freqs, stored, dst_freqs)
            ]
            save_setting("equalizer_headphone_preset", name)
            save_setting("equalizer_preset", "Personalizado")

        if self._eq_mode != "graphic":
            self._eq_mode = "graphic"
            self._player.set_eq_mode("graphic")
            self._sync_mode_buttons()

        self._apply_bands_to_sliders()
        self._player.set_equalizer_bands(self._bands, self._band_mode)
        self._refresh_dsp_feedback()

    def _build_current_profile_dict(self) -> dict:
        self._flush_all_pending_inputs()
        return {
            "mode": self._eq_mode,
            "n_bands": self._band_mode,
            "bands": list(self._bands),
            "parametric_bands": [dict(b) for b in self._parametric_bands],
            "preamp": float(self._preamp),
            "bass": float(self._bass),
            "treble": float(self._treble),
        }

    def _on_save_configuration_clicked(self, _btn):
        self._flush_all_pending_inputs()
        self._player.set_eq_mode(self._eq_mode)
        self._player.set_equalizer_bands(self._bands, self._band_mode)
        self._player.set_parametric_bands(self._parametric_bands)
        self._player.set_equalizer_preamp(self._preamp)
        self._player.set_tone_bass(self._bass)
        self._player.set_tone_treble(self._treble)
        self._player.set_stereo_balance(self._balance)
        self._player.set_auto_headroom(self._auto_headroom)
        self._player.set_peak_limiter(self._peak_limiter)
        self._player.set_compressor_enabled(self._compressor)
        self._refresh_dsp_feedback()

        self._save_feedback_lbl.set_text("✓ Configuración guardada y activa")
        parent = self.get_transient_for()
        if parent and hasattr(parent, "add_toast"):
            parent.add_toast("Configuración del ecualizador guardada")
        GLib.timeout_add_seconds(
            3,
            lambda: (
                self._save_feedback_lbl.set_text(
                    "Los cambios se aplican al audio en tiempo real"
                )
                if not self._is_destroying
                else None
            )
            or False,
        )

    def _on_save_preset_clicked(self, _btn):
        profile = self._build_current_profile_dict()

        def on_saved(preset_name: str):
            self._refresh_preset_dropdown()
            self._select_preset("user", preset_name)
            save_setting("equalizer_preset", preset_name)
            self._save_feedback_lbl.set_text(f"✓ Preset «{preset_name}» guardado")

        show_save_preset_dialog(self, self._bands, on_saved, full_profile=profile)

    def _on_delete_selected_preset(self, _btn):
        sel = self._preset_dropdown.get_selected()
        if sel <= 0 or sel >= len(self._preset_items):
            return
        kind, name = self._preset_items[sel]
        if kind == "user":
            delete_user_preset(name)
        elif kind == "headphone":
            delete_headphone_preset(name)
        else:
            return
        save_setting("equalizer_preset", "Personalizado")
        save_setting("equalizer_headphone_preset", "Ninguno")
        self._refresh_preset_dropdown()
        self._preset_dropdown.set_selected(0)

    def _on_import_autoeq_clicked(self, _btn):
        def on_imported(
            preset_name: str,
            clamped_gains: list[float],
            param_filters=None,
            preamp_db=0.0,
        ):
            self._bands = clamped_gains
            self._apply_bands_to_sliders()
            self._player.set_equalizer_bands(self._bands, self._band_mode)

            if param_filters:
                self._parametric_bands = param_filters
                self._rebuild_parametric_rows()
                self._player.set_parametric_bands(self._parametric_bands)
                self._eq_mode = "parametric"
                self._player.set_eq_mode("parametric")
                self._sync_mode_buttons()
                if abs(preamp_db) > 0.01:
                    self._preamp = max(-15.0, min(15.0, preamp_db))
                    self._loading_initial_state = True
                    self._preamp_scale.set_value(self._preamp)
                    self._preamp_val_lbl.set_text(self._format_db(self._preamp))
                    self._loading_initial_state = False
                    self._player.set_equalizer_preamp(self._preamp)
                self._param_status_lbl.set_text(
                    f"Importados {len(param_filters)} filtros desde {preset_name}."
                )

            self._refresh_preset_dropdown()
            self._select_preset("headphone", preset_name)
            save_setting("equalizer_headphone_preset", preset_name)
            self._refresh_dsp_feedback()

        show_import_autoeq_dialog(self, self._band_mode, on_imported)

    def _on_reset(self, _btn):
        self._loading_initial_state = True
        self._bands = [0.0] * len(BANDS_BY_MODE[self._band_mode])
        self._parametric_bands = [dict(b) for b in DEFAULT_PARAMETRIC_BANDS]
        self._preamp = 0.0
        self._bass = 0.0
        self._treble = 0.0
        self._balance = 0.0

        self._preamp_scale.set_value(0.0)
        self._preamp_val_lbl.set_text("0.0 dB")
        self._bass_scale.set_value(0.0)
        self._bass_val_lbl.set_text("0.0 dB")
        self._treble_scale.set_value(0.0)
        self._treble_val_lbl.set_text("0.0 dB")
        self._balance_scale.set_value(0.0)
        self._balance_val_lbl.set_text("Center")

        self._apply_bands_to_sliders()
        self._rebuild_parametric_rows()
        self._preset_dropdown.set_selected(0)
        self._loading_initial_state = False

        self._player.set_equalizer_preamp(0.0)
        self._player.set_tone_bass(0.0)
        self._player.set_tone_treble(0.0)
        self._player.set_stereo_balance(0.0)
        self._player.set_equalizer_bands(self._bands, self._band_mode)
        self._player.set_parametric_bands(self._parametric_bands)
        save_setting("equalizer_preset", "Plano")
        save_setting("equalizer_headphone_preset", "Ninguno")
        self._select_preset("genre", "Plano")
        self._refresh_dsp_feedback()
