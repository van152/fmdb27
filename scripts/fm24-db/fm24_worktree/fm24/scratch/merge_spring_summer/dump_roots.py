import xml.etree.ElementTree as ET
from collections import Counter

PATH = r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.6-国际邀请修复-v2.xml"
root = ET.parse(PATH).getroot()
print("root tag", root.tag, root.attrib)
for c in root:
    print("root child", c.tag, c.get("id"), "children", len(list(c)))
    if c.tag == "list":
        for cr in list(c)[:5]:
            print("   ", cr.tag, cr.get("id"), cr.get("value"), "children", len(list(cr)))
        if len(list(c)) > 5:
            print("    ...", len(list(c)))

files = root.find("list[@id='files']")
print("\nfiles list records:", len(files.findall("record")))
for i, f in enumerate(files.findall("record")):
    print("file", i, "file_type", f.findtext("string[@id='file_type']", default=None), "keys", [x.get("id") for x in f if x.get("id")])
    for lst in f.findall("list"):
        print("   list", lst.get("id"), "records", len(lst.findall("record")), "ints", len(lst.findall("integer")))

print("\nroot stages:", len(root.findall("list[@id='stages']/record")))
for s in root.findall("list[@id='stages']/record")[:10]:
    print("  stage", s.findtext("string[@id='id']", default=None), s.findtext("integer[@id='index']", default=None),
          s.findtext("string[@id='type']", default=None))

print("\ndb_changes:", len(root.findall("list[@id='db_changes']/record")))
print("nation_list:", len(root.findall("list[@id='nation_list']/record")), [x.get("value") for x in root.findall("list[@id='nation_list']/integer")][:10])
print("teams:", len(root.findall("list[@id='teams']/record")))
