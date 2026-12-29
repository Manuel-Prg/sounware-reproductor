"""Utilidades HTTP, serialización LRC y parser XML TTML para proveedores de letras sincronizadas."""

from __future__ import annotations

import json
import re
from typing import Any, Optional
import urllib.request
import xml.etree.ElementTree as ET

USER_AGENT = "Soundwave/1.2 (https://github.com/Manuel-Prg/sounware-reproductor)"


def format_ms_to_lrc_tag(ms: int) -> str:
    safe_ms = max(0, int(ms))
    mins, rem = divmod(safe_ms, 60_000)
    secs, millis = divmod(rem, 1_000)
    return f"[{mins:02d}:{secs:02d}.{millis:03d}]"


def serialize_lines_to_lrc(lines: list[tuple[int, str]], provider: str = "") -> str:
    out: list[str] = []
    if provider:
        out.append(f"[re:{provider}]")
    is_synced = any(ts > 0 for ts, _ in lines)
    for ts, txt in lines:
        clean = " ".join(txt.splitlines()).strip()
        if not clean:
            continue
        if is_synced:
            out.append(f"{format_ms_to_lrc_tag(ts)}{clean}")
        else:
            out.append(clean)
    return "\n".join(out)


def parse_ttml_timestamp(raw: str) -> Optional[int]:
    """Convierte atributos begin/end TTML ('00:12.345', '01:02:03.45', '12.34s', '12340ms') a ms."""
    val = (raw or "").strip().lower()
    if not val:
        return None
    try:
        if val.endswith("ms"):
            return max(0, int(round(float(val[:-2]))))
        if val.endswith("s"):
            return max(0, int(round(float(val[:-1]) * 1000.0)))
        parts = val.split(":")
        if len(parts) == 3:
            hrs, mins, secs = int(parts[0]), int(parts[1]), float(parts[2])
            return max(0, int(round((hrs * 3600 + mins * 60 + secs) * 1000.0)))
        if len(parts) == 2:
            mins, secs = int(parts[0]), float(parts[1])
            return max(0, int(round((mins * 60 + secs) * 1000.0)))
        return max(0, int(round(float(val) * 1000.0)))
    except ValueError:
        return None


def parse_ttml_lyrics(xml_text: str) -> Optional[list[tuple[int, str]]]:
    """Extrae líneas sincronizadas desde XML TTML (usado por BetterLyrics y Apple Music)."""
    cleaned = (xml_text or "").strip()
    if "<tt" not in cleaned and "<p" not in cleaned:
        return None
    cleaned = re.sub(r"^<\?xml[^>]*\?>", "", cleaned).strip()
    try:
        root = ET.fromstring(cleaned)
    except ET.ParseError:
        return None

    lines: list[tuple[int, str]] = []
    for elem in root.iter():
        if elem.tag.split("}")[-1].lower() != "p":
            continue
        begin_attr = elem.attrib.get("begin")
        ts_ms = parse_ttml_timestamp(begin_attr) if begin_attr else None

        pieces: list[str] = []
        if elem.text:
            pieces.append(elem.text)
        for child in elem:
            child_tag = child.tag.split("}")[-1].lower()
            if child_tag in ("span", "em", "b", "i"):
                role = ""
                for k, v in child.attrib.items():
                    if k.split("}")[-1].lower() == "role":
                        role = v.lower()
                if "x-roman" in role or "x-translation" in role:
                    if child.tail:
                        pieces.append(child.tail)
                    continue
                inner = "".join(child.itertext())
                if inner:
                    pieces.append(inner)
            if child.tail:
                pieces.append(child.tail)

        text = re.sub(r"\s+", " ", "".join(pieces)).strip()
        if not text:
            continue
        if ts_ms is None:
            for child in elem.iter():
                b = child.attrib.get("begin")
                if b:
                    ts_ms = parse_ttml_timestamp(b)
                    if ts_ms is not None:
                        break
        lines.append((ts_ms if ts_ms is not None else 0, text))

    if not lines:
        return None
    if any(ts > 0 for ts, _ in lines):
        lines.sort(key=lambda item: item[0])
    return lines


def parse_lyricsplus_payload(data: Any) -> Optional[list[tuple[int, str]]]:
    """Convierte respuestas JSON de LyricsPlus / KPoe (lines/time/startTimeMs/syllabus) a (ms, texto)."""
    if not isinstance(data, dict) or data.get("error") is True:
        return None
    lyr = data.get("lyrics")
    raw_items: list[Any] = []
    if isinstance(lyr, list):
        raw_items = lyr
    elif isinstance(lyr, dict) and isinstance(lyr.get("lines"), list):
        raw_items = lyr["lines"]
    elif isinstance(lyr, str):
        return parse_ttml_lyrics(lyr)

    lines: list[tuple[int, str]] = []
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        ts_raw = entry.get("time", entry.get("startTimeMs", entry.get("start", 0)))
        try:
            ts_val = float(ts_raw or 0)
            if isinstance(ts_raw, float) and ts_val < 1200 and (ts_val % 1.0) != 0.0:
                ts_ms = int(round(ts_val * 1000.0))
            else:
                ts_ms = int(round(ts_val))
        except (TypeError, ValueError):
            ts_ms = 0

        txt = str(entry.get("text") or entry.get("words") or "").strip()
        if not txt and isinstance(entry.get("syllabus"), list):
            txt = "".join(
                str(s.get("text", "")) for s in entry["syllabus"] if isinstance(s, dict)
            ).strip()
        if txt:
            lines.append((max(0, ts_ms), txt))

    if not lines:
        return None
    if any(ts > 0 for ts, _ in lines):
        lines.sort(key=lambda x: x[0])
    return lines


def http_get_json_or_text(url: str, timeout: float = 5.5) -> Optional[Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/plain, */*"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except Exception:
        return None
    stripped = raw.strip()
    if not stripped:
        return None
    if stripped.startswith(("{", "[")):
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            return stripped
    return stripped


def http_post_json(url: str, payload: dict[str, Any], timeout: float = 5.5) -> Optional[dict[str, Any]]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "User-Agent": "com.google.android.apps.youtube.music/7.27.52 (Linux; U; Android 14)",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Origin": "https://music.youtube.com",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return None
