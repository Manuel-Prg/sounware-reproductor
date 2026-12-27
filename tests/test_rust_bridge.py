import math
import os
import shutil
import struct
import tempfile
import unittest
import wave
import zlib
from pathlib import Path

from soundwave.core.rust_bridge import (
    get_backend_info,
    is_rust_enabled,
    rust_is_music_file,
    rust_parse_spectrum_structure,
)
from soundwave.library.database import Database, Song
from soundwave.library.lyrics.lyrics import _parse_lrc_text
from soundwave.library.metadata.color_extract import (
    extract_dominant_colors,
    get_theme_colors_from_art,
)
from soundwave.library.metadata.metadata import is_music_file, read_metadata
from soundwave.library.playlists.m3u8 import (
    export_playlist_to_m3u8,
    import_playlist_from_m3u8,
)
from soundwave.library.playlists.smart_playlist import evaluate_rules
from soundwave.library.scanner.scanner import MusicScanner
from soundwave.library.services.lastfm.lastfm_api import LastFMAPIClient
from soundwave.library.utils.waveform_helper import generate_waveform_data
from soundwave.player.equalizer import clamp_gain, gains_for_engine, get_preset
from soundwave.player.headphone_presets import parse_autoeq_parametric
from soundwave.player.queue_manager import QueueManager, RepeatMode
from soundwave.services.sync import (
    export_library_to_dict,
    import_library_from_dict,
    sync_with_local_folder,
)


def _create_sine_wav(path: Path, duration_s: float = 0.25, rate: int = 8000):
    n_samples = int(duration_s * rate)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        for i in range(n_samples):
            val = int(20000 * math.sin(2.0 * math.pi * 440.0 * i / rate))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))


def _create_solid_png(path: Path, width: int = 32, height: int = 32, rgb=(220, 50, 80)):
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw_rows = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw_rows))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png_bytes)


