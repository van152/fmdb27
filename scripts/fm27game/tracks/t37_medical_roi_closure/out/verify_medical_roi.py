#!/usr/bin/env python3
"""Reproducible static/helper verification. Live data is never fabricated."""
from __future__ import annotations
import importlib.util, json, math, struct, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DLL = Path('<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll')
spec = importlib.util.spec_from_file_location('reimpl_medical_roi', HERE / 'reimpl_medical_roi.py')
model = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = model
spec.loader.exec_module(model)

def load_pe(path):
    f = path.open('rb')
    mm = __import__('mmap').mmap(f.fileno(), 0, access=__import__('mmap').ACCESS_READ)
    pe = struct.unpack_from('<I', mm, 0x3c)[0]
    nsec = struct.unpack_from('<H', mm, pe + 6)[0]
    optsz = struct.unpack_from('<H', mm, pe + 20)[0]
    opt, sh = pe + 24, pe + 24 + optsz
    image_base = struct.unpack_from('<Q', mm, opt + 24)[0]
    sections = []
    for i in range(nsec):
        o = sh + 40*i
        name = mm[o:o+8].rstrip(b'\0').decode('ascii', 'replace')
        vs, va, rs, rp = struct.unpack_from('<IIII', mm, o+8)
        sections.append((name, va, max(vs,rs), rp, rs))
    def read_rva(rva, n):
        for _, va, _, rp, rs in sections:
            if va <= rva and rva+n <= va+rs:
                return mm[rp+rva-va:rp+rva-va+n]
        raise ValueError(f'RVA not file-backed: {rva:#x}')
    return f, mm, image_base, sections, read_rva

checks=[]
def ck(name, ok, observed): checks.append({'id':name,'passed':bool(ok),'observed':observed})

try:
    f, mm, image_base, sections, read_rva = load_pe(DLL)
    ck('dll_identity_and_pe', mm[:2] == b'MZ' and len(mm)==406_938_072 and image_base==0x180000000,
       {'path':str(DLL),'size':len(mm),'image_base':hex(image_base),'sections':[s[0] for s in sections]})
    expected={0x04DDA254:4.5,0x04C5ED60:0.15,0x04DFD068:0.9,0x04C58A78:100.0}
    observed={hex(rva):struct.unpack('<f',read_rva(rva,4))[0] for rva in expected}
    ck('recovery_and_ratio_constants', all(math.isclose(observed[hex(r)],v,rel_tol=1e-6) for r,v in expected.items()), observed)
except Exception as e:
    f=mm=None
    ck('dll_static_access',False,repr(e))

# Exhaustively cover byte-domain mappings and fixed arithmetic invariants; this is
# helper-domain testing, not native/game-data backtesting.
try:
    stars=[model.native_raw_to_stars(x) for x in range(101)]
    ck('staff_raw_star_domain',len(stars)==101 and min(stars)>=2 and max(stars)<=20 and stars==sorted(stars),
       {'n':len(stars),'domain':'observed staff raw 0..100','min':min(stars),'max':max(stars),'monotone':stars==sorted(stars)})
    score_n=0
    for ca in range(0,201,2):
        for phys in range(0,101):
            pm=(phys*37+11)%101
            score=model.physio_selector_score(ca,phys,pm)
            assert 2 <= score <= 70
            score_n+=1
    split_n=0
    for days in range(0,10001):
        result=model.duration_split(days)
        assert (result is None) == (days < 14)
        split_n+=1
    ck('helper_domain_sweep',True,{'physio_cases':score_n,'duration_cases':split_n,'total':score_n+split_n,'kind':'synthetic exhaustive/helper invariants; NOT live backtest'})
except Exception as e:
    ck('helper_domain_sweep',False,repr(e))

# The approved broker is tried read-only. This environment may not host fm.exe.
live={'attempted':False,'samples':0,'status':'NOT_RUN'}
try:
    import subprocess
    broker=ROOT/'scripts'/'t25_live_broker.py'
    p=subprocess.run([sys.executable,str(broker),'--pid','29412','read-rva','0x58268e0','4'],capture_output=True,text=True,timeout=20)
    live={'attempted':True,'samples':0,'status':'AVAILABLE' if p.returncode==0 else 'UNAVAILABLE','returncode':p.returncode,
          'stderr':p.stderr[-500:]}
except Exception as e:
    live={'attempted':True,'samples':0,'status':'UNAVAILABLE','error':repr(e)}
ck('live_player_backtest_5000_or_all_available',False,{
   'live_probe':live,'actual_player_samples':0,
   'reason':'No fm.exe process/module is accessible in this execution environment; prior reports contain only aggregate/sparse checks, not exportable player injury rows. No MAE/max-error/hit-rate can be truthfully computed.'})
ck('full_injury_roi_formula_closed',False,{
   'unresolved':['new-injury probability/RNG/context','injury-kind and severity complete chain','recurrence increment','injection-risk increment','medical facilities recovery curve','full ETA date semantics','monetary ROI']})

passed=sum(x['passed'] for x in checks)
result={'all_pass':bool(checks) and passed==len(checks),'checks':checks,
        'summary':{'total':len(checks),'passed':passed,'failed':len(checks)-passed},
        'metrics':{'real_player_backtest_samples':0,'mae':None,'max_error':None,'hit_rate':None,
                   'synthetic_helper_cases':sum(x.get('observed',{}).get('total',0) for x in checks if x['id']=='helper_domain_sweep'),
                   'note':'Synthetic helper coverage is not a backtest and has no error metrics.'},
        'meta':{'build':26797085,'timestamp_utc':datetime.now(timezone.utc).isoformat(),'live_access':'approved read-only broker attempted; no process memory writes','scope':'partial native primitives only'}}
(HERE/'verify_result.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2,ensure_ascii=False))
if mm: mm.close(); f.close()
