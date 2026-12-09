#!/usr/bin/env python3
"""editor.exe hidden test-rule scanner (validator v4 evidence collection).

Read-only: opens input/editor.exe bytes, never launches anything, writes JSON
evidence into the workspace only.

What it does
------------
1. Finds the VA of every curated rule seed string (assert-style messages whose
   wording encodes a concrete validation rule).
2. Scans the executable regions (.rdata code blob + .reloc code) for
   RIP-relative references (lea/mov disp32) to those string VAs.
3. Disassembles an alignment-corrected window around each reference and
   extracts: numeric compare constants (cmp/mov/test imm), 4-char-code
   immediates (schema field codes, stored byte-reversed per EXE_ENUMS.md),
   and sibling string references within the same window.
4. Scans .rdata for pointer tables (>=4 consecutive qwords) that point into
   the editor string band -> candidate error/message string tables.
5. Emits reports/editor_gen/validation_v4/exe_rule_evidence.json plus a
   markdown table (exe_rule_evidence.md) with one row per rule seed.

Usage: python -I scripts/editor_rule_scan.py
"""
from __future__ import annotations

import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

import capstone

try:
    import numpy as np
except ImportError:  # pragma: no cover - optional accelerator
    np = None

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "input" / "editor.exe"
SCHEMA = ROOT / "reports" / "editor_schema" / "master.json"
PROPERTY_MAP = ROOT / "reports" / "editor_gen" / "property_map.json"
OUT_DIR = ROOT / "reports" / "editor_gen" / "validation_v4"
BASE = 0x140000000

# ---------------------------------------------------------------- PE layout


class Image:
    def __init__(self, data: bytes):
        self.data = data
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        nsec = struct.unpack_from("<H", data, pe + 6)[0]
        opt = struct.unpack_from("<H", data, pe + 20)[0]
        secoff = pe + 24 + opt
        self.sections = []
        for i in range(nsec):
            name = data[secoff + i * 40:secoff + i * 40 + 8].rstrip(b"\0").decode()
            vs, va, rs, ra = struct.unpack_from("<IIII", data, secoff + i * 40 + 8)
            self.sections.append((name, va, vs, ra, rs))

    def off2va(self, off: int) -> int | None:
        for _name, va, _vs, ra, rs in self.sections:
            if ra <= off < ra + rs:
                return BASE + va + (off - ra)
        return None

    def va2off(self, va: int) -> int | None:
        rva = va - BASE
        if rva < 0:
            return None
        for _name, sva, vs, ra, rs in self.sections:
            if sva <= rva < sva + max(vs, rs):
                off = ra + (rva - sva)
                if off < len(self.data):
                    return off
        return None

    def code_ranges(self) -> list[tuple[int, int]]:
        """(file_start, file_end) of executable sections, biggest first."""
        out = []
        for name, va, vs, ra, rs in self.sections:
            if name in {".rdata", ".reloc"}:  # editor.exe keeps real code here
                out.append((ra, min(ra + rs, len(self.data))))
        return out


