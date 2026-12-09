#!/usr/bin/env python3
"""Offline FM27 xG / rating / momentum prototype (read-only archive members).

The byte-exact extracted JSB members are verified against the simatch.fmf
import inventory and each recorded member SHA-256. Exact raw integer dot
products and table lookups are reproducible; the 1e8 coefficient
normalization + logistic conversion is deliberately marked experimental because
current L3 artifacts do not establish that runtime post-processing path.
"""
from __future__ import annotations
import argparse, hashlib, json, math, sys
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]
SCRIPTS=ROOT/'scripts'; LIB=ROOT/'fm27game_import'/'lib'
sys.path[:0]=[str(SCRIPTS),str(LIB)]
import fm27_config as cfg
from jsb_codec import decode_jsb,to_nested_json

ARCHIVE_REL='shared/data/simatch.fmf'
EXPECTED_ARCHIVE_SHA256='6fc7b8a856b08d485d90a4287340a02324e39921415d38d3a1c38d80ae05c745'
INVENTORY=ROOT/'fm27game_import'/'tracks'/'t01_jsb_core'/'out'/'jsb_inventory.json'
MODEL_PREFIX='simatch/expected_goals/models/'

def sha256(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def sigmoid(x:float)->float:
    if x >= 0:
        z=math.exp(-x);return 1.0/(1.0+z)
    z=math.exp(x);return z/(1.0+z)
def parse_member(raw:bytes):
    nodes=decode_jsb(raw)
    if b''.join(n.raw for n in nodes)!=raw:raise ValueError('JSB byte closure failed')
    return to_nested_json(nodes)
def get_models(bytes_by_path):
    models={};configs={}
    for path,raw in bytes_by_path.items():
        if not path.startswith(MODEL_PREFIX) or not path.endswith('.jsb'):continue
        rel=path[len(MODEL_PREFIX):];parts=rel.split('/')
        if len(parts)!=2:raise ValueError(f'unexpected xG member path: {path}')
        folder,filename=parts
        doc=parse_member(raw)
        if not isinstance(doc,dict):raise ValueError(f'bad model root: {path}')
        model={**doc,'_folder':folder,'_member_path':path,'_sha256':sha256(raw),'_byte_length':len(raw)}
        if folder=='configs':configs[filename]=model
        else:
            typ=doc.get('shot_type')
            if not typ:raise ValueError(f'missing shot_type in {path}')
            key=(folder,typ)
            if key in models:raise ValueError(f'duplicate xG model key {key}')
            models[key]=model
    if len(models)!=187 or len(configs)!=11:raise ValueError(f'expected 187 versioned + 11 config JSBs, got {len(models)} + {len(configs)}')
    folders=sorted({k[0] for k in models})
    if len(folders)!=17:raise ValueError(f'expected 17 dated xG model versions, got {len(folders)}')
    for folder in folders:
        types={typ for ver,typ in models if ver==folder}
        if len(types)!=11:raise ValueError(f'{folder}: expected 11 shot-type models, got {len(types)}')
    return models,configs

def walk_coefficient_sets(node,sets):
    while isinstance(node,list) and node:
        sets.append(node)
        node=node[-1].get('coefficients') if isinstance(node[-1],dict) else None
        if len(sets)>64:raise ValueError('rating coefficient nesting limit exceeded')
    return node

def rating_tables(doc):
    root=doc['values'][0]
    expected=root['expected_score_data']
    leaf=expected[-1]['role_data'][0]
    sets=[];terminal=walk_coefficient_sets(leaf.get('coefficients'),sets)
    # Nested final node carries the lookup map and baseline/version fields.
    role_lookup=[]
    if isinstance(terminal,dict):
        role_lookup=terminal.get('role_lookup_data',[])
    elif sets:
        last=sets[-1][-1]
        role_lookup=last.get('role_lookup_data',[]) if isinstance(last,dict) else []
    metadata=(role_lookup[-1] if role_lookup and isinstance(role_lookup[-1],dict) else {})
    baseline=metadata.get('start_value')
    if baseline is None:baseline=root.get('start_value')
    return {'sets':sets,'expected':expected,'role_lookup':role_lookup,'metadata':metadata,'baseline':baseline}

def load():
    if not INVENTORY.is_file():raise FileNotFoundError(f'FMF member inventory missing: {INVENTORY}')
    inventory=json.loads(INVENTORY.read_text(encoding='utf-8'))
    archive_record=next((x for x in inventory['archive_records'] if x['archive']==ARCHIVE_REL),None)
    if not archive_record or archive_record.get('sha256')!=EXPECTED_ARCHIVE_SHA256:
        raise ValueError('inventory does not attest the expected simatch.fmf source archive')
    source_members={}
    for row in inventory['members']:
        if row.get('source_archive')!=ARCHIVE_REL:continue
        rel=row.get('workspace_sample')
        if not rel:continue
        sample=ROOT/'fm27game_import'/rel
        raw=sample.read_bytes()
        digest=sha256(raw)
        if digest!=row.get('sha256'):raise ValueError(f'member SHA-256 mismatch for {row.get("member_path")}: {digest}')
        source_members[row['member_path']]=raw
    if len(source_members)<198:raise ValueError(f'expected extracted archive member payloads; only found {len(source_members)}')
    models,configs=get_models(source_members)
    def table(member):
        if member not in source_members:raise KeyError(f'missing verified simatch member {member}')
        raw=source_members[member]
        return parse_member(raw),sha256(raw),len(raw)
    ratings,rhash,rbytes=table('simatch/player_ratings_data.jsb')
    momentum,mhash,mbytes=table('simatch/momentum_weightings_data.jsb')
    oop_attr,ahash,abytes=table('simatch/oop_attributes_scoring.jsb')
    oop_pitch,phash,pbytes=table('simatch/oop_pitch_proximity_scores.jsb')
    return {'archive_path':ARCHIVE_REL,'archive_sha256':archive_record['sha256'],'archive_member_count':archive_record['member_count'],
      'models':models,'configs':configs,'members':source_members,'ratings':rating_tables(ratings),
      'rating_doc':ratings,'rating_sha256':rhash,'rating_bytes':rbytes,
      'momentum_doc':momentum,'momentum_sha256':mhash,'momentum_bytes':mbytes,
      'oop_attr_doc':oop_attr,'oop_attr_sha256':ahash,'oop_attr_bytes':abytes,
      'oop_pitch_doc':oop_pitch,'oop_pitch_sha256':phash,'oop_pitch_bytes':pbytes}

def select_model(data,shot_type:str,version:str='latest'):
    versions=sorted({v for v,t in data['models']})
    chosen=versions[-1] if version=='latest' else version
    try:return chosen,data['models'][(chosen,shot_type)]
    except KeyError:raise KeyError(f'no model for version={chosen!r}, shot_type={shot_type!r}; versions={versions}')

def model_features(model):
    coeff=model.get('coefficients',{})
    if not isinstance(coeff,dict):raise ValueError('expected coefficient object')
    out={k:v for k,v in coeff.items() if isinstance(v,(int,float))}
    metadata={'coefficients','intercept','shot_type','version_number','version_major','version_minor','version_release','version_year','_folder','_member_path','_sha256','_byte_length'}
    # JSB stores one coefficient under the nested `coefficients` object and
    # the remaining feature coefficients as sibling scalar fields.
    out.update({k:v for k,v in model.items() if k not in metadata and isinstance(v,(int,float))})
    if 'intercept' in model:out['intercept']=model['intercept']
    return out

def predict_xg(data,shot_type,features,version='latest',scale=100_000_000):
    chosen,model=select_model(data,shot_type,version);weights=model_features(model)
    required=set(weights)-{'intercept'};missing=sorted(required-set(features))
    if missing:raise KeyError('missing normalized features: '+', '.join(missing))
    extras=sorted(set(features)-required)
    terms={name:float(weight)*float(features[name]) for name,weight in weights.items() if name!='intercept'}
    raw_sum=float(weights.get('intercept',0))+sum(terms.values())
    scaled=raw_sum/scale
    return {'version_folder':chosen,'shot_type':shot_type,'model_member':model['_member_path'],'model_sha256':model['_sha256'],
      'feature_terms_raw':terms,'intercept_raw':weights.get('intercept',0),'linear_sum_raw':raw_sum,
      'coefficient_scale_assumption':scale,'linear_sum_scaled_assumption':scaled,
      'logistic_probability_assumption':sigmoid(scaled),'missing_features':missing,'ignored_extra_features':extras,
      'warning':'The raw dot product is reproducible from supplied normalized inputs and archived integer coefficients. Scale and logistic sigmoid are hypotheses, not proven runtime semantics.'}

def rating_delta(data,set_index,events,multiplier_name=None,direction='positive'):
    sets=data['ratings']['sets']
    if not 0<=set_index<len(sets):raise IndexError(f'rating set index must be 0..{len(sets)-1}')
    entries={x.get('name'):x.get('value') for x in sets[set_index] if isinstance(x,dict)}
    unknown=sorted(set(events)-set(entries))
    if unknown:raise KeyError('unknown rating coefficient(s): '+', '.join(unknown))
    terms={name:float(entries[name])*float(count) for name,count in events.items()}
    raw=sum(terms.values());mult=1.0
    if multiplier_name is not None:
        rec=next((x for x in data['ratings']['expected'] if x.get('name')==multiplier_name),None)
        if rec is None:raise KeyError(f'unknown expected-score multiplier: {multiplier_name}')
        if direction not in ('positive','negative'):raise ValueError('direction must be positive/negative')
        key=direction+'_multiplier';mult=float(rec[key])/1000.0
    return {'coefficient_set_index':set_index,'baseline':data['ratings']['baseline'],'event_terms_raw':terms,
      'raw_delta':raw,'expected_score_multiplier':mult,'multiplied_delta':raw*mult,
      'warning':'Coefficient arithmetic uses the chosen set and supplied event counts. Set-to-role mapping, runtime event order, rounding and baseline scaling are not established.'}

def momentum_increment(data,event,zone,third):
    rows=data['momentum_doc'].get('values',[])
    matches=[x for x in rows if x.get('CBE_EVENT_TYPE')==event and x.get('VERTICAL_ZONES')==zone and x.get('HORIZONTAL_THIRDS')==third]
    if len(matches)!=1:raise KeyError(f'expected one momentum row for {event}/{zone}/{third}, found {len(matches)}')
    return {'event':event,'zone':zone,'third':third,'configured_increment':matches[0]['MOMENTUM'],
      'warning':'Returns the table increment only; no accumulator decay, clamp or update order is modeled.'}

def summary(data):
    versions=sorted({v for v,t in data['models']})
    rt=data['ratings'];momentum=data['momentum_doc'].get('values',[])
    return {'archive_sha256':data['archive_sha256'],'archive_member_count':data['archive_member_count'],
      'xg_version_count':len(versions),'xg_version_folders':versions,'versioned_xg_model_count':len(data['models']),
      'config_xg_template_count':len(data['configs']),'total_xg_jsb_count':len(data['models'])+len(data['configs']),
      'shot_types':sorted({t for _,t in data['models']}),'rating_baseline':rt['baseline'],'rating_coefficient_set_count':len(rt['sets']),
      'rating_coefficients_per_set':sorted({len(x) for x in rt['sets']}),'expected_score_entries':len(rt['expected']),
      'role_lookup_entry_count':len(rt['role_lookup']),'momentum_row_count':len(momentum),
      'oop_attribute_top_keys':sorted(data['oop_attr_doc']),'oop_pitch_top_keys':sorted(data['oop_pitch_doc']),
      'source_members':{'player_ratings_data.jsb':{'sha256':data['rating_sha256'],'bytes':data['rating_bytes']},
       'momentum_weightings_data.jsb':{'sha256':data['momentum_sha256'],'bytes':data['momentum_bytes']},
       'oop_attributes_scoring.jsb':{'sha256':data['oop_attr_sha256'],'bytes':data['oop_attr_bytes']},
       'oop_pitch_proximity_scores.jsb':{'sha256':data['oop_pitch_sha256'],'bytes':data['oop_pitch_bytes']}}}

def selftest(data):
    s=summary(data)
    assert s['total_xg_jsb_count']==198 and s['versioned_xg_model_count']==187 and s['config_xg_template_count']==11
    assert s['xg_version_count']==17 and len(s['shot_types'])==11
    assert s['rating_baseline']==6700 and s['rating_coefficient_set_count']==30 and s['rating_coefficients_per_set']==[52]
    assert s['expected_score_entries']==11 and s['momentum_row_count']==48
    _,regular=select_model(data,'regular','27_0_1_42')
    assert regular['coefficients']['fraction_of_goal_visible']==-37694361
    assert regular['intercept']==-112102139
    # Exact table arithmetic fixtures sourced from archived values.
    goals=rating_delta(data,0,{'Goals':1,'Assists':1})
    assert goals['raw_delta']==900
    boosted=rating_delta(data,0,{'Goals':1,'Assists':1},'Exceed Significant with Win')
    assert boosted['multiplied_delta']==1080
    m=momentum_increment(data,'CBE_END_SHOT_GONE_IN','FINAL_SIXTH','CENTRAL_THIRD')
    assert m['configured_increment']==50
    _,regular=select_model(data,'regular','27_0_1_42')
    test_features={k:0.5 for k in model_features(regular) if k!='intercept'}
    xg=predict_xg(data,'regular',test_features,'27_0_1_42')
    assert xg['linear_sum_raw']==-94453847.0
    return {'summary':s,'rating_fixture':goals,'rating_multiplier_fixture':boosted,'momentum_fixture':m,'xg_fixture':xg}

def cli():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--selftest',action='store_true',help='verify archive, model counts and known table arithmetic')
    ap.add_argument('--summary',action='store_true',help='print source/model/table inventory')
    ap.add_argument('--xg',metavar='SHOT_TYPE',help='evaluate one coefficient model; features must be passed as --feature name=value')
    ap.add_argument('--version',default='latest',help='exact model folder (e.g. 27_0_1_42) or latest')
    ap.add_argument('--feature',action='append',default=[],help='normalized model input name=value (repeatable)')
    ap.add_argument('--rating-set',type=int,help='rating coefficient set index (0..29)')
    ap.add_argument('--event',action='append',default=[],help='rating event count NAME=COUNT (repeatable)')
    ap.add_argument('--multiplier',help='expected-score multiplier name')
    ap.add_argument('--direction',choices=['positive','negative'],default='positive')
    ap.add_argument('--momentum-event',help='momentum event key, e.g. CBE_END_SHOT_GONE_IN')
    ap.add_argument('--zone',help='momentum VERTICAL_ZONES value')
    ap.add_argument('--third',help='momentum HORIZONTAL_THIRDS value')
    a=ap.parse_args()
    try:
        data=load()
        if a.selftest:
            res=selftest(data);print(json.dumps({'SELFTEST_OK':True,**res},indent=2,ensure_ascii=False));return 0
        if a.summary or not any((a.xg,a.rating_set is not None,a.momentum_event)):
            print(json.dumps(summary(data),indent=2,ensure_ascii=False));return 0
        if a.xg:
            feats={}
            for item in a.feature:
                if '=' not in item:raise ValueError(f'feature must be name=value: {item}')
                k,v=item.split('=',1);feats[k]=float(v)
            print(json.dumps(predict_xg(data,a.xg,feats,a.version),indent=2,ensure_ascii=False))
        if a.rating_set is not None:
            events={}
            for item in a.event:
                if '=' not in item:raise ValueError(f'event must be name=count: {item}')
                k,v=item.rsplit('=',1);events[k]=float(v)
            print(json.dumps(rating_delta(data,a.rating_set,events,a.multiplier,a.direction),indent=2,ensure_ascii=False))
        if a.momentum_event:
            if not a.zone or not a.third:raise ValueError('--momentum-event requires --zone and --third')
            print(json.dumps(momentum_increment(data,a.momentum_event,a.zone,a.third),indent=2,ensure_ascii=False))
        return 0
    except (ValueError,KeyError,IndexError) as e:
        print(f'ERROR: {e}',file=sys.stderr);return 2
    except Exception as e:
        print(f'FATAL: {type(e).__name__}: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(cli())
