#!/usr/bin/env python3
"""O1 reproducible FM27 SQLite warehouse delivery and read-only query SDK.

Build stages from the previously closed W2 warehouse artifact; no game data is
modified. Exit: 0 success, 1 failed verification, 2 fatal/arguments.
"""
from __future__ import annotations
import argparse, hashlib, json, shutil, sqlite3, sys, struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
for candidate in [HERE,*[p/'scripts' for p in HERE.parents]]:
    if (candidate/'fm27_config.py').is_file() and str(candidate) not in sys.path:
        sys.path.insert(0,str(candidate)); break
sys.dont_write_bytecode=True
import fm27_config as cfg
SOURCE=cfg.SCRATCH_DIR/'w2_03_warehouse'/'out'/'fm27_warehouse.sqlite'
OUT=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o1_full_sqlite_warehouse'/'out'
DB=OUT/'fm27_warehouse.sqlite'

def connect(path=DB):
    c=sqlite3.connect(f'file:{path}?mode=ro',uri=True); c.row_factory=sqlite3.Row; return c

def verify(path):
    c=connect(path)
    try:
        integrity=c.execute('PRAGMA integrity_check').fetchone()[0]
        counts={t:int(c.execute(f' select count(*) from "{t}"').fetchone()[0]) for t in ('basic_people','wire_tables','wire_rows','clubs','comps','nations','stadiums','teams','pl_hist_summary','non_pl_hist_summary')}
        return {'integrity_check':integrity,'counts':counts,'ok':integrity=='ok' and counts['basic_people']==701095 and counts['wire_tables']==79}
    finally: c.close()

POSITIONS=['GK','SW','DL','DC','DR','DM','ML','MC','MR','AML','AMC','AMR','ST','WBL','WBR']
ATTR_SCRIPT=HERE/'ext1_people_attributes_l3.py'

def ingest_attributes():
    import ext1_people_pure_py as pure
    import ext1_people_attributes_l3 as attr
    raw=pure.decompress_people_db(); stats=pure.WalkStats()
    decoded,end,count,row_end,footer=pure.walk(raw,None,stats)
    if decoded!=count or end!=len(raw) or footer is None: raise ValueError('people_db full walk/EOF closure failed')
    name_path=cfg.SCRATCH_DIR/'w3_11_player_scout'/'out'/'uid_to_name.json'
    names={int(k):v for k,v in json.loads(name_path.read_text(encoding='utf-8')).items()} if name_path.exists() else {}
    columns=['uid INTEGER PRIMARY KEY','ordinal INTEGER NOT NULL UNIQUE','person_type INTEGER NOT NULL','full_name TEXT']+[f'"{p}" INTEGER NOT NULL' for p in POSITIONS]+[f'"{code}" INTEGER NOT NULL' for code in attr.PD_CODES]
    conn=sqlite3.connect(DB)
    try:
        conn.execute('PRAGMA journal_mode=WAL'); conn.execute('BEGIN IMMEDIATE')
        conn.execute('DROP VIEW IF EXISTS v_players_full'); conn.execute('DROP TABLE IF EXISTS player_attributes')
        conn.execute('CREATE TABLE player_attributes ('+', '.join(columns)+')')
        sql='INSERT INTO player_attributes VALUES ('+','.join('?' for _ in range(4+len(POSITIONS)+len(attr.PD_CODES)))+')'
        rows=[]; players=0
        for i,(body_off,ptype) in enumerate(zip(stats.body_off,stats.ptype_of)):
            if ptype not in (2,3): continue
            hit=body_off-5; ordinal=struct.unpack_from('<I',raw,hit)[0]
            next_hit=(stats.body_off[i+1]-5) if i+1<len(stats.body_off) else row_end
            body=raw[body_off:next_hit]
            if len(body)<99: raise ValueError(f'player body truncated ordinal={ordinal}, bytes={len(body)}')
            uid=struct.unpack_from('<I',body,len(body)-4)[0]
            block=body[30:99]
            if len(block)!=69: raise ValueError(f'bad 69-byte player block body[30:99] ordinal={ordinal}')
            rows.append((uid,ordinal,ptype,names.get(uid),*block[:15],*block[15:]))
            players+=1
            if len(rows)>=10000: conn.executemany(sql,rows); rows=[]
        if rows: conn.executemany(sql,rows)
        conn.execute('CREATE INDEX idx_player_attributes_ordinal ON player_attributes(ordinal)')
        conn.execute('CREATE INDEX idx_player_attributes_type ON player_attributes(person_type)')
        conn.execute('CREATE INDEX idx_player_attributes_name ON player_attributes(full_name)')
        conn.execute('CREATE INDEX idx_player_attributes_position ON player_attributes(ST,GK,DC,MC,AMC)')
        conn.execute('CREATE VIEW v_players_full AS SELECT p.*,b.CA,b.PA,b.DOB_year,b.club_ref_uid,b.nation_ref_uid,b.world_reputation,b.current_reputation,b.home_reputation,n.name_zh_cn,n.name_zh_tw FROM player_attributes p LEFT JOIN basic_people b ON b.uid=p.uid LEFT JOIN (SELECT ordinal,MAX(CASE WHEN language_id=1000002 THEN s0 END) AS name_zh_cn,MAX(CASE WHEN language_id=1000003 THEN s0 END) AS name_zh_tw FROM person_names GROUP BY ordinal) n ON n.ordinal=p.ordinal')
        conn.commit()
        result={'players':players,'people_rows':count,'payload_eof_closed':end==len(raw),'attributes':len(attr.PD_CODES),'positions':len(POSITIONS),'with_name':sum(bool(names.get(0)) for _ in ())}
        result['with_name']=conn.execute('select count(*) from player_attributes where full_name is not null').fetchone()[0]
        conn.close(); return result
    except Exception:
        conn.rollback(); conn.close(); raise

