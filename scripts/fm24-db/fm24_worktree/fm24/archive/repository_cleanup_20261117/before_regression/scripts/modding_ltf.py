#!/usr/bin/env python3
"""FM24 .ltf language text file layer: reader, stats, enum-name coverage,
minimal sample writer with self-decode roundtrip (read-only on sources).

Format (recovered from example.ltf, see reports/editor_schema/LTF_FORMAT.md):
  UTF-8 with BOM, line-oriented text. Header directives:
      # <comment>            (first line)
      LANGNAME: <display name>
      GENDERS: <int>         0 => only STR-1 lines occur
      BASESTRINGS: <int>
  Body: KEY-<text id>[-<M/F word>]: <base text>[COMMENT <context>]
        each KEY line may be followed by STR-<variant>: <translated text>
        (a KEY immediately followed by another KEY has no STR of its own;
        the following KEY is a gender variant of the same text id).
  Escapes inside values are literal two-char sequences: \n \r \" (etc.).

This layer is independent from the binary language DB layer
(lang_update_db.dat, see lang_update_layer.py): .ltf carries UI text keyed
by translation id, the binary layer carries per-language database row names
keyed by DBID. Neither embeds the other's key space.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Iterator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

DEFAULT_LTF = Path.home() / "Documents/Sports Interactive/Football Manager 2024/languages/example.ltf"
ENUMS_XML = ROOT / "resources_modding/comp editor/comp editor/format/rule group/enums.xml"
FORMAT_DIR = ROOT / "resources_modding/comp editor/comp editor/format"

KEY_RE = re.compile(r"^KEY-(\d+)(?:-([A-Za-z]+))?:(.*)$")
STR_RE = re.compile(r"^STR-(\d+):(.*)$")
DIRECTIVE_RE = re.compile(r"^([A-Z][A-Z_]*):(.*)$")
COMMENT_RE = re.compile(r"\[COMMENT:?([^\]]*)\]\s*$")

GENDER_WORD_RE = re.compile(r"^[MF]+$")


class KeyRecord:
    __slots__ = ("text_id", "variant", "text", "comment", "line_no")

    def __init__(self, text_id: int, variant: str | None, text: str,
                 comment: str | None, line_no: int):
        self.text_id = text_id
        self.variant = variant  # None = base, "M"/"MF"/... gender word
        self.text = text
        self.comment = comment
        self.line_no = line_no

    @property
    def base_text(self) -> str:
        return COMMENT_RE.sub("", self.text).strip()


class StrRecord:
    __slots__ = ("variant", "text", "line_no", "owner_id", "owner_variant")

    def __init__(self, variant: str, text: str, line_no: int,
                 owner_id: int | None = None, owner_variant: str | None = None):
        self.variant = variant
        self.text = text
        self.line_no = line_no
        self.owner_id = owner_id        # KEY id this STR is attached to
        self.owner_variant = owner_variant


class LtfFile:
    """Streaming parse of one .ltf file. Keeps records only if asked."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.langname: str | None = None
        self.genders: int | None = None
        self.basestrings: int | None = None
        self.other_directives: dict[str, str] = {}
        self.leading_comments: list[str] = []
        self.key_lines = 0
        self.str_lines = 0
        self.nonempty_str_lines = 0
        self.key_ids: set[int] = set()
        self.sha256: str | None = None

    def iter_records(self, keep_keys: bool = False) -> Iterator[
            KeyRecord | StrRecord]:
        """Yield KeyRecord/StrRecord in file order; STR owners are resolved
        against the preceding KEY line (same text id family)."""
        last_key: KeyRecord | None = None
        data = self.path.read_bytes()
        self.sha256 = hashlib.sha256(data).hexdigest()
        text = data.decode("utf-8-sig", errors="replace")
        del data
        pending_key: KeyRecord | None = None
        for line_no, line in enumerate(text.splitlines(), start=1):
            if line.startswith("KEY-"):
                m = KEY_RE.match(line)
                if not m:
                    continue
                variant = m.group(2)
                if variant is not None and not GENDER_WORD_RE.match(variant):
                    variant = None  # not a gender word: treat as base text
                rec = KeyRecord(int(m.group(1)), variant, m.group(3).strip(),
                                None, line_no)
                cm = COMMENT_RE.search(rec.text)
                if cm:
                    rec.comment = cm.group(1).strip()
                self.key_lines += 1
                self.key_ids.add(rec.text_id)
                pending_key = rec
                if keep_keys:
                    yield rec
            elif line.startswith("STR-"):
                m = STR_RE.match(line)
                if not m:
                    continue
                self.str_lines += 1
                value = m.group(2).strip()
                if value:
                    self.nonempty_str_lines += 1
                rec = StrRecord(m.group(1), value, line_no)
                if pending_key is not None:
                    rec.owner_id = pending_key.text_id
                    rec.owner_variant = pending_key.variant
                yield rec
            elif line.startswith("#"):
                if self.langname is None:
                    self.leading_comments.append(line[1:].strip())
            else:
                m = DIRECTIVE_RE.match(line)
                if m:
                    name, value = m.group(1), m.group(2).strip()
                    if name == "LANGNAME":
                        self.langname = value
                    elif name == "GENDERS":
                        self.genders = int(value) if value.isdigit() else None
                    elif name == "BASESTRINGS":
                        self.basestrings = int(value) if value.isdigit() else None
                    else:
                        self.other_directives[name] = value

    def stats(self) -> dict[str, Any]:
        n = 0
        for _ in self.iter_records():
            n += 1
        return {
            "path": str(self.path),
            "sha256": self.sha256,
            "file_size": self.path.stat().st_size,
            "langname": self.langname,
            "genders": self.genders,
            "basestrings": self.basestrings,
            "other_directives": self.other_directives,
            "leading_comments": self.leading_comments,
            "key_lines": self.key_lines,
            "str_lines": self.str_lines,
            "nonempty_str_lines": self.nonempty_str_lines,
            "unique_key_ids": len(self.key_ids),
        }


