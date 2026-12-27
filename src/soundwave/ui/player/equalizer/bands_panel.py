"""Sección de bandas y faders gráficos ISO (5 | 10 | 15 | 31) del ecualizador."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Pango

from soundwave.player.equalizer import (
    BANDS_BY_MODE,
    UI_BAND_MODES,
    GAIN_MIN,
    GAIN_MAX,
    clamp_gain,
    _interpolate_gains,
)


class EqualizerBandsMixin:
    """Construye y sincroniza el contenedor de bandas y el modo gráfico."""

    def _build_bands_section(self) -> Gtk.Box:
        bands_section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        bands_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        bands_hdr.set_valign(Gtk.Align.CENTER)

        bands_title = Gtk.Label(label="Bandas")
        bands_title.add_css_class("eq-section-title")
        bands_title.set_xalign(0)
        bands_title.set_hexpand(True)
        bands_hdr.append(bands_title)

        self._band_count_seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self._band_count_seg.add_css_class("eq-segmented-box")
        for m in UI_BAND_MODES:
            b = Gtk.Button(label=str(m))
            b.add_css_class("eq-seg-btn")
            b.connect("clicked", lambda _btn, mode=m: self._set_band_count_mode(mode))
            self._band_count_seg.append(b)
            self._band_mode_btns[m] = b
        bands_hdr.append(self._band_count_seg)

        self._eq_type_seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self._eq_type_seg.add_css_class("eq-segmented-box")
        for key, label in (("graphic", "Gráfico"), ("parametric", "Paramétrico")):
            b = Gtk.Button(label=label)
            b.add_css_class("eq-seg-btn")
            b.connect("clicked", lambda _btn, k=key: self._set_eq_engine_mode(k))
            self._eq_type_seg.append(b)
            self._eq_type_btns[key] = b
        bands_hdr.append(self._eq_type_seg)

        bands_section.append(bands_hdr)

        self._bands_stack = Gtk.Stack()
        self._bands_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._bands_stack.set_transition_duration(150)

        graphic_scroll = Gtk.ScrolledWindow()
        graphic_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        graphic_scroll.set_min_content_height(245)
        graphic_scroll.add_css_class("eq-faders-card")

        self._sliders_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self._sliders_box.set_hexpand(True)
        self._sliders_box.set_halign(Gtk.Align.FILL)
        self._sliders_box.set_margin_top(10)
        self._sliders_box.set_margin_bottom(10)
        self._sliders_box.set_margin_start(10)
        self._sliders_box.set_margin_end(10)
        graphic_scroll.set_child(self._sliders_box)
        self._bands_stack.add_named(graphic_scroll, "graphic")

        self._bands_stack.add_named(self._build_parametric_page(), "parametric")
        bands_section.append(self._bands_stack)
        return bands_section

    def _rebuild_sliders(self):
        child = self._sliders_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self._sliders_box.remove(child)
            child = nxt
        self._sliders.clear()
        self._labels.clear()

        freqs = BANDS_BY_MODE.get(self._band_mode, BANDS_BY_MODE[10])
        n = len(freqs)
        if len(self._bands) != n:
            self._bands = (list(self._bands) + [0.0] * n)[:n]

        slider_w = 24 if n >= 31 else max(32, min(56, 720 // n))

        for i, (freq_name, _) in enumerate(freqs):
            band_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            band_box.set_size_request(slider_w, -1)
            band_box.set_hexpand(True)

            val = self._bands[i]
            txt = "0.0" if abs(val) < 0.05 else f"{val:+.1f}"
            value_label = Gtk.Label(label=txt)
            value_label.set_css_classes(["eq-fader-val"])
            band_box.append(value_label)
            self._labels.append(value_label)

            slider = Gtk.Scale.new_with_range(
                Gtk.Orientation.VERTICAL, GAIN_MIN, GAIN_MAX, 0.5
            )
            slider.set_size_request(-1, 185)
            slider.set_inverted(True)
            slider.set_draw_value(False)
            slider.set_value(val)
            slider.set_css_classes(["equalizer-slider"])
            slider._band_index = i
            slider.connect("value-changed", self._on_graphic_slider_changed)

            gesture = Gtk.GestureClick.new()
            gesture.set_button(0)
            gesture.connect(
                "pressed",
                lambda _g, n_press, _x, _y, idx=i: self._on_slider_double_clicked(
                    n_press, idx
                ),
            )
            slider.add_controller(gesture)

            band_box.append(slider)
            self._sliders.append(slider)

            freq_label = Gtk.Label(label=freq_name)
            freq_label.set_css_classes(["eq-fader-freq"])
            freq_label.set_ellipsize(Pango.EllipsizeMode.END)
            band_box.append(freq_label)

            self._sliders_box.append(band_box)

    def _apply_bands_to_sliders(self):
        was_loading = self._loading_initial_state
        self._loading_initial_state = True
        for i, slider in enumerate(self._sliders):
            if i < len(self._bands):
                val = self._bands[i]
                slider.set_value(val)
                self._labels[i].set_label("0.0" if abs(val) < 0.05 else f"{val:+.1f}")
        self._loading_initial_state = was_loading

    def _sync_mode_buttons(self):
        for m, btn in self._band_mode_btns.items():
            if m == self._band_mode:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")

        for k, btn in self._eq_type_btns.items():
            if k == self._eq_mode:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")

        self._band_count_seg.set_visible(self._eq_mode == "graphic")
        self._bands_stack.set_visible_child_name(self._eq_mode)

    def _set_band_count_mode(self, new_mode: int):
        if new_mode == self._band_mode or new_mode not in BANDS_BY_MODE:
            return
        src_freqs = [f for _, f in BANDS_BY_MODE[self._band_mode]]
        dst_freqs = [f for _, f in BANDS_BY_MODE[new_mode]]
        self._bands = [
            round(clamp_gain(g), 2)
            for g in _interpolate_gains(src_freqs, self._bands, dst_freqs)
        ]
        self._band_mode = new_mode
        self._rebuild_sliders()
        self._sync_mode_buttons()
        self._player.set_equalizer_bands(self._bands, self._band_mode)
        self._refresh_dsp_feedback()

    def _set_eq_engine_mode(self, mode: str):
        if mode == self._eq_mode or mode not in ("graphic", "parametric"):
            return
        self._eq_mode = mode
        self._sync_mode_buttons()
        self._player.set_eq_mode(mode)
        self._refresh_dsp_feedback()

    def _on_graphic_slider_changed(self, slider: Gtk.Scale):
        if self._is_destroying or self._loading_initial_state:
            return
        i = slider._band_index
        val = clamp_gain(slider.get_value())
        self._bands[i] = val
        self._labels[i].set_label("0.0" if abs(val) < 0.05 else f"{val:+.1f}")
        self._player.set_equalizer_bands(self._bands, self._band_mode)
        self._mark_custom_preset()
        self._refresh_dsp_feedback()

    def _on_slider_double_clicked(self, n_press: int, band_idx: int):
        if n_press == 2 and 0 <= band_idx < len(self._sliders):
            self._sliders[band_idx].set_value(0.0)
