"""Widgets atómicos, constantes y formateadores puros del ecualizador."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

FILTER_KINDS: list[tuple[str, str]] = [
    ("LSC", "Low shelf (LSC)"),
    ("PK", "Peaking (PK)"),
    ("HSC", "High shelf (HSC)"),
]
PARAM_GAIN_MIN = -24.0
PARAM_GAIN_MAX = 24.0
MAX_PARAMETRIC_BANDS = 64


def clamp_param_gain(val: float) -> float:
    return max(PARAM_GAIN_MIN, min(PARAM_GAIN_MAX, float(val)))


_clamp_param_gain = clamp_param_gain


def format_param_number(val: float, digits: int) -> str:
    if digits == 0:
        if abs(val - round(val)) > 0.01:
            return f"{val:.1f}"
        return f"{int(round(val))}"
    return f"{val:.{digits}f}"


def parse_numeric_input(raw: str) -> float | None:
    """Parsea entradas numéricas aceptando negativos, punto/coma decimal y sufijos Hz/dB."""
    cleaned = raw.strip().replace(",", ".")
    for suffix in ("hz", "db"):
        if cleaned.lower().endswith(suffix):
            cleaned = cleaned[: -len(suffix)].strip()
    if cleaned in ("", "-", "+", ".", "-.", "+."):
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def format_db(v: float) -> str:
    if abs(v) < 0.05:
        return "0.0 dB"
    return f"{v:+.1f} dB"


def format_balance(v: float) -> str:
    if abs(v) < 0.02:
        return "Center"
    pct = int(round(abs(v) * 100))
    return f"L {pct}%" if v < 0 else f"R {pct}%"


class ParamNumberControl(Gtk.Box):
    """
    Control numérico de precisión independiente del locale:
    - Permite escribir negativos (-5.2, -0.4), decimales con punto (0.42) o coma (0,42).
    - Actualiza el motor DSP en vivo sin bloquear teclas intermedias ('-', '0.', '-0.').
    - Incluye botones '-' y '+' sin interferencia con la rueda de scroll.
    """

    def __init__(
        self,
        min_v: float,
        max_v: float,
        step: float,
        digits: int,
        initial: float,
        on_value_changed,
        width_chars: int = 6,
        tooltip: str = "",
    ):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.add_css_class("eq-num-box")
        self._min_v = float(min_v)
        self._max_v = float(max_v)
        self._step = float(step)
        self._digits = int(digits)
        self._value = max(self._min_v, min(self._max_v, float(initial)))
        self._on_value_changed = on_value_changed
        self._updating = False

        if tooltip:
            self.set_tooltip_text(tooltip)

        dec_btn = Gtk.Button.new_from_icon_name("list-remove-symbolic")
        dec_btn.add_css_class("flat")
        dec_btn.add_css_class("eq-num-step-btn")
        dec_btn.set_can_focus(False)
        dec_btn.connect("clicked", lambda _b: self._step_by(-self._step))
        self.append(dec_btn)

        self._entry = Gtk.Entry()
        self._entry.add_css_class("eq-num-entry")
        self._entry.set_width_chars(width_chars)
        self._entry.set_max_width_chars(width_chars + 2)
        self._entry.set_alignment(0.5)
        self._entry.set_hexpand(True)
        self._entry.set_text(format_param_number(self._value, self._digits))
        self._entry.connect("changed", self._on_entry_changed)
        self._entry.connect("activate", self._on_commit_format)

        focus_ctrl = Gtk.EventControllerFocus.new()
        focus_ctrl.connect("leave", self._on_commit_format)
        self._entry.add_controller(focus_ctrl)
        self.append(self._entry)

        inc_btn = Gtk.Button.new_from_icon_name("list-add-symbolic")
        inc_btn.add_css_class("flat")
        inc_btn.add_css_class("eq-num-step-btn")
        inc_btn.set_can_focus(False)
        inc_btn.connect("clicked", lambda _b: self._step_by(self._step))
        self.append(inc_btn)

    def _on_entry_changed(self, entry: Gtk.Entry):
        if self._updating:
            return
        parsed = parse_numeric_input(entry.get_text())
        if parsed is None:
            return
        clamped = max(self._min_v, min(self._max_v, parsed))
        if abs(clamped - self._value) > 1e-6:
            self._value = clamped
            if self._on_value_changed:
                self._on_value_changed(self._value)

    def commit_format(self, *_args):
        if self._updating:
            return
        parsed = parse_numeric_input(self._entry.get_text())
        if parsed is not None:
            clamped = max(self._min_v, min(self._max_v, parsed))
            changed = abs(clamped - self._value) > 1e-6
            self._value = clamped
            if changed and self._on_value_changed:
                self._on_value_changed(self._value)
        self._updating = True
        self._entry.set_text(format_param_number(self._value, self._digits))
        self._updating = False

    _on_commit_format = commit_format

    def _step_by(self, delta: float):
        new_val = max(
            self._min_v,
            min(self._max_v, round(self._value + delta, max(2, self._digits))),
        )
        if abs(new_val - self._value) > 1e-6:
            self._value = new_val
            self._updating = True
            self._entry.set_text(format_param_number(self._value, self._digits))
            self._updating = False
            if self._on_value_changed:
                self._on_value_changed(self._value)

    def get_value(self) -> float:
        return self._value


_ParamNumberControl = ParamNumberControl


def build_tone_row(
    parent_box: Gtk.Box,
    title: str,
    subtitle_widget: Gtk.Label | None,
    min_v: float,
    max_v: float,
    step: float,
    initial: float,
    fmt_fn,
    on_change_cb,
    reset_val: float,
) -> tuple[Gtk.Scale, Gtk.Label]:
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
    row.set_valign(Gtk.Align.CENTER)

    lbl_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    lbl_col.set_size_request(230, -1)
    lbl_col.set_valign(Gtk.Align.CENTER)

    t_lbl = Gtk.Label(label=title)
    t_lbl.add_css_class("eq-row-title")
    t_lbl.set_xalign(0)
    lbl_col.append(t_lbl)

    if subtitle_widget is not None:
        subtitle_widget.add_css_class("eq-subtle-desc")
        subtitle_widget.set_xalign(0)
        subtitle_widget.set_wrap(True)
        lbl_col.append(subtitle_widget)

    row.append(lbl_col)

    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, min_v, max_v, step)
    scale.set_draw_value(False)
    scale.set_hexpand(True)
    scale.set_valign(Gtk.Align.CENTER)
    scale.set_value(initial)
    row.append(scale)

    val_lbl = Gtk.Label(label=fmt_fn(initial))
    val_lbl.add_css_class("eq-row-value")
    val_lbl.set_size_request(68, -1)
    val_lbl.set_xalign(1.0)
    row.append(val_lbl)

    scale.connect("value-changed", lambda sc: on_change_cb(sc, val_lbl))

    dbl = Gtk.GestureClick.new()
    dbl.set_button(0)
    dbl.connect(
        "pressed",
        lambda _g, n_press, _x, _y: scale.set_value(reset_val) if n_press == 2 else None,
    )
    scale.add_controller(dbl)

    parent_box.append(row)
    return scale, val_lbl


def build_dynamics_row(
    parent_box: Gtk.Box,
    title: str,
    subtitle: str,
    active: bool,
    on_toggle_cb,
) -> Gtk.CheckButton:
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    row.set_valign(Gtk.Align.START)

    chk = Gtk.CheckButton()
    chk.set_active(active)
    chk.set_valign(Gtk.Align.START)
    chk.set_margin_top(2)
    chk.connect("toggled", on_toggle_cb)
    row.append(chk)

    txt_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    txt_col.set_hexpand(True)

    t_lbl = Gtk.Label(label=title)
    t_lbl.add_css_class("eq-row-title")
    t_lbl.set_xalign(0)
    txt_col.append(t_lbl)

    s_lbl = Gtk.Label(label=subtitle)
    s_lbl.add_css_class("eq-subtle-desc")
    s_lbl.set_xalign(0)
    s_lbl.set_wrap(True)
    txt_col.append(s_lbl)

    row.append(txt_col)
    parent_box.append(row)
    return chk