# ---------------------------------------------------------------- rule seeds
# Every entry is a rule the editor/game enforces at load or during its
# database tests; wording comes verbatim from editor.exe's string pool.
RULE_SEEDS: list[dict[str, str]] = [
    # --- stadium / stands (most relevant to the upcoming Ssds load test)
    {"id": "STAD-REQ-MAX-CAP", "text": "maximum_stadium_capacity",
     "rule": "League-requirement key: stadium total capacity must not exceed a configured maximum (editor league-requirements test compares actual capacity against this bound)."},
    {"id": "STAD-REQ-MIN-CAP", "text": "minimum_stadium_capacity",
     "rule": "League-requirement key: stadium total capacity must reach a configured minimum."},
    {"id": "STAD-REQ-MIN-BTEAM-CAP", "text": "minimum_b_team_stadium_capacity",
     "rule": "League-requirement key applied to B-team stadiums."},
    {"id": "STAD-REQ-MIN-SEAT-CAP", "text": "minimum_stadium_seating_capacity",
     "rule": "League-requirement key: seating capacity (seat=true stands) must reach a configured minimum."},
    {"id": "STAD-REQ-MIN-SEAT-PCT", "text": "minimum_stadium_seating_percentage_capacity",
     "rule": "League-requirement key: percentage of seated capacity must reach a configured minimum."},
    {"id": "STAD-REQ-MIN-USED-CAP", "text": "minimum_stadium_used_capacity",
     "rule": "League-requirement key: used capacity (iuse-enabled stands) must reach a configured minimum."},
    {"id": "STAD-REQ-RECOMM", "text": "stadium_requirements_are_recommendations",
     "rule": "Rule-group switch that downgrades stadium-requirement failures from errors to recommendations."},
    {"id": "STAD-HOST-POOL-CAP", "text": "host_stadium_pool_capacity_requirements",
     "rule": "Host stadium pool must satisfy capacity requirements when arranging finals."},
    {"id": "STAD-MIN-CAP-GE-SEAT", "text": "why is min stadium capacity less than min seating capacity? Ignoring.",
     "rule": "Import guard: minimum stadium capacity must be >= minimum seating capacity; otherwise the requirement is ignored."},
    {"id": "STAD-OLD-MISMATCH", "text": "<game text elided>",
     "rule": "Change application guard: the old stadium snapshot (olvl) must match the current database entry before an update is applied."},
    {"id": "STAD-ALT-TYPE", "text": "Invalid alternative stadium type",
     "rule": "Alternative stadium type must be a known enum value."},
    {"id": "STAD-RULE", "text": "invalid stadium rule",
     "rule": "Stadium rule object failed validation."},
    {"id": "STAD-NEED-MORE", "text": "need more stadiums",
     "rule": "Host/finals logic requires more stadiums than the pool provides."},
    # --- league / comp requirements
    {"id": "REQ-MAX-CA", "text": "max_current_ability", "rule": "League-requirement key: player current ability ceiling."},
    {"id": "REQ-MIN-CA", "text": "min_current_ability", "rule": "League-requirement key: player current ability floor."},
    {"id": "REQ-SQUAD-ELIG", "text": "squad_selection_eligibility", "rule": "League-requirement key: squad eligibility (homegrown/foreign) checks."},
    {"id": "LEAGUE-REQ-RUN", "text": "Testing league requirements...", "rule": "Editor database test that walks league requirements (stadium capacity etc.)."},
    {"id": "LEAGUE-REQ-CHECK", "text": "Check Stage Requirements", "rule": "Editor stage-requirements check entry point."},
    {"id": "LEAGUE-DISABLED", "text": "Rules disabled for [%nation#1]", "rule": "EDITOR warning: a league is disabled when team requirements are not met (message text taken from the editor warning pool)."},
    {"id": "LEAGUE-REQ-BACKUP", "text": "For divisions which change size, a backup number of teams should be set in the nation's required teams list",
     "rule": "Divisions that change size must declare a backup team count in the nation's required-teams list."},
    {"id": "REQ-STAGE-GAMES-RANGE", "text": "<game text elided>", "rule": "Database test: actual games from a stage must fit the declared min/max games range."},
    {"id": "REQ-TEAMS-RANKING", "text": "<game text elided>", "rule": "Database test: competition team count must equal the expected count derived from rankings."},
    {"id": "REQ-REALFIX-BEFORE", "text": "is more than 2 days before first scheduled date", "rule": "Database test: real-life fixture must not start more than 2 days before the first scheduled date."},
    {"id": "REQ-REALFIX-AFTER", "text": "is more than 2 days after last scheduled date", "rule": "Database test: real-life fixture must not start more than 2 days after the last scheduled date."},
    # --- comp/stage structure rules
    {"id": "STAGE-DUP-INDEX", "text": "<game text elided>", "rule": "Stage index must be unique within a competition unless conditions make stages mutually exclusive."},
    {"id": "STAGE-RANK-ORDER", "text": "<game text elided>",
     "rule": "lowest_ranking_level <= highest_ranking_level is enforced when ranking levels are set."},
    {"id": "STAGE-RANK-LOW-MISSING", "text": "<game text elided>",
     "rule": "A ranking level priority row must declare lowest_ranking_level."},
    {"id": "STAGE-RANK-HIGH-MISSING", "text": "<game text elided>",
     "rule": "A ranking level priority row must declare highest_ranking_level."},
    {"id": "STAGE-POS-ORDER", "text": "<game text elided>",
     "rule": "highest_position_possible <= lowest_position_possible ordering rule (position ranges are inverted; enforced when unpacked)."},
    {"id": "STAGE-MAXGAMES-SET", "text": "<game text elided>", "rule": "A stage used for fixtures must declare max games."},
    {"id": "STAGE-ACH-NO-STAGE", "text": "<game text elided>", "rule": "Stage achievement rows must reference a stage."},
    {"id": "SUBLEAG-POS-RANGE", "text": "<game text elided>",
     "rule": "Sub-league position window (lowest position) must not exceed the group's team count."},
    {"id": "SUBLEAG-TOPB-RANGE", "text": "<game text elided>",
     "rule": "'<game text elided>'s team count."},
    {"id": "STAGE-NAME-MISS", "text": "<game text elided>", "rule": "Stage rules must carry a stage name."},
    {"id": "STAGE-FOUND-DUP", "text": "<game text elided>", "rule": "Two stage entries that resolve to the same slot must use the same stage name."},
    {"id": "STAGE-VIRTUAL", "text": "stages should not be added virtually to parent comps, just children", "rule": "Stages may only be added virtually to child competitions, never to parent comps."},
    {"id": "STAGE-SPLIT-POS", "text": "If this is a split league, there must be a split position in this league stage!",
     "rule": "A split league stage must declare a split position."},
    {"id": "MAXSTAGES", "text": "<game text elided>", "rule": "Competition max stage count must be within the supported range."},
    {"id": "GROUP-TEAMS", "text": "<game text elided>", "rule": "Group stage team count must be a supported value."},
    {"id": "GROUP-ORDER", "text": "invalid group order", "rule": "Group ordering value must be valid."},
    {"id": "GROUP-NOUPPER", "text": "<game text elided>", "rule": "Promotion places require an upper division target."},
    {"id": "PROMO-PLAYOFF-MATCH", "text": "<game text elided>",
     "rule": "Upper division playoff expected promotion places must equal the lower division's declared promotion places."},
    {"id": "INACTIVE-PLAYOFF", "text": "playoff places in get_inactive_lower_division_teams doesn't match", "rule": "Inactive-lower-division playoff places must match the league stage's fate action."},
    {"id": "INACTIVE-PROMO", "text": "promoted places in get_inactive_lower_division_teams doesn't match", "rule": "Inactive-lower-division promoted places must match the league stage's fate action."},
    {"id": "INACTIVE-LOWER", "text": "lower division in get_inactive_lower_division_teams doesn't match", "rule": "Inactive-lower-division target must match the league stage's fate action."},
    # --- cup rules
    {"id": "CUP-AWAYGOALS-1LEG", "text": "cannot have away goals for 1 legged matches", "rule": "CUP_SETTINGS::validate_round: away-goals decider is illegal for single-leg rounds."},
    {"id": "CUP-DECIDER-1LEG", "text": "1st leg match should not have a decider", "rule": "CUP_SETTINGS::validate_round: the first leg of a two-leg tie must not carry a decider."},
    {"id": "CUP-BESTOF3", "text": "best of 3 games should have a decider", "rule": "CUP_SETTINGS::validate_round: best-of-3 rounds must declare a decider."},
    {"id": "CUP-2ND-LEG-DECIDER", "text": "2nd leg should have deciding match rule", "rule": "Second leg must declare the deciding-match rule."},
    {"id": "CUP-NO-XMAS", "text": "<game text elided>", "rule": "Cup round dates must not fall in the Xmas blackout window."},
    {"id": "CUP-ALLOC", "text": "<game text elided>", "rule": "Cup seeding failed: round team counts inconsistent with entry list."},
    # --- fixture / squad rules
    {"id": "FIX-PLAN-CONFLICT", "text": "<game text elided>", "rule": "fixture_plan_rules and custom_fixture_plan are mutually exclusive."},
    {"id": "FIX-CUSTOM-NORAND", "text": "<game text elided>", "rule": "A custom fixture plan requires the no-randomise league rule to be set."},
    {"id": "FIX-DATE-ORDER", "text": "invalid dates: start date is > end date", "rule": "Fixture date range must satisfy start <= end."},
    {"id": "FIX-DAY-OFFSET", "text": "invalid day offset", "rule": "Squad selection deadline / registration date-range day offsets must be in range."},
    {"id": "FIX-SUBLEAGUE-TABLE", "text": "<game text elided>", "rule": "League fixtures must reference at least one sub league table."},
    {"id": "SQUAD-11", "text": "Can't have over 11 players in this squad selection rule", "rule": "Squad selection rule numeric fields are capped at 11 players."},
    {"id": "SQUAD-HOMEGROWN", "text": "<game text elided>",
     "rule": "A homegrown-type squad rule requires the nation rule that updates that type."},
    {"id": "SQUAD-INVALID-TYPE", "text": "Invalid squad selection string - type ", "rule": "Squad selection rule type must be a known enum."},
    {"id": "SQUAD-NUM", "text": "Invalid squad number", "rule": "Squad number must be valid."},
    {"id": "RESERVE-SQUAD", "text": "<game text elided>", "rule": "Reserve competitions must not reuse the domestic division squad selection value."},
    # --- editor data / db_changes plumbing
    {"id": "EDT-NO-DBCHANGES-WHILE-XML", "text": "<game text elided>",
     "rule": "The editor forbids editing database records while an XML rule file is being edited (mutual exclusion of edit modes)."},
    {"id": "EDT-NO-RULES-WHILE-XML", "text": "<game text elided>", "rule": "Mirror guard of EDT-NO-DBCHANGES-WHILE-XML."},
    {"id": "EDT-SYMBOL", "text": "found unregistered symbol '[%string#1]' in format files - need to rebuild editor exe",
     "rule": "Editor schema guard: every symbol used by format files must be registered in the exe."},
    {"id": "EDT-DBC-ENCRYPTED", "text": "Attempting to load a non-encrypted DBC from a folder where only encrypted DBC's should be present: ",
     "rule": "Editor load guard: only encrypted DBCs are accepted from the encrypted folder."},
    {"id": "EDT-SAVE-FIRST", "text": "<game text elided>", "rule": "Database tests refuse to run with unsaved editor files."},
    {"id": "EDT-NOTEST-NOLEAGUES", "text": "ERROR: no leagues specified for test", "rule": "Database test requires at least one league selection."},
    {"id": "EDT-TEST-NODB", "text": "<game text elided>", "rule": "Database tests require a loaded database."},
    {"id": "EDT-ARRAY-OOB", "text": "Array out of bounds", "rule": "Generic bounds guard on editor containers."},
    {"id": "EDT-UNLICENSED-PICS", "text": "<game text elided>", "rule": "Database test counts people with pictures from unlicensed leagues (licensing guard)."},
    {"id": "EDT-NO-DB", "text": "ERROR: no database available", "rule": "Tests cannot run without a database."},
]

