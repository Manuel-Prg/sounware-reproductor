use std::collections::HashMap;
use std::fs;
use std::path::Path;
use std::sync::Mutex;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};
use rusqlite::{params, params_from_iter, types::Value as SqlValue, Connection, Row};

use crate::metadata::SongMetadata;
use crate::scanner;

pub const UNKNOWN_ARTIST: &str = "Artista desconocido";
pub const UNKNOWN_ALBUM: &str = "Álbum desconocido";
pub const VARIOUS_ARTISTS: &str = "Varios artistas";
pub const NO_GENRE: &str = "Sin género";

#[derive(Debug, Clone)]
pub struct SongRecord {
    pub id: i64,
    pub filepath: String,
    pub title: String,
    pub artist: String,
    pub album: String,
    pub album_artist: String,
    pub track_number: i64,
    pub disc_number: i64,
    pub duration: f64,
    pub genre: String,
    pub year: i64,
    pub composer: String,
    pub has_embedded_art: bool,
    pub art_mime: String,
    pub file_size: i64,
    pub modified_at: f64,
    pub added_at: f64,
    pub play_count: i64,
    pub last_played: Option<f64>,
    pub rating: i64,
    pub replaygain_track_gain: f64,
    pub replaygain_album_gain: f64,
    pub waveform_data: String,
}

#[derive(Debug, Clone)]
pub struct PlaylistRecord {
    pub id: i64,
    pub name: String,
    pub song_ids: Vec<i64>,
    pub created_at: f64,
    pub modified_at: f64,
}

pub fn now_secs() -> f64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0)
}

pub fn row_to_song(row: &Row<'_>) -> rusqlite::Result<SongRecord> {
    Ok(SongRecord {
        id: row.get("id")?,
        filepath: row.get::<_, Option<String>>("filepath")?.unwrap_or_default(),
        title: row.get::<_, Option<String>>("title")?.unwrap_or_default(),
        artist: row.get::<_, Option<String>>("artist")?.unwrap_or_default(),
        album: row.get::<_, Option<String>>("album")?.unwrap_or_default(),
        album_artist: row.get::<_, Option<String>>("album_artist")?.unwrap_or_default(),
        track_number: row.get::<_, Option<i64>>("track_number")?.unwrap_or(0),
        disc_number: row.get::<_, Option<i64>>("disc_number")?.unwrap_or(1),
        duration: row.get::<_, Option<f64>>("duration")?.unwrap_or(0.0),
        genre: row.get::<_, Option<String>>("genre")?.unwrap_or_default(),
        year: row.get::<_, Option<i64>>("year")?.unwrap_or(0),
        composer: row.get::<_, Option<String>>("composer")?.unwrap_or_default(),
        has_embedded_art: row.get::<_, Option<i64>>("has_embedded_art")?.unwrap_or(0) != 0,
        art_mime: row.get::<_, Option<String>>("art_mime")?.unwrap_or_default(),
        file_size: row.get::<_, Option<i64>>("file_size")?.unwrap_or(0),
        modified_at: row.get::<_, Option<f64>>("modified_at")?.unwrap_or(0.0),
        added_at: row.get::<_, Option<f64>>("added_at")?.unwrap_or(0.0),
        play_count: row.get::<_, Option<i64>>("play_count")?.unwrap_or(0),
        last_played: row.get::<_, Option<f64>>("last_played")?,
        rating: row.get::<_, Option<i64>>("rating")?.unwrap_or(0),
        replaygain_track_gain: row
            .get::<_, Option<f64>>("replaygain_track_gain")
            .unwrap_or(Some(0.0))
            .unwrap_or(0.0),
        replaygain_album_gain: row
            .get::<_, Option<f64>>("replaygain_album_gain")
            .unwrap_or(Some(0.0))
            .unwrap_or(0.0),
        waveform_data: row
            .get::<_, Option<String>>("waveform_data")
            .unwrap_or(Some(String::new()))
            .unwrap_or_default(),
    })
}

pub fn song_record_to_pydict(py: Python<'_>, s: &SongRecord) -> PyResult<PyObject> {
    let d = PyDict::new(py);
    d.set_item("id", s.id)?;
    d.set_item("filepath", &s.filepath)?;
    d.set_item("title", &s.title)?;
    d.set_item("artist", &s.artist)?;
    d.set_item("album", &s.album)?;
    d.set_item("album_artist", &s.album_artist)?;
    d.set_item("track_number", s.track_number)?;
    d.set_item("disc_number", s.disc_number)?;
    d.set_item("duration", s.duration)?;
    d.set_item("genre", &s.genre)?;
    d.set_item("year", s.year)?;
    d.set_item("composer", &s.composer)?;
    d.set_item("has_embedded_art", s.has_embedded_art)?;
    d.set_item("art_mime", &s.art_mime)?;
    d.set_item("file_size", s.file_size)?;
    d.set_item("modified_at", s.modified_at)?;
    d.set_item("added_at", s.added_at)?;
    d.set_item("play_count", s.play_count)?;
    d.set_item("last_played", s.last_played)?;
    d.set_item("rating", s.rating)?;
    d.set_item("replaygain_track_gain", s.replaygain_track_gain)?;
    d.set_item("replaygain_album_gain", s.replaygain_album_gain)?;
    d.set_item("waveform_data", &s.waveform_data)?;
    Ok(d.into_any().unbind())
}

