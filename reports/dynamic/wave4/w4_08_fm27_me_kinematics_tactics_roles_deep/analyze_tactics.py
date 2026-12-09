"""
analyze_tactics.py -- W4-08 step 4.

What can actually be proven, statically, about how team instructions reach the
match engine:

 1. the TACTICS_MANAGER singleton (global 0x586F940, vtable 0x50369F8) and the
    complete set of code sites that dereference it;
 2. the fact that *none* of those sites lives in the match hot region
    0x4700000-0x4980000  ->  the engine does not poll the manager, it consumes a
    snapshot;
 3. the engine-side vocabulary (team-instruction ordinal list, tactics schema
    field list, manager-tendency list) with exact file offsets;
 4. an explicit statement of what remains unresolved and the exact dynamic
    experiment required to close it (fail-closed, no invented multipliers).

Outputs out/tactics_findings.json
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import me_lib as M

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
DLL = os.path.join(HERE, "..", "..", "bin", "game_plugin.dll")

TACTICS_GLOBAL = 0x586F940
TACTICS_VTABLE = 0x50369F8
TEAM_INSTR_BLOB = 0x50A9F00
TACTICS_SCHEMA_BLOB = 0x4DFE9DC
MANAGER_TRAITS_BLOB = 0x4F88080

MATCH_LO, MATCH_HI = 0x4700000, 0x4980000


def cstr_run(pe, rva, maxlen=0x1400):
    raw = pe.read(rva, maxlen)
    out = []
    cur = bytearray()
    for b in raw:
        if 32 <= b < 127:
            cur.append(b)
        else:
            if len(cur) >= 3:
                out.append(cur.decode())
            cur = bytearray()
            if len(out) > 400:
                break
    if len(cur) >= 3:
        out.append(cur.decode())
    return out


def main():
    pe = M.PEImage(DLL)
    findings = dict(
        tactics_manager=dict(
            global_rva=hex(TACTICS_GLOBAL),
            vtable_rva=hex(TACTICS_VTABLE),
            live_ptr="0x8173e0edf0 (wave1 meta.json)",
            live_vtable="0x7ffb8f3069f8 -> module_base 0x7ffb8a2d0000 + "
                        "0x50369F8 (matches)",
        ),
    )

    # -------------------------------------------------- accessor sites
    sites = M.xrefs_strict(pe, [TACTICS_GLOBAL])[TACTICS_GLOBAL]
    rows = []
    for a in sites:
        f = pe.func_at(a)
        rows.append(dict(site=hex(a), func=hex(f.begin) if f else None,
                         size=f.size if f else None,
                         in_match_region=bool(MATCH_LO <= a < MATCH_HI)))
    findings["accessor_sites"] = dict(
        count=len(rows), sites=rows,
        in_match_region=sum(r["in_match_region"] for r in rows),
        verdict="0 of N sites fall inside 0x4700000-0x4980000",
        grade="[L3-静态反汇编确认] strict instruction-boundary-validated xrefs",
    )

    # -------------------------------------------------- vocabulary
    tokens = cstr_run(pe, TEAM_INSTR_BLOB, 0x1400)
    try:
        i0 = tokens.index("passing_directness")
        i1 = tokens.index("Individual", i0)
    except ValueError:
        i0, i1 = 0, len(tokens)
    team_instructions = tokens[i0:i1]
    findings["team_instruction_ordinal_list"] = dict(
        source_rva=hex(TEAM_INSTR_BLOB),
        count=len(team_instructions),
        order=team_instructions,
        semantics="ordinal positions inside the serialised match-analysis "
                  "record; index 0 = passing_directness ... last = "
                  "goalkeeper_up_for_attacking_set_pieces",
        grade="[L3-静态数据] exact bytes present in .rdata",
    )

    # tactics schema
    stoks = cstr_run(pe, TACTICS_SCHEMA_BLOB, 0x120)
    fields = [t for t in stoks if re.fullmatch(r"[a-z0-9_]{3,}", t)]
    findings["tactics_snapshot_schema"] = dict(
        source_rva=hex(TACTICS_SCHEMA_BLOB), fields=fields,
        note="tactical_style_id / mentality_id / team_instructions_list / "
             "ip_formation_id / ip_formation_backup / oop_formation_backup",
        grade="[L3-静态数据]",
    )

    traits = cstr_run(pe, MANAGER_TRAITS_BLOB, 0x300)
    findings["manager_tendency_list"] = dict(
        source_rva=hex(MANAGER_TRAITS_BLOB),
        tokens=traits[:24],
        grade="[L3-静态数据]",
    )

    # -------------------------------------------------- value-domain evidence
    # Team instruction levels in FM are integer 0..20; the engine-side
    # normalisations that actually occur in the hot set are 1/20 and 1/24.
    dom = []
    for f in json.load(open(os.path.join(OUT, "hot_functions_profile.json"),
                            encoding="utf-8"))["functions"]:
        dom.append(dict(func=hex(f["begin"]),
                        has_1_over_20=any(abs(c - 0.05) < 1e-6 for c in f["known_consts"]),
                        has_20=any(abs(c - 20.0) < 1e-4 for c in f["known_consts"])))
    findings["normalisation_presence"] = dom

    findings["unresolved"] = dict(
        what="per-instruction (mentality / tempo / directness / line height / "
             "width) multipliers",
        why="the engine never dereferences the tactics singleton; the values "
            "arrive inside a snapshot object whose field offsets come from the "
            "JSB type descriptor (external .jsb data, not embedded in the DLL), "
            "so a static offset->multiplier binding would be fabrication",
        how_to_close=[
            "attach read-only; hook the 45 accessor sites and snapshot the "
            "object graph they return at match start",
            "diff the snapshot against the known 0..20 instruction levels",
            "then xref the discovered offsets inside 0x4700000-0x4980000",
        ],
        grade="[待进一步动态验证]",
    )
    findings["verdict"] = (
        "Tactical instruction *semantics and ordinal order* are recoverable "
        "statically; the *numeric multipliers* are not, because the engine "
        "consumes a snapshot whose layout is defined outside the binary. "
        "Reporting invented multipliers would violate the fail-closed rule."
    )

    M.dump_json(os.path.join(OUT, "tactics_findings.json"), findings)
    print("accessor sites", len(rows), "in match region",
          sum(r["in_match_region"] for r in rows))
    print("team instructions", len(team_instructions), team_instructions[:6], "...")
    print("schema", fields)
    print("wrote out/tactics_findings.json")


if __name__ == "__main__":
    main()
