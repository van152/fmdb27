#!/usr/bin/env python3
"""Read-only triage for FM27 match-engine resources and game_plugin.dll strings.

Evidence intentionally stops at exact byte/string locations: it does not infer
runtime consumers from a string hit alone.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import mmap
import sys
import pefile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg

TASK = cfg.SCRATCH_DIR / "w8_deep_overnight" / "o7_match_engine_xg_rating"
OUT = TASK / "out"
RESOURCE_ROOT = cfg.ROOT / "tools" / "game_engine" / "data" / "tracks" / "t01_jsb_core" / "out" / "decoded_core" / "shared__data__simatch.fmf" / "simatch"

TOKENS = [b"normalised_distance_to_goal", b"fraction_of_goal_visible", b"normalised_height_of_ball",
          b"normalised_players_between_shot_and_goal", b"normalised_distance_to_closest_occluding_player",
          b"transformed_angle_from_player_facing_to_centre_of_goal", b"transformed_angle_from_shot_location_to_centre_of_goal",
          b"intercept", b"momentum_weightings_data", b"player_ratings_data", b"oop_attributes_scoring",
          b"oop_pitch_proximity_scores", b"fatigue", b"injury", b"match rating", b"expected_score_data"]


def resource_summary() -> dict:
    result = {}
    for p in sorted(RESOURCE_ROOT.glob("*.json")):
        obj = json.loads(p.read_text(encoding="utf-8"))
        data = obj.get("data", {})
        recs = data.get("values", [])
        # Gather keys without making assumptions about the JSB top-level layout.
        key_count: dict[str, int] = {}
        def visit(x):
            if isinstance(x, dict):
                for k, v in x.items():
                    key_count[k] = key_count.get(k, 0) + 1
                    visit(v)
            elif isinstance(x, list):
                for v in x: visit(v)
        visit(data)
        result[p.name] = {"sha256": obj["_meta"]["sha256"], "bytes": obj["_meta"]["byte_length"],
                          "semantic_node_count": obj["_meta"]["semantic_node_count"],
                          "top_level_value_count": len(recs), "key_occurrences": key_count}
    return result


def scan_strings(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(path)
    pe = pefile.PE(str(path), fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    sections = [(s.Name.rstrip(b"\0").decode("ascii", "replace"), s.PointerToRawData,
                 s.SizeOfRawData, s.VirtualAddress) for s in pe.sections]
    def file_to_rva(off):
        for name, raw, size, va in sections:
            if raw <= off < raw + size:
                return name, va + off - raw
        return None, None
    hits = {t.decode("ascii"): [] for t in TOKENS}
    with path.open("rb") as f:
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            digest = hashlib.sha256(mm).hexdigest()
            for token in TOKENS:
                start = 0
                while True:
                    off = mm.find(token, start)
                    if off < 0: break
                    section, rva = file_to_rva(off)
                    hits[token.decode("ascii")].append({"file_offset": off, "section": section,
                                                          "rva": rva, "va": image_base + rva if rva is not None else None})
                    start = off + 1
    return {"path": str(path), "size": path.stat().st_size, "sha256": digest, "image_base": image_base,
            "literal_hits": hits,
            "note": "RVA is mapped from PE section raw offsets. A literal hit alone does not establish function/xref attribution."}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    try:
        summary = resource_summary()
        dll = scan_strings(cfg.GAME_PLUGIN_DLL)
        resource_links = {}
        for resource_name in summary:
            stem = resource_name.removesuffix(".jsb.json").encode("ascii")
            resource_links[resource_name] = [{"file_offset": h["file_offset"], "section": h["section"],
                                               "rva": h["rva"], "va": h["va"],
                                               "edge_type": "literal-name-hit; consumer-unproven"}
                                              for h in dll["literal_hits"].get(stem.decode("ascii"), [])]
        result = {"target": "FM27 v27.0.1 game_plugin.dll", "evidence_level": "L1 resource inventory; literal scan only",
                  "dll": dll, "resources": summary, "resource_literal_links": resource_links,
                  "limitations": ["No PDB/symbol source or established function boundaries were available in this pass.",
                                  "A matching literal is not proof of a loader or consumer; no RVA/function mapping is asserted.",
                                  "Resource-to-function mapping remains unresolved; calculated RVAs are data/string locations only."]}
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "o7_match_engine_probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"resources={len(summary)}; DLL={dll['size']} bytes; output={OUT / 'o7_match_engine_probe.json'}")
        if args.selftest and (len(summary) < 7 or dll["size"] <= 0): return 1
        return 0
    except Exception as e:
        print(f"fatal: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
