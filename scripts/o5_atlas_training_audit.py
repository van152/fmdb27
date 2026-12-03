#!/usr/bin/env python3
"""Read-only O4 SQLite graph audit for O5 training-growth leads."""
from __future__ import annotations
import argparse, json, sqlite3, sys
from collections import defaultdict, deque
from pathlib import Path

import fm27_config as cfg

OUT = cfg.SCRATCH_DIR / "w8_deep_overnight" / "o5_training_growth_algo" / "out"
ATLAS = cfg.SCRATCH_DIR / "w8_deep_overnight" / "o4_plugin_v2701_rva_atlas" / "out" / "v2701_plugin_atlas.sqlite"
SEEDS = [0x01405D10, 0x01AA5D30, 0x01AA4540, 0x01AABB10, 0x023B6400, 0x038D2F70, 0x01407A80, 0x01702100]
WINDOW = (0x016D0000, 0x017A0000)


def hx(x): return f"0x{x:08X}" if x is not None else None


def build():
    if not ATLAS.is_file(): raise FileNotFoundError(f"O4 atlas not found: {ATLAS}")
    con = sqlite3.connect(f"file:{ATLAS.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    out_edges, in_edges = defaultdict(set), defaultdict(set)
    for a,b in con.execute("select fn_rva,target_fn from calls where target_fn is not null"):
        out_edges[a].add(b); in_edges[b].add(a)
    # Undirected neighborhood means upstream OR downstream; retain min distance.
    dist = {s:0 for s in SEEDS}; q = deque(SEEDS)
    while q:
        u=q.popleft()
        if dist[u] >= 3: continue
        for v in out_edges[u] | in_edges[u]:
            if v not in dist: dist[v]=dist[u]+1; q.append(v)
    nodes=sorted(dist)
    strings=[]
    # Chunks stay below SQLite's bound-variable limit.
    for i in range(0,len(nodes),400):
        chunk=nodes[i:i+400]; marks=','.join('?' for _ in chunk)
        for r in con.execute(f"select r.fn_rva,r.insn_rva,r.target_rva,s.text,s.subsystems from refs r join strings s on s.rva=r.target_rva where r.fn_rva in ({marks}) order by r.fn_rva,r.insn_rva",chunk):
            strings.append({"fn":hx(r[0]),"insn":hx(r[1]),"target":hx(r[2]),"text":r[3],"subsystems":r[4]})
    # Preserve graph edges inside the 3-hop neighborhood for auditable chains.
    edges=[]
    for u in nodes:
        for v in out_edges[u]:
            if v in dist:
                edges.append({"caller":hx(u),"callee":hx(v)})
    direct=[]
    for s in SEEDS:
        direct.append({"seed":hx(s),"callers":[hx(x) for x in sorted(in_edges[s])],"callees":[hx(x) for x in sorted(out_edges[s])]})
    # Labeled string xrefs inside the focused code window.
    window=[]
    for r in con.execute("select distinct r.fn_rva,r.insn_rva,r.target_rva,s.text,s.subsystems from refs r join strings s on s.rva=r.target_rva where r.fn_rva between ? and ? and (s.subsystems like '%Training%' or s.subsystems like '%Attributes_CA_PA%') order by r.fn_rva,r.insn_rva",WINDOW):
        window.append({"fn":hx(r[0]),"insn":hx(r[1]),"target":hx(r[2]),"text":r[3],"subsystems":r[4]})
    # Exact keyword xrefs in all atlas functions (avoid relying on broad subsystem labels alone).
    keywords=("training/", "training_", "TRAINING_MANAGER", "individual_focus", "club_training_intensity", "national_training_intensity", "training_sessions", "training_schedule", "session1", "session2", "max_sessions_per_week", "sharpness", "fatigue", "condition", "happiness")
    kw=[]
    for r in con.execute("select distinct r.fn_rva,r.insn_rva,r.target_rva,s.text,s.subsystems from refs r join strings s on s.rva=r.target_rva order by r.fn_rva,r.insn_rva"):
        text=r[3]
        if text and any(k.casefold() in text.casefold() for k in keywords):
            kw.append({"fn":hx(r[0]),"insn":hx(r[1]),"target":hx(r[2]),"text":text,"subsystems":r[4]})
    funcs=[]
    for r in con.execute("select begin_rva,end_rva,size from functions where begin_rva between ? and ? order by begin_rva",WINDOW):
        funcs.append({"begin":hx(r[0]),"end":hx(r[1]),"size":r[2]})
    con.close()
    result={"source":str(ATLAS),"evidence":"L3 static call/string-reference graph; atlas refs are exact string-start matches only", "seed_neighborhood":{"max_hops":3,"nodes":len(nodes),"edges_inside":len(edges),"functions":[{"rva":hx(n),"min_undirected_hops":dist[n]} for n in nodes],"edges":edges,"string_refs":strings},"seed_direct_calls":direct,"training_window":{"range":[hx(WINDOW[0]),hx(WINDOW[1])],"function_count":len(funcs),"tagged_string_refs":window,"tagged_function_count":len({x['fn'] for x in window})},"exact_training_keyword_refs":{"count":len(kw),"refs":kw}}
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"atlas_training_audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    summary={"neighborhood_nodes":len(nodes),"neighborhood_edges":len(edges),"neighborhood_string_refs":len(strings),"window_functions":len(funcs),"window_tagged_functions":len({x['fn'] for x in window}),"window_tagged_refs":len(window),"keyword_refs":len(kw)}
    (OUT/"atlas_training_audit_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    # Disassemble only the four semantically tagged functions in the requested window.
    try:
        import pefile
        from capstone import Cs, CS_ARCH_X86, CS_MODE_64
        image=pefile.PE(str(cfg.GAME_PLUGIN_DLL), fast_load=True)
        md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=False
        lines=["; Read-only static disassembly from game_plugin.dll; RVA/VA addresses.\n"]
        con=sqlite3.connect(f"file:{ATLAS.as_posix()}?mode=ro",uri=True)
        for fn in sorted({int(x['fn'],16) for x in window}):
            row=con.execute("select end_rva from functions where begin_rva=?",(fn,)).fetchone()
            if not row: continue
            end=row[0]; raw=image.get_data(fn,end-fn)
            lines.append(f"\n; Function RVA {hx(fn)}–{hx(end)} size={end-fn}\n")
            for ins in md.disasm(raw, image.OPTIONAL_HEADER.ImageBase+fn):
                lines.append(f"{ins.address:016X}  {ins.mnemonic:8} {ins.op_str}\n")
        con.close(); image.close()
        (OUT/"training_window_functions.asm").write_text(''.join(lines),encoding="utf-8")
    except Exception as e:
        (OUT/"training_window_disassembly_error.txt").write_text(str(e),encoding="utf-8")
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True); g.add_argument('--build',action='store_true'); g.add_argument('--selftest',action='store_true')
    a=p.parse_args()
    if a.selftest:
        assert ATLAS.is_file(), ATLAS
        con=sqlite3.connect(f"file:{ATLAS.as_posix()}?mode=ro",uri=True)
        assert con.execute("select count(*) from functions").fetchone()[0] > 100000
        assert con.execute("select 1 from functions where begin_rva=?",(0x01702100,)).fetchone()
        con.close(); print('selftest: ok'); return 0
    print(json.dumps(build(),indent=2)); return 0

if __name__=='__main__':
    try: raise SystemExit(main())
    except Exception as e: print(f"fatal: {e}",file=sys.stderr); raise SystemExit(2)
