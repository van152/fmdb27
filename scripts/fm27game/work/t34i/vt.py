import json,sys
sys.path.insert(0,r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit
tk=PluginToolkit()
try:
    for cls in sys.argv[1:]:
        td,vts=tk.resolve_vtable(cls,40)
        print("==",cls,"td",td)
        for v in vts:
            print("  vt",v["vt_rva"],"off",v["offset"],"nfunc",len(v["vfuncs"]))
            print("   ",", ".join(v["vfuncs"]))
finally:
    tk.close()
