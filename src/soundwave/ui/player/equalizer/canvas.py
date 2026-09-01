import math
from soundwave.player.equalizer import (
    BANDS_BY_MODE, GAIN_MIN, GAIN_MAX, clamp_gain, _interpolate_gains,
)


def cairo_create_gradient(cr, top_y, bottom_y, r, g, b):
    import cairo
    if bottom_y <= top_y + 1.0:
        bottom_y = top_y + 10.0
    pat = cairo.LinearGradient(0, top_y, 0, bottom_y)
    pat.add_color_stop_rgba(0.0, r, g, b, 0.35)
    pat.add_color_stop_rgba(0.7, r, g, b, 0.10)
    pat.add_color_stop_rgba(1.0, r, g, b, 0.02)
    return pat


def draw_response_curve(area, cr, width, height, band_mode: int, bands: list[float], preamp: float, enabled: bool):
    if width < 80 or height < 50:
        return

    margin_left = 36.0
    margin_right = 16.0
    margin_top = 16.0
    margin_bottom = 22.0

    usable_w = max(10.0, float(width) - margin_left - margin_right)
    usable_h = max(10.0, float(height) - margin_top - margin_bottom)

    min_f, max_f = 20.0, 20000.0
    log_min_f, log_max_f = math.log10(min_f), math.log10(max_f)

    def freq_to_x(f: float) -> float:
        f_clamped = max(min_f, min(max_f, f))
        return margin_left + (math.log10(f_clamped) - log_min_f) / (log_max_f - log_min_f) * usable_w

    def gain_to_y(g: float) -> float:
        g_clamped = clamp_gain(g)
        return margin_top + (1.0 - (g_clamped - GAIN_MIN) / (GAIN_MAX - GAIN_MIN)) * usable_h

    # Background grid
    cr.set_line_width(1.0)

    # Gain horizontal grid lines (-24, -12, 0, +12 dB)
    db_steps = [-24.0, -12.0, 0.0, 12.0]
    for db in db_steps:
        y = gain_to_y(db)
        if db == 0.0:
            cr.set_source_rgba(0.5, 0.5, 0.5, 0.35)
            cr.set_dash([4.0, 4.0])
        else:
            cr.set_source_rgba(0.5, 0.5, 0.5, 0.12)
            cr.set_dash([])
        cr.move_to(margin_left, y)
        cr.line_to(float(width) - margin_right, y)
        cr.stroke()

        # DB label text
        cr.set_source_rgba(0.7, 0.7, 0.7, 0.7)
        cr.set_font_size(9.0)
        text = f"{db:+.0f}dB"
        cr.move_to(4.0, y + 3.0)
        cr.show_text(text)

    cr.set_dash([])

    # Frequency vertical grid lines
    freq_grid = [(20, "20Hz"), (100, "100Hz"), (1000, "1kHz"), (10000, "10kHz"), (20000, "20kHz")]
    for f_val, f_lbl in freq_grid:
        x = freq_to_x(float(f_val))
        cr.set_source_rgba(0.5, 0.5, 0.5, 0.12)
        cr.move_to(x, margin_top)
        cr.line_to(x, float(height) - margin_bottom)
        cr.stroke()

        cr.set_source_rgba(0.7, 0.7, 0.7, 0.7)
        cr.set_font_size(9.0)
        cr.move_to(max(0.0, x - 12.0), float(height) - 6.0)
        cr.show_text(f_lbl)

    # ── Compute smooth curve using 100 log-sampled points ──
    src_freqs = [f for _, f in BANDS_BY_MODE.get(band_mode, BANDS_BY_MODE[10])]
    sample_n = 100
    sample_freqs = [20.0 * ((20000.0 / 20.0) ** (k / sample_n)) for k in range(sample_n + 1)]
    sample_gains = _interpolate_gains(src_freqs, bands, sample_freqs)

    # Add preamp offset to curve visualization if eq enabled
    preamp_offset = preamp if enabled else 0.0
    points = [(freq_to_x(sf), gain_to_y(sg + preamp_offset)) for sf, sg in zip(sample_freqs, sample_gains)]

    if not points:
        return

    # ── Filled gradient area under curve ──
    cr.move_to(freq_to_x(min_f), gain_to_y(GAIN_MIN))
    for x, y in points:
        cr.line_to(x, y)
    cr.line_to(freq_to_x(max_f), gain_to_y(GAIN_MIN))
    cr.close_path()

    accent_r, accent_g, accent_b = 0.2, 0.8, 0.5
    pat = cairo_create_gradient(cr, margin_top, float(height) - margin_bottom, accent_r, accent_g, accent_b)
    cr.set_source(pat)
    cr.fill()

    # ── Draw response curve stroke line ──
    cr.set_source_rgba(accent_r, accent_g, accent_b, 0.95)
    cr.set_line_width(2.5)
    cr.move_to(points[0][0], points[0][1])
    for x, y in points[1:]:
        cr.line_to(x, y)
    cr.stroke()

    # ── Draw band node points ──
    band_tuples = BANDS_BY_MODE.get(band_mode, BANDS_BY_MODE[10])
    for i, (freq_name, freq_val) in enumerate(band_tuples):
        if i < len(bands):
            nx = freq_to_x(freq_val)
            ny = gain_to_y(bands[i] + preamp_offset)
            
            # Outer circle
            cr.set_source_rgba(accent_r, accent_g, accent_b, 0.95)
            cr.arc(nx, ny, 4.5, 0, 2 * math.pi)
            cr.fill()
            
            # Inner dot
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.9)
            cr.arc(nx, ny, 2.0, 0, 2 * math.pi)
            cr.fill()
