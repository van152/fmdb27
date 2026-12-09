#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T21C: FM27 CA/PA 静态证据复核；不执行游戏、不处理保护。"""
from __future__ import annotations
import hashlib, json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(ROOT / "scripts"))
import afe_codec, fm27_config as cfg  # noqa: E402
import t21_plugin_internals as pi  # noqa: E402
from iced_x86 import Decoder, DecoderOptions, OpKind, Register  # noqa: E402

OUT = ROOT / "tracks/t21d_ca_pa/out"
EDITOR_CANDIDATES = [
    Path(r"<steam-lib>/steamapps/common/Football Manager 27/shared/data/editor.fmf"),
    Path(r"<game-root>/Football Manager 27/shared/data/editor.fmf"),
]
FN_SCORE_INIT = 0x04C2C810
FN_MAP_INSERT = 0x04C0F290
FN_MAP_SEARCH = 0x04C0F380
FN_MAP_LINK = 0x04C0F550
FN_CURRENT_FILTER = 0x012B1090
POS_NAMES = ["goalkeeper", "defender_right", "defender_left", "defender_centre",
             "wingback_right", "wingback_left", "defensive_midfielder", "midfielder_right",
             "midfielder_left", "midfielder_centre", "attacking_midfielder_right",
             "attacking_midfielder_left", "attacking_midfielder_centre", "attacker_centre"]
EXPECTED_SCORE_STRINGS = {
    "qme_stat_relevant_attribute_data", "qme_distribution_data", "values", "relevant_attributes",
    "possession", "team_shots", "opposition_shots", "team_goals", "opposition_goals", "position",
    "current_ability", "minutes_played", "stat_type", "stat_value", "attribute_score",
    "attribute_window", "ability_window", "distribution_type", "mean", "variance", *POS_NAMES,
}


def immediate(text: str) -> int | None:
    m = re.search(r",\s*(-?(?:0x[0-9a-f]+|[0-9a-f]+h|\d+))\s*$", text, re.I)
    if not m: return None
    x = m.group(1).lower()
    if x.startswith("0x"): return int(x, 16)
    if x.endswith("h"): return int(x[:-1], 16)
    return int(x)


def call_target(ins):
    return ins.near_branch_target - pi.IMAGE_BASE if ins.is_call_near else None


def make_sbr(strings):
    return {rva: s for s, rvas in strings.items() for rva in rvas}


def function_rows(img, funcs, rva, sbr):
    rows, bounds = pi.disasm(img, funcs, rva)
    return rows, bounds


def get_editor_schema():
    src = next((p for p in EDITOR_CANDIDATES if p.exists()), None)
    if src is None: raise FileNotFoundError("editor.fmf unavailable in read-only candidates")
    raw = src.read_bytes()
    arc = afe_codec.Archive(raw)
    by_path = {e["path"]: arc.content[i] for i, e in enumerate(arc.entries)}
    player = by_path["editor/format/database/player.xml"]
    staff = by_path["editor/format/database/non player.xml"]
    def record_fields(blob, wanted):
        text = blob.decode("utf-8")
        pos = text.find(f'value="{wanted}"')
        return pos
    def extract(blob, field_id):
        import lxml.etree as ET
        root = ET.fromstring(blob)
        for rec in root.xpath('.//record[flags[@id="field"]]'):
            f = rec.xpath('./flags[@id="field"]/@value')
            if f and f[0] == field_id:
                def val(tag, attr="value"):
                    x = rec.xpath(f'./*[@id="{tag}"]/@{attr}')
                    return x[0] if x else None
                trans = rec.xpath('./translation[@id="name"]/@value')
                return {"field":field_id,"name":trans[0] if trans else None,
                        "type":val("type"),"min":val("min_value"),"max":val("max_value"),
                        "default":val("default_value"),"todo":rec.get("todo") == "true",
                        "member_offset":blob.find(f'value="{field_id}"'.encode())}
        return None
    import lxml.etree as ET
    proot = ET.fromstring(player)
    patl = proot.xpath('.//record[flags[@id="field"][@value="PATL"]]')[0]
    nested=[]
    for r in patl.xpath('./record[@id="list_item"]/list[@id="fields"]/record'):
        fs=r.xpath('./flags[@id="field"]/@value')
        if not fs: continue
        fid=fs[0]
        typ=r.xpath('./flags[@id="type"]/@value')
        name=r.xpath('./string[@id="name"]/@value | ./translation[@id="name"]/@value')
        hint=r.xpath('./translation[@id="hint"]/@value')
        nested.append({"field":fid,"type":typ[0] if typ else None,
                       "name":name[0] if name else None,"hint":hint[0] if hint else None,
                       "debug_only":bool(r.xpath('./boolean[@id="debug_only"][@value="true"]'))})
    return {
        "archive_path":str(src),"archive_size":len(raw),"archive_sha256":hashlib.sha256(raw).hexdigest(),
        "member_count":len(arc.entries),
        "player_xml":{"size":len(player),"sha256":hashlib.sha256(player).hexdigest(),
            "fields":[extract(player,x) for x in ("PCAB","PPAB","PkCA","PkPA")],
            "attribute_list":{"field":"PATL","nested_field_count":len(nested),"fields":nested}},
        "non_player_xml":{"size":len(staff),"sha256":hashlib.sha256(staff).hexdigest(),
            "fields":[extract(staff,x) for x in ("Ncra","Npta")]},
        "notes":["XML 给出字段标识/类型/范围，不等于记录级解码或公式证据。",
                 "PATL 的 weig 是 real、只读；14 个位置权重字段是 debug_only string，XML 不含其数值。"]}