fn playlist_record_to_pydict(py: Python<'_>, p: &PlaylistRecord) -> PyResult<PyObject> {
    let d = PyDict::new(py);
    d.set_item("id", p.id)?;
    d.set_item("name", &p.name)?;
    d.set_item("song_ids", &p.song_ids)?;
    d.set_item("created_at", p.created_at)?;
    d.set_item("modified_at", p.modified_at)?;
    Ok(d.into_any().unbind())
}

fn extract_str(d: &Bound<'_, PyDict>, key: &str) -> String {
    d.get_item(key)
        .ok()
        .flatten()
        .and_then(|v| v.extract::<String>().ok())
        .unwrap_or_default()
}

fn extract_i64(d: &Bound<'_, PyDict>, key: &str, default: i64) -> i64 {
    d.get_item(key)
        .ok()
        .flatten()
        .and_then(|v| v.extract::<i64>().ok())
        .unwrap_or(default)
}

fn extract_f64(d: &Bound<'_, PyDict>, key: &str, default: f64) -> f64 {
    d.get_item(key)
        .ok()
        .flatten()
        .and_then(|v| v.extract::<f64>().ok())
        .unwrap_or(default)
}

fn extract_bool(d: &Bound<'_, PyDict>, key: &str) -> bool {
    d.get_item(key)
        .ok()
        .flatten()
        .and_then(|v| v.extract::<bool>().ok())
        .unwrap_or(false)
}

#[derive(Debug, Clone)]
pub struct UpsertSongInput {
    pub filepath: String,
    pub title: String,
    pub artist: String,
    pub album: String,
    pub album_artist: String,
    pub track_number: i64,
    pub disc_number: i64,
    pub duration: f64,
    pub genre: String,
    pub year: i64,
    pub composer: String,
    pub has_embedded_art: bool,
    pub art_mime: String,
    pub file_size: i64,
    pub modified_at: f64,
    pub added_at: f64,
    pub replaygain_track_gain: f64,
    pub replaygain_album_gain: f64,
    pub waveform_data: String,
}

impl UpsertSongInput {
    pub fn from_pydict(d: &Bound<'_, PyDict>) -> Self {
        Self {
            filepath: extract_str(d, "filepath"),
            title: extract_str(d, "title"),
            artist: extract_str(d, "artist"),
            album: extract_str(d, "album"),
            album_artist: extract_str(d, "album_artist"),
            track_number: extract_i64(d, "track_number", 0),
            disc_number: extract_i64(d, "disc_number", 1),
            duration: extract_f64(d, "duration", 0.0),
            genre: extract_str(d, "genre"),
            year: extract_i64(d, "year", 0),
            composer: extract_str(d, "composer"),
            has_embedded_art: extract_bool(d, "has_embedded_art"),
            art_mime: extract_str(d, "art_mime"),
            file_size: extract_i64(d, "file_size", 0),
            modified_at: extract_f64(d, "modified_at", 0.0),
            added_at: extract_f64(d, "added_at", 0.0),
            replaygain_track_gain: extract_f64(d, "replaygain_track_gain", 0.0),
            replaygain_album_gain: extract_f64(d, "replaygain_album_gain", 0.0),
            waveform_data: extract_str(d, "waveform_data"),
        }
    }

    pub fn from_metadata(m: &SongMetadata) -> Self {
        Self {
            filepath: m.filepath.clone(),
            title: m.title.clone(),
            artist: m.artist.clone(),
            album: m.album.clone(),
            album_artist: m.album_artist.clone(),
            track_number: m.track_number as i64,
            disc_number: m.disc_number as i64,
            duration: m.duration,
            genre: m.genre.clone(),
            year: m.year as i64,
            composer: m.composer.clone(),
            has_embedded_art: m.has_embedded_art,
            art_mime: m.art_mime.clone(),
            file_size: m.file_size as i64,
            modified_at: m.modified_at,
            added_at: m.added_at,
            replaygain_track_gain: m.replaygain_track_gain,
            replaygain_album_gain: m.replaygain_album_gain,
            waveform_data: String::new(),
        }
    }
}

const UPSERT_SONG_SQL: &str = "
    INSERT INTO songs (filepath,title,artist,album,album_artist,
        track_number,disc_number,duration,genre,year,composer,
        has_embedded_art,art_mime,file_size,modified_at,added_at,
        replaygain_track_gain,replaygain_album_gain,waveform_data)
    VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9,?10,?11,?12,?13,?14,?15,?16,?17,?18,?19)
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
";

