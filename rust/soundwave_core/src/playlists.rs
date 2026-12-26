use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};

use pyo3::exceptions::{PyFileNotFoundError, PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use rusqlite::{params, Connection};

use crate::database::{
    fetch_playlists, now_secs, open_configured_connection, row_to_song, upsert_one, SongRecord,
    UpsertSongInput,
};
use crate::metadata::read_metadata;

fn resolve_soft(path: &Path) -> PathBuf {
    fs::canonicalize(path).unwrap_or_else(|_| normalize_lexical(path))
}

fn normalize_lexical(path: &Path) -> PathBuf {
    let mut out = PathBuf::new();
    for comp in path.components() {
        match comp {
            std::path::Component::CurDir => {}
            std::path::Component::ParentDir => {
                out.pop();
            }
            other => out.push(other.as_os_str()),
        }
    }
    out
}

fn push_unique_str(vec: &mut Vec<String>, s: String) {
    if !vec.contains(&s) {
        vec.push(s);
    }
}

fn suffix_parts_match(a: &Path, b: &Path) -> bool {
    let a_parts: Vec<String> = a
        .components()
        .map(|c| c.as_os_str().to_string_lossy().to_lowercase())
        .collect();
    let b_parts: Vec<String> = b
        .components()
        .map(|c| c.as_os_str().to_string_lossy().to_lowercase())
        .collect();
    let match_len = a_parts.len().min(b_parts.len());
    if match_len == 0 {
        return false;
    }
    for i in 1..=match_len {
        if a_parts[a_parts.len() - i] != b_parts[b_parts.len() - i] {
            return false;
        }
    }
    true
}

fn find_song_id_by_path(conn: &Connection, filepath: &str) -> rusqlite::Result<Option<i64>> {
    let mut stmt = conn.prepare("SELECT id FROM songs WHERE filepath = ?1")?;
    let mut rows = stmt.query(params![filepath])?;
    if let Some(r) = rows.next()? {
        Ok(Some(r.get(0)?))
    } else {
        Ok(None)
    }
}

pub fn import_m3u8_native(
    db_path: &Path,
    m3u8_path: &Path,
    music_dirs: &[String],
) -> PyResult<String> {
    if !m3u8_path.exists() {
        return Err(PyFileNotFoundError::new_err(format!(
            "El archivo {} no existe.",
            m3u8_path.display()
        )));
    }

    let bytes = fs::read(m3u8_path)
        .map_err(|e| PyRuntimeError::new_err(format!("Error leyendo M3U8: {}", e)))?;
    let content = String::from_utf8_lossy(&bytes);
    let parent_dir = m3u8_path.parent().unwrap_or_else(|| Path::new("."));

    let valid_music_dirs: Vec<PathBuf> = music_dirs
        .iter()
        .map(PathBuf::from)
        .filter(|p| p.exists())
        .collect();

    let conn = open_configured_connection(db_path)
        .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;

    // Pre-cache all songs by lowercase filename
    let all_songs: Vec<SongRecord> = {
        let mut stmt = conn
            .prepare("SELECT * FROM songs ORDER BY artist, album, track_number")
            .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
        let mapped = stmt
            .query_map([], row_to_song)
            .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
        mapped
            .collect::<rusqlite::Result<Vec<_>>>()
            .map_err(|e| PyRuntimeError::new_err(e.to_string()))?
    };

    let mut by_filename: HashMap<String, Vec<(i64, String)>> = HashMap::new();
    for s in &all_songs {
        if let Some(name) = Path::new(&s.filepath).file_name().and_then(|n| n.to_str()) {
            by_filename
                .entry(name.to_lowercase())
                .or_default()
                .push((s.id, s.filepath.clone()));
        }
    }

    let mut song_ids: Vec<i64> = Vec::new();

    for raw_line in content.lines() {
        let trimmed = raw_line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }

        let normalized_line = trimmed.replace('\\', "/");
        let p = Path::new(&normalized_line);

        let mut seen_paths: Vec<String> = Vec::new();
        if p.is_absolute() {
            push_unique_str(&mut seen_paths, resolve_soft(p).to_string_lossy().into_owned());
            push_unique_str(&mut seen_paths, p.to_string_lossy().into_owned());
        } else {
            let rel_parent = parent_dir.join(p);
            push_unique_str(
                &mut seen_paths,
                resolve_soft(&rel_parent).to_string_lossy().into_owned(),
            );
            push_unique_str(&mut seen_paths, rel_parent.to_string_lossy().into_owned());

            for md in &valid_music_dirs {
                let rel_md = md.join(p);
                push_unique_str(
                    &mut seen_paths,
                    resolve_soft(&rel_md).to_string_lossy().into_owned(),
                );
                push_unique_str(&mut seen_paths, rel_md.to_string_lossy().into_owned());
            }
        }

        let mut matched_id: Option<i64> = None;

        // 1. Buscar por ruta exacta en BD
        for candidate_str in &seen_paths {
            if let Ok(Some(id)) = find_song_id_by_path(&conn, candidate_str) {
                matched_id = Some(id);
                break;
            }
        }

        // 2. Si no está en BD pero existe en disco, leer metadatos e insertar
        if matched_id.is_none() {
            for candidate_str in &seen_paths {
                let candidate_path = Path::new(candidate_str);
                if candidate_path.exists() && candidate_path.is_file() {
                    if let Some(meta) = read_metadata(candidate_path) {
                        let input = UpsertSongInput::from_metadata(&meta);
                        if let Ok(new_id) = upsert_one(&conn, &input) {
                            matched_id = Some(new_id);
                            break;
                        }
                    }
                }
            }
        }

        // 3. Fallback: coincidencia por nombre de archivo y sufijo de carpetas
        if matched_id.is_none() {
            if let Some(fname) = p.file_name().and_then(|n| n.to_str()) {
                if let Some(candidates) = by_filename.get(&fname.to_lowercase()) {
                    if !candidates.is_empty() {
                        let mut best_id = candidates[0].0;
                        if p.components().count() > 1 {
                            for (cid, cpath) in candidates {
                                if suffix_parts_match(p, Path::new(cpath)) {
                                    best_id = *cid;
                                    break;
                                }
                            }
                        }
                        matched_id = Some(best_id);
                    }
                }
            }
        }

        if let Some(sid) = matched_id {
            song_ids.push(sid);
        }
    }

    // Generar nombre único para la playlist
    let base_name = m3u8_path
        .file_stem()
        .and_then(|s| s.to_str())
        .unwrap_or("Playlist")
        .to_string();
    let existing_names: HashSet<String> = fetch_playlists(&conn)
        .map_err(|e| PyRuntimeError::new_err(e.to_string()))?
        .into_iter()
        .map(|pl| pl.name)
        .collect();

    let mut final_name = base_name.clone();
    let mut counter = 1usize;
    while existing_names.contains(&final_name) {
        final_name = format!("{} ({})", base_name, counter);
        counter += 1;
    }

    let now = now_secs();
    conn.execute(
        "INSERT INTO playlists (name, created_at, modified_at) VALUES (?1, ?2, ?3)",
        params![final_name, now, now],
    )
    .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
    let playlist_id = conn.last_insert_rowid();

    let mut next_pos = 0i64;
    let mut inserted_set: HashSet<i64> = HashSet::new();
    for sid in song_ids {
        if inserted_set.insert(sid) {
            let _ = conn.execute(
                "INSERT OR IGNORE INTO playlists_songs (playlist_id, song_id, position) VALUES (?1, ?2, ?3)",
                params![playlist_id, sid, next_pos],
            );
            next_pos += 1;
        }
    }

    Ok(final_name)
}

