"""Proveedores en línea de letras sincronizadas: LyricsPlus, LRCLIB, BetterLyrics y YouTube Music."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Optional
import urllib.parse

from soundwave.library.lyrics.track_matcher import (
    artists_match,
    duration_matches,
    lyrics_span_plausible,
    primary_artist,
    titles_match,
)
from soundwave.library.lyrics.ttml import (
    format_ms_to_lrc_tag,
    http_get_json_or_text as _http_get_json_or_text,
    http_post_json as _http_post_json,
    parse_lyricsplus_payload as _parse_lyricsplus_payload,
    parse_ttml_lyrics,
    parse_ttml_timestamp,
    serialize_lines_to_lrc,
)
from soundwave.library.lyrics.ytmusic import YTMUSIC_API_BASE, query_ytmusic_lyrics

LYRICSPLUS_MIRRORS: tuple[str, ...] = (
    "https://lyricsplus.prjktla.workers.dev",
    "https://lyricsplus.binimum.org",
    "https://lyricsplus.atomix.one",
)
LRCLIB_BASE = "https://lrclib.net/api"
BETTERLYRICS_ENDPOINTS: tuple[str, ...] = (
    "https://lyrics-api.boidu.dev/getLyrics",
    "https://lyrics-api.boidu.dev/get",
)

__all__ = [
    "BETTERLYRICS_ENDPOINTS",
    "LRCLIB_BASE",
    "LYRICSPLUS_MIRRORS",
    "YTMUSIC_API_BASE",
    "fetch_from_betterlyrics",
    "fetch_from_lrclib",
    "fetch_from_lyricsplus",
    "fetch_from_ytmusic",
    "fetch_online_multi_provider",
    "format_ms_to_lrc_tag",
    "parse_ttml_lyrics",
    "parse_ttml_timestamp",
    "serialize_lines_to_lrc",
]


def _artist_query_variants(artist: str) -> list[str]:
    if not artist:
        return [""]
    variants = [artist.strip()]
    lead = primary_artist(artist)
    if lead and lead.lower() != artist.strip().lower():
        variants.append(lead)
    return variants


def _payload_metadata_matches(
    payload: Any,
    expected_artist: str,
    expected_title: str,
    expected_duration: int,
) -> bool:
    if not isinstance(payload, dict):
        return True
    meta = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else payload
    cand_title = meta.get("title") or meta.get("trackName") or meta.get("song")
    cand_artist = meta.get("artist") or meta.get("artistName")
    cand_dur = meta.get("duration") or meta.get("durationMs")

    if isinstance(cand_title, str) and cand_title.strip() and not titles_match(expected_title, cand_title):
        return False
    if isinstance(cand_artist, str) and cand_artist.strip() and expected_artist:
        if not artists_match(expected_artist, cand_artist):
            return False
    if cand_dur is not None:
        try:
            dur_val = float(cand_dur)
            if dur_val > 1500:
                dur_val /= 1000.0
            if not duration_matches(expected_duration, dur_val, max_delta_sec=12.0):
                return False
        except (TypeError, ValueError):
            pass
    return True


def fetch_from_lyricsplus(
    artist: str,
    title: str,
    album: str = "",
    duration: int = 0,
) -> Optional[list[tuple[int, str]]]:
    if not title:
        return None
    for art_variant in _artist_query_variants(artist):
        params: dict[str, str] = {
            "title": title,
            "source": "apple,lyricsplus,musixmatch,spotify",
        }
        if art_variant:
            params["artist"] = art_variant
        if album:
            params["album"] = album
        if duration > 0:
            params["duration"] = str(int(duration))
        qs = urllib.parse.urlencode(params)

        for mirror in LYRICSPLUS_MIRRORS:
            data = _http_get_json_or_text(f"{mirror}/v2/lyrics/get?{qs}", timeout=5.0)
            if not _payload_metadata_matches(data, artist, title, duration):
                continue
            parsed = _parse_lyricsplus_payload(data)
            if parsed and lyrics_span_plausible(parsed, duration):
                return parsed
    return None


def fetch_from_lrclib(
    artist: str,
    title: str,
    album: str = "",
    duration: int = 0,
    lrc_parser=None,
) -> Optional[list[tuple[int, str]]]:
    if not title or lrc_parser is None:
        return None

    def item_matches(item: dict[str, Any]) -> bool:
        t_name = str(item.get("trackName") or item.get("name") or "")
        a_name = str(item.get("artistName") or "")
        if t_name and not titles_match(title, t_name):
            return False
        if artist and a_name and not artists_match(artist, a_name):
            return False
        return duration_matches(duration, item.get("duration"), max_delta_sec=10.0)

    def extract_best(payload: Any) -> Optional[list[tuple[int, str]]]:
        if isinstance(payload, dict):
            if payload.get("code") or payload.get("statusCode") or not item_matches(payload):
                return None
            raw = payload.get("syncedLyrics") or payload.get("plainLyrics")
            parsed = lrc_parser(raw) if raw else None
            return parsed if (parsed and lyrics_span_plausible(parsed, duration)) else None

        if isinstance(payload, list) and payload:
            valid = [it for it in payload if isinstance(it, dict) and item_matches(it)]
            if not valid:
                return None
            pool = [it for it in valid if it.get("syncedLyrics")] or [
                it for it in valid if it.get("plainLyrics")
            ]
            if duration > 0:
                pool.sort(key=lambda it: abs(float(it.get("duration") or 0) - duration))
            for chosen in pool:
                raw = chosen.get("syncedLyrics") or chosen.get("plainLyrics")
                parsed = lrc_parser(raw) if raw else None
                if parsed and lyrics_span_plausible(parsed, duration):
                    return parsed
        return None

    best_unsynced: Optional[list[tuple[int, str]]] = None
    for art_variant in _artist_query_variants(artist):
        params: dict[str, str] = {"track_name": title}
        if art_variant:
            params["artist_name"] = art_variant
        if album:
            params["album_name"] = album
        if duration > 0:
            params["duration"] = str(int(duration))

        data = _http_get_json_or_text(f"{LRCLIB_BASE}/get?{urllib.parse.urlencode(params)}", timeout=5.5)
        res = extract_best(data)
        if res:
            if any(ts > 0 for ts, _ in res):
                return res
            best_unsynced = best_unsynced or res

        search_params = {"track_name": title}
        if art_variant:
            search_params["artist_name"] = art_variant
        s_data = _http_get_json_or_text(
            f"{LRCLIB_BASE}/search?{urllib.parse.urlencode(search_params)}", timeout=5.5
        )
        s_res = extract_best(s_data)
        if s_res:
            if any(ts > 0 for ts, _ in s_res):
                return s_res
            best_unsynced = best_unsynced or s_res

    return best_unsynced


def fetch_from_betterlyrics(
    artist: str,
    title: str,
    album: str = "",
    duration: int = 0,
    lrc_parser=None,
) -> Optional[list[tuple[int, str]]]:
    if not title:
        return None
    for art_variant in _artist_query_variants(artist):
        get_params = {
            k: v
            for k, v in (
                ("artist", art_variant),
                ("title", title),
                ("album", album),
                ("duration", str(duration) if duration > 0 else ""),
            )
            if v
        }
        queries = [
            (BETTERLYRICS_ENDPOINTS[0], {"a": art_variant, "s": title}),
            (BETTERLYRICS_ENDPOINTS[1], get_params),
        ]
        for base_url, params in queries:
            payload = _http_get_json_or_text(f"{base_url}?{urllib.parse.urlencode(params)}", timeout=5.0)
            if payload is None:
                continue
            if isinstance(payload, str):
                parsed = parse_ttml_lyrics(payload) or (lrc_parser(payload) if lrc_parser else None)
                if parsed and lyrics_span_plausible(parsed, duration):
                    return parsed
            elif isinstance(payload, dict) and not payload.get("error"):
                if not _payload_metadata_matches(payload, artist, title, duration):
                    continue
                raw_lyr = payload.get("lyrics") or payload.get("ttml") or payload.get("lrc")
                parsed = None
                if isinstance(raw_lyr, str):
                    parsed = parse_ttml_lyrics(raw_lyr) or (lrc_parser(raw_lyr) if lrc_parser else None)
                elif isinstance(raw_lyr, list):
                    parsed = _parse_lyricsplus_payload({"lyrics": raw_lyr})
                if parsed and lyrics_span_plausible(parsed, duration):
                    return parsed
    return None


def fetch_from_ytmusic(
    artist: str,
    title: str,
    duration: int = 0,
) -> Optional[list[tuple[int, str]]]:
    return query_ytmusic_lyrics(artist, title, duration, post_json_fn=_http_post_json)


def fetch_online_multi_provider(
    artist: str,
    title: str,
    album: str,
    duration: int,
    lrc_parser,
) -> Optional[tuple[list[tuple[int, str]], str]]:
    """Consulta los 4 proveedores en paralelo priorizando letras sincronizadas validadas."""
    provider_jobs = (
        ("LyricsPlus", lambda: fetch_from_lyricsplus(artist, title, album, duration)),
        ("LRCLIB", lambda: fetch_from_lrclib(artist, title, album, duration, lrc_parser=lrc_parser)),
        ("BetterLyrics", lambda: fetch_from_betterlyrics(artist, title, album, duration, lrc_parser=lrc_parser)),
        ("YouTube Music", lambda: fetch_from_ytmusic(artist, title, duration)),
    )
    priority = {name: idx for idx, (name, _) in enumerate(provider_jobs)}
    results: list[tuple[int, str, list[tuple[int, str]], bool]] = []

    with ThreadPoolExecutor(max_workers=4) as pool:
        future_map = {pool.submit(fn): name for name, fn in provider_jobs}
        for fut in as_completed(future_map):
            prov_name = future_map[fut]
            try:
                lines = fut.result()
            except Exception:
                lines = None
            if not lines:
                continue
            is_synced = any(ts > 0 for ts, _ in lines)
            results.append((priority[prov_name], prov_name, lines, is_synced))
            if is_synced and priority[prov_name] == 0:
                break

    if not results:
        return None

    synced_hits = [r for r in results if r[3]]
    if synced_hits:
        synced_hits.sort(key=lambda r: r[0])
        _, best_name, best_lines, _ = synced_hits[0]
        return best_lines, best_name

    results.sort(key=lambda r: r[0])
    _, best_name, best_lines, _ = results[0]
    return best_lines, best_name
