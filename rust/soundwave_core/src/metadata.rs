use std::fs;
use std::path::Path;
use std::time::UNIX_EPOCH;

use lofty::prelude::*;
use lofty::probe::Probe;

const MUSIC_EXTENSIONS: &[&str] = &[
    "mp3", "flac", "ogg", "opus", "m4a", "mp4", "wav", "wma", "aac", "aiff", "ape", "dsf",
];

const IGNORE_DIRS: &[&str] = &[
    "music",
    "musica",
    "downloads",
    "descargas",
    "documents",
    "documentos",
    "desktop",
    "escritorio",
    "temp",
    "tmp",
    "user",
    "home",
    "media",
    "mnt",
    "run",
];

#[derive(Debug, Clone)]
pub struct SongMetadata {
    pub filepath: String,
    pub title: String,
    pub artist: String,
    pub album: String,
    pub album_artist: String,
    pub track_number: u32,
    pub disc_number: u32,
    pub duration: f64,
    pub genre: String,
    pub year: u32,
    pub composer: String,
    pub has_embedded_art: bool,
    pub art_mime: String,
    pub file_size: u64,
    pub modified_at: f64,
    pub added_at: f64,
    pub replaygain_track_gain: f64,
    pub replaygain_album_gain: f64,
}

pub fn is_music_file(path: &Path) -> bool {
    path.extension()
        .and_then(|ext| ext.to_str())
        .map(|ext| {
            let lower = ext.to_ascii_lowercase();
            MUSIC_EXTENSIONS.contains(&lower.as_str())
        })
        .unwrap_or(false)
}

pub fn parse_gain(raw: &str) -> f64 {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return 0.0;
    }
    let cleaned = trimmed
        .to_ascii_lowercase()
        .replace("db", "")
        .trim()
        .to_string();
    cleaned.parse::<f64>().unwrap_or(0.0)
}

fn strip_track_prefix(s: &str) -> &str {
    let bytes = s.as_bytes();
    let mut i = 0;
    while i < bytes.len() && bytes[i].is_ascii_digit() {
        i += 1;
    }
    if i == 0 {
        return s.trim();
    }
    let sep_start = i;
    while i < bytes.len()
        && (bytes[i].is_ascii_whitespace()
            || bytes[i] == b'.'
            || bytes[i] == b'_'
            || bytes[i] == b'-')
    {
        i += 1;
    }
    if i > sep_start {
        s[i..].trim()
    } else {
        s.trim()
    }
}

fn parse_year_prefix(raw: &str) -> u32 {
    let trimmed = raw.trim();
    let digits: String = trimmed.chars().take_while(|c| c.is_ascii_digit()).collect();
    if digits.len() >= 4 {
        digits[..4].parse::<u32>().unwrap_or(0)
    } else {
        digits.parse::<u32>().unwrap_or(0)
    }
}

fn is_ignored_dir(name: &str) -> bool {
    if name.chars().count() <= 1 {
        return true;
    }
    let lower = name.to_lowercase();
    IGNORE_DIRS.contains(&lower.as_str())
}

