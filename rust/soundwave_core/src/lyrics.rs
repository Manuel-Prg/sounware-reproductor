use std::fs;
use std::path::Path;
use std::time::{Duration, UNIX_EPOCH};

use lofty::prelude::*;
use lofty::probe::Probe;
use md5::{Digest, Md5};

const LRCLIB_BASE: &str = "https://lrclib.net/api";
const USER_AGENT: &str = "Soundwave/1.0 (https://github.com/Manuel-Prg/soundwave)";

fn md5_hex(input: &str) -> String {
    let mut hasher = Md5::new();
    hasher.update(input.as_bytes());
    format!("{:x}", hasher.finalize())
}

fn subseconds_to_ms(cs_str: &str) -> i64 {
    let digits = cs_str.len();
    if digits == 0 {
        return 0;
    }
    if digits == 1 {
        return cs_str.parse::<i64>().unwrap_or(0) * 100;
    }
    if digits == 2 {
        return cs_str.parse::<i64>().unwrap_or(0) * 10;
    }
    if digits == 3 {
        return cs_str.parse::<i64>().unwrap_or(0);
    }
    cs_str
        .get(..3)
        .and_then(|s| s.parse::<i64>().ok())
        .unwrap_or(0)
}

fn has_offset_prefix(s: &str) -> bool {
    s.get(..8)
        .is_some_and(|prefix| prefix.eq_ignore_ascii_case("[offset:"))
}

fn parse_offset_tag(text: &str) -> i64 {
    for line in text.lines() {
        let trimmed = line.trim();
        if has_offset_prefix(trimmed) {
            if let Some(rest) = trimmed.get(8..) {
                if let Some(end_idx) = rest.find(']') {
                    let inner = rest[..end_idx].trim();
                    if let Ok(val) = inner.parse::<i64>() {
                        return val;
                    }
                }
            }
        }
    }
    0
}

/// Extrae todos los tags `[mm:ss.xx]` o `[mm:ss:xxx]` al inicio/interior de una línea
/// y devuelve `(lista_de_timestamps_sin_offset_ms, texto_limpio)`.
fn extract_time_tags(line: &str) -> (Vec<i64>, String) {
    let bytes = line.as_bytes();
    let mut i = 0;
    let mut timestamps = Vec::new();
    let mut clean = String::new();

    while i < bytes.len() {
        if bytes[i] == b'[' {
            if let Some(rel_end) = line[i + 1..].find(']') {
                let end = i + 1 + rel_end;
                let inside = &line[i + 1..end];
                if let Some(ms) = try_parse_time_tag(inside) {
                    timestamps.push(ms);
                    i = end + 1;
                    continue;
                }
            }
        }
        if let Some(ch) = line[i..].chars().next() {
            clean.push(ch);
            i += ch.len_utf8();
        } else {
            break;
        }
    }

    (timestamps, strip_enhanced_lrc_tags(clean.trim()))
}

/// Limpia etiquetas palabra-por-palabra de Enhanced LRC (`<00:08.736>`) y prefijos `v1:` / `bg:`.
fn strip_enhanced_lrc_tags(input: &str) -> String {
    let bytes = input.as_bytes();
    let mut i = 0;
    let mut out = String::with_capacity(input.len());

    while i < bytes.len() {
        if bytes[i] == b'<' {
            if let Some(rel_end) = input[i + 1..].find('>') {
                let end = i + 1 + rel_end;
                let inside = &input[i + 1..end];
                if is_inline_timestamp(inside) {
                    i = end + 1;
                    continue;
                }
            }
        }
        if let Some(ch) = input[i..].chars().next() {
            out.push(ch);
            i += ch.len_utf8();
        } else {
            break;
        }
    }

    let trimmed = out.trim();
    if let Some(colon) = trimmed.find(':') {
        let prefix = trimmed[..colon].trim();
        let is_voice_prefix = prefix.eq_ignore_ascii_case("bg")
            || (prefix.len() >= 2
                && (prefix.starts_with('v') || prefix.starts_with('V'))
                && prefix[1..].bytes().all(|b| b.is_ascii_digit()));
        if is_voice_prefix {
            return trimmed[colon + 1..].trim().to_string();
        }
    }
    trimmed.to_string()
}

