import xml.etree.ElementTree as ET

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
root = ET.parse(PATH).getroot()

def code(p):
    return bytes.fromhex(f"{int(p):08x}").decode("latin1")

def val(rec, tag, fid):
    el = rec.find(f"{tag}[@id='{fid}']")
    return el.get("value") if el is not None else None

changes = root.find("list[@id='db_changes']").findall("record")
ids = {
    "LEC spring": "8591399220797949970",
    "LEC summer": "8591399225092917267",
    "LPL spring": "8591399229387884564",
    "LPL summer": "8591399233682851861",
    "LCK spring": "8591399237977819158",
    "LCK summer": "8591399242272786455",
    "OCT spring": "8591399246567753752",
    "OCT summer": "8591399250862721049",
}
for label, did in ids.items():
    print("==", label, did)
    for cr in changes:
        if val(cr, "large", "db_unique_id") != did:
            continue
        p = val(cr, "unsigned", "property")
        nv = cr.find("record[@id='new_value']")
        if nv is None:
            nv = cr.find("string[@id='new_value']")
        if nv is None:
            nv = cr.find("integer[@id='new_value']")
        if nv is None:
            nv = cr.find("boolean[@id='new_value']")
        if nv is None:
            nv = cr.find("record[@id='new_value']")
        print(" ", p, code(p), "=", nv.get("value") if nv is not None and nv.tag != "record" else ET.tostring(nv, encoding="unicode").strip() if nv is not None else None)
