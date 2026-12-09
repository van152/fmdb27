#!/usr/bin/env python3
"""Offline FM27 Unity/Addressables catalog and bundle object inventory.
External game files are opened read-only; all outputs remain under this script's directory.
"""
from __future__ import annotations
import argparse, collections, hashlib, json, os, sys, traceback
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=Path(__file__).resolve().parents[4]
LIB=ROOT/'fm27game_import'/'lib'
sys.path.insert(0,str(LIB))
import addressables_catalog as ac
import unityfs_codec as uf
import unity_serialized as us
import unity_typetree as ut
TARGET=Path(r'<game-root>/Football Manager 27 v27.0.1\fm_Data')
AA=TARGET/'StreamingAssets'/'aa'/'StandaloneWindows64'


def dump(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+chr(10),encoding='utf-8')
def run():
    (HERE/'out').mkdir(exist_ok=True)
    aa=TARGET/'StreamingAssets'/'aa'; ad=TARGET/'StreamingAssets'/'AddrData'
    cats=[]
    for p in (aa/'catalog.bin',ad/'catalog_info.bin'):
        if p.exists():
            data=p.read_bytes(); c=ac.parse_catalog(data,name=p.name); c['sha256']=hashlib.sha256(data).hexdigest(); cats.append(c)
    dump(HERE/'addressables_catalog.json',{'target':str(TARGET),'catalogs':cats})
    addr_bundles=ad.rglob('*.bundle') if ad.exists() else []
    files=sorted([*AA.rglob('*.bundle'), *addr_bundles])
    index={'target':str(TARGET),'bundle_count':len(files),'bundles':[],'totals':{'cab_count':0,'object_count':0,'object_bytes':0,'errors':0,'class_ids':{},'type_names':{}}}
    configs=[]; errs=[]
    partial=HERE/'asset_topology.partial.json'; cpartial=HERE/'data_driven_objects.partial.json'
    if partial.exists():
        try:
            old=json.loads(partial.read_text(encoding='utf-8'))
            if old.get('bundle_count')==len(files):
                index=old; configs=json.loads(cpartial.read_text(encoding='utf-8')) if cpartial.exists() else []
                errs=json.loads((HERE/'scan_errors.json').read_text(encoding='utf-8')) if (HERE/'scan_errors.json').exists() else []
        except Exception: pass
    completed={r['path'] for r in index['bundles']}
    for i,p in enumerate(files,1):
        rel=p.relative_to(TARGET/'StreamingAssets').as_posix()
        if rel in completed: continue
        size=p.stat().st_size
        row={'path':rel,'size':size,'sha256':None,'status':'ok','cabs':[]}
        try:
            raw=p.read_bytes(); row['sha256']=hashlib.sha256(raw).hexdigest()
            b=uf.parse_unityfs(raw)
            row['unityfs']={k:b.get(k) for k in ('signature','format_version','unity_version','unity_revision','bundle_size','compressed_blocks_info_size','uncompressed_blocks_info_size','flags')}
            for ent in b['directories']:
                name,cab=uf.extract_cab(b,ent['name'])
                cr={'name':name,'size':len(cab),'kind':'resource_stream' if name.lower().endswith(('.ress','.resource','.resources')) else 'serialized_file'}
                if cr['kind']=='resource_stream':
                    row['cabs'].append(cr); continue
                parsed=us.parse_serialized_file(cab,decode_objects=False,source=rel+'::'+name)
                cr.update({'version':parsed.get('version'),'unity_version':parsed.get('unity_version'),'endian':parsed.get('endian'),'enable_type_tree':parsed.get('type_tree_enabled'),'object_count':len(parsed['objects']),'type_count':len(parsed['types']),'metadata_size':parsed.get('metadata_size'),'data_offset':parsed.get('data_offset'),'objects':[]})
                index['totals']['cab_count']+=1
                for obj in parsed['objects']:
                    typ=parsed['types'][obj['type_index']] if 0<=obj['type_index']<len(parsed['types']) else {}
                    cid=obj.get('class_id',typ.get('class_id')); tname=ut.class_name(cid)
                    on={'path_id':obj['path_id'],'type':tname,'class_id':cid,'byte_size':obj['byte_size'],'byte_start':obj['byte_start'],'name':None}
                    index['totals']['object_count']+=1; index['totals']['object_bytes']+=obj['byte_size']
                    index['totals']['class_ids'][str(cid)]=index['totals']['class_ids'].get(str(cid),0)+1
                    index['totals']['type_names'][tname]=index['totals']['type_names'].get(tname,0)+1
                    # Decode data-driven assets only; names and complete value tree are preserved.
                    if cid in (114,49) or (typ.get('tree') and 'ScriptableObject' in str(typ.get('tree',{}).get('type',''))):
                        try:
                            payload=parsed['raw_data'][obj['file_offset']:obj['file_offset']+obj['byte_size']]
                            dec=ut.deserialize(typ.get('tree'),payload, '<' if parsed['endian']=='little' else '>', strict=False,reference_types=parsed.get('reference_types',[]))
                            value=dec['value']; on['name']=value.get('m_Name') if isinstance(value,dict) else None
                            if cid in (114,49):
                                # preserve all decoded data/config and consumption proof
                                configs.append({'bundle':rel,'cab':name,'path_id':obj['path_id'],'class_id':cid,'type':tname,'name':on['name'],'byte_size':obj['byte_size'],'bytes_consumed':dec['bytes_consumed'],'trailing_bytes':dec['trailing_bytes'],'value':ut.jsonable(value)})
                        except Exception as e:
                            on['decode_error']=f'{type(e).__name__}: {e}'
                    cr['objects'].append(on)
                row['cabs'].append(cr)
            if i%25==0:
                print(f'[{i}/{len(files)}] {rel}: objects={index["totals"]["object_count"]}',flush=True)
                dump(HERE/'asset_topology.partial.json',index)
                dump(HERE/'data_driven_objects.partial.json',configs)
        except Exception as e:
            row['status']='error'; row['error']=f'{type(e).__name__}: {e}'; errs.append({'path':rel,'error':row['error']}); index['totals']['errors']+=1
        index['bundles'].append(row)
    index['totals']['cab_count']=sum(c.get('kind')=='serialized_file' for b in index['bundles'] for c in b['cabs'])
    dump(HERE/'asset_topology.json',index); dump(HERE/'data_driven_objects.json',configs); dump(HERE/'scan_errors.json',errs)
    return index,configs,errs

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--help-selftest',action='store_true'); args=ap.parse_args()
    if args.help_selftest: print('Selftest validates output topology totals and decoder strict sample.'); return 0
    if args.selftest:
        p=HERE/'asset_topology.json'; d=json.loads(p.read_text(encoding='utf-8'))
        assert d['bundle_count']==len(d['bundles']) and d['totals']['errors']==0
        assert d['totals']['object_count']==sum(len(c.get('objects',[])) for b in d['bundles'] for c in b['cabs'] if c['kind']=='serialized_file')
        assert d['totals']['cab_count']==sum(c.get('kind')=='serialized_file' for b in d['bundles'] for c in b['cabs'])
        configs=json.loads((HERE/'data_driven_objects.json').read_text(encoding='utf-8'))
        assert all(x['bytes_consumed']+x['trailing_bytes']==x['byte_size'] for x in configs)
        print('SELFTEST PASSED',d['bundle_count'],'bundles',d['totals']['object_count'],'objects',len(configs),'decoded MonoBehaviour/TextAsset'); return 0
    index,configs,errs=run(); print(f'DONE bundles={index["bundle_count"]} objects={index["totals"]["object_count"]} configs={len(configs)} errors={len(errs)}'); return 1 if errs else 0
if __name__=='__main__': raise SystemExit(main())
