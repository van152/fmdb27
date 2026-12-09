#!/usr/bin/env python3
"""Decode layer for FM24 lang_update_db.dat (read-only).

Container: tad. v3569 shell + embedded resource FMF; every entry is
lang_update_db/{language_id}_{table_id}.dat plus {language_id}person_names.dat.

Language ids are the row ordinal of client_db table_8 (the language entity
table), cross-checked against per-language string content. Full row layouts
are inferred per table by a joint multi-language alignment: rows of the same
table share one field-slot sequence (length-prefixed UTF-8 strings plus
fixed-width little-endian scalars); the solver picks the slot sequence that
makes every parsed row end exactly at the next row's anchor.
"""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path
from typing import Any, Iterable

import modding_read_dbdat as dbdat

MAX_STR = 4096
NULL_STRING = 0xFFFFFFFF  # stored in place of a u32 length: field absent

# client_db table_8 rows, in order; row ordinal N is language-update file id N.
# Ordinals 122..126 are addressed as 1000000..1000004 in lang_update_db.dat.
LANGUAGE_ORDINALS: tuple[str, ...] = (
    "Albanian", "Arabic", "Bulgarian", "Chinese", "Croatian", "Czech",
    "Dutch", "English", "Finnish", "French", "German", "Greek", "Hebrew",
    "Hungarian", "Italian", "Japanese", "Korean", "Polish", "Portuguese",
    "Romanian", "Russian", "Norwegian", "Serbian", "Spanish", "Turkish",
    "Burmese", "Malay", "Persian", "Slovak", "Swedish", "Icelandic",
    "Danish", "Afrikaans", "Amharic", "Armenian", "Azeri", "Bangla",
    "Estonian", "Georgian", "Hindi", "Javanese", "Khmer", "Kyrgyz", "Lao",
    "Latvian", "Letzburgesch", "Lithuanian", "Macedonian", "Malagasy",
    "Maltese", "Sinhalese", "Slovenian", "Somali", "Swahili", "Tajik",
    "Tamil", "Thai", "Uzbek", "Vietnamese", "Mongol", "Bosnian",
    "Ukrainian", "Zulu", "Punjabi", "Cantonese", "Dzongkha", "Kazakh",
    "Turkmen", "Dari", "Divehi", "Kurdish", "Nepali", "Pashto", "Tagalog",
    "Urdu", "Tetun", "Bahasa Indonesia", "Malayalam", "Berber (Tamazight)",
    "Faroese", "Guaraní", "Tswana", "Kirundi", "Kikongo", "Lingala",
    "Tshiluba", "Wolof", "Krio", "Sesotho", "Chichewa", "Nyanja",
    "Bambara", "Oshiwambo/Ovambo", "Yoruba", "Kinyarwanda", "Swati",
    "Luganda", "Shona", "Ndebele", "Quechua", "Aymara", "Catalan",
    "Basque", "Sundanese", "Bahasa Sulawesi", "Bahasa Kalimantan",
    "Papuan", "Batak", "Balinese", "Halmaheran/Maluku", "Madurese",
    "Minang", "Welsh", "Irish", "Montenegrin", "Xhosa", "Uyghur", "Hakka",
    "Belarusian", "Igbo", "Hausa", "Latin American", "Brazilian",
    "Chinese Simple", "Chinese Traditional", "Usa",
)
VARIANT_BASE = 1000000  # file id 1000000..1000004 -> ordinals 122..126


def _build_label_map() -> dict[int, str]:
    labels: dict[int, str] = {}
    for ordinal, name in enumerate(LANGUAGE_ORDINALS, start=1):
        labels[ordinal] = name
        if ordinal >= 122:
            labels[VARIANT_BASE + ordinal - 122] = name
    return labels


LANGUAGE_LABELS: dict[int, str] = _build_label_map()

# Entity tables whose lang rows are keyed by verified base-table DBIDs.
ENTITY_TABLES: dict[str, dict[str, Any]] = {
    "stadium": {"table": 21, "field": "Snam"},
    "club": {"table": 3, "field": "Cnam"},
    "nation": {"table": 9, "field": "Nnam"},
    "comp": {"table": 25, "field": "cnam"},
}