STRING_BAND = (0x1418D0000, 0x141960000)  # editor string pool VA range
MIN_TABLE_RUN = 4  # consecutive qword pointers forming a string table

# ---------------------------------------------------------------- helpers


def printable_4cc(value: int) -> str | None:
    if not (0 <= value < 2 ** 32):
        return None
    raw = value.to_bytes(4, "big")
    if all(0x20 <= b <= 0x7E for b in raw):
        return raw.decode("ascii")
    return None


def load_schema_codes() -> set[str]:
    data = json.loads(SCHEMA.read_text(encoding="utf-8"))
    codes = set(data.get("field_codes", {}))
    for group in ("entities", "rule_groups", "database_ui"):
        for records in data.get(group, {}).values():
            for record in records:
                for field in record.get("fields", []):
                    code = field.get("field")
                    if code:
                        codes.add(str(code))
    return codes


def find_string_vas(image: Image, text: str) -> list[dict]:
    """All occurrences of `text`, extended back to the enclosing string start.

    Assert strings are usually one long message ('MODULE::func - rule text');
    the code lea targets the message start, not the seed substring, so every
    hit is widened to the enclosing NUL-terminated string and de-duplicated
    by that start VA.
    """
    needle = text.encode("ascii")
    seen: dict[int, dict] = {}
    start = 0
    while True:
        off = image.data.find(needle, start)
        if off < 0:
            break
        start = off + 1
        va = image.off2va(off)
        if va is None:
            continue
        str_lo = off
        while str_lo > 0 and image.data[str_lo - 1] != 0 and off - str_lo < 400:
            str_lo -= 1
        end = image.data.find(b"\0", off, off + 400)
        if end < 0:
            continue
        full = image.data[str_lo:end]
        try:
            full_text = full.decode("ascii")
        except UnicodeDecodeError:
            continue
        start_va = image.off2va(str_lo)
        if start_va is None:
            continue
        entry = seen.setdefault(start_va, {
            "start_va": start_va,
            "full_string": full_text,
            "in_pool": STRING_BAND[0] <= start_va < STRING_BAND[1],
        })
        entry.setdefault("seed_hits", 0)
        entry["seed_hits"] += 1
    return list(seen.values())


