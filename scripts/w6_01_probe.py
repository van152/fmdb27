"""Print real sample/audit witnesses when planning W6 evidence (read only)."""
import argparse
import json
import fm27_config as cfg
import w6_01_club_stadium_closure as c
import w6_01_bindings as b


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['samples','asm'])
    p.add_argument('args',nargs='*')
    a = p.parse_args()
    if a.mode=='asm':
        fn,*tests=a.args
        data=c.load(c.STATIC/f'{fn}.asm.json')
        for ea,r in data.items():
            if any(t.lower() in str(r).lower() for t in tests):
                print(ea,r['asm'],r['dests'])
        return 0
    base=c.load(c.BASE)
    fields=[]
    for key in c.TABLES:
        for path,d in base['tables'][key]['columns'].items():
            if d['status']!='held':
                continue
            peer=c.normalize(key,path)
            r=(b.CLUB0 if key.endswith('/3') else b.STAD0).get(peer,{})
            fields.append(dict(table=key,path=path,width=d['width'],wire_width=d['width'],
                               status=r.get('status','held' if not r else 'named'),
                               value_type=r.get('value_type','raw'), verified_slices=r.get('slices',[])))
    s=c.Samples(fields)
    arcs={a:c.wire.FM27Archive(a) for a in ('server','client')}
    s.targets(arcs)
    for key in c.TABLES:
        s.scan(key,base['tables'][key],arcs[key.split('/')[0]])
        print(key,s.rows[key],flush=True)
    data=s.finish()
    print(json.dumps(data['mirror_comparisons'],ensure_ascii=False))
    for f in fields:
        first=[(j['uid'],j['wire_hex'],j['value']) for j in f['sample_values']][:6]
        print(f['table'], f['path'],f['l2_profile'],first)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