def language_label(language_id: int) -> str:
    """Label for a lang_update file id; None for ids outside the model."""
    if language_id >= VARIANT_BASE:
        ordinal = language_id - VARIANT_BASE + 122
    else:
        ordinal = language_id
    if 1 <= ordinal <= len(LANGUAGE_ORDINALS):
        return LANGUAGE_ORDINALS[ordinal - 1]
    return f"ordinal {ordinal}"


def _try_string(raw: bytes, pos: int, end: int) -> tuple[int, str | None] | None:
    """Parse [u32 len][utf-8] at pos. Returns (bytes_consumed, text); text None
    for the u32 -1 NULL marker. None when the position is not a string."""
    if pos + 4 > end:
        return None
    ln = struct.unpack_from("<I", raw, pos)[0]
    if ln == NULL_STRING:
        return 4, None
    if ln == 0:
        return 4, ""
    if ln > MAX_STR or pos + 4 + ln > end:
        return None
    try:
        text = raw[pos + 4 : pos + 4 + ln].decode("utf-8")
    except UnicodeDecodeError:
        return None
    # Reject C0 controls (including NUL) and DEL; U+3000 and other Unicode
    # spaces are legitimate name characters (e.g. Chinese full-width space).
    if any(ord(c) < 32 or ord(c) == 0x7F for c in text):
        return None
    return 4 + ln, text


def _anchor_scan(raw: bytes, allowed: set[int] | None) -> list[int] | None:
    """Row anchors via LIS over dbid candidates (b12 lineage, hardened).

    Candidates are positions where a u32 DBID is directly followed by a valid
    length-prefixed UTF-8 string, deduplicated by DBID value (first
    occurrence). The longest strictly-increasing DBID sequence must match the
    declared record count exactly, otherwise the file is rejected.
    """
    n = struct.unpack_from("<I", raw, 8)[0]
    if n == 0:
        return []
    first: dict[int, int] = {}
    order: list[tuple[int, int]] = []
    end = len(raw)
    for pos in range(12, end - 3):
        v = struct.unpack_from("<I", raw, pos)[0]
        if v and (allowed is None or v in allowed) and v not in first:
            if _try_string(raw, pos + 4, end) is not None:
                first[v] = pos
                order.append((pos, v))
    tails: list[int] = []
    tail_idx: list[int] = []
    prev_idx: list[int] = [-1] * len(order)
    for i, (_, key) in enumerate(order):
        level = 0
        lo, hi = 0, len(tails)
        while lo < hi:
            mid = (lo + hi) // 2
            if tails[mid] < key:
                lo = mid + 1
            else:
                hi = mid
        level = lo
        if level == len(tails):
            tails.append(key)
            tail_idx.append(i)
        elif key < tails[level]:
            tails[level] = key
            tail_idx[level] = i
        if level:
            prev_idx[i] = tail_idx[level - 1]
    if not tail_idx or len(tails) != n:
        return None
    seq = []
    idx = tail_idx[-1]
    while idx >= 0:
        seq.append(order[idx][0])
        idx = prev_idx[idx]
    seq.reverse()
    return seq


def _row_slices(raw: bytes, anchors: list[int]) -> list[tuple[int, bytes]]:
    rows = []
    for i, start in enumerate(anchors):
        stop = anchors[i + 1] if i + 1 < len(anchors) else len(raw)
        rows.append((struct.unpack_from("<I", raw, start)[0], raw[start + 4 : stop]))
    return rows


def _walk_rows(raw: bytes, layout: list[tuple[str, int]]) -> list[tuple[int, int, bytes]] | None:
    """Exact row walk with a known layout.

    Rows start at the payload header end; each layout consumes to the next row
    start. Returns (offset, dbid, body) triples, or None on any mismatch.
    """
    n = struct.unpack_from("<I", raw, 8)[0]
    pos = 12
    rows = []
    end = len(raw)
    for i in range(n):
        if pos + 8 > end:
            return None
        dbid = struct.unpack_from("<I", raw, pos)[0]
        p = pos + 4
        for kind, width in layout:
            if kind == "str":
                got = _try_string(raw, p, end)
                if got is None:
                    return None
                p += got[0]
            else:
                if p + width > end:
                    return None
                p += width
        if i + 1 < n:
            if p + 4 > end:
                return None
            if struct.unpack_from("<I", raw, p)[0] <= dbid:
                return None
        elif p != end:
            return None
        rows.append((pos, dbid, raw[pos + 4 : p]))
        pos = p
    return rows