def scan_refs(image: Image, targets: set[int]) -> dict[int, list[dict]]:
    """Find disp32 RIP-relative references to target VAs in code regions."""
    hits: dict[int, list[dict]] = {}
    tv = sorted(targets)
    if np is None or not tv:
        return hits
    tv_arr = np.array(tv, dtype=np.int64)
    for region_start, region_end in image.code_ranges():
        region_va = image.off2va(region_start)
        if region_va is None:
            continue
        chunk = 8 * 1024 * 1024
        for start in range(region_start, region_end, chunk):
            end = min(start + chunk, region_end)
            for align in range(4):
                count = (end - start - align) // 4
                if count <= 0:
                    continue
                vals = np.frombuffer(image.data, dtype="<i4", count=count,
                                     offset=start + align)
                pos = np.arange(count, dtype=np.int64) * 4 + start + align
                next_va = pos + 4 + (BASE + 0x1000 - 0x600)
                resolved = vals.astype(np.int64) + next_va
                mask = np.zeros(count, dtype=bool)
                for trail in range(0, 9):
                    mask |= np.isin(resolved + trail, tv_arr)
                idx = np.flatnonzero(mask)
                for i in idx:
                    disp_off = int(pos[i])
                    disp_va = image.off2va(disp_off)
                    if disp_va is None:
                        continue
                    resolved_va = int(resolved[i])
                    for trail in range(0, 9):
                        if resolved_va + trail in targets:
                            hits.setdefault(resolved_va + trail, []).append({
                                "disp_va": disp_va,
                                "region": ".rdata" if region_start < 0x1000000 else ".reloc",
                            })
                            break
                del vals, pos, resolved, mask
        print(f"  scanned region {region_start:#x}-{region_end:#x}", file=sys.stderr)
    return hits


