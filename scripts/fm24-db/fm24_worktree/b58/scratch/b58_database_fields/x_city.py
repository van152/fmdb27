import sys, xml.etree.ElementTree as ET
from pathlib import Path
BASE=Path(r'<work-root>/fm24/resources_modding/comp editor/comp editor/format/database')

def fields(path):
    r=ET.parse(path).getroot().find('record')
    out=[]
    lst=r.find('list')
    for f in lst:
        if f.tag!='record': continue
        fl={x.get('id'):x.get('value') for x in f.findall('flags')}
        inum={x.get('id'):x.get('value') for x in f.findall('integer')}
        bol={x.get('id'):x.get('value') for x in f.findall('boolean')}
        nm=None
        tr=f.find('translation')
        if tr is not None: nm=tr.get('value')
        st=f.find('string')
        if st is not None and st.get('id')=='name': nm=nm or st.get('value')
        out.append(dict(field=fl.get('field'),type=fl.get('type'),name=nm,
                        client=bol.get('is_client_field'),lang=bol.get('is_language_field'),
                        ints=inum))
    return out

for ent in ['city.xml','stadium.xml']:
    fs=fields(BASE/ent)
    print('===',ent,len(fs))
    for i,f in enumerate(fs,1):
        if f['field'] is None and f['type'] is None: continue
        print('%3d %-6s %-26s %-38s client=%-5s lang=%s %s'%(i,str(f['field']),str(f['type']),str(f['name'])[:36],str(f['client']),str(f['lang']),f['ints']))
