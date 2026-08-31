import unittest
import tempfile
import shutil
from pathlib import Path
from soundwave.library.database import Database
from soundwave.library.scanner.scanner import MusicScanner
from soundwave.library.config.config import load_settings, save_setting


class TestMultiFolderScan(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.dir1 = Path(self.temp_dir) / "Music1"
        self.dir2 = Path(self.temp_dir) / "Music2"
        self.dir1.mkdir()
        self.dir2.mkdir()

        self.db_path = Path(self.temp_dir) / "test.db"
        self.db = Database(self.db_path)
        self.scanner = MusicScanner(self.db)

    def tearDown(self):
        self.db.close()
        shutil.rmtree(self.temp_dir)

    def test_scan_multiple_directories(self):
        # Create dummy text file (not music) to check scanner logic handles multiple dirs cleanly
        (self.dir1 / "note.txt").write_text("hello")
        (self.dir2 / "info.txt").write_text("world")

        added, skipped = self.scanner.scan_directories([self.dir1, self.dir2])
        self.assertEqual(added, 0)
        self.assertEqual(skipped, 0)

    def test_settings_music_directories(self):
        dirs = [str(self.dir1), str(self.dir2)]
        save_setting("music_directories", dirs)
        loaded = load_settings().get("music_directories", [])
        self.assertIn(str(self.dir1), loaded)
        self.assertIn(str(self.dir2), loaded)
        self.assertEqual(len(loaded), 2)

    def test_remove_missing_files_preserves_unmounted_drives(self):
        from soundwave.library.database.database import Song
        unmounted_dir = Path(self.temp_dir) / "unmounted_usb"
        unmounted_song_path = unmounted_dir / "track.mp3"
        save_setting("music_directories", [str(unmounted_dir)])

        # Insert a song pointing to unmounted USB path into DB
        song = Song(filepath=str(unmounted_song_path), title="USB Track", artist="Artist")
        song_id = self.db.add_song(song)

        # Run remove_missing_files when unmounted_dir DOES NOT exist
        removed = self.scanner.remove_missing_files()
        self.assertEqual(removed, 0)
        self.assertIsNotNone(self.db.get_song_by_path(str(unmounted_song_path)))


if __name__ == "__main__":
    unittest.main()