class Disassembler:
    def __init__(self):
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True

    def window(self, image: Image, center: int, back: int = 0x180, fwd: int = 0xC0):
        """Alignment-corrected disassembly: pick the start offset whose decode
        produces an instruction covering `center`."""
        off = image.va2off(center)
        if off is None:
            return []
        best = None
        for try_back in range(0, 0x30):
            start_off = off - back + try_back
            if start_off < 0:
                continue
            start_va = center - back + try_back
            insns = list(self.md.disasm(image.data[start_off:off + fwd], start_va))
            cover = [i for i in insns if i.address <= center < i.address + i.size]
            if not cover:
                continue
            op = None
            for operand in cover[0].operands:
                if operand.type == capstone.x86_const.X86_OP_MEM and \
                        operand.mem.base == capstone.x86_const.X86_REG_RIP:
                    op = cover[0].address + cover[0].size + operand.mem.disp
            if op == center:
                best = insns
                break
            if best is None:
                best = insns
        if best is None:
            best = list(self.md.disasm(image.data[max(0, off - 4):off + fwd],
                                       center - 4))
        return best


def describe_window(insns, center: int, image: Image, schema_codes: set[str]) -> dict:
    before, after = [], []
    for insn in insns:
        text = f"{insn.mnemonic} {insn.op_str}"
        row = {"va": f"{insn.address:#x}", "insn": text}
        row["is_cmp"] = insn.mnemonic in {"cmp", "test", "sub", "add"}
        for operand in insn.operands:
            if operand.type == capstone.x86_const.X86_OP_IMM:
                imm = operand.imm & 0xFFFFFFFF
                row.setdefault("imm", []).append(hex(imm))
                cc = printable_4cc(imm)
                rev = printable_4cc(struct.unpack("<I", imm.to_bytes(4, "little"))[0])
                if cc and cc in schema_codes:
                    row.setdefault("fourcc", []).append(cc)
                if rev and rev in schema_codes and rev != cc:
                    row.setdefault("fourcc_rev", []).append(rev)
            if operand.type == capstone.x86_const.X86_OP_MEM and \
                    operand.mem.base == capstone.x86_const.X86_REG_RIP:
                target = insn.address + insn.size + operand.mem.disp
                row.setdefault("rip", []).append(f"{target:#x}")
        (before if insn.address < center else after).append(row)
    return {"before": before[-14:], "after": after[:14]}


