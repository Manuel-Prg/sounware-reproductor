import re
import json
import os
import hashlib
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path
from typing import Optional

from soundwave.core.rust_bridge import (
    is_rust_enabled,
    rust_extract_embedded_lyrics,
    rust_get_lyrics,
    rust_parse_lrc_file,
    rust_parse_lrc_text,
    rust_search_lrc_file,
    rust_search_lrclib,
)


LRCLIB_BASE = "https://lrclib.net/api"
_USER_AGENT = "Soundwave/1.0 (https://github.com/Manuel-Prg/soundwave)"
CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "soundwave" / "lyrics"

# Regex para timestamps LRC: soporta . y : como separadores sub-segundos ej: [01:23.45] o [01:23:45]
_TIME_TAG_PATTERN = re.compile(r"\[(\d+):(\d+)[\.:](\d+)\]")
_INLINE_WORD_TAG_PATTERN = re.compile(r"<\d+:\d+(?:[\.:]\d+)?>")
_SPEAKER_PREFIX_PATTERN = re.compile(r"^(?:v\d+|bg)\s*:\s*", re.IGNORECASE)
_OFFSET_PATTERN = re.compile(r"\[offset:\s*([+-]?\d+)\]", re.IGNORECASE)


class LyricsLine:
    def __init__(self, timestamp_ms: int, text: str):
        self.timestamp_ms = timestamp_ms
        self.text = text


# --- Parsing ---

def _centiseconds_to_ms(cs_str: str) -> int:
    """Convierte la parte fraccionaria de un timestamp LRC a milisegundos."""
    digits = len(cs_str)
    value = int(cs_str)
    if digits == 2:
        return value * 10       # centisegundos → ms
    elif digits == 3:
        return value            # ya son milisegundos
    else:
        return int(cs_str[:3])


def _to_lines(raw: Optional[list[tuple[int, str]]]) -> Optional[list[LyricsLine]]:
    if not raw:
        return None
    return [LyricsLine(int(ts), str(txt)) for ts, txt in raw]


def _parse_lrc_text(text: str) -> Optional[list[LyricsLine]]:
    """Parsea texto en formato LRC (sincronizado o no), soportando múltiples tags por línea y offset."""
    if is_rust_enabled():
        return _to_lines(rust_parse_lrc_text(text))
    lines = []
    global_offset = 0

    # Buscar etiqueta [offset:+/-ms] global
    offset_match = _OFFSET_PATTERN.search(text)
    if offset_match:
        try:
            global_offset = int(offset_match.group(1))
        except ValueError:
            global_offset = 0

    for line in text.splitlines():
        line_str = line.strip()
        if not line_str or line_str.startswith("[offset:"):
            continue

        # Encontrar todos los tags de tiempo en la línea (ej: [01:02.34][02:03.45]Texto)
        tags = list(_TIME_TAG_PATTERN.finditer(line_str))
        if tags:
            lyric_text = _TIME_TAG_PATTERN.sub("", line_str).strip()
            lyric_text = _INLINE_WORD_TAG_PATTERN.sub("", lyric_text).strip()
            lyric_text = _SPEAKER_PREFIX_PATTERN.sub("", lyric_text).strip()
            if lyric_text:
                for match in tags:
                    minutes, seconds, cs_str = match.groups()
                    total_ms = (
                        int(minutes) * 60_000
                        + int(seconds) * 1_000
                        + _centiseconds_to_ms(cs_str)
                        + global_offset
                    )
                    lines.append(LyricsLine(max(0, total_ms), lyric_text))

    if lines:
        return sorted(lines, key=lambda x: x.timestamp_ms)

    # Si no hay timestamps, devolver líneas no vacías sin metadatos
    unsynced = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not re.match(r"\[\w+:", stripped):
            unsynced.append(LyricsLine(0, stripped))
    return unsynced if unsynced else None