pub fn open_configured_connection(db_path: &Path) -> rusqlite::Result<Connection> {
    if let Some(parent) = db_path.parent() {
        if !parent.as_os_str().is_empty() {
            let _ = fs::create_dir_all(parent);
        }
    }
    let conn = Connection::open(db_path)?;
    conn.busy_timeout(Duration::from_millis(5000))?;
    conn.execute_batch(
        "
        PRAGMA journal_mode=WAL;
        PRAGMA synchronous=NORMAL;
        PRAGMA cache_size=-16000;
        PRAGMA temp_store=MEMORY;
        PRAGMA mmap_size=268435456;
        PRAGMA foreign_keys=ON;
        ",
    )?;
    init_schema(&conn)?;
    Ok(conn)
}

fn init_schema(conn: &Connection) -> rusqlite::Result<()> {
    conn.execute_batch(
        "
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
        ",
    )?;

    let mut existing_cols = std::collections::HashSet::new();
    {
        let mut stmt = conn.prepare("PRAGMA table_info(songs)")?;
        let names = stmt.query_map([], |r| r.get::<_, String>(1))?;
        for n in names.flatten() {
            existing_cols.insert(n);
        }
    }

    for (col_name, col_type) in [
        ("replaygain_track_gain", "REAL DEFAULT 0.0"),
        ("replaygain_album_gain", "REAL DEFAULT 0.0"),
        ("waveform_data", "TEXT DEFAULT ''"),
    ] {
        if !existing_cols.contains(col_name) {
            let _ = conn.execute(
                &format!("ALTER TABLE songs ADD COLUMN {} {}", col_name, col_type),
                [],
            );
        }
    }
    Ok(())
}

pub fn upsert_one(conn: &Connection, s: &UpsertSongInput) -> rusqlite::Result<i64> {
    conn.query_row(
        UPSERT_SONG_SQL,
        params![
            s.filepath,
            s.title,
            s.artist,
            s.album,
            s.album_artist,
            s.track_number,
            s.disc_number,
            s.duration,
            s.genre,
            s.year,
            s.composer,
            if s.has_embedded_art { 1i64 } else { 0i64 },
            s.art_mime,
            s.file_size,
            s.modified_at,
            s.added_at,
            s.replaygain_track_gain,
            s.replaygain_album_gain,
            s.waveform_data,
        ],
        |r| r.get(0),
    )
}

pub fn upsert_batch(conn: &mut Connection, songs: &[UpsertSongInput]) -> rusqlite::Result<Vec<i64>> {
    let tx = conn.transaction()?;
    let mut ids = Vec::with_capacity(songs.len());
    {
        let mut stmt = tx.prepare(UPSERT_SONG_SQL)?;
        for s in songs {
            let id: i64 = stmt.query_row(
                params![
                    s.filepath,
                    s.title,
                    s.artist,
                    s.album,
                    s.album_artist,
                    s.track_number,
                    s.disc_number,
                    s.duration,
                    s.genre,
                    s.year,
                    s.composer,
                    if s.has_embedded_art { 1i64 } else { 0i64 },
                    s.art_mime,
                    s.file_size,
                    s.modified_at,
                    s.added_at,
                    s.replaygain_track_gain,
                    s.replaygain_album_gain,
                    s.waveform_data,
                ],
                |r| r.get(0),
            )?;
            ids.push(id);
        }
    }
    tx.commit()?;
    Ok(ids)
}

pub fn fetch_file_stats_map(conn: &Connection) -> rusqlite::Result<HashMap<String, (f64, u64)>> {
    let mut stmt = conn.prepare("SELECT filepath, modified_at, file_size FROM songs")?;
    let rows = stmt.query_map([], |r| {
        let fp: String = r.get(0)?;
        let mtime: f64 = r.get::<_, Option<f64>>(1)?.unwrap_or(0.0);
        let size: i64 = r.get::<_, Option<i64>>(2)?.unwrap_or(0);
        Ok((fp, (mtime, size.max(0) as u64)))
    })?;
    let mut map = HashMap::new();
    for item in rows {
        let (fp, stats) = item?;
        map.insert(fp, stats);
    }
    Ok(map)
}

pub fn fetch_playlists(conn: &Connection) -> rusqlite::Result<Vec<PlaylistRecord>> {
    let mut stmt = conn.prepare("SELECT id, name, created_at, modified_at FROM playlists ORDER BY name")?;
    let pls: Vec<(i64, String, f64, f64)> = stmt
        .query_map([], |r| {
            Ok((
                r.get(0)?,
                r.get(1)?,
                r.get::<_, Option<f64>>(2)?.unwrap_or(0.0),
                r.get::<_, Option<f64>>(3)?.unwrap_or(0.0),
            ))
        })?
        .collect::<rusqlite::Result<Vec<_>>>()?;

    let mut song_stmt =
        conn.prepare("SELECT song_id FROM playlists_songs WHERE playlist_id = ?1 ORDER BY position")?;
    let mut out = Vec::with_capacity(pls.len());
    for (id, name, created_at, modified_at) in pls {
        let song_ids: Vec<i64> = song_stmt
            .query_map(params![id], |r| r.get(0))?
            .collect::<rusqlite::Result<Vec<_>>>()?;
        out.push(PlaylistRecord {
            id,
            name,
            song_ids,
            created_at,
            modified_at,
        });
    }
    Ok(out)
}

