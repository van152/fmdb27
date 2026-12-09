#!/usr/bin/env python3
"""Build a full metadata/USYM census and short confirmed-method listings."""
import json, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
GAME=Path(r'<game-root>/Football Manager 27')
sys.path.insert(0,str(ROOT/'lib'))
sys.path.insert(0,str(ROOT/'scripts'))
from il2cpp_v39 import UnityFrontend
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
f=UnityFrontend(GAME/'fm_Data/il2cpp_data/Metadata/global-metadata.dat',GAME/'GameAssembly.dll',GAME/'fm_Data/il2cpp_data/il2cpp.usym')
terms=('StarRating','AbilityRating','ScoutReport','ScoutRecommendation','PotentialRating','Knowledge','JPA','JPP','JudgingPlayer','JudgingPotential','Recommendation')
owner=f._owner
hits=[]
for mi,name in enumerate(f.methods):
 ty=f.types[owner[mi]] if mi in owner else None
 full=f.type_full_name(ty) if ty else ''
 matched=[q for q in terms if q.casefold() in name.casefold() or q.casefold() in full.casefold()]
 if matched:
  hits.append({'terms':matched,'method_index':mi,'method':name,'declaring_type':full,
    'assembly':f.md.image_of_type(ty['index']) if ty else '',
    'rva':('0x%X'%f.method_rva()[mi]) if mi in f.method_rva() else None})
star_types=[]
for ty in f.types:
 if ty['namespace']=='FM.UI' and ty['name'] in ('FMStarRatingSettings','FMStarRatingTemp'):
  star_types.append(f.type_record(ty))
listing=[]
for row in hits:
 if row['rva']:
  rv=int(row['rva'],16); off=f.pe.rva_to_offset(rv)
  if off is None: continue
  md=Cs(CS_ARCH_X86,CS_MODE_64)
  code=[]
  for ins in md.disasm(f.pe.data[off:off+64],rv):
   code.append({'rva':f'0x{ins.address:X}','bytes':ins.bytes.hex(),'instruction':f'{ins.mnemonic} {ins.op_str}'.strip()})
  sym=f.resolved_samples([row['method_index']],1)
  listing.append({'method':row,'source':sym,'disassembly_window_bytes':64,'instructions':code,
                  'warning':'64-byte window only; not a recovered function body or full disassembly.'})
catalog={
 'track':'t31_il2cpp_star_rating_and_scouting_error','build':'26797085',
 'metadata':f.md.source(),'gameassembly':f.pe.summary(),
 'usym':{'path':str(GAME/'fm_Data/il2cpp_data/il2cpp.usym'),'address_records':len(f.usym.addresses)},
 'method_name_census':{'terms':list(terms),'matched_method_count':len(hits),'methods':hits},
 'resolved_types':star_types,'disassembly_windows':listing,
 'runtime':{'live_process_read':False,'pid_requested':29412,'status':'not performed; no live sample claimed'},
 'findings':{
  'actual_FMStarRatingSettings_type_index':2273,
  'FMStarRatingSettings_method_indices_without_USYM_native_address':[21868,21869,21870],
  'FMStarRatingTemp_type_index':2423,
  'UI_widget_methods_have_RVAs':True,
  'scoring_and_scout_error_logic':'UNRESOLVED',
  'warning':'USYM provides symbol/source mappings, not function extents; overlapping RVA mappings or missing addresses must not be treated as separate function starts. A matching name is not proof of score semantics.'
 }}
(HERE/'il2cpp_star_rating_catalog.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('types',len(star_types),'name/method hits',len(hits),'disassembly windows',len(listing))
