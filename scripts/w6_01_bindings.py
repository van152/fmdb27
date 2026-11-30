"""W6-01 manually audited, callsite-scoped FM27 bindings; no offset fallback."""
import fm27_config as cfg

CLUB = 0x1408C9F00
CP = 0x1408ED8B0
CONT = 0x140A69B90
TP = 0x140A8AB50
ALT = 0x140A66E40
ALT_CHILD = 0x140A8F6B0
FIN = 0x14115AE40
FP = 0x14115FE40
FG = 0x14115F350
STAD = 0x140EC4910
SP = 0x140EC95F0
SG = 0x140EC6A50
DATE = 0x1408A0670
SIDE = 0x141B1C1E0
FLUSH = 0x140DCA3D0


def rule(code, en, zh, typ, storage, reader, returns, handler, detail, rlines=(), plines=(), **kwargs):
    return dict(fourcc=code, english_name=en, chinese_name=zh, value_type=typ, storage_path=storage,
                reader=reader, returns=returns if isinstance(returns, tuple) else (returns,), handler=handler,
                detail=detail, rlines=rlines, plines=plines, **kwargs)


def part(code, en, zh, typ, off, length, storage, handler, plines, mask=None, **more):
    return dict(fourcc=code, english_name=en, chinese_name=zh, value_type=typ, byte_offset=off,
                byte_width=length, storage_path=storage, handler=handler, plines=plines, mask=mask, **more)


# Canonical server flag 0. Explicit archive/selector mirrors are listed below.
CLUB0 = {
    '0/9': rule('Wrep', 'World Reputation', '世界声望', 'i16', 'CLUB+0x166', CLUB, 0x1408CA218, CP,
        'Reader v21 points to this+358. Wrep audit string world_reputation and signed read/WORD store distinguish it from Crep (first TEAM). TCrp conditionally aliases the same CLUB word then forwards to TEAM.',
        (291,324), (3186,3193,3202), aliases=['TCrp'], label_source='editor.exe audit key world_reputation'),
    '0/13/0/0': rule('Ccba', 'Balance', '俱乐部账户余额', 'i32', '*(CLUB+0x150)+0x0c', FIN, 0x14115AE6D, FP,
        'CLUB slot17 subtype 0 stores CLUB_FINANCE_BASE at +336; virtual read slot 4 writes +12. CLUB slot2 routes Ccba via finance slot 3; non-runtime finance arm writes +12 after applying its validation.',
        (11,), (235,289), parent_chain=[(CLUB,538,544),(CP,2351,2356),(CP,8800,8802)], getter=FG),
    '0/19': rule('TCng', 'Team Container +184 Property', '球队容器 +184 属性', 'u8', 'TEAM_CONTAINER+0xb8', CONT, 0x140A69DC9, TP,
        'TCng setter writes byte +184 only; this archive read spans both +184 and +185. Only the low byte is verified. No public label/domain is assumed.', (240,263), (1511,1513),
        status='held', slices=[part('TCng','Team Container +184 Property','球队容器 +184 属性','u8',0,1,'TEAM_CONTAINER+0xb8',TP,(1511,1513),label_source='neutral storage label; no public display label')]),
    '0/26': rule('Calt','Alternative Stadiums','备用球场列表','u16_count','*(TEAM_CONTAINER+0xa8) pointer vector',FLUSH,0x140DCA3F3,ALT,
        'The u16 count read via 0x140a69b90 sizes the +168 pointer vector of 40-byte ALTERNATIVE_STADIUM objects. Calt indexes/deletes/clears that exact vector. Calt also exists in unrelated XML scopes; use club.xml only.',
        (9,), (1127,1197,1199,1256), outer=(CONT,1016), outer_call=0x140A6AA5D, parent_chain=[(TP,1677,1681),(CONT,1062,1070),(CONT,1177,1191)]),
}