class TestRustPhases1To4(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.prev_env = os.environ.get("SOUNDWAVE_DISABLE_RUST")

    def tearDown(self):
        if self.prev_env is None:
            os.environ.pop("SOUNDWAVE_DISABLE_RUST", None)
        else:
            os.environ["SOUNDWAVE_DISABLE_RUST"] = self.prev_env
        shutil.rmtree(self.temp_dir)

    # ─── Fase 1: Escáner, Metadatos, Waveforms y Colores ─────────────────────

    def test_disable_env_forces_python_fallback(self):
        os.environ["SOUNDWAVE_DISABLE_RUST"] = "1"
        self.assertFalse(is_rust_enabled())
        self.assertIsNone(rust_is_music_file("track.flac"))
        self.assertTrue(is_music_file(Path("track.flac")))
        self.assertFalse(is_music_file(Path("notes.txt")))

    def test_backend_info_string(self):
        info = get_backend_info()
        self.assertTrue(isinstance(info, str) and len(info) > 0)

    def test_phase1_wav_scan_metadata_waveform_and_colors(self):
        artist_dir = Path(self.temp_dir) / "Daft Punk" / "Discovery"
        artist_dir.mkdir(parents=True)
        wav_path = artist_dir / "01 - One More Time.wav"
        _create_sine_wav(wav_path)

        song = read_metadata(str(wav_path))
        self.assertIsNotNone(song)
        self.assertEqual(song.title, "One More Time")
        self.assertEqual(song.artist, "Daft Punk")
        self.assertEqual(song.album, "Discovery")

        wf = generate_waveform_data(str(wav_path), num_points=20)
        self.assertEqual(len(wf), 20)
        self.assertAlmostEqual(max(wf), 1.0, places=3)

        png_path = Path(self.temp_dir) / "cover.png"
        _create_solid_png(png_path, rgb=(220, 48, 80))
        colors = extract_dominant_colors(png_path, num_colors=2)
        self.assertTrue(len(colors) >= 1)
        bg, accent, fg = get_theme_colors_from_art(png_path)
        self.assertTrue(bg.startswith("#") and accent.startswith("#") and fg in ("#000000", "#ffffff"))

        db = Database(Path(self.temp_dir) / "scan.db")
        try:
            scanner = MusicScanner(db)
            added, skipped = scanner.scan_directories([Path(self.temp_dir) / "Daft Punk"])
            self.assertEqual((added, skipped), (1, 0))
            # Segundo escaneo incremental debe omitir archivo sin cambios
            added2, skipped2 = scanner.scan_directories([Path(self.temp_dir) / "Daft Punk"])
            self.assertEqual((added2, skipped2), (0, 1))
        finally:
            db.close()

    # ─── Fase 2: SQLite, Smart Playlists y M3U8/PLS ──────────────────────────

    def test_phase2_database_smart_playlists_and_m3u8(self):
        db = Database(Path(self.temp_dir) / "phase2.db")
        try:
            s1_id = db.add_song(
                Song(
                    filepath="/music/a.flac",
                    title="Alpha",
                    artist="Artist 1",
                    album="Album 1",
                    album_artist="Artist 1",
                    genre="Synthwave",
                    year=2024,
                    duration=200.0,
                )
            )
            s2_id = db.add_song(
                Song(
                    filepath="/music/b.flac",
                    title="Beta",
                    artist="Artist 2",
                    album="Album 2",
                    album_artist="Artist 2",
                    genre="Rock",
                    year=2019,
                    duration=180.0,
                )
            )
            db.update_rating(s1_id, 5)
            self.assertTrue(db.get_song(s1_id).is_favorite)
            db.set_song_favorite(s1_id, False)
            self.assertFalse(db.get_song(s1_id).is_favorite)
            db.set_song_favorite(s1_id, True)
            self.assertTrue(db.get_song(s1_id).is_favorite)
            db.update_play_count(s1_id)

            self.assertEqual(len(db.get_all_songs()), 2)
            self.assertEqual(len(db.get_albums()), 2)
            self.assertEqual(len(db.get_artists()), 2)
            self.assertEqual(db.get_stats()["total_songs"], 2)

            synth = evaluate_rules(db, {"genre": "synthwave", "rating_min": 4})
            self.assertEqual(len(synth), 1)
            self.assertEqual(synth[0].title, "Alpha")

            pl_id = db.create_playlist("Mix")
            db.add_to_playlist(pl_id, s1_id)
            db.add_to_playlist(pl_id, s2_id)
            m3u_out = Path(self.temp_dir) / "Mix.m3u8"
            export_playlist_to_m3u8(db, pl_id, m3u_out, also_export_file_based=True)
            self.assertTrue(m3u_out.exists())
            self.assertTrue(m3u_out.with_suffix(".pls").exists())

            imported_name = import_playlist_from_m3u8(db, m3u_out)
            self.assertEqual(imported_name, "Mix (1)")
        finally:
            db.close()

    # ─── Fase 3: Letras LRC, Firma Last.fm y Sync ────────────────────────────

    def test_phase3_lrc_lastfm_and_sync_parity(self):
        lrc_sample = "[offset:+200]\n[00:01.00][00:04.50]Chorus\n[00:02:500]Verse"
        os.environ.pop("SOUNDWAVE_DISABLE_RUST", None)
        lines_a = _parse_lrc_text(lrc_sample)
        os.environ["SOUNDWAVE_DISABLE_RUST"] = "1"
        lines_b = _parse_lrc_text(lrc_sample)
        self.assertEqual(
            [(l.timestamp_ms, l.text) for l in lines_a],
            [(l.timestamp_ms, l.text) for l in lines_b],
        )

        # Enhanced LRC word-by-word tags (<00:08.736>) and voice prefixes (v1:)
        enhanced = "[00:08.73]v1:<00:08.736>Yeah, <00:09.03><00:09.03>we <00:09.215>lost\n[00:09.50]<00:09.507>ev<00:09.515>ery<00:09.896>thing<00:10.792>"
        os.environ.pop("SOUNDWAVE_DISABLE_RUST", None)
        enh_a = _parse_lrc_text(enhanced)
        os.environ["SOUNDWAVE_DISABLE_RUST"] = "1"
        enh_b = _parse_lrc_text(enhanced)
        self.assertEqual([l.text for l in enh_a], ["Yeah, we lost", "everything"])
        self.assertEqual([l.text for l in enh_b], ["Yeah, we lost", "everything"])

        params = {"method": "track.scrobble", "artist": "Muse", "track": "Starlight", "format": "json"}
        client = LastFMAPIClient("key123", "sec456")
        os.environ.pop("SOUNDWAVE_DISABLE_RUST", None)
        sig_a = client.sign(params)
        os.environ["SOUNDWAVE_DISABLE_RUST"] = "1"
        sig_b = client.sign(params)
        self.assertEqual(sig_a, sig_b)

        os.environ.pop("SOUNDWAVE_DISABLE_RUST", None)
        db = Database(Path(self.temp_dir) / "sync.db")
        try:
            sid = db.add_song(Song(filepath="/m/1.mp3", title="T1", artist="A1", album="AL1"))
            db.update_rating(sid, 3)
            sync_folder = Path(self.temp_dir) / "sync_dir"
            sync_folder.mkdir()
            self.assertTrue(sync_with_local_folder(db, str(sync_folder)))
            exported = export_library_to_dict(db)
            exported["songs"][0]["rating"] = 5
            import_library_from_dict(db, exported)
            self.assertEqual(db.get_song(sid).rating, 5)
        finally:
            db.close()

    # ─── Fase 4: Cola, Ecualizador, AutoEQ y Espectro ────────────────────────

    def test_phase4_queue_eq_and_autoeq_parity(self):
        qm = QueueManager()
        tracks = [Song(id=i, filepath=f"{i}.mp3", title=f"S{i}") for i in range(1, 5)]
        cur = qm.set_queue(tracks, start_index=1)
        self.assertEqual(cur.id, 2)
        qm.toggle_shuffle(cur)
        self.assertEqual(qm.queue[0].id, 2)
        qm.toggle_shuffle(cur)
        self.assertEqual([s.id for s in qm.queue], [1, 2, 3, 4])
        qm.repeat_mode = RepeatMode.ALL
        qm.current_index = 3
        self.assertEqual(qm.get_next_index(), 0)

        self.assertEqual(clamp_gain(25.0), 12.0)
        self.assertEqual(clamp_gain(-40.0), -24.0)
        self.assertEqual(len(get_preset("Rock", n_bands=15)), 15)
        self.assertEqual(len(gains_for_engine([3.0, 0.0, -2.0, 1.0, 4.0], 5)), 10)

        autoeq_txt = (
            "Preamp: -4.5 dB\n"
            "Filter 1: ON LSC Fc 105 Hz Gain 5.0 dB Q 0.70\n"
            "Filter 2: ON PK Fc 1000 Hz Gain -2.5 dB Q 1.40\n"
            "Filter 3: ON HSC Fc 8000 Hz Gain 3.0 dB Q 0.70\n"
        )
        freqs = [63.0, 250.0, 1000.0, 4000.0, 16000.0]
        os.environ.pop("SOUNDWAVE_DISABLE_RUST", None)
        g_a, p_a = parse_autoeq_parametric(autoeq_txt, freqs)
        os.environ["SOUNDWAVE_DISABLE_RUST"] = "1"
        g_b, p_b = parse_autoeq_parametric(autoeq_txt, freqs)
        self.assertEqual(p_a, p_b)
        for a, b in zip(g_a, g_b):
            self.assertAlmostEqual(a, b, places=1)

        os.environ.pop("SOUNDWAVE_DISABLE_RUST", None)
        if is_rust_enabled():
            mags = rust_parse_spectrum_structure("spectrum, magnitude=(float){ -15.5, -42.0 };")
            self.assertEqual(mags, [-15.5, -42.0])

    def test_dsp_31_bands_parametric_tone_and_dynamics(self):
        from soundwave.player.engine.pipeline import compute_dsp_snapshot
        from soundwave.player.headphone_presets import extract_autoeq_parametric_filters

        # 1. 31-band ISO preset + Bass & Treble shelves + Auto-Headroom
        rock_31 = get_preset("Rock", n_bands=31)
        self.assertEqual(len(rock_31), 31)

        snap = compute_dsp_snapshot(
            enabled=True,
            eq_mode="graphic",
            graphic_n_bands=31,
            graphic_gains=rock_31,
            parametric_bands=[],
            preamp_db=0.0,
            bass_db=3.5,
            treble_db=2.0,
            balance=0.30,
            auto_headroom=True,
            peak_limiter=True,
            compressor=True,
            curve_samples=128,
        )
        self.assertEqual(len(snap["stages"]), 33)  # 31 ISO bands + Bass shelf + Treble shelf
        self.assertLess(snap["effective_preamp_db"], -3.0)
        self.assertGreater(snap["headroom_reduction_db"], 3.0)
        self.assertAlmostEqual(snap["balance"], 0.30, places=3)
        self.assertTrue(snap["peak_limiter_enabled"])
        self.assertLess(snap["compressor_ratio"], 1.0)
        self.assertEqual(len(snap["curve_points"]), 129)

        # 2. Exact AutoEQ parametric filter extraction + Parametric DSP mode
        autoeq_sample = (
            "Preamp: -5.8 dB\n"
            "Filter 1: ON LSC Fc 105 Hz Gain 5.5 dB Q 0.70\n"
            "Filter 2: ON PK Fc 3250 Hz Gain -3.8 dB Q 2.40\n"
            "Filter 3: ON HSC Fc 10000 Hz Gain 2.5 dB Q 0.71\n"
        )
        p_filters, preamp = extract_autoeq_parametric_filters(autoeq_sample)
        self.assertEqual(len(p_filters), 3)
        self.assertAlmostEqual(preamp, -5.8, places=2)
        self.assertEqual([f["kind"] for f in p_filters], ["LSC", "PK", "HSC"])

        p_snap = compute_dsp_snapshot(
            enabled=True,
            eq_mode="parametric",
            graphic_n_bands=10,
            graphic_gains=[0.0] * 10,
            parametric_bands=p_filters,
            preamp_db=preamp,
            auto_headroom=True,
            peak_limiter=True,
            compressor=False,
        )
        self.assertEqual(len(p_snap["stages"]), 3)
        self.assertEqual(len(p_snap["node_points"]), 3)

        # 3.Copied table directly from autoeq.app web UI (Filter Type | Frequency | Q | Gain)
        autoeq_web_table = (
            "Filter Type\tFrequency (Hz)\tQ\tGain (dB)\n"
            "Low shelf\t105\t0.70\t-0.4\n"
            "Peaking\t146\t0.42\t-5.2\n"
            "Peaking\t327\t1.03\t4.9\n"
            "Peaking\t689\t0.91\t2.5\n"
            "High shelf\t10000\t0.70\t-3.0\n"
            "Preamp: -2.8 dB\n"
        )
        web_filters, web_preamp = extract_autoeq_parametric_filters(autoeq_web_table)
        self.assertEqual(len(web_filters), 5)
        self.assertAlmostEqual(web_preamp, -2.8, places=2)
        self.assertEqual([f["kind"] for f in web_filters], ["LSC", "PK", "PK", "PK", "HSC"])
        self.assertAlmostEqual(web_filters[1]["freq"], 146.0)
        self.assertAlmostEqual(web_filters[1]["q"], 0.42)
        self.assertAlmostEqual(web_filters[1]["gain"], -5.2)


if __name__ == "__main__":
    unittest.main()
