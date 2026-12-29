"""Validación estricta de coincidencia de pista (título, artista y duración) para proveedores de letras."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Optional
import unicodedata

_COLLAB_SPLIT_RE = re.compile(
    r"\s*(?:,|&|\+|/|\bx\b|\bfeat\.?\b|\bft\.?\b|\bfeaturing\b|\bwith\b|\bcon\b)\s*",
    re.IGNORECASE,
)
_INLINE_FEAT_RE = re.compile(
    r"[\(\[\-–—]\s*(?:feat\.?|ft\.?|featuring|with|prod\.?\s+by)\b[^\)\]]*[\)\]]?",
    re.IGNORECASE,
)
_BENIGN_SUFFIX_RE = re.compile(
    r"[\(\[\-–—]\s*(?:\d{4}\s*)?(?:remaster(?:ed)?(?:\s+\d{4})?|explicit|clean|"
    r"album\s+version|single\s+version|official\s+(?:audio|video|lyric\s+video)|"
    r"video\s+oficial|audio\s+oficial|hd|hq)\b[^\)\]]*[\)\]]?",
    re.IGNORECASE,
)
_NON_WORD_RE = re.compile(r"[^\w\s]", re.UNICODE)
_DURATION_TOKEN_RE = re.compile(r"^(?:(\d+):)?(\d{1,2}):(\d{2})$")

# Marcadores de versión que NO deben confundirse entre sí (ej. Intro vs Outro, Live vs Studio)
_VERSION_MARKERS: tuple[str, ...] = (
    "intro",
    "outro",
    "remix",
    "live",
    "en vivo",
    "acoustic",
    "acustico",
    "instrumental",
    "karaoke",
    "demo",
    "sped up",
    "slowed",
    "reverb",
    "cover",
)


@dataclass(frozen=True)
class YTMusicCandidate:
    video_id: str
    title: str
    artists: str
    duration_sec: Optional[int]


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text or "")
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def normalize_text(text: str) -> str:
    ascii_fold = strip_accents(text).lower()
    ascii_fold = ascii_fold.replace("&", " ")
    cleaned = _NON_WORD_RE.sub(" ", ascii_fold)
    return re.sub(r"\s+", " ", cleaned).strip()


def strip_benign_title_qualifiers(title: str) -> str:
    out = _INLINE_FEAT_RE.sub(" ", title or "")
    out = _BENIGN_SUFFIX_RE.sub(" ", out)
    return re.sub(r"\s+", " ", out).strip()


def split_artists(artist: str) -> list[str]:
    if not artist:
        return []
    cleaned = _INLINE_FEAT_RE.sub(" ", artist)
    parts = [normalize_text(p) for p in _COLLAB_SPLIT_RE.split(cleaned)]
    return [p for p in parts if p]


def primary_artist(artist: str) -> str:
    if not artist:
        return ""
    raw_parts = _COLLAB_SPLIT_RE.split(artist.strip())
    first = (raw_parts[0] if raw_parts else artist).strip()
    return first or artist.strip()


def _has_conflicting_version_markers(norm_expected: str, norm_candidate: str) -> bool:
    exp_words = f" {norm_expected} "
    cand_words = f" {norm_candidate} "
    for marker in _VERSION_MARKERS:
         token = f" {marker} "
         if (token in exp_words) != (token in cand_words):
             return True
    return False


def titles_match(expected_title: str, candidate_title: str) -> bool:
    """Verifica que el título devuelto corresponda a la misma canción y no a otra pista del artista."""
    norm_exp_full = normalize_text(expected_title)
    norm_cand_full = normalize_text(candidate_title)
    if not norm_exp_full or not norm_cand_full:
        return False
    if norm_exp_full == norm_cand_full:
        return True
    if _has_conflicting_version_markers(norm_exp_full, norm_cand_full):
        return False

    norm_exp = normalize_text(strip_benign_title_qualifiers(expected_title))
    norm_cand = normalize_text(strip_benign_title_qualifiers(candidate_title))
    if not norm_exp or not norm_cand:
        return False
    if norm_exp == norm_cand:
        return True

    exp_tokens = norm_exp.split()
    cand_tokens = norm_cand.split()
    if not exp_tokens or not cand_tokens:
        return False

    # Coincidencia estricta por solapamiento léxico alto (evita falsos positivos por palabras cortas como 'de', 'el')
    exp_set = set(exp_tokens)
    cand_set = set(cand_tokens)
    union = exp_set | cand_set
    jaccard = len(exp_set & cand_set) / len(union)
    if jaccard >= 0.82:
        return True

    # Permitir subtítulo adicional sólo cuando el título completo de varios tokens es prefijo exacto
    shorter, longer = (exp_tokens, cand_tokens) if len(exp_tokens) <= len(cand_tokens) else (cand_tokens, exp_tokens)
    if len(shorter) >= 2 and longer[: len(shorter)] == shorter and (len(shorter) / len(longer)) >= 0.66:
        return True

    return False


def artists_match(expected_artist: str, candidate_artist: str) -> bool:
    """Comprueba que al menos uno de los artistas esperados coincida con los artistas del resultado."""
    norm_exp_all = normalize_text(expected_artist)
    if not norm_exp_all:
        return True
    norm_cand_all = normalize_text(candidate_artist)
    if not norm_cand_all:
        return False
    if norm_exp_all == norm_cand_all:
        return True

    exp_parts = split_artists(expected_artist) or [norm_exp_all]
    cand_parts = split_artists(candidate_artist) or [norm_cand_all]

    for ep in exp_parts:
        for cp in cand_parts:
            if ep == cp:
                return True
            if len(ep) >= 4 and re.search(rf"\b{re.escape(ep)}\b", cp):
                return True
            if len(cp) >= 4 and re.search(rf"\b{re.escape(cp)}\b", ep):
                return True
    return False


def duration_matches(
    expected_sec: int,
    candidate_sec: Optional[float],
    max_delta_sec: float = 12.0,
) -> bool:
    if expected_sec <= 0 or candidate_sec is None or candidate_sec <= 0:
        return True
    return abs(float(expected_sec) - float(candidate_sec)) <= max_delta_sec


def lyrics_span_plausible(lines: list[tuple[int, str]], expected_duration_sec: int) -> bool:
    """Descarta letras sincronizadas cuyas marcas de tiempo excedan la duración real del audio."""
    if not lines or expected_duration_sec <= 0:
        return True
    max_ts_ms = max(ts for ts, _ in lines)
    if max_ts_ms <= 0:
        return True
    max_ts_sec = max_ts_ms / 1000.0
    if max_ts_sec > float(expected_duration_sec) + 14.0:
        return False
    return True


def parse_duration_token(raw: str) -> Optional[int]:
    m = _DURATION_TOKEN_RE.match((raw or "").strip())
    if not m:
        return None
    hrs = int(m.group(1) or 0)
    mins = int(m.group(2))
    secs = int(m.group(3))
    return hrs * 3600 + mins * 60 + secs


def _collect_renderers(obj: Any, key: str, out: list[dict[str, Any]]) -> None:
    if isinstance(obj, dict):
        if key in obj and isinstance(obj[key], dict):
            out.append(obj[key])
        for v in obj.values():
            _collect_renderers(v, key, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_renderers(item, key, out)


def extract_ytmusic_song_candidates(search_resp: dict[str, Any]) -> list[YTMusicCandidate]:
    """Extrae candidatos estructurados (videoId, título, artistas, duración) de YouTube Music search."""
    renderers: list[dict[str, Any]] = []
    _collect_renderers(search_resp, "musicResponsiveListItemRenderer", renderers)

    candidates: list[YTMusicCandidate] = []
    seen_ids: set[str] = set()

    for item in renderers:
        vid = (item.get("playlistItemData") or {}).get("videoId")
        if not isinstance(vid, str) or len(vid) < 8:
            # Buscar watchEndpoint.videoId dentro del item únicamente
            watch_list: list[dict[str, Any]] = []
            _collect_renderers(item, "watchEndpoint", watch_list)
            for w in watch_list:
                cand_vid = w.get("videoId")
                if isinstance(cand_vid, str) and len(cand_vid) >= 8:
                    vid = cand_vid
                    break
        if not isinstance(vid, str) or len(vid) < 8 or vid in seen_ids:
            continue

        flex_cols = item.get("flexColumns") or []
        if not isinstance(flex_cols, list) or not flex_cols:
            continue

        def _col_runs(col_obj: Any) -> list[str]:
            if not isinstance(col_obj, dict):
                return []
            inner = col_obj.get("musicResponsiveListItemFlexColumnRenderer") or col_obj.get(
                "musicResponsiveListItemFixedColumnRenderer"
            )
            if not isinstance(inner, dict):
                return []
            runs = (inner.get("text") or {}).get("runs")
            if not isinstance(runs, list):
                return []
            return [str(r.get("text", "")) for r in runs if isinstance(r, dict) and r.get("text")]

        title_runs = _col_runs(flex_cols[0])
        cand_title = "".join(title_runs).strip()
        if not cand_title:
            continue

        meta_runs: list[str] = []
        for col in flex_cols[1:]:
            meta_runs.extend(_col_runs(col))
        for fcol in item.get("fixedColumns") or []:
            meta_runs.extend(_col_runs(fcol))

        # Separar segmentos por '•' (ej: ['Canción', ' • ', 'Haku de Ramen & ihate_ramen', ' • ', 'Álbum', ' • ', '2:25'])
        segments: list[str] = []
        buf: list[str] = []
        for tok in meta_runs:
            if "•" in tok or "·" in tok:
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf = []
            else:
                buf.append(tok)
        tail_seg = "".join(buf).strip()
        if tail_seg:
            segments.append(tail_seg)

        dur_sec: Optional[int] = None
        non_dur_segments: list[str] = []
        for seg in segments:
            parsed_d = parse_duration_token(seg)
            if parsed_d is not None:
                dur_sec = parsed_d
            elif seg.lower() not in {"canción", "cancion", "song", "video", "vídeo", "explicit", "e"}:
                non_dur_segments.append(seg)

        cand_artist = non_dur_segments[0] if non_dur_segments else " ".join(segments)
        seen_ids.add(vid)
        candidates.append(
            YTMusicCandidate(
                video_id=vid,
                title=cand_title,
                artists=cand_artist,
                duration_sec=dur_sec,
            )
        )

    return candidates


def select_matching_ytmusic_candidates(
    search_resp: dict[str, Any],
    expected_title: str,
    expected_artist: str,
    expected_duration: int = 0,
) -> list[YTMusicCandidate]:
    """Filtra y ordena únicamente los resultados de YouTube Music que correspondan a la pista exacta."""
    matched: list[tuple[tuple[int, float], YTMusicCandidate]] = []
    norm_exp_title = normalize_text(expected_title)

    for cand in extract_ytmusic_song_candidates(search_resp):
        if not titles_match(expected_title, cand.title):
            continue
        if not artists_match(expected_artist, cand.artists):
            continue
        if not duration_matches(expected_duration, cand.duration_sec, max_delta_sec=12.0):
            continue
        exact_rank = 0 if normalize_text(cand.title) == norm_exp_title else 1
        dur_diff = (
            abs(float(expected_duration) - float(cand.duration_sec))
            if (expected_duration > 0 and cand.duration_sec)
            else 5.0
        )
        matched.append(((exact_rank, dur_diff), cand))

    matched.sort(key=lambda pair: pair[0])
    return [cand for _, cand in matched]
