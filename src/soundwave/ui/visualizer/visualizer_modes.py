import math
try:
    import cairo
except ImportError:
    cairo = None

from soundwave.ui.components.utils import draw_rounded_rect


def render_visualizer_modes(cr, width: float, height: float, mode: int, current_values: list[float], accent_color: tuple[float, float, float], fg_color: tuple[float, float, float], art_container, drawing_area):
    num_bars = len(current_values)
    if num_bars == 0:
        return

    ar, ag, ab = accent_color
    fr, fg, fb = fg_color

    if mode == 3:
        # Mode 3: Radial / Circular spectrum surrounding the album art in the center
        cx = width / 2.0
        cy = height / 2.0 - 90.0
        if art_container and art_container.get_realized():
            try:
                from gi.repository import Graphene
                p = Graphene.Point.alloc()
                p.init(0.0, 0.0)
                success, p_out = art_container.compute_point(drawing_area, p)
                if success:
                    cx = p_out.x + 150.0
                    cy = p_out.y + 150.0
            except Exception:
                pass
        r_base = 185.0
        
        pat = cairo.LinearGradient(0, 0, width, height)
        pat.add_color_stop_rgb(0.0, ar, ag, ab)
        pat.add_color_stop_rgb(0.5, fr, fg, fb)
        pat.add_color_stop_rgb(1.0, ar, ag, ab)
        cr.set_source(pat)
        
        bar_width = (2.0 * math.pi * r_base) / num_bars * 0.6
        if bar_width < 2.0:
            bar_width = 2.0
        cr.set_line_width(bar_width)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        
        max_h = 70.0
        
        for i in range(num_bars):
            val = current_values[i]
            if not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0.0:
                val = 0.0
            h = val * max_h
            if h < 2.0:
                h = 2.0
            theta = i * (2.0 * math.pi / num_bars) - (math.pi / 2.0)
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)
            
            x1 = cx + r_base * cos_t
            y1 = cy + r_base * sin_t
            x2 = cx + (r_base + h) * cos_t
            y2 = cy + (r_base + h) * sin_t
            
            if not (math.isfinite(x1) and math.isfinite(y1) and math.isfinite(x2) and math.isfinite(y2)):
                continue

            cr.move_to(x1, y1)
            cr.line_to(x2, y2)
            cr.stroke()
        return

    # Modes 0, 1, 2: Horizontal layouts
    spacing = 4
    max_possible_bars = int((width - spacing) / (1.0 + spacing))
    if max_possible_bars < 1:
        max_possible_bars = 1

    values = current_values
    if len(values) > max_possible_bars:
        step = len(values) / max_possible_bars
        values = [values[int(i * step)] for i in range(max_possible_bars)]
        num_bars = max_possible_bars

    bar_width = (width - spacing * (num_bars + 1)) / num_bars
    if bar_width < 1.0:
        bar_width = 1.0

    pat = cairo.LinearGradient(0, 0, width, 0)
    pat.add_color_stop_rgb(0.0, ar, ag, ab)
    pat.add_color_stop_rgb(0.5, fr, fg, fb)
    pat.add_color_stop_rgb(1.0, ar, ag, ab)
    cr.set_source(pat)

    max_h = min(height * 0.20, 100.0)
    baseline = height - 16

    if mode == 1:
        # Mode 1: Continuous Wave
        cr.new_path()
        cr.move_to(0, baseline)
        for i in range(num_bars):
            val = values[i]
            if not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0.0:
                val = 0.0
            bar_h = val * max_h
            x = spacing + i * (bar_width + spacing) + bar_width / 2.0
            y = baseline - bar_h
            if math.isfinite(x) and math.isfinite(y):
                cr.line_to(x, y)
        cr.line_to(width, baseline)
        cr.close_path()
        
        fill_pat = cairo.LinearGradient(0, baseline - max_h, 0, baseline)
        fill_pat.add_color_stop_rgba(0.0, ar, ag, ab, 0.55)
        fill_pat.add_color_stop_rgba(1.0, ar, ag, ab, 0.0)
        cr.set_source(fill_pat)
        cr.fill_preserve()
        
        cr.set_source(pat)
        cr.set_line_width(3.0)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke()

    elif mode == 2:
        # Mode 2: Digital LED Blocks
        block_h = 4.0
        block_spacing = 2.0
        for i in range(num_bars):
            val = values[i]
            if not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0.0:
                val = 0.0
            bar_h = val * max_h
            num_blocks = int(bar_h / (block_h + block_spacing))
            if num_blocks < 1:
                num_blocks = 1
            x = spacing + i * (bar_width + spacing)
            for b in range(num_blocks):
                y = baseline - b * (block_h + block_spacing) - block_h
                if not math.isfinite(x) or not math.isfinite(y) or not math.isfinite(bar_width) or bar_width <= 0.0:
                    continue
                if bar_width < 4.0:
                    cr.rectangle(x, y, bar_width, block_h)
                else:
                    draw_rounded_rect(cr, x, y, bar_width, block_h, 1.0)
                cr.fill()
    else:
        # Mode 0: Rounded Vertical Bars
        for i in range(num_bars):
            val = values[i]
            if not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0.0:
                val = 0.0
            bar_h = val * max_h
            if bar_h < 2.0:
                bar_h = 2.0
            x = spacing + i * (bar_width + spacing)
            y = baseline - bar_h
            if not math.isfinite(x) or not math.isfinite(y) or not math.isfinite(bar_width) or not math.isfinite(bar_h) or bar_width <= 0.0 or bar_h <= 0.0:
                continue
            if bar_width < 4.0:
                cr.rectangle(x, y, bar_width, bar_h)
            else:
                draw_rounded_rect(cr, x, y, bar_width, bar_h, min(bar_width / 2.0, 4.0))
            cr.fill()
