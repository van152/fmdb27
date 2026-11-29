#!/usr/bin/env python3
"""W5-03 read-only loaders: FM27 schema index, diffs, hard enums, official DBC.

Every path comes from fm27_config (no hardcoded absolute paths). No writes to
external directories; no process execution; no IDA database access.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import fm27_config as cfg

# 9 league entities; 中文名称 / DB table integer placeholder notes are attached later.
ENTITY_FILES = {
    "comp": "editor/format/database/comp.xml",
    "club": "editor/format/database/club.xml",
    "team": "editor/format/database/team.xml",
    "nation": "editor/format/database/nation.xml",
    "national_team_container": "editor/format/database/national team container.xml",
    "stadium": "editor/format/database/stadium.xml",
    "award": "editor/format/database/award.xml",
    "derby": "editor/format/database/derby.xml",
    "person": "editor/format/database/person.xml",
}
ENTITY_ZH = {
    "comp": "赛事", "club": "俱乐部", "team": "球队", "nation": "国家",
    "national_team_container": "国家队容器(NTC)", "stadium": "球场",
    "award": "奖项", "derby": "德比", "person": "人员(联赛建人常用子集)",
}


def jload(path: Path):
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def load_inputs():
    return dict(
        schema=jload(cfg.FM27_SCHEMA_INDEX),
        fields_diff=jload(cfg.FM27_VS_FM24_FIELDS),
        enum_diff=jload(cfg.FM27_ENUM_DIFF),
        hard_enums=jload(cfg.REPORTS_DIR / "ext3_hard_enums_l3.json"),
        new_fields=jload(cfg.REPORTS_DIR / "ext2_fm27_new_fields.json"),
    )


def entity_fields(schema, entity):
    """All fields declared in one entity's XML (schema index files list)."""
    target = ENTITY_FILES[entity]
    return {code: rec for code, rec in schema["fields"].items()
            if target in rec.get("files", [])}


def code_fourcc(code):
    """Return canonical 4CC string; leading-space codes are preserved verbatim."""
    return code if len(code) == 4 else None


def code_ints(code):
    """Decimal signed/unsigned 32-bit values as stored in XML property attributes."""
    c = code_fourcc(code)
    if c is None:
        return None
    u = int.from_bytes(c.encode("latin-1"), "little", signed=False)
    s = int.from_bytes(c.encode("latin-1"), "little", signed=True)
    return dict(fourcc=c, unsigned=u, signed=s,
                hex_le="0x" + c.encode("latin-1")[::-1].hex(),
                hex_be="0x" + c.encode("latin-1").hex())


def enums_for(schema, entity):
    """Map field-name enum tables seen in the entity XML to integer->label lists."""
    target = ENTITY_FILES[entity]
    out = {}
    for key, rec in schema["enums"].items():
        if target not in rec.get("files", []):
            continue
        values = []
        for v in rec.get("values", []):
            raw = v.get("enum")
            try:
                iv = int(raw)
            except (TypeError, ValueError):
                iv = raw
            values.append(dict(value=iv, enum_id=v.get("enum_id"), label=v.get("label")))
        out[rec.get("name") or key.split("::")[-1]] = dict(source=key, values=values)
    return out


def _node_desc(node, key):
    """Human readable description of one wire node from w4_02 codec AST."""
    typ, val = node
    if isinstance(val, list):
        if typ == 11:
            return [_node_desc(x, key) for x in val]
        if typ == 10:
            return {bytes.fromhex(k).decode("latin-1"): _node_desc(v, k) for k, v in val}
        return dict(type=typ, raw=val)
    b = bytes.fromhex(val) if isinstance(val, str) else bytes(val)
    label = None
    if typ in (1, 2, 17, 18, 24, 32):
        label = str(int.from_bytes(b, "little", signed=typ in (1, 17, 18)))
    elif typ == 3 and b in (b"\0", b"\1"):
        label = "true" if b == b"\1" else "false"
    elif typ == 26:
        label = b.decode("utf-8", "backslashreplace")
    elif typ == 15 and len(b) == 8:
        label = " / ".join(map(str, __import__("struct").unpack("<II", b)))
    elif typ == 2 and key == b"prty":
        label = b[::-1].decode("ascii", "backslashreplace")
    return dict(type=typ, wire=val if isinstance(val, str) else val.hex(), value=label)


def scan_official_dbc():
    """Decode all 22 official .dbc change packs; return L1 cross-check stats."""
    import w4_02_dbc_fmf_codec as dbc

    root = cfg.DB_DIR.parent / "dbc"
    files = sorted(root.rglob("*.dbc"))
    props = Counter()
    tables = Counter()
    wire_types = Counter()
    samples = defaultdict(list)
    per_file = []
    total = 0
    for path in files:
        version, mode, plain = dbc.unzip_dbc(path.read_bytes())
        ast = dbc.parse_plain(plain)
        changes = ast["db_changes"]
        total += len(changes)
        for change in changes:
            fields = {bytes.fromhex(k).decode("latin-1"): v for k, v in change}
            pnode = fields.get("prty")
            tnode = fields.get("dtty")
            prop = None
            if pnode and pnode[0] == 2:
                prop = bytes.fromhex(pnode[1])[::-1].decode("ascii", "backslashreplace")
            tid = None
            if tnode and tnode[0] in (1, 2, 17, 18, 24, 32):
                tid = int.from_bytes(bytes.fromhex(tnode[1]), "little",
                                     signed=tnode[0] in (1, 17, 18))
            if prop:
                props[prop] += 1
            if tid is not None:
                tables[tid] += 1
            row = {k: _node_desc(v, k.encode("latin-1")) for k, v in fields.items()}
            for key in ("prty", "dtty", "duni", "nwvl", "odvl", "rdui"):
                if key in fields:
                    wire_types[(key, fields[key][0])] += 1
            if prop and len(samples[prop]) < 3:
                samples[prop].append(dict(file=path.relative_to(root).as_posix(), fields=row))
        per_file.append(dict(file=path.relative_to(root).as_posix(), version=version,
                             compression=mode, changes=len(changes),
                             sha256=__import__("hashlib").sha256(plain).hexdigest()))
    return dict(root=str(root), file_count=len(files), change_count=total,
                per_file=per_file, property_frequencies=dict(props),
                table_type_frequencies={str(k): v for k, v in tables.items()},
                wire_type_frequencies={f"{k[0]}:{k[1]}": v for k, v in wire_types.items()},
                samples={k: v[:3] for k, v in samples.items()})