def _solve_slot(rows: list[bytes], state: list[int], end_state: list[int],
                memo: dict) -> list[tuple[str, int]] | None:
    """DFS slot solver shared by all rows.

    Returns the slot sequence [(kind, width)] where kind is 'str' or 'scalar'
    (width in bytes), such that every row consumes exactly its remaining bytes.
    """
    key = tuple(state)
    if key in memo:
        return memo[key]
    if all(state[i] == end_state[i] for i in range(len(rows))):
        memo[key] = []
        return []
    # every row must have bytes left unless it is finished
    if any(state[i] > end_state[i] for i in range(len(rows))):
        return None
    if all(state[i] >= end_state[i] for i in range(len(rows))):
        return None
    # try string first
    parsed = []
    ok = True
    for i, row in enumerate(rows):
        got = _try_string(row, state[i], end_state[i])
        if got is None:
            ok = False
            break
        parsed.append(got)
    if ok:
        nxt = [state[i] + parsed[i][0] for i in range(len(rows))]
        rest = _solve_slot(rows, nxt, end_state, memo)
        if rest is not None:
            memo[key] = [("str", 0)] + rest
            return memo[key]
    # try scalars of fixed widths; width must suit every row
    for width in (1, 2, 4, 8):
        if any(state[i] + width > end_state[i] for i in range(len(rows))):
            continue
        # scalar width w: reject if all rows could instead be strings here
        # (handled above); also reject widths that would obviously overrun
        nxt = [state[i] + width for i in range(len(rows))]
        rest = _solve_slot(rows, nxt, end_state, memo)
        if rest is not None:
            memo[key] = [("scalar", width)] + rest
            return memo[key]
    memo[key] = None
    return None


def infer_layout(row_bodies: list[bytes], max_rows: int = 400) -> list[tuple[str, int]] | None:
    """Infer the shared slot sequence for a table from many row bodies."""
    if not row_bodies:
        return None
    rows = row_bodies[:max_rows]
    state = [0] * len(rows)
    end_state = [len(r) for r in rows]
    import sys
    sys.setrecursionlimit(10000)
    return _solve_slot(rows, state, end_state, {})


def parse_row(body: bytes, layout: list[tuple[str, int]]) -> dict[str, Any]:
    """Decode one row body (excluding the leading u32 dbid) by its layout."""
    fields: list[dict[str, Any]] = []
    pos = 0
    for slot_kind, width in layout:
        if pos > len(body):
            return {"fields": fields, "overrun": True}
        if slot_kind == "str":
            got = _try_string(body, pos, len(body))
            if got is None:
                fields.append({"kind": "str", "status": "invalid", "offset": pos})
                pos += width or 4
                continue
            size, text = got
            fields.append({"kind": "str", "text": text, "offset": pos,
                           "size": size})
            pos += size
        else:
            value = body[pos : pos + width]
            fields.append({"kind": "scalar", "width": width, "offset": pos,
                           "hex": value.hex(),
                           "u32": struct.unpack_from("<I", body, pos)[0] if width == 4 else None,
                           "u16": struct.unpack_from("<H", body, pos)[0] if width == 2 else None,
                           "u8": value[0] if width == 1 else None})
            pos += width
    return {"fields": fields, "consumed": pos, "exact": pos == len(body)}