fn is_inline_timestamp(inside: &str) -> bool {
    let Some(colon) = inside.find(':') else {
        return false;
    };
    let mins = &inside[..colon];
    let rest = &inside[colon + 1..];
    if mins.is_empty() || !mins.bytes().all(|b| b.is_ascii_digit()) {
        return false;
    }
    rest.bytes()
        .all(|b| b.is_ascii_digit() || b == b'.' || b == b':')
        && !rest.is_empty()
}

fn try_parse_time_tag(inside: &str) -> Option<i64> {
    let colon_pos = inside.find(':')?;
    let min_str = &inside[..colon_pos];
    if min_str.is_empty() || !min_str.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let rest = &inside[colon_pos + 1..];
    let sep_pos = rest.find(|c| c == '.' || c == ':')?;
    let sec_str = &rest[..sep_pos];
    let frac_str = &rest[sep_pos + 1..];
    if sec_str.is_empty()
        || frac_str.is_empty()
        || !sec_str.bytes().all(|b| b.is_ascii_digit())
        || !frac_str.bytes().all(|b| b.is_ascii_digit())
    {
        return None;
    }

    let mins = min_str.parse::<i64>().ok()?;
    let secs = sec_str.parse::<i64>().ok()?;
    let sub_ms = subseconds_to_ms(frac_str);
    Some(mins * 60_000 + secs * 1_000 + sub_ms)
}

fn starts_with_metadata_tag(line: &str) -> bool {
    if let Some(after_bracket) = line.strip_prefix('[') {
        if let Some((prefix, _)) = after_bracket.split_once(':') {
            return !prefix.is_empty() && prefix.chars().all(|c| c.is_alphanumeric() || c == '_');
        }
    }
    false
}

pub fn parse_lrc_text(text: &str) -> Option<Vec<(i64, String)>> {
    let global_offset = parse_offset_tag(text);
    let mut synced: Vec<(i64, String)> = Vec::new();

    for raw_line in text.lines() {
        let trimmed = raw_line.trim();
        if trimmed.is_empty() || has_offset_prefix(trimmed) {
            continue;
        }

        let (tags, lyric_text) = extract_time_tags(trimmed);
        if !tags.is_empty() && !lyric_text.is_empty() {
            for ts in tags {
                let adjusted = (ts + global_offset).max(0);
                synced.push((adjusted, lyric_text.clone()));
            }
        }
    }

    if !synced.is_empty() {
        synced.sort_by_key(|(ts, _)| *ts);
        return Some(synced);
    }

    let mut unsynced: Vec<(i64, String)> = Vec::new();
    for raw_line in text.lines() {
        let trimmed = raw_line.trim();
        if !trimmed.is_empty() && !starts_with_metadata_tag(trimmed) {
            unsynced.push((0, trimmed.to_string()));
        }
    }

    if unsynced.is_empty() {
        None
    } else {
        Some(unsynced)
    }
}

pub fn parse_lrc_file(path: &Path) -> Option<Vec<(i64, String)>> {
    if !path.exists() {
        return None;
    }
    let bytes = fs::read(path).ok()?;
    let text = String::from_utf8_lossy(&bytes);
    parse_lrc_text(&text)
}

pub fn search_lrc_file(song_path: &Path) -> Option<Vec<(i64, String)>> {
    if !song_path.exists() {
        return None;
    }
    let exact = song_path.with_extension("lrc");
    if exact.exists() {
        return parse_lrc_file(&exact);
    }

    let parent = song_path.parent()?;
    let stem_lower = song_path.file_stem()?.to_str()?.to_lowercase();
    let entries = fs::read_dir(parent).ok()?;
    for entry in entries.flatten() {
        let p = entry.path();
        let is_lrc = p
            .extension()
            .and_then(|e| e.to_str())
            .map(|e| e.eq_ignore_ascii_case("lrc"))
            .unwrap_or(false);
        if is_lrc {
            if let Some(cand_stem) = p.file_stem().and_then(|s| s.to_str()) {
                if cand_stem.to_lowercase().contains(&stem_lower) {
                    return parse_lrc_file(&p);
                }
            }
        }
    }
    None
}