class LtfIndex:
    """In-memory index: text id -> base English text (and optional variants)."""

    def __init__(self, path: str | Path):
        self.file = LtfFile(path)
        self.base_text: dict[int, str] = {}
        self.comment: dict[int, str] = {}
        self.variant_text: dict[int, dict[str, str]] = {}
        self.str_by_owner: dict[int, dict[str, str]] = {}
        for rec in self.file.iter_records(keep_keys=True):
            if isinstance(rec, KeyRecord):
                if rec.variant is None:
                    self.base_text[rec.text_id] = rec.base_text
                    if rec.comment:
                        self.comment[rec.text_id] = rec.comment
                else:
                    self.variant_text.setdefault(rec.text_id, {})[
                        rec.variant] = rec.base_text
            else:
                if rec.owner_id is not None and rec.text:
                    self.str_by_owner.setdefault(rec.owner_id, {})[
                        rec.owner_variant or ""] = rec.text

    def key(self, text_id: int) -> str | None:
        return self.base_text.get(text_id)

    def translated(self, text_id: int) -> str | None:
        """First non-empty STR attached to any line of this text id."""
        per = self.str_by_owner.get(text_id)
        if per:
            for v in per.values():
                if v:
                    return v
        return None


def scan_enum_value_records() -> list[dict[str, Any]]:
    """Scan all comp editor format XMLs for <list id="enum_values"> blocks
    and classify each value-record display-name form:
      translation  -> <translation id="name" translation_id="N" ... value="V"/>
      string       -> <string id="name" value="V"/>  (literal, not translatable)
      none         -> no name child
    The owning table code is the nearest preceding <record id="X"> (named
    tables, enums.xml) or <flags id="field" value="X"/> (inline field enums).
    Returns one entry per value record: {file, table_code, enum, enum_id,
    form, translation_id, value}.
    """
    out: list[dict[str, Any]] = []
    block_re = re.compile(r'<list id="enum_values"\s*>', re.S)
    rec_re = re.compile(r"<record\s+([^>]*?)(?:/>|>(.*?)</record\s*>)", re.S)
    attr_re = re.compile(r'(\w+)\s*=\s*"([^"]*)"')
    owner_re = re.compile(
        r'<record[^>]*\bid="([A-Za-z0-9_+\-]+)"[^>]*>|'
        r'<flags[^>]*\bid="field"[^>]*\bvalue="([A-Za-z0-9_+\-]+)"[^>]*/>')
    tr_name_re = re.compile(r'<translation[^>]*\bid="name"')
    st_name_re = re.compile(r'<string[^>]*\bid="name"')
    files = sorted(FORMAT_DIR.rglob("*.xml"))
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for bm in block_re.finditer(text):
            owners = list(owner_re.finditer(text, 0, bm.start()))
            if owners:
                last = owners[-1]
                table_code = last.group(1) or last.group(2)
            else:
                table_code = None
            # the list body ends at the matching </list>
            end = text.find("</list>", bm.end())
            body = text[bm.end(): end if end >= 0 else len(text)]
            for rm in rec_re.finditer(body):
                attrs = dict(attr_re.findall(rm.group(1) or ""))
                inner = rm.group(2) or ""
                iattrs = dict(attr_re.findall(inner))
                form = "none"
                tid = None
                value = None
                if tr_name_re.search(inner):
                    tid = iattrs.get("translation_id")
                    value = iattrs.get("value")
                    # translation without a numeric id behaves like a literal
                    form = "translation" if tid else "string"
                elif st_name_re.search(inner):
                    form = "string"
                    value = iattrs.get("value")
                rel = str(path.relative_to(ROOT)).replace("\\", "/")
                out.append({
                    "file": rel,
                    "table_code": table_code,
                    "enum": attrs.get("enum"),
                    "enum_id": attrs.get("enum_id"),
                    "form": form,
                    "translation_id": tid,
                    "value": value,
                })
    return out


