use std::collections::HashMap;
use std::fs;
use std::path::Path;
use std::time::Duration;

use base64::engine::general_purpose::STANDARD as BASE64_STD;
use base64::Engine;
use rusqlite::{params, Connection};
use serde::{Deserialize, Serialize};

use crate::database::{fetch_playlists, now_secs, open_configured_connection};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SyncSongEntry {
    #[serde(default)]
    pub filepath: String,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub artist: String,
    #[serde(default)]
    pub album: String,
    #[serde(default)]
    pub play_count: i64,
    #[serde(default)]
    pub rating: i64,
    #[serde(default)]
    pub last_played: Option<f64>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SyncPlaylistSongRef {
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub artist: String,
    #[serde(default)]
    pub album: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SyncPlaylistEntry {
    #[serde(default)]
    pub name: String,
    #[serde(default)]
    pub songs: Vec<SyncPlaylistSongRef>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SyncPayload {
    #[serde(default = "default_version")]
    pub version: u32,
    #[serde(default)]
    pub exported_at: f64,
    #[serde(default)]
    pub songs: Vec<SyncSongEntry>,
    #[serde(default)]
    pub playlists: Vec<SyncPlaylistEntry>,
}

fn default_version() -> u32 {
    1
}

fn export_from_conn(conn: &Connection) -> Result<SyncPayload, String> {
    let mut stmt = conn
        .prepare(
            "SELECT filepath, title, artist, album, play_count, rating, last_played FROM songs",
        )
        .map_err(|e| e.to_string())?;

    let songs: Vec<SyncSongEntry> = stmt
        .query_map([], |r| {
            Ok(SyncSongEntry {
                filepath: r.get::<_, Option<String>>(0)?.unwrap_or_default(),
                title: r.get::<_, Option<String>>(1)?.unwrap_or_default(),
                artist: r.get::<_, Option<String>>(2)?.unwrap_or_default(),
                album: r.get::<_, Option<String>>(3)?.unwrap_or_default(),
                play_count: r.get::<_, Option<i64>>(4)?.unwrap_or(0),
                rating: r.get::<_, Option<i64>>(5)?.unwrap_or(0),
                last_played: r.get::<_, Option<f64>>(6)?,
            })
        })
        .map_err(|e| e.to_string())?
        .collect::<rusqlite::Result<Vec<_>>>()
        .map_err(|e| e.to_string())?;

    let playlists = fetch_playlists(conn).map_err(|e| e.to_string())?;
    let mut song_lookup = conn
        .prepare("SELECT title, artist, album FROM songs WHERE id = ?1")
        .map_err(|e| e.to_string())?;

    let mut exported_playlists = Vec::with_capacity(playlists.len());
    for pl in playlists {
        let mut pl_songs = Vec::with_capacity(pl.song_ids.len());
        for sid in pl.song_ids {
            let mut rows = song_lookup.query(params![sid]).map_err(|e| e.to_string())?;
            if let Some(row) = rows.next().map_err(|e| e.to_string())? {
                pl_songs.push(SyncPlaylistSongRef {
                    title: row.get::<_, Option<String>>(0).unwrap_or(None).unwrap_or_default(),
                    artist: row.get::<_, Option<String>>(1).unwrap_or(None).unwrap_or_default(),
                    album: row.get::<_, Option<String>>(2).unwrap_or(None).unwrap_or_default(),
                });
            }
        }
        exported_playlists.push(SyncPlaylistEntry {
            name: pl.name,
            songs: pl_songs,
        });
    }

    Ok(SyncPayload {
        version: 1,
        exported_at: now_secs(),
        songs,
        playlists: exported_playlists,
    })
}

#[derive(Clone)]
struct LocalSongSnap {
    id: i64,
    play_count: i64,
    rating: i64,
    last_played: Option<f64>,
}

fn import_into_conn(conn: &mut Connection, payload: &SyncPayload) -> Result<(), String> {
    let mut match_map: HashMap<(String, String, String), LocalSongSnap> = HashMap::new();
    let mut path_map: HashMap<String, LocalSongSnap> = HashMap::new();

    {
        let mut stmt = conn
            .prepare(
                "SELECT id, filepath, title, artist, album, play_count, rating, last_played FROM songs",
            )
            .map_err(|e| e.to_string())?;
        let rows = stmt
            .query_map([], |r| {
                Ok((
                    r.get::<_, i64>(0)?,
                    r.get::<_, Option<String>>(1)?.unwrap_or_default(),
                    r.get::<_, Option<String>>(2)?.unwrap_or_default(),
                    r.get::<_, Option<String>>(3)?.unwrap_or_default(),
                    r.get::<_, Option<String>>(4)?.unwrap_or_default(),
                    r.get::<_, Option<i64>>(5)?.unwrap_or(0),
                    r.get::<_, Option<i64>>(6)?.unwrap_or(0),
                    r.get::<_, Option<f64>>(7)?,
                ))
            })
            .map_err(|e| e.to_string())?;

        for row in rows {
            let (id, filepath, title, artist, album, play_count, rating, last_played) =
                row.map_err(|e| e.to_string())?;
            let snap = LocalSongSnap {
                id,
                play_count,
                rating,
                last_played,
            };
            let t = title.trim().to_lowercase();
            let a = artist.trim().to_lowercase();
            let al = album.trim().to_lowercase();
            if !t.is_empty() || !a.is_empty() {
                match_map.insert((t, a, al), snap.clone());
            }
            if !filepath.is_empty() {
                if let Some(fname) = Path::new(&filepath).file_name().and_then(|n| n.to_str()) {
                    path_map.insert(fname.to_lowercase(), snap);
                }
            }
        }
    }

    {
        let tx = conn.transaction().map_err(|e| e.to_string())?;
        {
            let mut upd = tx
                .prepare(
                    "UPDATE songs SET rating = ?1, play_count = ?2, last_played = ?3 WHERE id = ?4",
                )
                .map_err(|e| e.to_string())?;

            for s in &payload.songs {
                let key = (
                    s.title.trim().to_lowercase(),
                    s.artist.trim().to_lowercase(),
                    s.album.trim().to_lowercase(),
                );
                let mut matched: Option<&LocalSongSnap> = None;
                if !key.0.is_empty() || !key.1.is_empty() {
                    matched = match_map.get(&key);
                }
                if matched.is_none() && !s.filepath.is_empty() {
                    if let Some(fname) = Path::new(&s.filepath).file_name().and_then(|n| n.to_str())
                    {
                        matched = path_map.get(&fname.to_lowercase());
                    }
                }

                if let Some(local) = matched {
                    let new_rating = local.rating.max(s.rating).clamp(0, 5);
                    let new_plays = local.play_count.max(s.play_count);
                    let new_last_played = match (local.last_played, s.last_played) {
                        (Some(a), Some(b)) => Some(a.max(b)),
                        (Some(a), None) => Some(a),
                        (None, Some(b)) => Some(b),
                        (None, None) => None,
                    };
                    upd.execute(params![new_rating, new_plays, new_last_played, local.id])
                        .map_err(|e| e.to_string())?;
                }
            }
        }
        tx.commit().map_err(|e| e.to_string())?;
    }

    // Reconstruir y fusionar playlists
    let existing = fetch_playlists(conn).map_err(|e| e.to_string())?;
    let mut existing_by_name: HashMap<String, (i64, Vec<i64>)> = existing
        .into_iter()
        .map(|pl| (pl.name, (pl.id, pl.song_ids)))
        .collect();

    let now = now_secs();
    for pl in &payload.playlists {
        if pl.name.is_empty() {
            continue;
        }

        let mut resolved_ids: Vec<i64> = Vec::new();
        for s_ref in &pl.songs {
            let key = (
                s_ref.title.trim().to_lowercase(),
                s_ref.artist.trim().to_lowercase(),
                s_ref.album.trim().to_lowercase(),
            );
            if let Some(snap) = match_map.get(&key) {
                resolved_ids.push(snap.id);
            }
        }

        if resolved_ids.is_empty() {
            continue;
        }

        if let Some((pl_id, current_ids)) = existing_by_name.get_mut(&pl.name) {
            for sid in resolved_ids {
                if !current_ids.contains(&sid) {
                    current_ids.push(sid);
                }
            }
            let tx = conn.transaction().map_err(|e| e.to_string())?;
            tx.execute(
                "DELETE FROM playlists_songs WHERE playlist_id = ?1",
                params![*pl_id],
            )
            .map_err(|e| e.to_string())?;
            for (pos, sid) in current_ids.iter().enumerate() {
                tx.execute(
                    "INSERT OR IGNORE INTO playlists_songs (playlist_id, song_id, position) VALUES (?1, ?2, ?3)",
                    params![*pl_id, *sid, pos as i64],
                )
                .map_err(|e| e.to_string())?;
            }
            tx.execute(
                "UPDATE playlists SET modified_at = ?1 WHERE id = ?2",
                params![now, *pl_id],
            )
            .map_err(|e| e.to_string())?;
            tx.commit().map_err(|e| e.to_string())?;
        } else {
            conn.execute(
                "INSERT INTO playlists (name, created_at, modified_at) VALUES (?1, ?2, ?3)",
                params![pl.name, now, now],
            )
            .map_err(|e| e.to_string())?;
            let pl_id = conn.last_insert_rowid();
            let mut deduped = Vec::new();
            for sid in resolved_ids {
                if !deduped.contains(&sid) {
                    let pos = deduped.len() as i64;
                    let _ = conn.execute(
                        "INSERT OR IGNORE INTO playlists_songs (playlist_id, song_id, position) VALUES (?1, ?2, ?3)",
                        params![pl_id, sid, pos],
                    );
                    deduped.push(sid);
                }
            }
            existing_by_name.insert(pl.name.clone(), (pl_id, deduped));
        }
    }

    Ok(())
}

pub fn export_library_json(db_path: &Path) -> Result<String, String> {
    let conn = open_configured_connection(db_path).map_err(|e| e.to_string())?;
    let payload = export_from_conn(&conn)?;
    serde_json::to_string_pretty(&payload).map_err(|e| e.to_string())
}

pub fn import_library_json(db_path: &Path, json_str: &str) -> Result<(), String> {
    let raw_val: serde_json::Value = serde_json::from_str(json_str).map_err(|e| e.to_string())?;
    if !raw_val.is_object() || raw_val.get("songs").is_none() {
        return Ok(());
    }
    let payload: SyncPayload = serde_json::from_value(raw_val).map_err(|e| e.to_string())?;
    let mut conn = open_configured_connection(db_path).map_err(|e| e.to_string())?;
    import_into_conn(&mut conn, &payload)
}

pub fn sync_local_folder(db_path: &Path, folder_path: &Path) -> Result<bool, String> {
    if !folder_path.exists() || !folder_path.is_dir() {
        eprintln!(
            "[Sync] Carpeta local '{}' no existe o no es un directorio.",
            folder_path.display()
        );
        return Ok(false);
    }

    let sync_file = folder_path.join("soundwave_sync.json");
    let mut conn = open_configured_connection(db_path).map_err(|e| e.to_string())?;

    if sync_file.exists() {
        let content = fs::read_to_string(&sync_file).map_err(|e| e.to_string())?;
        let raw_val: serde_json::Value =
            serde_json::from_str(&content).map_err(|e| e.to_string())?;
        if raw_val.is_object() && raw_val.get("songs").is_some() {
            let payload: SyncPayload =
                serde_json::from_value(raw_val).map_err(|e| e.to_string())?;
            import_into_conn(&mut conn, &payload)?;
            println!(
                "[Sync] Datos importados exitosamente desde '{}'.",
                sync_file.display()
            );
        }
    }

    let exported = export_from_conn(&conn)?;
    let pretty = serde_json::to_string_pretty(&exported).map_err(|e| e.to_string())?;
    fs::write(&sync_file, pretty).map_err(|e| e.to_string())?;
    println!(
        "[Sync] Datos exportados exitosamente a '{}'.",
        sync_file.display()
    );
    Ok(true)
}

fn build_basic_auth_header(username: &str, password: &str) -> Option<String> {
    if username.is_empty() {
        None
    } else {
        let token = BASE64_STD.encode(format!("{}:{}", username, password));
        Some(format!("Basic {}", token))
    }
}

pub fn sync_webdav(
    db_path: &Path,
    webdav_url: &str,
    username: &str,
    password: &str,
    remote_filename: &str,
) -> Result<bool, String> {
    let url = format!("{}/{}", webdav_url.trim_end_matches('/'), remote_filename);
    let auth_header = build_basic_auth_header(username, password);
    let agent = ureq::AgentBuilder::new()
        .timeout(Duration::from_secs(15))
        .build();

    let mut get_req = agent.get(&url);
    if let Some(ref auth) = auth_header {
        get_req = get_req.set("Authorization", auth);
    }

    let remote_payload: Option<SyncPayload> = match get_req.call() {
        Ok(resp) => {
            let val: serde_json::Value = resp.into_json().map_err(|e| e.to_string())?;
            println!("[Sync] Datos remotos descargados exitosamente desde WebDAV.");
            if val.is_object() && val.get("songs").is_some() {
                Some(serde_json::from_value(val).map_err(|e| e.to_string())?)
            } else {
                None
            }
        }
        Err(ureq::Error::Status(404, _)) => {
            println!(
                "[Sync] Archivo remoto no encontrado en WebDAV. Se creará en el paso de subida."
            );
            None
        }
        Err(ureq::Error::Status(code, _)) => {
            eprintln!(
                "[Sync] Fallo en la descarga desde WebDAV con código de estado {}.",
                code
            );
            return Ok(false);
        }
        Err(e) => {
            eprintln!("[Sync] Excepción al descargar de WebDAV: {}", e);
            return Ok(false);
        }
    };

    let mut conn = open_configured_connection(db_path).map_err(|e| e.to_string())?;
    if let Some(ref payload) = remote_payload {
        import_into_conn(&mut conn, payload)?;
        println!("[Sync] Datos de WebDAV combinados con la biblioteca local.");
    }

    let exported = export_from_conn(&conn)?;
    let body_bytes = serde_json::to_vec_pretty(&exported).map_err(|e| e.to_string())?;

    let mut put_req = agent.put(&url).set("Content-Type", "application/json");
    if let Some(ref auth) = auth_header {
        put_req = put_req.set("Authorization", auth);
    }

    match put_req.send_bytes(&body_bytes) {
        Ok(resp) if matches!(resp.status(), 200 | 201 | 204) => {
            println!("[Sync] Datos combinados subidos con éxito a WebDAV.");
            Ok(true)
        }
        Ok(resp) => {
            eprintln!(
                "[Sync] Fallo al subir a WebDAV con código de estado {}.",
                resp.status()
            );
            Ok(false)
        }
        Err(e) => {
            eprintln!("[Sync] Excepción al subir a WebDAV: {}", e);
            Ok(false)
        }
    }
}
