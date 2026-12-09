#!/usr/bin/env python3
"""Evidence-bounded QME table sampler, not a full match engine reimplementation.

The native project exposes table-driven distributions, but the complete match
loop/input-to-parameter wiring is not yet recovered. This module samples a
selected catalog row for experiments; it does not claim 1:1 match results.
"""
from __future__ import annotations
import argparse, json, math, random
from pathlib import Path

DEFAULT_CATALOG = Path(__file__).resolve().parents[2] / 't28_qme_quick_match_engine_decomp' / 'out' / 'qme_engine_catalog.json'

def load_catalog(path=DEFAULT_CATALOG):
    with open(path, encoding='utf-8') as f: return json.load(f)

def window_for(value, windows):
    for lo, hi in windows:
        if lo <= value <= hi: return [lo, hi]
    raise ValueError(f'{value} is not covered by windows {windows}')

def find_record(catalog, *, ca, attribute, position, stat_type):
    q = catalog['qme_distribution']; aw=window_for(ca, q['ability_windows'])
    hits=[r for r in q['distributions'] if r.get('ability_window')==aw and r.get('position')==position and r.get('stat_type')==stat_type and r.get('attribute_window',[None,None])[0] <= attribute <= r.get('attribute_window',[None,None])[1]]
    if len(hits)!=1: raise LookupError(f'expected exactly one matching row, got {len(hits)}')
    return hits[0]

def sample_record(record, rng):
    """Sample a table row using its named family; normal uses table variance as variance.

    Integer conversion/rounding details and native PRNG are not claimed exact.
    Binned vectors use entries 1..9 because entry 0 is the observed -7 sentinel.
    """
    kind=record['distribution_type']; mean=record['mean']; var=record['variance']
    if kind=='zero': return 0
    if kind=='poisson':
        lam=float(mean)
        if lam < 0: raise ValueError(f'negative Poisson lambda {lam}')
        # Knuth inverse-product draw, robust for the low-lambda table values.
        if lam == 0: return 0
        if lam < 30:
            limit=math.exp(-lam); product=1.0; k=0
            while product > limit:
                k += 1; product *= rng.random()
            return k-1
        # For unusually large catalog values, use exact inverse CDF recurrence.
        u=rng.random(); p=math.exp(-lam); cdf=p; k=0
        while u>cdf and k<100000:
            k+=1; p*=lam/k; cdf+=p
        return k
    if kind=='normal':
        mu=float(mean); variance=float(var)
        if variance < 0: raise ValueError(f'negative normal variance {variance}')
        x=rng.gauss(mu, math.sqrt(variance))
        # Native wrapper takes abs after a randomly dithered truncation; this
        # approximation documents the observed family but is not bit-exact.
        return abs(math.trunc(x + rng.choice((-0.5, 0.5))))
    if kind=='binned':
        # Catalog uses -7 sentinels for unavailable buckets; retain original bucket indices.
        bins=[(i,float(x)) for i,x in enumerate(mean) if float(x)>=0]
        total=sum(p for _,p in bins)
        if not bins or total<=0: raise ValueError('invalid binned weights')
        # Normalize tiny serialization drift; return the original bucket index.
        u=rng.random()*total; acc=0.0
        for i,p in bins:
            acc+=p
            if u<acc: return i
        return bins[-1][0]
    raise ValueError(f'unsupported distribution type {kind!r}')

def simulate_rows(*, catalog, ca, attribute, position, stat_types, n=1000, seed=1):
    rng=random.Random(seed); results={}
    for stat in stat_types:
        record=find_record(catalog,ca=ca,attribute=attribute,position=position,stat_type=stat)
        draws=[sample_record(record,rng) for _ in range(n)]
        results[stat]={'record':record,'n':n,'mean_sampled':sum(draws)/n,'min':min(draws),'max':max(draws)}
    return {'schema':'qme_table_sampler_non_equivalent_v1','seed':seed,'n':n,'inputs':{'ca':ca,'attribute':attribute,'position':position},'results':results,'warning':'Distribution-table sampling only. No team-vs-team matchup, result pipeline, or native-seed equivalence is implemented.'}

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--catalog',type=Path,default=DEFAULT_CATALOG); ap.add_argument('--ca',type=int,default=110); ap.add_argument('--attribute',type=float,default=12); ap.add_argument('--position',default='midfielder_centre'); ap.add_argument('--stats',default='passes_attempted,pass_completion,key_passes'); ap.add_argument('--n',type=int,default=1000); ap.add_argument('--seed',type=int,default=1); ap.add_argument('--out',type=Path)
    a=ap.parse_args(); result=simulate_rows(catalog=load_catalog(a.catalog),ca=a.ca,attribute=a.attribute,position=a.position,stat_types=[s.strip() for s in a.stats.split(',') if s.strip()],n=a.n,seed=a.seed)
    text=json.dumps(result,ensure_ascii=False,indent=2)
    if a.out: a.out.write_text(text+'\n',encoding='utf-8')
    else: print(text)
if __name__=='__main__': main()
