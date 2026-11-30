"""Offline codecs for FM localization templates, compiled entries, and preload pairs."""
from __future__ import annotations

import argparse
import re
import struct
import sys
from typing import Iterable, Iterator

import zstandard as zstd

from w2_02_containers import zstd_frame_checksum

LTC_MAGIC = bytes.fromhex("030163746c2e1000")
LTP_MAGIC = bytes.fromhex("030170746c2e0400")
LTC_DATA_VERSION = 1001
LTC_CHUNK = 4096
ID_TAG_SHIFT = 28
ID_KEY_MASK = (1 << ID_TAG_SHIFT) - 1
OFFSET_FLAG_BIT = 0x80000000

LTF_KEY_RE = re.compile(r"^KEY-(\d+)(-[MFAB]+)?: ?(.*)$")
LTF_STR_RE = re.compile(r"^STR-(\d+): ?(.*)$")
LTF_COMMENT_RE = re.compile(r"\[COMMENT[A-Z_]*[: ].*\]$")
LTF_NOTE_RE = re.compile(r"\[(?!%)[^\[\]]+\]$")

TOKEN_ENTITY_RE = re.compile(r"\[%([^\[\]#]+)#([^\[\]]*)\]")
TOKEN_BRACE_RE = re.compile(r"\{([^{}]*)\}")
TOKEN_ANGLE_RE = re.compile(r"<([^<>]{1,80})>")


class LtcError(ValueError):
    pass


def _require(ok, message):
    if not ok:
        raise LtcError(message)


# ---------------------------------------------------------------- .ltc 解码
def decode_ltc(raw: bytes) -> dict:
    """把未压缩 .ltc 全量解码为可 JSON 化对象；任何结构不一致即抛错。"""
    _require(len(raw) >= 24 and raw[:8] == LTC_MAGIC, "bad .ltc magic")
    data_size, flags = struct.unpack_from("<II", raw, 8)
    name_len = struct.unpack_from("<I", raw, 16)[0]
    _require(0 < name_len < 256 and 20 + name_len <= len(raw), "bad name_len")
    name = raw[20:20 + name_len].decode("utf-8")
    idx = 8 + data_size
    _require(20 + name_len + 4 <= idx <= len(raw) - 4, "bad data_size")
    version = struct.unpack_from("<I", raw, 20 + name_len)[0]
    count = struct.unpack_from("<I", raw, idx)[0]
    _require(idx + 4 + count * 8 <= len(raw), "index overruns file")

    entries = []
    p = 20 + name_len + 4
    prev_key = -1
    for j in range(count):
        sid, off = struct.unpack_from("<II", raw, idx + 4 + j * 8)
        key = sid & ID_KEY_MASK
        _require(key >= prev_key, f"index not key-sorted at entry {j}")
        prev_key = key
        _require(p - 8 == (off & ~OFFSET_FLAG_BIT),
                 f"entry {j}: offset does not match contiguous record layout")
        _require(p < idx, f"entry {j}: record overruns data region")
        nstr = raw[p]
        _require(1 <= nstr <= 64, f"entry {j}: implausible string count {nstr}")
        q = p + 1
        texts = []
        for _ in range(nstr):
            _require(q + 4 <= idx, f"entry {j}: string header overruns data region")
            ln = struct.unpack_from("<I", raw, q)[0]
            _require(q + 4 + ln <= idx, f"entry {j}: string overruns data region")
            texts.append(raw[q + 4:q + 4 + ln].decode("utf-8"))
            q += 4 + ln
        entries.append({
            "id": sid, "tag": sid >> ID_TAG_SHIFT, "key": key,
            "offset_flag": 1 if off & OFFSET_FLAG_BIT else 0,
            "record_flag": nstr, "text": texts[0], "variants": texts[1:],
        })
        p = q
    _require(p == idx, "data region not exactly consumed by records")

    table_blocks = []
    pos = idx + 4 + count * 8
    while pos < len(raw):
        _require(pos + 2 <= len(raw), "truncated table block")
        ntables = struct.unpack_from("<H", raw, pos)[0]
        pos += 2
        tables = []
        for _ in range(ntables):
            _require(pos + 3 <= len(raw), "truncated table header")
            tflag, npairs = struct.unpack_from("<BH", raw, pos)
            pos += 3
            pairs = []
            for _ in range(npairs):
                pair = []
                for _ in range(2):
                    _require(pos + 4 <= len(raw), "truncated table string")
                    ln = struct.unpack_from("<I", raw, pos)[0]
                    _require(pos + 4 + ln <= len(raw), "table string overruns file")
                    pair.append(raw[pos + 4:pos + 4 + ln].decode("utf-8"))
                    pos += 4 + ln
                pairs.append(pair)
            tables.append({"flag": tflag, "pairs": pairs})
        table_blocks.append(tables)
    return {
        "magic": raw[:8].hex(), "data_size": data_size, "flags": flags,
        "name": name, "version": version, "count": count,
        "entries": entries, "table_blocks": table_blocks,
    }


