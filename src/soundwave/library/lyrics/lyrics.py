"""Gestión y resolución de letras sincronizadas locales, embebidas y multi-proveedor en línea."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
from typing import Optional

from soundwave.core.rust_bridge import (
    is_rust_enabled,
    rust_extract_embedded_lyrics,
    rust_parse_lrc_file,
    rust_parse_lrc_text,
    rust_search_lrc_file,
)
from .providers import (
    fetch_from_lrclib,
    fetch_online_multi_provider,
    parse_ttml_lyrics,
    serialize_lines_to_lrc,
)

CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "soundwave" / "lyrics"

_TIME_TAG_PATTERN = re.compile(r"\[(\d+):(\d+)[\.:](\d+)\]")
_INLINE_WORD_TAG_PATTERN = re.compile(r"<\d+:\d+(?:[\.:]\d+)?>")
_SPEAKER_PREFIX_PATTERN = re.compile(r"^(?:v\d+|bg)\s*:\s*", re.IGNORECASE)
_OFFSET_PATTERN = re.compile(r"\[offset:\s*([+-]?\d+)\]", re.IGNORECASE)
_PROVIDER_TAG_PATTERN = re.compile(r"^\[re:\s*(.+?)\]\s*$", re.IGNORECASE | re.MULTILINE)


class LyricsLine:
    def __init__(self, timestamp_ms: int, text: str):
        self.timestamp_ms = timestamp_ms
        self.text = text


@dataclass(frozen=True)
class LyricsResult:
    lines: list[LyricsLine]
    provider: str
    is_synced: bool


def _centiseconds_to_ms(cs_str: str) -> int:
    digits = len(cs_str)
    value = int(cs_str)
    if digits == 1:
        return value * 100
    if digits == 2:
        return value * 10
    if digits == 3:
        return value
    return int(cs_str[:3])


def _to_lines(raw: Optional[list[tuple[int, str]]]) -> Optional[list[LyricsLine]]:
    if not raw:
        return None
    return [LyricsLine(int(ts), str(txt)) for ts, txt in raw]


def _parse_lrc_tuples(text: str) -> Optional[list[tuple[int, str]]]:
    if not text or not text.strip():
        return None
    if "<tt" in text and "</tt>" in text:
        ttml = parse_ttml_lyrics(text)
        if ttml:
            return ttml
    if is_rust_enabled():
        parsed = rust_parse_lrc_text(text)
        if parsed:
            return [(int(ts), str(txt)) for ts, txt in parsed]

    lines: list[tuple[int, str]] = []
    global_offset = 0
    offset_match = _OFFSET_PATTERN.search(text)
    if offset_match:
        try:
            global_offset = int(offset_match.group(1))
        except ValueError:
            global_offset = 0

    for line in text.splitlines():
        line_str = line.strip()
        if not line_str or line_str.lower().startswith("[offset:"):
            continue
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
                    lines.append((max(0, total_ms), lyric_text))

    if lines:
        return sorted(lines, key=lambda item: item[0])

    unsynced: list[tuple[int, str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not re.match(r"^\[\w+:", stripped):
            unsynced.append((0, stripped))
    return unsynced or None


def _parse_lrc_text(text: str) -> Optional[list[LyricsLine]]:
    return _to_lines(_parse_lrc_tuples(text))


def parse_lrc(filepath: Path) -> Optional[list[LyricsLine]]:
    if not filepath or not filepath.exists():
        return None
    if is_rust_enabled():
        res = rust_parse_lrc_file(filepath)
        if res:
            return _to_lines(res)
    try:
        return _parse_lrc_text(filepath.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None


def search_lrc_file(song_path: Path) -> Optional[list[LyricsLine]]:
    if not song_path or not song_path.exists():
        return None
    if is_rust_enabled():
        return _to_lines(rust_search_lrc_file(song_path))
    lrc_path = song_path.with_suffix(".lrc")
    if lrc_path.exists():
        return parse_lrc(lrc_path)
    try:
        stem_low = song_path.stem.lower()
        for entry in song_path.parent.iterdir():
            if entry.suffix.lower() == ".lrc" and stem_low in entry.stem.lower():
                return parse_lrc(entry)
    except Exception:
        pass
    return None


def extract_embedded_lyrics(filepath: Path) -> Optional[list[LyricsLine]]:
    if not filepath or not filepath.exists():
        return None
    if is_rust_enabled():
        try:
            res = rust_extract_embedded_lyrics(filepath)
            if res:
                return _to_lines(res)
        except BaseException as exc:
            print(f"[Lyrics] Fallback Python para letras embebidas ({filepath.name}): {exc}")
    try:
        import mutagen

        mfile = mutagen.File(str(filepath))
        if mfile is None:
            return None
        tags = mfile.tags or {}
        raw_text = None

        if hasattr(tags, "getall"):
            if "SYLT" in tags and hasattr(tags["SYLT"], "text"):
                sylt_lines = [
                    LyricsLine(int(ms), text_part.strip())
                    for text_part, ms in tags["SYLT"].text
                    if text_part and text_part.strip()
                ]
                if sylt_lines:
                    return sorted(sylt_lines, key=lambda x: x.timestamp_ms)
            for uslt in tags.getall("USLT"):
                if hasattr(uslt, "text") and uslt.text:
                    raw_text = uslt.text[0] if isinstance(uslt.text, list) else str(uslt.text)
                    break

        if not raw_text:
            for key in ("LYRICS", "UNSYNCEDLYRICS", "lyrics", "unsyncedlyrics", "\xa9lyr"):
                if key in tags:
                    val = tags[key]
                    raw_text = str(val[0]) if isinstance(val, list) and val else str(val)
                    if raw_text.strip():
                        break

        if raw_text and raw_text.strip():
            return _parse_lrc_text(raw_text)
    except Exception as exc:
        print(f"[Lyrics] Error extrayendo letras embebidas de {filepath.name}: {exc}")
    return None


def _get_cache_key(artist: str, title: str, song_path: Optional[Path] = None) -> str:
    norm_pair = f"{(artist or '').lower().strip()}_{(title or '').lower().strip()}"
    if song_path and song_path.exists():
        raw = f"v2:{song_path.resolve()}_{song_path.stat().st_mtime}_{norm_pair}"
    else:
        raw = f"v2:{norm_pair}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def _get_cached_lyrics_with_provider(cache_key: str) -> Optional[tuple[list[LyricsLine], str]]:
    try:
        target = CACHE_DIR / f"{cache_key}.lrc"
        if not target.exists():
            return None
        raw = target.read_text(encoding="utf-8", errors="replace")
        m = _PROVIDER_TAG_PATTERN.search(raw)
        provider = m.group(1).strip() if m else "Caché"
        lines = _parse_lrc_text(raw)
        return (lines, provider) if lines else None
    except Exception:
        return None


def _save_cached_lyrics(cache_key: str, raw_text: str) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (CACHE_DIR / f"{cache_key}.lrc").write_text(raw_text, encoding="utf-8")
    except Exception as exc:
        print(f"[Lyrics] Error guardando caché de letras: {exc}")


def _clean_query_field(value: str, fallback_filename: Optional[str] = None) -> str:
    placeholders = {
        "artista desconocido",
        "álbum desconocido",
        "unknown artist",
        "unknown album",
        "unknown",
        "",
    }
    if (value or "").lower().strip() in placeholders:
        if fallback_filename:
            stem = Path(fallback_filename).stem
            stem = re.sub(r"^\d+\s*[-._]\s*", "", stem)
            return stem.replace("_", " ").strip()
        return ""
    return value.replace("_", " ").strip()


def search_lrclib(
    artist: str,
    title: str,
    album: str = "",
    duration: int = 0,
    song_path: Optional[Path] = None,
) -> Optional[list[LyricsLine]]:
    clean_artist = _clean_query_field(artist)
    clean_title = _clean_query_field(title, str(song_path) if song_path else None)
    clean_album = _clean_query_field(album)
    tuples = fetch_from_lrclib(
        clean_artist, clean_title, clean_album, int(duration or 0), lrc_parser=_parse_lrc_tuples
    )
    if not tuples:
        return None
    cache_key = _get_cache_key(artist, title, song_path)
    _save_cached_lyrics(cache_key, serialize_lines_to_lrc(tuples, provider="LRCLIB"))
    return _to_lines(tuples)


def get_lyrics_with_source(
    artist: str,
    title: str,
    album: str,
    duration: int,
    song_path: Optional[Path] = None,
) -> Optional[LyricsResult]:
    """
    Orden de resolución:
    1. Archivo .lrc junto al audio (si está sincronizado, retorno inmediato).
    2. Etiquetas embebidas en el archivo de audio (si están sincronizadas, retorno inmediato).
    3. Caché local en ~/.cache/soundwave/lyrics/.
    4. Búsqueda multi-proveedor en paralelo (LyricsPlus, LRCLIB, BetterLyrics y YouTube Music)
       para obtener y sincronizar letras cuando no existen en metadatos (o cuando los metadatos
       locales no tienen marcas de tiempo).
    """
    local_unsynced_fallback: Optional[tuple[list[LyricsLine], str]] = None

    if song_path:
        sidecar = search_lrc_file(song_path)
        if sidecar:
            if any(l.timestamp_ms > 0 for l in sidecar):
                return LyricsResult(sidecar, "Archivo LRC", True)
            local_unsynced_fallback = (sidecar, "Archivo LRC")

        embedded = extract_embedded_lyrics(song_path)
        if embedded:
            if any(l.timestamp_ms > 0 for l in embedded):
                return LyricsResult(embedded, "Metadatos", True)
            if local_unsynced_fallback is None:
                local_unsynced_fallback = (embedded, "Metadatos")

    cache_key = _get_cache_key(artist, title, song_path)
    cached = _get_cached_lyrics_with_provider(cache_key)
    if cached:
        c_lines, c_prov = cached
        c_synced = any(l.timestamp_ms > 0 for l in c_lines)
        if c_synced or local_unsynced_fallback is None:
            return LyricsResult(c_lines, c_prov, c_synced)

    clean_artist = _clean_query_field(artist)
    clean_title = _clean_query_field(title, str(song_path) if song_path else None)
    clean_album = _clean_query_field(album)

    online = fetch_online_multi_provider(
        clean_artist,
        clean_title,
        clean_album,
        int(duration or 0),
        lrc_parser=_parse_lrc_tuples,
    )
    if online:
        tuples, provider_name = online
        lines = _to_lines(tuples)
        if lines:
            is_synced = any(l.timestamp_ms > 0 for l in lines)
            if is_synced or local_unsynced_fallback is None:
                _save_cached_lyrics(
                    cache_key, serialize_lines_to_lrc(tuples, provider=provider_name)
                )
                return LyricsResult(lines, provider_name, is_synced)

    if local_unsynced_fallback is not None:
        fb_lines, fb_prov = local_unsynced_fallback
        return LyricsResult(fb_lines, fb_prov, False)
    return None


def get_lyrics(
    artist: str,
    title: str,
    album: str,
    duration: int,
    song_path: Optional[Path] = None,
) -> Optional[list[LyricsLine]]:
    res = get_lyrics_with_source(artist, title, album, duration, song_path)
    return res.lines if res else None
