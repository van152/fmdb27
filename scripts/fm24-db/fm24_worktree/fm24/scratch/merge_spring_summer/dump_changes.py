import io
import json
import xml.etree.ElementTree as ET

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
root = ET.parse(PATH).getroot()

def code(p):
    try:
        return bytes.fromhex(f"{int(p):08x}").decode("latin1")
    except Exception:
        return str(p)

def field(rec, tag, fid):
    el = rec.find(f"{tag}[@id='{fid}']")
    return el.get("value") if el is not None else None

def rec_of(rec, fid):
    return rec.find(f"record[@id='{fid}']")

def summary_value(el):
    if el is None:
        return None
    if el.tag in ("string", "integer", "boolean", "large", "unsigned"):
        return el.get("value")
    if el.tag == "record":
        out = {}
        for c in el:
            if c.get("id"):
                out[c.get("id")] = summary_value(c)
        return out
    if el.tag == "list":
        return [summary_value(c) for c in el]
    return el.get("value")

changes = root.find("list[@id='db_changes']").findall("record")
by_id = {}
for cr in changes:
    did = field(cr, "large", "db_unique_id")
    by_id.setdefault(did, []).append(cr)

# stage comp IDs
files = root.find("list[@id='files']").findall("record")
print("=== four regions stage comp IDs ===")
targets = set()
for i in range(4, 8):
    f = files[i]
    dbid = field(f.find("record[@id='competition']"), "integer", "DBID")
    print("FILE", i, "region DBID", dbid)
    for st in f.findall("list[@id='stages']/record"):
        sid = field(st, "string", "id")
        comp = st.find("record[@id='competition']")
        cuid = field(comp, "large", "competition")
        cdbid = field(comp, "integer", "DBID")
        desc = field(st, "string", "description")
        print("  stage", sid, "desc", desc, "comp uid", cuid, "comp DBID", cdbid)
        targets.add(cuid)

print("\n=== db_changes for stage comp unique IDs ===")
for tid in sorted(targets):
    print("\n--", tid, "--")
    for cr in by_id.get(tid, []):
        p = field(cr, "unsigned", "property")
        nv = cr.find("new_value")
        if nv is None:
            nv = cr.find("integer[@id='new_value']")
        print("  property", p, code(p), "=", summary_value(nv))

print("\n=== db_changes with cnam values matching regions ===")
for cr in changes:
    p = field(cr, "unsigned", "property")
    if code(p) != "cnam":
        continue
    nv = cr.find("string[@id='new_value']")
    if nv is None:
        continue
    v = nv.get("value")
    if any(k in v for k in ("LEC", "LPL", "LCK", "OCT")):
        print("  dbid", field(cr, "large", "db_unique_id"), "=", v)
