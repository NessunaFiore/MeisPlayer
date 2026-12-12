"""Parser LRC propio, tolerante y determinista (F6 / H8).

Soporta: LRC estándar ([mm:ss.x|xx|xxx], [mm:ss]), múltiples marcas por línea,
etiquetas de metadatos, [offset:±ms], LRC mejorado (A2, <mm:ss.xx> por palabra),
líneas vacías con marca (pausas), líneas sin marca (texto plano), BOM/UTF-16/
Latin-1(cp1252), CRLF, marcas desordenadas y líneas corruptas.

Convención de [offset:]  (ADR-005)
----------------------------------
Se sigue la convención común de la especificación: un offset **positivo**
adelanta la letra (la línea se muestra antes), es decir
``tiempo_efectivo = tiempo_marca - offset``. Un offset negativo la retrasa.
El resultado se limita a >= 0.

Ninguna función pública lanza excepciones por entrada malformada.
"""

from __future__ import annotations

import bisect
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple, Union

_TS = r"(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?"
_LINE_TAG_RE = re.compile(r"\[" + _TS + r"\]")
_LEADING_TAGS_RE = re.compile(r"^(?:\s*\[" + _TS + r"\])+")
_WORD_TAG_RE = re.compile(r"<" + _TS + r">")
_META_RE = re.compile(r"^\s*\[([A-Za-z#][A-Za-z0-9_#-]*):(.*)\]\s*$")

_KNOWN_META = {"ar", "ti", "al", "au", "by", "length", "re", "ve", "offset"}


@dataclass(frozen=True)
class LrcWord:
    time_ms: int
    text: str


@dataclass(frozen=True)
class LrcLine:
    time_ms: int
    text: str  # "" = pausa instrumental
    words: Tuple[LrcWord, ...] = ()  # vacío si no hay LRC mejorado


@dataclass
class LrcDocument:
    lines: List[LrcLine] = field(default_factory=list)  # sincronizadas, ordenadas
    unsynced: List[str] = field(default_factory=list)  # texto sin marca
    metadata: Dict[str, str] = field(default_factory=dict)
    offset_ms: int = 0
    enhanced: bool = False

    @property
    def is_synced(self) -> bool:
        return bool(self.lines)

    @property
    def times(self) -> List[int]:
        return [line.time_ms for line in self.lines]


def _to_ms(minutes: str, seconds: str, fraction: Optional[str]) -> int:
    ms = int((fraction or "0").ljust(3, "0")[:3])
    return int(minutes) * 60_000 + int(seconds) * 1_000 + ms


def _parse_words(body: str, offset_ms: int) -> Tuple[str, Tuple[LrcWord, ...]]:
    """Devuelve (texto_limpio, palabras) a partir del cuerpo de una línea."""
    matches = list(_WORD_TAG_RE.finditer(body))
    if not matches:
        return body.strip(), ()
    words: List[LrcWord] = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        chunk = body[m.end():end]
        if chunk.strip() == "":
            continue  # marca de cierre / espacio
        t = max(0, _to_ms(*m.groups()) - offset_ms)
        words.append(LrcWord(t, chunk))
    text = re.sub(r"\s+", " ", _WORD_TAG_RE.sub("", body)).strip()
    return text, tuple(words)


def _parse_offset(value: str) -> int:
    try:
        return int(value.strip().replace("+", "", 1)) if value.strip() else 0
    except ValueError:
        return 0


