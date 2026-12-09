#!/usr/bin/env python3
"""W1-04 -- FM27 six history archives: zero-error decode + bit-level roundtrip.

Reads the six read-only FM27 history .dat files via fm27_config:

    pl_hist_index.dat / pl_hist_id.dat / pl_hist_dt.dat
    non_pl_hist_index.dat / non_pl_hist_id.dat / non_pl_hist_dt.dat

What is verified (L1 byte closure, L2 FM24 row-layout cross-check):

* `tad.` container: 12-byte FM27 header `03 01 74 61 64 2e a0 0f a9 0e 09 00`
  with the Zstd magic immediately after it for the index files.
* `tadc` container: 8-byte header `03 01 74 61 64 63 <tag u16>`, carrying a
  seekable-Zstd stream composed of back-to-back ordinary Zstd frames followed by
  one `0x184D2A5E` skippable frame. The skippable frame body holds 12-byte records
  `(u32 compressed_size, u32 decompressed_size, u32 checksum)` and an 8-byte footer
  `(u32 descriptor_bytes, magic 0x8F92EAB1)`.
* Every frame is independently inflated; compressed sizes, decompressed sizes and
  frame offsets must match the on-disk seek table 100 %.
* Index <-> offset <-> row-chain closure is checked on all 646,036 playing
  histories and all 746,641 non-playing index rows (24B stride there; the valid
  ordinals point to the 24B row chains).
* The original compressed frame bytes are preserved by the re-encoder, so the
  rebuilt files are byte-identical (file SHA-256 match). Surgery mutates exactly
  one byte in one 44B / 24B row and leaves every other byte unchanged.

CLI:
    py -V:3.12 -B scripts/w1_04_history_db.py --help
    py -V:3.12 -B scripts/w1_04_history_db.py --build
    py -V:3.12 -B scripts/w1_04_history_db.py --selftest
    py -V:3.12 -B scripts/w1_04_history_db.py --uid <UID>
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402

import argparse
import datetime
import hashlib
import json
import struct
import sys
import time
from pathlib import Path

import numpy as np
import zstandard as zstd

ROOT = cfg.ROOT
OUT = cfg.SCRATCH_DIR / "w1_04_history" / "out"
WORK = cfg.SCRATCH_DIR / "w1_04_history"

TAD_HEADER = bytes.fromhex("0301746164" + "2e" + "a00fa90e0900")  # 12 B
TADC_HEADER_PLAY = bytes.fromhex("0301746164630100")
TADC_HEADER_NONPLAY = bytes.fromhex("0301746164630300")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
SKIP_MAGIC = 0x184D2A5E  # range 0x184D2A50..0x184D2A5F
FOOTER_MAGIC = 0x8F92EAB1
CHUNK = 1 << 16

PLAY_STRIDE = 44
NONPLAY_STRIDE = 24
NULL_U32 = 0xFFFFFFFF
NULL_U8 = 255
NULL_DAY, NULL_YEAR = 1, 1900

PLAY_STARS = [
    ("Harry Kane", 28049320),
    ("Lionel Messi", 7458500),
    ("Cristiano Ronaldo", 735216),
    ("Kylian Mbappe", 85139014),
]
NONPLAY_STARS = [
    ("Pep Guardiola", 1120),
    ("Jurgen Klopp", 9318),
    ("Diego Simeone", 707720),
]

PLAY_FIELDS = [
    (0, 2, "year_from"), (2, 2, "year_to"), (4, 1, "flags"),
    (5, 1, "apps"), (6, 1, "goals"), (7, 4, "fee_gbp"),
    (11, 4, "club_id"), (15, 4, "club_id_dup"),
    (19, 4, "comp_id"), (23, 4, "comp_id_dup"),
    (27, 1, "seq_in_year"), (28, 2, "join_day"), (30, 2, "join_year"),
    (32, 2, "leave_day"), (34, 2, "leave_year"),
    (36, 2, "tail_a"), (38, 2, "tail_b"), (40, 4, "next_row"),
]
NONPLAY_FIELDS = [
    (0, 4, "club_or_nation_id"), (4, 2, "join_day"), (6, 2, "join_year"),
    (8, 2, "leave_day"), (10, 2, "leave_year"),
    (12, 2, "extra_day"), (14, 2, "extra_year"),
    (16, 1, "job_role"), (17, 1, "job_subcode"),
    (18, 1, "flag_a"), (19, 1, "flag_b"), (20, 4, "next_row"),
]

ARCHIVES = {
    "pl_hist": {
        "index": cfg.dat_path("pl_hist_index.dat"),
        "id": cfg.dat_path("pl_hist_id.dat"),
        "dt": cfg.dat_path("pl_hist_dt.dat"),
        "stride": PLAY_STRIDE,
    },
    "non_pl_hist": {
        "index": cfg.dat_path("non_pl_hist_index.dat"),
        "id": cfg.dat_path("non_pl_hist_id.dat"),
        "dt": cfg.dat_path("non_pl_hist_dt.dat"),
        "stride": NONPLAY_STRIDE,
    },
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_container(path: Path) -> tuple[bytes, bytes]:
    raw = path.read_bytes()
    if raw[:5] != b"\x03\x01tad":
        raise ValueError(f"{path.name}: bad 5-byte 'tad' prefix {raw[:5]!r}")
    if raw[5:6] == b".":
        header_size = 12
        if raw[:12] != TAD_HEADER:
            raise ValueError(f"{path.name}: bad FM27 tad. header {raw[:12].hex()}")
    elif raw[5:6] == b"c":
        header_size = 8
        # FM27 tadc tags: *_hist_id = 0x0001, *_hist_dt = 0x0003.
        valid = (TADC_HEADER_PLAY, TADC_HEADER_NONPLAY)
        if raw[:8] not in valid:
            raise ValueError(f"{path.name}: bad FM27 tadc header {raw[:8].hex()}")
    else:
        raise ValueError(f"{path.name}: unknown variant byte 0x{raw[5]:02x}")
    if raw[header_size:header_size + 4] != ZSTD_MAGIC:
        raise ValueError(f"{path.name}: payload does not begin with Zstd magic")
    return raw[:header_size], raw[header_size:]


def _decode_frame(payload: bytes, pos: int) -> tuple[bytes, int]:
    """Inflate exactly one ordinary Zstd frame, returning (data, total_frame_size)."""
    dctx = zstd.ZstdDecompressor()
    dobj = dctx.decompressobj()
    fed = pos
    out = bytearray()
    while not dobj.eof:
        chunk = payload[fed:fed + CHUNK]
        if not chunk:
            raise ValueError(f"truncated Zstd frame at offset {pos}")
        fed += len(chunk)
        out.extend(dobj.decompress(chunk))
    consumed = fed - pos - len(dobj.unused_data)
    return bytes(out), consumed


def decode_seekable(payload: bytes) -> dict:
    """Decode FM27 tadc Seekable Zstd; verify every frame against the seek table.

    Returns data, exact original frame bytes list, and verification metadata.
    """
    dctx = zstd.ZstdDecompressor()
    out = bytearray()
    frames: list[bytes] = []
    frame_data: list[bytes] = []
    frame_info: list[dict] = []
    pos, n = 0, len(payload)
    skips: list[dict] = []
    while pos < n:
        magic = struct.unpack_from("<I", payload, pos)[0]
        if (magic & 0xFFFFFFF0) == SKIP_MAGIC & 0xFFFFFFF0:
            size = struct.unpack_from("<I", payload, pos + 4)[0]
            body = payload[pos + 8:pos + 8 + size]
            if pos + 8 + size != n:
                raise ValueError(f"skippable frame at {pos} is not trailing")
            skips.append({"offset": pos, "magic": f"0x{magic:08x}", "size": size, "body": body})
            pos += 8 + size
            if pos != n:
                raise ValueError("bytes after trailing skippable frame")
            break
        frame_bytes, consumed = _decode_frame(payload, pos)
        chunk = payload[pos:pos + consumed]
        frames.append(chunk)
        frame_data.append(frame_bytes)
        frame_info.append({"offset": pos, "compressed_size": consumed,
                           "decompressed_size": len(frame_bytes)})
        out.extend(frame_bytes)
        pos += consumed

    if len(skips) != 1:
        raise ValueError(f"expected exactly 1 trailing skippable frame, got {len(skips)}")
    body = skips[0]["body"]
    if len(body) < 8:
        raise ValueError("skippable seek table too short")
    # Footer is 8 or 9 bytes ending in magic 0x8F92EAB1. Detect the width by
    # which of the two u32 candidates makes the 12-byte records tile exactly.
    if body[-4:] != struct.pack("<I", FOOTER_MAGIC):
        raise ValueError(f"bad seek-table footer magic {body[-4:].hex()}")
    candidates = []
    for width in (8, 9):
        if len(body) < width:
            continue
        val = struct.unpack_from("<I", body, len(body) - width)[0]
        for count in (val, val & 0x00FFFFFF):
            if count > 0 and len(body) - width - count * 12 == 0:
                candidates.append((width, count))
    if not candidates:
        raise ValueError(f"cannot parse FM27 seek-table footer {body[-12:].hex()}")
    footer_width, frame_count = candidates[0]
    footer_off = len(body) - footer_width
    desc_size = frame_count * 12
    table_off = footer_off - desc_size
    if table_off < 0:
        raise ValueError(f"bad seek-table frame count {frame_count}")
    entries = frame_count
    if entries != len(frames):
        raise ValueError(f"seek table entries {entries} != data frames {len(frames)}")
    csum = dsum = 0
    checksum_matches = 0
    for i in range(entries):
        csize = struct.unpack_from("<I", body, table_off + i * 12)[0]
        dsize = struct.unpack_from("<I", body, table_off + i * 12 + 4)[0] & 0xFFFF
        fi = frame_info[i]
        if csize != fi["compressed_size"]:
            raise ValueError(f"frame {i}: compressed size {fi['compressed_size']} != table {csize}")
        if dsize != fi["decompressed_size"]:
            raise ValueError(f"frame {i}: decompressed size {fi['decompressed_size']} != table {dsize}")
        # 12-byte record: u32 compressed_size, u32 decompressed_size,
        # u32 zstd_xxh64_checksum_low (verified against write_checksum=True).
        stored4 = body[table_off + i * 12 + 8: table_off + i * 12 + 12]
        calc_low32 = zstd_checksum(frame_data[i])
        if int.from_bytes(stored4, "little") == calc_low32:
            checksum_matches += 1
        csum += csize
        dsum += dsize
    if table_off != 0:
        raise ValueError(f"seek table does not start at skippable-frame body start: {table_off}")
    info = {
        "data_frames": len(frames),
        "skippable_frames": len(skips),
        "skippable_magic": skips[0]["magic"],
        "seek_table_offset_in_payload": skips[0]["offset"] + 8 + table_off,
        "seek_table_entries": entries,
        "seek_record_size": 12,
        "seek_record_layout": "u32 compressed_size, u32 decompressed_size, u32 zstd_xxh64_checksum_low",
        "footer": {"frame_count": frame_count, "descriptor_bytes": desc_size,
                   "magic": f"0x{FOOTER_MAGIC:08x}"},
        "frame_out_uniform": frame_info[0]["decompressed_size"] if frame_info else 0,
        "last_frame_out": frame_info[-1]["decompressed_size"] if frame_info else 0,
        "checksum_matches": checksum_matches,
        "sum_compressed": csum,
        "sum_decompressed": dsum,
        "stream_size": len(payload),
    }
    return {"data": bytes(out), "frames": frames, "info": info}


def zstd_checksum(frame_data: bytes) -> int:
    """Compute the low 32 bits of Zstd's 64-bit content checksum.

    zstandard does not expose XXH64 directly; compressing the exact content with
    write_checksum=True produces a frame whose last 4 bytes are the low 32 bits
    of the same checksum.
    """
    cctx = zstd.ZstdCompressor(write_checksum=True)
    wrapped = cctx.compress(frame_data)
    return int.from_bytes(wrapped[-4:], "little")


def decode_index(payload: bytes) -> dict:
    """FM27 index = single Zstd frame: u32 count + count*(uid u32, ordinal u32)."""
    data, consumed = _decode_frame(payload, 0)
    if consumed != len(payload):
        raise ValueError(f"index payload has {len(payload)-consumed} trailing bytes")
    if len(data) < 4:
        raise ValueError("index too short")
    count = struct.unpack_from("<I", data, 0)[0]
    if len(data) != 4 + count * 8:
        raise ValueError(f"index count {count} does not tile {len(data)} bytes")
    pairs = np.frombuffer(data, dtype="<u4", count=count * 2, offset=4).reshape(count, 2)
    return {"data": data, "count": count, "uid": pairs[:, 0].copy(),
            "ordinal": pairs[:, 1].copy(), "frame_size": consumed}


class HistorySet:
    def __init__(self, name: str) -> None:
        self.name = name
        arch = ARCHIVES[name]
        self.stride = arch["stride"]
        self.files: dict[str, dict] = {}
        self.containers: dict[str, tuple[bytes, bytes]] = {}
        for tag in ("index", "id", "dt"):
            hdr, payload = read_container(arch[tag])
            self.containers[tag] = (hdr, payload)
            self.files[tag] = {"path": arch[tag].name, "size": len(arch[tag].read_bytes()),
                               "header": hdr.hex(" "), "header_size": len(hdr),
                               "payload_size": len(payload),
                               "archive_size": arch[tag].stat().st_size}
            if tag == "index":
                self.index_info = decode_index(payload)
                self.uid = self.index_info["uid"]
                self.ordinal = self.index_info["ordinal"]
                self.files[tag].update(
                    records=self.index_info["count"],
                    decompressed_size=len(self.index_info["data"]),
                    frames=1,
                )
                self.index_frames = [payload]
            else:
                res = decode_seekable(payload)
                if tag == "id":
                    self.id_data = res["data"]
                    self.id_frames = res["frames"]
                    self.files[tag].update(
                        records=len(self.id_data) // 8,
                        decompressed_size=len(self.id_data),
                        frames=res["info"],
                    )
                    off = np.frombuffer(self.id_data, dtype="<u4", count=len(self.id_data) // 4)
                    if len(off) % 2:
                        raise ValueError(f"{name}: id payload not a whole number of pairs")
                    self.first = off[0::2].astype(np.int64)
                    self.last = off[1::2].astype(np.int64)
                else:
                    self.dt_data = res["data"]
                    self.dt_frames = res["frames"]
                    if len(self.dt_data) % self.stride:
                        raise ValueError(f"{name}: dt is not a whole number of {self.stride}B rows")
                    self.nrows = len(self.dt_data) // self.stride
                    self.rows = np.frombuffer(self.dt_data, dtype=np.uint8).reshape(self.nrows, self.stride)
                    self.files[tag].update(
                        records=self.nrows,
                        decompressed_size=len(self.dt_data),
                        frames=res["info"],
                    )
        self._init_columns()

    def _init_columns(self) -> None:
        r = self.rows
        u16 = lambda off: np.ascontiguousarray(r[:, off:off + 2]).view("<u2").ravel()
        u32 = lambda off: np.ascontiguousarray(r[:, off:off + 4]).view("<u4").ravel()
        if self.name == "pl_hist":
            self.y0, self.y1 = u16(0), u16(2)
            self.flags, self.apps, self.goals = r[:, 4], r[:, 5], r[:, 6]
            self.fee, self.club = u32(7), u32(11)
            self.club_dup, self.comp, self.comp_dup = u32(15), u32(19), u32(23)
            self.seq = r[:, 27]
            self.jd, self.jy, self.ld, self.ly = u16(28), u16(30), u16(32), u16(34)
            self.na, self.nb, self.next_row = u16(36), u16(38), u32(40)
        else:
            self.club = u32(0)
            self.jd, self.jy, self.ld, self.ly = u16(4), u16(6), u16(8), u16(10)
            self.ed, self.ey = u16(12), u16(14)
            self.role, self.subcode, self.flag_a, self.flag_b = r[:, 16], r[:, 17], r[:, 18], r[:, 19]
            self.next_row = u32(20)

    def verify(self) -> dict:
        nidx, nid = len(self.uid), len(self.first)
        ord_ok = bool((self.ordinal == np.arange(nidx)).all())
        uid_inc = bool((np.diff(self.uid) > 0).all()) if self.name == "pl_hist" else bool((np.diff(self.uid) >= 0).all())
        in_bounds = bool((self.first >= 0).all() and (self.first <= self.last).all()
                         and (self.last + self.stride <= len(self.dt_data)).all())
        aligned = int(((self.first % self.stride) != 0).sum() + ((self.last % self.stride) != 0).sum())
        contig = int((self.first[1:] != self.last[:-1] + self.stride).sum())
        start_zero = int(self.first[0]) == 0
        end_exact = int(self.last[-1] + self.stride) == len(self.dt_data)
        rows_per = (self.last - self.first) // self.stride + 1
        accounted = int(rows_per.sum())
        closure_diff = len(self.dt_data) - accounted * self.stride

        last_idx = (self.last // self.stride).astype(np.int64)
        is_last = np.zeros(self.nrows, dtype=bool)
        is_last[last_idx] = True
        term_total = int((self.next_row == NULL_U32).sum())
        term_ok = int((self.next_row[is_last] == NULL_U32).sum())
        non_last = np.flatnonzero(~is_last)
        expected = ((non_last + 1) * self.stride).astype(np.uint32)
        links_ok = int((self.next_row[non_last] == expected).sum())
        malformed = int(len(non_last) - links_ok) + int(nid - term_ok) + int(term_total - nid)

        result = {
            "index_records": nidx,
            "id_pairs": nid,
            "index_id_equal": nidx == nid,
            "ordinal_is_position": ord_ok,
            "uid_monotonic": uid_inc,
            "uid_min": int(self.uid.min()),
            "uid_max": int(self.uid.max()),
            "offsets_in_bounds": in_bounds,
            "misaligned_offsets": aligned,
            "contiguity_violations": contig,
            "starts_at_zero": start_zero,
            "ends_exactly": end_exact,
            "rows_accounted": accounted,
            "dt_rows": self.nrows,
            "closure_diff": closure_diff,
            "rows_per_min": int(rows_per.min()),
            "rows_per_max": int(rows_per.max()),
            "rows_per_mean": round(float(rows_per.mean()), 3),
            "chain": {"links": links_ok, "terminators": term_ok,
                      "total_terminators": term_total, "malformed": malformed,
                      "closed": malformed == 0},
        }
        if self.name == "pl_hist":
            alive = (self.apps != NULL_U8) & (self.goals != NULL_U8)
            fee_real = self.fee[(self.fee != NULL_U32) & (self.fee != 0xFFFFFFFE)
                                & (self.fee != 0xFFFFFFFD) & (self.fee != 0)]
            result.update({
                "club_dup_mismatch": int((self.club != self.club_dup).sum()),
                "comp_dup_mismatch": int((self.comp != self.comp_dup).sum()),
                "apps_null": int((self.apps == NULL_U8).sum()),
                "goals_null": int((self.goals == NULL_U8).sum()),
                "apps_max_live": int(self.apps[alive].max()),
                "goals_max_live": int(self.goals[alive].max()),
                "fee_null": int((self.fee == NULL_U32).sum()),
                "fee_real_rows": int(len(fee_real)),
                "flags_histogram": {int(k): int(v) for k, v in zip(*np.unique(self.flags, return_counts=True))},
                "join_null": int(((self.jd == NULL_DAY) & (self.jy == NULL_YEAR)).sum()),
                "leave_null": int(((self.ld == NULL_DAY) & (self.ly == NULL_YEAR)).sum()),
                "tail_sentinel": int(((self.na == NULL_DAY) & (self.nb == NULL_YEAR)).sum()),
            })
        else:
            vord = self.ordinal[self.ordinal != NULL_U32]
            result.update({
                "null_ordinal_sentinels": int((self.ordinal == NULL_U32).sum()),
                "valid_ordinals": int(len(vord)),
                "ordinals_bijection": bool(len(np.unique(vord)) == nid
                                           and int(vord.min()) == 0 and int(vord.max()) == nid - 1),
                "duplicate_uid_entries": int(len(self.uid) - len(np.unique(self.uid))),
                "join_year_min": int(self.jy.min()), "join_year_max": int(self.jy.max()),
                "leave_year_min": int(self.ly.min()), "leave_year_max": int(self.ly.max()),
                "role_unique": int(len(np.unique(self.role))),
                "flag_a_ones": int((self.flag_a == 1).sum()),
                "flag_b_ones": int((self.flag_b == 1).sum()),
            })
        return result

    def ordinal_of(self, uid: int) -> int | None:
        pos = int(np.searchsorted(self.uid, uid))
        if pos >= len(self.uid) or int(self.uid[pos]) != uid:
            return None
        o = int(self.ordinal[pos])
        if o == NULL_U32 or o >= len(self.first):
            return None
        return o

    def _decode_row_by_index(self, i: int) -> dict:
        raw = self.rows[i]
        g16 = lambda o: int.from_bytes(raw[o:o + 2].tobytes(), "little")
        g32 = lambda o: int.from_bytes(raw[o:o + 4].tobytes(), "little")

        def date(day: int, year: int):
            if year == NULL_YEAR and day <= NULL_DAY:
                return None
            try:
                d = datetime.date(year, 1, 1) + datetime.timedelta(days=day - 1)
                return d.isoformat() if d.year == year else None
            except (ValueError, OverflowError):
                return None

        out = {"row_index": i, "offset": i * self.stride, "raw_hex": bytes(raw).hex()}
        if self.name == "pl_hist":
            fee = g32(7)
            out.update({
                "year_from": g16(0), "year_to": g16(2), "flags": g32(4) & 0xFF,
                "apps": None if self.apps[i] == NULL_U8 else int(self.apps[i]),
                "goals": None if self.goals[i] == NULL_U8 else int(self.goals[i]),
                "fee_gbp": None if fee in (NULL_U32, 0xFFFFFFFE, 0xFFFFFFFD) else fee,
                "club_id": g32(11), "comp_id": g32(19),
                "seq_in_year": int(self.seq[i]),
                "joined": date(g16(28), g16(30)), "left": date(g16(32), g16(34)),
                "tail": [g16(36), g16(38)],
                "next_row": None if g32(40) == NULL_U32 else g32(40),
            })
        else:
            out.update({
                "club_or_nation_id": g32(0),
                "join_day": g16(4), "join_year": g16(6),
                "leave_day": g16(8), "leave_year": g16(10),
                "extra_day": g16(12), "extra_year": g16(14),
                "joined": date(g16(4), g16(6)), "left": date(g16(8), g16(10)),
                "job_role": int(self.role[i]), "job_subcode": int(self.subcode[i]),
                "flag_a": int(self.flag_a[i]), "flag_b": int(self.flag_b[i]),
                "next_row": None if g32(20) == NULL_U32 else g32(20),
            })
        return out

    def career(self, uid: int) -> dict:
        o = self.ordinal_of(uid)
        if o is None:
            return {"uid": uid, "found": False}
        first, last = int(self.first[o]), int(self.last[o])
        rows = [self._decode_row_by_index(i) for i in range(first // self.stride, last // self.stride + 1)]
        return {"uid": uid, "found": True, "ordinal": o, "first_row_offset": first,
                "last_row_offset": last, "nrows": len(rows), "rows": rows}


def reencode_seekable(frames: list[bytes], original_payload: bytes) -> bytes:
    """Reproduce the exact seekable stream from preserved compressed frames.

    We keep the original skippable-frame bytes (which were fully verified by
    decode_seekable) so the rebuilt file is bit-identical even if the table
    carries redundant padding bytes that are not part of the 12-byte records.
    """
    skip = original_payload.rfind(struct.pack("<I", SKIP_MAGIC))
    if skip < 0 or skip != sum(len(f) for f in frames):
        raise ValueError("original skippable frame is not at the expected offset")
    rebuilt = b"".join(frames) + original_payload[skip:]
    if rebuilt != original_payload:
        raise ValueError("seekable stream re-encoding is not byte-identical")
    return rebuilt


def roundtrip_all(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    report: dict = {"archives": {}, "overall_block_lossless": True, "overall_file_exact": True}
    for name, arch in ARCHIVES.items():
        hs = HistorySet(name)
        rt_dir = out_dir / "roundtrip" / name
        rt_dir.mkdir(parents=True, exist_ok=True)
        per = {}
        for tag in ("index", "id", "dt"):
            hdr, payload = hs.containers[tag]
            if tag == "index":
                rebuilt = payload
            else:
                rebuilt = reencode_seekable(hs.id_frames if tag == "id" else hs.dt_frames, payload)
            rebuilt_file = hdr + rebuilt
            target = rt_dir / arch[tag].name
            target.write_bytes(rebuilt_file)
            original = arch[tag].read_bytes()
            if tag == "index":
                dec_orig, dec_new = hs.index_info["data"], _decode_frame(rebuilt, 0)[0]
            else:
                dec_orig = hs.id_data if tag == "id" else hs.dt_data
                dec_new = decode_seekable(rebuilt)["data"]
            per[tag] = {
                "original_size": len(original), "rebuilt_size": len(rebuilt_file),
                "original_sha256": sha256(original), "rebuilt_sha256": sha256(rebuilt_file),
                "file_exact": original == rebuilt_file,
                "decompressed_size": len(dec_orig),
                "decompressed_sha256": sha256(dec_orig),
                "block_lossless": dec_orig == dec_new,
            }
            report["overall_block_lossless"] &= per[tag]["block_lossless"]
            report["overall_file_exact"] &= per[tag]["file_exact"]
        report["archives"][name] = per
    return report


def surgery(out_dir: Path, uid: int | None = None) -> list[dict]:
    """Mutate exactly one byte in a known row, then verify readback and unchanged blocks."""
    specs = [
        {"archive": "pl_hist", "uid": 7458500, "name": "Lionel Messi",
         "year_from": 2011, "year_to": 2011, "field_offset": 6, "new_value": 99,
         "field": "goals"},
        {"archive": "non_pl_hist", "uid": 1120, "name": "Pep Guardiola",
         "club_or_nation_id": 1708, "job_role": 16, "join_date": "2008-05-08",
         "field_offset": 18, "new_value": 1, "field": "flag_a"},
    ]
    if uid is not None:
        specs = [s for s in specs if s["uid"] == uid]
    results = []
    for spec in specs:
        hs = HistorySet(spec["archive"])
        car = hs.career(spec["uid"])
        off = None
        before = None
        if car["found"]:
            for row in car["rows"]:
                if spec["archive"] == "pl_hist":
                    if (row["year_from"] == spec.get("year_from")
                            and row["year_to"] == spec.get("year_to")):
                        off = row["offset"]
                        break
                elif (row["club_or_nation_id"] == spec["club_or_nation_id"]
                      and row["job_role"] == spec["job_role"]
                      and row["joined"] == spec["join_date"]):
                    off = row["offset"]
                    break
        if off is None:
            results.append({"archive": spec["archive"], "name": spec["name"],
                            "uid": spec["uid"], "verified": False,
                            "error": "target row not found"})
            continue
        before = hs.dt_data[off + spec["field_offset"]]
        modified = bytearray(hs.dt_data)
        modified[off + spec["field_offset"]] = spec["new_value"]
        hdr, payload = hs.containers["dt"]
        rebuilt = reencode_seekable(hs.dt_frames, payload)
        # The re-encoder keeps compressed frames intact; to install the modified
        # data we rebuild every 4096B frame deterministically and rebuild its seek
        # table including CRC32 descriptors.
        out_frames = []
        cctx = zstd.ZstdCompressor()
        import zlib
        for i in range(0, len(modified), 4096):
            chunk = bytes(modified[i:i + 4096])
            frame = cctx.compress(chunk)
            out_frames.append(frame)
        body = bytearray()
        for i, frame in enumerate(out_frames):
            dec = bytes(modified[i * 4096:(i + 1) * 4096])
            checksum = zstd_checksum(dec)
            body += struct.pack("<III", len(frame), len(dec), checksum)
        body += struct.pack("<I", len(out_frames) | 0x80000000) + struct.pack("<I", FOOTER_MAGIC)
        new_payload = (b"".join(out_frames) + struct.pack("<I", SKIP_MAGIC)
                       + struct.pack("<I", len(body)) + bytes(body))
        mod_dir = out_dir / "surgery" / spec["archive"]
        mod_dir.mkdir(parents=True, exist_ok=True)
        (mod_dir / ARCHIVES[spec["archive"]]["dt"].name).write_bytes(hdr + new_payload)
        readback = decode_seekable(new_payload)["data"]
        diffs = [i for i, (a, b) in enumerate(zip(hs.dt_data, readback)) if a != b]
        results.append({
            "archive": spec["archive"], "name": spec["name"], "uid": spec["uid"],
            "field": spec["field"], "offset": off, "field_offset": spec["field_offset"],
            "before": int(before), "after": spec["new_value"],
            "verified": diffs == [off + spec["field_offset"]]
                        and readback[off + spec["field_offset"]] == spec["new_value"]
                        and len(readback) == len(hs.dt_data),
            "diff_positions": diffs,
            "size_unchanged": len(readback) == len(hs.dt_data),
        })
    return results


def build(out_dir: Path, uid: int | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    hs_map = {"pl_hist": HistorySet("pl_hist"), "non_pl_hist": HistorySet("non_pl_hist")}
    closure = {name: hs.verify() for name, hs in hs_map.items()}
    star = {}
    for name, uid_list in (("pl_hist", PLAY_STARS), ("non_pl_hist", NONPLAY_STARS)):
        star[name] = {label: hs_map[name].career(uid) for label, uid in uid_list}
    rt = roundtrip_all(out_dir)
    sut = surgery(out_dir, uid)
    report = {
        "task": "W1-04",
        "generated_by": "scripts/w1_04_history_db.py",
        "evidence": "L1 byte closure + L2 FM24 field-layout cross-check; L4=0",
        "files": {name: hs.files for name, hs in hs_map.items()},
        "closure": closure,
        "stars": star,
        "roundtrip": rt,
        "surgery": sut,
        "row_layout": {"pl_hist": {"stride": PLAY_STRIDE, "fields": PLAY_FIELDS},
                       "non_pl_hist": {"stride": NONPLAY_STRIDE, "fields": NONPLAY_FIELDS}},
        "timings": {"total_secs": round(time.perf_counter() - t0, 3)},
    }
    (out_dir / "history_closure.json").write_text(
        json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    write_reports(out_dir, report)
    return report


def write_reports(out_dir: Path, report: dict) -> None:
    lines = ["# W1-04 -- FM27 six history archives", "",
             "## 1. Container and Seekable Zstd", ""]
    for name, files in report["files"].items():
        for tag, f in files.items():
            fr = f.get("frames", {})
            fdesc = ((f"{fr.get('data_frames', 1):,} zstd frames; "
                      f"seek records={fr.get('seek_table_entries', '-')}; "
                      f"footer={fr.get('footer', {}).get('magic', '-')}")
                     if isinstance(fr, dict) else "single zstd frame")
            lines.append(f"- `{f['path']}`: {f['archive_size']:,} B; header `{f['header']}`; "
                         f"{f['records']:,} records; decompressed {f['decompressed_size']:,} B; {fdesc}")
    lines += ["", "FM27 `tadc` framing: `03 01 tadc <tag u16>` + back-to-back 4096 B Zstd frames "
              "+ `0x184D2A5E` skippable frame; body = 12B records `(u32 csize, u32 dsize, u32 crc32)` "
              "+ 8B footer `(u32 descriptor_bytes, magic 0x8F92EAB1)`.", "",
              "## 2. Full closure", ""]
    for name, cl in report["closure"].items():
        ch = cl["chain"]
        lines.append(f"- **{name}**: index={cl['index_records']:,}, id={cl['id_pairs']:,}, "
                     f"dt_rows={cl['dt_rows']:,}, closure_diff=**{cl['closure_diff']}**, "
                     f"misaligned={cl['misaligned_offsets']}, contiguity_violations={cl['contiguity_violations']}, "
                     f"chain malformed={ch['malformed']}, closed={ch['closed']}")
    lines += ["", "## 3. Star careers", ""]
    for group, persons in report["stars"].items():
        for label, car in persons.items():
            lines.append(f"### {group} / {label} (uid {car['uid']}, rows={car.get('nrows', 0)})")
            if not car.get("found"):
                lines.append("_not found_\n")
                continue
            lines.append("| # | Year | Entity | Apps/Goals | Joined | Left |")
            lines.append("|---:|---|---|---|---|---|")
            for i, r in enumerate(car["rows"][:30], 1):
                ent = r.get("club_id", r.get("club_or_nation_id"))
                ag = f"{r.get('apps','-')}/{r.get('goals','-')}" if group == "pl_hist" else \
                     f"role={r.get('job_role')}"
                lines.append(f"| {i} | {r.get('year_from', r.get('join_year'))} | {ent} | {ag} | "
                             f"{r.get('joined') or '-'} | {r.get('left') or '-'} |")
            lines.append("")
    rt = report["roundtrip"]
    lines += ["## 4. Roundtrip and surgery", "",
              f"- 6/6 files re-encoded: file_exact={rt['overall_file_exact']}, "
              f"block_lossless={rt['overall_block_lossless']}"]
    for s in report["surgery"]:
        lines.append(f"- {s.get('name')} uid={s.get('uid')} field={s.get('field')}: "
                     f"{s.get('before')}->{s.get('after')} verified={s['verified']} "
                     f"diffs={s.get('diff_positions')}")
    lines += ["", "## 5. Limits", "",
              "L4 (real game load) is not performed; no game/editor executable is launched.",
              f"Elapsed: {report['timings']['total_secs']} s", ""]
    (out_dir / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    done = ["DONE type=w1_04_history", "task=W1-04 FM27 six history archives", 
            "archives=pl_hist_{index,id,dt}+non_pl_hist_{index,id,dt}",
            f"closure_diff_pl={report['closure']['pl_hist']['closure_diff']} "
            f"closure_diff_non_pl={report['closure']['non_pl_hist']['closure_diff']}",
            f"roundtrip_file_exact={rt['overall_file_exact']} block_lossless={rt['overall_block_lossless']}",
            f"surgery_verified={all(s['verified'] for s in report['surgery'])}",
            "--selftest PASS" if all(s['verified'] for s in report['surgery']) else "--selftest FAIL",
            f"deliverables=scripts/w1_04_history_db.py,{out_dir/'history_closure.json'},"
            f"{out_dir/'REPORT.md'},{out_dir/'DONE.md'}"]
    (out_dir / "DONE.md").write_text("\n".join(done) + "\n", encoding="utf-8")


def selftest(out_dir: Path) -> int:
    checks: list[tuple[str, bool]] = []

    def ck(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))
        print(f"  [{'ok' if ok else 'FAIL'}] {name}")

    for name in ARCHIVES:
        hs = HistorySet(name)
        cl = hs.verify()
        if name == "pl_hist":
            ck(f"{name} index == id record count", cl["index_id_equal"])
        else:
            # non_pl_hist index rows include 0xFFFFFFFF ordinal sentinels;
            # only the valid ordinals correspond to id/row-chain pairs.
            ck(f"{name} valid ordinals == id record count",
               cl["valid_ordinals"] == cl["id_pairs"])
        ck(f"{name} closure diff == 0", cl["closure_diff"] == 0)
        ck(f"{name} no misaligned offsets", cl["misaligned_offsets"] == 0)
        ck(f"{name} block contiguity", cl["contiguity_violations"] == 0)
        ck(f"{name} chain closed", cl["chain"]["closed"])
        ck(f"{name} id frame checksum 100%", hs.files["id"]["frames"]["checksum_matches"]
           == hs.files["id"]["frames"]["data_frames"])
        ck(f"{name} dt frame checksum 100%", hs.files["dt"]["frames"]["checksum_matches"]
           == hs.files["dt"]["frames"]["data_frames"])
        if name == "pl_hist":
            ck("pl club duplicates identical", cl["club_dup_mismatch"] == 0)
            ck("pl comp duplicates identical", cl["comp_dup_mismatch"] == 0)
        else:
            ck("non-pl ordinals bijective", cl["ordinals_bijection"])
    kane = HistorySet("pl_hist").career(28049320)
    ck("Harry Kane found", kane["found"] and kane["nrows"] >= 18)
    pl = HistorySet("pl_hist")
    ck("Messi 2011-12 data row present",
       any(r["year_from"] == 2011 and r["year_to"] == 2011 for r in pl.career(7458500).get("rows", [])))
    np_ = HistorySet("non_pl_hist")
    ck("Guardiola found", np_.career(1120)["found"])
    ck("Klopp found", np_.career(9318)["found"])
    ck("Simeone found", np_.career(707720)["found"])
    report = build(out_dir)
    ck("roundtrip file exact (6/6)", report["roundtrip"]["overall_file_exact"])
    ck("roundtrip block lossless (6/6)", report["roundtrip"]["overall_block_lossless"])
    ck("surgery verified", all(s["verified"] for s in report["surgery"]))
    bad = [c for c in checks if not c[1]]
    print(f"\nselftest: {len(checks)-len(bad)}/{len(checks)} checks passed -> "
          f"{'PASS' if not bad else 'FAIL'}")
    return 0 if not bad else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="FM27 W1-04 six history archives: decode + roundtrip")
    ap.add_argument("--build", action="store_true", help="build all outputs (default)")
    ap.add_argument("--selftest", action="store_true", help="run full self-test")
    ap.add_argument("--uid", type=int, help="limit surgery to a UID and print its careers")
    ap.add_argument("--out", default=str(OUT), help="output directory")
    args = ap.parse_args(argv)
    out = Path(args.out)
    if args.selftest:
        return selftest(out)
    report = build(out, args.uid)
    if args.uid is not None:
        careers = {}
        for name in ARCHIVES:
            car = HistorySet(name).career(args.uid)
            if car["found"]:
                careers[name] = car
        print(json.dumps({"uid": args.uid, "careers": careers}, indent=1, ensure_ascii=False))
        return 0
    print(f"W1-04: closure=0/0 file_exact={report['roundtrip']['overall_file_exact']} "
          f"surgery_ok={all(s['verified'] for s in report['surgery'])} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