# Packed finance reads. The parent stays held unless every byte/bit is resolved.
FIN_PARTS = {
    '0/13/0/2': (49,3,[
        ('Chaf','Rich Benefactor Increases Starting Finances','富有资助者增加初始资金','bool8',0,1,(68,69),None),
        ('Csdl','Finance Base Byte +50','财务基类字节 +50','i8',1,1,(50,51),None),
        ('Cpfa','Transfer Embargo Type','转会禁令类型','i8',2,1,(41,43),None),
        ('Cadm','In Administration','进入破产托管','bool',2,1,(220,227),2),
    ],0x14115AE9A,13,'Cpfa writes the entire byte; Cadm is an overlapping boolean view, not an additional byte.'),
    '0/13/0/3': (36,13,[
        ('Cesd','Transfer Embargo Start Date','转会禁令开始日期','fmdate32',0,4,(178,214),None),
        ('Ceed','Transfer Embargo End Date','转会禁令结束日期','fmdate32',4,4,(141,177),None),
        ('Cead','Transfer Embargo Appeal Date','转会禁令上诉日期','fmdate32',8,4,(104,140),None),
        ('CteA','Transfer Embargo Age Restriction','转会禁令年龄限制','i8',12,1,(55,56),None),
    ],0x14115AEB0,14,'Three low-word day/month + high-word year packed dates followed by an age byte.'),
    '0/13/0/5': (16,20,[
        ('Cmtp','Average Match Ticket Price','平均单场票价','f32',0,4,(89,90),None),
        ('Casp','Average Season Ticket Price','平均季票价格','f32',4,4,(230,232),None),
    ],0x14115AED8,16,'Only +16/+20 have direct scoped properties here. Reader clamps +16 and normalizes +24/+28; +24/+28/+32 are not assigned by analogy.'),
}
for path,(base,width,parts,ret,line,detail) in FIN_PARTS.items():
    CLUB0[path] = rule(None,None,None,f'raw{width}',f'*(CLUB+0x150)+0x{base:x}',FIN,ret,FP,detail,
        (line,),(), status='held', parent_chain=[(CLUB,538,544),(CP,2351,2356)], getter=FG,
        slices=[part(c,en,zh,t,off,n,f'*(CLUB+0x150)+0x{base+off:x}',FP,ln,mask,
                     **({'label_source':'neutral storage label; no public display label'} if c=='Csdl' else {}))
                for c,en,zh,t,off,n,ln,mask in parts])

CLUB0['0/5'] = rule(None,None,None,'raw6','CLUB+0x160..0x165',CLUB,0x1408CA0D7,CP,
    'Archive sends a six-byte block into CLUB+352. Only explicitly tracked setter masks are emitted. Do not infer fields by adjacent flags/bytes.',(231,250),(),status='held',slices=[
        part('Csot','Stop Outside Takeovers','阻止外部收购','bool',0,4,'CLUB+0x160',CP,(3224,3227),2),
        part('CiCa','Licensed Short Name Flag','许可短名标志','bool',0,4,'CLUB+0x160',CP,(6360,6368),4,
             label_source='private flag; gates Csnm replacement in the Csnm arm'),
        part('Cull','Legacy Inverted Flag (bit 17)','旧版反向标志（位 17）','bool',0,4,'CLUB+0x160',CP,(2939,2949),0x20000,invert=True,
             label_source='neutral bit label; no public display label'),
        part('CIns','Is Institute','是否为学院机构','bool',0,4,'CLUB+0x160',CP,(7801,7811),0x400),
        part('CASt','Is All-Star Club','是否为全明星俱乐部','bool',0,4,'CLUB+0x160',CP,(8515,8527),0x100),
        part('CnCV','No Supporter Objectives','无球迷目标','bool',0,4,'CLUB+0x160',CP,(6457,6465),0x1000000),
    ])

