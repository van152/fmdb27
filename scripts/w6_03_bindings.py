"""Callsite-scoped editor.exe joins for W6-03; no global offset inference."""
from __future__ import annotations

import fm27_config as cfg

NTC, NAT, BASE = 0x140AD46F0, 0x140ABD160, 0x140A69B90
NP, NG, CP, CG = 0x140AC2960, 0x140AC09F0, 0x140ADCEA0, 0x140AE0880
REGEN = 0x140F31610
TABLES = {
    'server/9': (281, 44, 21, 216), 'client/9': (39, 11, 5, 23),
    'server/10': (108, 15, 0, 93), 'client/10': (43, 7, 0, 36),
}
# These are shared branches of the *same* reader, not cross-class offset matches.
MIRROR = {9: {**{i:i+53 for i in range(21)},21:108,22:109},
          10: {**{i:i+19 for i in range(12)},12:31,
               **{i:i+31 for i in range(13,24)}}}
WORK = cfg.SCRATCH_DIR / 'w6_03_ntc_nation'


def loc(fn, first, last, needle):
    return fn, first, last, needle


def rules():
    ntc, nat = {}, {}

    def bind(dest, path, code, zh, kind, storage, handler, notes, chain, *,
             parent=None, en=None, role=None, static_read=None, reference=None):
        if path in dest:
            raise ValueError(f'duplicate binding {path}')
        dest[path] = dict(fourcc=code,chinese_name=zh,english_name=en,value_type=kind,
                          storage_path=storage,handler_va=handler,notes=notes,chain=chain,
                          parent_fourcc=parent,wire_role=role,static_read=static_read,
                          reference=reference)

    def c(*a, **k):
        bind(ntc, *a, **k)

    def n(*a, **k):
        bind(nat, *a, **k)

    c('0/61','NTCn','所属国家','ordinal32','NTC+0x170',CG,
      '共用 reader 将 ordinal 零扩展到 NTC+368；解析为 NATION 指针，getter 由该 NATION 的 UID 构造引用。',
      [loc(NTC,2082,2092,'*(_QWORD *)(a1 + 368) = LODWORD(Block[0])'),
       loc(0x140AD9070,49,53,'sub_140778B20'),loc(CG,1958,1976,'*(_QWORD *)(a1 + 368)')],reference=10)
    c('0/2','CNPN','拥有该国国籍的球员人数','i32','NTC+0x1e4',CG,
      'getter 读取同一 DWORD；XML 是 debug_only / is_read_only，不推断存在 setter。',
      [loc(NTC,479,483,'a2: a1 + 484'),loc(CG,860,865,'*(_DWORD *)(a1 + 484)')],
      en='Number Of Players With Nationality')

    # Explicit parent route from the existing W5 server proof, then the actual leaf setter.
    rating_ages = [('rati','评级','enum_u8',0,None),('mina','最低年龄','u8',2,None),
                   ('maxa','最高年龄','u8',1,None),('affl','建立附属关系的频率','enum_u8',3,None)]
    transfers = (
        (67,240,'Nntp','国家转会偏好',2255,2312,1096,1291,0x1414BD7D0,
         [('nati','国家','ordinal32',8,9),('sckn','球探了解程度','enum_u8',4,None)]+rating_ages),
        (68,264,'Nctp','大洲转会偏好',2377,2435,1885,2064,0x1414BD8D0,
         [('cont','大洲','ordinal32',8,5)]+rating_ages),
        (69,288,'Nrtp','地区转会偏好',2504,2558,826,1009,0x1414BD9B0,
         [('regi','地区','ordinal32',8,19)]+rating_ages),
    )
    for lane,off,parent,zh,r0,r1,p0,p1,leaf,fields in transfers:
        path = f'0/{lane}'
        chain = [loc(NTC,r0,r1,f'a1 + {off}'),loc(CP,p0,p1,f'sub_{leaf:X}')]
        storage = f'NTC+{off:#x} (stride 0x10)'
        why = '同一 slot[17] 的 archive 公共分支，写入对应的 16B 记录；沿 W5 server 的独立 4CC 与子 handler 证据转接。'
        c(path,parent,zh,'vector_count_i8',storage,CP,why,chain,role='count')
        for i,(code,zh,typ,inner,target) in enumerate(fields):
            resolver = [loc(0x140AD9070,148,168,'a3 + 96')] if code=='nati' else []
            c(f'{path}/*/{i}',code,zh,typ,f'{storage} / element+{inner:#x}',leaf,why,chain+resolver,
              parent=parent,en='Affiliation Frequency' if code=='affl' else None,reference=target)

    c('0/44','NCro','赛事声望覆盖','presence_u8','NTC+0x5d8 → vector header',CP,
      'presence==1 才分配 +1496 向量；slot[2] 的 NCro 读写就是该对象。正式底库的全部 502 个 gate 都为零。',
      [loc(NTC,1148,1162,'a1 + 1496'),loc(NTC,1269,1291,'a1 + 1496'),loc(CP,1540,1567,'1496LL')],role='presence')
    nc_chain = [loc(NTC,1269,1291,'*(_QWORD *)(a1 + 1496) = v110'),
                loc(NTC,1332,1360,'Block[0] = (void *)(int)v433'),
                loc(NTC,1405,1419,'*v125 = *(_OWORD *)Block'),
                loc(CP,1670,1734,'v353 + 8')]
    c('0/44/0/1','NCro','赛事声望覆盖','vector_count_i32','NTC+0x5d8 → vector header',CP,
      'presence==1 的静态 count，未在真实底库实例化。',nc_chain,role='count',
      static_read=loc(NTC,1279,1284,'a2: &v437'))
    for i,code,zh,typ,off,site,needle in (
        (1,'comp','赛事','ordinal32',0,(1340,1346),'a2: &v433'),
        (2,'crep','声望','i32',8,(1348,1354),'a2: &Block[1]'),
    ):
        c(f'0/44/0/1/*/{i}',code,zh,typ,f'NTC+0x5d8 → stride 0x10 / element+{off:#x}',CP,
          '证据来自静态 presence==1 分支和 NCro 的选中元素写入；无实际值，不把 gate=0 当成元素 0。',
          nc_chain+[loc(CP,1718,1734,str(int.from_bytes(code.encode(),'big')))],parent='NCro',
          static_read=loc(NTC,*site,needle))

    famous = [loc(NTC,1425,1437,'a1 + 1984'),loc(NTC,1537,1564,'NATION_WORLDCLASS_PLAYER'),
              loc(CP,2979,2988,'sub_140ADBAC0'),loc(CP,3079,3093,'v432[62]'),
              loc(0x140ADBAC0,23,26,'a1[248]')]
    c('0/45','Nfmp','著名球员','vector_count_i16','NTC+0x7c0 → pointer vector',CP,
      '同一元素存放于 1984；reader 只在人物键非零时插入，wire count 不承诺等于运行时 vector size。',famous,role='count')
    for i,code,en,zh,typ,off,lo,hi in (
        (0,'pers','Player','球员','person_ref_i32',0,3288,3299),(1,'desc','Description','描述','enum_i16',8,3300,3302),
        (2,'heig','Height','身高类别','enum_i8',10,3303,3305),(4,'rtng','Rating','评分','i8',12,3281,3287),
    ):
        c(f'0/45/*/{i}',code,zh,typ,f'NTC+0x7c0 → NATION_WORLDCLASS_PLAYER+{off:#x}',CP,
          'reader 与 Nfmp 项目编辑分支访问同一个 16B 对象。',famous+
          [loc(CP,lo,hi,str(int.from_bytes(code.encode(),'big')))],parent='Nfmp',en=en)

    for lane,off,code,zh,r0,r1 in ((86,424,'NTRv','转会费基准',2898,2921),
                                  (87,432,'NWGv','周薪基准',2923,2947),
                                  (88,440,'NSps','赞助费基准',2948,2973)):
        fchain = [loc(NTC,r0,r1,f'a1 + {off}'),loc(CP,2352,2386,'sub_1414BDC20'),
                  loc(0x1414BDC20,74,81,f'a2[{off//8}]'),loc(0x140AF8700,130,142,'sub_1414BE7B0'),
                  loc(0x1414BE7B0,14,66,str(off)),loc(0x1414BE650,40,45,'a1 + 12')]
        path = f'0/{lane}'
        storage = f'NTC+{off:#x} → int32[20]'
        why = '三路 selector 分别为转会 1、工资 0、赞助 2；slot[2] 经 dbli 与 valu 路由到底。工资分支还可同步写 +440，不合并两个 wire 数组。'
        c(path,code,zh,'vector_count_u8',storage,CP,why,fchain,role='count')
        c(path+'/*/0','valu','金额','i32',storage,0x1414BE7B0,why,fchain,parent=code)

    c('0/115/*/0','nati','宿敌国家','ordinal64','TEAM_CONTAINER+0x48 → stride 0x10 / element+0',0x140FDECA0,
      '仅在同元素 +11=6 且 +10=2 的 Nrvn 国家队容器引用分支有效，保持完整 8B wire。+11 不是数据库表 ID。',
      [loc(BASE,938,946,'*(_QWORD *)(v124 + v122 - 16) = v132'),
       loc(CG,4074,4078,'sub_140A80A30'),loc(0x140A80A30,27,37,'v3 + v6 + 11'),
       loc(CP,2668,2720,'sub_140FDECA0'),loc(0x140FDECA0,78,97,'a1 + 10')],parent='Nrvn',reference=9)

    n('0/0','Nnsi','国家体育场','ordinal32','NATION+0x118',NP,
      '扩展后的 compact ordinal 存于 +280；setter 在同一成员解析 stadium。client 模式不发表该列。',
      [loc(NAT,193,202,'*(_QWORD *)(a1 + 280)'),loc(NP,1765,1774,'sub_140601BF0')],reference=21)
    n('0/22','Ncpi','首都城市','ordinal32','NATION+0xe8',NG,
      'FM27 getter 对同一成员输出 city reference（另有 Ncac 投影）；不是 XML 可写字段。FM24 注释记录为 Capital City。',
      [loc(NAT,799,807,'*(_QWORD *)(a1 + 232)'),loc(0x140ABF5A0,139,143,'a3[1]'),
       loc(NG,1191,1197,'sub_140601090')],en='Capital City',reference=2)
    n('0/39','Npop','人口','u32','NATION+0x1e4',NG,
      'getter 从 +484 装箱，FM24 同码人口参照；不声明可写或人口时间点。',
      [loc(NAT,951,956,'a2: a1 + 484'),loc(NG,490,494,'*(_DWORD *)(a1 + 484)')],en='Population')

    board = [loc(NAT,448,487,'FUTURE_BOARD_TAKEOVER'),loc(NP,1737,1746,'sub_140AD0A90'),
             loc(0x140AD0A90,122,166,'sub_140AEEFF0')]
    n('0/3','Nftb','未来董事会接管候选人','vector_count_i16','NATION+0x170 → FUTURE_BOARD_TAKEOVER*',NP,
      '实际对象是 56B FUTURE_BOARD_TAKEOVER，不是 NTC 的 112B FUTURE_REGEN。',board,role='count')
    for i,code,zh,typ,off,lo,hi in (
        (1,'NpFn','名','utf8',0,125,140),(2,'NpSn','姓','utf8',8,143,161),
        (4,'NbCn','公司名','utf8',24,24,99),(5,'NbPd','出生日期','fmdate32',32,36,83),
        (6,'NbFt','最喜欢的俱乐部','club_uid32',36,26,35),(7,'NbPn','国家','nation_uid32',40,111,122),
        (9,'NbPi','买家','person_uid32',48,103,110),
    ):
        n(f'0/3/*/{i}',code,zh,typ,f'NATION+0x170 → FUTURE_BOARD_TAKEOVER+{off:#x}',0x140AEEFF0,
          '同一 56B 接管候选人项；引用 setter 明确取目标对象+12（UID），不按 ordinal 解析。',
          board+[loc(0x140AEEFF0,lo,hi,str(int.from_bytes(code.encode(),'big')))],parent='Nftb')

    tax = [loc(NAT,727,743,'sub_140ACCA70'),loc(NP,295,301,'1316255858'),
           loc(NP,408,419,'sub_1414BA9F0')]
    n('0/16','Ntxr','税则','vector_count_i32','NATION+0x60 (stride 0x18)',NP,
      'server count 填充 this+96，setter 选择同一 tax-rule record。',tax,role='count')
    for i,code,zh,typ,off in (
        (1,'lowa','金额下限','i32',4),(2,'uppa','金额上限','i32',8),(3,'capa','封顶金额','i32',12),
        (4,'year','年份','i16',16),(5,'ppty','人员类型','enum_u8',18),(6,'txty','税种','enum_u8',19),
        (7,'perc','百分比','f32',0),(8,'fram','时间跨度（年）','i8',20),(9,'leve','级别','i8',21),
    ):
        n(f'0/16/*/{i}',code,zh,typ,f'NATION+0x60 → stride 0x18 / element+{off:#x}',0x1414BA9F0,
          'reader 与同一税则 setter 的成员一致；perc 是 float32，不能从 XML integer 标签推断 wire。',tax,
          parent='Ntxr')

    for lane,off,code,zh,r0,r1,p0,p1 in ((29,168,'Nefr','视为欧盟成员的国家',858,882,1706,1711),
                                         (30,144,'Nnfr','不视作外援来源的国家',883,905,782,788)):
        chain = [loc(NAT,r0,r1,f'a1 + {off}'),loc(NP,p0,p1,'v268'),
                 loc(NP,784,788,'sub_140ACFEA0'),loc(0x140ACFEA0,138,186,'sub_1414BBC70')]
        route=f'NATION+{off:#x} → 0x30-byte element'
        n(f'0/{lane}',code,zh,'vector_count_i32',route,NP,
          '同一个 NATION 接收者，setter flag=0 选 +168，flag=1 选 +144。',chain,role='count')
        for i,leaf,zh,typ,off2 in (
            (0,'nfrn','国家','ordinal32',0),(1,'nfrc','大洲','ordinal32',8),(2,'fren','排除的国家','ordinal32',16),
            (3,'nfrr','地区','ordinal32',24),(4,'nfra','协议','ordinal32',32),
            (5,'stdt','起始日期','fmdate32',40),(6,'endt','结束日期','fmdate32',44),
        ):
            sink = '*a1 = v12' if i==0 else f'a1[{i}] = v12' if i<5 else 'a1 + 5' if i==5 else '+ 44'
            resolver = [loc(0x1414BB1F0,24,33,'a2[5]')] if i in (0,2) else []
            n(f'0/{lane}/*/{i}',leaf,zh,typ,f'{route}+{off2:#x}',0x1414BBC70,
              '两个向量各自绑定父 4CC；元素共用 reader 与 setter，日期通过对应 +40/+44 子调用区分。',
              chain+[loc(0x1414BB0A0,15,55,sink)]+resolver,parent=code,reference={0:9,1:5,2:9,3:19,4:56}.get(i))
    langs = [loc(NAT,835,853,'a1 + 72'),loc(NP,795,799,'1315729011'),loc(NP,930,950,'v262')]
    for suffix,code,zh,typ,inner,ref in (('', 'Nlns','语言列表','vector_count_i8','',None),
                                         ('/*/0','lang','语言','ordinal32',' / element+0',8),
                                         ('/*/1','perc','占比','u8',' / element+8',None)):
        n('0/28'+suffix,code,zh,typ,'NATION+0x48 (stride 0x10)'+inner,NP,
          '同一 archive 公共分支读入语言/占比向量；沿 W5 server 的同路径 4CC 证据转接。',langs,
          parent='Nlns' if suffix else None,role=None if suffix else 'count',reference=ref,
          en='Percentage' if suffix=='/*/1' else None)
    agree = [loc(NAT,908,922,'sub_140AD8FB0'),loc(NP,1325,1329,'1315006322'),
             loc(NP,1400,1465,'sub_140AEDD80')]
    for suffix,code,zh,typ,inner,ref in (('', 'Nagr','协议列表','vector_count_i32','',None),
        ('/*/0','NGag','协议','ordinal32',' / element+0',56),
        ('/*/1','NGsd','起始日期','fmdate32',' / element+8',None),
        ('/*/2','NGed','结束日期','fmdate32',' / element+0xc',None),
    ):
        n('0/31'+suffix,code,zh,typ,'NATION+0xc0 (stride 0x10)'+inner,0x140AEDD80 if suffix else NP,
          '同一 archive 公共分支按 stride 16 读入；NGsd 与 NGed 都由真实 member store 验证。',agree,
          parent='Nagr' if suffix else None,role=None if suffix else 'count',reference=ref)
    return {9:ntc,10:nat}


