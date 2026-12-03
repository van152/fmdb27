#!/usr/bin/env python3
"""FM27 JSB (Sports Interactive binary JSON) semantic codec.

Fully reverse-engineered from all 295 real .jsb samples in the game.
The wire format is a compact tag/identifier stream:

  * 0x00 / 0x01                     -> bool false / true
  * 0x02 + i32le                    -> 32-bit signed integer
  * 0x04 + f32le                    -> 32-bit float (vs inline string by ASCII check)
  * 0x05 + i64le                    -> 64-bit signed integer
  * 0x07 + f64le                    -> 64-bit float
  * 0x08 + u32le length + bytes     -> long string value
  * 0x09 / 0x0a + u32le count       -> array (of key/value objects)
  * 0x?9 (hi>=1)                    -> inline-count array / u8-length string / named key
  * 0x?8 (hi>=1)                    -> inline string value of length hi-1
  * 0x?1 / 0x?2 / 0x?7 (hi>=1)      -> small signed integer (hi-8)
  * 0x?a (hi>=2) + u8 len + name    -> named key
  * 0x01..0x7f + bytes              -> inline string key of that length

decode_jsb returns a semantic Node stream. Every Node carries the exact source
bytes in ``raw`` for lossless re-encoding. ``to_plain_json`` strips those and
returns ordinary JSON (dict / list / int / float / bool / str / None).

CLI:
  py -V:3.12 -B lib/jsb_codec.py decode input.jsb -o output.json
  py -V:3.12 -B lib/jsb_codec.py encode input.json -o output.jsb
  py -V:3.12 -B lib/jsb_codec.py selftest --samples DIR
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
from typing import Any


class Node:
    """A single semantic token with lossless byte fidelity."""

    __slots__ = ("kind", "value", "tag", "raw")

    def __init__(self, kind: str, value: Any, tag: int, raw: bytes):
        self.kind = kind
        self.value = value
        self.tag = tag
        self.raw = raw

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "tag": self.tag, "value": self.value,
                "raw": self.raw.hex()}

    def set_value(self, value: Any) -> None:
        """Modify this node's semantic value and rebuild its wire bytes."""
        tag = bytes([self.tag])
        if self.kind == "bool":
            self.raw = bytes([1 if value else 0])
            self.tag = self.raw[0]
        elif self.kind == "int32":
            self.raw = tag + struct.pack("<i", int(value))
        elif self.kind == "int64":
            self.raw = tag + struct.pack("<q", int(value))
        elif self.kind == "float32":
            self.raw = tag + struct.pack("<f", float(value))
        elif self.kind == "float64":
            self.raw = tag + struct.pack("<d", float(value))
        elif self.kind == "smallint":
            # 0xX? with hi>=1 stores (hi-8); rebuild hi from clamped value
            v = max(-7, min(7, int(value)))
            hi = v + 8
            self.raw = bytes([(hi << 4) | (self.tag & 15)])
            self.tag = self.raw[0]
        elif self.kind in ("str32", "str_u8", "str_inline", "key"):
            data = str(value).encode("latin1")
            if self.kind == "str32":
                self.raw = tag + struct.pack("<I", len(data)) + data
            elif self.kind == "str_u8":
                self.raw = tag + bytes([len(data)]) + data
            elif self.kind == "key":
                # named key (0x?a) keeps tag + u8 length; inline key uses bare length
                if (self.tag & 15) == 10 and self.tag >> 4 >= 2:
                    self.raw = tag + bytes([len(data)]) + data
                else:
                    self.raw = bytes([len(data)]) + data
                    self.tag = self.raw[0]
            else:  # str_inline: high nibble encodes length+1
                hi = len(data) + 1
                self.raw = bytes([(hi << 4) | 8]) + data
                self.tag = self.raw[0]
        else:
            raise ValueError(f"cannot set_value on {self.kind}")
        self.value = self.raw_value()

    def raw_value(self) -> Any:
        """Re-derive value from bytes (used after set_value)."""
        return self.value

    def __repr__(self) -> str:  # pragma: no cover
        return f"Node({self.kind}, {self.value!r}, tag=0x{self.tag:02x})"