pub fn read_metadata(path: &Path) -> Option<SongMetadata> {
    if !path.exists() {
        return None;
    }

    let fs_meta = fs::metadata(path).ok()?;
    let resolved = fs::canonicalize(path).unwrap_or_else(|_| path.to_path_buf());

    let tagged_file = Probe::open(&resolved).ok()?.read().ok()?;
    let properties = tagged_file.properties();

    let modified_at = fs_meta
        .modified()
        .ok()
        .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0);

    let mut meta = SongMetadata {
        filepath: resolved.to_string_lossy().into_owned(),
        title: String::new(),
        artist: String::new(),
        album: String::new(),
        album_artist: String::new(),
        track_number: 0,
        disc_number: 1,
        duration: properties.duration().as_secs() as f64,
        genre: String::new(),
        year: 0,
        composer: String::new(),
        has_embedded_art: false,
        art_mime: String::new(),
        file_size: fs_meta.len(),
        modified_at,
        added_at: modified_at,
        replaygain_track_gain: 0.0,
        replaygain_album_gain: 0.0,
    };

    if let Some(tag) = tagged_file
        .primary_tag()
        .or_else(|| tagged_file.first_tag())
    {
        if let Some(t) = tag.title() {
            meta.title = t.trim().to_string();
        }
        if let Some(a) = tag.artist() {
            meta.artist = a.trim().to_string();
        }
        if let Some(al) = tag.album() {
            meta.album = al.trim().to_string();
        }
        if let Some(g) = tag.genre() {
            meta.genre = g.trim().to_string();
        }
        if let Some(tr) = tag.track() {
            meta.track_number = tr;
        }
        if let Some(d) = tag.disk() {
            if d > 0 {
                meta.disc_number = d;
            }
        }
        if let Some(y) = tag.year() {
            meta.year = y;
        } else if let Some(date_str) = tag
            .get_string(&ItemKey::RecordingDate)
            .or_else(|| tag.get_string(&ItemKey::OriginalReleaseDate))
        {
            meta.year = parse_year_prefix(date_str);
        }

        if let Some(aa) = tag.get_string(&ItemKey::AlbumArtist) {
            meta.album_artist = aa.trim().to_string();
        }
        if let Some(comp) = tag.get_string(&ItemKey::Composer) {
            meta.composer = comp.trim().to_string();
        }
        if let Some(rg_track) = tag.get_string(&ItemKey::ReplayGainTrackGain) {
            meta.replaygain_track_gain = parse_gain(rg_track);
        }
        if let Some(rg_album) = tag.get_string(&ItemKey::ReplayGainAlbumGain) {
            meta.replaygain_album_gain = parse_gain(rg_album);
        }

        if let Some(pic) = tag.pictures().first() {
            meta.has_embedded_art = true;
            meta.art_mime = pic
                .mime_type()
                .map(|m| m.as_str().to_string())
                .unwrap_or_else(|| "image/jpeg".to_string());
        }
    }

    // Heurística de respaldo por nombre de archivo si faltan título o artista
    if meta.title.is_empty() || meta.artist.is_empty() {
        if let Some(stem) = resolved.file_stem().and_then(|s| s.to_str()) {
            let (mut guessed_artist, raw_title) = if let Some((a, t)) = stem.split_once(" - ") {
                (a.trim(), t.trim())
            } else if let Some((a, t)) = stem.split_once('-') {
                (a.trim(), t.trim())
            } else {
                ("", stem.trim())
            };

            if !guessed_artist.is_empty() && guessed_artist.bytes().all(|b| b.is_ascii_digit()) {
                if meta.track_number == 0 {
                    meta.track_number = guessed_artist.parse::<u32>().unwrap_or(0);
                }
                guessed_artist = "";
            }

            let cleaned_title = strip_track_prefix(raw_title);
            if meta.title.is_empty() && !cleaned_title.is_empty() {
                meta.title = cleaned_title.to_string();
            }
            if meta.artist.is_empty() && !guessed_artist.is_empty() {
                meta.artist = guessed_artist.to_string();
            }
        }
    }

    // Heurística de respaldo por jerarquía de carpetas (.../Artista/Álbum/Canción)
    let parent = resolved.parent();
    let grandparent = parent.and_then(|p| p.parent());

    let parent_name = parent
        .and_then(|p| p.file_name())
        .and_then(|n| n.to_str())
        .map(str::trim)
        .unwrap_or("");
    let gparent_name = grandparent
        .and_then(|p| p.file_name())
        .and_then(|n| n.to_str())
        .map(str::trim)
        .unwrap_or("");

    if !gparent_name.is_empty() && !is_ignored_dir(gparent_name) {
        if meta.artist.is_empty() {
            meta.artist = gparent_name.to_string();
        }
        if meta.album.is_empty() && !parent_name.is_empty() && !is_ignored_dir(parent_name) {
            meta.album = parent_name.to_string();
        }
    } else if !parent_name.is_empty() && !is_ignored_dir(parent_name) {
        if let Some((a, al)) = parent_name.split_once(" - ") {
            if meta.artist.is_empty() {
                meta.artist = a.trim().to_string();
            }
            if meta.album.is_empty() {
                meta.album = al.trim().to_string();
            }
        } else if meta.artist.is_empty() {
            meta.artist = parent_name.to_string();
        }
    }

    Some(meta)
}

pub fn extract_embedded_art(path: &Path) -> Option<Vec<u8>> {
    if !path.exists() {
        return None;
    }
    let tagged_file = Probe::open(path).ok()?.read().ok()?;
    for tag in tagged_file.tags() {
        if let Some(pic) = tag.pictures().first() {
            return Some(pic.data().to_vec());
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_parse_gain() {
        assert!((parse_gain("-6.2 dB") - (-6.2)).abs() < 1e-6);
        assert!((parse_gain("1.5db") - 1.5).abs() < 1e-6);
        assert_eq!(parse_gain(""), 0.0);
        assert_eq!(parse_gain("invalid"), 0.0);
    }

    #[test]
    fn test_strip_track_prefix() {
        assert_eq!(strip_track_prefix("01 - Song Title"), "Song Title");
        assert_eq!(strip_track_prefix("12. Another Track"), "Another Track");
        assert_eq!(strip_track_prefix("1984"), "1984");
    }
}
