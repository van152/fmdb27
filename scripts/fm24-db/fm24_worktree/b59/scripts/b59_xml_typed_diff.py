#!/usr/bin/env python3
"""b59_xml_typed_diff.py — typed semantic diff of FM24 Editor XML (L2, offline).

Compares two Editor XML exports while preserving:
  * list child order (no set/dict collapse),
  * typed node tag+id identity (e.g. <integer id="X"> vs <string id="X"> is a type change),
  * repeated ids (same id may occur many times inside one record),
  * synthetic <unsigned id="id"> type tags (BigEndian FourCC of the parent record's semantic type).

Layers (reported separately, never merged):
  metadata     XSvC, EdDt, EdBr, author, orvs/svvs, EDvb, EDfb, version, beta, description, UNTX ...
  verify       <list id="verf"> marker lists (official Editor division verification stamps)
  business     everything else (rule_group, files, db_changes payload)

Usage:
  py -V:3.12 -I scripts/b59_xml_typed_diff.py --input A.xml --official B.xml --out DIR
  py -V:3.12 -I scripts/b59_xml_typed_diff.py --selftest --out DIR

Exit codes: 0 = comparison produced (differences may exist), 1 = check failed (e.g. selftest mismatch), 2 = usage/fatal.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter, OrderedDict
from pathlib import Path

METADATA_IDS = {
    "XSvC", "EdDt", "EdBr", "author", "orvs", "svvs", "EDvb", "EDfb",
    "version", "rule_group_version", "beta", "description", "UNTX",
}
VERIFY_IDS = {"verf"}


# ---------------------------------------------------------------- helpers

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_root(path: Path) -> ET.Element:
    # keep declaration/BOM handling default; ElementTree accepts utf-8-sig fine
    parser = ET.XMLParser()
    with path.open("rb") as fh:
        data = fh.read()
    return ET.fromstring(data, parser=parser)


def node_key(e: ET.Element) -> tuple:
    return (e.tag, e.get("id"))


def node_attrs(e: ET.Element) -> dict:
    return {k: v for k, v in e.attrib.items() if k != "id"}


def layer_of(path: list[tuple]) -> str:
    """Classify a node by its top-level ancestor id."""
    for tag, nid in path:
        if nid in VERIFY_IDS:
            return "verify"
        if nid in METADATA_IDS:
            return "metadata"
        if tag in ("list", "record") and nid:
            # first structural container decides
            if nid == "db_changes":
                return "business"
            return "business"
    return "metadata"  # root-level scalars


def fourcc_be(value: str) -> str | None:
    """Decode synthetic record type tag: unsigned value -> BigEndian FourCC."""
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    if n < 0 or n > 0xFFFFFFFF:
        return None
    return n.to_bytes(4, "big").decode("latin-1")


def fourcc_le_text(name: str) -> str:
    b = name.encode("latin-1")[:4].ljust(4, b"\x00") if name.isascii() else b"\x00" * 4
    return b.decode("latin-1")


# ---------------------------------------------------------------- diff core

class Diff:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def add(self, kind: str, path: list, **kw) -> None:
        self.events.append({
            "kind": kind,
            "layer": layer_of(path),
            "path": [{"tag": t, "id": i} for t, i in path],
            "path_text": "/".join(f"{t}#{i}" if i else t for t, i in path) or "<root>",
            **kw,
        })


def ordered_compare(a: ET.Element, b: ET.Element, path: list, diff: Diff, depth_guard: int = 0) -> None:
    if depth_guard > 5000:  # pathological; XML is shallow anyway
        return
    if node_key(a) != node_key(b):
        diff.add("node_replaced", path, left=node_key(a), right=node_key(b))
        return
    pa, pb = node_attrs(a), node_attrs(b)
    if pa != pb:
        diff.add("attrs_changed", path, left=pa, right=pb)
    ca, cb = list(a), list(b)
    # ordered LCS over (tag,id) keys preserving order and duplicates
    from difflib import SequenceMatcher
    sm = SequenceMatcher(a=[node_key(x) for x in ca], b=[node_key(x) for x in cb], autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            n = i2 - i1
            for k in range(n):
                ordered_compare(ca[i1 + k], cb[j1 + k], path + [node_key(ca[i1 + k])], diff, depth_guard + 1)
        elif op == "insert":
            for j in range(j1, j2):
                diff.add("node_added", path, node=node_key(cb[j]), attrs=node_attrs(cb[j]))
        elif op == "delete":
            for i in range(i1, i2):
                diff.add("node_removed", path, node=node_key(ca[i]), attrs=node_attrs(ca[i]))
        else:  # replace -> positional recursion keeps per-slot type change visible
            for i, j in zip(range(i1, i2), range(j1, j2)):
                ordered_compare(ca[i], cb[j], path + [node_key(ca[i])], diff, depth_guard + 1)


def iter_records(root: ET.Element):
    """Yield (path, record_element) for every element with id='id' synthetic child."""
    yield None  # placeholder never used


def synthetic_id_survey(root: ET.Element) -> dict:
    """Survey <unsigned id='id'> synthetic type tags per parent record id."""
    pairs: Counter = Counter()
    for e in root.iter():
        if e.tag != "record":
            continue
        idn = e.find("unsigned[@id='id']")
        if idn is None:
            continue
        rid = e.get("id")
        pairs[(rid, fourcc_be(idn.get("value")))] += 1
    return {"pairs": [{"record": r, "type_fourcc": f, "count": n}
                      for (r, f), n in sorted(pairs.items(), key=lambda kv: (-kv[1], str(kv[0])))]}


def verf_survey(root: ET.Element) -> dict:
    """Survey verification markers (list id='verf') including nested ones."""
    marks: Counter = Counter()
    empty = 0
    nonempty = 0
    for e in root.iter():
        if e.tag != "list" or e.get("id") != "verf":
            continue
        vals = [c.get("value") for c in e if c.tag in ("string", "integer")]
        if vals:
            nonempty += 1
            for v in vals:
                marks[v] += 1
        else:
            empty += 1
    return {"empty_lists": empty, "nonempty_lists": nonempty, "values": dict(marks)}


def detect_moves(events: list[dict]) -> list[dict]:
    """Pair a node_removed with a node_added of the same (tag,id) under the same parent -> node_moved.

    Official Editor re-serializes root children in a different order (e.g. db_changes last instead of
    third). Reporting that as remove+add would overstate semantic change; order changes are still
    visible, but labelled honestly.
    """
    removed_at: dict[tuple, list[int]] = {}
    added_at: dict[tuple, list[int]] = {}
    for i, e in enumerate(events):
        key = (e["path_text"], tuple(e["node"])) if e.get("node") else None
        if key is None:
            continue
        if e["kind"] == "node_removed":
            removed_at.setdefault(key, []).append(i)
        elif e["kind"] == "node_added":
            added_at.setdefault(key, []).append(i)

    pairs: list[tuple[int, int]] = []  # (removed_index, added_index)
    for key, rem in removed_at.items():
        for i, j in zip(rem, added_at.get(key, [])):
            pairs.append((i, j))
    if not pairs:
        return events

    skip = {j for _, j in pairs}
    moved_from = {i for i, _ in pairs}
    out: list[dict] = []
    for i, e in enumerate(events):
        if i in skip:
            continue
        if i in moved_from:
            j = next(j for ii, j in pairs if ii == i)
            out.append({**e, "kind": "node_moved", "new_index": j,
                        "note": "same tag+id re-serialized at a different position"})
        else:
            out.append(e)
    return out


def summarize(events: list[dict], max_examples: int = 40) -> dict:
    kinds = Counter(e["kind"] for e in events)
    layers = Counter(e["layer"] for e in events)
    by_layer_kind = Counter((e["layer"], e["kind"]) for e in events)
    # changed attribute names
    attrs = Counter()
    for e in events:
        if e["kind"] == "attrs_changed":
            for k in set(e["left"]) | set(e["right"]):
                attrs[(e["path_text"].split("/")[-1], k)] += 1
    ids_added = Counter()
    ids_removed = Counter()
    for e in events:
        if e["kind"] == "node_added":
            ids_added[e["node"][1]] += 1
        elif e["kind"] == "node_removed":
            ids_removed[e["node"][1]] += 1
    return {
        "event_count": len(events),
        "by_kind": dict(kinds),
        "by_layer": dict(layers),
        "by_layer_kind": {f"{l}/{k}": n for (l, k), n in sorted(by_layer_kind.items())},
        "changed_attrs": [{"node": n, "attr": a, "count": c} for (n, a), c in attrs.most_common()],
        "node_added_ids": [{"id": i, "count": c} for i, c in ids_added.most_common()],
        "node_removed_ids": [{"id": i, "count": c} for i, c in ids_removed.most_common()],
        "examples": events[:max_examples],
    }


def canonical_signature(root: ET.Element, strip_synthetic_ids: bool = True,
                        strip_verify: bool = False, strip_metadata: bool = False) -> str:
    """Order-sensitive canonical signature; used to prove layered payload equality."""
    parts: list[str] = []

    def rec(e: ET.Element, depth: int = 0) -> None:
        attrs = sorted((k, v) for k, v in e.attrib.items() if k != "id")
        parts.append(f"<{e.tag}|{e.get('id')}|{attrs}>")
        for c in e:
            if strip_synthetic_ids and c.tag == "unsigned" and c.get("id") == "id" and not len(c):
                continue
            if strip_verify and c.tag == "list" and c.get("id") in VERIFY_IDS:
                continue
            # metadata scalars are only the direct children of the root record;
            # nested ids like db_changes/version are business data and must stay.
            if strip_metadata and depth == 0 and c.get("id") in METADATA_IDS and c.tag not in ("record", "list"):
                continue
            rec(c, depth + 1)
        parts.append("</>")

    rec(root)
    return "\n".join(parts)


def layered_equality(root_a: ET.Element, root_b: ET.Element) -> dict:
    """Four explicit tiers; each answers a different question, none is 'the' completion."""
    tiers = OrderedDict()
    tiers["tier0_bytes"] = {"equal": None, "meaning": "raw byte identity (never required)"}
    tiers["tier1_modulo_synthetic_ids"] = {
        "equal": canonical_signature(root_a) == canonical_signature(root_b),
        "stripped": ["<unsigned id='id'> synthetic record type tags"],
        "meaning": "value/structure identity ignoring Editor-assigned synthetic type tags",
    }
    tiers["tier2_modulo_ids_and_verf"] = {
        "equal": canonical_signature(root_a, strip_verify=True) == canonical_signature(root_b, strip_verify=True),
        "stripped": ["synthetic ids", "<list id='verf'> verification markers"],
        "meaning": "business payload identity ignoring official verification stamps",
    }
    tiers["tier3_modulo_ids_verf_metadata"] = {
        "equal": canonical_signature(root_a, strip_verify=True, strip_metadata=True)
                 == canonical_signature(root_b, strip_verify=True, strip_metadata=True),
        "stripped": ["synthetic ids", "verf markers", "root metadata scalars"],
        "meaning": "pure business payload identity (rule_group + files + db_changes values)",
    }
    return tiers


# ---------------------------------------------------------------- selftest

def _mk(xml_text: str) -> ET.Element:
    return ET.fromstring(xml_text)


def selftest(out_dir: Path) -> int:
    failures = []

    # 1) list order matters
    a = _mk('<record><list id="teams"><record><integer id="Ttea" value="1"/></record>'
            '<record><integer id="Ttea" value="2"/></record></list></record>')
    b = _mk('<record><list id="teams"><record><integer id="Ttea" value="2"/></record>'
            '<record><integer id="Ttea" value="1"/></record></list></record>')
    d = Diff(); ordered_compare(a, b, [], d)
    if not d.events:
        failures.append("list order change not detected")
    if not any(e["kind"] == "attrs_changed" for e in d.events):
        failures.append("list reorder should surface as attribute values at positions")

    # 2) type change
    a = _mk('<record><integer id="cash" value="5"/></record>')
    b = _mk('<record><unsigned id="cash" value="5"/></record>')
    d = Diff(); ordered_compare(a, b, [], d)
    if not any(e["kind"] == "attrs_changed" or e["kind"] == "node_replaced" for e in d.events):
        failures.append("type change not detected")

    # 3) repeated ids preserved (two identical child ids, one changes)
    a = _mk('<record><record id="date"><unsigned id="id" value="1"/>'
            '<integer id="day" value="1"/></record>'
            '<record id="date"><unsigned id="id" value="9"/>'
            '<integer id="day" value="2"/></record></record>')
    b = _mk('<record><record id="date"><unsigned id="id" value="1"/>'
            '<integer id="day" value="1"/></record>'
            '<record id="date"><unsigned id="id" value="9"/>'
            '<integer id="day" value="3"/></record></record>')
    d = Diff(); ordered_compare(a, b, [], d)
    changed = [e for e in d.events if e["kind"] == "attrs_changed"]
    if len(changed) != 1:
        failures.append(f"repeated-id diff expected 1 change, got {len(changed)}")

    # 4) synthetic id addition counted separately, payload identical after strip
    a = _mk('<record><list id="db_changes"><record><record id="new_value">'
            '<large id="competition" value="7"/></record></record></list></record>')
    b = _mk('<record><list id="db_changes"><record><record id="new_value">'
            '<unsigned id="id" value="1853322860"/>'
            '<large id="competition" value="7"/></record></record></list></record>')
    d = Diff(); ordered_compare(a, b, [], d)
    if not any(e["kind"] == "node_added" and e["node"][0] == "unsigned" for e in d.events):
        failures.append("synthetic id addition not detected")
    if canonical_signature(a) != canonical_signature(b):
        failures.append("canonical signature should ignore synthetic ids")

    # 4b) metadata stripping must not touch nested business scalars (regression guard)
    a = _mk('<record><integer id="XSvC" value="1"/>'
            '<list id="db_changes"><record><integer id="version" value="5"/></record></list></record>')
    b = _mk('<record><integer id="XSvC" value="2"/>'
            '<list id="db_changes"><record><integer id="version" value="5"/></record></list></record>')
    if canonical_signature(a, strip_metadata=True) != canonical_signature(b, strip_metadata=True):
        failures.append("root metadata strip should hide XSvC change")
    b2 = _mk('<record><integer id="XSvC" value="1"/>'
             '<list id="db_changes"><record><integer id="version" value="6"/></record></list></record>')
    if canonical_signature(a, strip_metadata=True) == canonical_signature(b2, strip_metadata=True):
        failures.append("nested db_changes/version change must survive metadata strip")

    # 5) verf layer classification
    a = _mk('<record><list id="verf"/></record>')
    b = _mk('<record><list id="verf"><string value="24.3.0"/></list></record>')
    d = Diff(); ordered_compare(a, b, [], d)
    if not d.events or d.events[0]["layer"] != "verify":
        failures.append("verf marker not classified as verify layer")

    # 6) fourcc Be decoding
    if fourcc_be("1668246896") != "comp":
        failures.append("fourcc_be failed for comp")

    # 7) root-order re-serialization must be reported as node_moved, not remove+add
    a = _mk('<record><integer id="XSvC" value="1"/><list id="db_changes"/>'
            '<string id="EdBr" value="main"/></record>')
    b = _mk('<record><integer id="XSvC" value="1"/><string id="EdBr" value="main"/>'
            '<list id="db_changes"/></record>')
    d = Diff(); ordered_compare(a, b, [], d)
    ev = detect_moves(d.events)
    kinds = Counter(e["kind"] for e in ev)
    if kinds.get("node_moved") != 1:
        failures.append(f"root order change should yield one node_moved, got {dict(kinds)}")
    if kinds.get("node_removed") or kinds.get("node_added"):
        failures.append("move must not also be reported as remove+add")

    report = {"selftest": "ok" if not failures else "failed", "failures": failures}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "selftest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if not failures else 1


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Typed, order-preserving XML diff for FM24 Editor exports (L2 offline).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--input", help="baseline XML (e.g. b56-invitation-v2-input-1352.xml)")
    ap.add_argument("--official", help="official-editor XML after verify (e.g. b56-invitation-v2-verified-1356.xml)")
    ap.add_argument("--out", default=None, help="output directory for JSON reports (defaults to a temp dir for --selftest)")
    ap.add_argument("--max-examples", type=int, default=40, help="max example events kept in summary")
    ap.add_argument("--max-events-json", type=int, default=0,
                    help="0 = write all events; >0 = truncate events JSON to N (summary always complete)")
    ap.add_argument("--selftest", action="store_true", help="run built-in synthetic tests and exit")
    args = ap.parse_args(argv)

    out_dir = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="b59_selftest_"))
    if args.selftest:
        return selftest(out_dir)
    if not args.input or not args.official:
        ap.error("--input and --official are required unless --selftest")
    if args.out is None:
        ap.error("--out is required for a real comparison")
    p_in, p_off = Path(args.input), Path(args.official)
    for p in (p_in, p_off):
        if not p.is_file():
            print(f"fatal: input not found: {p}", file=sys.stderr)
            return 2

    try:
        root_a = load_root(p_in)
        root_b = load_root(p_off)
    except ET.ParseError as exc:
        print(f"fatal: XML parse error: {exc}", file=sys.stderr)
        return 2

    d = Diff()
    ordered_compare(root_a, root_b, [], d)
    events = detect_moves(d.events)

    tiers = layered_equality(root_a, root_b)
    tiers["tier0_bytes"]["equal"] = sha256_file(p_in) == sha256_file(p_off)
    sig_equal = tiers["tier1_modulo_synthetic_ids"]["equal"]

    report = OrderedDict()
    report["tool"] = "b59_xml_typed_diff"
    report["evidence_level"] = "L2 (official Editor export <-> candidate XML, offline; not game/L4)"
    report["inputs"] = {
        "input": {"path": str(p_in.resolve()), "sha256": sha256_file(p_in), "bytes": p_in.stat().st_size},
        "official": {"path": str(p_off.resolve()), "sha256": sha256_file(p_off), "bytes": p_off.stat().st_size},
        "bytes_identical": sha256_file(p_in) == sha256_file(p_off),
    }
    report["semantic_payload_equal_modulo_synthetic_ids"] = sig_equal
    report["layered_equality"] = tiers
    report["summary"] = summarize(events, args.max_examples)
    report["synthetic_id_survey_input"] = synthetic_id_survey(root_a)
    report["synthetic_id_survey_official"] = synthetic_id_survey(root_b)
    report["verf_survey_input"] = verf_survey(root_a)
    report["verf_survey_official"] = verf_survey(root_b)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "typed_diff_summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    ev = events if args.max_events_json <= 0 else events[: args.max_events_json]
    with (out_dir / "typed_diff_events.jsonl").open("w", encoding="utf-8") as fh:
        for e in ev:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")

    print(json.dumps({
        "events": len(events),
        "by_kind": report["summary"]["by_kind"],
        "by_layer": report["summary"]["by_layer"],
        "payload_equal_modulo_synthetic_ids": sig_equal,
        "out": str(out_dir.resolve()),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
