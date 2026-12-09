#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T24B-3 - build real 2/3-layer call chains into the native plugin exports.

Reverse-call scan: every `E8 rel32` in GameAssembly.dll's executable sections is
decoded and its target compared against a watch set of interesting RVAs.  This
gives true callers (not guesses) for the training reference types, and walks up
to the managed->native bridge `FM_GamePlugin_IGamePlugin_SendEvent`, whose target
is the named native export `game_plugin__fm__gameplugin__i_game_plugin_send_event`.

Offline, read-only.

  python scripts/t24b_chain.py --selftest
  python scripts/t24b_chain.py --run
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from bisect import bisect_left
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(HERE))

GAME = Path(os.environ.get("FM27_GAME", r"<game-root>/Football Manager 27 v27.0.1"))
IL2 = GAME / "fm_Data" / "il2cpp_data"
USYM = IL2 / "il2cpp.usym"
MDAT = IL2 / "Metadata" / "global-metadata.dat"
ASM = GAME / "GameAssembly.dll"
OUT = ROOT / "tracks" / "t24b_usym_symbols" / "out"

NO = 0xFFFFFFFF


def rvas_of_interest():
    """method_index -> (label, [entry rvas]) for chain endpoints."""
    return [
        (10374, "FM.UI.PlayerTrainingReference.GetProperties"),
        (10375, "FM.UI.PlayerTrainingReference.GetPropertiesInternal"),
        (14039, "FM.UI.TeamTrainingReference.GetProperties"),
        (14040, "FM.UI.TeamTrainingReference.GetPropertiesInternal"),
        (14344, "FM.UI.TrainingProgressReportReference.GetProperties"),
        (14345, "FM.UI.TrainingProgressReportReference.GetPropertiesInternal"),
        (14348, "FM.UI.TrainingProgressReportReference.GetContexts"),
        (117307, "FM.GamePlugin.GameInteropSubsystem.SendEvent"),
        (117308, "FM.GamePlugin.GameInteropSubsystem.SendSicoreEvent"),
        (117651, "FM_GamePlugin_IGamePlugin_SendEvent (bridge)"),
    ]


def build_watch():
    """Map target RVA -> label for the reverse scan."""
    sys.path.insert(0, str(HERE))
    from t24b_bridge import Ctx

    ctx = Ctx()
    watch = {}
    meta = {}
    for mi, label in rvas_of_interest():
        ents = ctx.entries_for_method(mi)
        meta[label] = {"method_index": mi, "entries": [f"0x{e:X}" for e in ents]}
        for e in ents:
            watch[e] = label
    return ctx, watch, meta


def reverse_scan(ctx, watch):
    """Scan executable sections for E8 rel32 calls whose target is in `watch`."""
    pe = ctx.pe
    d = pe.data
    watch_set = set(watch)
    hits = []
    for sec in pe.sections:
        sc = int(str(sec["characteristics"]), 16)
        if not (sc & 0x20000000):  # not executable
            continue
        va, pr, rs = int(sec["virtual_address"]), int(sec["raw_offset"]), int(sec["raw_size"])
        blob = d[pr : pr + rs]
        pos = blob.find(b"\xe8")
        while pos != -1:
            if pos + 5 <= len(blob):
                rel = int.from_bytes(blob[pos + 1 : pos + 5], "little", signed=True)
                tgt = va + pos + 5 + rel
                if tgt in watch_set:
                    hits.append({"from_rva": va + pos, "to_rva": tgt, "label": watch[tgt]})
            pos = blob.find(b"\xe8", pos + 1)
    return hits


def resolve_callers(ctx, hits):
    """Turn raw hits into caller info (symbol + method index)."""
    out = []
    for h in hits:
        a = ctx.a
        i = bisect_left(a, h["from_rva"])
        info = {"from_rva": f"0x{h['from_rva']:X}", "to_rva": f"0x{h['to_rva']:X}",
                "to_label": h["label"], "caller_symbol": "", "caller_type": "",
                "caller_source": "", "caller_line": -1, "caller_method_index": -1}
        if i > 0:
            i -= 1
            mi = ctx.u.method_indices[i]
            if 0 <= mi < len(ctx.names):
                info["caller_symbol"] = ctx.names[mi]
                info["caller_method_index"] = mi
                info["caller_type"] = ctx.tn.get(ctx.own.get(mi, -1), "")
                fi = ctx.u.file_offsets[i]
                if fi != NO:
                    info["caller_source"] = ctx.u.string(fi)
                if ctx.u.lines[i] != NO:
                    info["caller_line"] = ctx.u.lines[i]
        out.append(info)
    return out


NATIVE_EXPORTS = {
    117651: ("game_plugin__fm__gameplugin__i_game_plugin_send_event",
             "<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll"),
    117653: ("game_plugin__fm__gameplugin__i_game_plugin_send_sicore_event", None),
    117657: ("game_plugin__fm__gameplugin__i_game_plugin_perform_channel_actions", None),
    117659: ("game_plugin__fm__gameplugin__i_game_plugin_update_channel_data", None),
    117645: ("game_plugin__fm__gameplugin__i_game_plugin_initialise", None),
}


def run():
    ctx, watch, meta = build_watch()
    print(f"watch targets: {len(watch)}")
    hits = reverse_scan(ctx, watch)
    print(f"raw call sites: {len(hits)}")
    callers = resolve_callers(ctx, hits)

    chains = []
    for label, m in meta.items():
        cs = [c for c in callers if c["to_label"] == label]
        # dedupe by (caller_type, caller_symbol)
        seen, uniq = set(), []
        for c in cs:
            k = (c["caller_type"], c["caller_symbol"], c["caller_source"])
            if k in seen:
                continue
            seen.add(k)
            uniq.append(c)
        chains.append({"target": label, "target_info": m,
                       "caller_count": len(cs), "callers": uniq[:25]})

    doc = {
        "method": (
            "reverse call scan: all executable-section bytes scanned for 0xE8 rel32; "
            "target computed as va+pos+5+rel and matched against method entry RVAs from "
            "il2cpp.usym; each caller resolved to its nearest preceding usym record "
            "(symbol / declaring type / source / line)."
        ),
        "native_bridge": {
            "managed_entry": "FM_GamePlugin_IGamePlugin_SendEvent @0x34D06C",
            "resolution": (
                "first call invokes il2cpp_resolve_icall (0x1DEB50) with the UTF-16 name "
                "'game_plugin__fm__gameplugin__i_game_plugin_send_event' (string @RVA 0x23E1210); "
                "the returned function pointer is cached in BSS 0x35666F8 and invoked by "
                "'call rax' at 0x34D105 with the record payload pointer."
            ),
            "exports": {str(k): v[0] for k, v in NATIVE_EXPORTS.items()},
        },
        "chains": chains,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "call_chains.json"
    p.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(f"wrote {p} ({p.stat().st_size} bytes)")
    for ch in chains:
        print(f"  {ch['target']}: {ch['caller_count']} call sites, {len(ch['callers'])} kinds")
    return doc


def cmd_selftest(args):
    ctx, watch, meta = build_watch()
    print(f"  [ok] watch {len(watch)} rvas, {len(meta)} labels")
    hits = reverse_scan(ctx, watch)
    print(f"  [ok] reverse scan found {len(hits)} call sites")
    if not hits:
        print("rc=1")
        return 1
    callers = resolve_callers(ctx, hits)
    named = sum(1 for c in callers if c["caller_symbol"])
    print(f"  [ok] resolved {named}/{len(callers)} callers to symbols")
    print("rc=0")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return cmd_selftest(a)
    if a.run:
        run()
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