# True row grammars per lang-update table, derived by joint multi-language
# alignment (see reports/dbdat_decode/LANG_LAYER.md):
#   slots: sequence of "str" ([u32 len][utf-8], 0xffffffff = NULL) and
#          "s" (one byte); the slot at index count_index carries the u8 number
#          of name-variant records; variant record = [str][s][s][s].
#   tail:  slots consumed after the variant records (only table 3 has any).
TABLE_GRAMMARS: dict[int, dict[str, Any]] = {
    0: {"slots": ["str", "s", "str", "s", "CNT"], "count": 4, "tail": []},
    2: {"slots": ["str", "s", "CNT"], "count": 2, "tail": []},
    3: {"slots": ["str", "s", "str", "s", "str", "str", "str", "s", "str", "CNT"],
        "count": 9, "tail": ["s", "s"]},
    5: {"slots": ["str", "s", "str", "str", "str", "s", "str", "s", "CNT"],
        "count": 8, "tail": []},
    6: {"slots": ["str", "s", "str", "s", "CNT"], "count": 4, "tail": []},
    7: {"slots": ["str", "s"], "count": None, "tail": []},
    9: {"slots": ["str", "s", "str", "s", "str", "str", "CNT"], "count": 6,
        "tail": []},
    19: {"slots": ["str", "CNT"], "count": 1, "tail": []},
    21: {"slots": ["str", "str", "s", "s", "CNT"], "count": 4, "tail": []},
    23: {"slots": ["str", "s", "str", "s", "str", "s", "CNT"], "count": 6,
         "tail": []},
    25: {"slots": ["str", "s", "str", "s", "str", "CNT"], "count": 5, "tail": []},
    35: {"slots": ["s", "s", "CNT"], "count": 2, "tail": []},
    47: {"slots": ["str", "s", "str", "s", "CNT"], "count": 4, "tail": []},
    56: {"slots": [], "count": None, "tail": []},
}


def _grammar_walk_row(raw: bytes, pos: int, end: int, grammar: dict[str, Any]):
    """Parse one row starting at pos (u32 dbid). Returns
    (next_pos, fields, variants) or None on mismatch."""
    if pos + 4 > end:
        return None
    dbid = struct.unpack_from("<I", raw, pos)[0]
    p = pos + 4
    fields: list[dict[str, Any]] = []
    count = None
    slots = grammar["slots"]
    for i, slot in enumerate(slots):
        if slot == "CNT":
            if p >= end:
                return None
            count = raw[p]
            fields.append({"slot": i, "kind": "count", "value": count, "offset": p})
            p += 1
        elif slot == "str":
            got = _try_string(raw, p, end)
            if got is None:
                return None
            size, text = got
            fields.append({"slot": i, "kind": "str", "text": text,
                           "offset": p, "bytes": size})
            p += size
        else:
            if p >= end:
                return None
            fields.append({"slot": i, "kind": "s", "value": raw[p], "offset": p})
            p += 1
    variants: list[dict[str, Any]] = []
    if count:
        for k in range(count):
            got = _try_string(raw, p, end)
            if got is None:
                return None
            size, text = got
            if p + size + 3 > end:
                return None
            variants.append({"text": text, "offset": p, "bytes": size,
                             "flags": raw[p + size : p + size + 3].hex()})
            p += size + 3
    for slot in grammar["tail"]:
        if p >= end:
            return None
        fields.append({"kind": "s", "value": raw[p], "offset": p, "tail": True})
        p += 1
    return p, dbid, fields, variants


def grammar_walk(raw: bytes, table_id: int) -> list[dict[str, Any]] | None:
    """Whole-payload walk with the table's true grammar. None on any mismatch."""
    grammar = TABLE_GRAMMARS.get(table_id)
    if grammar is None:
        return None
    n = struct.unpack_from("<I", raw, 8)[0]
    pos = 12
    end = len(raw)
    rows = []
    prev = 0
    for i in range(n):
        got = _grammar_walk_row(raw, pos, end, grammar)
        if got is None:
            return None
        nxt, dbid, fields, variants = got
        if i + 1 < n:
            if nxt + 4 > end or struct.unpack_from("<I", raw, nxt)[0] <= dbid:
                return None
        elif nxt != end:
            return None
        rows.append({"offset": pos, "dbid": dbid, "fields": fields,
                     "variants": variants})
        prev = dbid
        pos = nxt
    return rows


