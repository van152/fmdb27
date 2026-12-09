import sys, json, importlib
sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
importlib.reload(R)
jobs = [("server_club",R.stage2_server_club),("lang",R.stage2_lang),
        ("basic_people",R.stage2_basic_people),("summary",R.stage2_summary)]
for name,fn in jobs:
    try:
        r=fn()
        print(f"== {name}: pass={r['stage2_mutation_pass']} old={r.get('old')!r} new={r.get('new')!r} target={r.get('target')!r}")
    except Exception as e:
        import traceback
        print(f"== {name}: ERROR {type(e).__name__}: {e}")
        traceback.print_exc()