fn to_py_err<E: std::fmt::Display>(err: E) -> PyErr {
    PyRuntimeError::new_err(err.to_string())
}

#[pyclass]
pub struct RustDatabase {
    pub db_path: String,
    pub conn: Mutex<Option<Connection>>,
}

impl RustDatabase {
    pub fn with_conn<T, F>(&self, f: F) -> PyResult<T>
    where
        F: FnOnce(&mut Connection) -> rusqlite::Result<T>,
    {
        let mut guard = self.conn.lock().map_err(|_| PyRuntimeError::new_err("DB mutex poisoned"))?;
        let conn = guard
            .as_mut()
            .ok_or_else(|| PyRuntimeError::new_err("Database connection is closed"))?;
        f(conn).map_err(to_py_err)
    }
}

#[pymethods]
impl RustDatabase {
    #[new]
    pub fn new(db_path: &str) -> PyResult<Self> {
        let conn = open_configured_connection(Path::new(db_path)).map_err(to_py_err)?;
        Ok(Self {
            db_path: db_path.to_owned(),
            conn: Mutex::new(Some(conn)),
        })
    }

    pub fn close(&self) -> PyResult<()> {
        let mut guard = self.conn.lock().map_err(|_| PyRuntimeError::new_err("DB mutex poisoned"))?;
        *guard = None;
        Ok(())
    }

    pub fn add_song(&self, song_dict: &Bound<'_, PyDict>) -> PyResult<i64> {
        let input = UpsertSongInput::from_pydict(song_dict);
        self.with_conn(|conn| upsert_one(conn, &input))
    }

    pub fn add_songs_batch(&self, songs_list: &Bound<'_, PyList>) -> PyResult<Vec<i64>> {
        let mut inputs = Vec::with_capacity(songs_list.len());
        for item in songs_list.iter() {
            let d = item.downcast::<PyDict>()?;
            inputs.push(UpsertSongInput::from_pydict(d));
        }
        self.with_conn(|conn| upsert_batch(conn, &inputs))
    }

    pub fn scan_and_store(
        &self,
        py: Python<'_>,
        directories: Vec<String>,
    ) -> PyResult<(usize, usize)> {
        let existing_stats = self.with_conn(|conn| fetch_file_stats_map(conn))?;
        let scan_res = py.allow_threads(move || scanner::scan_directories(&directories, &existing_stats));
        if scan_res.songs.is_empty() {
            return Ok((0, scan_res.skipped));
        }
        let inputs: Vec<UpsertSongInput> = scan_res
            .songs
            .iter()
            .map(UpsertSongInput::from_metadata)
            .collect();
        let inserted = self.with_conn(|conn| upsert_batch(conn, &inputs))?;
        Ok((inserted.len(), scan_res.skipped))
    }

    pub fn get_file_stats_map(&self) -> PyResult<HashMap<String, (f64, u64)>> {
        self.with_conn(|conn| fetch_file_stats_map(conn))
    }

    pub fn remove_song(&self, song_id: i64) -> PyResult<()> {
        self.with_conn(|conn| {
            conn.execute("DELETE FROM songs WHERE id = ?1", params![song_id])?;
            Ok(())
        })
    }

    pub fn remove_song_by_path(&self, filepath: &str) -> PyResult<()> {
        self.with_conn(|conn| {
            conn.execute("DELETE FROM songs WHERE filepath = ?1", params![filepath])?;
            Ok(())
        })
    }

    pub fn get_song(&self, py: Python<'_>, song_id: i64) -> PyResult<Option<PyObject>> {
        let rec = self.with_conn(|conn| {
            let mut stmt = conn.prepare("SELECT * FROM songs WHERE id = ?1")?;
            let mut rows = stmt.query(params![song_id])?;
            if let Some(row) = rows.next()? {
                Ok(Some(row_to_song(row)?))
            } else {
                Ok(None)
            }
        })?;
        match rec {
            Some(s) => Ok(Some(song_record_to_pydict(py, &s)?)),
            None => Ok(None),
        }
    }

    pub fn get_songs_by_ids(&self, py: Python<'_>, song_ids: Vec<i64>) -> PyResult<Vec<PyObject>> {
        if song_ids.is_empty() {
            return Ok(Vec::new());
        }
        let by_id = self.with_conn(|conn| {
            let placeholders = std::iter::repeat("?")
                .take(song_ids.len())
                .collect::<Vec<_>>()
                .join(",");
            let sql = format!("SELECT * FROM songs WHERE id IN ({})", placeholders);
            let mut stmt = conn.prepare(&sql)?;
            let mapped = stmt.query_map(rusqlite::params_from_iter(song_ids.iter()), row_to_song)?;
            let mut map = HashMap::with_capacity(song_ids.len());
            for item in mapped {
                let s = item?;
                map.insert(s.id, s);
            }
            Ok(map)
        })?;
        let mut out = Vec::with_capacity(song_ids.len());
        for sid in song_ids {
            if let Some(rec) = by_id.get(&sid) {
                out.push(song_record_to_pydict(py, rec)?);
            }
        }
        Ok(out)
    }

