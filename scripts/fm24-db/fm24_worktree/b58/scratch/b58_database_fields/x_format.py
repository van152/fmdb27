import sys, json, xml.etree.ElementTree as ET
from pathlib import Path
BASE=Path(r'<work-root>/fm24/resources_modding/comp editor/comp editor/format')
dbts=None
fmt=ET.parse(BASE/'format.xml').getroot()
def walk(node, path=''):
    yield path, node
    for ch in node:
        yield from walk(ch, path+'/'+(ch.tag+'{'+str(ch.get('id') or ch.get('value') or '')+'}'))
found=[]
for p,n in walk(fmt):
    if n.tag=='record' and n.get('id') in ('dbts','dbty'):
        found.append((p,n))
print('dbts candidates:',[(p,n.get('id')) for p,n in found])
for p,n in found:
    vals=[]
    for ch in n.iter('record'):
        vals.append({k:v for k,v in ch.attrib.items()})
    print(p, n.get('id'), 'entries', len(vals))
    print(json.dumps(vals[:60], ensure_ascii=False))