def enum_code_blocks() -> dict[str, dict[str, Any]]:
    """Map the 4cc enum-table id -> defining file, from
    <record id="CODE"><list id="enum_values"> in enums.xml plus the
    exe-built tables from enum_extras.json."""
    tables: dict[str, dict[str, Any]] = {}
    text = ENUMS_XML.read_text(encoding="utf-8", errors="replace")
    for m in re.finditer(
            r'<record id="([A-Za-z0-9_+\-]{4})">\s*<list id="enum_values">',
            text):
        tables[m.group(1)] = {"file": "format/rule group/enums.xml",
                              "source": "resource xml"}
    extras = json.loads(
        (ROOT / "reports/editor_schema/enum_extras.json").read_text(
            encoding="utf-8"))
    for code, info in extras.items():
        tables.setdefault(code, {
            "file": "input/editor.exe (builder functions)",
            "source": "exe static/builder table"})
    return tables


def coverage(ltf_path: Path) -> dict[str, Any]:
    """Enum display-name provenance over the 304 tables' value records."""
    index = LtfIndex(ltf_path)
    values = scan_enum_value_records()
    tables = enum_code_blocks()
    per_table: dict[str, dict[str, int]] = {}
    missing_ids: dict[str, list[str]] = {}
    mismatch_examples: list[dict[str, Any]] = []
    forms: dict[str, int] = {"translation": 0, "string": 0, "none": 0}
    translatable = ltf_hit = value_match = 0
    for v in values:
        forms[v["form"]] += 1
        code = v.get("table_code") or "?"
        agg = per_table.setdefault(code, {"values": 0, "translation": 0,
                                          "string": 0, "none": 0,
                                          "ltf_key_hit": 0})
        agg["values"] += 1
        agg[v["form"]] += 1
        if v["form"] == "translation":
            translatable += 1
            tid = int(v["translation_id"])
            key = index.key(tid)
            if key is None:
                missing_ids.setdefault("translation", []).append(str(tid))
            else:
                ltf_hit += 1
                agg["ltf_key_hit"] += 1
                base = v["value"] or ""
                base_nc = COMMENT_RE.sub("", base).strip()
                if base_nc == key:
                    value_match += 1
                elif len(mismatch_examples) < 12:
                    mismatch_examples.append(
                        {"translation_id": str(tid), "table": code,
                         "xml_value": base, "ltf_key_text": key})
    return {
        "ltf": {"path": str(ltf_path), "sha256": index.file.sha256,
                "langname": index.file.langname},
        "value_record_forms": forms,
        "translation_form_total": translatable,
        "translation_ids_in_ltf": ltf_hit,
        "translation_ids_missing_from_ltf": sorted(
            set(missing_ids.get("translation", [])), key=int)[:50],
        "xml_value_eq_ltf_key_text": value_match,
        "mismatch_examples": mismatch_examples,
        "tables_seen": len(tables),
        "per_table": per_table,
        "note": "string-form names are literal (no translation id); none-form "
                "values get their name from exe builder tables or runtime.",
    }