    pub fn get_song_by_path(&self, py: Python<'_>, filepath: &str) -> PyResult<Option<PyObject>> {
        let rec = self.with_conn(|conn| {
            let mut stmt = conn.prepare("SELECT * FROM songs WHERE filepath = ?1")?;
            let mut rows = stmt.query(params![filepath])?;
            if let Some(row) = rows.next()? {
                Ok(Some(row_to_song(row)?))
            } else {
                Ok(None)
            }
        })?;
        match rec {
            Some(s) => Ok(Some(song_record_to_pydict(py, &s)?)),
            None => Ok(None),
        }
    }

    pub fn get_all_songs(&self, py: Python<'_>) -> PyResult<Vec<PyObject>> {
        let recs = self.with_conn(|conn| {
            let mut stmt =
                conn.prepare("SELECT * FROM songs ORDER BY artist, album, track_number")?;
            let mapped = stmt.query_map([], row_to_song)?;
            mapped.collect::<rusqlite::Result<Vec<_>>>()
        })?;
        recs.iter().map(|s| song_record_to_pydict(py, s)).collect()
    }

    pub fn search_songs(&self, py: Python<'_>, query: &str) -> PyResult<Vec<PyObject>> {
        let q = format!("%{}%", query);
        let recs = self.with_conn(|conn| {
            let mut stmt = conn.prepare(
                "
                SELECT * FROM songs WHERE
                    title LIKE ?1 COLLATE NOCASE OR
                    artist LIKE ?1 COLLATE NOCASE OR
                    album LIKE ?1 COLLATE NOCASE OR
                    genre LIKE ?1 COLLATE NOCASE OR
                    composer LIKE ?1 COLLATE NOCASE
                ORDER BY artist COLLATE NOCASE, album COLLATE NOCASE, track_number
                ",
            )?;
            let mapped = stmt.query_map(params![q], row_to_song)?;
            mapped.collect::<rusqlite::Result<Vec<_>>>()
        })?;
        recs.iter().map(|s| song_record_to_pydict(py, s)).collect()
    }

    pub fn get_albums(&self, py: Python<'_>) -> PyResult<Vec<PyObject>> {
        let rows = self.with_conn(|conn| {
            let mut stmt = conn.prepare(
                "
                SELECT
                    CASE WHEN album = '' OR album IS NULL THEN 'Álbum desconocido' ELSE album END as album,
                    CASE WHEN album_artist = '' OR album_artist IS NULL THEN 'Artista desconocido' ELSE album_artist END as album_artist,
                    COUNT(*) as song_count,
                    COALESCE(SUM(duration), 0.0) as total_duration,
                    COALESCE(MAX(has_embedded_art), 0) as has_art,
                    COALESCE(MAX(year), 0) as year,
                    COALESCE(MAX(added_at), 0.0) as added_at,
                    COALESCE(MAX(artist), '') as artist,
                    COALESCE(MAX(composer), '') as composer,
                    MAX(id) as representative_song_id
                FROM songs
                GROUP BY
                    CASE WHEN album = '' OR album IS NULL THEN 'Álbum desconocido' ELSE album END COLLATE NOCASE,
                    CASE WHEN album_artist = '' OR album_artist IS NULL THEN 'Artista desconocido' ELSE album_artist END COLLATE NOCASE
                ORDER BY album_artist COLLATE NOCASE, album COLLATE NOCASE
                ",
            )?;
            let mapped = stmt.query_map([], |r| {
                Ok((
                    r.get::<_, String>(0)?,
                    r.get::<_, String>(1)?,
                    r.get::<_, i64>(2)?,
                    r.get::<_, f64>(3)?,
                    r.get::<_, i64>(4)?,
                    r.get::<_, i64>(5)?,
                    r.get::<_, f64>(6)?,
                    r.get::<_, String>(7)?,
                    r.get::<_, String>(8)?,
                    r.get::<_, i64>(9)?,
                ))
            })?;
            mapped.collect::<rusqlite::Result<Vec<_>>>()
        })?;

        let mut out = Vec::with_capacity(rows.len());
        for (album, album_artist, song_count, total_duration, has_art, year, added_at, artist, composer, rep_id) in rows {
            let d = PyDict::new(py);
            d.set_item("album", album)?;
            d.set_item("album_artist", album_artist)?;
            d.set_item("song_count", song_count)?;
            d.set_item("total_duration", total_duration)?;
            d.set_item("has_art", has_art)?;
            d.set_item("year", year)?;
            d.set_item("added_at", added_at)?;
            d.set_item("artist", artist)?;
            d.set_item("composer", composer)?;
            d.set_item("representative_song_id", rep_id)?;
            out.push(d.into_any().unbind());
        }
        Ok(out)
    }