PROLOGUE_PATTERNS = [
    b"\x40\x53",                # push rbx
    b"\x40\x55",                # push rbp
    b"\x40\x56",                # push rsi
    b"\x40\x57",                # push rdi
    b"\x48\x89\x5c\x24",        # mov [rsp+..], rbx
    b"\x48\x89\x4c\x24",        # mov [rsp+..], rcx
    b"\x48\x83\xec",            # sub rsp, imm8
    b"\x48\x81\xec",            # sub rsp, imm32
    b"\x55",                    # push rbp
    b"\x53",                    # push rbx
    b"\x4c\x89\x44\x24",        # mov [rsp+..], r8
]


def find_function_start(image: Image, ref_va: int, max_back: int = 0x8000) -> int:
    """Heuristic MSVC-x64 function start: last padding run (int3/nops) before
    the reference, else the newest prologue-looking instruction start."""
    off = image.va2off(ref_va)
    if off is None:
        return ref_va
    lo = max(0, off - max_back)
    # walk back over padding: find last index of a >=3-byte int3/nop run
    best = None
    pos = off
    run_start = None
    while pos >= lo:
        b = image.data[pos]
        if b == 0xCC:
            run_start = pos
            pos -= 1
            continue
        if b == 0x90 and run_start is None:
            pos -= 1
            continue
        if run_start is not None and off - run_start >= 2:
            best = run_start + 1
        run_start = None
        break
    if best is not None:
        va = image.off2va(best)
        if va is not None:
            return va
    # fall back: scan for prologue byte patterns, take the closest
    window = image.data[lo:off]
    best_pos = None
    for pattern in PROLOGUE_PATTERNS:
        idx = window.rfind(pattern)
        if idx >= 0 and (best_pos is None or lo + idx > best_pos):
            best_pos = lo + idx
    if best_pos is not None:
        va = image.off2va(best_pos)
        if va is not None:
            return va
    fallback = max(lo, off - 0x200)
    va = image.off2va(fallback)
    return va if va is not None else ref_va


