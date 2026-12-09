import sys,struct,json; sys.path.insert(0,'scripts')
import w2_02_roundtrip as R
try:
    r=R.stage2_server_club()
    print("PASS",r['stage2_mutation_pass'])
    print(json.dumps(r,ensure_ascii=False,indent=1)[:900])
except Exception as e:
    import traceback; traceback.print_exc()
