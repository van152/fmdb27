import sys, json, collections, struct, xml.etree.ElementTree as ET
from pathlib import Path
BASE=Path(r'<work-root>/fm24/resources_modding/comp editor/comp editor/format')
enums=ET.parse(BASE/'rule group/enums.xml').getroot()
def find(node,name,depth=0):
    if node.get('id')==name: yield node
    for ch in node: yield from find(ch,name,depth+1)
for n in find(enums,'dbts'):
    items=[]
    for r in n.iter('record'):
        items.append(r.attrib)
    print('dbts entries',len(items))
    for it in items: print(' ',it)
    break