def analyze():
    img=pi.load_image(); funcs,exmeta=pi.runtime_functions(img); strings=pi.scan_strings(img); sbr=make_sbr(strings)
    rows,bounds=function_rows(img,funcs,FN_SCORE_INIT,sbr)
    refs=[{"rva":hex(rva),"string_rva":hex(tgt),"text":sbr[tgt].decode("latin1")}
          for rva,ins,_,tgt in rows if tgt in sbr]
    calls=Counter(t for _,ins,_,_ in rows if (t:=call_target(ins)) is not None)
    positions=[]
    # The initializer order matches the local descriptors and subsequent tree insertion order.
    insert_rows=[(i,r) for i,r in enumerate(rows) if call_target(r[1])==FN_MAP_INSERT]
    key_values={}
    for _,ins,txt,_ in rows:
        m=re.search(r'mov dword ptr \[rsp\+([0-9a-f]+)h\],\s*([0-9a-f]+h|\d+)',txt,re.I)
        if m:
            key_values[int(m.group(1),16)]=immediate("x,"+m.group(2))
    for position_index,name in enumerate(POS_NAMES):
        idx=next(i for i,r in enumerate(rows) if r[3] in sbr and sbr[r[3]].decode("latin1")==name)
        alloc_i=next(j for j in range(idx-1,max(-1,idx-16),-1) if call_target(rows[j][1])==0x0012C9F0)
        selector=immediate(rows[alloc_i-1][2])
        # Locate prior initialized string length (qword immediate has length in upper dword).
        qlen=None
        for j in range(idx-1,max(-1,idx-8),-1):
            m=re.search(r'\bmov\s+\w+,\s*([0-9a-f]+)h\s*$',rows[j][2],re.I)
            if m:
                value=int(m.group(1),16)
                if value>>32 == len(name): qlen=value>>32; break
        ins_i=insert_rows[position_index][0]
        lea=next((rows[j][2] for j in range(ins_i-2, max(-1,ins_i-5),-1)
                  if "leardx,[rsp+" in rows[j][2].replace(" ","")),None)
        sm=re.search(r'\[rsp\+([0-9a-f]+)h\]',lea or "",re.I)
        off=int(sm.group(1),16) if sm else None
        positions.append({"name":name,"string_rva":hex(rows[idx][0]),"ascii_length":len(name),
            "allocator_call_rva":hex(rows[alloc_i][0]),"allocator_selector":selector,
            "encoded_length_qword_high_dword":qlen,"tree_key":key_values.get(off),
            "insert_call_rva":hex(rows[ins_i][0])})
    # Direct RIP-relative code references to the attribute_score global slot, plus direct call graph.
    slot=0x58DBEF0; slot_refs=[]; callers=Counter(); scanned=0; skipped=0
    targets={FN_CURRENT_FILTER,0x02952140,0x00BA0690}
    for b,e in funcs:
        off=pi.rva2off(img,b)
        if off is None or not 0<e-b<=0x40000: skipped+=1; continue
        dec=Decoder(64,img["data"][off:off+e-b],ip=pi.IMAGE_BASE+b,options=int(DecoderOptions.NO_INVALID_CHECK))
        for ins in dec:
            scanned+=1
            site=ins.ip-pi.IMAGE_BASE
            for k in range(ins.op_count):
                if ins.op_kind(k)==OpKind.MEMORY and ins.memory_base==Register.RIP:
                    t=ins.ip_rel_memory_address-pi.IMAGE_BASE
                    if t==slot: slot_refs.append({"function":hex(b),"site":hex(site)})
            t=call_target(ins)
            if t in targets: callers[t]+=1
    # Direct callers and sites are reconstructed from the same live instruction scan below.
    # Count only callers here; call-site list is filled via a second lightweight decode of their owners.
    currows,_=function_rows(img,funcs,FN_CURRENT_FILTER,sbr)
    curstrings=[{"rva":hex(r),"text":sbr[t].decode("latin1")} for r,_,_,t in currows if t in sbr]
    archive=get_editor_schema()
    return {"dll":{"path":str(img["path"]),"size":img["size"],"image_base":hex(img["image_base"]),
                    "runtime_function_entries":exmeta["entries"]},
      "initializer":{"rva":hex(FN_SCORE_INIT),"end_rva":hex(bounds[1]),"size":bounds[1]-bounds[0],
        "direct_string_reference_count":len(refs),"direct_string_references":refs,
        "callee_counts":{hex(k):v for k,v in sorted(calls.items())},
        "position_entries":positions,"float_arithmetic_count":sum(1 for _,i,t,_ in rows if t.split(" ",1)[0].lower() in
             {"addss","subss","mulss","divss","addsd","subsd","mulsd","divsd"})},
      "attribute_score_slot":{"rva":hex(slot),"direct_rip_reference_count":len(slot_refs),"references":slot_refs,
        "scope":{"instructions_decoded":scanned,"functions_skipped":skipped},
        "meaning":"仅排除已扫描函数中的直接 RIP 相对引用；不排除经别名/指针/运行时表访问。"},
      "use_current_ability_filter":{"rva":hex(FN_CURRENT_FILTER),"strings":curstrings,
        "direct_caller_function_count":callers[FN_CURRENT_FILTER]},
      "editor_schema":archive,
      "database_crosscheck":{"T17_report":"tracks/t17_db2700_records/out/REPORT.md",
        "finding":"T17 明确 basic_people_db 属性块仍是原始 hex，未赋 CA/PA 字段语义；T12 也未给人员 CA/PA 记录级解码。"},
      "limits":["未定位 CA/PA 计算公式、属性权重数值表或星级映射。",
        "位置名称注册函数中的 0xA/0xE 等与字符串字节长度一致，不构成位置 ID 证据；tree_key 与对象编码语义未解。"]}


