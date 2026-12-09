import sys, json
from pathlib import Path
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path: sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")
MASTER = Path(r"<work-root>/fm24/reports/editor_schema/master.json")
m = json.load(open(MASTER, encoding="utf-8"))

def entries(archive):
    data, layout = dbdat._read_archive(archive)
    return {e["path"].rsplit("/",1)[-1]: dbdat._decompress_entry(data, layout["data_base"], e) for e in layout["entries"]}

cli = entries(SRC/"client_db.dat"); srv = entries(SRC/"server_db.dat")

def stride(raw):
    if raw is None: return None,None
    c = int.from_bytes(raw[8:12],"little"); body=len(raw)-22
    if c==0: return c,None
    return c, (body//c if body%c==0 else None)

# entity -> schema file guess by field-name overlap with table 0/2/21/25/56 known
known = {0:"award.xml",2:"city.xml",21:"stadium.xml",25:"comp.xml",56:"agreement.xml",10:"nation.xml",6:"injury.xml",5:"contract.xml",22:"derby.xml",23:"stage name.xml",3:"club.xml",9:"nation.xml"}
print(f"{'tbl':>4} {'ent':22} {'c_str':>6} {'s_str':>6} {'c_blob':>7} {'s_blob':>7} {'n_client':>9} {'n_client_nolang':>15}")
for tid, ent in known.items():
    cr = cli.get(f"table_{tid}.dat"); sr = srv.get(f"table_{tid}.dat")
    cc, cs = stride(cr); sc, ss = stride(sr)
    e = m["entities"][ent][0]
    cf = [f for f in e["fields"] if f.get("is_client_field")=="true"]
    cfnl = [f for f in cf if f.get("is_language_field")!="true"]
    print(f"{tid:>4} {ent:22} {str(cs):>6} {str(ss):>6} {str(cs-13 if cs else None):>7} {str(ss-13 if ss else None):>7} {len(cf):>9} {len(cfnl):>15}")
    print("      cf:", [(f['field'],f['type'],'L' if f.get('is_language_field')=='true' else '') for f in cf])