    pub fn get_artists(&self, py: Python<'_>) -> PyResult<Vec<PyObject>> {
        let rows = self.with_conn(|conn| {
            let mut stmt = conn.prepare(
                "
                SELECT
                    CASE WHEN artist = '' OR artist IS NULL THEN 'Artista desconocido' ELSE artist END as artist,
                    COUNT(*) as song_count,
                    COUNT(DISTINCT CASE WHEN album = '' OR album IS NULL THEN 'Álbum desconocido' ELSE album END) as album_count,
                    MAX(id) as representative_song_id
                FROM songs
                GROUP BY
                    CASE WHEN artist = '' OR artist IS NULL THEN 'Artista desconocido' ELSE artist END COLLATE NOCASE
                ORDER BY artist COLLATE NOCASE
                ",
            )?;
            let mapped = stmt.query_map([], |r| {
                Ok((
                    r.get::<_, String>(0)?,
                    r.get::<_, i64>(1)?,
                    r.get::<_, i64>(2)?,
                    r.get::<_, i64>(3)?,
                ))
            })?;
            mapped.collect::<rusqlite::Result<Vec<_>>>()
        })?;

        let mut out = Vec::with_capacity(rows.len());
        for (artist, song_count, album_count, rep_id) in rows {
            let d = PyDict::new(py);
            d.set_item("artist", artist)?;
            d.set_item("song_count", song_count)?;
            d.set_item("album_count", album_count)?;
            d.set_item("representative_song_id", rep_id)?;
            out.push(d.into_any().unbind());
        }
        Ok(out)
    }

    #[pyo3(signature = (album, album_artist = ""))]
    pub fn get_songs_by_album(
        &self,
        py: Python<'_>,
        album: &str,
        album_artist: &str,
    ) -> PyResult<Vec<PyObject>> {
        let db_album = if album == UNKNOWN_ALBUM { "" } else { album };
        let db_artist = if album_artist == UNKNOWN_ARTIST
            || album_artist == VARIOUS_ARTISTS
            || album_artist.is_empty()
        {
            ""
        } else {
            album_artist
        };

        let recs = self.with_conn(|conn| {
            if db_album.is_empty() {
                if db_artist.is_empty() {
                    let mut stmt = conn.prepare(
                        "SELECT * FROM songs WHERE (album = '' OR album IS NULL) AND (album_artist = '' OR album_artist IS NULL OR artist = '' OR artist IS NULL) ORDER BY disc_number, track_number",
                    )?;
                    let rows = stmt.query_map([], row_to_song)?;
                    rows.collect::<rusqlite::Result<Vec<_>>>()
                } else {
                    let mut stmt = conn.prepare(
                        "SELECT * FROM songs WHERE (album = '' OR album IS NULL) AND album_artist = ?1 COLLATE NOCASE ORDER BY disc_number, track_number",
                    )?;
                    let rows = stmt.query_map(params![db_artist], row_to_song)?;
                    rows.collect::<rusqlite::Result<Vec<_>>>()
                }
            } else {
                let mut stmt = conn.prepare(
                    "SELECT * FROM songs WHERE album = ?1 COLLATE NOCASE AND (album_artist = ?2 COLLATE NOCASE OR (?2 = '' AND (album_artist = '' OR album_artist IS NULL))) ORDER BY disc_number, track_number",
                )?;
                let rows = stmt.query_map(params![db_album, db_artist], row_to_song)?;
                rows.collect::<rusqlite::Result<Vec<_>>>()
            }
        })?;
        recs.iter().map(|s| song_record_to_pydict(py, s)).collect()
    }

    pub fn get_songs_by_artist(&self, py: Python<'_>, artist: &str) -> PyResult<Vec<PyObject>> {
        let db_artist = if artist == UNKNOWN_ARTIST { "" } else { artist };
        let recs = self.with_conn(|conn| {
            if db_artist.is_empty() {
                let mut stmt = conn.prepare(
                    "SELECT * FROM songs WHERE artist = '' OR artist IS NULL ORDER BY album, disc_number, track_number",
                )?;
                let rows = stmt.query_map([], row_to_song)?;
                rows.collect::<rusqlite::Result<Vec<_>>>()
            } else {
                let mut stmt = conn.prepare(
                    "SELECT * FROM songs WHERE artist = ?1 COLLATE NOCASE ORDER BY album, disc_number, track_number",
                )?;
                let rows = stmt.query_map(params![db_artist], row_to_song)?;
                rows.collect::<rusqlite::Result<Vec<_>>>()
            }
        })?;
        recs.iter().map(|s| song_record_to_pydict(py, s)).collect()
    }

    pub fn get_songs_by_genre(&self, py: Python<'_>, genre: &str) -> PyResult<Vec<PyObject>> {
        let recs = self.with_conn(|conn| {
            if genre.is_empty() || genre == NO_GENRE {
                let mut stmt = conn.prepare(
                    "SELECT * FROM songs WHERE genre = '' OR genre IS NULL OR genre = ?1 ORDER BY artist, album, disc_number, track_number",
                )?;
                let rows = stmt.query_map(params![NO_GENRE], row_to_song)?;
                rows.collect::<rusqlite::Result<Vec<_>>>()
            } else {
                let mut stmt = conn.prepare(
                    "SELECT * FROM songs WHERE genre = ?1 ORDER BY artist, album, disc_number, track_number",
                )?;
                let rows = stmt.query_map(params![genre], row_to_song)?;
                rows.collect::<rusqlite::Result<Vec<_>>>()
            }
        })?;
        recs.iter().map(|s| song_record_to_pydict(py, s)).collect()
    }