pub fn extract_embedded_lyrics(path: &Path) -> Option<Vec<(i64, String)>> {
    if !path.exists() {
        return None;
    }
    let tagged = Probe::open(path).ok()?.read().ok()?;
    for tag in tagged.tags() {
        if let Some(raw) = tag.get_string(&ItemKey::Lyrics) {
            if !raw.trim().is_empty() {
                if let Some(parsed) = parse_lrc_text(raw) {
                    return Some(parsed);
                }
            }
        }
        for item in tag.items() {
            if let ItemKey::Unknown(k) = item.key() {
                if k.eq_ignore_ascii_case("UNSYNCEDLYRICS") || k.eq_ignore_ascii_case("LYRICS") {
                    if let Some(txt) = item.value().text() {
                        if !txt.trim().is_empty() {
                            if let Some(parsed) = parse_lrc_text(txt) {
                                return Some(parsed);
                            }
                        }
                    }
                }
            }
        }
    }
    None
}

pub fn compute_cache_key(artist: &str, title: &str, song_path: Option<&Path>) -> String {
    if let Some(p) = song_path {
        if p.exists() {
            let resolved = fs::canonicalize(p).unwrap_or_else(|_| p.to_path_buf());
            let mtime = fs::metadata(p)
                .ok()
                .and_then(|m| m.modified().ok())
                .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
                .map(|d| d.as_secs_f64())
                .unwrap_or(0.0);
            let raw = format!("{}_{}", resolved.display(), mtime);
            return md5_hex(&raw);
        }
    }
    let raw = format!("{}_{}", artist.trim().to_lowercase(), title.trim().to_lowercase());
    md5_hex(&raw)
}

fn clean_query_field(value: &str, fallback_filename: Option<&Path>) -> String {
    let lower = value.trim().to_lowercase();
    let is_placeholder = matches!(
        lower.as_str(),
        ""
            | "artista desconocido"
            | "álbum desconocido"
            | "unknown artist"
            | "unknown album"
            | "unknown"
    );
    if is_placeholder {
        if let Some(fp) = fallback_filename {
            if let Some(stem) = fp.file_stem().and_then(|s| s.to_str()) {
                return stem.replace('_', " ").replace('-', " ").trim().to_string();
            }
        }
        return String::new();
    }
    value.replace('_', " ").trim().to_string()
}

fn fetch_lrclib_url(url: &str) -> Result<Option<String>, u16> {
    let agent = ureq::AgentBuilder::new()
        .timeout(Duration::from_secs(8))
        .build();
    match agent.get(url).set("User-Agent", USER_AGENT).call() {
        Ok(resp) => {
            let json: serde_json::Value = resp.into_json().map_err(|_| 500u16)?;
            let raw = json
                .get("syncedLyrics")
                .and_then(|v| v.as_str())
                .filter(|s| !s.trim().is_empty())
                .or_else(|| {
                    json.get("plainLyrics")
                        .and_then(|v| v.as_str())
                        .filter(|s| !s.trim().is_empty())
                })
                .map(str::to_string);
            Ok(raw)
        }
        Err(ureq::Error::Status(code, _)) => Err(code),
        Err(_) => Err(0),
    }
}

