"""Decode the opaque4 date values of Pdob/Pcjd/Pcsd/Pcex in DBC changes: test both byte orders."""
import json, glob, os, collections, datetime
files=[p for p in sorted(glob.glob(r'D:/tmp/fm24/reports/editor_fmf/dbc_decoded/*.json')) if os.path.basename(p)!='index.json']
vals=collections.defaultdict(collections.Counter)
for fp in files:
    dd=json.load(open(fp,encoding='utf-8'))
    for r in dd['db_changes_table']['records']:
        f={x['field_code_reversed_candidate']:x for x in r['fields']}
        if 'prty' not in f or not isinstance(f['prty']['value'].get('value'),int): continue
        code=f['prty']['value']['value'].to_bytes(4,'big').decode('latin1')
        if code not in ('Pdob','Pcjd','Pcsd','Pcex'): continue
        nw=f.get('nwvl',{}).get('value',{})
        raw=nw.get('raw_hex')
        if raw: vals[code][raw]+=1
for code,c in vals.items():
    print('===',code, len(c), 'distinct')
    for raw,n in c.most_common(6):
        b=bytes.fromhex(raw)
        # format A: bytes little-endian u32 = year<<16|doy?
        a=int.from_bytes(b,'little'); bb=int.from_bytes(b,'big')
        def dec(v):
            y=v>>16; doy=v&0xffff
            if 1900<=y<=2035 and 1<=doy<=366:
                try: return (datetime.date(y,1,1)+datetime.timedelta(days=doy-1)).isoformat()
                except: return f'{y}/{doy}'
            return None
        print(f'  {raw} n={n} LE={a:#x}->{dec(a)} BE={bb:#x}->{dec(bb)}')
