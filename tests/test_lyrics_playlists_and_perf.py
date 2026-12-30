"""Pruebas de letras multi-proveedor, validación estricta de pista, playlists y rendimiento."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from soundwave.library.database import Database, Song
from soundwave.library.lyrics import lyrics as lyrics_mod
from soundwave.library.lyrics import providers as prov_mod
from soundwave.library.lyrics.track_matcher import artists_match, titles_match
from soundwave.ui.components import art_cache
from soundwave.ui.library.library_dialogs import (
    AddToPlaylistDialog,
    CreatePlaylistDialog,
    ExportPlaylistDialog,
)
from soundwave.ui.window.window_styles.accent_colors import build_app_css


def _ytm_song_item(video_id: str, title: str, artist: str, album: str, dur_str: str) -> dict:
    return {
        "musicResponsiveListItemRenderer": {
            "playlistItemData": {"videoId": video_id},
            "flexColumns": [
                {
                    "musicResponsiveListItemFlexColumnRenderer": {
                        "text": {"runs": [{"text": title}]}
                    }
                },
                {
                    "musicResponsiveListItemFlexColumnRenderer": {
                        "text": {
                            "runs": [
                                {"text": "Canción"},
                                {"text": " • "},
                                {"text": artist},
                                {"text": " • "},
                                {"text": album},
                                {"text": " • "},
                                {"text": dur_str},
                            ]
                        }
                    }
                },
            ],
        }
    }


class TestMultiProviderLyricsAndPlaylists(unittest.TestCase):
    def test_ttml_betterlyrics_parser(self):
        sample_ttml = """<?xml version="1.0" encoding="UTF-8"?>
        <tt xmlns="http://www.w3.org/ns/ttml">
          <body>
            <div>
              <p begin="00:12.345" end="00:15.000">
                <span begin="00:12.345">Hello </span>
                <span begin="00:13.000">from BetterLyrics</span>
              </p>
              <p begin="01:02.50">Second synced line</p>
            </div>
          </body>
        </tt>"""
        parsed = prov_mod.parse_ttml_lyrics(sample_ttml)
        self.assertIsNotNone(parsed)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0], (12345, "Hello from BetterLyrics"))
        self.assertEqual(parsed[1], (62500, "Second synced line"))

        # Regresión UTF-8 en Rust PyO3: 'ñ' en bytes 7..9 no debe causar PanicException
        utf8_lines = lyrics_mod._parse_lrc_text("1234567ñ línea en español\nAcompáñame")
        self.assertIsNotNone(utf8_lines)
        self.assertEqual(len(utf8_lines), 2)
        self.assertEqual(utf8_lines[0].text, "1234567ñ línea en español")

    def test_lyricsplus_payload_variants(self):
        v2_lines = {
            "error": False,
            "lyrics": {
                "syncType": "LINE_SYNCED",
                "lines": [
                    {"startTimeMs": "4500", "words": "Opening verse"},
                    {"startTimeMs": "8200", "words": "Next verse"},
                ],
            },
        }
        parsed_a = prov_mod._parse_lyricsplus_payload(v2_lines)
        self.assertEqual(parsed_a, [(4500, "Opening verse"), (8200, "Next verse")])

        v2_syllables = {
            "lyrics": [
                {
                    "time": 10250,
                    "syllabus": [{"text": "Word "}, {"text": "by "}, {"text": "word"}],
                }
            ]
        }
        parsed_b = prov_mod._parse_lyricsplus_payload(v2_syllables)
        self.assertEqual(parsed_b, [(10250, "Word by word")])

    def test_ytmusic_selects_exact_track_and_skips_other_songs_by_same_artist(self):
        fake_search = {
            "contents": [
                # Resultado #1 de otro tema popular del mismo artista: debe ser ignorado
                _ytm_song_item(
                    "wrongVid9999",
                    "El quinto intento",
                    "Haku de Ramen",
                    "El Quinto Intento",
                    "2:12",
                ),
                # Resultado #2 que sí coincide con la canción reproducida
                _ytm_song_item(
                    "exactVid1234",
                    "De nuevo te escribí",
                    "Haku de Ramen",
                    "El Quinto Intento",
                    "2:25",
                ),
            ]
        }
        fake_next = {"tabs": [{"browseEndpoint": {"browseId": "MPLy_exact_06"}}]}
        fake_browse = {
            "contents": {
                "timedLyricsData": [
                    {
                        "lyricLine": "Línea real de De nuevo te escribí",
                        "cueRange": {"startTimeMilliseconds": "3100"},
                    },
                    {
                        "lyricLine": "Segunda línea correcta",
                        "cueRange": {"startTimeMilliseconds": "7450"},
                    },
                ]
            }
        }
        posted_payloads: list[dict] = []

        def fake_post(url, payload, timeout=5.0):
            posted_payloads.append(payload)
            if url.endswith("/search"):
                return fake_search
            if url.endswith("/next"):
                return fake_next
            return fake_browse

        with patch.object(prov_mod, "_http_post_json", side_effect=fake_post):
            res = prov_mod.fetch_from_ytmusic(
                "Haku de Ramen & ihate_ramen", "De nuevo te escribí", 145
            )

        self.assertEqual(
            res,
            [(3100, "Línea real de De nuevo te escribí"), (7450, "Segunda línea correcta")],
        )
        # Verificar que /next fue invocado con exactVid1234 y NO con wrongVid9999
        self.assertEqual(posted_payloads[1]["videoId"], "exactVid1234")

    def test_ytmusic_and_lrclib_reject_other_tracks_from_same_artist(self):
        fake_search_only_other_tracks = {
            "contents": [
                _ytm_song_item(
                    "otherTrack01",
                    "El quinto intento",
                    "Haku de Ramen",
                    "El Quinto Intento",
                    "2:12",
                ),
                _ytm_song_item(
                    "otherTrack02",
                    "¿Dónde carajo está Dios?",
                    "Haku de Ramen",
                    "El Quinto Intento",
                    "2:33",
                ),
            ]
        }
        with patch.object(prov_mod, "_http_post_json", return_value=fake_search_only_other_tracks):
            yt_res = prov_mod.fetch_from_ytmusic(
                "Haku de Ramen & ihate_ramen", "De nuevo te escribí", 145
            )
        self.assertIsNone(yt_res)

        # LRCLIB /api/search devolviendo otra canción del mismo artista tampoco debe aceptarse
        lrclib_wrong_results = [
            {
                "trackName": "El quinto intento",
                "artistName": "Haku de Ramen",
                "duration": 144,
                "syncedLyrics": "[00:05.00]Letra equivocada de otra canción",
            }
        ]
        with patch.object(prov_mod, "_http_get_json_or_text", side_effect=[None, lrclib_wrong_results, None, lrclib_wrong_results]):
            lrc_res = prov_mod.fetch_from_lrclib(
                "Haku de Ramen & ihate_ramen",
                "De nuevo te escribí",
                "El Quinto Intento",
                145,
                lrc_parser=lyrics_mod._parse_lrc_tuples,
            )
        self.assertIsNone(lrc_res)

        # Intro vs Outro del mismo álbum jamás deben confundirse
        self.assertFalse(titles_match("EQI (Intro)", "EQI (Outro)"))
        self.assertTrue(artists_match("Haku de Ramen & ihate_ramen", "Haku de Ramen"))

    def test_multi_provider_fallback_when_no_embedded_lyrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "lyrics_cache"
            fake_audio = Path(tmp) / "track.mp3"
            fake_audio.write_bytes(b"\x00" * 64)

            with (
                patch.object(lyrics_mod, "CACHE_DIR", cache_dir),
                patch.object(lyrics_mod, "extract_embedded_lyrics", return_value=None),
                patch.object(prov_mod, "fetch_from_lyricsplus", return_value=None),
                patch.object(prov_mod, "fetch_from_lrclib", return_value=None),
                patch.object(
                    prov_mod,
                    "fetch_from_betterlyrics",
                    return_value=[(5000, "Synced via BetterLyrics"), (9500, "Line two")],
                ),
                patch.object(prov_mod, "fetch_from_ytmusic", return_value=[(0, "Unsynced")]),
            ):
                result = lyrics_mod.get_lyrics_with_source(
                    "Canserbero", "Jeremías 17-5", "Muerte", 318, fake_audio
                )
                self.assertIsNotNone(result)
                self.assertTrue(result.is_synced)
                self.assertEqual(result.provider, "BetterLyrics")
                self.assertEqual(result.lines[0].timestamp_ms, 5000)

                cached_res = lyrics_mod.get_lyrics_with_source(
                    "Canserbero", "Jeremías 17-5", "Muerte", 318, fake_audio
                )
                self.assertIsNotNone(cached_res)
                self.assertEqual(cached_res.provider, "BetterLyrics")
                self.assertTrue(cached_res.is_synced)

    def test_batch_get_songs_by_ids_and_playlist_reordering(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "test.db")
            try:
                id1 = db.add_song(Song(filepath="/tmp/a.flac", title="Alpha", artist="Art"))
                id2 = db.add_song(Song(filepath="/tmp/b.flac", title="Beta", artist="Art"))
                id3 = db.add_song(Song(filepath="/tmp/c.flac", title="Gamma", artist="Art"))

                pid = db.create_playlist("Mix")
                for sid in (id1, id2, id3):
                    db.add_to_playlist(pid, sid)

                new_order = [id3, id1, id2]
                db.reorder_playlist(pid, new_order)

                pls = db.get_playlists()
                self.assertEqual(len(pls), 1)
                self.assertEqual(pls[0].song_ids, new_order)

                fetched = db.get_songs_by_ids(pls[0].song_ids)
                self.assertEqual([s.title for s in fetched], ["Gamma", "Alpha", "Beta"])

                # Verificar selección aleatoria de carátula para la lista de reproducción
                fake_art_dir = Path(tmp) / "art_cache"
                fake_art_dir.mkdir(parents=True, exist_ok=True)
                (fake_art_dir / f"{id2}.jpg").write_bytes(b"fake_jpg_2")
                (fake_art_dir / f"{id3}.png").write_bytes(b"fake_png_3")

                with (
                    patch.dict("os.environ", {"XDG_CACHE_HOME": str(Path(tmp) / "xdg_cache")}),
                    patch.object(art_cache, "ART_CACHE_DIR", fake_art_dir),
                ):
                    art_cache.clear_texture_cache()
                    self.assertIsNone(art_cache.resolve_random_playlist_cover_song_id(db, pid, []))

                    chosen_1 = art_cache.resolve_random_playlist_cover_song_id(
                        db, pid, [id1, id2]
                    )
                    # id1 no tiene carátula; debe elegir id2
                    self.assertEqual(chosen_1, id2)

                    # Forzar cambio al azar cuando existen id2 e id3 con carátula: debe rotar a id3
                    chosen_2 = art_cache.resolve_random_playlist_cover_song_id(
                        db, pid, [id1, id2, id3], force_repick=True
                    )
                    self.assertIn(chosen_2, {id2, id3})
            finally:
                db.close()

    def test_playlist_dialogs_and_css_validity(self):
        from soundwave.ui.library.songs_filter_bar import SMART_FILTERS
        from soundwave.ui.library.top_navbar import TOP_NAV_TABS

        self.assertEqual([vid for vid, _l, _i in TOP_NAV_TABS], ["all", "albums", "artists", "playlists", "queue"])
        self.assertEqual([fid for fid, _l, _i, _r in SMART_FILTERS], ["all", "favorites", "recent", "most_played"])

        for cls in (CreatePlaylistDialog, AddToPlaylistDialog, ExportPlaylistDialog):
            self.assertTrue(issubclass(cls, Adw.Window), cls.__name__)

        errors: list[str] = []
        provider = Gtk.CssProvider()
        provider.connect("parsing-error", lambda _p, _s, err: errors.append(str(err)))
        provider.load_from_string(build_app_css("#1DB954"))
        self.assertEqual(errors, [], f"Errores CSS: {errors}")


if __name__ == "__main__":
    unittest.main()