# ---------------------------------------------------------------- .ltc 编码
def encode_ltc(obj: dict) -> bytes:
    """由 decode_ltc 的对象重建未压缩 .ltc；对实测 21 语言逐字节等价。"""
    name = obj["name"].encode("utf-8")
    records = bytearray()
    records += struct.pack("<I", obj.get("version", LTC_DATA_VERSION))
    offsets = []
    for e in obj["entries"]:
        offsets.append(20 + len(name) + len(records) - 8)
        texts = [e["text"]] + list(e.get("variants", []))
        records += bytes((len(texts),))
        for t in texts:
            data = t.encode("utf-8")
            records += struct.pack("<I", len(data)) + data
    data_size = 12 + len(name) + len(records)
    out = bytearray()
    out += LTC_MAGIC
    out += struct.pack("<III", data_size, obj.get("flags", 0), len(name))
    out += name
    out += records
    out += struct.pack("<I", len(obj["entries"]))
    for e, off in zip(obj["entries"], offsets):
        flag = OFFSET_FLAG_BIT if e.get("offset_flag") else 0
        out += struct.pack("<II", e["id"], off | flag)
    for tables in obj.get("table_blocks", []):
        out += struct.pack("<H", len(tables))
        for t in tables:
            out += struct.pack("<BH", t.get("flag", 1), len(t["pairs"]))
            for a, b in t["pairs"]:
                for s in (a, b):
                    data = s.encode("utf-8")
                    out += struct.pack("<I", len(data)) + data
    return bytes(out)


# ------------------------------------------------- multi-frame zstd 成员压缩
# 成员 = N 个数据帧(明文 4096B/帧, 末帧更短) + 1 个 zstd skippable 帧
# (magic 0x184D2A5E)，其载荷为随机访问帧索引：
#   N × [u32 packed_size][u32 plain_size][u32 xxh64_low32(明文)]
#   + 9B 尾部 [u32 N][u32 0x92EAB180][u8 0x8F]（全部成员实测一致）
SKIPPABLE_MAGIC = 0x184D2A5E
INDEX_TRAILER_CONST = 0x92EAB180
INDEX_TRAILER_VER = 0x8F
ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"


def _xxh64_lo32(data: bytes) -> int:
    return zstd_frame_checksum(data)


def split_member(packed: bytes) -> tuple[list[tuple[bytes, bytes]], bytes | None]:
    """拆成员为 (数据帧[(压缩字节, 明文)], skippable 索引载荷或 None)。"""
    frames = []
    payload = None
    pos = 0
    mv = memoryview(packed)
    dec = zstd.ZstdDecompressor()
    while pos < len(packed):
        _require(pos + 8 <= len(packed), f"truncated frame header at {pos}")
        magic = struct.unpack_from("<I", packed, pos)[0]
        if 0x184D2A50 <= magic <= 0x184D2A5F:
            size = struct.unpack_from("<I", packed, pos + 4)[0]
            _require(pos + 8 + size == len(packed),
                     "skippable frame not at member tail")
            payload = packed[pos + 8:pos + 8 + size]
            pos += 8 + size
            continue
        _require(bytes(mv[pos:pos + 4]) == ZSTD_MAGIC, f"no zstd magic at {pos}")
        dobj = dec.decompressobj()
        plain = dobj.decompress(mv[pos:])
        _require(dobj.eof, f"truncated zstd frame at {pos}")
        consumed = len(packed) - pos - len(dobj.unused_data)
        _require(consumed > 0, f"zstd frame made no progress at {pos}")
        frames.append((packed[pos:pos + consumed], plain))
        pos += consumed
    return frames, payload