REGEN_OFFSETS = {
    '0/0/0':32, '0/0/1':40, '0/0/2':48, '0/0/3':92, '0/0/4':96, '0/0/5':94, '0/0/6':64, '0/0/7':60,
    '0/1/0':76, '0/1/1':8, '0/1/2':105, '0/1/3':56,
    '0/2/0':104, '0/2/1':97, '0/2/2':98, '0/2/3':99, '0/3/0':100, '0/3/1':80,
    '0/4/0':84, '0/4/1':86, '0/4/2':88, '0/4/3':90, '0/4/4':101, '0/4/5':102,
    '0/4/6':103, '0/4/7':68, '0/4/8':72, '0/5/0':106, '0/6/0':107, '0/7/0':108,
}

# These tags are consumed by serialization and not written into the receiver.
# A writer constant or a version-only branch is required; missing 4CC alone is not negative evidence.
INTERNAL = {
    (9,'0/42/*/0'): (REGEN,0x140F31130,43,0x141D438DD,6,'FUTURE_REGEN'),
    (9,'0/43/*/0'): (REGEN,0x140F31130,43,0x141D438DD,6,'FUTURE_REGEN'),
    (10,'0/3/*/0'): (0x1414B9B60,0x1414B9A10,14,0x141D9F98C,1,'FUTURE_BOARD_TAKEOVER'),
    (10,'0/16/*/0'): (0x1414B9E20,None,None,None,None,'NATION.TAX_RULE'),
}
DORMANT_TAGS = {
    (9,'0/42/*/0/1/1/*/0'): (loc(REGEN,154,157,'a2: v65'),0x140F31130,89,0x141D438DC,1,'FUTURE_REGEN inner vector'),
    (9,'0/43/*/0/1/1/*/0'): (loc(REGEN,154,157,'a2: v65'),0x140F31130,89,0x141D438DC,1,'FUTURE_REGEN inner vector'),
    (9,'0/44/0/0'): (loc(NTC,1274,1279,'a2: &v432'),0x140AD9660,686,0x141D16D92,1,'NCro vector'),
    (9,'0/44/0/1/*/0'): (loc(NTC,1333,1339,'a2: &v431'),0x140AD9660,707,0x141D16D91,1,'NCro element'),
}
