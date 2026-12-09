#!/usr/bin/env python3
"""Static-anchor/software checks; deliberately fails overall without duel closure/live backtest."""
from __future__ import annotations
import importlib.util, json, math, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / 'scripts' / 't25_re_toolkit.py'
OUT = Path(__file__).resolve().parent / 'verify_result.json'

def run(*args):
    p = subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True, timeout=120)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip())
    return p.stdout

def main():
    checks=[]
    def add(name, ok, detail): checks.append({'name':name,'ok':bool(ok),'detail':detail})
    metrics={'native_samples':0,'native_mae':None,'native_max_abs_error':None,'native_hit_rate':None,
             'status':'unavailable: live broker reports game_plugin.dll not found in PID 29412'}
    try:
        pdata=json.loads(run('pdata','0x492d060'))
        ok=pdata == {'begin':'0x492d060','end':'0x492d837','size':'0x7d7'}
        add('pdata_geometry_helper_boundary',ok,pdata)
    except Exception as e: add('pdata_geometry_helper_boundary',False,str(e))
    try:
        asm=run('disasm','0x492d060','--max','120').lower()
        required=['cmp        r9b, 9','movsxd     rdx, dword ptr [r10 + rdx*4]','subps','mulps','movshdup','addss','sqrtss','divss']
        missing=[x for x in required if x not in asm]
        add('geometry_instructions_present',not missing,{'required':required,'missing':missing})
    except Exception as e: add('geometry_instructions_present',False,str(e))
    try:
        consts={r:run('read-f32',r,'1').strip() for r in ('0x4c609a4','0x4c5ed44','0x4c5ed0c','0x4c58a74')}
        # toolkit output includes an RVA and decoded IEEE-754 value.
        expected={'0x4c609a4':0.5,'0x4c5ed44':0.1,'0x4c5ed0c':0.01,'0x4c58a74':1.0}
        observed={k:float(re.search(r'[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?',v).group(0)) for k,v in consts.items()}
        ok=all(math.isclose(observed[k],expected[k],rel_tol=2e-7,abs_tol=1e-9) for k in observed)
        add('rdata_float_constants',ok,consts)
    except Exception as e: add('rdata_float_constants',False,str(e))
    try:
        refs=json.loads(run('xref-call','0x492d060','--limit','30'))
        parents={x['func'].lower() for x in refs}
        expected={'0x48c7810','0x492ceb0','0x4993230'}
        add('helper_callers',expected.issubset(parents),{'parents':sorted(parents),'expected':sorted(expected)})
    except Exception as e: add('helper_callers',False,str(e))
    try:
        spec=importlib.util.spec_from_file_location('r37',Path(__file__).with_name('reimpl_t37_match_duels.py'))
        mod=importlib.util.module_from_spec(spec); sys.modules[spec.name]=mod; spec.loader.exec_module(mod)
        sw=mod.self_test(5000)
        add('5000_vector_software_property_test',sw['failed']==0,sw)
        unresolved=[]
        for fn in (mod.pass_success,mod.tackle_success,mod.aerial_duel,mod.general_duel):
            try: fn()
            except mod.UnresolvedFormula: unresolved.append(fn.__name__)
        add('unresolved_action_apis_fail_closed',len(unresolved)==4,{'raised':unresolved})
    except Exception as e: add('reimplementation_checks',False,str(e))
    add('live_game_samples_available',False,metrics['status'])
    add('requested_action_formulas_closed',False,'Pass/tackle/aerial/general duel formulas lack verified native property/branch/output mapping.')
    passed=sum(c['ok'] for c in checks)
    result={'track':'T37-03','build':'26797085','all_pass':False,'checks':checks,
            'summary':{'checks':len(checks),'passed':passed,'failed':len(checks)-passed,
                       'formula_closure':'incomplete','native_backtest_samples':0},
            'metrics':metrics,
            'safety':'Static mmap/disassembly only plus attempted read-only broker. No debugger, breakpoints, writes, suspend, process dump, or save-file access.',
            'scope_note':'Software properties and static anchors do not validate native action success probabilities. Overall false is mandatory until formulas and native-state backtest are available.'}
    OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