pub fn export_m3u8_native(
    db_path: &Path,
    playlist_id: i64,
    target_path: &Path,
    also_export_pls: bool,
) -> PyResult<()> {
    let conn = open_configured_connection(db_path)
        .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;

    let playlists = fetch_playlists(&conn)
        .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
    let playlist = playlists
        .into_iter()
        .find(|p| p.id == playlist_id)
        .ok_or_else(|| {
            PyValueError::new_err(format!(
                "Playlist ID {} no encontrada en la base de datos.",
                playlist_id
            ))
        })?;

    let mut songs: Vec<SongRecord> = Vec::with_capacity(playlist.song_ids.len());
    {
        let mut stmt = conn
            .prepare("SELECT * FROM songs WHERE id = ?1")
            .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
        for sid in &playlist.song_ids {
            let mut rows = stmt
                .query(params![sid])
                .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
            if let Some(r) = rows
                .next()
                .map_err(|e| PyRuntimeError::new_err(e.to_string()))?
            {
                songs.push(
                    row_to_song(r).map_err(|e| PyRuntimeError::new_err(e.to_string()))?,
                );
            }
        }
    }

    let mut m3u8_lines = Vec::with_capacity(songs.len() * 2 + 1);
    m3u8_lines.push("#EXTM3U".to_string());
    for s in &songs {
        let dur = if s.duration > 0.0 {
            s.duration as i64
        } else {
            -1
        };
        let artist = if s.artist.is_empty() {
            "Artista Desconocido"
        } else {
            &s.artist
        };
        let title = if s.title.is_empty() {
            "Título Desconocido"
        } else {
            &s.title
        };
        m3u8_lines.push(format!("#EXTINF:{},{} - {}", dur, artist, title));
        m3u8_lines.push(s.filepath.clone());
    }

    if let Some(parent) = target_path.parent() {
        if !parent.as_os_str().is_empty() {
            fs::create_dir_all(parent)
                .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
        }
    }
    fs::write(target_path, format!("{}\n", m3u8_lines.join("\n")))
        .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;

    if also_export_pls {
        let pls_path = target_path.with_extension("pls");
        let mut pls_lines = Vec::with_capacity(songs.len() * 3 + 3);
        pls_lines.push("[playlist]".to_string());
        pls_lines.push(format!("NumberOfEntries={}", songs.len()));
        for (idx, s) in songs.iter().enumerate() {
            let n = idx + 1;
            let dur = if s.duration > 0.0 {
                s.duration as i64
            } else {
                -1
            };
            let artist = if s.artist.is_empty() {
                "Artista Desconocido"
            } else {
                &s.artist
            };
            let title = if s.title.is_empty() {
                "Título Desconocido"
            } else {
                &s.title
            };
            pls_lines.push(format!("File{}={}", n, s.filepath));
            pls_lines.push(format!("Title{}={} - {}", n, artist, title));
            pls_lines.push(format!("Length{}={}", n, dur));
        }
        pls_lines.push("Version=2".to_string());
        fs::write(pls_path, format!("{}\n", pls_lines.join("\n")))
            .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
    }

    Ok(())
}