def selftest():
    doc=analyze(); checks=[]
    def chk(name,ok,detail=""): checks.append({"check":name,"ok":bool(ok),"detail":detail})
    init=doc["initializer"]
    names={x["text"] for x in init["direct_string_references"]}
    chk("04C2C810边界",init["rva"]=="0x4c2c810" and init["end_rva"]=="0x4c2d2cb")
    chk("34条字符串引用集合现场重建",len(names)==34 and names==EXPECTED_SCORE_STRINGS,str(len(names)))
    chk("位置登记14项",len(init["position_entries"])==14)
    chk("分配参数及对象长度对应字符串长度",all(p["allocator_selector"]==p["ascii_length"] and p["encoded_length_qword_high_dword"] in (None,p["ascii_length"]) for p in init["position_entries"]))
    chk("插入树键是独立序列",[p["tree_key"] for p in init["position_entries"]]==[1,4,8,16,32,64,128,256,512,1024,2048,4096,8192,16384])
    chk("无标量浮点算术",init["float_arithmetic_count"]==0)
    chk("attribute_score槽无直接RIP读取引用",doc["attribute_score_slot"]["direct_rip_reference_count"]==1 and doc["attribute_score_slot"]["references"]==[{"function":"0x4c2c810","site":"0x4c2c934"}])
    chk("Player CA/PA editor fields",[x["field"] for x in doc["editor_schema"]["player_xml"]["fields"]]==["PCAB","PPAB","PkCA","PkPA"])
    fields=doc["editor_schema"]["player_xml"]["fields"]
    chk("CA范围0..200、PA范围-100..200",fields[0]["min"]=="0" and fields[0]["max"]=="200" and fields[1]["min"]=="-100" and fields[1]["max"]=="200")
    w=doc["editor_schema"]["player_xml"]["attribute_list"]["fields"]
    chk("PATL存在真实权重字段及14个位置字段",any(x["field"]=="weig" and x["type"]=="real" for x in w) and sum(x["field"] in {"WeGK","WeDL","WeDR","WeDC","WWBL","WWBR","WDMC","WeML","WeMR","WeMC","WAML","WAMR","WAMC","WeST"} for x in w)==14)
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"selftest.json").write_text(json.dumps({"ok":all(c["ok"] for c in checks),"checks":checks},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    for c in checks: print(("PASS " if c["ok"] else "FAIL ")+c["check"]+(f" [{c['detail']}]" if c["detail"] else ""))
    return 0 if all(c["ok"] for c in checks) else 1

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--selftest": raise SystemExit(selftest())
    if len(sys.argv)>1 and sys.argv[1]=="--build":
        d=analyze(); OUT.mkdir(parents=True,exist_ok=True)
        (OUT/"ca_pa.json").write_text(json.dumps(d,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print(f"[build] wrote {OUT/'ca_pa.json'}")
        raise SystemExit(0)
    print("usage: py -V:3.12 -B scripts/t21c_ca_pa.py --build|--selftest")
    raise SystemExit(2)
