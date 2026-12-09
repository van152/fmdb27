import json
from pathlib import Path
root = Path(__file__).resolve().parents[4]
out = Path(__file__).resolve().parent
base = json.loads((root/'scratch/w6_02_comp_team/out/comp_team_l3_delta.json').read_text(encoding='utf-8'))
dbc = json.loads((root/'scratch/w6_05_comps_full_codes/out/comps_dbc_all899_l3.json').read_text(encoding='utf-8'))
target = {'cann','idms','16967d20','stan','CHst','YDpH','ifmh','vrvr'}
partial = [c for c in dbc['codes'] if c.get('status') == 'partial']
unknown = [c for c in dbc['codes'] if c.get('code') in target or any(r.get('hex') in target for r in c.get('raw_codes', []))]
# Retain exact prior evidence for field paths; never promote held entries by inference.
result = {
 'schema':'comp_team_full_semantics_v1','db_version':4000,
 'binary':base['binary'],'editor_sha256':base['editor_sha256'],
 'evidence_boundary':{'field_semantic_baseline':'W6-02 L3 static analysis; L4=0','comps_dbc_baseline':'W6-05 L3 static analysis; byte-exact archive rebuild diff=0','new_dynamic_observations':False},
 'field_coverage':base['coverage'],
 'fields':base['fields'],
 'comps_dbc':{'population':dbc['population'],'archive_members':dbc['members'],'registry_calls':dbc['verified_registry_calls'],'primary_matches':dbc['primary_matches'],'status_counts':dbc['status_counts'],'unknown_codes':unknown,'partial_codes':partial},
 'not_closed':{
   'table_extra_24':{'status':'partially_characterized_only','reason':'Ext3 census provides row count/stride and ten sampled slots, not full typed field semantics.','fields':[]},
   'team_prefix_internal_offsets':{'status':'held','reader_va':'0x140f9d460','version_gates':['>=0xE93','<0xE94'],'reason':'No independent field mapping or value-level proof established here.'},
   'unmapped_fourcc':{'codes':['Ccre','ccrt','Clmf','Cuf1','TCln','Tlps','Tolp','Tlpn','Tlpo'],'status':'not_promoted_without_class-scoped dispatch evidence'}
 },
 'limitations':['This deliverable consolidates existing W6 evidence; it does not claim full semantic closure.','Existing held entries preserve exact wire path, storage/type evidence, reader VA and blocking reason.','No editor.exe was launched and no L4 runtime evidence was collected.']
}
# Additional L3 cross-checks: schema census and direct IDA/Hex-Rays/Frida attempts.
master=json.loads((root/'reports/ext3_master_l3_schema_v2.json').read_text(encoding='utf-8'))
extra=master.get('members',{}).get('table_extra_24') if isinstance(master.get('members'),dict) else None
if extra is None:
    extra=master.get('tables',{}).get('table_extra_24') if isinstance(master.get('tables'),dict) else None
if extra is None:
    # File schema nests the member inventory under an implementation-specific key; locate recursively.
    def locate(obj):
        if isinstance(obj,dict):
            if obj.get('member')=='table_extra_24': return obj
            for v in obj.values():
                r=locate(v)
                if r is not None:return r
        elif isinstance(obj,list):
            for v in obj:
                r=locate(v)
                if r is not None:return r
        return None
    extra=locate(master)
result['table_extra_24_evidence']=extra
ida_run=json.loads((out/'ida_run.json').read_text(encoding='utf-8')) if (out/'ida_run.json').exists() else []
ida_start=json.loads((out/'ida_startup.json').read_text(encoding='utf-8')) if (out/'ida_startup.json').exists() else []
result['ida_hexrays_attempts']=ida_run+ida_start
if (out/'fourcc_search.json').exists():
    fs=json.loads((out/'fourcc_search.json').read_text(encoding='utf-8'))
    result['fourcc_static_hits']=[x for x in fs if x.get('pattern')=='reverse' and 'hit' in x]
