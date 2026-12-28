"""Página de Reproducción y Audio: acceso directo al DSP biquad, ReplayGain, Crossfade y Gapless."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from soundwave.library.config.config import load_settings, save_setting
from soundwave.player.equalizer import BANDS_BY_MODE, UI_BAND_MODES
from .widgets import build_page_hero


class PlaybackPage(Adw.PreferencesPage):
    def __init__(self, parent_window, settings_dialog):
        super().__init__()
        self.parent_window = parent_window
        self.settings_dialog = settings_dialog

        self.set_title("Reproducción")
        self.set_icon_name("multimedia-volume-control-symbolic")

        self.add(
            build_page_hero(
                "multimedia-volume-control-symbolic",
                "badge-blue",
                "Reproducción y Audio",
                "Configura el motor DSP de 64 bits, la normalización de volumen y las transiciones entre pistas.",
            )
        )

        self.add(self._build_dsp_group())
        self.add(self._build_transitions_group())

    def _get_player(self):
        return getattr(self.parent_window, "player", None)

    def _build_dsp_group(self) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup()
        group.set_title("Procesamiento DSP y Ecualización")
        group.set_description("Filtros biquad de precisión, soporte AutoEQ, tono estéreo y limitador")

        settings = load_settings()
        player = self._get_player()

        eq_row = Adw.ActionRow()
        eq_row.set_title("Ecualizador Gráfico y Paramétrico")
        eq_enabled = (
            player.get_equalizer_enabled()
            if player and hasattr(player, "get_equalizer_enabled")
            else settings.get("equalizer_enabled", False)
        )
        preset_name = settings.get("equalizer_preset", "Plano")
        state_txt = "Activado" if eq_enabled else "Desactivado"
        eq_row.set_subtitle(f"Estado actual: {state_txt} · Perfil: {preset_name}")

        open_eq_btn = Gtk.Button(label="Abrir Ecualizador…")
        open_eq_btn.set_valign(Gtk.Align.CENTER)
        open_eq_btn.add_css_class("suggested-action")
        open_eq_btn.connect("clicked", self._on_open_equalizer_clicked)
        eq_row.add_suffix(open_eq_btn)
        group.add(eq_row)

        eq_bands_row = Adw.ComboRow()
        eq_bands_row.set_title("Resolución de bandas ISO (Modo Gráfico)")
        eq_bands_row.set_subtitle("Cantidad predeterminada de bandas en el ecualizador gráfico")
        band_modes = list(UI_BAND_MODES)
        eq_bands_row.set_model(
            Gtk.StringList.new([f"{n} bandas ISO" for n in band_modes])
        )

        current_n_bands = settings.get("equalizer_n_bands", 10)
        if current_n_bands not in band_modes:
            current_n_bands = 10
        eq_bands_row.set_selected(band_modes.index(current_n_bands))

        def on_eq_bands_changed(row, _pspec):
            sel = row.get_selected()
            if 0 <= sel < len(band_modes):
                n_bands = band_modes[sel]
                save_setting("equalizer_n_bands", n_bands)
                pl = self._get_player()
                if pl and hasattr(pl, "set_equalizer_bands"):
                    cur = list(pl.get_equalizer_bands())
                    resized = (cur + [0.0] * len(BANDS_BY_MODE[n_bands]))[
                        : len(BANDS_BY_MODE[n_bands])
                    ]
                    pl.set_equalizer_bands(resized, n_bands)

        eq_bands_row.connect("notify::selected", on_eq_bands_changed)
        group.add(eq_bands_row)
        return group

    def _build_transitions_group(self) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup()
        group.set_title("Normalización y Transiciones")
        group.set_description("Controla la continuidad y consistencia de volumen entre canciones")

        settings = load_settings()

        replaygain_row = Adw.ComboRow()
        replaygain_row.set_title("ReplayGain")
        replaygain_row.set_subtitle("Ajusta automáticamente la ganancia según las etiquetas del archivo")
        replaygain_row.set_model(
            Gtk.StringList.new(
                ["Desactivado", "Por Pista (Track)", "Por Álbum (Album)"]
            )
        )

        rg_modes = ("off", "track", "album")
        current_rg = settings.get("replaygain_mode", "track")
        replaygain_row.set_selected(
            rg_modes.index(current_rg) if current_rg in rg_modes else 1
        )

        def on_replaygain_changed(row, _pspec):
            sel = row.get_selected()
            mode = rg_modes[sel] if 0 <= sel < len(rg_modes) else "off"
            save_setting("replaygain_mode", mode)
            pl = self._get_player()
            if pl:
                pl._replaygain_mode = mode
                if hasattr(pl, "_apply_volume_with_gain"):
                    pl._apply_volume_with_gain()

        replaygain_row.connect("notify::selected", on_replaygain_changed)
        group.add(replaygain_row)

        crossfade_row = Adw.SpinRow()
        crossfade_row.set_title("Crossfade")
        crossfade_row.set_subtitle("Fundido cruzado suave al cambiar de pista (en segundos)")
        crossfade_row.set_digits(1)
        crossfade_row.set_adjustment(Gtk.Adjustment.new(0.0, 0.0, 10.0, 0.5, 1.0, 0.0))
        crossfade_row.set_value(float(settings.get("crossfade_duration", 0)))

        def on_crossfade_changed(row, _pspec):
            val = round(float(row.get_value()), 1)
            save_setting("crossfade_duration", val)
            pl = self._get_player()
            if pl:
                pl._crossfade_duration = val

        crossfade_row.connect("notify::value", on_crossfade_changed)
        group.add(crossfade_row)

        gapless_row = Adw.SwitchRow()
        gapless_row.set_title("Reproducción sin pausa (Gapless)")
        gapless_row.set_subtitle("Enlaza pistas consecutivas sin silencios intermedios en álbumes continuos")
        gapless_row.set_active(bool(settings.get("gapless_enabled", True)))

        def on_gapless_toggled(row, _pspec):
            val = row.get_active()
            save_setting("gapless_enabled", val)
            pl = self._get_player()
            if pl and hasattr(pl, "set_gapless_enabled"):
                pl.set_gapless_enabled(val)

        gapless_row.connect("notify::active", on_gapless_toggled)
        group.add(gapless_row)
        return group

    def _on_open_equalizer_clicked(self, _btn) -> None:
        self.settings_dialog.close()
        if hasattr(self.parent_window, "_on_show_equalizer"):
            self.parent_window._on_show_equalizer()
