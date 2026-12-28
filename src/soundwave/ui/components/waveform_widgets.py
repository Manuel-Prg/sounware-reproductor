import gi
gi.require_version("cairo", "1.0")
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gdk
try:
    import cairo
    import gi.repository.cairo
except ImportError:
    cairo = None

from typing import Optional, Callable
import math

from soundwave.ui.components.utils import draw_rounded_rect

CAIRO_SUPPORTED = False
try:
    import cairo
    import gi.repository.cairo
    CAIRO_SUPPORTED = True
except (ImportError, ModuleNotFoundError):
    CAIRO_SUPPORTED = False

class WaveformDrawingArea(Gtk.DrawingArea):
    def __init__(self, seek_callback: Optional[Callable[[float], None]] = None):
        super().__init__()
        self._seek_callback = seek_callback
        self._waveform_data: list[float] = []
        self._progress: float = 0.0
        self._hover_progress: Optional[float] = None
        self._sensitive: bool = False
        
        # Default styling colors (Green Deck primary #1DB954)
        self._accent_color: tuple[float, float, float] = (0.114, 0.725, 0.329)
        self._dim_color: tuple[float, float, float, float] = (0.72, 0.74, 0.78, 0.24)
        self._hover_color: tuple[float, float, float, float] = (0.114, 0.725, 0.329, 0.52)
        
        self.set_draw_func(self._draw_callback, None)
        self._setup_events()
        self.set_cursor_from_name("pointer")
        self.set_content_height(24)
        self.set_content_width(300)

    # pyrefly: ignore [bad-override]
    def set_cursor_from_name(self, cursor_name: str):
        try:
            display = Gdk.Display.get_default()
            cursor = Gdk.Cursor.new_from_name(cursor_name, None)
            self.set_cursor(cursor)
        except Exception:
            pass

    def _setup_events(self):
        motion = Gtk.EventControllerMotion.new()
        motion.connect("motion", self._on_motion)
        motion.connect("leave", self._on_leave)
        self.add_controller(motion)
        
        click = Gtk.GestureClick.new()
        click.connect("pressed", self._on_clicked)
        self.add_controller(click)
        
        drag = Gtk.GestureDrag.new()
        drag.connect("drag-update", self._on_drag_update)
        drag.connect("drag-end", self._on_drag_end)
        self.add_controller(drag)

    def set_sensitive(self, sensitive: bool):
        self._sensitive = sensitive
        self.queue_draw()

    def get_sensitive(self) -> bool:
        return self._sensitive

    def set_waveform(self, data: list[float]):
        self._waveform_data = data
        self.queue_draw()

    def set_progress(self, progress: float):
        clamped = max(0.0, min(1.0, progress))
        if abs(clamped - self._progress) < 0.0004:
            return
        self._progress = clamped
        if self.get_mapped():
            self.queue_draw()

    def set_accent_color(self, r: float, g: float, b: float):
        self._accent_color = (r, g, b)
        self._hover_color = (r, g, b, 0.55)
        self.queue_draw()

    def reset_colors(self):
        self._accent_color = (0.114, 0.725, 0.329)
        self._hover_color = (0.114, 0.725, 0.329, 0.52)
        self.queue_draw()

    def _on_motion(self, controller, x, y):
        if not self._sensitive:
            return
        width = self.get_width()
        if width > 0:
            self._hover_progress = max(0.0, min(1.0, x / width))
            self.queue_draw()

    def _on_leave(self, controller):
        self._hover_progress = None
        self.queue_draw()

    def _on_clicked(self, gesture, n_press, x, y):
        if not self._sensitive:
            return
        width = self.get_width()
        if width > 0:
            progress = max(0.0, min(1.0, x / width))
            self._progress = progress
            if self._seek_callback:
                self._seek_callback(progress)
            self.queue_draw()

    def _on_drag_update(self, gesture, offset_x, offset_y):
        if not self._sensitive:
            return
        success, start_x, start_y = gesture.get_start_point()
        if success:
            width = self.get_width()
            if width > 0:
                x = start_x + offset_x
                progress = max(0.0, min(1.0, x / width))
                self._hover_progress = progress
                self.queue_draw()

    def _on_drag_end(self, gesture, offset_x, offset_y):
        if not self._sensitive:
            return
        success, start_x, start_y = gesture.get_start_point()
        if success:
            width = self.get_width()
            if width > 0:
                x = start_x + offset_x
                progress = max(0.0, min(1.0, x / width))
                self._progress = progress
                if self._seek_callback:
                    self._seek_callback(progress)
        self._hover_progress = None
        self.queue_draw()

    def _draw_callback(self, area, cr, width, height, user_data):
        if not area.get_mapped() or width < 4 or height < 4:
            return

        w = float(width)
        h = float(height)
        cr.rectangle(0.0, 0.0, w, h)
        cr.clip()

        if not self._sensitive:
            cr.set_source_rgba(0.6, 0.6, 0.65, 0.18)
            draw_rounded_rect(cr, 0.0, max(0.0, h / 2.0 - 1.5), w, 3.0, 1.5)
            cr.fill()
            return

        waveform = self._waveform_data
        if not waveform:
            waveform = [
                0.25 + 0.15 * math.sin(i * 0.1) + 0.1 * math.cos(i * 0.25)
                for i in range(150)
            ]

        spacing = 1.6
        # Keep capsule bars cleanly spaced (~2.4px min bar width)
        max_possible_bars = int((width + spacing) / (2.4 + spacing))
        if max_possible_bars < 1:
            max_possible_bars = 1

        num_bars = len(waveform)
        if num_bars > max_possible_bars:
            num_bars = max_possible_bars
            step = len(waveform) / num_bars
            waveform = [waveform[int(i * step)] for i in range(num_bars)]

        bar_width = (width - (num_bars - 1) * spacing) / num_bars
        if bar_width < 1.2:
            bar_width = 1.2
            
        max_h = height * 0.84
        
        for i in range(num_bars):
            val = waveform[i]
            if not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0.0:
                val = 0.0
            bar_h = max(3.5, val * max_h)

            x = i * (bar_width + spacing)
            if x + bar_width > w:
                break
            y = max(0.0, (h - bar_h) / 2.0)

            if not math.isfinite(x) or not math.isfinite(y) or not math.isfinite(bar_width) or not math.isfinite(bar_h) or bar_width <= 0.0 or bar_h <= 0.0:
                continue
            
            bar_progress = (i + 0.5) / num_bars
            
            if bar_progress <= self._progress:
                r, g, b = self._accent_color
                cr.set_source_rgb(r, g, b)
            elif self._hover_progress is not None and bar_progress <= self._hover_progress:
                r, g, b, a = self._hover_color
                cr.set_source_rgba(r, g, b, a)
            else:
                r, g, b, a = self._dim_color
                cr.set_source_rgba(r, g, b, a)
                
            if bar_width < 2.0 or bar_h < 3.0:
                cr.rectangle(x, y, bar_width, bar_h)
            else:
                draw_rounded_rect(cr, x, y, bar_width, bar_h, bar_width / 2.0)
            cr.fill()

        # Playhead indicator capsule
        if 0.0 < self._progress < 1.0:
            px = max(1.5, min(w - 1.5, self._progress * w))
            r, g, b = self._accent_color
            cr.set_source_rgba(min(1.0, r + 0.25), min(1.0, g + 0.25), min(1.0, b + 0.25), 0.95)
            draw_rounded_rect(cr, px - 1.3, 1.0, 2.6, max(4.0, h - 2.0), 1.3)
            cr.fill()