def parse_lrc(text: str) -> LrcDocument:
    """Parsea texto LRC. Nunca lanza excepción."""
    doc = LrcDocument()
    try:
        if not isinstance(text, str):
            return doc
        raw_lines = text.replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n").split("\n")

        # Pasada 1: metadatos y offset (puede aparecer en cualquier parte).
        for raw in raw_lines:
            m = _META_RE.match(raw)
            if m and m.group(1).lower() in _KNOWN_META:
                key, value = m.group(1).lower(), m.group(2).strip()
                if key == "offset":
                    doc.offset_ms = _parse_offset(value)
                else:
                    doc.metadata.setdefault(key, value)

        # Pasada 2: letra.
        entries: List[Tuple[int, int, LrcLine]] = []  # (tiempo, orden, línea)
        order = 0
        for raw in raw_lines:
            try:
                line = raw.strip()
                if not line:
                    continue
                m = _META_RE.match(line)
                if m and m.group(1).lower() in _KNOWN_META:
                    continue
                lead = _LEADING_TAGS_RE.match(line)
                if lead:
                    stamps = [
                        _to_ms(*g.groups())
                        for g in _LINE_TAG_RE.finditer(lead.group(0))
                    ]
                    body = line[lead.end():]
                    clean, words = _parse_words(body, doc.offset_ms)
                    if words:
                        doc.enhanced = True
                    for stamp in stamps:
                        t = max(0, stamp - doc.offset_ms)
                        entries.append((t, order, LrcLine(t, clean, words)))
                        order += 1
                elif line.startswith("["):
                    continue  # línea corrupta / etiqueta desconocida: se ignora
                else:
                    doc.unsynced.append(line)
            except Exception:  # pragma: no cover - defensa extra
                continue

        entries.sort(key=lambda e: (e[0], e[1]))
        doc.lines = [e[2] for e in entries]
    except Exception:  # pragma: no cover - defensa extra
        return LrcDocument()
    return doc


def decode_lrc_bytes(data: bytes) -> str:
    """Decodifica bytes de un archivo de letra; nunca lanza excepción.

    Orden: BOM UTF-8/UTF-16/UTF-32 → UTF-16 sin BOM (heurística de NULs) →
    UTF-8 estricto → cp1252 → latin-1.
    """
    try:
        if not data:
            return ""
        if data.startswith(b"\xef\xbb\xbf"):
            return data[3:].decode("utf-8", errors="replace")
        if data.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
            return data.decode("utf-32", errors="replace")
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            return data.decode("utf-16", errors="replace")
        head = data[:200]
        if len(head) >= 4 and head.count(b"\x00") >= len(head) // 4:
            even = head[0::2].count(b"\x00")
            odd = head[1::2].count(b"\x00")
            enc = "utf-16-le" if odd >= even else "utf-16-be"
            return data.decode(enc, errors="replace")
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            pass
        try:
            return data.decode("cp1252")
        except UnicodeDecodeError:
            return data.decode("latin-1")
    except Exception:  # pragma: no cover
        return ""


def parse_lrc_bytes(data: bytes) -> LrcDocument:
    return parse_lrc(decode_lrc_bytes(data))


def find_active_index(times: Sequence[int], position_ms: int) -> int:
    """Índice de la línea activa (última con time <= position) por búsqueda
    binaria O(log n). Devuelve -1 si aún no empieza ninguna."""
    try:
        return bisect.bisect_right(times, position_ms) - 1
    except Exception:  # pragma: no cover
        return -1


_OFFSET_LINE_RE = re.compile(r"(?im)^[ \t]*\[offset:[^\]\r\n]*\][ \t]*\r?\n?")


def set_offset_tag(text: str, offset_ms: int) -> str:
    """Devuelve el texto LRC con una única etiqueta [offset:] actualizada.

    Se conserva el resto del contenido intacto. Si offset_ms == 0 se elimina
    la etiqueta. Usado al guardar el ajuste de sincronía (H9).
    """
    body = _OFFSET_LINE_RE.sub("", text.lstrip("\ufeff"))
    if offset_ms == 0:
        return body
    nl = "\r\n" if "\r\n" in body else "\n"
    tag = f"[offset:{offset_ms:+d}]{nl}"
    # tras el bloque de metadatos iniciales si existe, si no al principio
    lines = body.splitlines(keepends=True)
    idx = 0
    while idx < len(lines) and _META_RE.match(lines[idx].strip() or "x"):
        idx += 1
    lines.insert(idx, tag)
    return "".join(lines)
