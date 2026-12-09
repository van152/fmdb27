#!/usr/bin/env python3
"""Convert an FM24 comps.dbc preset semantics JSON into an editor_gen spec.

Input : reports/editor_presets/presets_semantics/<preset>.json
        (produced by scripts/modding_decode_presets.py)
Output: reports/editor_gen/preset_specs/<preset>.spec.json
        consumable by scripts/editor_gen.py in skeleton mode, plus a
        generated id-provider module `<preset>.id_provider.py`.

Design notes (see reports/editor_gen/PRESET_CONVERSION.md for the full rule
table):

* The preset uses a 4-char field-code vocabulary that is related to, but not
  identical with, the editor schema vocabulary. Only codes with static
  evidence are renamed into editor field codes; everything else is recorded
  in the spec's `passthrough` section (values preserved, counted honestly)
  and is NOT written into the XML.
* Calendar `mont` and season-window `dtrn.stmn/enmn` both use 1-based month
  IDs (1=jan..12=dec); weekday `dyow` is 1=sun..7=sat. The month fields have
  different roles but share the month enum baseline. Date years remain relative
  to base year 2000. The editor XML keeps the same relative-year convention
  (base_year=2000 + year components of 2000/2001 inside date records), so
  date records transfer verbatim; only the competition's start season
  (`styr` -> comp `year`) is parameterized as `parameters.season_year`.
* DB references (competition DBIDs, composite stage-name refs, nation ids)
  are emitted through editor_gen's `generate_id` hook so a total-assembly
  id-provider can reallocate them. The generated per-preset provider
  returns the preset's own recorded values ("faithful" mode - no invented
  association ids); a placeholder allocator demo ships alongside.
* Prize money / TV dates / ranking windows map onto the advanced-comp XML
  fields used by real editor files (typical_prize_money, prize_money,
  tv_dates, offset_dates, winner/loser_ranking_levels, ...). Round-level
  cash records have no native advanced-format home and are emitted as
  basic-stage-shaped records (winner_prize_money / loser_prize_money /
  appearance_money), flagged in the report; currency refs stay in the spec.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA = ROOT / "reports" / "editor_schema" / "master.json"
DEFAULT_OUT_DIR = ROOT / "reports" / "editor_gen" / "preset_specs"

MONTH_NAMES = ["jan", "feb", "mar", "apr", "may", "jun",
               "jul", "aug", "sep", "oct", "nov", "dec"]
DAY_NAMES = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]  # 1-based (1=sun)

STAGE_TYPE_BY_INT = {0: "cup", 1: "league"}  # inferred; see report

# Preset envelope metadata: recorded in spec meta, never editor fields.
META_CODES = {"vers", "ftye", "fxri", "file", "XSvC", "EdBr", "EdDt", "SubF"}

PASS_CAP = 40  # max passthrough samples kept per code


def tag_to_int(tag: str) -> int:
    raw = (tag or "").encode("ascii")[:4]
    raw = raw + b" " * (4 - len(raw))
    return struct.unpack(">I", raw)[0]


def int_to_tag(value: int) -> str:
    try:
        raw = struct.pack(">I", value & 0xFFFFFFFF)
    except struct.error:
        return ""
    return raw.decode("ascii", "replace").rstrip()


class Converter:
    def __init__(self, preset: dict[str, Any], schema: dict[str, Any],
                 season_year: int | None, id_mode: str,
                 branch: int | None = None, version: int | None = None) -> None:
        self.preset = preset
        self.schema = schema
        self.enums: dict[str, list[dict[str, Any]]] = schema.get("enums", {})
        self.id_mode = id_mode
        self.season_year = season_year
        self.branch = branch
        self.version = version
        self.consumed: Counter[str] = Counter()   # dotted paths consumed
        self.unknown_samples: dict[str, list[dict[str, Any]]] = {}
        self.unknown: Counter[str] = Counter()    # filled by walk_unknowns
        self.partial: dict[str, str] = {}         # mapped code -> data-loss note
        self.db_refs: list[dict[str, Any]] = []
        self.provider_calls: list[dict[str, Any]] = []
        self.fidelity: dict[str, Any] = {"source": {}, "emitted": {}}
        self.structured: dict[str, Any] = {}
        self.notes: list[str] = [
            "Date basis: calendar `mont` and season-window `dtrn.stmn/enmn` use the 1-based month IDs 1=Jan..12=Dec; their meanings differ but their month enum baseline is shared. Weekday dyow is 1=Sunday..7=Saturday. See reports/editor_presets/DATE_BASE_VERDICT.md."
        ]
        self.stage_tags: dict[int, int] = {}      # stage id tag -> stage index

    # ---------- low-level helpers ----------
    def enum_table(self, name: str) -> dict[int | str, str]:
        table = self.enums.get(name)
        result: dict[int | str, str] = {}
        if not table:
            return result
        for item in table.get("values", []):
            spelling = item.get("enum")
            if spelling is None:
                continue
            enum_id = item.get("enum_id")
            if enum_id is not None:
                try:
                    result[int(enum_id)] = str(spelling)
                except (TypeError, ValueError):
                    pass
            result[str(spelling)] = str(spelling)
        return result

    def enum_spelling(self, name: str, value: Any) -> str | None:
        table = self.enum_table(name)
        if isinstance(value, bool):
            value = int(value)
        if isinstance(value, int):
            return table.get(value)
        return table.get(str(value))

    def bitfield_spelling(self, name: str, value: int) -> tuple[str | None, int]:
        """Decompose a bitfield against a table whose enum ids are bit values.

        Power-of-two ids only (binary representation is unique); composite ids
        are accepted as exact single matches. Returns (string|None, residue).
        """
        table = self.enums.get(name)
        if not table:
            return None, value
        bits: dict[int, str] = {}
        exact: dict[int, str] = {}
        for item in table.get("values", []):
            spelling = item.get("enum")
            raw_id = item.get("enum_id")
            if spelling is None or raw_id is None:
                continue
            try:
                numeric = int(raw_id)
            except (TypeError, ValueError):
                continue
            exact[numeric] = str(spelling)
            if numeric > 0 and numeric & (numeric - 1) == 0:
                bits[numeric] = str(spelling)
        if value in exact:
            return exact[value], 0
        remainder = value
        chosen: list[str] = []
        for bit in sorted(bits, reverse=True):
            if remainder & bit:
                chosen.append(bits[bit])
                remainder &= ~bit
        if remainder == 0 and chosen:
            return ", ".join(chosen), 0
        return None, value

    def month_name(self, value: int) -> str:
        """Decode one-based month IDs (calendar mont and dtrn month bounds)."""
        return MONTH_NAMES[value - 1] if isinstance(value, int) and 1 <= value <= 12 else ""

    def day_name(self, value: int) -> str:
        if isinstance(value, int) and 1 <= value <= 7:
            return DAY_NAMES[value - 1]
        return ""

    def node(self, tag: str, code: str, value: Any) -> dict[str, Any]:
        return {"tag": tag, "id": code, "value": value}

    def record(self, code: str, children: list[dict[str, Any]]) -> dict[str, Any]:
        return {"tag": "record", "id": code, "children": children}

    def list_node(self, code: str, items: list[dict[str, Any]]) -> dict[str, Any]:
        return {"tag": "list", "id": code, "children": items}

    def tag_id_node(self, tag: str) -> dict[str, Any]:
        """Typed-record tag written as the `id` integer child, matching real
        editor XML (e.g. <integer id="id" value="1937010285"/>)."""
        return self.node("integer", "id", tag_to_int(tag or "    "))

    @staticmethod
    def record_tag(rec: dict[str, Any]) -> str:
        """The 4-char type tag of a preset record: either stored on the record
        itself or on its leading `id` field (the decoder's convention)."""
        tag = rec.get("tag")
        if tag:
            return str(tag)
        fields = rec.get("f") or []
        if fields and fields[0].get("c") == "id" and fields[0].get("tag"):
            return str(fields[0]["tag"])
        return ""

    def generate_ref(self, tag: str, code: str, kind: str, parent_code: str,
                     fallback: Any, source_path: str) -> dict[str, Any]:
        """Emit an ID-shaped value through editor_gen's --id-provider hook.

        The provider key is (kind, parent XML code, node XML code); repeated
        occurrences are resolved in document order (editor_gen walks the spec
        depth-first in order, so provider calls are deterministic).
        """
        self.provider_calls.append({
            "kind": kind,
            "parent_code": parent_code or "",
            "node_code": code,
            "fallback_value": fallback,
            "source_path": source_path,
        })
        self.db_refs.append({
            "kind": kind,
            "provider_key": f"{kind}|{parent_code or ''}|{code}",
            "source_path": source_path,
            "fallback_value": fallback,
            "note": "resolved via editor_gen --id-provider; the generated "
                    "faithful provider returns the preset's own recorded value",
        })
        return {"tag": tag, "id": code, "generate_id": kind}

    # ---------- unknown accounting ----------
    def walk_unknowns(self) -> None:
        def visit(value: Any, path: str) -> None:
            if not isinstance(value, dict):
                return
            kind = value.get("t")
            if kind == "record":
                for field in value.get("f", []):
                    visit(field, f"{path}.{field.get('c')}")
            elif kind == "list":
                for index, item in enumerate(value.get("items", [])):
                    visit(item, f"{path}[{index}]")
            else:
                code = value.get("c")
                if code is None:
                    return
                if path not in self.consumed:
                    self.unknown[code] += 1
                    samples = self.unknown_samples.setdefault(code, [])
                    if len(samples) < 5:
                        samples.append({"path": path, "t": value.get("t"),
                                        "v": value.get("v")})

        visit({"t": "record", "f": self.preset.get("root_fields", [])}, "")

    def count_source(self) -> None:
        fields = self.preset.get("root_fields", [])

        def find(code: str) -> dict[str, Any] | None:
            return next((f for f in fields if f.get("c") == code), None)

        src = self.fidelity["source"]
        stgs = find("stgs")
        stages = stgs.get("items", []) if stgs else []
        src["stages"] = len(stages)
        rounds_per_stage = []
        for st in stages:
            rnds = next((f for f in st.get("f", []) if f.get("c") == "rnds"), None)
            rounds_per_stage.append(rnds.get("n", 0) if rnds else 0)
        src["rounds_per_stage"] = rounds_per_stage
        rkli = find("rkli")
        src["rkli_rows"] = rkli.get("n", 0) if rkli else 0
        przm = next((f for f in (stages[0].get("f", []) if stages else [])
                     if f.get("c") == "przm"), None)
        src["stage0_prize_money_rows"] = przm.get("n", 0) if przm else 0
        rank = next((f for f in (stages[0].get("f", []) if stages else [])
                     if f.get("c") == "rank"), None)
        src["stage0_rank_rows"] = rank.get("n", 0) if rank else 0
        typz = find("typz")
        src["typical_prize_money_rows"] = typz.get("n", 0) if typz else 0
        hstn = find("hstn")
        src["history_entries"] = hstn.get("n", 0) if hstn else 0

        def count_leaves(value: dict[str, Any]) -> int:
            kind = value.get("t")
            if kind == "record":
                return sum(count_leaves(f) for f in value.get("f", []))
            if kind == "list":
                return sum(count_leaves(i) for i in value.get("items", []))
            return 1

        src["total_field_occurrences"] = sum(count_leaves(f) for f in fields)

    def scan_ncmp_uid(self, comp_value: Any) -> Any:
        """Find a composite uid for the root competition from ncmp records."""
        result: Any = None

        def visit(value: Any) -> None:
            nonlocal result
            if not isinstance(value, dict):
                return
            if value.get("t") == "record" and value.get("tag") == "ncmp":
                dbid = uid = None
                for sub in value.get("f", []):
                    if sub.get("c") == "comp" and isinstance(sub.get("v"), int) \
                            and sub.get("v", 0) >= 2**32:
                        uid = sub.get("v")
                    elif sub.get("c") == "DBID":
                        dbid = sub.get("v")
                if dbid == comp_value and uid is not None:
                    result = uid
                return
            if value.get("t") == "record":
                for field in value.get("f", []):
                    visit(field)
            elif value.get("t") == "list":
                for item in value.get("items", []):
                    visit(item)

        visit({"t": "record", "f": self.preset.get("root_fields", [])})
        return result

    # ---------- typed sub-record converters ----------
    def convert_dateish(self, rec: dict[str, Any], path: str,
                        xml_code: str) -> dict[str, Any] | None:
        """drdt/stdt/endt-style {id,time,dyow,dyom,mont,year} records."""
        children: list[dict[str, Any]] = [self.tag_id_node(self.record_tag(rec))]
        for field in rec.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                self.consumed[fpath] += 1
                continue
            if code == "time":
                children.append(self.node("integer", "time", field.get("v")))
            elif code == "dyow":
                children.append(self.node("string", "day_of_week",
                                          self.day_name(field.get("v", 0))))
            elif code == "dyom":
                children.append(self.node("integer", "day_of_month", field.get("v")))
            elif code == "mont":
                # `mont` is a one-based calendar month ID (1=Jan..12=Dec).
                children.append(self.node("string", "month",
                                          self.month_name(field.get("v", 0))))
            elif code == "year":
                children.append(self.node("integer", "year", field.get("v")))
            else:
                continue  # stays unknown via walk_unknowns
            self.consumed[fpath] += 1
        return self.record(xml_code, children)

    def match_rules_node(self, field: dict[str, Any],
                         path: str) -> dict[str, Any] | None:
        value = int(field.get("v") or 0)
        if value == 0:
            self.consumed[f"{path}"] += 1  # no rules; field omitted
            return None
        spelling, _ = self.bitfield_spelling("mtrl", value)
        if spelling is None:
            self.partial["mtrl"] = (
                f"match-rules bitfield {value} not fully decodable "
                "against the mtrl enum; kept in passthrough")
            return None
        return self.node("string", "match_rules", spelling)

    def convert_cash_record(self, rec: dict[str, Any], path: str,
                            xml_code: str) -> dict[str, Any]:
        children: list[dict[str, Any]] = [self.tag_id_node(self.record_tag(rec))]
        for field in rec.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                self.consumed[fpath] += 1
                continue
            if code == "cash":
                children.append(self.node("integer", "cash", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "curr":
                self.partial["curr"] = (
                    "currency DB reference has no editor XML representation; "
                    "amounts are emitted, currency stays in the spec passthrough")
            # unknown codes stay unconsumed -> walk_unknowns
        return self.record(xml_code, children)

    def convert_ranking_window(self, rec: dict[str, Any], path: str,
                               xml_code: str) -> dict[str, Any]:
        children: list[dict[str, Any]] = [self.tag_id_node(self.record_tag(rec))]
        code_map = {"crk": ("integer", "current"), "hgrk": ("integer", "high"),
                    "lwrk": ("integer", "low")}
        for field in rec.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                self.consumed[fpath] += 1
                continue
            if code in code_map:
                xml_tag, leaf = code_map[code]
                children.append(self.node(xml_tag, leaf, field.get("v")))
                self.consumed[fpath] += 1
        return self.record(xml_code, children)

    def convert_rank_row(self, item: dict[str, Any], path: str) -> dict[str, Any]:
        """Plain rank list rows {team, crk, hgrk, lwrk} (no record tag)."""
        children: list[dict[str, Any]] = []
        for field in item.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "team":
                children.append(self.node("integer", "team", field.get("v")))
            elif code == "crk":
                children.append(self.node("integer", "current", field.get("v")))
            elif code == "hgrk":
                children.append(self.node("integer", "high", field.get("v")))
            elif code == "lwrk":
                children.append(self.node("integer", "low", field.get("v")))
            else:
                continue
            self.consumed[fpath] += 1
        return {"tag": "record", "children": children}

    def convert_stage_name(self, field: dict[str, Any], path: str) -> dict[str, Any]:
        """stnm field: scalar stage-name id or {id, stgn[, ...]} record."""
        children = [self.tag_id_node("stnm")]
        if field.get("t") == "record":
            for sub in field.get("f", []):
                code = sub.get("c")
                fpath = f"{path}.{code}"
                if code == "id":
                    self.consumed[fpath] += 1
                    continue
                if code == "stgn":
                    value = sub.get("v")
                    xml_tag = "large" if isinstance(value, int) and value >= 2**31 else "integer"
                    children.append(self.node(xml_tag, "stgn", value))
                    self.consumed[fpath] += 1
            return self.record("stage_name", children)
        value = field.get("v")
        xml_tag = "large" if isinstance(value, int) and value >= 2**31 else "integer"
        self.consumed[path] += 1
        children.append(self.node(xml_tag, "stgn", value))
        return self.record("stage_name", children)

    def convert_stage_name_ref(self, rec: dict[str, Any], path: str,
                               xml_code: str, parent_code: str) -> dict[str, Any]:
        """mnsn/nmsn records {stgn[, DBID]} or scalars -> stage-name ref record."""
        children: list[dict[str, Any]] = [self.tag_id_node("mnsn")]
        dbid: Any = None
        stgn: Any = None
        if rec.get("t") == "record":
            for sub in rec.get("f", []):
                code = sub.get("c")
                fpath = f"{path}.{code}"
                if code == "id":
                    self.consumed[fpath] += 1
                elif code == "stgn":
                    stgn = sub.get("v")
                    self.consumed[fpath] += 1
                elif code == "DBID":
                    dbid = sub.get("v")
                    self.consumed[fpath] += 1
        else:
            stgn = rec.get("v")
            self.consumed[path] += 1
        if stgn is not None:
            xml_tag = "large" if isinstance(stgn, int) and stgn >= 2**31 else "integer"
            children.append(self.node(xml_tag, "stgn", stgn))
        if dbid is not None:
            children.append(self.generate_ref(
                "integer", "DBID", "stage_name_dbid", parent_code, dbid, path))
        return self.record(xml_code, children)

    def convert_comp_ref(self, field: dict[str, Any], path: str) -> dict[str, Any]:
        """ncmp/comp records {comp uid, DBID} -> editor competition record."""
        children: list[dict[str, Any]] = [self.tag_id_node("comp")]
        dbid: Any = None
        uid: Any = None
        for sub in field.get("f", []):
            code = sub.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                self.consumed[fpath] += 1
                continue
            if code == "comp":
                value = sub.get("v")
                if isinstance(value, int) and value >= 2**32:
                    uid = value
                else:
                    dbid = value
                self.consumed[fpath] += 1
            elif code == "DBID":
                if dbid is None:
                    dbid = sub.get("v")
                self.consumed[fpath] += 1
        if uid is not None:
            children.append(self.generate_ref(
                "large", "competition", "competition_uid", "competition", uid, path))
        if dbid is not None:
            children.append(self.generate_ref(
                "integer", "DBID", "competition_dbid", "competition", dbid, path))
        return self.record("competition", children)

    def build_competition_ref(self, dbid: Any, path: str,
                              uid: Any = None) -> dict[str, Any]:
        children = [self.tag_id_node("comp")]
        if uid is not None:
            children.append(self.generate_ref(
                "large", "competition", "competition_uid", "competition", uid, path))
        children.append(self.generate_ref(
            "integer", "DBID", "competition_dbid", "competition", dbid, path))
        return self.record("competition", children)

    def convert_offset_item(self, item: dict[str, Any], path: str) -> dict[str, Any] | None:
        """ofsd items {nmmt,time,strl,dyof,...} -> editor offset_dates item."""
        children: list[dict[str, Any]] = []
        for field in item.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "dyof":
                children.append(self.node("integer", "day_offset", field.get("v")))
            elif code == "time":
                children.append(self.node("integer", "time", field.get("v")))
            elif code == "nmmt":
                children.append(self.node("integer", "number_matches", field.get("v")))
            elif code == "strl":
                spelling = self.enum_spelling("strl", field.get("v"))
                if spelling is None:
                    self.partial["strl"] = (
                        f"stadium-rules value {field.get('v')} not in the strl enum")
                    continue
                children.append(self.node("string", "stadium_rules", spelling))
            elif code == "dyow":
                children.append(self.node("string", "day_of_week",
                                          self.day_name(field.get("v", 0))))
            else:
                continue
            self.consumed[fpath] += 1
        if not children:
            return None
        return {"tag": "record", "children": children}

    def convert_date_record(self, rec: dict[str, Any], path: str,
                            parent_code: str) -> dict[str, Any]:
        """Round-level date/dat2 records -> editor `date` record with
        match_rules / main_stage_name / offset_dates."""
        children: list[dict[str, Any]] = [self.tag_id_node(self.record_tag(rec) or "date")]
        offset_items: list[dict[str, Any]] = []
        for field in rec.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                self.consumed[fpath] += 1
                continue
            if code == "time":
                children.append(self.node("integer", "time", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "mtrl":
                node = self.match_rules_node(field, fpath)
                if node is not None:
                    children.append(node)
                    self.consumed[fpath] += 1
            elif code == "mnsn":
                children.append(self.node("integer", "main_stage_name", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "sbsn":
                children.append(self.node("integer", "sub_stage_name", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "ofsd":
                for index, item in enumerate(field.get("items", [])):
                    node = self.convert_offset_item(item, f"{fpath}[{index}]")
                    if node is not None:
                        offset_items.append(node)
                self.consumed[fpath] += 1
            # dyof/mnsn-scalar/other codes stay unconsumed
        if offset_items:
            children.append(self.list_node("offset_dates", offset_items))
        return self.record("date", children)

    def convert_dat2_offsets(self, rec: dict[str, Any], path: str) -> list[dict[str, Any]]:
        """dat2 second-leg record -> offset_dates items {day_offset, time,
        main_stage_name, sub_stage_name[, ofsd items]}; its mtrl stays in
        passthrough."""
        main: list[dict[str, Any]] = []
        extra: list[dict[str, Any]] = []
        for field in rec.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                self.consumed[fpath] += 1
                continue
            if code == "dyof":
                main.append(self.node("integer", "day_offset", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "time":
                main.append(self.node("integer", "time", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "mnsn":
                main.append(self.node("integer", "main_stage_name", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "sbsn":
                main.append(self.node("integer", "sub_stage_name", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "ofsd":
                for index, item in enumerate(field.get("items", [])):
                    node = self.convert_offset_item(item, f"{fpath}[{index}]")
                    if node is not None:
                        extra.append(node)
                self.consumed[fpath] += 1
        nodes: list[dict[str, Any]] = []
        if main:
            nodes.append({"tag": "record", "children": main})
        nodes.extend(extra)
        return nodes

    def convert_tvds_item(self, item: dict[str, Any], path: str) -> dict[str, Any] | None:
        children: list[dict[str, Any]] = []
        for field in item.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "nmmt":
                children.append(self.node("integer", "number_matches", field.get("v")))
            elif code == "ndow":
                children.append(self.node("string", "new_day_of_week",
                                          self.day_name(field.get("v", 0))))
            elif code == "dyow":
                children.append(self.node("string", "day_of_week",
                                          self.day_name(field.get("v", 0))))
            elif code == "tvty":
                spelling = self.enum_spelling("tvts", field.get("v"))
                if spelling is None:
                    continue
                children.append(self.node("string", "tv_type", spelling))
            elif code == "tvmt":
                spelling = self.enum_spelling("tvmt", field.get("v"))
                if spelling is None:
                    continue
                children.append(self.node("string", "matches_type", spelling))
            elif code == "ntim":
                children.append(self.node("integer", "new_time", field.get("v")))
            elif code == "tvrp":
                children.append(self.node("boolean", "televise_replay",
                                          "true" if field.get("v") else "false"))
            elif code == "fsdi":
                children.append(self.node("integer", "first_date_index", field.get("v")))
            elif code == "lsdi":
                children.append(self.node("integer", "last_date_index", field.get("v")))
            else:
                continue
            self.consumed[fpath] += 1
        if not children:
            return None
        return {"tag": "record", "children": children}

    def convert_vlgr_item(self, item: dict[str, Any], path: str) -> dict[str, Any] | None:
        """vlgr {type, sed1, sed2} -> valid_rules item; `type` stays an
        integer because the valid_rules type enum spelling is not established."""
        children: list[dict[str, Any]] = []
        for field in item.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "type":
                children.append(self.node("integer", "type", field.get("v")))
            elif code == "sed1":
                children.append(self.node("integer", "seeding_1", field.get("v")))
            elif code == "sed2":
                children.append(self.node("integer", "seeding_2", field.get("v")))
            else:
                continue
            self.consumed[fpath] += 1
        if not children:
            return None
        return {"tag": "record", "children": children}

    def convert_ctmp_item(self, item: dict[str, Any], path: str) -> dict[str, Any] | None:
        code_map = {"ctin": "cup_tie_index", "hlct": "home_team_index",
                    "alct": "away_team_index", "hlti": "home_last_cup_tie",
                    "alti": "away_last_cup_tie"}
        children: list[dict[str, Any]] = []
        for field in item.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code in code_map:
                children.append(self.node("integer", code_map[code], field.get("v")))
                self.consumed[fpath] += 1
        if not children:
            return None
        return {"tag": "record", "children": children}

    def convert_teams_item(self, item: dict[str, Any],
                           path: str) -> dict[str, Any] | None:
        children: list[dict[str, Any]] = []
        comp_ref: dict[str, Any] | None = None
        stage_value: Any = None
        for field in item.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                spelling = self.enum_spelling("StTy", field.get("v"))
                if spelling is not None:
                    children.append(self.node("string", "id", spelling))
                    self.consumed[fpath] += 1
                else:
                    self.partial["StTy"] = (
                        f"teams source id {field.get('v')} not in the StTy enum")
            elif code == "stag":
                # stage index within this stage list (matches editor `stage`)
                stage_value = field.get("v")
                self.consumed[fpath] += 1
            elif code == "comp":
                if field.get("t") == "record":
                    comp_ref = self.convert_comp_ref(field, fpath)
                else:
                    comp_ref = self.build_competition_ref(field.get("v"), fpath)
                    self.consumed[fpath] += 1
            elif code == "ncmp":
                comp_ref = self.convert_comp_ref(field, fpath)
            else:
                continue  # ASIF/qtsd/seed/scnc/semt stay in passthrough
        if stage_value is not None:
            children.append(self.node("string", "stage", str(stage_value)))
        if comp_ref is not None:
            children.append(comp_ref)
        if not children:
            return None
        return {"tag": "record", "children": children}

    # ---------- round / stage ----------
    def convert_round(self, rec: dict[str, Any], path: str) -> dict[str, Any]:
        children: list[dict[str, Any]] = []
        date_node: dict[str, Any] | None = None
        for field in rec.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                self.consumed[fpath] += 1
            elif code == "stnm":
                children.append(self.convert_stage_name(field, fpath))
            elif code == "drdt":
                node = self.convert_dateish(field, fpath, "draw_date")
                if node is not None:
                    children.append(node)
                self.consumed[fpath] += 1
            elif code == "date":
                date_node = self.convert_date_record(field, fpath, "date")
                children.append(date_node)
                self.consumed[fpath] += 1
            elif code == "dat2":
                # second-leg record -> offset_dates items on the round's date
                if date_node is None:
                    date_node = self.record("date", [self.tag_id_node("date")])
                    children.append(date_node)
                holder = next((c for c in date_node.get("children", [])
                               if c.get("id") == "offset_dates"), None)
                if holder is None:
                    holder = self.list_node("offset_dates", [])
                    date_node["children"].append(holder)
                for node in self.convert_dat2_offsets(field, fpath):
                    holder["children"].append(node)
                self.consumed[fpath] += 1
            elif code == "ntms":
                children.append(self.node("integer", "number_teams", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "nmmt":
                children.append(self.node("integer", "number_matches", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "nmlg":
                children.append(self.node("integer", "number_legs", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "nmrp":
                children.append(self.node("integer", "number_replays", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "nmxt":
                children.append(self.node("integer", "number_extra_teams", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "nchd":
                children.append(self.node("integer", "number_check_days", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "prio":
                children.append(self.node(
                    "string", "priority",
                    self.enum_spelling("prio", field.get("v")) or field.get("v")))
                self.consumed[fpath] += 1
            elif code == "drrl":
                value = int(field.get("v") or 0)
                if value == 0:
                    self.consumed[fpath] += 1  # no draw rules; field omitted
                else:
                    spelling, _ = self.bitfield_spelling("drls", value)
                    if spelling is None:
                        self.partial["drrl"] = (
                            f"draw-rules bitfield {value} not fully decoded "
                            "against the drls enum; kept in passthrough")
                    else:
                        children.append(self.node("string", "draw_rules", spelling))
                        self.consumed[fpath] += 1
            elif code == "cdes":
                children.append(self.node(
                    "string", "draw_environment_size",
                    self.enum_spelling("cdes", field.get("v")) or field.get("v")))
                self.consumed[fpath] += 1
            elif code == "strl":
                children.append(self.node(
                    "string", "stadium_rules",
                    self.enum_spelling("strl", field.get("v")) or field.get("v")))
                self.consumed[fpath] += 1
            elif code == "subr":
                children.append(self.node(
                    "string", "subs_rules",
                    self.enum_spelling("subs", field.get("v")) or field.get("v")))
                self.consumed[fpath] += 1
            elif code == "wrnk":
                children.append(self.convert_ranking_window(
                    field, fpath, "winner_ranking_levels"))
                self.consumed[fpath] += 1
            elif code == "lrnk":
                children.append(self.convert_ranking_window(
                    field, fpath, "loser_ranking_levels"))
                self.consumed[fpath] += 1
            elif code == "wnpz":
                children.append(self.convert_cash_record(field, fpath, "winner_prize_money"))
                self.consumed[fpath] += 1
            elif code == "lspz":
                children.append(self.convert_cash_record(field, fpath, "loser_prize_money"))
                self.consumed[fpath] += 1
            elif code == "apmn":
                children.append(self.convert_cash_record(field, fpath, "appearance_money"))
                self.consumed[fpath] += 1
            elif code == "tvds":
                items = [self.convert_tvds_item(it, f"{fpath}[{i}]")
                         for i, it in enumerate(field.get("items", []))]
                children.append(self.list_node(
                    "tv_dates", [it for it in items if it is not None]))
                self.consumed[fpath] += 1
            elif code == "vlgr":
                items = [self.convert_vlgr_item(it, f"{fpath}[{i}]")
                         for i, it in enumerate(field.get("items", []))]
                children.append(self.list_node(
                    "valid_rules", [it for it in items if it is not None]))
                self.consumed[fpath] += 1
            elif code == "ctmp":
                items = [self.convert_ctmp_item(it, f"{fpath}[{i}]")
                         for i, it in enumerate(field.get("items", []))]
                children.append(self.list_node(
                    "cup_tie_mappings", [it for it in items if it is not None]))
                self.consumed[fpath] += 1
            elif code == "ofsd":
                items = [self.convert_offset_item(it, f"{fpath}[{i}]")
                         for i, it in enumerate(field.get("items", []))]
                children.append(self.list_node(
                    "offset_dates", [it for it in items if it is not None]))
                self.consumed[fpath] += 1
            # iqum/mstc/curr/... remain unconsumed -> passthrough
        return {"tag": "record", "children": children}

    def convert_schedule_container(self, rec: dict[str, Any],
                                   path: str) -> dict[str, Any] | None:
        """preset sche item (lgsh-like) -> editor schedule item."""
        children: list[dict[str, Any]] = []
        for field in rec.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "chcl":
                spelling = self.enum_spelling("check_clashes", field.get("v"))
                if spelling is not None:
                    children.append(self.node("string", "check_clashes", spelling))
                    self.consumed[fpath] += 1
                else:
                    self.partial["check_clashes"] = (
                        f"chcl value {field.get('v')} not in check_clashes enum")
            elif code == "mtdy":
                items: list[dict[str, Any]] = []
                for index, item in enumerate(field.get("items", [])):
                    item_children: list[dict[str, Any]] = []
                    for sub in item.get("f", []):
                        sub_code = sub.get("c")
                        sub_path = f"{fpath}[{index}].{sub_code}"
                        if sub_code == "dyow":
                            item_children.append(self.node(
                                "string", "day_of_week",
                                self.day_name(sub.get("v", 0))))
                        elif sub_code == "time":
                            item_children.append(self.node("integer", "time", sub.get("v")))
                        else:
                            continue
                        self.consumed[sub_path] += 1
                    if item_children:
                        items.append({"tag": "record", "children": item_children})
                self.consumed[fpath] += 1
                children.append(self.list_node("match_days", items))
            elif code == "tvds":
                items = [self.convert_tvds_item(it, f"{fpath}[{i}]")
                         for i, it in enumerate(field.get("items", []))]
                self.consumed[fpath] += 1
                children.append(self.list_node(
                    "tv_dates", [it for it in items if it is not None]))
            elif code == "brpd":
                items = self.convert_break_periods(field, fpath)
                self.consumed[fpath] += 1
                children.append(self.list_node("break_periods", items))
            elif code == "dats":
                self.partial["dats"] = (
                    "league date rules kept in spec passthrough (dtfl flags / "
                    "hdty / cchp / rmic / idwi / amst have no confirmed editor "
                    "spellings; mixed absolute-date shapes)")
        if not children:
            return None
        return {"tag": "record", "children": children}

    def convert_break_periods(self, field: dict[str, Any],
                              path: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for index, item in enumerate(field.get("items", [])):
            children: list[dict[str, Any]] = []
            for sub in item.get("f", []):
                code = sub.get("c")
                sub_path = f"{path}[{index}].{code}"
                if code in ("stdt", "endt"):
                    xml_code = "start_date" if code == "stdt" else "end_date"
                    node = self.convert_dateish(sub, sub_path, xml_code)
                    if node is not None:
                        children.append(node)
                    self.consumed[sub_path] += 1
                elif code == "sdfd":
                    children.append(self.convert_fixture_date_ref(
                        sub, sub_path, "start_date_fixture_date"))
                    self.consumed[sub_path] += 1
                elif code == "edfd":
                    children.append(self.convert_fixture_date_ref(
                        sub, sub_path, "end_date_fixture_date"))
                    self.consumed[sub_path] += 1
                elif code == "blpm":
                    children.append(self.node("boolean", "block_postponed_matches",
                                              "true" if sub.get("v") else "false"))
                    self.consumed[sub_path] += 1
                elif code == "AlSd":
                    children.append(self.node("boolean", "allow_specified_date",
                                              "true" if sub.get("v") else "false"))
                    self.consumed[sub_path] += 1
                elif code == "enyr":
                    children.append(self.node("integer", "end_year", sub.get("v")))
                    self.consumed[sub_path] += 1
                elif code == "styo":
                    children.append(self.node("integer", "start_year", sub.get("v")))
                    self.consumed[sub_path] += 1
            if children:
                items.append({"tag": "record", "children": children})
        return items

    def convert_fixture_date_ref(self, rec: dict[str, Any], path: str,
                                 xml_code: str) -> dict[str, Any]:
        children: list[dict[str, Any]] = [self.tag_id_node(self.record_tag(rec))]
        for sub in rec.get("f", []):
            code = sub.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                self.consumed[fpath] += 1
                continue
            children.append(self.node("integer", str(code), sub.get("v")))
            self.consumed[fpath] += 1
        return self.record(xml_code, children)

    def convert_stage(self, rec: dict[str, Any], path: str) -> dict[str, Any]:
        children: list[dict[str, Any]] = []
        for field in rec.get("f", []):
            code = field.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                children.append(self.node("string", "id", field.get("tag") or ""))
                self.consumed[fpath] += 1
            elif code == "indx":
                children.append(self.node("integer", "index", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "type":
                children.append(self.node(
                    "string", "type",
                    STAGE_TYPE_BY_INT.get(field.get("v"), field.get("v"))))
                self.consumed[fpath] += 1
            elif code == "ntms":
                children.append(self.node("integer", "number_teams", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "stnm":
                children.append(self.convert_stage_name(field, fpath))
            elif code == "rnds":
                items = [self.convert_round(it, f"{fpath}[{i}]")
                         for i, it in enumerate(field.get("items", []))]
                self.consumed[fpath] += 1
                children.append(self.list_node("rounds", items))
            elif code == "rank":
                items = [self.convert_rank_row(it, f"{fpath}[{i}]")
                         for i, it in enumerate(field.get("items", []))]
                self.consumed[fpath] += 1
                children.append(self.list_node("ranking_levels", items))
            elif code == "tems":
                items = [self.convert_teams_item(it, f"{fpath}[{i}]")
                         for i, it in enumerate(field.get("items", []))]
                self.consumed[fpath] += 1
                children.append(self.list_node(
                    "teams", [it for it in items if it is not None]))
            elif code == "strq":
                items = self.convert_strq(field, fpath)
                self.consumed[fpath] += 1
                if items is not None:
                    children.append(self.list_node("requirements", items))
            elif code == "sche":
                items = [self.convert_schedule_container(it, f"{fpath}[{i}]")
                         for i, it in enumerate(field.get("items", []))]
                self.consumed[fpath] += 1
                children.append(self.list_node(
                    "schedule", [it for it in items if it is not None]))
            elif code == "nrds":
                children.append(self.node("integer", "number_rounds", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "prio":
                children.append(self.node(
                    "string", "priority",
                    self.enum_spelling("prio", field.get("v")) or field.get("v")))
                self.consumed[fpath] += 1
            elif code == "subr":
                children.append(self.node(
                    "string", "subs_rules",
                    self.enum_spelling("subs", field.get("v")) or field.get("v")))
                self.consumed[fpath] += 1
            elif code == "fxor":
                spelling = self.enum_spelling("fixture_order", field.get("v"))
                if spelling is None:
                    self.partial["fxor"] = (
                        f"fixture-order value {field.get('v')} has no established "
                        "enum spelling; kept as integer")
                    children.append(self.node("integer", "fixture_order", field.get("v")))
                else:
                    children.append(self.node("string", "fixture_order", spelling))
                self.consumed[fpath] += 1
            elif code == "sort":
                spellings: list[dict[str, Any]] = []
                for index, raw in enumerate(field.get("items", [])):
                    self.consumed[f"{fpath}[{index}]"] += 1
                    value = raw.get("v") if isinstance(raw, dict) else raw
                    spelling = self.enum_spelling("srrl", value)
                    if spelling is not None:
                        spellings.append({"tag": "string", "value": spelling})
                    else:
                        self.partial["srrl"] = (
                            f"sort rule {value} not in the srrl enum; row kept as integer")
                        spellings.append({"tag": "integer", "value": value})
                self.consumed[fpath] += 1
                children.append(self.list_node("sort_rules", spellings))
            elif code == "przm":
                items: list[dict[str, Any]] = []
                for index, item in enumerate(field.get("items", [])):
                    row_children: list[dict[str, Any]] = []
                    for sub in item.get("f", []):
                        sub_code = sub.get("c")
                        sub_path = f"{fpath}[{index}].{sub_code}"
                        if sub_code == "posn":
                            row_children.append(self.node("integer", "position", sub.get("v")))
                        elif sub_code == "cash":
                            row_children.append(self.node("integer", "cash", sub.get("v")))
                        else:
                            continue
                        self.consumed[sub_path] += 1
                    if row_children:
                        items.append({"tag": "record", "children": row_children})
                self.consumed[fpath] += 1
                children.append(self.list_node("prize_money", items))
            elif code == "relr":
                node = self.convert_relegation(field, fpath)
                self.consumed[fpath] += 1
                if node is not None:
                    children.append(node)
            elif code == "tvDd":
                items = self.convert_tv_decision_dates(field, fpath)
                self.consumed[fpath] += 1
                children.append(self.list_node("tv_decision_dates", items))
            elif code == "ldos":
                children.append(self.node("integer", "last_day_of_season_stage_index",
                                          field.get("v")))
                self.consumed[fpath] += 1
            elif code == "apmn":
                children.append(self.convert_cash_record(field, fpath, "appearance_money"))
                self.consumed[fpath] += 1
        return {"tag": "record", "children": children}

    def convert_strq(self, field: dict[str, Any],
                     path: str) -> list[dict[str, Any]] | None:
        """strq {stag, pref, iEsT} -> requirements items (inferred mapping)."""
        items: list[dict[str, Any]] = []
        for index, item in enumerate(field.get("items", [])):
            children: list[dict[str, Any]] = []
            stage_ref: str | None = None
            for sub in item.get("f", []):
                code = sub.get("c")
                sub_path = f"{path}[{index}].{code}"
                if code == "stag":
                    value = sub.get("v")
                    if value in self.stage_tags:
                        stage_ref = str(self.stage_tags[value])
                    elif isinstance(value, int) and 0 <= value < len(self.stage_tags):
                        # direct stage index (observed for same-stage refs)
                        stage_ref = str(value)
                    else:
                        stage_ref = int_to_tag(int(value)) if isinstance(value, int) else ""
                        self.notes.append(
                            "strq.stag references stage tag "
                            f"{stage_ref!r} outside this preset's stages; "
                            "serialized verbatim as the requirement stage")
                    self.consumed[sub_path] += 1
                elif code == "pref":
                    children.append(self.node("boolean", "process_early_finish",
                                              "true" if sub.get("v") else "false"))
                    self.consumed[sub_path] += 1
                elif code == "iEsT":
                    children.append(self.node("boolean", "check_if_empty_stage",
                                              "true" if sub.get("v") else "false"))
                    self.consumed[sub_path] += 1
            if stage_ref is not None:
                children.insert(0, self.node("string", "stage", stage_ref))
            if children:
                items.append({"tag": "record", "children": children})
        return items or None

    def convert_relegation(self, field: dict[str, Any],
                           path: str) -> dict[str, Any] | None:
        rec = field
        children: list[dict[str, Any]] = [self.tag_id_node(self.record_tag(rec) or "rlgr")]
        comp_ref: dict[str, Any] | None = None
        for sub in rec.get("f", []):
            code = sub.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                self.consumed[fpath] += 1
            elif code == "nrpl":
                children.append(self.node("integer", "number_places", sub.get("v")))
                self.consumed[fpath] += 1
            elif code == "comp":
                comp_ref = self.build_competition_ref(sub.get("v"), fpath)
                self.consumed[fpath] += 1
        if comp_ref is not None:
            children.append(comp_ref)
        return self.record("relegation", children)

    def convert_tv_decision_dates(self, field: dict[str, Any],
                                  path: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for index, item in enumerate(field.get("items", [])):
            children: list[dict[str, Any]] = []
            for sub in item.get("f", []):
                code = sub.get("c")
                sub_path = f"{path}[{index}].{code}"
                if code == "d2lA":
                    children.append(self.node("integer", "days_to_look_ahead", sub.get("v")))
                    self.consumed[sub_path] += 1
                elif code == "tvDp":
                    children.append(self.node("integer", "tv_decision_period", sub.get("v")))
                    self.consumed[sub_path] += 1
                elif code == "stdt":
                    node = self.convert_dateish(sub, sub_path, "start_date")
                    if node is not None:
                        children.append(node)
                    self.consumed[sub_path] += 1
            if children:
                items.append({"tag": "record", "children": children})
        return items

    # ---------- root ----------
    def convert_root(self) -> dict[str, Any]:
        fields = self.preset.get("root_fields", [])
        comp_fields: list[dict[str, Any]] = []
        comp_value: Any = None
        metadata: dict[str, Any] = {}
        for field in fields:
            code = field.get("c")
            if code == "comp":
                comp_value = field.get("v")
                self.consumed[".comp"] += 1
            elif code == "styr":
                if self.season_year is None:
                    self.season_year = field.get("v")
                self.consumed[".styr"] += 1

        uid = self.scan_ncmp_uid(comp_value) if comp_value is not None else None
        if comp_value is not None:
            comp_fields.append(self.build_competition_ref(
                comp_value, ".comp", uid=uid))
        branch = self.branch if self.branch is not None else             (self.preset.get("comps_txt") or {}).get("branch")
        if branch is not None:
            comp_fields.append(self.node("integer", "branch", branch))
        comp_fields.append(self.node("integer", "version",
                                     1000 if self.version is None else self.version))

        for field in fields:
            code = field.get("c")
            fpath = f".{code}" if code else ""
            if code in ("comp", "styr"):
                continue
            if code in META_CODES:
                metadata[code] = field.get("v")
                self.consumed[fpath] += 1
                continue
            if code == "type":
                spelling = self.enum_spelling("cmty", field.get("v"))
                if spelling is not None:
                    comp_fields.append(self.node("string", "type", spelling))
                    self.consumed[fpath] += 1
                else:
                    self.partial["cmty"] = (
                        f"comp type {field.get('v')} not in the cmty enum")
            elif code == "levl":
                comp_fields.append(self.node("integer", "level", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "year":
                comp_fields.append(self.node(
                    "integer", "year",
                    self.season_year if self.season_year is not None else field.get("v")))
                self.consumed[fpath] += 1
            elif code == "bsyr":
                comp_fields.append(self.node("integer", "base_year", field.get("v")))
                self.consumed[fpath] += 1
            elif code == "desc":
                comp_fields.append(self.node("string", "description",
                                             str(field.get("v") or "")))
                self.consumed[fpath] += 1
            elif code == "dtrn":
                node = self.convert_date_range(field, fpath)
                self.consumed[fpath] += 1
                if node is not None:
                    comp_fields.append(node)
            elif code == "rkli":
                node = self.convert_rkli(field, fpath)
                self.consumed[fpath] += 1
                if node is not None:
                    comp_fields.append(node)
            elif code == "stgs":
                self.collect_stage_tags(field)
                items = [self.convert_stage(it, f"{fpath}[{i}]")
                         for i, it in enumerate(field.get("items", []))]
                self.consumed[fpath] += 1
                comp_fields.append(self.list_node("stages", items))
            elif code == "typz":
                items = []
                for index, item in enumerate(field.get("items", [])):
                    row_children: list[dict[str, Any]] = []
                    for sub in item.get("f", []):
                        sub_code = sub.get("c")
                        sub_path = f"{fpath}[{index}].{sub_code}"
                        if sub_code == "levl":
                            row_children.append(self.node("unsigned_large", "level", sub.get("v")))
                        elif sub_code == "przm":
                            row_children.append(self.node("integer", "prize_money", sub.get("v")))
                        else:
                            continue
                        self.consumed[sub_path] += 1
                    if row_children:
                        items.append({"tag": "record", "children": row_children})
                self.consumed[fpath] += 1
                comp_fields.append(self.list_node("typical_prize_money", items))
            elif code == "natl":
                items = []
                for index, item in enumerate(field.get("items", [])):
                    for sub in item.get("f", []):
                        sub_path = f"{fpath}[{index}].{sub.get('c')}"
                        if sub.get("c") == "Nnat":
                            items.append({"tag": "record", "children": [
                                self.generate_ref("large", "Nnat", "nation_nnats",
                                                  "", sub.get("v"), sub_path)]})
                            self.consumed[sub_path] += 1
                self.consumed[fpath] += 1
                comp_fields.append(self.list_node("nation_list", items))
            elif code == "crgt":
                self.consumed[fpath] += 1
                comp_fields.append(self.list_node("registered_teams", []))
            elif code == "tems":
                items = [self.convert_teams_item(it, f"{fpath}[{i}]")
                         for i, it in enumerate(field.get("items", []))]
                self.consumed[fpath] += 1
                comp_fields.append(self.list_node(
                    "teams", [it for it in items if it is not None]))
            elif code == "inac":
                comp_fields.append(self.node("boolean", "comp_inactive",
                                             "true" if field.get("v") else "false"))
                self.notes.append(
                    "root `inac` mapped to comp_inactive (inferred; the preset "
                    "semantic note says 'Disable Test' - verify in the editor panel)")
                self.consumed[fpath] += 1
            elif code == "ygap":
                self.partial["ygap"] = (
                    "preset year-gap (seasons spanned minus 1) has no direct editor "
                    "field; comp year_interval emitted as 1")
                self.consumed[fpath] += 1
                comp_fields.append(self.node("integer", "year_interval", 1))
            elif code == "itvm":
                if field.get("n", 0):
                    self.partial["itvm"] = (
                        "non-empty initial TV money list: editor home is the "
                        "basic-league `initial_tv_money` cash; advanced shape unverified")
                self.consumed[fpath] += 1
            elif code == "hstn":
                self.structured["history"] = self.extract_history(field, fpath)
                self.consumed[fpath] += 1
            elif code == "ftcl":
                self.structured["season_splits"] = self.extract_ftcl(field, fpath)
                self.consumed[fpath] += 1
        return {"tag": "record", "children": comp_fields}, metadata

    def collect_stage_tags(self, field: dict[str, Any]) -> None:
        for index, item in enumerate(field.get("items", [])):
            id_field = next((f for f in item.get("f", []) if f.get("c") == "id"), None)
            if id_field is not None and isinstance(id_field.get("v"), int):
                self.stage_tags[id_field["v"]] = index

    def convert_date_range(self, field: dict[str, Any],
                           path: str) -> dict[str, Any]:
        children: list[dict[str, Any]] = [self.tag_id_node("dtrn")]
        for sub in field.get("f", []):
            code = sub.get("c")
            fpath = f"{path}.{code}"
            if code == "id":
                self.consumed[fpath] += 1
                continue
            if code == "stmn":
                children.append(self.node("string", "start_month",
                                          self.month_name(sub.get("v", 0))))
            elif code == "styo":
                children.append(self.node("integer", "start_year_offset", sub.get("v")))
            elif code == "enmn":
                children.append(self.node("string", "end_month",
                                          self.month_name(sub.get("v", 0))))
            elif code == "enyo":
                children.append(self.node("integer", "end_year_offset", sub.get("v")))
            else:
                continue
            self.consumed[fpath] += 1
        return self.record("date_range", children)

    def convert_rkli(self, field: dict[str, Any], path: str) -> dict[str, Any]:
        """rkli rows -> ranking_level_info items."""
        items: list[dict[str, Any]] = []
        for index, item in enumerate(field.get("items", [])):
            children: list[dict[str, Any]] = []
            for sub in item.get("f", []):
                code = sub.get("c")
                sub_path = f"{path}[{index}].{code}"
                if code == "levl":
                    children.append(self.node("integer", "level", sub.get("v")))
                    self.consumed[sub_path] += 1
                elif code == "ntms":
                    children.append(self.node("integer", "number_teams", sub.get("v")))
                    self.consumed[sub_path] += 1
                elif code == "type":
                    spelling = self.enum_spelling("rlty", sub.get("v"))
                    if spelling is None:
                        self.partial["rlty"] = (
                            "rkli.type kept as integer; the ranking_level_info "
                            "type enum spelling is not established")
                        children.append(self.node("integer", "type", sub.get("v")))
                    else:
                        children.append(self.node("string", "type", spelling))
                    self.consumed[sub_path] += 1
                elif code == "mnsn":
                    children.append(self.convert_stage_name_ref(
                        sub, sub_path, "main_stage_name", "main_stage_name"))
                elif code in ("cts1", "cts2"):
                    slot = "1" if code == "cts1" else "2"
                    children.append(self.node("integer", f"count_teams_from_stage_{slot}",
                                              sub.get("v")))
                    self.consumed[sub_path] += 1
            items.append({"tag": "record", "children": children})
        return self.list_node("ranking_level_info", items)

    def extract_history(self, field: dict[str, Any], path: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for index, item in enumerate(field.get("items", [])):
            row: dict[str, Any] = {}
            for sub in item.get("f", []):
                code = sub.get("c")
                sub_path = f"{path}[{index}].{code}"
                if code == "nati":
                    row["winner_nation"] = self.extract_db_ref(sub, sub_path, "nation")
                    self.consumed[sub_path] += 1
                elif code == "year":
                    row["year"] = sub.get("v")
                    self.consumed[sub_path] += 1
                elif code in ("Chsl", "natl"):
                    row[code] = self.extract_history_refs(sub, f"{sub_path}", code)
                    self.consumed[sub_path] += 1
            out.append(row)
        return out

    def extract_history_refs(self, field: dict[str, Any], path: str,
                             label: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for index, item in enumerate(field.get("items", [])):
            row: dict[str, Any] = {}
            for sub in item.get("f", []):
                code = sub.get("c")
                sub_path = f"{path}[{index}].{code}"
                if code in ("stad", "Nnat", "DBID"):
                    row[code] = sub.get("v")
                    self.db_refs.append({
                        "kind": f"history_{label}_{code}",
                        "source_path": sub_path,
                        "fallback_value": sub.get("v"),
                        "note": "history entry reference; no editor XML home - spec only",
                    })
                    self.consumed[sub_path] += 1
                elif code == "id":
                    self.consumed[sub_path] += 1
            if row:
                out.append(row)
        return out

    def extract_ftcl(self, field: dict[str, Any], path: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for index, item in enumerate(field.get("items", [])):
            row: dict[str, Any] = {}
            for sub in item.get("f", []):
                code = sub.get("c")
                sub_path = f"{path}[{index}].{code}"
                if code in ("stdt", "endt"):
                    row[code] = {leaf.get("c"): leaf.get("v")
                                 for leaf in sub.get("f", []) if leaf.get("c") != "id"}
                    self.consumed[f"{sub_path}"] += 1
                    for leaf in sub.get("f", []):
                        self.consumed[f"{sub_path}.{leaf.get('c')}"] += 1
                else:
                    row[code] = sub.get("v")
                    self.consumed[sub_path] += 1
            out.append(row)
        return out

    def extract_db_ref(self, rec: dict[str, Any], path: str,
                       kind: str) -> dict[str, Any]:
        row: dict[str, Any] = {"kind": kind}
        for sub in rec.get("f", []):
            code = sub.get("c")
            sub_path = f"{path}.{code}"
            if code == "id":
                self.consumed[sub_path] += 1
                continue
            row[code] = sub.get("v")
            self.db_refs.append({
                "kind": f"{kind}_{code}",
                "source_path": sub_path,
                "fallback_value": sub.get("v"),
                "note": "history entry reference; no editor XML home - spec only",
            })
            self.consumed[sub_path] += 1
        return row

    # ---------- main entry ----------
    def convert(self) -> tuple[dict[str, Any], dict[str, Any]]:
        self.count_source()
        root_record, metadata = self.convert_root()
        self.walk_unknowns()

        comp_record = {"file_type": "comp", "fields": {}}
        for child in root_record["children"]:
            comp_record["fields"][child["id"]] = child

        emitted = self.fidelity["emitted"]
        stages_node = comp_record["fields"].get("stages", {})
        emitted["stages"] = len(stages_node.get("children", []))
        rounds_per_stage = []
        for st in stages_node.get("children", []):
            rounds_node = next((c for c in st.get("children", [])
                                if c.get("id") == "rounds"), None)
            rounds_per_stage.append(len(rounds_node.get("children", []))
                                    if rounds_node else 0)
        emitted["rounds_per_stage"] = rounds_per_stage
        rkli_node = comp_record["fields"].get("ranking_level_info", {})
        emitted["rkli_rows"] = len(rkli_node.get("children", []))
        stage0 = (stages_node.get("children") or [{}])[0]
        przm_node = next((c for c in stage0.get("children", [])
                          if c.get("id") == "prize_money"), {})
        emitted["stage0_prize_money_rows"] = len(przm_node.get("children", []))
        rank_node = next((c for c in stage0.get("children", [])
                          if c.get("id") == "ranking_levels"), {})
        emitted["stage0_rank_rows"] = len(rank_node.get("children", []))
        emitted["typical_prize_money_rows"] = len(
            comp_record["fields"].get("typical_prize_money", {}).get("children", []))
        emitted["history_entries"] = len(self.structured.get("history", []))

        spec: dict[str, Any] = {
            "mode": "skeleton",
            "meta": {
                "generated_by": "scripts/editor_preset_to_spec.py",
                "source_preset": self.preset.get("file"),
                "source_sha256": self.preset.get("sha256"),
                "source_member": Path(str(self.preset.get("file") or "")).name,
                "comps_txt": self.preset.get("comps_txt"),
                "preset_mode": self.preset.get("mode"),
                "id_mode": self.id_mode,
                "id_provider": "<spec dir>/<preset stem>.id_provider.py:provide",
                "consumer": "scripts/editor_gen.py (skeleton mode)",
                "preset_metadata": metadata,
            },
            "parameters": {
                "season_year": {
                    "value": self.season_year,
                    "source": "preset root field `styr` (Start Year)",
                    "used_by": ["comp record `year` field"],
                    "note": "date components inside records stay relative to "
                            "base_year 2000, matching editor XML convention",
                },
                "base_year": 2000,
                "branch": {
                    "value": (self.preset.get("comps_txt") or {}).get("branch"),
                    "override": self.branch,
                    "used_by": ["comp record `branch` field"],
                    "note": "editor rule-group family stamp; template keeps the "
                            "preset's own branch, pass --branch to reallocate",
                },
                "version": {
                    "value": 1000 if self.version is None else self.version,
                    "used_by": ["comp record `version` field"],
                    "note": "modal value in user-created comp records (999 also "
                            "observed); pass --version to override",
                },
            },
            "records": [comp_record],
            "structured": self.structured,
            "db_references": self.db_refs,
            "conversion_report": {
                "fidelity": self.fidelity,
                "inferred_or_partial_mappings": self.partial,
                "converter_notes": self.notes,
            },
        }
        passthrough: dict[str, Any] = {}
        for code, count in sorted(self.unknown.items(), key=lambda kv: -kv[1]):
            samples = self.unknown_samples.get(code, [])
            passthrough[code] = {"occurrences": count, "samples": samples[:PASS_CAP]}
        spec["passthrough"] = passthrough
        spec["conversion_report"]["unknown_occurrences"] = sum(self.unknown.values())
        spec["conversion_report"]["unknown_code_count"] = len(self.unknown)
        spec["conversion_report"]["provider_calls"] = len(self.provider_calls)
        return spec

    def provider_source(self, spec_name: str) -> str:
        table: dict[str, list[Any]] = {}
        for call in self.provider_calls:
            key = f"{call['kind']}|{call['parent_code']}|{call['node_code']}"
            table.setdefault(key, []).append(call["fallback_value"])
        lines = [
            '"""Generated by scripts/editor_preset_to_spec.py - faithful id provider.',
            "",
            "Contract (see reports/editor_gen/PRESET_CONVERSION.md):",
            "    provide(kind: str, context: dict) -> str | int",
            "",
            "`kind` is the generate_id kind requested by the spec; `context` carries",
            "editor_gen's traversal state (mode, parent_tag, parent_id, node_tag,",
            "node_id). This provider returns the preset's own recorded DB reference",
            "values keyed by (kind, parent field, node field) in document order, so",
            "no association id is invented. Swap this module for a real allocator",
            "(e.g. placeholder_id_provider.py) via editor_gen --id-provider.",
            '"""',
            "",
            f"SPEC = {spec_name!r}",
            "",
            "_TABLE = " + json.dumps(table, ensure_ascii=False, indent=4),
            "",
            "_cursor: dict = {}",
            "",
            "",
            "def provide(kind, context):",
            "    key = f\"{kind}|{context.get('parent_id') or ''}|"
            "{context.get('node_id') or ''}\"",
            "    values = _TABLE.get(key)",
            "    if not values:",
            "        raise ValueError(",
            "            f\"no recorded reference for {key!r}; regenerate the spec or \"",
            "            \"supply a provider that allocates new ids\")",
            "    index = _cursor.get(key, 0)",
            "    if index >= len(values):",
            "        raise ValueError(",
            "            f\"provider exhausted {len(values)} value(s) for {key!r}\")",
            "    _cursor[key] = index + 1",
            "    return values[index]",
            "",
        ]
        return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert a comps preset semantics JSON into an editor_gen skeleton spec."
    )
    parser.add_argument("preset", help="presets_semantics/<preset>.json path")
    parser.add_argument("--out", help="output spec JSON (default: preset_specs/<stem>.spec.json)")
    parser.add_argument("--schema", default=str(DEFAULT_SCHEMA))
    parser.add_argument("--season-year", type=int, default=None,
                        help="override the season year (default: preset styr)")
    parser.add_argument("--id-mode", choices=("faithful", "placeholder"), default="faithful",
                        help="provider contract recorded in the spec meta; values come "
                             "from the generated provider module either way")
    parser.add_argument("--branch", type=int, default=None,
                        help="override the comp branch stamp (default: preset comps.txt branch)")
    parser.add_argument("--version", type=int, default=None,
                        help="override the comp version field (default: 1000)")
    args = parser.parse_args()

    preset_path = Path(args.preset).expanduser().resolve()
    preset = json.loads(preset_path.read_text(encoding="utf-8"))
    schema = json.loads(Path(args.schema).read_text(encoding="utf-8"))

    out_path = (Path(args.out).expanduser().resolve() if args.out
                else DEFAULT_OUT_DIR / f"{preset_path.stem}.spec.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    converter = Converter(preset, schema, args.season_year, args.id_mode,
                          branch=args.branch, version=args.version)
    spec = converter.convert()
    out_path.write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")

    provider_path = out_path.parent / f"{preset_path.stem}.id_provider.py"
    provider_path.write_text(converter.provider_source(out_path.name), encoding="utf-8")

    report = spec["conversion_report"]
    fidelity = report["fidelity"]
    print(f"spec    : {out_path}")
    print(f"provider: {provider_path}")
    print(f"stages  : {fidelity['source']['stages']}  "
          f"rounds/stage {fidelity['source']['rounds_per_stage']}  "
          f"rkli rows {fidelity['source']['rkli_rows']}")
    print(f"unknown : {report['unknown_occurrences']} occurrence(s) across "
          f"{report['unknown_code_count']} code(s); provider calls "
          f"{report['provider_calls']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
