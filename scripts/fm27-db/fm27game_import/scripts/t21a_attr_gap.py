#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T21A: FM27 player attribute map and personality tag static verification.
Read-only PE disassembly; no game execution, dynamic instrumentation, or unpacking.
"""
from __future__ import annotations
import argparse, importlib.util, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "t21_plugin_internals.py"
OUT = ROOT / "tracks" / "t21b_attr_space" / "out"
KNOWN = {
0x0F:"Crossing",0x10:"Dribbling",0x11:"Finishing",0x12:"Heading",0x13:"Long Shots",0x14:"Marking",0x15:"Movement",0x16:"Passing",0x17:"Penalty Taking",0x18:"Tackling",0x19:"Vision",0x1A:"Handling",0x1B:"Aerial Reach",0x1C:"Command Of Area",0x1D:"Communication",0x1E:"Kicking",0x1F:"Throwing",0x20:"Anticipation",0x21:"Decisions",0x22:"One On Ones",0x23:"Positioning",0x24:"Reflexes",0x25:"First Touch",0x26:"Technique",0x29:"Flair",0x2A:"Corners",0x2B:"Team Work",0x2C:"Work Rate",0x2D:"Long Throws",0x2E:"GK Eccentricity",0x2F:"Rushing Out",0x30:"Tendency To Punch",0x31:"Acceleration",0x32:"Free Kicks",0x33:"Strength",0x34:"Stamina",0x35:"Pace",0x36:"Jumping Reach",0x37:"Leadership",0x38:"Dirtiness",0x39:"Balance",0x3A:"Bravery",0x3B:"Consistency",0x3C:"Aggression",0x3D:"Agility",0x3E:"Important Matches",0x3F:"Injury Proneness",0x40:"Versatility",0x41:"Natural Fitness",0x43:"Composure",0x44:"Concentration"}
POSITIONS={0x02:"D RL",0x05:"DM C",0x06:"M RL",0x09:"AM RL",0x0A:"AM C",0x0D:"WB RL"}
PERSONALITY={
"adaptability":(0x50616461,0x0318CF95,0x0318CFC4,0x0318D009,-0x30),
"ambition":(0x50616D62,0x0318CD06,0x0318D3E0,0x0318D425,-0x2F),
"controversy":(0x50637679,0x0318D078,0x0318D0A7,0x0318D0EC,-0x29),
"loyalty":(0x506C6F79,0x0318CD97,0x0318D450,0x0318D495,-0x2E),
"pressure":(0x50707265,0x0318D0F4,0x0318D538,0x0318D57D,-0x2D),
"professionalism":(0x5070726F,0x0318D100,0x0318D12F,0x0318D174,-0x2C),
"sportsmanship":(0x5073706F,0x0318CEF5,0x0318D6BA,0x0318D6FF,-0x2B),
"temperament":(0x5074656D,0x0318CF01,0x0318CF30,0x0318CF75,-0x2A)}

def load_m():
    sys.path.insert(0, "<work-root>/tools/python")
    spec=importlib.util.spec_from_file_location("t21m", SCRIPT)
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def site_pairs(m, rows, sbr):
    out=[]; cur=None
    for i,(r,ins,txt,tgt) in enumerate(rows):
        if tgt is not None and tgt in sbr: cur=(sbr[tgt].decode('latin1'),i)
        if cur is None: continue
        if i-cur[1]>24: cur=None; continue
        if ins.mnemonic!=m.Mnemonic.MOV or ins.op_count!=2 or ins.op1_kind not in (m.OpKind.IMMEDIATE8,m.OpKind.IMMEDIATE16,m.OpKind.IMMEDIATE32) or ins.op0_kind!=m.OpKind.REGISTER: continue
        if ins.op1_kind==m.OpKind.IMMEDIATE8 and ins.op0_register in m.R8: v=ins.immediate8
        elif ins.op1_kind==m.OpKind.IMMEDIATE16 and ins.op0_register in m.R16: v=ins.immediate16
        else: continue
        if v!=0xffffffff: out.append((cur[0],v,r))
        cur=None
    seen=set(); ret=[]
    for n,v,r in out:
        if n not in seen: seen.add(n); ret.append((n,v,r))
    return ret

def build():
    m=load_m(); img=m.load_image(); funcs,_=m.runtime_functions(img); strings=m.scan_strings(img)
    sbr={r:s for s,rs in strings.items() for r in rs}
    rows,_=m.disasm(img,funcs,0x035E12C0); p=m.name_value_pairs(rows,sbr)
    table={v:n for n,v in p if 0x0f<=v<=0x44}
    assert len(table)==51
    assert table==KNOWN
    known_sites={f"0x{v:02X}":f"0x{r:08X}" for n,v,r in site_pairs(m,rows,sbr) if v in KNOWN}
    # Batch the two additional attribute-name functions and xref-derived candidate functions.
    extra={}
    for fn in (0x016F39E0,0x01768CA0):
        rr,_=m.disasm(img,funcs,fn); extra[fn]=m.name_value_pairs(rr,sbr)
    xr=json.loads((ROOT/"tracks/t21_plugin_blackbox/out/string_xref.json").read_text(encoding="utf-8"))
    terms=("left foot","right foot","determination","weak_foot","left_foot","right_foot","foot")
    candidates={int(f,16) for f,ss in xr["by_func"].items() if any(t in s.lower() for s in ss for t in terms)}
    candidate_rows=[]
    for fn in sorted(candidates):
        rr,_=m.disasm(img,funcs,fn)
        for n,v,r in site_pairs(m,rr,sbr):
            if v in (0x27,0x28,0x42): candidate_rows.append({"function":f"0x{fn:08X}","name":n,"id":f"0x{v:02X}","instruction":f"0x{r:08X}"})
    # Parse all eight tag/name/store triples from fixed instruction addresses and check the live DLL.
    prows,_=m.disasm(img,funcs,0x0318CBA0); by={r:(ins,txt,tgt) for r,ins,txt,tgt in prows}
    personality={}
    for name,(tag,cr,nr,wr,disp) in PERSONALITY.items():
        assert cr in by and by[cr][0].mnemonic==m.Mnemonic.CMP and by[cr][0].op1_kind==m.OpKind.IMMEDIATE32 and by[cr][0].immediate32==tag
        assert nr in by and by[nr][2] in sbr and sbr[by[nr][2]].decode("latin1")==name
        assert wr in by and re.search(rf"\[rsi-0*{abs(disp):X}h\]",by[wr][1],re.I)
        personality[name]={"tag":f"0x{tag:08X}","tag_ascii_be":tag.to_bytes(4,"big").decode("ascii"),"offset":f"rsi{disp:+#x}","offset_displacement":disp,"compare_rva":f"0x{cr:08X}","name_rva":f"0x{nr:08X}","write_rva":f"0x{wr:08X}"}
    attributes={f"0x{k:02X}":v for k,v in sorted(table.items())}
    doc={"positions":{f"0x{k:02X}":v for k,v in POSITIONS.items()},"attributes":attributes,"unknown_ids":["0x27","0x28","0x42"],"personality":personality,
         "masking":{"allow_player_attribute_masking":{"function":"0x00C27D50","key":"allow_player_attribute_masking","key_rva":"0x04DFAD49","reads_last_enable_global":"0x0587E748","default":"not independently encoded; linked persisted flag defaults 0"},"disable_attribute_masking":{"function":"0x005F34B0","key":"disable_attribute_masking","key_rva":"0x04C943BB","backing_global":"0x058700C8","alias_global":"0x05870108","tag":"0x6441744D","default_value":0},"last_enable_attribute_masking":{"function":"0x00E98050","key":"last_enable_attribute_masking","key_rva":"0x04E191D6","backing_global":"0x0587E748","tag":"0x656E616D","default_value":0},"game_setup_attribute_masking":{"reader_function":"0x00C2CD90","key":"ATTRIBUTE_MASKING","key_rva":"0x04DFB003","writes_global":"0x058791C8","write_instruction":"0x00C307E4","static_image_byte":0,"interpretation":"the setting is parsed and stored as a boolean; exact scouting/UI threshold not established"}},
         "verification":{"source_function":"0x035E12C0","known_attribute_count":len(table),"known_attribute_instruction_sites":known_sites,"candidate_function_count":len(candidates),"candidate_gap_hits":candidate_rows,"other_name_id_functions":{"0x016F39E0":len(extra[0x016F39E0]),"0x01768CA0":len(extra[0x01768CA0])},"a1_status":"unresolved"}}
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"attr_space_full.json").write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (OUT/"REPORT.md").write_text(make_report(doc),encoding="utf-8")
    (OUT/"DONE.md").write_text(make_done(doc),encoding="utf-8")
    print(f"[build] known_attributes={len(table)} candidates={len(candidates)} personality={len(personality)} gap_hits={candidate_rows}")
    return 0

def make_report(d):
    return f'''# T21A 属性 ID 空间与人格字段收尾\n\n## 已证实：属性名→ID\n\n`game_plugin.dll` 中 `0x035E12C0` 现场反汇编经 `m.name_value_pairs()` 得到 57 个名称/值对，其中位置名 6 个、属性 ID `0x0F–0x44` 共 51 个。51 个属性与已知表逐项一致；对应指令地址记录于 `attr_space_full.json` 的 `verification.known_attribute_instruction_sites`。\n\n`0x016F39E0` 现场恢复 44 对，覆盖同一属性空间的子集；`0x01768CA0` 虽在字符串 xref 中引用 37 个属性名，但 `m.name_value_pairs()` 未恢复到名称→窄立即数配对。对 `string_xref.json` 中涉及 foot/weak_foot/Determination 的 {d['verification']['candidate_function_count']} 个函数批量扫描后，没有得到可确认的 gap 属性 ID/name 对。\n\n## A1 未定位 + 已排除路径\n\n空槽仍为 `0x27 / 0x28 / 0x42`。**未定位**这三个槽的可靠名称，故 JSON 保留空槽，不把候选写入 `attributes`。候选线索：`0x008B3610` 引用 `left_foot` (`0x008B3751`) 与 `right_foot` (`0x008B37E2`)，但没有窄立即数 ID；`0x0271B0E0` 对 `Determination` (`0x0272C2A1`) 的配对结果为 `0x0D`，属于另一组解析字段，不能当作 `0x42`。扫描命中 `0x27` 的另一个例子为 `Coaching Tactical` (`0x0272F1A9`)，同样不是玩家属性。以上只支持候选/排除，不支持命名。\n\n`PLAYER_ATTRIBUTE_SNAPSHOT` 家族：`0x030F06E0` 按输入容器动态长度遍历；`0x030F0EC0` 初始化连续字节偏移 `+0x00..+0x2E`（47 字节），并非按 ID 进行 `0x45/0x55` 上界循环；`0x030F17C0` 为动态容器扩容/搬移。未找到可反推 gap 槽名的 switch(id) 反向表。T14 IL2CPP 枚举导出未见对应 player-attribute 枚举；T17 schema 明确不为球员属性字段赋语义，不能据此补名。\n\n⚠推测：`left_foot`/`right_foot` 可能与 `0x27`/`0x28` 有关，`Determination` 可能与 `0x42` 有关；本次二进制证据没有证明对应关系，故不作为结论。\n\n## 已证实：人格属性 tag 与输出偏移\n\n`0x0318CBA0` 的 8 个 tag 比较、名称字符串引用及写回指令均现场复核。tag 按 32-bit 数值的 big-endian 字节显示；偏移是该函数输出结构相对 `rsi` 的单字节写入位置，并非 `0x0F–0x44` 主属性 ID。\n\n| 名称 | tag | ASCII (BE) | 输出偏移 | CMP / 名称 / 写回 RVA |\n|---|---:|---|---|---|\n''' + ''.join(f"| {n} | {v['tag']} | {v['tag_ascii_be']} | `{v['offset']}` | {v['compare_rva']} / {v['name_rva']} / {v['write_rva']} |\n" for n,v in d['personality'].items()) + '''\n例如 `controversy`: `cmp edx,50637679h` (`0x0318D078`)，紧随该分支有 `lea rdx,[... "controversy"]` (`0x0318D0A7`)，最终 `mov [rsi-29h],cl` (`0x0318D0EC`)。该实测编码为 `Pcvy`，没有按命名规律臆测。\n\n## 已证实 / 未定位：属性掩码\n\n- `0x005F34B0` 在 `0x005F3580` 注册 `disable_attribute_masking`，地址 `0x058700C8`，别名指针写入 `0x05870108`；调用 `0x009E8C40` 前 `r8d=0x6441744D` 且 `r9d=0`，初始化默认值为 0（disable=false）。\n- `0x00E98050` 在 `0x00E98517` 注册 `last_enable_attribute_masking`，地址 `0x0587E748`；`r8d=0x656E616D`、`r9d=0`，默认值为 0。\n- `0x00C27D50` 在 `0x00C2958F` 构造 `allow_player_attribute_masking` 名称；后续 `0x00C2960D` 使用 `0x0587E748` 的 last-enable 记录，读取结果进入局部字节。未证实存在独立于该持久化字段的默认全局。\n- `0x00C2CD90` 解析 `ATTRIBUTE_MASKING`，在 `0x00C307E4` 将结果写入全局字节 `0x058791C8`。该 RVA 的映像初值为 0。\n\n由此可证：存档/游戏设置 `ATTRIBUTE_MASKING` 是主开关；`disable_attribute_masking` 默认不禁用；`last_enable_attribute_masking` 默认未置位。**未定位**到“何种球探知识级别/球员可见性条件使隐藏属性进入 UI 或球探显示”的完整消费者条件，因此不把“masking 开/关”扩大解释成显示规则。现有排除路径为上述三个注册函数及 `PLAYER_ATTRIBUTE_SNAPSHOT` 三个指定函数；需进一步追踪 `0x058791C8` 全 DLL 读引用与 `SCOUTED_PERSON_TAG` 消费端。\n\n## 验收\n\n```\npy -V:3.12 -B scripts/t21a_attr_gap.py --build\npy -V:3.12 -B scripts/t21a_attr_gap.py --selftest\n```\n'''

def make_done(d):
    return f'''T21A 已产出属性空间报告、JSON 和验证脚本。\n51 个已知属性由 DLL 的 `0x035E12C0` 现场重推并逐项核对。\n8 个人格字段的 tag 与输出偏移由 `0x0318CBA0` 的指令地址核实。\n掩码三个配置键及初始化默认值已记录，UI/球探完整条件仍未定位。\n空槽 `0x27/0x28/0x42` 保留未定位，候选不冒充结论。\n已扫描名称 xref 候选和指定快照函数；未发现可确认的 gap 反向映射。\n验收：`py -V:3.12 -B scripts/t21a_attr_gap.py --selftest`。\n\n留白：gap 命名、masking 消费端/球探知识阈值。\n'''

def selftest(require_complete=False):
    m=load_m(); img=m.load_image(); funcs,_=m.runtime_functions(img); strings=m.scan_strings(img); sbr={r:s for s,rs in strings.items() for r in rs}
    rows,_=m.disasm(img,funcs,0x035E12C0); pairs=m.name_value_pairs(rows,sbr); table={v:n for n,v in pairs if 0x0f<=v<=0x44}
    assert table==KNOWN and len(table)==51
    sites=site_pairs(m,rows,sbr); assert len([1 for n,v,r in sites if v in KNOWN])==51
    prows,_=m.disasm(img,funcs,0x0318CBA0); by={r:(ins,txt,tgt) for r,ins,txt,tgt in prows}
    for name,(tag,cr,nr,wr,disp) in PERSONALITY.items():
        assert by[cr][0].mnemonic==m.Mnemonic.CMP and by[cr][0].immediate32==tag
        assert sbr[by[nr][2]].decode("latin1")==name
        assert re.search(rf"\[rsi-0*{abs(disp):X}h\]",by[wr][1],re.I)
    # A1 gap identities are intentionally not asserted as fact: required evidence is absent.
    print("[selftest] PASS: 51 known attributes, 8 personality tag/name/offset triples")
    print("[selftest] COVERAGE GAP: names for 0x27/0x28/0x42 remain unverified")
    rc = int(require_complete)
    print(f"[DONE] task=T21A rc={rc}")
    return rc

if __name__=="__main__":
    ap=argparse.ArgumentParser(); g=ap.add_mutually_exclusive_group(required=True);g.add_argument("--build",action="store_true");g.add_argument("--selftest",action="store_true")
    ap.add_argument("--require-complete", action="store_true", help="also fail on the unresolved three attribute IDs")
    a=ap.parse_args()
    if a.require_complete and not a.selftest:
        ap.error("--require-complete requires --selftest")
    try: rc=build() if a.build else selftest(a.require_complete)
    except Exception as e:
        print(f"[error] {type(e).__name__}: {e}"); print("[DONE] task=T21A rc=1"); rc=1
    raise SystemExit(rc)
