"""Pruebas unitarias del detector/icono de formato de audio, letras editoriales y estilos del visualizador."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
import wave

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from soundwave.ui.components.audio_badge import (
    detect_audio_format,
    draw_audio_format_glyph,
)
from soundwave.ui.visualizer.visualizer_styles import VISUALIZER_CSS
from soundwave.ui.window.window_styles.accent_colors import build_app_css


def _write_test_wav(path: Path, sample_rate: int = 44100, sampwidth: int = 2, channels: int = 2):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00" * (sample_rate * sampwidth * channels // 10))


class TestAudioBadgeAndImmersiveUX(unittest.TestCase):
    def test_detect_lossless_hires_surround_atmos_and_mp3(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)

            cd_wav = base / "track_cd.wav"
            _write_test_wav(cd_wav, sample_rate=44100, sampwidth=2, channels=2)
            info_cd = detect_audio_format(str(cd_wav))
            self.assertIsNotNone(info_cd)
            self.assertEqual(info_cd.kind, "lossless")
            self.assertIn("Lossless", info_cd.short_label)

            hires_wav = base / "track_hires.wav"
            _write_test_wav(hires_wav, sample_rate=96000, sampwidth=3, channels=2)
            info_hr = detect_audio_format(str(hires_wav))
            self.assertIsNotNone(info_hr)
            self.assertEqual(info_hr.kind, "hires")
            self.assertIn("Hi-Res", info_hr.short_label)

            sur_wav = base / "track_51.wav"
            _write_test_wav(sur_wav, sample_rate=48000, sampwidth=2, channels=6)
            info_sur = detect_audio_format(str(sur_wav))
            self.assertIsNotNone(info_sur)
            self.assertEqual(info_sur.kind, "surround")
            self.assertIn("5.1", info_sur.short_label)

            atmos_file = base / "mix_dolby_atmos.m4a"
            atmos_file.write_bytes(b"\x00" * 1024)
            info_atmos = detect_audio_format(str(atmos_file))
            self.assertIsNotNone(info_atmos)
            self.assertEqual(info_atmos.kind, "dolby_atmos")
            self.assertEqual(info_atmos.short_label, "Dolby Atmos")

            mp3_file = base / "song.mp3"
            mp3_file.write_bytes(b"\x00" * 400_000)
            info_mp3 = detect_audio_format(str(mp3_file), duration=10.0, file_size=400_000)
            self.assertIsNotNone(info_mp3)
            self.assertEqual(info_mp3.kind, "lossy")
            self.assertIn("MP3", info_mp3.short_label)

    def test_vector_icon_cairo_glyphs_render_cleanly(self):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 22, 14)
        cr = cairo.Context(surf)
        for kind in ("lossless", "hires", "dolby_atmos", "surround", "lossy"):
            draw_audio_format_glyph(cr, 22.0, 14.0, kind)

    def test_updated_lyrics_blur_and_visualizer_exit_css(self):
        errors: list[tuple[str, str]] = []
        for name, css_str in (("app", build_app_css("#1DB954")), ("visualizer", VISUALIZER_CSS)):
            provider = Gtk.CssProvider()
            provider.connect(
                "parsing-error",
                lambda _p, _sec, err, n=name: errors.append((n, str(err))),
            )
            provider.load_from_string(css_str)
        self.assertEqual(errors, [], f"Errores CSS detectados: {errors}")


if __name__ == "__main__":
    unittest.main()