def decode_frame_index(payload: bytes, frames: list) -> dict:
    """校验帧索引与数据帧逐一对应（尺寸 + XXH64 低 32 位校验和）。"""
    n = len(frames)
    _require(len(payload) == n * 12 + 9, "frame index length mismatch")
    entries = []
    for j, (fb, pl) in enumerate(frames):
        ps, us, ck = struct.unpack_from("<III", payload, j * 12)
        _require(ps == len(fb) and us == len(pl), f"frame {j}: index size mismatch")
        _require(ck == _xxh64_lo32(pl), f"frame {j}: checksum mismatch")
        entries.append((ps, us, ck))
    cnt, const, ver = struct.unpack_from("<IIB", payload, n * 12)
    _require(cnt == n and const == INDEX_TRAILER_CONST and ver == INDEX_TRAILER_VER,
             "frame index trailer mismatch")
    return {"entries": entries, "trailer": [cnt, const, ver]}


def inflate_ltc(packed: bytes) -> tuple[bytes, list[int]]:
    """顺序解多帧 zstd（跳过 skippable 索引帧）；返回 (明文, 数据帧明文长度表)。"""
    frames, payload = split_member(packed)
    if payload is not None:
        decode_frame_index(payload, frames)
    out = bytearray()
    sizes = []
    for _fb, pl in frames:
        out += pl
        sizes.append(len(pl))
    return bytes(out), sizes


def pack_ltc(plain: bytes, level: int = 3) -> bytes:
    """按 FM 分块规则重压：4096B 明文/帧 + skippable 帧索引（含校验和与尾部常量）。

    游戏原始压缩流无法用 zstd 1.5.7 字节级复刻（编码器版本/参数未知），
    本函数保证语义等价、分块规则与帧索引格式一致。
    """
    comp = zstd.ZstdCompressor(level=level)
    out = bytearray()
    index = bytearray()
    for i in range(0, len(plain), LTC_CHUNK):
        chunk = plain[i:i + LTC_CHUNK]
        fb = comp.compress(chunk)
        out += fb
        index += struct.pack("<III", len(fb), len(chunk), _xxh64_lo32(chunk))
    n = (len(plain) + LTC_CHUNK - 1) // LTC_CHUNK
    index += struct.pack("<IIB", n, INDEX_TRAILER_CONST, INDEX_TRAILER_VER)
    out += struct.pack("<II", SKIPPABLE_MAGIC, len(index)) + index
    return bytes(out)


def iter_ltc_texts(raw: bytes) -> Iterator[str]:
    """轻量流式产出全部词条文本（含记录内联变体；供 DSL 扫描）。"""
    _require(len(raw) >= 24 and raw[:8] == LTC_MAGIC, "bad .ltc magic")
    data_size = struct.unpack_from("<I", raw, 8)[0]
    idx = 8 + data_size
    _require(idx + 4 <= len(raw), "index overruns file")
    count = struct.unpack_from("<I", raw, idx)[0]
    _require(idx + 4 + count * 8 <= len(raw), "index overruns file")
    for j in range(count):
        _sid, off = struct.unpack_from("<II", raw, idx + 4 + j * 8)
        p = (off & ~OFFSET_FLAG_BIT) + 8
        _require(p < idx, "record overruns data region")
        nstr = raw[p]
        _require(1 <= nstr <= 64, "implausible string count")
        q = p + 1
        for _ in range(nstr):
            _require(q + 4 <= idx, "string header overruns data region")
            ln = struct.unpack_from("<I", raw, q)[0]
            _require(q + 4 + ln <= idx, "string overruns data region")
            yield raw[q + 4:q + 4 + ln].decode("utf-8")
            q += 4 + ln


# ---------------------------------------------------------------- .ltf 解析
def strip_ltf_annotations(text: str) -> str:
    text = LTF_COMMENT_RE.sub("", text)
    while True:
        t2 = LTF_NOTE_RE.sub("", text)
        if t2 == text:
            return text
        text = t2