def parse_lrc(filepath: Path) -> Optional[list[LyricsLine]]:
    if not filepath or not filepath.exists():
        return None
    if is_rust_enabled():
        return _to_lines(rust_parse_lrc_file(filepath))
    try:
        text = filepath.read_text(encoding="utf-8", errors="replace")
        return _parse_lrc_text(text)
    except Exception:
        return None


def search_lrc_file(song_path: Path) -> Optional[list[LyricsLine]]:
    """Busca archivo .lrc junto al audio."""
    if not song_path or not song_path.exists():
        return None
    if is_rust_enabled():
        return _to_lines(rust_search_lrc_file(song_path))
    lrc_path = song_path.with_suffix(".lrc")
    if lrc_path.exists():
        return parse_lrc(lrc_path)
    parent = song_path.parent
    stem = song_path.stem
    try:
        for f in parent.iterdir():
            if f.suffix.lower() == ".lrc" and stem.lower() in f.stem.lower():
                return parse_lrc(f)
    except Exception:
        pass
    return None


def extract_embedded_lyrics(filepath: Path) -> Optional[list[LyricsLine]]:
    """Extrae letras embebidas en las etiquetas de archivos MP3, FLAC, M4A, etc."""
    if not filepath or not filepath.exists():
        return None
    if is_rust_enabled():
        return _to_lines(rust_extract_embedded_lyrics(filepath))
    try:
        import mutagen
        mfile = mutagen.File(str(filepath))
        if mfile is None:
            return None
        tags = mfile.tags or {}
        raw_text = None

        # MP3 (ID3 tags)
        if hasattr(tags, "getall"):
            for uslt in tags.getall("USLT"):
                if hasattr(uslt, "text") and uslt.text:
                    raw_text = uslt.text[0] if isinstance(uslt.text, list) else str(uslt.text)
                    break
            if not raw_text and "SYLT" in tags:
                sylt = tags["SYLT"]
                if hasattr(sylt, "text"):
                    lines = []
                    for text_part, ms in sylt.text:
                        if text_part:
                            lines.append(LyricsLine(ms, text_part.strip()))
                    if lines:
                        return sorted(lines, key=lambda x: x.timestamp_ms)

        # FLAC / OggVorbis / OggOpus
        if not raw_text:
            for key in ("LYRICS", "UNSYNCEDLYRICS", "lyrics", "unsyncedlyrics"):
                if key in tags:
                    val = tags[key]
                    if isinstance(val, list) and val:
                        raw_text = str(val[0])
                    elif isinstance(val, str):
                        raw_text = val
                    if raw_text:
                        break

        # MP4 / M4A
        if not raw_text and isinstance(tags, dict) and "\xa9lyr" in tags:
            val = tags["\xa9lyr"]
            if isinstance(val, list) and val:
                raw_text = str(val[0])
            elif isinstance(val, str):
                raw_text = val

        if raw_text and raw_text.strip():
            return _parse_lrc_text(raw_text)
    except Exception as e:
        print(f"[Lyrics] Error extrayendo letras embebidas de {filepath.name}: {e}")
    return None


# --- Caché Local ---

def _get_cache_key(artist: str, title: str, song_path: Optional[Path] = None) -> str:
    if song_path and song_path.exists():
        raw = f"{song_path.resolve()}_{song_path.stat().st_mtime}"
    else:
        raw = f"{artist.lower().strip()}_{title.lower().strip()}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def _get_cached_lyrics(cache_key: str) -> Optional[list[LyricsLine]]:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        target = CACHE_DIR / f"{cache_key}.lrc"
        if target.exists():
            return parse_lrc(target)
    except Exception:
        pass
    return None


def _save_cached_lyrics(cache_key: str, raw_text: str):
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        target = CACHE_DIR / f"{cache_key}.lrc"
        target.write_text(raw_text, encoding="utf-8")
    except Exception as e:
        print(f"[Lyrics] Error guardando caché de letras: {e}")


# --- LRCLIB ---