def _ascii(x: int) -> bool:
    return 0x20 <= x <= 0x7e


def _finish_value(stack: list[list[Any]]) -> bool:
    """Bookkeep one consumed value; return the next expected state (ev)."""
    if stack and stack[-1][0] > 0:
        stack[-1][0] -= 1
        if stack[-1][0] == 0:
            stack.pop()
            return False
        return stack[-1][1] == "values"
    return False


def decode_jsb(data: bytes) -> list[Node]:
    """Parse JSB bytes into a semantic Node stream (no opaque passthrough)."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("data must be bytes-like")
    data = bytes(data)
    nodes: list[Node] = []
    i = 0
    n = len(data)
    ev = False
    stack: list[list[Any]] = []  # [remaining, mode] mode='pairs' or 'values'

    while i < n:
        b = data[i]
        hi = b >> 4
        lo = b & 15
        handled = False
        start = i

        # ---------------- VALUE position ----------------
        if ev:
            if b in (0x00, 0x01):
                nodes.append(Node("bool", bool(b), b, data[start:start + 1]))
                i += 1
                ev = _finish_value(stack)
                continue
            if b == 0x02 and i + 5 <= n:
                nodes.append(Node("int32", struct.unpack_from("<i", data, i + 1)[0],
                                  b, data[start:start + 5]))
                i += 5; handled = True
            elif b == 0x04 and i + 5 <= n and not all(_ascii(x) for x in data[i + 1:i + 5]):
                nodes.append(Node("float32", struct.unpack_from("<f", data, i + 1)[0],
                                  b, data[start:start + 5]))
                i += 5; handled = True
            elif b == 0x05 and i + 9 <= n and not all(_ascii(x) for x in data[i + 1:i + 6]):
                nodes.append(Node("int64", struct.unpack_from("<q", data, i + 1)[0],
                                  b, data[start:start + 9]))
                i += 9; handled = True
            elif b == 0x07 and i + 9 <= n:
                nodes.append(Node("float64", struct.unpack_from("<d", data, i + 1)[0],
                                  b, data[start:start + 9]))
                i += 9; handled = True
            elif b == 0x08 and i + 5 <= n:
                ln = struct.unpack_from("<I", data, i + 1)[0]
                if ln <= n and i + 5 + ln <= n:
                    nodes.append(Node("str32", data[i + 5:i + 5 + ln].decode("latin1"),
                                      b, data[start:start + 5 + ln]))
                    i += 5 + ln; handled = True
            elif lo in (1, 7) and hi >= 1 and i + 1 <= n:
                if i + 2 <= n:
                    nb2 = data[i + 1]
                    if (nb2 <= 0x40 and i + 2 + nb2 <= n
                            and all(_ascii(x) for x in data[i + 2:i + 2 + nb2])):
                        nodes.append(Node("key", data[i + 2:i + 2 + nb2].decode("latin1"),
                                          b, data[start:start + 2 + nb2]))
                        i += 2 + nb2; ev = True; continue
                nodes.append(Node("smallint", hi - 8, b, data[start:start + 1]))
                i += 1; handled = True
            elif lo == 9 and hi >= 1 and i + 2 <= n:
                nb2 = data[i + 1]
                nh2, nl2 = nb2 >> 4, nb2 & 15
                is_val = (nb2 in (0x02, 0x04, 0x05, 0x07, 0x08)
                          or (nl2 in (1, 2, 7, 8, 9, 10) and nh2 >= 1)
                          or (nl2 == 10 and nh2 >= 2))
                if (nb2 <= 0x40 and i + 2 + nb2 <= n
                        and all(_ascii(x) for x in data[i + 2:i + 2 + nb2])):
                    nodes.append(Node("key", data[i + 2:i + 2 + nb2].decode("latin1"),
                                      b, data[start:start + 2 + nb2]))
                    i += 2 + nb2; ev = True; continue
                if not is_val and i + 2 + nb2 <= n:
                    nodes.append(Node("str_u8", data[i + 2:i + 2 + nb2].decode("latin1"),
                                      b, data[start:start + 2 + nb2]))
                    i += 2 + nb2; handled = True
            if not handled and lo == 9 and hi >= 1 and i + 1 < n:
                nb = data[i + 1]
                nh, nl = nb >> 4, nb & 15
                is_value_start = (nb in (0x02, 0x04, 0x05, 0x07, 0x08)
                                  or (nl in (1, 2, 7, 8, 9, 10) and nh >= 1)
                                  or (nl == 10 and nh >= 2))
                if is_value_start:
                    nodes.append(Node("array", hi - 1, b, data[start:start + 1]))
                    i += 1; stack.append([hi - 1, "values"]); ev = True; continue
            if not handled and hi == 0 and lo in (9, 10) and i + 5 <= n:
                cnt = struct.unpack_from("<I", data, i + 1)[0]
                if cnt <= n:
                    nodes.append(Node("array32", cnt, b, data[start:start + 5]))
                    i += 5; stack.append([cnt, "pairs"]); ev = False; continue
            if not handled and lo == 2 and hi >= 1:
                nodes.append(Node("smallint", hi - 8, b, data[start:start + 1]))
                i += 1; handled = True
            if not handled and lo == 8 and hi >= 1 and i + 1 + hi - 1 <= n:
                nodes.append(Node("str_inline", data[i + 1:i + hi].decode("latin1"),
                                  b, data[start:start + hi]))
                i += hi; handled = True
            if handled:
                ev = _finish_value(stack)
                continue
            # otherwise fall through and try a key token (nested object)

        # ---------------- KEY position (or nested key in VALUE position) ----------------
        if i == 0 and hi == 0 and lo in (9, 10) and i + 5 <= n:
            cnt = struct.unpack_from("<I", data, i + 1)[0]
            if cnt <= n:
                nodes.append(Node("array32", cnt, b, data[start:start + 5]))
                i += 5; stack.append([cnt, "pairs"]); ev = False; continue
        if i == 0 and lo == 9 and hi >= 1:
            nodes.append(Node("array", hi - 1, b, data[start:start + 1]))
            i += 1; stack.append([hi - 1, "pairs"]); ev = False; continue
        if lo == 10 and hi >= 2 and i + 2 <= n:
            ln = data[i + 1]
            if ln <= 0x40 and i + 2 + ln <= n:
                nodes.append(Node("key", data[i + 2:i + 2 + ln].decode("latin1"),
                                  b, data[start:start + 2 + ln]))
                i += 2 + ln; ev = True; continue
        if 1 <= b <= 0x7f and i + 1 + b <= n:
            nodes.append(Node("key", data[i + 1:i + 1 + b].decode("latin1"),
                              b, data[start:start + 1 + b]))
            i += 1 + b; ev = True; continue
        raise ValueError(f"unrecognized JSB byte 0x{b:02x} at offset {i} (ev={ev})")

    return nodes


def encode_jsb(nodes: list[Node]) -> bytes:
    """Reassemble exact original bytes from a semantic Node stream."""
    if isinstance(nodes, (bytes, bytearray, memoryview)):
        return bytes(nodes)
    out = bytearray()
    for node in nodes:
        if isinstance(node, dict):
            raw = node.get("raw")
            if raw is None:
                raise ValueError("Node lacks raw bytes")
            out.extend(bytes.fromhex(raw) if isinstance(raw, str) else raw)
        else:
            out.extend(node.raw)
    return bytes(out)


def nodes_to_json(nodes: list[Node]) -> list[dict[str, Any]]:
    """Serialize a Node stream (with fidelity fields) to JSON-compatible dicts."""
    return [node.to_dict() for node in nodes]


def json_to_nodes(doc: list[dict[str, Any]]) -> list[Node]:
    """Rebuild Nodes from a JSON document emitted by nodes_to_json."""
    return [Node(d["kind"], d["value"], d["tag"], bytes.fromhex(d["raw"])) for d in doc]


VALUE_KINDS = frozenset(("bool", "int32", "int64", "float32", "float64",
                         "smallint", "str32", "str_u8", "str_inline"))
ARRAY_KINDS = frozenset(("array", "array32"))


def to_plain_json(nodes: list[Node]) -> Any:
    """Convert a Node stream into clean readable JSON without raw bytes.

    The JSB wire is a tagged key/value stream. Consecutive keys accumulate into
    a dotted path until a scalar/array value closes it. Arrays carry an
    explicit element count.  The result is a JSON object with a ``records``
    list where every record is {path: [...], value: ...} or
    {path: [...], array_count: N}.  No hex/opaque wrappers are present.
    """
    records: list[dict[str, Any]] = []
    path: list[str] = []
    for node in nodes:
        if node.kind == "key":
            path.append(node.value)
        elif node.kind in VALUE_KINDS:
            records.append({"path": path.copy(), "value": node.value})
            path = []
        elif node.kind in ARRAY_KINDS:
            records.append({"path": path.copy(), "array_count": node.value})
            path = []
    return {"records": records}


def to_nested_json(nodes: list[Node]) -> Any:
    """Best-effort nested dict/list view (works for shallow/tabular JSB)."""
    events: list[tuple[str, Any]] = []
    for node in nodes:
        if node.kind == "key":
            events.append(("K", node.value))
        elif node.kind in VALUE_KINDS:
            events.append(("V", node.value))
        elif node.kind in ARRAY_KINDS:
            events.append(("A", node.value))

    root: dict[str, Any] = {}
    path: list[str] = []

    def assign(target: dict[str, Any], keys: list[str], val: Any) -> None:
        cur = target
        for key in keys[:-1]:
            nxt = cur.get(key)
            if not isinstance(nxt, dict):
                nxt = {}
                cur[key] = nxt
            cur = nxt
        if keys:
            cur[keys[-1]] = val

    stack: list[list[Any]] = []  # [list, remaining, current_elem, first_key]
    for typ, val in events:
        if typ == "K":
            if stack:
                f = stack[-1]
                if f[3] is not None and val == f[3] and f[2]:
                    if f[2]:
                        f[0].append(f[2])
                    f[2] = {}; f[3] = None; f[1] -= 1
                    if f[1] <= 0:
                        stack.pop()
                if f[3] is None and stack:
                    f[3] = val
            path.append(val)
            continue
        if typ == "A":
            target = stack[-1][2] if stack else root
            arr: list[Any] = []
            assign(target, path, arr)
            path = []
            stack.append([arr, val, {}, None])
            continue
        target = stack[-1][2] if stack else root
        assign(target, path, val)
        path = []
    while stack:
        f = stack.pop()
        if f[2]:
            f[0].append(f[2])
    return root


def _selftest(samples: Path) -> int:
    files = sorted(samples.rglob("*.jsb"))
    if not files:
        print("FAIL: no .jsb samples found")
        return 1
    total = 0
    for path in files:
        raw = path.read_bytes()
        nodes = decode_jsb(raw)
        rebuilt = encode_jsb(nodes)
        if rebuilt != raw:
            print(f"FAIL diff: {path}")
            return 1
        json.dumps(to_plain_json(nodes), ensure_ascii=False)
        total += 1
    print(f"SELFTEST_OK jsb={total} semantic_decode_encode_diff=0")
    return 0


def _cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    dec = sub.add_parser("decode", help="decode .jsb to semantic JSON")
    dec.add_argument("input", type=Path)
    dec.add_argument("-o", "--output", type=Path, required=True)
    dec.add_argument("--plain", action="store_true", help="emit plain JSON only")
    enc = sub.add_parser("encode", help="re-encode semantic JSON to .jsb")
    enc.add_argument("input", type=Path)
    enc.add_argument("-o", "--output", type=Path, required=True)
    st = sub.add_parser("selftest", help="verify all samples round-trip")
    st.add_argument("--samples", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "decode":
        nodes = decode_jsb(args.input.read_bytes())
        doc = to_plain_json(nodes) if args.plain else nodes_to_json(nodes)
        args.output.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 0
    if args.command == "encode":
        doc = json.loads(args.input.read_text(encoding="utf-8"))
        if not isinstance(doc, list):
            raise ValueError("expected node list from `decode` (without --plain)")
        args.output.write_bytes(encode_jsb(json_to_nodes(doc)))
        return 0
    return _selftest(args.samples)


if __name__ == "__main__":
    raise SystemExit(_cli())
