import math
from typing import Any, Optional

from soundwave.player.equalizer import BANDS_BY_MODE, clamp_gain, _interpolate_gains


def cairo_create_gradient(cr, top_y: float, bottom_y: float, r: float, g: float, b: float):
    import cairo
    if bottom_y <= top_y + 1.0:
        bottom_y = top_y + 10.0
    pat = cairo.LinearGradient(0, top_y, 0, bottom_y)
    pat.add_color_stop_rgba(0.0, r, g, b, 0.30)
    pat.add_color_stop_rgba(0.65, r, g, b, 0.08)
    pat.add_color_stop_rgba(1.0, r, g, b, 0.01)
    return pat


def draw_response_curve(
    area,
    cr,
    width: int,
    height: int,
    band_mode: int,
    bands: list[float],
    preamp: float,
    enabled: bool,
    dsp_snapshot: Optional[dict[str, Any]] = None,
    accent_rgb: tuple[float, float, float] = (0.114, 0.725, 0.329),
):
    if width < 80 or height < 60:
        return

    margin_left = 34.0
    margin_right = 18.0
    margin_top = 16.0
    margin_bottom = 24.0

    usable_w = max(10.0, float(width) - margin_left - margin_right)
    usable_h = max(10.0, float(height) - margin_top - margin_bottom)

    min_f, max_f = 20.0, 20000.0
    log_min_f, log_max_f = math.log10(min_f), math.log10(max_f)
    vis_min_db, vis_max_db = -18.0, 18.0

    def freq_to_x(f: float) -> float:
        f_clamped = max(min_f, min(max_f, float(f)))
        return margin_left + (math.log10(f_clamped) - log_min_f) / (log_max_f - log_min_f) * usable_w

    def gain_to_y(g: float) -> float:
        g_clamped = max(vis_min_db, min(vis_max_db, float(g)))
        return margin_top + (1.0 - (g_clamped - vis_min_db) / (vis_max_db - vis_min_db)) * usable_h

    # ── Grid horizontal (+12, 0, -12 dB) ──
    cr.set_line_width(1.0)
    for db in (12.0, 0.0, -12.0):
        y = gain_to_y(db)
        if db == 0.0:
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.22)
        else:
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.08)
        cr.move_to(margin_left, y)
        cr.line_to(float(width) - margin_right, y)
        cr.stroke()

        cr.set_source_rgba(0.75, 0.77, 0.80, 0.65)
        cr.set_font_size(9.5)
        lbl = "+12" if db > 0 else ("0" if db == 0 else "-12")
        cr.move_to(6.0, y + 3.5)
        cr.show_text(lbl)

    # ── Grid vertical logarítmico (100, 1k, 10k) ──
    for f_val, f_lbl in ((100.0, "100"), (1000.0, "1k"), (10000.0, "10k")):
        x = freq_to_x(f_val)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.08)
        cr.move_to(x, margin_top)
        cr.line_to(x, float(height) - margin_bottom)
        cr.stroke()

        cr.set_source_rgba(0.75, 0.77, 0.80, 0.65)
        cr.set_font_size(9.5)
        cr.move_to(max(0.0, x - 9.0), float(height) - 7.0)
        cr.show_text(f_lbl)

    # ── Curva acústica biquad real (desde Rust DSP snapshot) o fallback ──
    if dsp_snapshot and dsp_snapshot.get("curve_points"):
        raw_curve = dsp_snapshot["curve_points"]
        raw_nodes = dsp_snapshot.get("node_points", [])
    else:
        src_freqs = [f for _, f in BANDS_BY_MODE.get(band_mode, BANDS_BY_MODE[10])]
        sample_n = 140
        sample_freqs = [20.0 * ((20000.0 / 20.0) ** (k / sample_n)) for k in range(sample_n + 1)]
        sample_gains = _interpolate_gains(src_freqs, bands, sample_freqs)
        offset = preamp if enabled else 0.0
        raw_curve = [(sf, (sg + offset) if enabled else 0.0) for sf, sg in zip(sample_freqs, sample_gains)]
        raw_nodes = [
            (f, (bands[i] + offset) if (enabled and i < len(bands)) else 0.0)
            for i, (_, f) in enumerate(BANDS_BY_MODE.get(band_mode, BANDS_BY_MODE[10]))
        ]

    points = [(freq_to_x(f), gain_to_y(g)) for f, g in raw_curve]
    if not points:
        return

    ar, ag, ab = accent_rgb if enabled else (0.55, 0.57, 0.60)
    zero_y = gain_to_y(0.0)

    # Área sombreada suave hacia la línea de 0 dB
    cr.move_to(points[0][0], zero_y)
    for x, y in points:
        cr.line_to(x, y)
    cr.line_to(points[-1][0], zero_y)
    cr.close_path()
    pat = cairo_create_gradient(cr, margin_top, float(height) - margin_bottom, ar, ag, ab)
    cr.set_source(pat)
    cr.fill()

    # Trazo principal de la curva
    cr.set_source_rgba(ar if enabled else 0.65, ag if enabled else 0.67, ab if enabled else 0.70, 0.95)
    cr.set_line_width(2.2)
    cr.move_to(points[0][0], points[0][1])
    for x, y in points[1:]:
        cr.line_to(x, y)
    cr.stroke()

    # Nodos de las bandas activas
    node_radius = 3.2 if len(raw_nodes) > 16 else 4.2
    for f, g in raw_nodes:
        nx = freq_to_x(f)
        ny = gain_to_y(g)
        cr.set_source_rgba(ar if enabled else 0.60, ag if enabled else 0.62, ab if enabled else 0.65, 0.95)
        cr.arc(nx, ny, node_radius, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.92 if enabled else 0.55)
        cr.arc(nx, ny, max(1.4, node_radius * 0.48), 0, 2 * math.pi)
        cr.fill()