pub fn search_lrclib(
    artist: &str,
    title: &str,
    album: &str,
    duration: i64,
    song_path: Option<&Path>,
    cache_dir: Option<&Path>,
) -> Option<Vec<(i64, String)>> {
    let clean_artist = clean_query_field(artist, None);
    let clean_title = clean_query_field(title, song_path);
    let clean_album = clean_query_field(album, None);

    if clean_title.is_empty() {
        return None;
    }

    let mut query_parts = vec![format!("track_name={}", urlencoding::encode(&clean_title))];
    if !clean_artist.is_empty() {
        query_parts.push(format!("artist_name={}", urlencoding::encode(&clean_artist)));
    }
    if !clean_album.is_empty() {
        query_parts.push(format!("album_name={}", urlencoding::encode(&clean_album)));
    }
    if duration > 0 {
        query_parts.push(format!("duration={}", duration));
    }

    let url = format!("{}/get?{}", LRCLIB_BASE, query_parts.join("&"));
    let raw_text = match fetch_lrclib_url(&url) {
        Ok(Some(txt)) => Some(txt),
        Ok(None) => None,
        Err(404) => {
            let mut fb_parts = vec![format!("track_name={}", urlencoding::encode(&clean_title))];
            if !clean_artist.is_empty() {
                fb_parts.push(format!("artist_name={}", urlencoding::encode(&clean_artist)));
            }
            let fb_url = format!("{}/get?{}", LRCLIB_BASE, fb_parts.join("&"));
            fetch_lrclib_url(&fb_url).ok().flatten()
        }
        Err(_) => None,
    }?;

    if let Some(cdir) = cache_dir {
        let key = compute_cache_key(artist, title, song_path);
        let _ = fs::create_dir_all(cdir);
        let _ = fs::write(cdir.join(format!("{}.lrc", key)), &raw_text);
    }

    parse_lrc_text(&raw_text)
}

pub fn get_lyrics_full(
    artist: &str,
    title: &str,
    album: &str,
    duration: i64,
    song_path: Option<&Path>,
    cache_dir: Option<&Path>,
) -> Option<Vec<(i64, String)>> {
    if let Some(sp) = song_path {
        if let Some(local) = search_lrc_file(sp) {
            return Some(local);
        }
        if let Some(embedded) = extract_embedded_lyrics(sp) {
            return Some(embedded);
        }
    }

    if let Some(cdir) = cache_dir {
        let key = compute_cache_key(artist, title, song_path);
        let cached_file = cdir.join(format!("{}.lrc", key));
        if let Some(cached) = parse_lrc_file(&cached_file) {
            return Some(cached);
        }
    }

    search_lrclib(artist, title, album, duration, song_path, cache_dir)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_lrc_parsing_with_offset_and_multi_tags() {
        let sample = "[offset:+100]\n[00:01.50][00:05.00]Hola mundo\n[00:03:200]Segunda linea";
        let lines = parse_lrc_text(sample).unwrap();
        assert_eq!(lines.len(), 3);
        assert_eq!(lines[0], (1600, "Hola mundo".to_string()));
        assert_eq!(lines[1], (3300, "Segunda linea".to_string()));
        assert_eq!(lines[2], (5100, "Hola mundo".to_string()));
    }

    #[test]
    fn test_enhanced_lrc_inline_word_tags_stripped() {
        let sample = "[00:08.73]v1:<00:08.736>Yeah, <00:09.03><00:09.03>we <00:09.215>lost\n[00:09.50]<00:09.507>ev<00:09.515>ery<00:09.896>thing<00:10.792>";
        let lines = parse_lrc_text(sample).unwrap();
        assert_eq!(lines[0].1, "Yeah, we lost");
        assert_eq!(lines[1].1, "everything");
    }

    #[test]
    fn test_utf8_multibyte_chars_at_byte_8_do_not_panic() {
        // 'Pequeura' / 'Acompañ...' -> 'ñ' en bytes 7..9 reproducía el panic en trimmed[..8]
        let sample = "Acompañame a estar solo\n1234567ñ texto con eñe en byte 7..9\n¿Dónde carajo está Dios?";
        let lines = parse_lrc_text(sample).unwrap();
        assert_eq!(lines.len(), 3);
        assert_eq!(lines[1].1, "1234567ñ texto con eñe en byte 7..9");
    }
}
