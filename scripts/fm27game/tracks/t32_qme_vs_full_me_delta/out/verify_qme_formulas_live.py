#!/usr/bin/env python3
"""Evidence-bounded, read-only QME verification for FM27 PID 29412."""
from __future__ import annotations
import hashlib, json, subprocess, sys, math, random, importlib.util
from pathlib import Path

ROOT = Path('<fm27game>')
OUT = ROOT / 'tracks/t32_qme_vs_full_me_delta/out'
BROKER = ROOT / 'scripts/t25_live_broker.py'
PID = 29412
TABLES = [
    (ROOT / 'tracks/t01_jsb_core/samples/shared__data__simatch.fmf/simatch/qme_distribution_data.jsb', 625403, 'f9296e513a525f7b0c31e41531ae231f50ceed91449c660fad52385dbb94fbf6'),
    (ROOT / 'tracks/t01_jsb_core/samples/shared__data__simatch.fmf/simatch/qme_stat_relevant_attribute_data.jsb', 1608, '38c6bc5d449097ffaa98901dc759eb460d7416b04696ad37111a8bd34584cfb1'),
]
checks=[]
def check(name, passed, detail): checks.append({'name':name,'passed':bool(passed),'detail':str(detail)})

def poisson_pmf(k: int, lam: float) -> float:
    """Mathematical Poisson PMF; this is not a claim about FM27's RNG implementation."""
    if k < 0 or lam < 0: raise ValueError('k and lambda must be nonnegative')
    return math.exp(-lam + k * math.log(lam) - math.lgamma(k + 1)) if lam else float(k == 0)

def poisson_sample_inverse(lam: float, rng: random.Random) -> int:
    """Reference Poisson draw from a known lambda; not bit-for-bit QME sampling."""
    if lam < 0: raise ValueError('lambda must be nonnegative')
    u = rng.random(); k = 0; p = math.exp(-lam); cdf = p
    while u > cdf:
        k += 1; p *= lam / k; cdf += p
    return k

def main():
    try:
        p = subprocess.run([sys.executable, str(BROKER), '--pid', str(PID), 'snapshot', '--out', str(OUT / '_live_snapshot_tmp.json'), '--players', '1', '--clubs', '1'], capture_output=True, text=True, timeout=60)
        check('broker_readonly_snapshot_pid', p.returncode == 0, (p.stdout[-1000:] or p.stderr[-1000:]))
        meta_path = OUT / '_live_snapshot_tmp.json' / 'meta.json'
        snap = json.loads(meta_path.read_text()) if p.returncode == 0 and meta_path.exists() else {}
        check('live_pid_matches', snap.get('pid') == PID, snap.get('pid'))
        check('live_module_base_and_size', snap.get('module_base') == '0x7ff9bede0000' and snap.get('size_of_image') == '0x1849a000', f"{snap.get('module_base')} / {snap.get('size_of_image')}")
        check('live_save_date_anchor', snap.get('current_date_hex') == '0x7eb0131', snap.get('current_date_str'))
        check('live_readonly_snapshot_contains_live_objects', snap.get('pools_nonzero_used', 0) > 0 and snap.get('arrays', {}).get('players', {}).get('count') == 32881, f"pools={snap.get('pools_nonzero_used')}, players={snap.get('arrays', {}).get('players', {}).get('count')}")
    except Exception as e:
        check('live_readonly_probe', False, repr(e))
    # Static executable-range checks: function boundaries recovered with the existing mmap toolkit.
    toolkit=ROOT/'scripts/t25_re_toolkit.py'
    for rva, expected in [('0x4575b40', ('0x4575b40','0x4575f9b')),('0x4566110',('0x4566110','0x45662ea')),('0x37ceaa0',('0x37ceaa0','0x37ceddd')),('0x45760c0',('0x45760c0','0x45761d3')),('0x4575fa0',('0x4575fa0','0x45760b8'))]:
        try:
            p=subprocess.run([sys.executable,str(toolkit),'pdata',rva],capture_output=True,text=True,timeout=30)
            data=json.loads(p.stdout) if p.returncode==0 else {}
            check('pdata_'+rva,p.returncode==0 and (data.get('begin'),data.get('end'))==expected, data)
        except Exception as e: check('pdata_'+rva,False,repr(e))
    # Exercise the evidence-bounded table sampler and mathematical PMF reference.
    try:
        modpath=OUT/'reimpl_qme_simulator.py'; spec=importlib.util.spec_from_file_location('qme_sampler',modpath); qme=importlib.util.module_from_spec(spec); spec.loader.exec_module(qme)
        cat=qme.load_catalog(); rec=qme.find_record(cat,ca=110,attribute=12,position='midfielder_centre',stat_type='passes_attempted')
        draws=[qme.sample_record(rec,random.Random(i)) for i in range(32)]
        check('table_sampler_returns_nonnegative_values',len(draws)==32 and all(isinstance(x,int) and x>=0 for x in draws),draws)
        check('zero_distribution_is_deterministic',all(qme.sample_record({'distribution_type':'zero','mean':0,'variance':-7},random.Random(i))==0 for i in range(4)), 'zero-family deterministic support')
    except Exception as e: check('table_sampler_selftest',False,repr(e))
    for path, size, digest in TABLES:
        try:
            b=path.read_bytes(); actual=hashlib.sha256(b).hexdigest()
            check(path.name+'_exists_nonempty', bool(b), f'{path} ({len(b)} bytes)')
            check(path.name+'_length', len(b)==size, f'expected={size}, actual={len(b)}')
            check(path.name+'_sha256', actual==digest, actual)
        except Exception as e:
            check(path.name+'_read', False, repr(e))
    passed=sum(c['passed'] for c in checks); failed=len(checks)-passed
    result={'schema':'t32_qme_live_verify_v1','pid':PID,'read_only':True,'all_pass':failed==0,'checks':checks,'summary':{'total':len(checks),'passed':passed,'failed':failed}}
    (OUT/'verify_result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if failed==0 else 1
if __name__=='__main__': raise SystemExit(main())
