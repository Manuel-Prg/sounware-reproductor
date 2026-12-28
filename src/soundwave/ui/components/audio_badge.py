"""Detector de formato/calidad de audio e insignia vectorial Cairo (Lossless, Hi-Res, Dolby Atmos, MP3, etc.)."""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import threading
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk

try:
    gi.require_version("cairo", "1.0")
    import cairo

    _CAIRO_OK = True
except (ValueError, ImportError):
    cairo = None
    _CAIRO_OK = False


@dataclass(frozen=True)
class AudioFormatInfo:
    kind: str  # "dolby_atmos" | "surround" | "hires" | "lossless" | "lossy"
    short_label: str  # ej. "Lossless", "Hi-Res Lossless", "Dolby Atmos", "MP3"
    full_label: str  # ej. "FLAC Lossless · 24-bit · 44.1 kHz · 1535 kbps"
    tooltip: str


_LOSSLESS_EXTS = {"flac", "wav", "alac", "aiff", "aif", "ape", "wv", "dsf", "dff"}


def detect_audio_format(
    filepath: str,
    duration: float = 0.0,
    file_size: int = 0,
) -> Optional[AudioFormatInfo]:
    """Analiza el contenedor y stream de audio para determinar códec, calidad e icono."""
    if not filepath:
        return None
    path = Path(filepath)
    if not path.exists():
        return None

    ext = path.suffix.lower().lstrip(".")
    codec = ext.upper() or "AUDIO"
    sample_rate = 0
    bits = 0
    bitrate = 0
    channels = 2
    is_atmos = False
    is_lossless = ext in _LOSSLESS_EXTS

    try:
        from mutagen import File as MutagenFile

        mfile = MutagenFile(filepath)
        if mfile is not None and getattr(mfile, "info", None) is not None:
            info = mfile.info
            sample_rate = int(getattr(info, "sample_rate", 0) or 0)
            bits = int(getattr(info, "bits_per_sample", 0) or 0)
            bitrate = int(getattr(info, "bitrate", 0) or 0)
            channels = int(getattr(info, "channels", 2) or 2)

            codec_hint = str(getattr(info, "codec", "") or "").lower()
            mime_list = [str(m).lower() for m in (getattr(mfile, "mime", None) or [])]
            joined_meta = " ".join([codec_hint, *mime_list])

            if "alac" in joined_meta:
                codec = "ALAC"
                is_lossless = True
            elif ext in ("m4a", "mp4") and not is_lossless:
                codec = "AAC"
            elif "opus" in joined_meta or ext == "opus":
                codec = "Opus"
            elif "vorbis" in joined_meta or ext == "ogg":
                codec = "Ogg"
            elif "flac" in joined_meta or ext == "flac":
                codec = "FLAC"
                is_lossless = True

            if any(tok in joined_meta for tok in ("ec-3", "eac3", "ac-4", "ac4", "atmos")):
                is_atmos = True
            elif mfile.tags:
                raw_tags = " ".join(str(k).lower() for k in mfile.tags.keys())
                if "atmos" in raw_tags or "dolby" in raw_tags:
                    is_atmos = True
    except Exception:
        pass

    if "atmos" in path.stem.lower():
        is_atmos = True

    if bitrate <= 0 and duration > 0 and file_size > 0:
        bitrate = int((file_size * 8) / duration)

    kbps_str = f"{int(round(bitrate / 1000.0))} kbps" if bitrate > 0 else ""
    sr_str = ""
    if sample_rate > 0:
        khz = sample_rate / 1000.0
        sr_str = f"{int(khz)} kHz" if khz.is_integer() else f"{khz:.1f} kHz"
    bits_str = f"{bits}-bit" if bits > 0 else ""

    if is_atmos:
        kind = "dolby_atmos"
        short_label = "Dolby Atmos"
        lead = "Dolby Atmos"
    elif channels >= 6:
        kind = "surround"
        ch_lbl = "7.1" if channels >= 8 else "5.1"
        short_label = f"Surround {ch_lbl}"
        lead = f"{codec} Surround {ch_lbl}"
    elif is_lossless and (sample_rate > 48000 or ext in ("dsf", "dff")):
        kind = "hires"
        short_label = f"Hi-Res · {codec}"
        lead = f"Hi-Res Lossless ({codec})"
    elif is_lossless:
        kind = "lossless"
        short_label = f"Lossless · {codec}"
        lead = f"{codec} Lossless"
    else:
        kind = "lossy"
        short_label = f"{codec} · {kbps_str}" if kbps_str else codec
        lead = codec

    spec_parts = [p for p in (lead, bits_str, sr_str, kbps_str) if p]
    full_label = "  ·  ".join(spec_parts)
    return AudioFormatInfo(
        kind=kind,
        short_label=short_label,
        full_label=full_label,
        tooltip=full_label,
    )