def unescape_ltf(text: str) -> str:
    return text.replace("\\n", "\n").replace('\\"', '"').replace("\\'", "'")


def parse_ltf_lines(lines: Iterable[str]) -> dict:
    """流式解析 .ltf 行序列（可来自 156MB 文件，避免整文件入内存）。

    返回 {"directives", "entries": {key: {neutral, variants, comment,
    str_slots}}, "stats"}；neutral/variants 已去注记、已反转义。
    """
    directives = {}
    entries = {}
    stats = {
        "key_lines": 0, "str_lines": 0, "continuation_lines": 0,
        "blank_lines": 0, "comment_lines": 0,
        "mask_chars": {}, "mask_lengths": {}, "comment_forms": {},
        "escapes": {}, "blocks": 0,
    }
    cur = None
    in_block = False
    first = True
    esc_re = re.compile(r"\\(.)")
    for raw in lines:
        line = raw.rstrip("\r\n")
        if first:
            first = False
            if line.startswith("\ufeff"):
                line = line[1:]
            if line.startswith("#"):
                stats["comment_lines"] += 1
                continue
        if not line:
            stats["blank_lines"] += 1
            if in_block:
                stats["blocks"] += 1
                in_block = False
            cur = None
            continue
        in_block = True
        if line.startswith("#"):
            stats["comment_lines"] += 1
            continue
        m = LTF_KEY_RE.match(line)
        if m:
            stats["key_lines"] += 1
            kid = int(m.group(1))
            mask = m.group(2)[1:] if m.group(2) else ""
            text = m.group(3)
            for em in esc_re.finditer(text):
                c = em.group(1)
                stats["escapes"][c] = stats["escapes"].get(c, 0) + 1
            cm = LTF_COMMENT_RE.search(text)
            if cm:
                form = cm.group(0).split(":")[0].split(" ")[0][1:]
                stats["comment_forms"][form] = stats["comment_forms"].get(form, 0) + 1
            if mask:
                stats["mask_lengths"][str(len(mask))] = \
                    stats["mask_lengths"].get(str(len(mask)), 0) + 1
                for c in mask:
                    stats["mask_chars"][c] = stats["mask_chars"].get(c, 0) + 1
            e = entries.setdefault(kid, {"neutral": None, "variants": {},
                                         "comment": None, "str_slots": []})
            cur = (kid, mask)
            if mask:
                e["variants"][mask] = text
            else:
                e["neutral"] = text
                if cm:
                    e["comment"] = cm.group(0)
            continue
        m = LTF_STR_RE.match(line)
        if m:
            stats["str_lines"] += 1
            if cur:
                entries[cur[0]]["str_slots"].append(
                    (int(m.group(1)), unescape_ltf(m.group(2))))
            continue
        if ":" in line and not line.startswith(" ") and cur is None and \
                re.match(r"^[A-Z]+:", line):
            k, v = line.split(":", 1)
            directives[k] = v.strip()
            continue
        stats["continuation_lines"] += 1
        if cur:
            kid, mask = cur
            e = entries[kid]
            for em in esc_re.finditer(line):
                c = em.group(1)
                stats["escapes"][c] = stats["escapes"].get(c, 0) + 1
            if mask:
                e["variants"][mask] += "\n" + line
            else:
                e["neutral"] += "\n" + line
    if in_block:
        stats["blocks"] += 1
    for e in entries.values():
        if e["neutral"] is not None:
            e["neutral"] = unescape_ltf(strip_ltf_annotations(e["neutral"]))
        e["variants"] = {k: unescape_ltf(strip_ltf_annotations(v))
                         for k, v in e["variants"].items()}
    return {"directives": directives, "entries": entries, "stats": stats}


def parse_ltf_text(text: str) -> dict:
    return parse_ltf_lines(text.splitlines())


# ---------------------------------------------------------------- .ltp  preload
def decode_ltp(raw: bytes) -> dict:
    """Decode a v4 preload header and its exact ``(key_id, sequence)`` pairs."""
    _require(len(raw) >= 20 and raw[:8] == LTP_MAGIC, "bad .ltp magic")
    _require((len(raw) - 20) % 8 == 0, "truncated .ltp pair")
    a, b, c = struct.unpack_from("<III", raw, 8)
    n = (len(raw) - 20) // 8
    pairs = [struct.unpack_from("<II", raw, 20 + j * 8) for j in range(n)]
    return {"magic": raw[:8].hex(), "header_u32": [a, b, c], "pairs": pairs}