    pub fn update_play_count(&self, song_id: i64) -> PyResult<()> {
        let now = now_secs();
        self.with_conn(|conn| {
            conn.execute(
                "UPDATE songs SET play_count = play_count + 1, last_played = ?1 WHERE id = ?2",
                params![now, song_id],
            )?;
            Ok(())
        })
    }

    pub fn update_play_counts_batch(&self, song_ids: Vec<i64>) -> PyResult<()> {
        if song_ids.is_empty() {
            return Ok(());
        }
        let now = now_secs();
        self.with_conn(|conn| {
            let tx = conn.transaction()?;
            {
                let mut stmt = tx.prepare(
                    "UPDATE songs SET play_count = play_count + 1, last_played = ?1 WHERE id = ?2",
                )?;
                for id in song_ids {
                    stmt.execute(params![now, id])?;
                }
            }
            tx.commit()?;
            Ok(())
        })
    }

    pub fn update_rating(&self, song_id: i64, rating: i64) -> PyResult<()> {
        let clamped = rating.clamp(0, 5);
        self.with_conn(|conn| {
            conn.execute(
                "UPDATE songs SET rating = ?1 WHERE id = ?2",
                params![clamped, song_id],
            )?;
            Ok(())
        })
    }

    pub fn update_ratings_batch(&self, ratings: HashMap<i64, i64>) -> PyResult<()> {
        if ratings.is_empty() {
            return Ok(());
        }
        self.with_conn(|conn| {
            let tx = conn.transaction()?;
            {
                let mut stmt = tx.prepare("UPDATE songs SET rating = ?1 WHERE id = ?2")?;
                for (id, rating) in ratings {
                    stmt.execute(params![rating.clamp(0, 5), id])?;
                }
            }
            tx.commit()?;
            Ok(())
        })
    }

    pub fn create_playlist(&self, name: &str) -> PyResult<i64> {
        let now = now_secs();
        self.with_conn(|conn| {
            conn.execute(
                "INSERT INTO playlists (name, created_at, modified_at) VALUES (?1, ?2, ?3)",
                params![name, now, now],
            )?;
            Ok(conn.last_insert_rowid())
        })
    }

    pub fn delete_playlist(&self, playlist_id: i64) -> PyResult<()> {
        self.with_conn(|conn| {
            conn.execute("DELETE FROM playlists WHERE id = ?1", params![playlist_id])?;
            Ok(())
        })
    }

    pub fn get_playlists(&self, py: Python<'_>) -> PyResult<Vec<PyObject>> {
        let pls = self.with_conn(|conn| fetch_playlists(conn))?;
        pls.iter().map(|p| playlist_record_to_pydict(py, p)).collect()
    }

    pub fn add_to_playlist(&self, playlist_id: i64, song_id: i64) -> PyResult<()> {
        let now = now_secs();
        self.with_conn(|conn| {
            let max_pos: i64 = conn.query_row(
                "SELECT COALESCE(MAX(position), -1) + 1 FROM playlists_songs WHERE playlist_id = ?1",
                params![playlist_id],
                |r| r.get(0),
            )?;
            conn.execute(
                "INSERT OR IGNORE INTO playlists_songs (playlist_id, song_id, position) VALUES (?1, ?2, ?3)",
                params![playlist_id, song_id, max_pos],
            )?;
            conn.execute(
                "UPDATE playlists SET modified_at = ?1 WHERE id = ?2",
                params![now, playlist_id],
            )?;
            Ok(())
        })
    }

    pub fn remove_from_playlist(&self, playlist_id: i64, song_id: i64) -> PyResult<()> {
        let now = now_secs();
        self.with_conn(|conn| {
            conn.execute(
                "DELETE FROM playlists_songs WHERE playlist_id = ?1 AND song_id = ?2",
                params![playlist_id, song_id],
            )?;
            conn.execute(
                "UPDATE playlists SET modified_at = ?1 WHERE id = ?2",
                params![now, playlist_id],
            )?;
            Ok(())
        })
    }

    pub fn reorder_playlist(&self, playlist_id: i64, song_ids: Vec<i64>) -> PyResult<()> {
        let now = now_secs();
        self.with_conn(|conn| {
            let tx = conn.transaction()?;
            tx.execute(
                "DELETE FROM playlists_songs WHERE playlist_id = ?1",
                params![playlist_id],
            )?;
            {
                let mut stmt = tx.prepare(
                    "INSERT OR IGNORE INTO playlists_songs (playlist_id, song_id, position) VALUES (?1, ?2, ?3)",
                )?;
                for (pos, sid) in song_ids.into_iter().enumerate() {
                    stmt.execute(params![playlist_id, sid, pos as i64])?;
                }
            }
            tx.execute(
                "UPDATE playlists SET modified_at = ?1 WHERE id = ?2",
                params![now, playlist_id],
            )?;
            tx.commit()?;
            Ok(())
        })
    }