class WaveformProgressBar(Gtk.Box):
    def __init__(self, seek_callback: Optional[Callable[[float], None]] = None):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self._seek_callback = seek_callback
        self._sensitive = False

        if CAIRO_SUPPORTED:
            self._drawing_area = WaveformDrawingArea(seek_callback=self._on_internal_seek)
            self._drawing_area.set_hexpand(True)
            self._drawing_area.set_valign(Gtk.Align.CENTER)
            self.append(self._drawing_area)
            self._scale = None
        else:
            # pyrefly: ignore [bad-assignment]
            self._drawing_area = None
            self._scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.0, 1.0, 0.001)
            self._scale.set_draw_value(False)
            self._scale.set_hexpand(True)
            self._scale.set_valign(Gtk.Align.CENTER)
            self._scale.connect("change-value", self._on_scale_change_value)
            self.append(self._scale)

    def _on_internal_seek(self, progress: float):
        if self._seek_callback:
            self._seek_callback(progress)

    def _on_scale_change_value(self, scale, scroll, value):
        if self._seek_callback:
            self._seek_callback(value)
        return False

    def set_sensitive(self, sensitive: bool):
        self._sensitive = sensitive
        if self._drawing_area is not None:
            self._drawing_area.set_sensitive(sensitive)
        if self._scale is not None:
            self._scale.set_sensitive(sensitive)

    def get_sensitive(self) -> bool:
        return self._sensitive

    def set_waveform(self, data: list[float]):
        if self._drawing_area is not None:
            self._drawing_area.set_waveform(data)

    def set_progress(self, progress: float):
        if self._drawing_area is not None:
            self._drawing_area.set_progress(progress)
        if self._scale is not None:
            self._scale.set_value(progress)

    def set_accent_color(self, r: float, g: float, b: float):
        if self._drawing_area is not None:
            self._drawing_area.set_accent_color(r, g, b)

    def reset_colors(self):
        if self._drawing_area is not None:
            self._drawing_area.reset_colors()


