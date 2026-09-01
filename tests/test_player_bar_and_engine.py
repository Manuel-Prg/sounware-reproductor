import unittest
import tempfile
import shutil
from pathlib import Path

from soundwave.player.engine import PlaybackPosition, RepeatMode
from soundwave.player.queue_manager import QueueManager
from soundwave.library.database import Database, Song
from soundwave.library.services.lastfm import LastFmScrobbler
from soundwave.library.metadata.album_art import get_art_path
from soundwave.library.metadata.color_extract import get_theme_colors_from_art


class TestPlaybackPosition(unittest.TestCase):
    def test_playback_position_properties(self):
        pos = PlaybackPosition(current=5_000_000_000, duration=10_000_000_000)
        self.assertEqual(pos.current_ns, 5_000_000_000)
        self.assertEqual(pos.position_ns, 5_000_000_000)
        self.assertEqual(pos.duration_ns, 10_000_000_000)
        self.assertAlmostEqual(pos.current_seconds, 5.0)
        self.assertAlmostEqual(pos.duration_seconds, 10.0)
        self.assertAlmostEqual(pos.progress, 0.5)

    def test_playback_position_zero_duration(self):
        pos = PlaybackPosition(current=0, duration=0)
        self.assertEqual(pos.progress, 0.0)


class TestRepeatModeEnum(unittest.TestCase):
    def test_repeat_mode_aliases(self):
        self.assertEqual(RepeatMode.OFF, RepeatMode.NONE)
        self.assertEqual(RepeatMode.NONE.value, "none")
        self.assertEqual(RepeatMode.ALL.value, "all")
        self.assertEqual(RepeatMode.ONE.value, "one")

    def test_queue_manager_repeat_cycle(self):
        qm = QueueManager()
        self.assertEqual(qm.repeat_mode, RepeatMode.NONE)
        
        # OFF -> ALL
        qm.repeat_mode = RepeatMode.ALL
        self.assertEqual(qm.repeat_mode, RepeatMode.ALL)
        
        # ALL -> ONE
        qm.repeat_mode = RepeatMode.ONE
        self.assertEqual(qm.repeat_mode, RepeatMode.ONE)
        
        # ONE -> OFF
        qm.repeat_mode = RepeatMode.OFF
        self.assertEqual(qm.repeat_mode, RepeatMode.OFF)


class TestDatabaseMethods(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = Path(self.temp_dir) / "test_extended.db"
        self.db = Database(self.db_path)

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_get_song_by_id_alias(self):
        self.db.conn.execute("""
            INSERT INTO songs (filepath, title, artist, album, genre)
            VALUES ('test1.mp3', 'Title 1', 'Artist 1', 'Album 1', 'Pop')
        """)
        self.db.conn.commit()
        
        songs = self.db.get_all_songs()
        song_id = songs[0].id
        
        song_direct = self.db.get_song(song_id)
        song_alias = self.db.get_song_by_id(song_id)
        
        self.assertIsNotNone(song_alias)
        self.assertEqual(song_direct.title, song_alias.title)
        self.assertEqual(song_alias.artist, "Artist 1")


class TestLastFmScrobbler(unittest.TestCase):
    def test_lastfm_authentication_methods(self):
        scrobbler = LastFmScrobbler()
        # Default unauthenticated state
        self.assertFalse(scrobbler.is_authenticated())
        self.assertFalse(scrobbler.is_track_loved("Title", "Artist"))


class TestAlbumArtUtils(unittest.TestCase):
    def test_get_art_path_flexibility(self):
        # Invalid or non-existent song
        self.assertIsNone(get_art_path(None))
        self.assertIsNone(get_art_path(0))
        
        song = Song(id=999999, filepath="non_existent.mp3", title="Test")
        self.assertIsNone(get_art_path(song))

    def test_color_extract_str_and_path_support(self):
        # Non existent path should safely return fallback theme colors
        colors_path = get_theme_colors_from_art(Path("/invalid/path/art.jpg"))
        colors_str = get_theme_colors_from_art("/invalid/path/art.jpg")
        
        self.assertEqual(colors_path, colors_str)
        self.assertEqual(colors_str[0], "#1DB954")


if __name__ == "__main__":
    unittest.main()
