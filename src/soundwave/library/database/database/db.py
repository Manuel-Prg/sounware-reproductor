import sqlite3
import time
import threading
from pathlib import Path
from typing import Optional

from soundwave.core.rust_bridge import create_rust_database, is_rust_enabled
from .models import (
    Song, Playlist, DB_DIR, DB_PATH,
    UNKNOWN_ARTIST, UNKNOWN_ALBUM, VARIOUS_ARTISTS, NO_GENRE
)


class Database:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        DB_DIR.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA cache_size=-16000")
        self.conn.execute("PRAGMA temp_store=MEMORY")
        self.conn.execute("PRAGMA mmap_size=268435456")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self._init_tables()
        self._rust_db = create_rust_database(db_path)
        self._lock = threading.RLock()
        self._wrap_public_methods()

    def _sync_py_conn(self):
        try:
            if self.conn.in_transaction:
                self.conn.commit()
        except Exception:
            pass

    def _active_rust_db(self):
        if is_rust_enabled() and self._rust_db is not None:
            self._sync_py_conn()
            return self._rust_db
        return None

    def _wrap_public_methods(self):
        import functools
        import inspect
        for attr_name, attr in inspect.getmembers(self, predicate=inspect.ismethod):
            if attr_name.startswith("_") or attr_name == "close":
                continue
            def make_wrapper(method):
                @functools.wraps(method)
                def wrapper(*args, **kwargs):
                    with self._lock:
                        return method(*args, **kwargs)
                return wrapper
            setattr(self, attr_name, make_wrapper(attr))

    def _init_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS songs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filepath TEXT UNIQUE NOT NULL,
                title TEXT DEFAULT '',
                artist TEXT DEFAULT '',
                album TEXT DEFAULT '',
                album_artist TEXT DEFAULT '',
                track_number INTEGER DEFAULT 0,
                disc_number INTEGER DEFAULT 1,
                duration REAL DEFAULT 0.0,
                genre TEXT DEFAULT '',
                year INTEGER DEFAULT 0,
                composer TEXT DEFAULT '',
                has_embedded_art INTEGER DEFAULT 0,
                art_mime TEXT DEFAULT '',
                file_size INTEGER DEFAULT 0,
                modified_at REAL DEFAULT 0.0,
                added_at REAL DEFAULT 0.0,
                play_count INTEGER DEFAULT 0,
                last_played REAL,
                rating INTEGER DEFAULT 0,
                replaygain_track_gain REAL DEFAULT 0.0,
                replaygain_album_gain REAL DEFAULT 0.0,
                waveform_data TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS playlists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                song_ids TEXT DEFAULT '[]',
                created_at REAL DEFAULT 0.0,
                modified_at REAL DEFAULT 0.0
            );

            CREATE TABLE IF NOT EXISTS playlists_songs (
                playlist_id INTEGER NOT NULL,
                song_id INTEGER NOT NULL,
                position INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (playlist_id, song_id),
                FOREIGN KEY (playlist_id) REFERENCES playlists(id) ON DELETE CASCADE,
                FOREIGN KEY (song_id) REFERENCES songs(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_songs_artist ON songs(artist COLLATE NOCASE);
            CREATE INDEX IF NOT EXISTS idx_songs_album ON songs(album COLLATE NOCASE);
            CREATE INDEX IF NOT EXISTS idx_songs_genre ON songs(genre COLLATE NOCASE);
            CREATE INDEX IF NOT EXISTS idx_songs_filepath ON songs(filepath);
            CREATE INDEX IF NOT EXISTS idx_songs_album_artist ON songs(album_artist COLLATE NOCASE);
            CREATE INDEX IF NOT EXISTS idx_songs_play_count ON songs(play_count);
            CREATE INDEX IF NOT EXISTS idx_songs_last_played ON songs(last_played);
            CREATE INDEX IF NOT EXISTS idx_songs_rating ON songs(rating);
            CREATE INDEX IF NOT EXISTS idx_songs_title ON songs(title COLLATE NOCASE);
            CREATE INDEX IF NOT EXISTS idx_songs_composer ON songs(composer COLLATE NOCASE);
            CREATE INDEX IF NOT EXISTS idx_playlists_songs_pid_pos ON playlists_songs(playlist_id, position);
        """)
        existing_cols = {
            row["name"]
            for row in self.conn.execute("PRAGMA table_info(songs)").fetchall()
        }
        migrations = [
            ("replaygain_track_gain", "REAL DEFAULT 0.0"),
            ("replaygain_album_gain", "REAL DEFAULT 0.0"),
            ("waveform_data", "TEXT DEFAULT ''"),
        ]
        for col_name, col_type in migrations:
            if col_name not in existing_cols:
                try:
                    self.conn.execute(f"ALTER TABLE songs ADD COLUMN {col_name} {col_type}")
                except Exception as e:
                    print(f"Error al migrar columna {col_name}: {e}")
        self.conn.commit()

    # ---- Songs ----
    def add_song(self, song: Song) -> int:
        rdb = self._active_rust_db()
        if rdb is not None:
            return int(rdb.add_song(song.asdict()))
        cur = self.conn.execute("""
            INSERT INTO songs (filepath,title,artist,album,album_artist,
                track_number,disc_number,duration,genre,year,composer,
                has_embedded_art,art_mime,file_size,modified_at,added_at,
                replaygain_track_gain,replaygain_album_gain,waveform_data)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(filepath) DO UPDATE SET
                title=excluded.title, artist=excluded.artist,
                album=excluded.album, album_artist=excluded.album_artist,
                track_number=excluded.track_number, disc_number=excluded.disc_number,
                duration=excluded.duration, genre=excluded.genre,
                year=excluded.year, composer=excluded.composer,
                has_embedded_art=excluded.has_embedded_art,
                art_mime=excluded.art_mime, file_size=excluded.file_size,
                modified_at=excluded.modified_at,
                replaygain_track_gain=excluded.replaygain_track_gain,
                replaygain_album_gain=excluded.replaygain_album_gain,
                waveform_data=CASE WHEN excluded.waveform_data != '' THEN excluded.waveform_data ELSE songs.waveform_data END
            RETURNING id
        """, (
            song.filepath, song.title, song.artist, song.album,
            song.album_artist, song.track_number, song.disc_number,
            song.duration, song.genre, song.year, song.composer,
            int(song.has_embedded_art), song.art_mime,
            song.file_size, song.modified_at, song.added_at,
            song.replaygain_track_gain, song.replaygain_album_gain,
            song.waveform_data
        ))
        row = cur.fetchone()
        self.conn.commit()
        return row[0]

    def add_songs_batch(self, songs: list[Song]) -> list[int]:
        rdb = self._active_rust_db()
        if rdb is not None:
            return [int(i) for i in rdb.add_songs_batch([s.asdict() for s in songs])]
        song_ids = []
        self.conn.execute("BEGIN TRANSACTION")
        try:
            for song in songs:
                cur = self.conn.execute("""
                    INSERT INTO songs (filepath,title,artist,album,album_artist,
                        track_number,disc_number,duration,genre,year,composer,
                        has_embedded_art,art_mime,file_size,modified_at,added_at,
                        replaygain_track_gain,replaygain_album_gain,waveform_data)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(filepath) DO UPDATE SET
                        title=excluded.title, artist=excluded.artist,
                        album=excluded.album, album_artist=excluded.album_artist,
                        track_number=excluded.track_number, disc_number=excluded.disc_number,
                        duration=excluded.duration, genre=excluded.genre,
                        year=excluded.year, composer=excluded.composer,
                        has_embedded_art=excluded.has_embedded_art,
                        art_mime=excluded.art_mime, file_size=excluded.file_size,
                        modified_at=excluded.modified_at,
                        replaygain_track_gain=excluded.replaygain_track_gain,
                        replaygain_album_gain=excluded.replaygain_album_gain,
                        waveform_data=CASE WHEN excluded.waveform_data != '' THEN excluded.waveform_data ELSE songs.waveform_data END
                    RETURNING id
                """, (
                    song.filepath, song.title, song.artist, song.album,
                    song.album_artist, song.track_number, song.disc_number,
                    song.duration, song.genre, song.year, song.composer,
                    int(song.has_embedded_art), song.art_mime,
                    song.file_size, song.modified_at, song.added_at,
                    song.replaygain_track_gain, song.replaygain_album_gain,
                    song.waveform_data
                ))
                row = cur.fetchone()
                song_ids.append(row[0])
            self.conn.commit()
            return song_ids
        except Exception:
            self.conn.rollback()
            raise

    def scan_and_store_rust(self, directories: list[Path]) -> Optional[tuple[int, int]]:
        rdb = self._active_rust_db()
        if rdb is None:
            return None
        added, skipped = rdb.scan_and_store([str(d) for d in directories])
        return int(added), int(skipped)

    def get_file_stats_map(self) -> dict[str, tuple[float, int]]:
        rdb = self._active_rust_db()
        if rdb is not None:
            return rdb.get_file_stats_map()
        cur = self.conn.execute("SELECT filepath, modified_at, file_size FROM songs")
        return {row["filepath"]: (float(row["modified_at"] or 0.0), int(row["file_size"] or 0)) for row in cur.fetchall()}

    def remove_song(self, song_id: int):
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.remove_song(int(song_id))
            return
        self.conn.execute("DELETE FROM songs WHERE id = ?", (song_id,))
        self.conn.commit()

    def remove_song_by_path(self, filepath: str):
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.remove_song_by_path(filepath)
            return
        self.conn.execute("DELETE FROM songs WHERE filepath = ?", (filepath,))
        self.conn.commit()

    def get_song(self, song_id: int) -> Optional[Song]:
        rdb = self._active_rust_db()
        if rdb is not None:
            d = rdb.get_song(int(song_id))
            return Song(**d) if d else None
        row = self.conn.execute("SELECT * FROM songs WHERE id = ?", (song_id,)).fetchone()
        return self._row_to_song(row) if row else None

    def get_songs_by_ids(self, song_ids: list[int]) -> list[Song]:
        """Recupera múltiples canciones en una sola consulta preservando el orden de song_ids."""
        if not song_ids:
            return []
        rdb = self._active_rust_db()
        if rdb is not None and hasattr(rdb, "get_songs_by_ids"):
            return [Song(**d) for d in rdb.get_songs_by_ids([int(i) for i in song_ids])]
        unique_ids = list({int(i) for i in song_ids})
        placeholders = ",".join("?" for _ in unique_ids)
        rows = self.conn.execute(
            f"SELECT * FROM songs WHERE id IN ({placeholders})", unique_ids
        ).fetchall()
        by_id = {r["id"]: self._row_to_song(r) for r in rows}
        return [by_id[int(sid)] for sid in song_ids if int(sid) in by_id]

    def get_song_by_id(self, song_id: int) -> Optional[Song]:
        return self.get_song(song_id)

    def get_song_by_path(self, filepath: str) -> Optional[Song]:
        rdb = self._active_rust_db()
        if rdb is not None:
            d = rdb.get_song_by_path(filepath)
            return Song(**d) if d else None
        row = self.conn.execute("SELECT * FROM songs WHERE filepath = ?", (filepath,)).fetchone()
        return self._row_to_song(row) if row else None

    def get_all_songs(self) -> list[Song]:
        rdb = self._active_rust_db()
        if rdb is not None:
            return [Song(**d) for d in rdb.get_all_songs()]
        rows = self.conn.execute("SELECT * FROM songs ORDER BY artist, album, track_number").fetchall()
        return [self._row_to_song(r) for r in rows]

    def search_songs(self, query: str) -> list[Song]:
        rdb = self._active_rust_db()
        if rdb is not None:
            return [Song(**d) for d in rdb.search_songs(query)]
        q = f"%{query}%"
        rows = self.conn.execute("""
            SELECT * FROM songs WHERE
                title LIKE ? COLLATE NOCASE OR 
                artist LIKE ? COLLATE NOCASE OR 
                album LIKE ? COLLATE NOCASE OR 
                genre LIKE ? COLLATE NOCASE OR
                composer LIKE ? COLLATE NOCASE
            ORDER BY artist COLLATE NOCASE, album COLLATE NOCASE, track_number
        """, (q, q, q, q, q)).fetchall()
        return [self._row_to_song(r) for r in rows]

    def get_albums(self) -> list[dict]:
        rdb = self._active_rust_db()
        if rdb is not None:
            return list(rdb.get_albums())
        rows = self.conn.execute("""
            SELECT 
                CASE WHEN album = '' OR album IS NULL THEN 'Álbum desconocido' ELSE album END as album,
                CASE WHEN album_artist = '' OR album_artist IS NULL THEN 'Artista desconocido' ELSE album_artist END as album_artist,
                COUNT(*) as song_count,
                SUM(duration) as total_duration,
                MAX(has_embedded_art) as has_art,
                MAX(year) as year,
                MAX(added_at) as added_at,
                MAX(artist) as artist,
                MAX(composer) as composer,
                MAX(id) as representative_song_id
            FROM songs
            GROUP BY 
                CASE WHEN album = '' OR album IS NULL THEN 'Álbum desconocido' ELSE album END COLLATE NOCASE,
                CASE WHEN album_artist = '' OR album_artist IS NULL THEN 'Artista desconocido' ELSE album_artist END COLLATE NOCASE
            ORDER BY album_artist COLLATE NOCASE, album COLLATE NOCASE
        """).fetchall()
        return [dict(r) for r in rows]

    def get_artists(self) -> list[dict]:
        rdb = self._active_rust_db()
        if rdb is not None:
            return list(rdb.get_artists())
        rows = self.conn.execute("""
            SELECT 
                CASE WHEN artist = '' OR artist IS NULL THEN 'Artista desconocido' ELSE artist END as artist,
                COUNT(*) as song_count,
                COUNT(DISTINCT CASE WHEN album = '' OR album IS NULL THEN 'Álbum desconocido' ELSE album END) as album_count,
                MAX(id) as representative_song_id
            FROM songs
            GROUP BY 
                CASE WHEN artist = '' OR artist IS NULL THEN 'Artista desconocido' ELSE artist END COLLATE NOCASE
            ORDER BY artist COLLATE NOCASE
        """).fetchall()
        return [dict(r) for r in rows]

    def get_songs_by_album(self, album: str, album_artist: str = "") -> list[Song]:
        rdb = self._active_rust_db()
        if rdb is not None:
            return [Song(**d) for d in rdb.get_songs_by_album(album, album_artist)]
        db_album = "" if album == UNKNOWN_ALBUM else album
        db_artist = "" if album_artist in (UNKNOWN_ARTIST, VARIOUS_ARTISTS, "") else album_artist
        if db_album == "":
            if db_artist == "":
                rows = self.conn.execute("""
                    SELECT * FROM songs WHERE (album = '' OR album IS NULL) AND (album_artist = '' OR album_artist IS NULL OR artist = '' OR artist IS NULL)
                    ORDER BY disc_number, track_number
                """).fetchall()
            else:
                rows = self.conn.execute("""
                    SELECT * FROM songs WHERE (album = '' OR album IS NULL) AND album_artist = ? COLLATE NOCASE
                    ORDER BY disc_number, track_number
                """, (db_artist,)).fetchall()
        else:
            rows = self.conn.execute("""
                SELECT * FROM songs WHERE album = ? COLLATE NOCASE AND (album_artist = ? COLLATE NOCASE OR (? = '' AND (album_artist = '' OR album_artist IS NULL)))
                ORDER BY disc_number, track_number
            """, (db_album, db_artist, db_artist)).fetchall()
        return [self._row_to_song(r) for r in rows]

    def get_songs_by_artist(self, artist: str) -> list[Song]:
        rdb = self._active_rust_db()
        if rdb is not None:
            return [Song(**d) for d in rdb.get_songs_by_artist(artist)]
        db_artist = "" if artist == UNKNOWN_ARTIST else artist
        if db_artist == "":
            rows = self.conn.execute("""
                SELECT * FROM songs WHERE artist = '' OR artist IS NULL
                ORDER BY album, disc_number, track_number
            """).fetchall()
        else:
            rows = self.conn.execute("""
                SELECT * FROM songs WHERE artist = ? COLLATE NOCASE
                ORDER BY album, disc_number, track_number
            """, (db_artist,)).fetchall()
        return [self._row_to_song(r) for r in rows]

    def get_songs_by_genre(self, genre: str) -> list[Song]:
        rdb = self._active_rust_db()
        if rdb is not None:
            return [Song(**d) for d in rdb.get_songs_by_genre(genre)]
        if genre == NO_GENRE or not genre:
            rows = self.conn.execute("""
                SELECT * FROM songs WHERE genre = '' OR genre IS NULL OR genre = ?
                ORDER BY artist, album, disc_number, track_number
            """, (NO_GENRE,)).fetchall()
        else:
            rows = self.conn.execute("""
                SELECT * FROM songs WHERE genre = ?
                ORDER BY artist, album, disc_number, track_number
            """, (genre,)).fetchall()
        return [self._row_to_song(r) for r in rows]

    def update_play_count(self, song_id: int):
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.update_play_count(int(song_id))
            return
        self.conn.execute("""
            UPDATE songs SET play_count = play_count + 1,
                last_played = ? WHERE id = ?
        """, (time.time(), song_id))
        self.conn.commit()

    def update_play_counts_batch(self, song_ids: list[int]):
        if not song_ids:
            return
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.update_play_counts_batch([int(i) for i in song_ids])
            return
        now = time.time()
        self.conn.execute("BEGIN TRANSACTION")
        try:
            for song_id in song_ids:
                self.conn.execute(
                    "UPDATE songs SET play_count = play_count + 1, last_played = ? WHERE id = ?",
                    (now, song_id)
                )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    def set_song_favorite(self, song_id: int, is_favorite: bool):
        self.update_rating(song_id, 5 if is_favorite else 0)

    def update_rating(self, song_id: int, rating: int):
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.update_rating(int(song_id), int(rating))
            return
        rating = max(0, min(5, rating))
        self.conn.execute("UPDATE songs SET rating = ? WHERE id = ?", (rating, song_id))
        self.conn.commit()

    def update_ratings_batch(self, ratings: dict[int, int]):
        if not ratings:
            return
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.update_ratings_batch({int(k): int(v) for k, v in ratings.items()})
            return
        self.conn.execute("BEGIN TRANSACTION")
        try:
            for song_id, rating in ratings.items():
                rating = max(0, min(5, rating))
                self.conn.execute("UPDATE songs SET rating = ? WHERE id = ?", (rating, song_id))
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    # ---- Playlists ----
    def create_playlist(self, name: str) -> int:
        rdb = self._active_rust_db()
        if rdb is not None:
            return int(rdb.create_playlist(name))
        now = time.time()
        cur = self.conn.execute(
            "INSERT INTO playlists (name, created_at, modified_at) VALUES (?, ?, ?)",
            (name, now, now)
        )
        self.conn.commit()
        return cur.lastrowid

    def delete_playlist(self, playlist_id: int):
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.delete_playlist(int(playlist_id))
            return
        self.conn.execute("DELETE FROM playlists WHERE id = ?", (playlist_id,))
        self.conn.commit()

    def get_playlists(self) -> list[Playlist]:
        rdb = self._active_rust_db()
        if rdb is not None:
            return [Playlist(**d) for d in rdb.get_playlists()]
        rows = self.conn.execute("SELECT * FROM playlists ORDER BY name").fetchall()
        playlists = []
        for r in rows:
            pl = Playlist(id=r["id"], name=r["name"],
                          created_at=r["created_at"], modified_at=r["modified_at"])
            song_rows = self.conn.execute(
                "SELECT song_id FROM playlists_songs WHERE playlist_id = ? ORDER BY position",
                (pl.id,)
            ).fetchall()
            pl.song_ids = [s["song_id"] for s in song_rows]
            playlists.append(pl)
        return playlists

    def add_to_playlist(self, playlist_id: int, song_id: int):
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.add_to_playlist(int(playlist_id), int(song_id))
            return
        max_pos = self.conn.execute(
            "SELECT COALESCE(MAX(position), -1) + 1 as pos FROM playlists_songs WHERE playlist_id = ?",
            (playlist_id,)
        ).fetchone()["pos"]
        self.conn.execute(
            "INSERT OR IGNORE INTO playlists_songs (playlist_id, song_id, position) VALUES (?, ?, ?)",
            (playlist_id, song_id, max_pos)
        )
        self.conn.execute("UPDATE playlists SET modified_at = ? WHERE id = ?",
                          (time.time(), playlist_id))
        self.conn.commit()

    def remove_from_playlist(self, playlist_id: int, song_id: int):
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.remove_from_playlist(int(playlist_id), int(song_id))
            return
        self.conn.execute(
            "DELETE FROM playlists_songs WHERE playlist_id = ? AND song_id = ?",
            (playlist_id, song_id)
        )
        self.conn.execute("UPDATE playlists SET modified_at = ? WHERE id = ?",
                          (time.time(), playlist_id))
        self.conn.commit()

    def reorder_playlist(self, playlist_id: int, song_ids: list[int]):
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.reorder_playlist(int(playlist_id), [int(i) for i in song_ids])
            return
        now = time.time()
        self.conn.execute("DELETE FROM playlists_songs WHERE playlist_id = ?", (playlist_id,))
        for i, sid in enumerate(song_ids):
            self.conn.execute(
                "INSERT INTO playlists_songs (playlist_id, song_id, position) VALUES (?, ?, ?)",
                (playlist_id, sid, i)
            )
        self.conn.execute("UPDATE playlists SET modified_at = ? WHERE id = ?", (now, playlist_id))
        self.conn.commit()

    # ---- Stats ----
    def get_stats(self) -> dict:
        rdb = self._active_rust_db()
        if rdb is not None:
            return dict(rdb.get_stats())
        stats = self.conn.execute("""
            SELECT COUNT(*) as total_songs,
                   COUNT(DISTINCT artist) as total_artists,
                   COUNT(DISTINCT album) as total_albums,
                   COALESCE(SUM(duration), 0) as total_duration
            FROM songs
        """).fetchone()
        return dict(stats)

    def update_song_waveform(self, song_id: int, waveform_data: str):
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.update_song_waveform(int(song_id), waveform_data)
            return
        self.conn.execute("UPDATE songs SET waveform_data = ? WHERE id = ?", (waveform_data, song_id))
        self.conn.commit()

    def update_waveforms_batch(self, waveforms: dict[int, str]):
        if not waveforms:
            return
        rdb = self._active_rust_db()
        if rdb is not None:
            rdb.update_waveforms_batch({int(k): str(v) for k, v in waveforms.items()})
            return
        self.conn.execute("BEGIN TRANSACTION")
        try:
            for song_id, waveform_data in waveforms.items():
                self.conn.execute("UPDATE songs SET waveform_data = ? WHERE id = ?", (waveform_data, song_id))
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    # ---- Helpers ----
    def _row_to_song(self, row: sqlite3.Row) -> Song:
        return Song(
            id=row["id"], filepath=row["filepath"],
            title=row["title"], artist=row["artist"],
            album=row["album"], album_artist=row["album_artist"],
            track_number=row["track_number"], disc_number=row["disc_number"],
            duration=row["duration"], genre=row["genre"],
            year=row["year"], composer=row["composer"],
            has_embedded_art=bool(row["has_embedded_art"]),
            art_mime=row["art_mime"], file_size=row["file_size"],
            modified_at=row["modified_at"], added_at=row["added_at"],
            play_count=row["play_count"], last_played=row["last_played"],
            rating=row["rating"],
            replaygain_track_gain=row["replaygain_track_gain"] if "replaygain_track_gain" in row.keys() else 0.0,
            replaygain_album_gain=row["replaygain_album_gain"] if "replaygain_album_gain" in row.keys() else 0.0,
            waveform_data=row["waveform_data"] if "waveform_data" in row.keys() else ""
        )

    def close(self):
        if getattr(self, "_rust_db", None) is not None:
            try:
                self._rust_db.close()
            except Exception:
                pass
            self._rust_db = None
        self.conn.close()