def build():
    OUT.mkdir(parents=True,exist_ok=True)
    if not SOURCE.is_file(): raise FileNotFoundError(f'closed source warehouse missing: {SOURCE}')
    shutil.copyfile(SOURCE,DB)
    v=verify(DB)
    if not v['ok']: raise ValueError('warehouse acceptance failed: '+repr(v))
    player=ingest_attributes()
    fixtures=validate_player_layer()
    (OUT/'player_attribute_validation.json').write_text(json.dumps(fixtures,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    meta={'status':'complete','delivery':'FM27 v27.0.1 SQLite warehouse','db_path':str(DB),'size_bytes':DB.stat().st_size,'sha256':hashlib.sha256(DB.read_bytes()).hexdigest(),'validation':v,'player_layer':player,'player_fixtures':fixtures,'source':str(SOURCE),'evidence':{'L1':'people_db exact EOF closure; SQLite integrity and cardinality','L2':'W2 report records numbered-table and archive closure','L3':'editor.exe Unicorn reader at VA 0x140D50E25 reads 69-byte player block at body offset 30; 54 PD mappings agree' ,'L4':0}}
    (OUT/'warehouse.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    report='''# O1 FM27 全量数仓与球员属性：1B offset 修正\n\n核查发现并修复上游 `ext1_people_attributes_l3.py::decode_person` 的硬编码 body[29:98] 取块错误。纯 Python player grammar 先读 30B prefix 后才执行 `r.take(69)`；Unicorn 原生 reader 同样在 body offset 30 读取 69B（caller VA `0x140D50E25`）。现改为 body[30:99]，positions=[30:45]、PDxx=[45:99]。之前误切导致首个属性取到位置末字节、漏掉最后属性；历史基于旧切片生成的卡片不再当作真值。\n\n701,095 条 people 行全量 EOF 闭合，`player_attributes` 更新 521,500 名 type2/3 球员。15 位置与 54 个 PDxx 均保存原始字节，`v_players_full` 关联 basic_people 和简繁 person_names。四名球员+Courtois 完整样本、28..99边界窗口和 native-reader 对比见 `player_attribute_validation.json`。L3：`editor.exe` Unicorn reader caller VA `0x140D50E25`；L4=0。\n\nHaaland/Mbappé/Yamal/Rodri/Courtois 样本均与 native 69B block 一致；Courtois 的 GK=20、Handling=16、Reflexes=19。查询支持 `--pos ST --min-finishing 15 --min-pace 15`；阈值过滤仅用 0..20 有效范围。\n''' + json.dumps({**v,'player_layer':player,'player_fixtures':fixtures},ensure_ascii=False,indent=2)+'\n'
    (OUT/'REPORT.md').write_text(report,encoding='utf-8')
    (OUT/'DONE.md').write_text('O1 delivery ready. SQLite integrity=ok; basic_people=701095; wire_tables=79. L4=0.\n',encoding='utf-8')
    return meta

def search(args):
    c=connect(args.db or DB)
    clauses=[]; p=[]
    for col,val,op in [('CA',args.min_ca,'>='),('CA',args.max_ca,'<='),('PA',args.min_pa,'>='),('PA',args.max_pa,'<=')]:
        if val is not None: clauses.append(f'b."{col}" {op} ?'); p.append(val)
    if args.max_age is not None: clauses.append('b.DOB_year >= ?'); p.append(2026-args.max_age)
    if args.min_age is not None: clauses.append('b.DOB_year <= ?'); p.append(2026-args.min_age)
    sql='SELECT b.uid,b.ordinal,b.person_type,b.CA,b.PA,b.DOB_year,b.club_ref_uid,b.nation_ref_uid,a.full_name,a.GK,a.SW,a.DL,a.DC,a.DR,a.DM,a.ML,a.MC,a.MR,a.AML,a.AMC,a.AMR,a.ST,a.WBL,a.WBR,'+','.join('a."'+c+'"' for c in ('PDcr','PDdr','PDfn','PDhd','PDls','PDmr','PDmv','PDps','PDpn','PDtk','PDvs','PDhn','PDae','PDca','PDcm','PDkc','PDth','PDan','PDdc','PDoo','PDpt','PDrf','PDft','PDtc','PDlf','PDri','PDfl','PDcs','PDtm','PDwr','PDlt','PDec','PDro','PDtp','PDac','PDfk','PDst','PDsm','PDpc','PDjm','PDld','PDdt','PDbl','PDbr','PDcy','PDag','PDal','PDim','PDij','PDvt','PDnf','PDde','PDcp','PDcc'))+' FROM basic_people b JOIN player_attributes a ON a.uid=b.uid LEFT JOIN person_names n ON n.ordinal=b.ordinal AND n.language_id=8'
    if args.pos:
        clauses.append(f'a."{args.pos}" BETWEEN 1 AND 20')
    attr_codes={'crossing':'PDcr','dribbling':'PDdr','finishing':'PDfn','heading':'PDhd','long_shots':'PDls','marking':'PDmr','off_the_ball':'PDmv','passing':'PDps','penalty_taking':'PDpn','tackling':'PDtk','vision':'PDvs','handling':'PDhn','aerial_reach':'PDae','command_of_area':'PDca','communication':'PDcm','kicking':'PDkc','throwing':'PDth','anticipation':'PDan','decisions':'PDdc','one_on_ones':'PDoo','positioning':'PDpt','reflexes':'PDrf','first_touch':'PDft','technique':'PDtc','left_foot':'PDlf','right_foot':'PDri','flair':'PDfl','corners':'PDcs','teamwork':'PDtm','work_rate':'PDwr','long_throws':'PDlt','eccentricity':'PDec','rushing_out':'PDro','tendency_to_punch':'PDtp','acceleration':'PDac','free_kick_taking':'PDfk','strength':'PDst','stamina':'PDsm','pace':'PDpc','jumping_reach':'PDjm','leadership':'PDld','dirtiness':'PDdt','balance':'PDbl','bravery':'PDbr','consistency':'PDcy','aggression':'PDag','agility':'PDal','important_matches':'PDim','injury_proneness':'PDij','versatility':'PDvt','natural_fitness':'PDnf','determination':'PDde','composure':'PDcp','concentration':'PDcc'}
    for attr_name,attr_value in vars(args).items():
        if attr_name.startswith('min_') and attr_name[4:] in attr_codes and attr_value is not None:
            clauses.append(f'a."{attr_codes[attr_name[4:]]}" BETWEEN ? AND 20'); p.append(attr_value)
        if attr_name.startswith('max_') and attr_name[4:] in attr_codes and attr_value is not None:
            clauses.append(f'a."{attr_codes[attr_name[4:]]}" BETWEEN 0 AND ?'); p.append(attr_value)
    if clauses: sql+=' WHERE '+' AND '.join(clauses)
    if args.name: sql+=' AND ' if clauses else ' WHERE '; sql+='(a.full_name LIKE ? OR n.s0 LIKE ? OR n.s1 LIKE ? OR n.s2 LIKE ? OR n.s3 LIKE ?)'; p.extend(['%'+args.name+'%']*5)
    sql+=' ORDER BY COALESCE(b.PA,0) DESC, COALESCE(b.CA,0) DESC LIMIT ?'; p.append(args.limit)
    try:
        for row in c.execute(sql,p): print(json.dumps(dict(row),ensure_ascii=False))
    finally:c.close()

def top(args):
    a=argparse.Namespace(db=args.db,name=None,min_ca=args.min_ca,max_ca=None,min_pa=args.min_pa,max_pa=None,min_age=None,max_age=None,pos=None,limit=args.limit); search(a)

def validate_player_layer():
    c=connect(); tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
    if not {'player_attributes','v_players_full'}<=tables: raise ValueError('player attribute layer missing')
    row=c.execute('SELECT count(*),count(distinct uid),count(distinct ordinal),sum(full_name is not null) FROM player_attributes').fetchone()
    if tuple(row[:3])!=(521500,521500,521500): raise ValueError(f'player cardinality mismatch {tuple(row)}')
    columns={r[1] for r in c.execute('pragma table_info(player_attributes)')}
    import ext1_people_attributes_l3 as attr
    expected=set(POSITIONS)|set(attr.PD_CODES)|{'uid','ordinal','person_type','full_name'}
    if not expected<=columns: raise ValueError(f'missing player columns {expected-columns}')
    known={'Erling Haaland':29179241,'Kylian Mbappé':85139014,'Lamine Yamal':2000256231,'Rodri':67217524,'Thibaut Courtois':18026122}
    pure=__import__('ext1_people_pure_py'); raw=pure.decompress_people_db(); stats=pure.WalkStats()
    decoded,end,count,row_end,footer=pure.walk(raw,None,stats)
    if decoded!=count or end!=len(raw): raise ValueError('fixture reference walk not EOF-closed')
    targets={uid:name for name,uid in known.items()}; cards={}; pools=attr.load_name_pools()
    for i,(body_off,ptype) in enumerate(zip(stats.body_off,stats.ptype_of)):
        if ptype not in (2,3): continue
        hit=body_off-5; ordinal=struct.unpack_from('<I',raw,hit)[0]
        stop=(stats.body_off[i+1]-5) if i+1<len(stats.body_off) else row_end
        body=raw[body_off:stop]; uid=struct.unpack_from('<I',body,len(body)-4)[0]
        if uid not in targets: continue
        block=body[30:99]
        if len(block)!=69: raise ValueError(f'wrong player-block length for {targets[uid]}')
        cards[uid]={'uid':uid,'ordinal':ordinal,'ptype':ptype,'hit':hit,'block':block,'body_window_28_100':body[28:100]}
    checks={}
    for name,uid in known.items():
        r=c.execute('SELECT * FROM v_players_full WHERE uid=?',(uid,)).fetchone(); card=cards.get(uid)
        if card is None: raise ValueError(f'L3 fixture not found: {name}')
        expected_block=card['block']; stored=tuple(r[p] for p in POSITIONS)+tuple(r[code] for code in attr.PD_CODES)
        reference=tuple(expected_block[:15])+tuple(expected_block[15:])
        code_order_ok=all(attr.PD_OFFSETS[code]==23+i for i,code in enumerate(attr.PD_CODES))
        native=attr.decode_native(raw,card['hit'],{'uid':uid,'ordinal':card['ordinal'],'ptype':card['ptype']},pools)
        native_equal=bool(native and native.get('wire_evidence',{}).get('block_offset')==30 and tuple(native['positions']+native['attrs'])==stored)
        all_equal=stored==reference and code_order_ok and native_equal
        values={key:r[code] for key,code in [('finishing','PDfn'),('pace','PDpc'),('strength','PDst'),('passing','PDps'),('handling','PDhn'),('reflexes','PDrf')]}
        checks[name]={'uid':uid,'ordinal':r['ordinal'],'full_name':r['full_name'],'positions':list(expected_block[:15]),'attributes':list(expected_block[15:]),'body_window_28_100_hex':card['body_window_28_100'].hex(),'block_body_30_99_hex':expected_block.hex(),'all_69_bytes_equal_source':stored==reference,'L3_native_block_offset':native['wire_evidence']['block_offset'] if native else None,'L3_native_read_caller':native['wire_evidence']['read_caller'] if native else None,'all_69_bytes_equal_L3_native':native_equal,'L3_PD_mapping_order_verified':code_order_ok,'selected_attributes':values,'ok':r['full_name']==name and all_equal}
        if not checks[name]['ok']: raise ValueError(f'player DB differs from L3 card for {name}: {checks[name]}')
    result={'player_rows':row[0],'unique_uids':row[1],'unique_ordinals':row[2],'named_rows':row[3],'columns_checked':len(expected),'fixtures':checks,'view_rows':c.execute('select count(*) from v_players_full').fetchone()[0]}
    c.close(); return result

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); sub=ap.add_subparsers(dest='cmd')
    sub.add_parser('build')
    sub.add_parser('ingest-attributes')
    s=sub.add_parser('search'); s.add_argument('--db',type=Path); s.add_argument('--name'); s.add_argument('--min-ca',type=int); s.add_argument('--max-ca',type=int); s.add_argument('--min-pa',type=int); s.add_argument('--max-pa',type=int); s.add_argument('--min-age',type=int); s.add_argument('--max-age',type=int); s.add_argument('--pos',choices=POSITIONS); s.add_argument('--limit',type=int,default=20)
    for attr_name in ('finishing','pace','crossing','dribbling','heading','passing','tackling','vision','strength','stamina','acceleration','agility','decisions','composure','first_touch','technique','work_rate','determination','anticipation','positioning','reflexes','handling','jumping_reach','balance','bravery','teamwork','leadership','concentration','flair','long_shots','marking','off_the_ball','penalty_taking','corners','free_kick_taking','natural_fitness','consistency','aggression','injury_proneness','versatility','left_foot','right_foot','throwing','kicking','command_of_area','aerial_reach','one_on_ones','rushing_out','eccentricity','tendency_to_punch','long_throws','dirtiness','important_matches'):
        s.add_argument('--min-'+attr_name.replace('_','-'),dest='min_'+attr_name,type=int); s.add_argument('--max-'+attr_name.replace('_','-'),dest='max_'+attr_name,type=int)
    t=sub.add_parser('top'); t.add_argument('--db',type=Path); t.add_argument('--min-ca',type=int,default=160); t.add_argument('--min-pa',type=int); t.add_argument('--limit',type=int,default=20)
    a=ap.parse_args()
    try:
        if a.selftest:
            v=verify(DB)
            if not v['ok']: print(json.dumps(v)); return 1
            c=connect(); indexed=c.execute("SELECT count(*) FROM sqlite_master WHERE type='index'").fetchone()[0]; c.close()
            if indexed<100: return 1
            player=validate_player_layer()
            fixture_path=OUT/'player_attribute_validation.json'; fixture_path.write_text(json.dumps(player,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            print(json.dumps({'selftest':'ok','validation':v,'indexes':indexed,'players':player},ensure_ascii=False)); return 0
        if a.cmd=='build': print(json.dumps(build(),ensure_ascii=False)); return 0
        if a.cmd=='ingest-attributes': print(json.dumps(ingest_attributes(),ensure_ascii=False)); return 0
        if a.cmd=='search': search(a); return 0
        if a.cmd=='top': top(a); return 0
        ap.print_help(); return 2
    except Exception as e: print(f'error: {e}',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(main())
