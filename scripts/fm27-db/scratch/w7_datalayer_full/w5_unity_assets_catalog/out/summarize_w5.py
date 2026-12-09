import json,collections,hashlib
from pathlib import Path
P=Path(__file__).resolve().parent
load=lambda n:json.loads((P/n).read_text(encoding='utf-8'))
t=load('asset_topology.json'); c=load('data_driven_objects.json'); cats=load('addressables_catalog.json')['catalogs']
objects=[o for b in t['bundles'] for cab in b['cabs'] if cab['kind']=='serialized_file' for o in cab['objects']]
t['totals']['cab_count']=sum(cab['kind']=='serialized_file' for b in t['bundles'] for cab in b['cabs'])
t['totals']['object_count']=len(objects); t['totals']['object_bytes']=sum(o['byte_size'] for o in objects)
t['totals']['class_ids']=dict(collections.Counter(str(o['class_id']) for o in objects))
t['totals']['type_names']=dict(collections.Counter(o['type'] for o in objects))
t['totals']['errors']=sum(b['status']!='ok' for b in t['bundles'])
(P/'asset_topology.json').write_text(json.dumps(t,ensure_ascii=False,indent=2)+chr(10),encoding='utf-8')
by_bundle=collections.Counter(x['bundle'] for x in c); field_counts=collections.Counter()
for x in c:
    if isinstance(x.get('value'),dict): field_counts.update(x['value'].keys())
config_map=[]
for x in c:
    val=x.get('value')
    if isinstance(val,dict): config_map.append({'bundle':x['bundle'],'cab':x['cab'],'path_id':x['path_id'],'class_id':x['class_id'],'name':x.get('name'),'fields':list(val.keys()),'payload_bytes':x['byte_size'],'decode_consumed':x['bytes_consumed'],'trailing_bytes':x['trailing_bytes']})
(P/'data_driven_object_field_index.json').write_text(json.dumps(config_map,ensure_ascii=False,indent=2)+chr(10),encoding='utf-8')
summary={'bundle_count':t['bundle_count'],'bundle_bytes':sum(x['size'] for x in t['bundles']),'cab_count':t['totals']['cab_count'],'resource_stream_count':sum(cab['kind']=='resource_stream' for b in t['bundles'] for cab in b['cabs']),'object_count':t['totals']['object_count'],'serialized_object_bytes':t['totals']['object_bytes'],'type_counts':t['totals']['type_names'],'class_id_counts':t['totals']['class_ids'],'bundle_count_by_root':dict(collections.Counter('AddrData' if x['path'].startswith('AddrData/') else 'aa/StandaloneWindows64' for x in t['bundles'])),'addressables_catalogs':[{'name':x['name'],'size':x['byte_length'],'sha256':x['sha256'],'bundle_locator_records':x['bundle_record_count'],'provider_classes':x['provider_classes'],'directory_entries':x['directory_entry_count']} for x in cats],'config_count':len(c),'config_class_counts':dict(collections.Counter(str(x['class_id']) for x in c)),'named_config_count':sum(bool(x.get('name')) for x in c),'strict_byte_accounting':{'consumed_equals_payload':sum(x['bytes_consumed']+x['trailing_bytes']==x['byte_size'] for x in c),'nonzero_trailing_objects':sum(x['trailing_bytes']!=0 for x in c),'decode_errors':sum('decode_error' in x for x in c)},'top_config_bundles':by_bundle.most_common(25),'most_common_top_level_fields':field_counts.most_common(60),'data_driven_json_sha256':hashlib.sha256((P/'data_driven_objects.json').read_bytes()).hexdigest(),'topology_json_sha256':hashlib.sha256((P/'asset_topology.json').read_bytes()).hexdigest()}
(P/'asset_scan_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+chr(10),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False,indent=2))
