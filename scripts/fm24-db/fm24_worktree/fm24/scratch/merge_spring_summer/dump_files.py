import xml.etree.ElementTree as ET

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
root = ET.parse(PATH).getroot()
files = root.find("list[@id='files']").findall("record")

def s(rec, tag, id_):
    el = rec.find(f"{tag}[@id='{id_}']")
    return el.get("value") if el is not None else None

for i, f in enumerate(files):
    ft = s(f, "string", "file_type")
    comp = f.find("record[@id='competition']")
    dbid = None
    if comp is not None:
        dbid = s(comp, "integer", "DBID")
    stages = f.findall("list[@id='stages']/record")
    print(f"FILE {i}: file_type={ft} DBID={dbid} stages={len(stages)}")
    for st in stages:
        print("   stage", s(st, "string", "id"), "index", s(st, "integer", "index"), "type", s(st, "string", "type"),
              "desc", repr(s(st, "string", "description")))
        for req in st.findall("list[@id='requirements']/record"):
            print("      req stage", s(req, "string", "stage"),
                  "compdbid", (req.find("record[@id='competition']/integer[@id='DBID']").get('value') if req.find("record[@id='competition']/integer[@id='DBID']") is not None else None))
