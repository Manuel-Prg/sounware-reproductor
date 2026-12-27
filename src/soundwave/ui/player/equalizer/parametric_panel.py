"""Banco de filtros paramétricos (orden AutoEQ: Type | Frequency (Hz) | Q | Gain (dB))."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gdk, Pango

from soundwave.player.headphone_presets import extract_autoeq_parametric_filters
from .widgets import (
    FILTER_KINDS,
    MAX_PARAMETRIC_BANDS,
    PARAM_GAIN_MAX,
    PARAM_GAIN_MIN,
    ParamNumberControl,
    clamp_param_gain,
)

_PARAM_COLUMNS: tuple[tuple[str, int, bool], ...] = (
    ("ON", 26, False),
    ("#", 26, False),
    ("Filter Type", 152, False),
    ("Frequency (Hz)", -1, True),
    ("Q", -1, True),
    ("Gain (dB)", -1, True),
    ("", 34, False),
)


class EqualizerParametricMixin:
    """Construye y controla la tabla de filtros biquad paramétricos y pegado AutoEQ."""

    def _build_parametric_page(self) -> Gtk.Box:
        param_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        param_card.add_css_class("eq-faders-card")
        param_card.set_margin_top(2)

        col_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        col_hdr.set_margin_top(10)
        col_hdr.set_margin_start(16)
        col_hdr.set_margin_end(16)

        for title, min_w, expand in _PARAM_COLUMNS:
            lbl = Gtk.Label(label=title)
            if title:
                lbl.add_css_class("eq-col-header")
            if min_w > 0:
                lbl.set_size_request(min_w, -1)
            if expand or min_w >= 100:
                lbl.set_xalign(0)
            if expand:
                lbl.set_hexpand(True)
            col_hdr.append(lbl)

        param_card.append(col_hdr)

        self._param_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._param_list_box.set_margin_start(12)
        self._param_list_box.set_margin_end(12)
        param_card.append(self._param_list_box)

        param_footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        param_footer.set_margin_top(4)
        param_footer.set_margin_start(12)
        param_footer.set_margin_end(12)
        param_footer.set_margin_bottom(12)

        add_filter_btn = Gtk.Button()
        add_filter_btn.add_css_class("eq-chip-btn")
        add_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        add_box.append(Gtk.Image.new_from_icon_name("list-add-symbolic"))
        add_box.append(Gtk.Label(label="Añadir filtro"))
        add_filter_btn.set_child(add_box)
        add_filter_btn.connect("clicked", self._on_add_parametric_band)
        param_footer.append(add_filter_btn)

        paste_autoeq_btn = Gtk.Button()
        paste_autoeq_btn.add_css_class("eq-chip-btn")
        paste_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        paste_box.append(Gtk.Image.new_from_icon_name("edit-paste-symbolic"))
        paste_box.append(Gtk.Label(label="Pegar tabla / texto AutoEQ"))
        paste_autoeq_btn.set_child(paste_box)
        paste_autoeq_btn.set_tooltip_text(
            "Pega desde el portapapeles un ParametricEq.txt o las filas copiadas de autoeq.app"
        )
        paste_autoeq_btn.connect("clicked", self._on_paste_autoeq_clicked)
        param_footer.append(paste_autoeq_btn)

        self._param_status_lbl = Gtk.Label(
            label="Acepta negativos (-5.2), punto o coma, y hasta 64 filtros."
        )
        self._param_status_lbl.add_css_class("eq-subtle-desc")
        self._param_status_lbl.set_hexpand(True)
        self._param_status_lbl.set_xalign(1.0)
        self._param_status_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        param_footer.append(self._param_status_lbl)

        param_card.append(param_footer)
        return param_card

    def _rebuild_parametric_rows(self):
        child = self._param_list_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self._param_list_box.remove(child)
            child = nxt
        self._param_controls.clear()

        kind_codes = [k for k, _ in FILTER_KINDS]
        kind_labels = [lbl for _, lbl in FILTER_KINDS]

        for idx, band in enumerate(self._parametric_bands):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.add_css_class("eq-param-row")
            row.set_valign(Gtk.Align.CENTER)

            en_chk = Gtk.CheckButton()
            en_chk.set_active(bool(band.get("enabled", True)))
            en_chk.connect("toggled", self._on_param_enabled_changed, idx)
            row.append(en_chk)

            idx_lbl = Gtk.Label(label=f"#{idx + 1}")
            idx_lbl.add_css_class("eq-fader-freq")
            idx_lbl.set_size_request(26, -1)
            idx_lbl.set_xalign(0)
            row.append(idx_lbl)

            kind_dd = Gtk.DropDown(model=Gtk.StringList.new(kind_labels))
            kind_dd.set_size_request(152, -1)
            cur_kind = str(band.get("kind", "PK")).upper()
            kind_dd.set_selected(kind_codes.index(cur_kind) if cur_kind in kind_codes else 1)
            kind_dd.connect("notify::selected", self._on_param_kind_changed, idx)
            row.append(kind_dd)

            freq_ctrl = ParamNumberControl(
                10.0,
                22000.0,
                1.0,
                0,
                float(band.get("freq", 1000.0)),
                lambda val, i=idx: self._on_param_freq_val(i, val),
                width_chars=6,
                tooltip="Frecuencia central o de corte en Hz (10 – 22000)",
            )
            freq_ctrl.set_hexpand(True)
            row.append(freq_ctrl)

            q_ctrl = ParamNumberControl(
                0.05,
                30.0,
                0.01,
                2,
                float(band.get("q", 0.70)),
                lambda val, i=idx: self._on_param_q_val(i, val),
                width_chars=5,
                tooltip="Factor Q / ancho de banda (0.05 – 30.00, ej. 0.42 o 1.03)",
            )
            q_ctrl.set_hexpand(True)
            row.append(q_ctrl)

            gain_ctrl = ParamNumberControl(
                PARAM_GAIN_MIN,
                PARAM_GAIN_MAX,
                0.1,
                1,
                float(band.get("gain", 0.0)),
                lambda val, i=idx: self._on_param_gain_val(i, val),
                width_chars=5,
                tooltip="Ganancia en dB (-24.0 a +24.0, ej. -5.2 o 4.9)",
            )
            gain_ctrl.set_hexpand(True)
            row.append(gain_ctrl)
            self._param_controls.extend([freq_ctrl, q_ctrl, gain_ctrl])

            rm_btn = Gtk.Button.new_from_icon_name("user-trash-symbolic")
            rm_btn.set_css_classes(["flat", "circular"])
            rm_btn.set_tooltip_text("Eliminar filtro")
            rm_btn.set_sensitive(len(self._parametric_bands) > 1)
            rm_btn.connect("clicked", self._on_remove_parametric_band, idx)
            row.append(rm_btn)

            self._param_list_box.append(row)

    def _flush_all_pending_inputs(self):
        for ctrl in self._param_controls:
            ctrl.commit_format()

    def _commit_parametric_change(self):
        if self._is_destroying or self._loading_initial_state:
            return
        self._player.set_parametric_bands(self._parametric_bands)
        self._mark_custom_preset()
        self._refresh_dsp_feedback()

    def _on_param_enabled_changed(self, chk: Gtk.CheckButton, idx: int):
        if 0 <= idx < len(self._parametric_bands):
            self._parametric_bands[idx]["enabled"] = chk.get_active()
            self._commit_parametric_change()

    def _on_param_kind_changed(self, dd: Gtk.DropDown, _pspec, idx: int):
        if 0 <= idx < len(self._parametric_bands):
            sel = dd.get_selected()
            if 0 <= sel < len(FILTER_KINDS):
                self._parametric_bands[idx]["kind"] = FILTER_KINDS[sel][0]
                self._commit_parametric_change()

    def _on_param_freq_val(self, idx: int, val: float):
        if 0 <= idx < len(self._parametric_bands):
            self._parametric_bands[idx]["freq"] = round(val, 1)
            self._commit_parametric_change()

    def _on_param_gain_val(self, idx: int, val: float):
        if 0 <= idx < len(self._parametric_bands):
            self._parametric_bands[idx]["gain"] = round(clamp_param_gain(val), 2)
            self._commit_parametric_change()

    def _on_param_q_val(self, idx: int, val: float):
        if 0 <= idx < len(self._parametric_bands):
            self._parametric_bands[idx]["q"] = round(val, 2)
            self._commit_parametric_change()

    def _on_add_parametric_band(self, _btn):
        if len(self._parametric_bands) >= MAX_PARAMETRIC_BANDS:
            return
        self._parametric_bands.append(
            {"enabled": True, "kind": "PK", "freq": 1000.0, "gain": 0.0, "q": 1.00}
        )
        self._rebuild_parametric_rows()
        self._commit_parametric_change()
        self._param_status_lbl.set_text(f"{len(self._parametric_bands)} filtros activos.")

    def _on_remove_parametric_band(self, _btn, idx: int):
        if len(self._parametric_bands) <= 1:
            return
        if 0 <= idx < len(self._parametric_bands):
            self._parametric_bands.pop(idx)
            self._rebuild_parametric_rows()
            self._commit_parametric_change()
            self._param_status_lbl.set_text(f"{len(self._parametric_bands)} filtros activos.")

    def _on_paste_autoeq_clicked(self, _btn):
        display = Gdk.Display.get_default()
        if display is None:
            return
        clipboard = display.get_clipboard()

        def on_text_read(cb, res):
            try:
                text = cb.read_text_finish(res)
            except Exception:
                text = None
            if not text or not text.strip():
                self._param_status_lbl.set_text("El portapapeles está vacío.")
                return
            filters, preamp_db = extract_autoeq_parametric_filters(text)
            if not filters:
                self._param_status_lbl.set_text(
                    "No se detectaron filtros AutoEQ en el texto copiado."
                )
                return
            self._parametric_bands = filters
            self._rebuild_parametric_rows()
            self._player.set_parametric_bands(self._parametric_bands)
            if abs(preamp_db) > 0.01:
                self._preamp = max(-15.0, min(15.0, preamp_db))
                self._loading_initial_state = True
                self._preamp_scale.set_value(self._preamp)
                self._preamp_val_lbl.set_text(self._format_db(self._preamp))
                self._loading_initial_state = False
                self._player.set_equalizer_preamp(self._preamp)
            self._mark_custom_preset()
            self._refresh_dsp_feedback()
            self._param_status_lbl.set_text(
                f"Importados {len(filters)} filtros (Preamp {preamp_db:+.1f} dB)."
            )

        clipboard.read_text_async(None, on_text_read)