STAD0 = {
    '0/4': rule('Sowi','Owner','球场所有者','ordinal32:club','STADIUM+0x90',STAD,0x140EC49C2,SP,
        'Four-byte temporary zero-extends to +144; Sowi calls the reference setter on +144. Slot18 0x140ec5390 resolves via archive table pointer a3[2] (CLUB), verified against club ordinals, not UIDs.',
        (55,57),(407,408),parent_chain=[(0x140EC5390,101,102)]),
    '0/22': rule(None,None,None,'u8','STADIUM+0xb5',STAD,0x140EC4C33,SP,
        'Private Snft dispatch writes the exact byte. Kept held because the public name/enum is not established.',(120,),(428,440),status='held', verified_private_fourcc='Snft'),
    '0/28': rule('Ssds','Stadium Sides','球场看台','presence_u8','*(STADIUM+0x20) STADIUM_SIDE_LIST',STAD,0x140EC4D22,SP,
        'Tag exactly 1 allocates the 68-byte STADIUM_SIDE_LIST at +32 and reads it via 0x141b1c1e0. Ssds wraps the same object; this is the wire presence flag for the list, not a side count or an independent editable property.',
        (146,154),(641,648),parent_chain=[(0x1415ED270,36,40),(0x140ECC5E0,7,9)]),
    '0/64': rule('SplR','Date Pitch Last Relaid','上次重铺草皮日期','fmdate32','STADIUM+0x28',DATE,0x1408A0698,SP,
        'Reader parent passes +40 and SplR setter writes +40 via packed date converter. Actual handler is uppercase R; schema-facing Splr is not substituted for it. FM24 t79 independently documents this exact case mismatch.',
        (10,),(410,413),outer=(STAD,161),outer_call=0x140EC4D93, aliases=['Splr'],label_source='stadium.xml Splr display label; actual binary dispatch SplR (also FM24 t79 §2.3)'),
}
STAD0['0/14'] = rule(None,None,None,'u8','STADIUM+0xab',STAD,0x140EC4B39,SP,
    'Explicit bit(s) only; residual bits remain held.',(94,),(),status='held',slices=[
        part('Sext','Extinct','已停用','bool',0,1,'STADIUM+0xab',SP,(350,352),1),
        part('Sitg','Is Training Ground','是否为训练基地','bool',0,1,'STADIUM+0xab',SP,(359,362),4),
        part('Sovl','Stadium Flags Bit 5','球场标志位 5','bool',0,1,'STADIUM+0xab',SP,(399,405),32,label_source='neutral bit label; no public display label'),
        part('Sdah','Has Digital Ad Hoarding','有电子广告板','bool',0,1,'STADIUM+0xab',SP,(71,78),64),
    ])
STAD0['0/70'] = rule(None,None,None,'u16','STADIUM+0xb6',STAD,0x140EC4DFC,SP,
    'Two-byte common word, with explicit setter masks and reader string gate. Unknown bits remain held; Snew is an editor-time setter for the name-presence bit, not a separate row slot.',(176,180),(),status='held',slices=[
        part('Scov','Is Covered','有顶棚','bool',0,2,'STADIUM+0xb6',SP,(118,133),1),
        part('Sush','Has Undersoil Heating','有地热系统','bool',0,2,'STADIUM+0xb6',SP,(516,530),2),
        part('Snew','New Stadium / Inline Name Flag','新球场／内联名称标志','bool',0,2,'STADIUM+0xb6',SP,(421,426),16),
        part('Srrf','Retractable Roof','可伸缩屋顶','bool',0,2,'STADIUM+0xb6',SP,(599,604),64),
        part('Nucf','Not Used In Continental Final','不用于洲际决赛','bool',0,2,'STADIUM+0xb6',SP,(150,156),128),
        part('Wucf','Stadium Flags Bit 11','球场标志位 11','bool',0,2,'STADIUM+0xb6',SP,(540,545),2048,label_source='neutral bit label; no public display label'),
    ])