    pub fn get_stats(&self, py: Python<'_>) -> PyResult<PyObject> {
        let (songs, artists, albums, duration) = self.with_conn(|conn| {
            conn.query_row(
                "
                SELECT COUNT(*) as total_songs,
                       COUNT(DISTINCT artist) as total_artists,
                       COUNT(DISTINCT album) as total_albums,
                       COALESCE(SUM(duration), 0.0) as total_duration
                FROM songs
                ",
                [],
                |r| {
                    Ok((
                        r.get::<_, i64>(0)?,
                        r.get::<_, i64>(1)?,
                        r.get::<_, i64>(2)?,
                        r.get::<_, f64>(3)?,
                    ))
                },
            )
        })?;
        let d = PyDict::new(py);
        d.set_item("total_songs", songs)?;
        d.set_item("total_artists", artists)?;
        d.set_item("total_albums", albums)?;
        d.set_item("total_duration", duration)?;
        Ok(d.into_any().unbind())
    }

    pub fn update_song_waveform(&self, song_id: i64, waveform_data: &str) -> PyResult<()> {
        self.with_conn(|conn| {
            conn.execute(
                "UPDATE songs SET waveform_data = ?1 WHERE id = ?2",
                params![waveform_data, song_id],
            )?;
            Ok(())
        })
    }

    pub fn update_waveforms_batch(&self, waveforms: HashMap<i64, String>) -> PyResult<()> {
        if waveforms.is_empty() {
            return Ok(());
        }
        self.with_conn(|conn| {
            let tx = conn.transaction()?;
            {
                let mut stmt =
                    tx.prepare("UPDATE songs SET waveform_data = ?1 WHERE id = ?2")?;
                for (id, data) in waveforms {
                    stmt.execute(params![data, id])?;
                }
            }
            tx.commit()?;
            Ok(())
        })
    }

    pub fn evaluate_smart_rules(
        &self,
        py: Python<'_>,
        rules: &Bound<'_, PyDict>,
    ) -> PyResult<Vec<PyObject>> {
        let mut conditions: Vec<&'static str> = Vec::new();
        let mut sql_params: Vec<SqlValue> = Vec::new();
        let mut order_by = "artist COLLATE NOCASE, album COLLATE NOCASE, track_number";
        let mut limit = "";

        for (k, v) in rules.iter() {
            if v.is_none() {
                continue;
            }
            let key: String = match k.extract() {
                Ok(s) => s,
                Err(_) => continue,
            };
            if let Ok(s) = v.extract::<String>() {
                if s.is_empty() {
                    continue;
                }
                match key.as_str() {
                    "genre" => {
                        conditions.push("genre COLLATE NOCASE = ?");
                        sql_params.push(SqlValue::Text(s));
                        continue;
                    }
                    "artist" => {
                        conditions.push("artist COLLATE NOCASE = ?");
                        sql_params.push(SqlValue::Text(s));
                        continue;
                    }
                    "album" => {
                        conditions.push("album COLLATE NOCASE = ?");
                        sql_params.push(SqlValue::Text(s));
                        continue;
                    }
                    _ => {}
                }
            }

            match key.as_str() {
                "year_min" => {
                    if let Ok(n) = v.extract::<i64>() {
                        conditions.push("year >= ?");
                        sql_params.push(SqlValue::Integer(n));
                    }
                }
                "year_max" => {
                    if let Ok(n) = v.extract::<i64>() {
                        conditions.push("year <= ?");
                        sql_params.push(SqlValue::Integer(n));
                    }
                }
                "rating_min" => {
                    if let Ok(n) = v.extract::<i64>() {
                        conditions.push("rating >= ?");
                        sql_params.push(SqlValue::Integer(n));
                    }
                }
                "play_count_min" => {
                    if let Ok(n) = v.extract::<i64>() {
                        conditions.push("play_count >= ?");
                        sql_params.push(SqlValue::Integer(n));
                    }
                }
                "recent" => {
                    if v.is_truthy().unwrap_or(false) {
                        order_by = "added_at DESC";
                        limit = " LIMIT 50";
                    }
                }
                "most_played" => {
                    if v.is_truthy().unwrap_or(false) {
                        conditions.push("play_count > 0");
                        order_by = "play_count DESC, last_played DESC";
                        limit = " LIMIT 50";
                    }
                }
                _ => {}
            }
        }

        let where_clause = if conditions.is_empty() {
            "1=1".to_string()
        } else {
            conditions.join(" AND ")
        };
        let sql = format!(
            "SELECT * FROM songs WHERE {} ORDER BY {}{}",
            where_clause, order_by, limit
        );

        let recs = self.with_conn(|conn| {
            let mut stmt = conn.prepare(&sql)?;
            let mapped = stmt.query_map(params_from_iter(sql_params), row_to_song)?;
            mapped.collect::<rusqlite::Result<Vec<_>>>()
        })?;
        recs.iter().map(|s| song_record_to_pydict(py, s)).collect()
    }
}
