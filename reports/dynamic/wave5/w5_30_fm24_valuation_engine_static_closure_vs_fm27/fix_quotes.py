import re
import os
p = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave5" + "/" + "w5_30_fm24_valuation_engine_static_closure_vs_fm27" + "/" + "reimpl_fm24_valuation_diff.py"
t = open(p, encoding='utf-8').read()
t2, n = re.subn(r"(?<=[\s,(])0x([0-9a-f]+)',", r"0x\1,", t)
print("fixed", n)
open(p, 'w', encoding='utf-8').write(t2)
