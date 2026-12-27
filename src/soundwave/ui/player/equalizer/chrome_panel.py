"""Barras superior/inferior, selector principal y lienzo de curva del ecualizador."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from .canvas import draw_response_curve


class EqualizerChromeMixin:
    """Construye la cabecera, fila de activación/presets, curva biquad y barra inferior."""

    def _build_header_bar(self) -> Adw.HeaderBar:
        header = Adw.HeaderBar()
        header.add_css_class("green-deck-header")

        actions = (
            (
                "document-open-symbolic",
                "Importar archivo AutoEQ (ParametricEq.txt)",
                self._on_import_autoeq_clicked,
            ),
            (
                "document-save-symbolic",
                "Guardar preset personalizado",
                self._on_save_preset_clicked,
            ),
            (
                "user-trash-symbolic",
                "Eliminar preset seleccionado",
                self._on_delete_selected_preset,
            ),
            (
                "edit-undo-symbolic",
                "Restablecer todo a plano (0 dB)",
                self._on_reset,
            ),
        )
        for icon_name, tooltip, handler in actions:
            btn = Gtk.Button.new_from_icon_name(icon_name)
            btn.add_css_class("flat")
            btn.set_tooltip_text(tooltip)
            btn.connect("clicked", handler)
            header.pack_end(btn)
        return header

    def _build_top_enable_row(self) -> Gtk.Box:
        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        top_row.set_valign(Gtk.Align.CENTER)

        self._enable_check = Gtk.CheckButton()
        self._enable_check.set_valign(Gtk.Align.START)
        self._enable_check.set_margin_top(2)
        top_row.append(self._enable_check)

        top_text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        top_text_col.set_hexpand(True)

        title_line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        enable_title = Gtk.Label(label="Activar el ecualizador")
        enable_title.add_css_class("eq-section-title")
        enable_title.set_xalign(0)
        title_line.append(enable_title)

        rust_badge = Gtk.Label(label="DSP 64-bit Rust")
        rust_badge.add_css_class("eq-rust-badge")
        title_line.append(rust_badge)
        top_text_col.append(title_line)

        enable_desc = Gtk.Label(
            label="Filtros biquad de fase precisa, control de tono estéreo y protección dinámica anti-recorte."
        )
        enable_desc.add_css_class("eq-subtle-desc")
        enable_desc.set_xalign(0)
        enable_desc.set_wrap(True)
        top_text_col.append(enable_desc)
        top_row.append(top_text_col)

        self._preset_dropdown = Gtk.DropDown()
        self._preset_dropdown.set_valign(Gtk.Align.CENTER)
        self._preset_dropdown.add_css_class("eq-preset-pill")
        self._refresh_preset_dropdown()
        self._preset_dropdown.connect("notify::selected", self._on_preset_changed)
        top_row.append(self._preset_dropdown)

        save_top_btn = Gtk.Button()
        save_top_btn.add_css_class("eq-chip-btn")
        save_top_btn.set_valign(Gtk.Align.CENTER)
        save_top_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        save_top_inner.append(Gtk.Image.new_from_icon_name("document-save-symbolic"))
        save_top_inner.append(Gtk.Label(label="Guardar preset"))
        save_top_btn.set_child(save_top_inner)
        save_top_btn.set_tooltip_text(
            "Guardar estos parámetros bajo un nombre en la lista de presets"
        )
        save_top_btn.connect("clicked", self._on_save_preset_clicked)
        top_row.append(save_top_btn)
        return top_row

    def _build_curve_section(self) -> Gtk.Box:
        curve_group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        self._curve_area = Gtk.DrawingArea()
        self._curve_area.set_content_height(155)
        self._curve_area.set_hexpand(True)
        self._curve_area.set_css_classes(["eq-curve-card"])
        self._curve_area.set_draw_func(self._on_draw_canvas)
        curve_group.append(self._curve_area)

        curve_meta_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        curve_left_lbl = Gtk.Label(
            label="Curva de ecualización (respuesta biquad real)"
        )
        curve_left_lbl.add_css_class("eq-subtle-desc")
        curve_left_lbl.set_xalign(0)
        curve_left_lbl.set_hexpand(True)
        curve_meta_row.append(curve_left_lbl)

        self._curve_summary_lbl = Gtk.Label(label="")
        self._curve_summary_lbl.add_css_class("eq-subtle-desc")
        self._curve_summary_lbl.set_xalign(1.0)
        curve_meta_row.append(self._curve_summary_lbl)

        curve_group.append(curve_meta_row)
        return curve_group

    def _build_bottom_action_bar(self) -> Gtk.Box:
        bottom_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        bottom_bar.add_css_class("eq-bottom-bar")

        self._save_feedback_lbl = Gtk.Label(
            label="Los cambios se aplican al audio en tiempo real"
        )
        self._save_feedback_lbl.add_css_class("eq-subtle-desc")
        self._save_feedback_lbl.set_xalign(0)
        self._save_feedback_lbl.set_hexpand(True)
        bottom_bar.append(self._save_feedback_lbl)

        reset_footer_btn = Gtk.Button(label="Restablecer")
        reset_footer_btn.add_css_class("eq-chip-btn")
        reset_footer_btn.connect("clicked", self._on_reset)
        bottom_bar.append(reset_footer_btn)

        preset_footer_btn = Gtk.Button()
        preset_footer_btn.add_css_class("eq-chip-btn")
        pf_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        pf_box.append(Gtk.Image.new_from_icon_name("document-save-symbolic"))
        pf_box.append(Gtk.Label(label="Guardar como preset…"))
        preset_footer_btn.set_child(pf_box)
        preset_footer_btn.connect("clicked", self._on_save_preset_clicked)
        bottom_bar.append(preset_footer_btn)

        save_cfg_btn = Gtk.Button()
        save_cfg_btn.add_css_class("eq-save-primary-btn")
        sc_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        sc_box.append(Gtk.Image.new_from_icon_name("object-select-symbolic"))
        sc_box.append(Gtk.Label(label="Guardar configuración"))
        save_cfg_btn.set_child(sc_box)
        save_cfg_btn.set_tooltip_text(
            "Confirmar y guardar toda la configuración actual del ecualizador"
        )
        save_cfg_btn.connect("clicked", self._on_save_configuration_clicked)
        bottom_bar.append(save_cfg_btn)
        return bottom_bar

    def _on_draw_canvas(self, area, cr, width, height):
        snap = self._player.get_dsp_snapshot(curve_samples=220)
        draw_response_curve(
            area,
            cr,
            width,
            height,
            self._band_mode,
            self._bands,
            self._preamp,
            self._player.get_equalizer_enabled(),
            dsp_snapshot=snap,
        )