def function_features(image: Image, start_va: int, ref_va: int,
                      schema_codes: set[str], md: capstone.Cs,
                      max_bytes: int = 0x6000) -> dict:
    """Disassemble from a presumed function start; collect rule-relevant
    features: referenced strings, compare constants, field-code immediates."""
    off = image.va2off(start_va)
    if off is None:
        return {}
    ref_off = image.va2off(ref_va)
    limit = min(len(image.data), off + max_bytes)
    strings: dict[str, dict] = {}
    consts: Counter = Counter()
    fourccs: set[str] = set()
    tail = 0
    ended = None
    for insn in md.disasm(image.data[off:limit], start_va):
        tail = insn.address
        if insn.mnemonic in {"cmp", "test"}:
            for operand in insn.operands:
                if operand.type == capstone.x86_const.X86_OP_IMM:
                    imm = operand.imm & 0xFFFFFFFF
                    if imm > 1:
                        consts[hex(imm)] += 1
                    cc = printable_4cc(imm)
                    rev = printable_4cc(struct.unpack("<I", imm.to_bytes(4, "little"))[0])
                    for code in (cc, rev):
                        if code and code in schema_codes:
                            fourccs.add(code)
        for operand in insn.operands:
            if operand.type == capstone.x86_const.X86_OP_MEM and \
                    operand.mem.base == capstone.x86_const.X86_REG_RIP:
                target = insn.address + insn.size + operand.mem.disp
                if STRING_BAND[0] <= target < STRING_BAND[1]:
                    text_off = image.va2off(target)
                    if text_off is not None:
                        end = image.data.find(b"\0", text_off, text_off + 260)
                        if end > text_off:
                            try:
                                text = image.data[text_off:end].decode("ascii")
                            except UnicodeDecodeError:
                                text = ""
                            if text:
                                strings.setdefault(text, {
                                    "string_va": f"{target:#x}",
                                    "ref_va": f"{insn.address:#x}",
                                })
        if insn.mnemonic == "int3" and insn.address > ref_va:
            ended = "int3"
            break
        if insn.mnemonic in {"jmp", "ret"}:
            ended = insn.mnemonic
    return {
        "function_start": f"{start_va:#x}",
        "disassembled_to": f"{tail:#x}",
        "stop_reason": ended,
        "referenced_strings": strings,
        "compare_constants": dict(consts.most_common(24)),
        "field_code_immediates": sorted(fourccs),
    }


def scan_pointer_tables(image: Image, min_run: int = 4) -> list[dict]:
    """Runs of consecutive qwords in .rdata pointing into the string band."""
    lo, hi = STRING_BAND
    rdata = next(s for s in image.sections if s[0] == ".rdata")
    _name, va, vs, ra, rs = rdata
    tables = []
    run = []
    base_off = ra
    size = min(rs, len(image.data) - ra)
    step = 8
    for off in range(base_off, base_off + size - step + 1, step):
        value = struct.unpack_from("<Q", image.data, off)[0]
        if lo <= value < hi:
            run.append((off, value))
        else:
            if len(run) >= min_run:
                tables.append(run)
            run = []
    if len(run) >= min_run:
        tables.append(run)
    return tables


def strings_in_range(image: Image, start_va: int, end_va: int) -> list[tuple[int, str]]:
    off = image.va2off(start_va)
    end_off = image.va2off(end_va)
    if off is None or end_off is None:
        return []
    out = []
    for m in re.finditer(rb"[\x20-\x7e]{5,}", image.data[off:end_off]):
        out.append((start_va + m.start(), m.group().decode("ascii")))
    return out


