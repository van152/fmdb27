import sys, json
from pathlib import Path
from collections import Counter
ROOT = Path(r"<work-root>/fm24_worktree/b59")
for c in (ROOT/"scripts", Path(r"<work-root>/tools/python")):
    if c.is_dir() and str(c) not in sys.path: sys.path.insert(0, str(c))
import modding_read_dbdat as dbdat
import struct
SRC = Path(r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")
MASTER = Path(r"<work-root>/fm24/reports/editor_schema/master.json")

def payload(archive, tid):
    data, layout = dbdat._read_archive(archive)
    for e in layout["entries"]:
        if e["path"].rsplit("/",1)[-1] == f"table_{tid}.dat":
            return dbdat._decompress_entry(data, layout["data_base"], e)
    return None

m = json.load(open(MASTER, encoding="utf-8"))
ent_by_table = {0:"award.xml",2:"city.xml",21:"stadium.xml",25:"comp.xml",56:"agreement.xml",10:"nation.xml",6:"injury.xml",5:"contract.xml",22:"derby.xml",23:"stage name.xml",35:"team.xml"}

def schema_types(entity_file):
    ent = m["entities"][entity_file][0]
    out = []
    for f in ent["fields"]:
        out.append(dict(field=f["field"], type=f.get("type"), client=f.get("is_client_field")=="true",
                        lang=f.get("is_language_field")=="true", ref=f.get("database_table_type")))
    return out

def colprof(rows):
    n=len(rows); s=len(rows[0])
    prof=[]
    for o in range(s):
        col=[r[o] for r in rows]
        c=Counter(col)
        const = len(c)==1
        prof.append(dict(off=o, distinct=len(c), const=const, top=c.most_common(1)[0][1]/n,
                         zero=col.count(0)/n, ff=col.count(255)/n))
    return prof

for tid, ent in ((2,"city.xml"),(21,"stadium.xml"),(56,"agreement.xml"),(0,"award.xml"),(25,"comp.xml"),(6,"injury.xml")):
    print("#"*100)
    print("TABLE", tid, ent)
    st = schema_types(ent)
    print("schema:", json.dumps([(x['field'],x['type'],'C' if x['client'] else '','L' if x['lang'] else '','ref='+x['ref'] if x['ref'] else '') for x in st], ensure_ascii=False))
    raw = payload(SRC/"client_db.dat", tid)
    if not raw: print("  no client table"); continue
    count=int.from_bytes(raw[8:12],"little"); body=raw[14:len(raw)-8]; s=len(body)//count
    rows=[body[i*s:(i+1)*s] for i in range(min(count,3000))]
    prof=colprof(rows)
    print(f"  stride={s} count={count}")
    print("  col profile: off:distinct/top%")
    print("   " + " ".join(f"{p['off']}:{p['distinct']}/{p['top']:.2f}" for p in prof))
    # constant columns
    print("  const cols:", [p['off'] for p in prof if p['const']])
    print("  zero-heavy(>=0.99):", [p['off'] for p in prof if p['zero']>=0.99])