class LangUpdateLayer:
    """Read-only accessor for lang_update_db.dat contents."""

    def __init__(self, db_dir: str | Path | None = None):
        self.lang_path = dbdat._archive_path(db_dir, "lang_update_db.dat").resolve()
        self.client_path = dbdat._archive_path(db_dir, "client_db.dat").resolve()
        if not self.lang_path.is_file():
            raise FileNotFoundError(self.lang_path)
        self.data, self.layout = dbdat._read_archive(self.lang_path)
        self._ent = {e["path"]: e for e in self.layout["entries"]}
        self._client_data = self._client_layout = None
        self._allowed: dict[int, set[int]] = {}
        self._fixed_records: dict[int, dict[int, dict[str, Any]]] = {}
        self._t3_names: dict[int, str] | None = None
        self._payloads: dict[str, bytes] = {}
        self._layouts: dict[int, list[tuple[str, int]] | None] = {}
        self._row_cache: dict[tuple[int, int], list[dict[str, Any]]] = {}

    # ---- payloads -------------------------------------------------
    def payload(self, name: str) -> bytes:
        if name not in self._payloads:
            entry = self._ent.get(f"lang_update_db/{name}.dat")
            if entry is None:
                raise KeyError(name)
            self._payloads[name] = dbdat._decompress_entry(
                self.data, self.layout["data_base"], entry)
        return self._payloads[name]

    def entry_names(self) -> list[str]:
        out = []
        for e in self.layout["entries"]:
            name = e["path"].split("/", 1)[1][:-4]
            if name.endswith("person_names"):
                out.append((name[:-12], "person_names", e["size"]))
            else:
                lid, tid = name.split("_", 1)
                out.append((lid, int(tid), e["size"]))
        return out

    # ---- client-side dbid candidates ------------------------------
    def _client_payload(self, table_id: int) -> bytes:
        # The install directory lives on a mounted volume; a transient read can
        # yield an incomplete archive view, so retry once before giving up.
        for attempt in range(2):
            if self._client_data is None or self._client_layout is None or attempt:
                self._client_data, self._client_layout = dbdat._read_archive(self.client_path)
            entry = next(
                (e for e in self._client_layout["entries"]
                 if dbdat._table_id(e["path"]) == table_id), None)
            if entry is not None:
                return dbdat._decompress_entry(
                    self._client_data, self._client_layout["data_base"], entry)
        raise KeyError(f"client table_{table_id} missing")

    def allowed_dbids(self, table_id: int) -> set[int]:
        if table_id not in self._allowed:
            raw = self._client_payload(table_id)
            allowed: set[int] = set()
            for pos in range(14, len(raw) - 7):
                if raw[pos:pos + 4] == raw[pos + 4:pos + 8]:
                    v = struct.unpack_from("<I", raw, pos)[0]
                    if 0 < v < 0x80000000:
                        allowed.add(v)
            self._allowed[table_id] = allowed
        return self._allowed[table_id]

    _fixed_layouts = {
        ("client_db.dat", 21): {"header_size": 14, "stride": 38,
                                "rdui_offset": 25, "duni_offset": 29},
        ("client_db.dat", 25): {"header_size": 14, "stride": 127,
                                "duni_offset": 118},
    }

    def client_fixed_record(self, table_id: int, dbid: int) -> dict[str, Any] | None:
        """Verified fixed-row record (duni, row index) from client_db."""
        archive = self.client_path.name
        layout = self._fixed_layouts.get((archive, table_id))
        if layout is None:
            return None
        cache = self._fixed_records.setdefault(table_id, {})
        if not cache:
            raw = self._client_payload(table_id)
            count = struct.unpack_from("<I", raw, 8)[0]
            if len(raw) != layout["header_size"] + count * layout["stride"] + 8:
                raise ValueError(f"client table_{table_id} size mismatch")
            for row_index in range(count):
                start = layout["header_size"] + row_index * layout["stride"]
                duni = struct.unpack_from("<Q", raw,
                                          start + layout["duni_offset"])[0]
                low, high = duni & 0xFFFFFFFF, duni >> 32
                if low != high:
                    continue
                record: dict[str, Any] = {
                    "archive": archive, "table_id": table_id,
                    "row_index": row_index, "db_unique_id": duni, "dbid": low,
                }
                if table_id == 21:
                    record["rdui"] = struct.unpack_from(
                        "<I", raw, start + layout["rdui_offset"])[0]
                    record["coordinates"] = {
                        "latitude_f32": struct.unpack_from("<f", raw, start + 17)[0],
                        "longitude_f32": struct.unpack_from("<f", raw, start + 21)[0],
                    }
                cache[low] = record
        return cache.get(dbid)

    # ---- per-language rows ----------------------------------------
    def client_table3_names(self) -> dict[int, str]:
        """club duni -> inline native name from client_db table_3 (partial).

        Club rows carry their duni as a repeated-u32 pair adjacent to the
        name (verified byte-level: Liverpool 676, Dalian Yifang 23,325,085,
        Dalian Chaoyue 23,245,672, Tianjin Quanjian 23,325,084, Dalian
        Professional 34,053,971). This extractor resolves the dense
        ``[langid][NULL][langid][langid]``-prefixed rows (one club per
        prefix, ~55.7k of ~84.3k clubs); sparse regions pack several club
        sub-records behind one prefix and are not disambiguated here.
        """
        cache = self._t3_names
        if cache is not None:
            return cache
        raw = self._client_payload(3)
        sigs: list[int] = []
        pos = 12
        end = len(raw)
        while pos + 16 <= end:
            if (struct.unpack_from("<I", raw, pos + 4)[0] == 0xFFFFFFFF
                    and 0 < struct.unpack_from("<I", raw, pos)[0] < 4096
                    and struct.unpack_from("<I", raw, pos)[0]
                    == struct.unpack_from("<I", raw, pos + 8)[0]
                    == struct.unpack_from("<I", raw, pos + 12)[0]):
                sigs.append(pos)
                pos += 16
            else:
                pos += 1
        found: dict[int, str] = {}
        last_uid = 0
        for i, s in enumerate(sigs):
            row_end = sigs[i + 1] - 1 if i + 1 < len(sigs) else end
            if row_end - s < 25:
                continue
            uid = struct.unpack_from("<I", raw, row_end - 8)[0]
            if uid <= last_uid:
                continue  # phantom signature inside name bytes
            p = s + 16
            name = None
            while p + 4 < row_end - 9:
                t = _try_string(raw, p, row_end - 9)
                if t is not None and t[1]:
                    name = t[1]
                    break
                p += 1
            if name:
                found[uid] = name
                last_uid = uid
        self._t3_names = found
        return found

    def client_table3_club_name(self, dbid: int) -> str | None:
        names = self.client_table3_names()
        if dbid in names:
            return names[dbid]
        # 1-byte-shifted convention: a repeated pair scanned 40 bytes back
        # from a club name lands on the previous row's duni straddled with
        # the row separator, reading as (duni) << 8 when duni < 2^24. The
        # club's own name is the first string AFTER that pair.
        raw = self._client_payload(3)
        x = dbid >> 8
        if x and dbid % 256 == 0:
            pair = struct.pack("<I", x) * 2
            i = raw.find(pair)
            if i >= 0:
                pos = i + 8
                end = min(len(raw), pos + 220)
                while pos + 4 <= end:
                    t = _try_string(raw, pos, end)
                    if t is not None and t[1]:
                        return t[1]
                    pos += 1
        return None

    def rows_for(self, language_id: int, table_id: int,
                 allowed: set[int] | None = None) -> list[dict[str, Any]]:
        """Parsed rows for one {language}_{table} payload."""
        cache_key = (language_id, table_id)
        if cache_key in self._row_cache:
            return self._row_cache[cache_key]
        raw = self.payload(f"{language_id}_{table_id}")
        count = struct.unpack_from("<I", raw, 8)[0]
        rows: list[dict[str, Any]] = []
        walked = grammar_walk(raw, table_id)
        if walked is not None:
            for entry in walked:
                fields = entry["fields"]
                primary = next(
                    (f.get("text") for f in fields if f["kind"] == "str"
                     and f.get("text")), None)
                extras = [v["text"] for v in entry["variants"] if v["text"]]
                rows.append({"dbid": entry["dbid"], "primary": primary,
                             "variants": extras, "fields": fields,
                             "anchor": "grammar"})
        else:
            if allowed is None:
                try:
                    allowed = self.allowed_dbids(table_id)
                except (KeyError, OSError):
                    allowed = None
            anchors = _anchor_scan(raw, allowed)
            if anchors is None:
                anchors = _anchor_scan(raw, None)
            if anchors is not None and len(anchors) == count:
                for dbid, body in _row_slices(raw, anchors):
                    got = _try_string(body, 0, len(body))
                    primary = got[1] if got else None
                    extras: list[str] = []
                    pos = got[0] if got else 1
                    while pos + 4 <= len(body):
                        t = _try_string(body, pos, len(body))
                        if t is not None and t[1]:
                            extras.append(t[1])
                            pos += t[0]
                        else:
                            pos += 1
                    rows.append({"dbid": dbid, "primary": primary,
                                 "variants": extras, "anchor": "lis-scan"})
        self._row_cache[cache_key] = rows
        return rows

    def table_layout(self, table_id: int) -> list[tuple[str, int]] | None:
        """Infer (and cache) the slot sequence of one table type.

        Bootstraps from any language file whose LIS anchors match the declared
        count; the solved layout must then walk that file exactly.
        """
        if table_id in self._layouts:
            return self._layouts[table_id]
        try:
            allowed = self.allowed_dbids(table_id)
        except KeyError:
            allowed = None
        saw_empty = False
        candidates: list[tuple[str, bytes]] = []
        for language_id in self.language_ids():
            try:
                raw = self.payload(f"{language_id}_{table_id}")
            except KeyError:
                continue
            count = struct.unpack_from("<I", raw, 8)[0]
            if count == 0:
                saw_empty = True
                continue
            if count == 1:
                # A single record must start immediately after the 12-byte
                # tad. header; no scan needed.
                candidates.append((str(language_id), raw))
                continue
            anchors = _anchor_scan(raw, allowed)
            if anchors is None:
                anchors = _anchor_scan(raw, None)
            if anchors is None or len(anchors) != count:
                continue
            candidates.append((str(language_id), raw))
        layout: list[tuple[str, int]] | None = None
        for language_id, raw in candidates:
            count = struct.unpack_from("<I", raw, 8)[0]
            if count == 1:
                anchors = [12]
            else:
                anchors = _anchor_scan(raw, allowed)
                if anchors is None:
                    anchors = _anchor_scan(raw, None)
            if anchors is None or len(anchors) != count:
                continue
            bodies = [body for _, body in _row_slices(raw, anchors)]
            if not bodies:
                continue
            solved = infer_layout(bodies[:150])
            if solved is None:
                continue
            if _walk_rows(raw, solved) is not None:
                layout = solved
                break
        if layout is None and saw_empty and not candidates:
            layout = []
        self._layouts[table_id] = layout
        return layout

    # ---- language inventory ---------------------------------------
    def language_ids(self) -> list[int]:
        ids = set()
        for e in self.layout["entries"]:
            name = e["path"].split("/", 1)[1][:-4]
            if name.endswith("person_names"):
                name = name[:-12]
            lid = name.split("_", 1)[0]
            ids.add(int(lid))
        return sorted(ids)

    def table_ids(self) -> list[int]:
        tids = set()
        for e in self.layout["entries"]:
            name = e["path"].split("/", 1)[1][:-4]
            if name.endswith("person_names"):
                continue
            tids.add(int(name.split("_", 1)[1]))
        return sorted(tids)

    def language_inventory(self) -> list[dict[str, Any]]:
        inv = []
        for lid in self.language_ids():
            tables = {}
            person = 0
            for e in self.layout["entries"]:
                name = e["path"].split("/", 1)[1][:-4]
                if name.endswith("person_names"):
                    if name[:-12] == str(lid):
                        person = e["size"]
                elif name.split("_", 1)[0] == str(lid):
                    tables[int(name.split("_", 1)[1])] = e["size"]
            inv.append({
                "language_id": lid,
                "language": language_label(lid),
                "table_payload_sizes": tables,
                "person_names_size": person,
            })
        return inv