def run_offline_checks() -> dict:
    obj = {
        "name": "Test Language",
        "flags": 0,
        "version": LTC_DATA_VERSION,
        "entries": [
            {"id": (1 << ID_TAG_SHIFT) | 100, "offset_flag": 0,
             "text": "Hello", "variants": []},
            {"id": (1 << ID_TAG_SHIFT) | 101, "offset_flag": 1,
             "text": "Team", "variants": ["Équipe", "Equipo"]},
            {"id": (1 << ID_TAG_SHIFT) | 102, "offset_flag": 0,
             "text": "x" * 5000, "variants": []},
            {"id": (2 << ID_TAG_SHIFT) | 102, "offset_flag": 0,
             "text": "Context variant", "variants": []},
        ],
        "table_blocks": [[], [{"flag": 1, "pairs": [["a", "an"], ["the", ""]]}]],
    }
    plain = encode_ltc(obj)
    decoded = decode_ltc(plain)
    if encode_ltc(decoded) != plain:
        raise LtcError("LTC decode/encode roundtrip differs")
    expected_texts = [text for entry in obj["entries"]
                      for text in [entry["text"], *entry["variants"]]]
    if list(iter_ltc_texts(plain)) != expected_texts:
        raise LtcError("streaming text iteration differs")

    packed = pack_ltc(plain)
    frames, payload = split_member(packed)
    if payload is None or len(frames) < 2:
        raise LtcError("multi-frame packing did not produce an indexed member")
    decode_frame_index(payload, frames)
    inflated, sizes = inflate_ltc(packed)
    if inflated != plain or sizes[0] != LTC_CHUNK or any(size != LTC_CHUNK for size in sizes[:-1]):
        raise LtcError("LTC compression roundtrip or chunk rule differs")

    ltf = parse_ltf_text(
        "\ufeff# Language Text File Generated for Football Manager\n"
        "LANGNAME: English\n"
        "GENDERS: 0\n"
        "BASESTRINGS: 0\n"
        "\n"
        "KEY-1: Hello [COMMENT: note]\n"
        "STR-1: \n"
        "\n"
        "KEY-2-M: He \\\"runs\\\"\\nfast\n"
        "STR-1: \n"
        "KEY-2-F: She runs\n"
        "STR-1: \n"
    )
    if ltf["directives"].get("LANGNAME") != "English":
        raise LtcError("LTF directive parsing differs")
    if ltf["entries"][1]["neutral"] != "Hello ":
        raise LtcError("LTF annotation stripping differs")
    if ltf["entries"][2]["variants"]["M"] != 'He "runs"\nfast':
        raise LtcError("LTF escape or variant parsing differs")

    pairs = [(100, 1), (101, 2)]
    ltp_raw = LTP_MAGIC + struct.pack("<III", 1, 2, len(pairs))
    ltp_raw += b"".join(struct.pack("<II", *pair) for pair in pairs)
    if decode_ltp(ltp_raw)["pairs"] != pairs:
        raise LtcError("LTP pair roundtrip differs")

    for bad in (b"bad!" + plain[4:], plain[:-1]):
        try:
            decode_ltc(bad)
        except LtcError:
            pass
        else:
            raise LtcError("malformed LTC input was accepted")
    try:
        decode_ltp(ltp_raw + b"\0")
    except LtcError:
        pass
    else:
        raise LtcError("truncated LTP pair was accepted")

    return {"entries": len(decoded["entries"]), "strings": len(expected_texts),
            "zstd_frames": len(frames), "ltf_keys": len(ltf["entries"]),
            "validation_scope": "synthetic offline fixture"}


def selftest(verbose: bool = True) -> int:
    result = run_offline_checks()
    if verbose:
        print("LTC codec selftest: PASS; " +
              ", ".join(f"{key}={value}" for key, value in result.items()))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true", help="run synthetic offline checks")
    args = parser.parse_args()
    if not args.selftest:
        parser.error("--selftest is required")
    return selftest()


if __name__ == "__main__":
    raise SystemExit(main())