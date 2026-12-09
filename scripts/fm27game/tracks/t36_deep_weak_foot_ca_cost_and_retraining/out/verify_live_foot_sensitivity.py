#!/usr/bin/env python3
"""Fresh read-only full-roster one-point foot sensitivity pass (T25 broker)."""
from __future__ import annotations
import json, sys, time
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(ROOT/'tracks/t25_ca_rca_engine/out'))
import t25_live_broker as B
import fm27_ca_engine as E
from verify_rca_live import read_weight_table, read_players


def main():
    start=time.time()
    with B.FileLock(B.LOCK_PATH):
        pid,mod,prof,mem=B.connect_fm()
        try:
            table=read_weight_table(mem,mod.base)
            E.set_weights(table)
            players,arr=read_players(mem,mod.base,prof,None)
        finally: mem.close()
    summaries={"left":Counter(),"right":Counter()}
    nvalid=0
    for p in players:
        basepos,base=E.recommended_ca(p['positions'],p['attrs'],p['ca'])
        if basepos==0xFF: continue
        nvalid+=1
        for idx,label in ((24,'left'),(25,'right')):
            if p['attrs'][idx]>=100: continue
            aa=p['attrs'].copy(); aa[idx]+=1
            pos1,value=E.recommended_ca(p['positions'],aa,p['ca'])
            summaries[label][value-base]+=1
    result={"schema":"t36-live-foot-marginal/1","source":{"mode":"live-read-only","pid":pid,"profile":prof['name'],"module_base":hex(mod.base),"players_array":arr},
       "players_read":len(players),"players_with_best_position":nvalid,"method":"For each live player, recompute native-equivalent recommended CA, raise one foot attribute by exactly 1 (if below 100), recompute, and histogram the discrete CA delta. No game memory was written.",
       "left_foot_ca_delta_histogram":dict(sorted(summaries['left'].items())),"right_foot_ca_delta_histogram":dict(sorted(summaries['right'].items())),
       "elapsed_seconds":round(time.time()-start,2)}
    result['summary']={k:{"tested":sum(c.values()),"ca_delta_zero":c.get(0,0),"positive_ca_delta":sum(v for d,v in c.items() if d>0),"negative_ca_delta":sum(v for d,v in c.items() if d<0),"min_delta":min(c) if c else None,"max_delta":max(c) if c else None} for k,c in summaries.items()}
    (HERE/'live_foot_sensitivity.json').write_text(json.dumps(result,indent=2)+"\n",encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