# ---- minimal sample writer -------------------------------------------------

SAMPLE_TVTS = [
    # (translation_id, chinese display name, original English base text)
    (294166, "无", "None[COMMENT: Competition editor; no tv type]"),
    (294167, "卫星电视", "Satellite[COMMENT: Competition editor; satellite tv type]"),
    (294168, "全国电视", "National[COMMENT: Competition editor; national tv type]"),
    (294169, "付费电视", "Pay Per View[COMMENT: Competition editor; pay per view tv type]"),
    (301253, "不进行电视转播",
     "Don't Televise[COMMENT: Competition editor; tv type; dont televise this match]"),
]


def write_sample(path: Path, langname: str = "简体中文示例 (tvts)") -> dict[str, Any]:
    """Write a minimal legal .ltf: one enum table's display names in Chinese.

    Mirrors the example.ltf grammar: header, then for each text id a base
    KEY line (English base text preserved) followed by STR-1 (Chinese).
    """
    lines = [
        "# Language Text File Generated for Football Manager",
        f"LANGNAME: {langname}",
        "GENDERS: 0",
        "BASESTRINGS: 0",
        "",
    ]
    for tid, zh, base in SAMPLE_TVTS:
        lines.append(f"KEY-{tid}: {base}")
        lines.append("STR-1: " + zh)
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = "\ufeff" + "\n".join(lines)
    path.write_text(payload, encoding="utf-8", newline="\n")
    return {"path": str(path), "bytes": path.stat().st_size,
            "entries": len(SAMPLE_TVTS)}


def verify_roundtrip(path: Path) -> dict[str, Any]:
    """Re-parse a written sample with the reader and check the mapping
    id -> {key english, str chinese} equals what was written."""
    index = LtfIndex(path)
    ok = True
    rows = []
    for tid, zh, base in SAMPLE_TVTS:
        got_key = index.key(tid)
        got_str = index.translated(tid)
        want_key = COMMENT_RE.sub("", base).strip()
        row_ok = got_key == want_key and got_str == zh
        ok = ok and row_ok
        rows.append({"translation_id": tid, "ltf_key": got_key,
                     "ltf_str": got_str, "expected_str": zh, "ok": row_ok})
    return {"roundtrip_ok": ok, "langname": index.file.langname,
            "genders": index.file.genders, "rows": rows}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ltf", type=Path, default=DEFAULT_LTF)
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--lookup", help="comma separated translation ids")
    ap.add_argument("--coverage", action="store_true",
                    help="enum display-name provenance report")
    ap.add_argument("--make-sample", type=Path,
                    help="write minimal .ltf sample to this path")
    ap.add_argument("--verify-sample", type=Path,
                    help="roundtrip-verify a sample written by --make-sample")
    ap.add_argument("--out", type=Path,
                    help="write JSON result here instead of stdout")
    args = ap.parse_args()

    result: dict[str, Any]
    if args.make_sample:
        result = write_sample(args.make_sample)
        result["roundtrip"] = verify_roundtrip(args.make_sample)
    elif args.verify_sample:
        result = verify_roundtrip(args.verify_sample)
    elif args.lookup:
        index = LtfIndex(args.ltf)
        ids = [int(x) for x in args.lookup.split(",") if x.strip()]
        result = {"ltf": str(args.ltf), "lookups": []}
        for tid in ids:
            result["lookups"].append({
                "translation_id": tid,
                "ltf_key_text": index.key(tid),
                "comment": index.comment.get(tid),
                "variants": sorted(index.variant_text.get(tid, {})),
                "str_values": index.str_by_owner.get(tid),
            })
    elif args.coverage:
        result = coverage(args.ltf)
    else:
        ltf = LtfFile(args.ltf)
        result = ltf.stats()
    text = json.dumps(result, ensure_ascii=False, indent=1)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print("wrote", args.out)
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(text)


if __name__ == "__main__":
    main()