# No member destination: writer serializes a constant, reader uses stack only.
CLUB0['0/14/*/0'] = rule(None,'Other-income record revision','其他收入记录版次','u8','archive temporary; CLUB_OTHER_INCOME',CLUB,0x1408CAA46,None,
    'Reader stores only in stack v148; compares to 2 to select byte/word transfer at +16. Writer emits a PE constant, not an object member.',
    (759,852), status='internal_persisted_field', parent_chain=[(0x1408CC5C0,214,216),(0x1408ED560,18,138)],
    constant=(0x141D09EAF,2,0x1408CC9F5), negative_evidence='No receiver offset: complete leaf setter 0x1408ed560 only operates on element members; Coin routes to that leaf. The writer reads a static byte and reader never stores the revision.')
CLUB0['0/15/*/0'] = rule(None,'Regional-division record revision byte','地区联赛记录版次字节','u8','archive temporary; CLUB_REGIONAL_DIVISION',CLUB,0x1408CB345,None,
    'Reader places the byte in stack v148 then advances to +10, +0, +8. Writer emits a PE constant, not an object member.',
    (1201,1234), status='internal_persisted_field',parent_chain=[(0x1408CC5C0,281,283),(CP,4261,4327)],
    constant=(0x141D09EB0,1,0x1408CCC4D), negative_evidence='Crdl list setter operates on the member object; competition/year/level have distinct destinations, but this byte has none. Writer reads a static byte and reader discards the temporary.')

CLUB_CLIENT = {'0/1':'0/1','0/5':'0/5','0/8':'0/18','0/9':'0/19'}
CLUB_12 = {'12/2':'0/1','12/6':'0/5','12/10':'0/9','12/11':'0/10','12/12':'0/11',
           '12/13':'0/12','12/13/*/0':'0/12/*/0','12/14':'0/13','12/17':'0/16','12/19':'0/18','12/20':'0/19'}
for p in ('0/13/0/0','0/13/0/1','0/13/0/2','0/13/0/3','0/13/0/4','0/13/0/5','0/13/1/0'):
    CLUB_12[p.replace('0/13','12/14',1)] = p
for raw,count in ((14,11),(15,4)):
    for f in range(count):
        CLUB_12[f'12/{raw+1}/*/{f}'] = f'0/{raw}/*/{f}'
for raw in range(20,27):
    CLUB_12[f'12/{raw+1}'] = f'0/{raw}'
    for f in range(8 if raw==26 else 2 if raw==25 else 1):
        CLUB_12[f'12/{raw+1}/*/{f}'] = f'0/{raw}/*/{f}'
CLUB_CLIENT12 = {'12/0':'12/0','12/2':'0/1','12/6':'0/5','12/9':'0/18','12/10':'0/19'}
STAD_CLIENT = {'0/0':'0/70','0/1':'0/71','0/5':'0/75'}