frida_events=json.loads((out/'frida_events.json').read_text(encoding='utf-8')) if (out/'frida_events.json').exists() else []
result['frida_runtime_observation']={'method':'frida.spawn -> attach -> load -> resume; env profile/cwd redirected to task output; owned child killed in finally','hooks_installed':[x.get('name') for x in frida_events if x.get('kind')=='hook_ok'],'ready':any(x.get('kind')=='ready' for x in frida_events),'database_reader_hits':sum(x.get('kind')=='entry' for x in frida_events),'dat_file_open_events':sum(x.get('kind')=='file_open' for x in frida_events),'interpretation':'The isolated editor booted with hooks installed but did not load a database or invoke target readers during the 40-second observation; no runtime object values were observed. No existing editor process was touched.'}
# Newly recovered from the already available Hex-Rays export of editor.exe VA 0x140F9D460.
# These are proven wire destinations and widths, not business-name assignments.
prefix_reads=[(0xB8,4,'u32'),(0xBC,4,'u32'),(0xE0,4,'u32'),(0xE4,1,'u8'),(0xC0,4,'u32'),(0xCC,4,'u32'),(0xD0,4,'u32'),(0xD4,4,'u32'),(0xD8,4,'u32'),(0xC4,4,'u32'),(0xC8,4,'u32'),(0xE5,1,'u8'),(0xE6,1,'u8'),(0xE8,1,'u8'),(0xEA,1,'u8'),(0xE9,1,'u8'),(0xEB,1,'u8'),(0xEC,1,'u8'),(0xE7,1,'u8'),(0xDC,4,'u32')]
result['team_prefix_wire_reads']=[{'table':'server/24','row_class':'TEAM','object_offset':off,'width':width,'value_type':typ,'fourcc':None,'english_name':None,'chinese_name':None,'status':'internal_wire_read_unmapped','reader_va':'0x140f9d460','evidence_level':'L3','evidence':'Hex-Rays export scratch/ext2_l3_semantics/out/ida/funcs/140f9d460.c; a1+offset passed as destination to reader vtable slot +40','version_condition':('version < 0xE94: copy +0xEA to +0xE9; version >= 0xE94: read one byte at +0xE9' if off==0xE9 else 'read u32 only when version >= 0xE93' if off==0xDC else 'unconditional reader call in a7 != 0 branch')} for off,width,typ in prefix_reads]
result['new_static_findings']={'team_prefix_reader':'0x140f9d460 reads 20 fixed destinations before delegating to sub_140A999B0 and sub_140BE82D0; first 3 dwords gate sequentially and return failure on nonzero reader status; a1+0xE9 is version-dependent; a1+0xDC is read only for version >=0xE93. Business semantics remain unmapped.','runtime_probe':'Frida launched an owned editor.exe with task-local user profile/cwd, installed nine hooks, but observed no database open or target reader calls in 40s; finally killed only its own PID. Existing PID 27880 untouched; no L4 field values.'}
(out/'comp_team_full_semantics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
counts={}
for f in base['fields']:
    k=(f['table'],f['status']); counts[k]=counts.get(k,0)+1
lines=['# COMP / TEAM 字段语义汇总（W12-W3）','', '## 结论与证据边界','', '本产物保留 W6-02 的 209 条逐路径字段记录，并新增 IDA 9.4/Hex-Rays、Frida 启动观察及 ext3 census 核验。L4 hooks 成功安装，但 40 秒内未加载数据库，故无实测对象值；held 项未猜名，目标仍未完全闭合。', '', '## 覆盖率（W6-02 基线）','', '| 表 | 路径总数 | 具名 | 内部 | held |','|---|---:|---:|---:|---:|']
for table,c in base['coverage'].items():
    a=c['after']; lines.append(f"| {table} | {c['total']} | {a['named']} | {a['internal']} | {a['held']} |")
lines += ['', 'held 项比例：server/25 113/188，client/25 33/63，server/24 45/91。业务命名覆盖率未增加；另新增 TEAM 20 个 wire destination offset/width/version gate 证据，不计入具名字段。', '', '## COMP/TEAM 字段逐路径清单','', '结构化明细见 `comp_team_full_semantics.json` 的 `fields` 数组，包含路径、偏移、宽度/类型、4CC/中英文名（若已有）、reader/handler VA、证据与 held 原因。']
for (table,status),n in sorted(counts.items()): lines.append(f'- {table} / {status}: {n}')
lines += ['', '## comps.dbc 16 个重点码','', f"档案包含 {dbc['members']} 成员、重建 {dbc['population']} 个 code，成员 roundtrip diff={dbc['member_roundtrip_diff_bytes']}；静态基线状态计数：`{dbc['status_counts']}`。", '', '### 8 个 unknown']
for c in unknown:
    label=c['code'] if c['code'].isprintable() else 'raw '+','.join(r['hex'] for r in c.get('raw_codes',[]))
    lines.append(f"- `{label}`：仍为 unknown；owner={c.get('owner_class')}；停止 VA={c.get('stop_va')}。详见 JSON 中原始静态证据。")
lines += ['', '### partial codes']
for c in partial: lines.append(f"- `{c['code']}`：{c.get('meaning_en') or '名称未闭合'} / {c.get('meaning_zh') or '中文名未闭合'}；VA={c.get('va')}；owner={c.get('owner_class')}。")
lines += ['', '## 未闭合项', '', '- `table_extra_24`：已有 ext3 census 证实 server 100,930 行、82B stride、diff=0，owner 与 server/24 行数吻合；仅采样前 10 个 4B slot（off 4..40），非完整逐字段语义，见 JSON `table_extra_24_evidence`。', '- `Ccre`、`ccrt`、`Clmf`、`Cuf1`、`TCln`、`Tlps`、`Tolp`、`Tlpn`、`Tlpo`：未凭字节串猜名称；已有 COMP ccrt 语义见字段数组可检索条目。', '- 本轮新增静态核验：TEAM reader `editor.exe!0x140F9D460` 的 Hex-Rays listing 确认 20 个 fixed destination offset 与宽度（清单见 JSON `team_prefix_wire_reads`），但仍不能命名业务语义。', '- 动态：使用 `frida.spawn/attach/script.load/resume` 启动隔离 profile 子进程，成功安装 9 个 hook；40 秒内没有 DB 文件打开及目标 reader 调用，故没有观察到对象样本。只在 finally 中 `frida.kill(pid)` 清理本进程；未触碰 PID 27880。', '- IDA 9.4 idapro 在独立副本上成功打开数据库并 Hex-Rays decompile 9 个重点函数（含三个 startup/load 路径）（TEAM reader、COMP reader/property dispatcher、TEAM helpers）；后续额外长函数 decompile 超时，留存已完成的 C 文件和运行记录。', '- IDA 字节搜索定位到 COMP/TEAM 相关 4CC 字面量使用点，原始命中/所属函数 RVA 见 JSON `fourcc_static_hits`；字符串出现不等价于 handler 语义闭合。', '', '## 新增 TEAM 静态闭合（wire offsets only）', '', '`0x140F9D460` 中 TEAM 读取器通过 reader vtable slot +40 写入 `a1+offset`。可确定的 offset/宽度：`+0xB8/+0xBC/+0xE0/+0xC0/+0xCC/+0xD0/+0xD4/+0xD8/+0xC4/+0xC8` 为 u32，`+0xE4/+0xE5/+0xE6/+0xE8/+0xEA/+0xE9/+0xEB/+0xEC/+0xE7` 为 u8，`+0xDC` 为版本门控 u32（>=0xE93）。版本 <0xE94 时 `+0xE9` 由 `+0xEA` 复制；版本 >=0xE94 时独立读取。每次读取后检查 reader status。20 项都仍标为内部 wire read/unmapped，不臆测字段业务名。', '', '## 关键既有静态发现', '', '- W6-02 报告确认 `AdLe` 备选联赛级别存储于 COMP+0x108 的 6 字节元素；`ccrt` 经 crowd_tendencies 路由至同一 WORD。', '- TEAM 四个上季字段由 CLUB 别名委派；`+0x2f` 控制 `+0x30` fixup。', '- W6-05 对 comps.dbc 规则成员全量重建为 diff=0，主注册表静态核验；unknown/partial 保持原状态。', '', '## 输出校验', '', 'JSON 是基线证据的逐条保真汇编，不应被视为完整语义闭合报告。']
(out/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
(out/'DONE.md').write_text('# DONE — W12-W3 COMP/TEAM\n\n已生成 `comp_team_full_semantics.json` 与 `REPORT.md`。IDA 9.4 Hex-Rays 成功反编译 9 个目标函数；新增 TEAM 20 个 wire offset、4CC 原始命中 VA。Frida 成功安装 9 hooks，但 40 秒无 DB load/字段命中；finally 仅清理本次子进程。\n\n**状态：部分完成，目标未完全闭合。** table_extra_24、TEAM/COMP held 业务语义和 comps.dbc unknown/partial 仍需证据，不作猜测。\n',encoding='utf-8')