def _clean_query_field(value: str, fallback_filename: Optional[str] = None) -> str:
    """Limpia valores de metadata antes de enviarlos a LRCLIB."""
    PLACEHOLDERS = {
        "artista desconocido", "álbum desconocido", "unknown artist",
        "unknown album", "unknown", "",
    }
    if value.lower().strip() in PLACEHOLDERS:
        if fallback_filename:
            return Path(fallback_filename).stem.replace("_", " ").replace("-", " ").strip()
        return ""
    return value.replace("_", " ").strip()


def search_lrclib(
    artist: str,
    title: str,
    album: str = "",
    duration: int = 0,
    song_path: Optional[Path] = None,
) -> Optional[list[LyricsLine]]:
    if is_rust_enabled():
        return _to_lines(rust_search_lrclib(artist, title, album, duration, song_path, CACHE_DIR))
    filename = str(song_path) if song_path else None
    clean_artist = _clean_query_field(artist)
    clean_title  = _clean_query_field(title, filename)
    clean_album  = _clean_query_field(album)

    if not clean_title:
        return None

    params: dict = {"track_name": clean_title}
    if clean_artist:
        params["artist_name"] = clean_artist
    if clean_album:
        params["album_name"] = clean_album
    if duration and duration > 0:
        params["duration"] = str(duration)

    url = f"{LRCLIB_BASE}/get?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})

    raw_text = None
    try:
        resp = urllib.request.urlopen(req, timeout=8)
        data = json.loads(resp.read().decode())
        if isinstance(data, dict):
            raw_text = data.get("syncedLyrics") or data.get("plainLyrics")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return _search_lrclib_fallback(clean_artist, clean_title, song_path)
        return None
    except Exception:
        return None

    if not raw_text:
        return None

    # Guardar en caché local
    cache_key = _get_cache_key(artist, title, song_path)
    _save_cached_lyrics(cache_key, raw_text)

    return _parse_lrc_text(raw_text)


def _search_lrclib_fallback(artist: str, title: str, song_path: Optional[Path] = None) -> Optional[list[LyricsLine]]:
    """Segunda búsqueda sin álbum ni duración."""
    if not title:
        return None
    params: dict = {"track_name": title}
    if artist:
        params["artist_name"] = artist

    url = f"{LRCLIB_BASE}/get?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        resp = urllib.request.urlopen(req, timeout=8)
        data = json.loads(resp.read().decode())
        raw_text = data.get("syncedLyrics") or data.get("plainLyrics") if isinstance(data, dict) else None
        if raw_text:
            cache_key = _get_cache_key(artist, title, song_path)
            _save_cached_lyrics(cache_key, raw_text)
            return _parse_lrc_text(raw_text)
    except Exception:
        pass
    return None


# --- Punto de entrada público ---

def get_lyrics(
    artist: str,
    title: str,
    album: str,
    duration: int,
    song_path: Optional[Path] = None,
) -> Optional[list[LyricsLine]]:
    """
    Orden de búsqueda:
    1. Archivo .lrc junto al audio (instantáneo)
    2. Etiquetas embebidas en el archivo de audio (ID3/FLAC/MP4)
    3. Caché local en ~/.cache/soundwave/lyrics/
    4. LRCLIB (con metadatos completos y fallback)
    """
    if is_rust_enabled():
        return _to_lines(rust_get_lyrics(artist, title, album, duration, song_path, CACHE_DIR))

    if song_path:
        # 1. Archivo local .lrc
        result = search_lrc_file(song_path)
        if result:
            return result

        # 2. Etiquetas embebidas
        embedded = extract_embedded_lyrics(song_path)
        if embedded:
            return embedded

    # 3. Caché local
    cache_key = _get_cache_key(artist, title, song_path)
    cached = _get_cached_lyrics(cache_key)
    if cached:
        return cached

    # 4. Búsqueda en red (LRCLIB)
    try:
        return search_lrclib(artist, title, album, duration, song_path)
    except Exception:
        return None