def draw_audio_format_glyph(
    cr,
    width: float,
    height: float,
    kind: str,
    rgba: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 0.82),
) -> None:
    """Renderiza el glifo vectorial Cairo (Lossless, Hi-Res, Dolby Atmos, Surround o Códec)."""
    if width < 4.0 or height < 4.0 or cairo is None:
        return
    w = float(width)
    h = float(height)
    cr.save()
    cr.rectangle(0.0, 0.0, w, h)
    cr.clip()

    r, g, b, a = rgba
    cr.set_source_rgba(r, g, b, a)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)

    if kind in ("lossless", "hires"):
        cy = h / 2.0
        amp = h * 0.34
        cr.set_line_width(1.35)
        phases = (0.0, 0.95, 1.90)
        alphas = (a, a * 0.78, a * 0.56)
        steps = 22
        pad_x = 1.5
        usable_w = max(4.0, w - 2.0 * pad_x - (3.0 if kind == "hires" else 0.0))
        for phase, alpha in zip(phases, alphas):
            cr.set_source_rgba(r, g, b, alpha)
            for idx in range(steps + 1):
                t = idx / steps
                px = pad_x + t * usable_w
                envelope = math.sin(math.pi * t)
                py = cy - math.sin(t * 2.0 * math.pi + phase) * amp * (0.45 + 0.55 * envelope)
                if idx == 0:
                    cr.move_to(px, py)
                else:
                    cr.line_to(px, py)
            cr.stroke()
        if kind == "hires":
            cr.set_source_rgba(r, g, b, min(1.0, a + 0.15))
            cr.arc(w - 2.2, 3.0, 1.4, 0.0, 2.0 * math.pi)
            cr.fill()
        cr.restore()
        return

    if kind == "dolby_atmos":
        pad_x, pad_y = 1.5, 1.5
        box_h = max(4.0, h - 2.0 * pad_y)
        half_w = (w - 2.0 * pad_x - 2.2) / 2.0
        rad = min(half_w * 0.85, box_h / 2.0)

        cr.new_sub_path()
        cr.move_to(pad_x, pad_y)
        cr.line_to(pad_x + half_w - rad, pad_y)
        cr.arc(pad_x + half_w - rad, h / 2.0, box_h / 2.0, -math.pi / 2.0, math.pi / 2.0)
        cr.line_to(pad_x, pad_y + box_h)
        cr.close_path()
        cr.fill()

        rx = w - pad_x
        cr.new_sub_path()
        cr.move_to(rx, pad_y)
        cr.line_to(rx - half_w + rad, pad_y)
        cr.arc_negative(rx - half_w + rad, h / 2.0, box_h / 2.0, -math.pi / 2.0, math.pi / 2.0)
        cr.line_to(rx, pad_y + box_h)
        cr.close_path()
        cr.fill()
        cr.restore()
        return

    if kind == "surround":
        cx, cy = w / 2.0, h / 2.0
        cr.arc(cx, cy, 1.7, 0.0, 2.0 * math.pi)
        cr.fill()
        cr.set_line_width(1.3)
        for rad in (4.2, 6.8):
            cr.arc(cx, cy, rad, -0.75, 0.75)
            cr.stroke()
            cr.arc(cx, cy, rad, math.pi - 0.75, math.pi + 0.75)
            cr.stroke()
        cr.restore()
        return

    bars = (0.42, 0.88, 0.62, 0.95, 0.50)
    cr.set_line_width(1.8)
    spacing = (w - 4.0) / max(1, len(bars) - 1)
    for i, bh in enumerate(bars):
        bx = 2.0 + i * spacing
        span = max(2.0, bh * (h - 3.0))
        cr.move_to(bx, (h - span) / 2.0)
        cr.line_to(bx, (h + span) / 2.0)
        cr.stroke()
    cr.restore()


