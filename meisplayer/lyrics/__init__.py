from .discovery import (
    LyricsResult,
    discover_local_lyrics,
    fetch_lrclib_lyrics,
    read_embedded_lyrics,
    save_lrc_offset,
)
from .lrc import (
    LrcDocument,
    LrcLine,
    LrcWord,
    decode_lrc_bytes,
    find_active_index,
    parse_lrc,
    parse_lrc_bytes,
    set_offset_tag,
)

__all__ = [
    "LrcDocument",
    "LrcLine",
    "LrcWord",
    "LyricsResult",
    "decode_lrc_bytes",
    "discover_local_lyrics",
    "fetch_lrclib_lyrics",
    "find_active_index",
    "parse_lrc",
    "parse_lrc_bytes",
    "read_embedded_lyrics",
    "save_lrc_offset",
    "set_offset_tag",
]