GAPS = {
    '0/1': ('4B ordinal 拓宽到 CLUB+224，slot18 按 NATION 解析；Cext 对其只做保留/恢复，不是直接的 NATION 属性。', (CLUB,0x1408CBFF0,CP)),
    '0/10': ('4B ordinal 拓宽到 CLUB+328；Cdof 分支在空输入时读取该值作足球总监回退（人名 resolver），不能据此绑定其写属性。', (CLUB,0x1408CBFF0,CP)),
    '0/11': ('直接存到 CLUB+363；write slot19 镜像确认，未建立完整属性链。', (CLUB,0x1408CC5C0,CP)),
    '0/12': ('CLUB+272 指针向量计数；slot18 走 person resolver，尚未确证同一列表属性。', (CLUB,0x1408CBFF0,CP)),
    '0/12/*/0': ('CLUB+272 元素为 ordinal→person 引用，未确证该元素的封装/4CC。', (CLUB,0x1408CBFF0,CP)),
    '0/13': ('构造 subtype 0 CLUB_FINANCE_BASE 或 subtype 1 CLUB_FINANCE；tag 本身未证属性。', (CLUB,FIN,0x14115B190,FP)),
    '0/13/0/4': ('CLUB_FINANCE_BASE+8 dword；余额使用 +12；转会 / 工资预算另走 0x140fc54b0，未连接此持久槽。', (FIN,FP,FG,CP,0x140FC54B0)),
    '0/13/1/0': ('subtype 1 reader slot4 0x14115b190；真实 table_3 无此分支样本，W5 grammar 对触发硬失败。', (CLUB,0x14115B190,0x1411608B0)),
    '0/14/*/0': ('OTHER_INCOME 元素布局版本：<2 读 1 字节扩展，>=2 读 2 字节；不是 kit 类型，无独立属性证据。', (CLUB,0x1408ED560)),
    '0/14/*/6': ('CLUB_OTHER_INCOME+18 u16；未找到同一对象编辑属性。', (CLUB,0x1408ED560)),
    '0/14/*/8': ('CLUB_OTHER_INCOME+23 byte；未找到同一对象编辑属性。', (CLUB,0x1408ED560)),
    '0/14/*/9': ('CLUB_OTHER_INCOME+16 word，版本转换后布局不等于属性。', (CLUB,0x1408ED560)),
    '0/14/*/10': ('CLUB_OTHER_INCOME+12 dword；不同于 cash 的 +8。', (CLUB,0x1408ED560)),
    '0/15/*/0': ('CLUB_REGIONAL_DIVISION 读取到临时量的首字节，不是后续的 leve。', (CLUB,CP)),
    '0/16': ('CLUB+360 word；不同于 Wrep 的 +358。', (CLUB,CP,0x1408CC5C0)),
    '0/18': ('TEAM_CONTAINER+186 的首字节影响旧版本是否覆盖名称元数据；现代语义属性未确证。', (CONT,TP,0x140A6BAB0)),
    '12/0': ('LEAGUE_BODY_CLUB+368 紧凑 ordinal，经 slot18 使用 a3[3] 表解析；未找到可验证属性。', (0x140F8B760,0x140F8B890,CP)),
    '0/61': ('STADIUM_SIDE_LIST+64；0x140ecb370 写 1，访问器据其决定是否重建。未将缓存位误绑到 Ssds 子项。', (SIDE,0x140ECB370,0x140ECC5E0,SP)),
    '0/62': ('STADIUM_SIDE_LIST+65；独立于 8×8 字节的看台数组，尚未证明其完整用途或 4CC。', (SIDE,0x140EC52C0,0x140ECC5E0,SP)),
    '0/71': ('STADIUM+184 与 Snam 的处理有关，Snam 实际字符串目的为 +64；不把缓存/标志字节标为名称。', (STAD,SP,0x140ECA650)),
    '0/75': ('STADIUM+60 的尾部日期，与 +40 SplR、+44 Sprl 等分离；未建立属性映射。', (STAD,DATE,SP,SG)),
}
CONT_GROUPS = {20:(24,'u32 紧凑引用向量（首队/球队容器实体）'),21:(48,'u32 紧凑引用向量（独立于 +24 列表）'),
               22:(96,'u32 紧凑引用向量（slot18 按 person resolver 解析）'),
               23:(120,'u32 紧凑引用向量（slot18 按 person resolver 解析）'),
               24:(144,'u32 紧凑引用向量（slot18 按 person resolver 解析）'),
               25:(72,'count 后为 16B 记录，slot18 遍历并调用 0x140fdd980')}
for idx,(off,detail) in CONT_GROUPS.items():
    reason=f'TEAM_CONTAINER+{off}：{detail}。尚无同一向量的公开属性绑定，不能按相邻偏移贴码。'
    for p in (f'0/{idx}',*(f'0/{idx}/*/{i}' for i in range(2 if idx==25 else 1))):
        GAPS[p]=(reason,(CONT,0x140A6B470,TP))
for j, off in enumerate((0,8,16,24,26,30,34,35)):
    GAPS[f'0/26/*/{j}']=(f'ALTERNATIVE_STADIUM 元素 +{off}（Calt 范围）；仅在子 setter 与 wire 子布局同时确证后才发布。', (CONT,ALT,ALT_CHILD))
STAD_GAPS = {p:GAPS.pop(p) for p in ('0/61','0/62','0/71','0/75')}
STAD_GAPS['0/22'] = ('Snft 已定位但未取得可信标签。', (STAD,SP))