class AudioFormatIcon(Gtk.DrawingArea):
    """Widget contenedor del glifo vectorial de formato de audio."""

    def __init__(self, size: tuple[int, int] = (20, 13)):
        super().__init__()
        self._kind = "lossless"
        self._rgba = (1.0, 1.0, 1.0, 0.82)
        self.set_content_width(size[0])
        self.set_content_height(size[1])
        self.set_valign(Gtk.Align.CENTER)
        if _CAIRO_OK:
            self.set_draw_func(self._on_draw, None)

    def set_kind(self, kind: str) -> None:
        if kind != self._kind:
            self._kind = kind
            if self.get_mapped():
                self.queue_draw()

    def set_rgba(self, r: float, g: float, b: float, a: float = 0.82) -> None:
        self._rgba = (r, g, b, a)
        if self.get_mapped():
            self.queue_draw()

    def _on_draw(self, area, cr, width: int, height: int, _data) -> None:
        if not area.get_mapped():
            return
        draw_audio_format_glyph(cr, float(width), float(height), self._kind, self._rgba)


class AudioFormatBadge(Gtk.Box):
    """Insignia reutilizable de formato de audio con icono vectorial + etiqueta."""

    def __init__(self, compact: bool = True):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=5 if compact else 7)
        self._compact = compact
        self._current_filepath: str = ""
        self.add_css_class("audio-quality-inline" if compact else "visualizer-audio-info")
        self.set_valign(Gtk.Align.CENTER)
        self.set_halign(Gtk.Align.CENTER)
        self.set_visible(False)

        self._icon = AudioFormatIcon(size=(18, 12) if compact else (21, 14))
        if not compact:
            self._icon.set_rgba(1.0, 1.0, 1.0, 0.90)
        self.append(self._icon)

        self._label = Gtk.Label(label="")
        self._label.add_css_class("audio-quality-label")
        self.append(self._label)

    def clear(self) -> None:
        self._current_filepath = ""
        self.set_visible(False)

    def update_from_song(self, song, on_ready: Optional[Callable[[AudioFormatInfo], None]] = None) -> None:
        if song is None or not getattr(song, "filepath", ""):
            self.clear()
            return

        filepath = str(song.filepath)
        self._current_filepath = filepath
        duration = float(getattr(song, "duration", 0.0) or 0.0)
        file_size = int(getattr(song, "file_size", 0) or 0)

        def worker():
            info = detect_audio_format(filepath, duration=duration, file_size=file_size)
            GLib.idle_add(self._apply_info, filepath, info, on_ready)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_info(
        self,
        expected_path: str,
        info: Optional[AudioFormatInfo],
        on_ready: Optional[Callable[[AudioFormatInfo], None]],
    ) -> bool:
        if expected_path != self._current_filepath or info is None:
            if expected_path == self._current_filepath:
                self.set_visible(False)
            return False

        self._icon.set_kind(info.kind)
        self._label.set_text(info.short_label if self._compact else info.full_label)
        self.set_tooltip_text(info.tooltip)
        self.set_visible(True)
        if on_ready is not None:
            on_ready(info)
        return False