def main() -> int:
    image = Image(EXE.read_bytes())
    print(f"loaded {EXE} ({len(image.data)} bytes)", file=sys.stderr)
    schema_codes = load_schema_codes()
    print(f"schema field codes: {len(schema_codes)}", file=sys.stderr)

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    dis = Disassembler()

    # locate each seed string (widened to the enclosing full message)
    seeds_resolved = []
    for seed in RULE_SEEDS:
        occurrences = find_string_vas(image, seed["text"])
        pool = [occ for occ in occurrences if occ["in_pool"]]
        seeds_resolved.append((seed, occurrences, pool or occurrences))

    all_targets = {occ["start_va"] for _s, _occs, pool in seeds_resolved
                   for occ in pool}
    print(f"resolving refs for {len(all_targets)} seed-string VAs", file=sys.stderr)
    refs = scan_refs(image, all_targets)
    print(f"refs found for {len(refs)} string VAs", file=sys.stderr)

    evidence = []
    for seed, occurrences, pool in seeds_resolved:
        entry = {
            "id": seed["id"],
            "rule": seed["rule"],
            "string": seed["text"],
            "string_occurrences": [
                {"start_va": f"{occ['start_va']:#x}",
                 "full_string": occ["full_string"][:240]}
                for occ in occurrences],
            "code_refs": [],
        }
        seen_sites = set()
        for occ in pool:
            for ref in refs.get(occ["start_va"], []):
                site = ref["disp_va"]
                if site in seen_sites:
                    continue
                seen_sites.add(site)
                insns = dis.window(image, site)
                window = describe_window(insns, site, image, schema_codes)
                func_start = find_function_start(image, site)
                features = function_features(image, func_start, site,
                                             schema_codes, md)
                entry["code_refs"].append({
                    "ref_va": f"{site:#x}",
                    "region": ref["region"],
                    "window": window,
                    "function": features,
                })
        evidence.append(entry)
        print(f"{seed['id']}: strings={len(occurrences)} "
              f"refs={len(entry['code_refs'])}", file=sys.stderr)

    # pointer tables into the string band
    tables_raw = scan_pointer_tables(image)
    tables = []
    for run in tables_raw:
        start_va = image.off2va(run[0][0])
        end_va = image.off2va(run[-1][0] + 8)
        entries = []
        for off, value in run:
            text_off = image.va2off(value)
            if text_off is None:
                continue
            end = image.data.find(b"\0", text_off, text_off + 220)
            if end < 0:
                continue
            raw = image.data[text_off:end]
            try:
                text = raw.decode("ascii")
            except UnicodeDecodeError:
                continue
            entries.append({"ptr_va": f"{image.off2va(off):#x}",
                            "target": f"{value:#x}", "string": text})
        if len(entries) >= MIN_TABLE_RUN:
            tables.append({
                "table_va": f"{start_va:#x}", "end_va": f"{end_va:#x}",
                "entries": entries,
            })
    print(f"pointer tables >= {MIN_TABLE_RUN} entries: {len(tables)}", file=sys.stderr)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    result = {
        "tool": "editor_rule_scan.py",
        "exe": str(EXE),
        "method": "curated assert-string seeds -> RIP-relative code refs -> "
                  "alignment-corrected disassembly windows; constants and "
                  "4-char-code immediates captured per window",
        "schema_code_count": len(schema_codes),
        "rules": evidence,
        "pointer_tables": tables,
    }
    out_json = OUT_DIR / "exe_rule_evidence.json"
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(f"wrote {out_json}", file=sys.stderr)

    # markdown digest
    lines = ["# editor.exe rule-seed evidence digest", "",
             "| rule id | code refs | function(s) | compare consts (function) | field 4cc in function | sibling strings |",
             "|---|---|---|---|---|---|"]
    for entry in evidence:
        funcs = []
        consts = Counter()
        fourccs = set()
        sibling = set()
        for ref in entry["code_refs"]:
            feat = ref.get("function") or {}
            if feat.get("function_start") and feat["function_start"] not in funcs:
                funcs.append(feat["function_start"])
            for k, v in (feat.get("compare_constants") or {}).items():
                consts[k] += v
            fourccs.update(feat.get("field_code_immediates") or [])
            sibling.update((feat.get("referenced_strings") or {}).keys())
        lines.append("| {} | {} | {} | {} | {} | {} |".format(
            entry["id"], len(entry["code_refs"]),
            ", ".join(funcs) or "-",
            ", ".join(f"{k}x{v}" for k, v in consts.most_common(8)) or "-",
            ", ".join(sorted(fourccs)) or "-",
            " / ".join(sorted(s[:48] for s in sibling)[:4]) or "-"))
    out_md = OUT_DIR / "exe_rule_evidence.md"
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out_md}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
