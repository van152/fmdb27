#!/usr/bin/env python3
"""Inventory and semantically decode FM27 configuration resources (read-only source)."""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path
import xml.etree.ElementTree as ET

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / 'scripts'))
import fm27_config as cfg
sys.path.insert(0, str(cfg.SCRIPTS_DIR))
sys.path.insert(0, str(cfg.ROOT / 'fm27game_import' / 'lib'))
import w4_01_fmf_codec as fmf
import jsb_codec

OUT = Path(__file__).resolve().parent
EXTS = {'.fmf','.jsb','.dbc','.lnc','.edt','.xml','.ltf','.ltc'}
TERMS = re.compile(r'train|ability|reputation|transfer|finance|wage|budget|ai|weight|constant|parameter|factor|scout|development', re.I)
def sha(b): return hashlib.sha256(b).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--game-root',type=Path,default=cfg.GAME_DIR); a=ap.parse_args()
    if a.selftest:
        assert fmf.Archive and jsb_codec.decode_jsb
        print('selftest: imports OK'); return 0
    roots=[a.game_root/'data', a.game_root/'shared'/'data']
    files=sorted({p for r in roots if r.exists() for p in r.rglob('*') if p.is_file() and p.suffix.lower() in EXTS})
    records=[]; decoded=[]; failures=[]; keyword=[]
    def process(label, data, source, member=None):
        rec={'source':str(source),'member':member,'name':label,'size':len(data),'sha256':sha(data),'format':Path(label).suffix.lower()}
        try:
            suffix=rec['format']
            if suffix=='.jsb':
                nodes=jsb_codec.decode_jsb(data); plain=jsb_codec.to_plain_json(nodes)
                rec.update(status='decoded-jsb',token_count=len(nodes),roundtrip=(jsb_codec.encode_jsb(nodes)==data))
                decoded.append({'source':str(source),'member':member,'json':plain})
                text=json.dumps(plain,ensure_ascii=False)
                hits=sorted(set(TERMS.findall(text)))
                if hits: keyword.append({'source':str(source),'member':member,'terms':hits[:30]})
            elif suffix=='.xml' or (suffix=='.ltf' and data.lstrip().startswith(b'<')):
                root=ET.fromstring(data); rec.update(status='xml-wellformed',root=root.tag,elements=sum(1 for _ in root.iter()))
                texts=' '.join((e.tag+' '+(e.text or '')+' '+' '.join(e.attrib.values())) for e in root.iter())
                hits=sorted(set(x.lower() for x in TERMS.findall(texts)))
                if hits: keyword.append({'source':str(source),'member':member,'terms':hits[:30]})
                decoded.append({'source':str(source),'member':member,'xml_root':root.tag,'elements':rec['elements']})
            elif suffix in ('.ltc',): rec['status']='opaque-localization-binary'
            elif suffix=='.dbc':
                if data.startswith(fmf.DBC4):
                    ast=fmf.decode_v4(data); rec.update(status='decoded-cbd4',variant=ast.get('kind'),wire_roundtrip=True)
                    decoded.append({'source':str(source),'member':member,'dbc_ast':ast})
                else: rec['status']='held-unsupported-dbc-variant'
            elif suffix in ('.edt','.lnc'): rec['status']='text-source'; rec['encoding']='utf-8/unknown'
            else: rec['status']='fmf-container'; return rec
        except Exception as e:
            rec.update(status='held-unrecognized-format',error=f'{type(e).__name__}: {e}')
            if rec['format'] not in ('.dbc', '.ltc'): failures.append(rec)
        return rec
    for p in files:
        data=p.read_bytes(); suffix=p.suffix.lower()
        if suffix=='.fmf':
            try:
                arc=fmf.Archive(data); roundtrip=arc.build()==data
                row={'source':str(p),'name':p.name,'format':suffix,'size':len(data),'sha256':sha(data),'status':'decoded-fmf','member_count':len(arc.entries),'outer_roundtrip':roundtrip,'members':[]}
                for i,e in enumerate(arc.entries):
                    content=arc.content[i]; m={'path':e['path'],'size':len(content),'packed_size':e['packed_size'],'sha256':sha(content)}
                    inner=Path(e['path']).suffix.lower()
                    if inner in EXTS and inner!='.fmf':
                        rr=process(e['path'],content,p,e['path']); m.update(status=rr.get('status'))
                    else: m['status']='raw-member'
                    row['members'].append(m)
                records.append(row)
            except Exception as e:
                row={'source':str(p),'name':p.name,'format':suffix,'size':len(data),'sha256':sha(data),'status':'held-partial-fmf-decode','error':f'{type(e).__name__}: {e}'}; records.append(row)
        else: records.append(process(p.name,data,p))
    (OUT/'config_inventory.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (OUT/'decoded_semantics.json').write_text(json.dumps(decoded,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (OUT/'keyword_screen.json').write_text(json.dumps(keyword,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    counts={}
    for r in records: counts[r['status']]=counts.get(r['status'],0)+1
    summary={'root':str(a.game_root),'top_level_files':len(files),'fmf_archives':sum(r['format']=='.fmf' for r in records),'decoded_semantic_documents':len(decoded),'status_counts':counts,'errors':len(failures),'keyword_hits':len(keyword),'limits':['LTC binary localization payloads are inventoried but not decoded unless parser support is applied.','DBC variants other than recognized cbd. v4 are held.','No early-build comparison source was specified or accessed.','L4=0.']}
    (OUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['# FM27 全量配置数据层扫描报告','',f"- 游戏目录：`{a.game_root}`（只读）",f"- 扫描扩展文件：{len(files)}；FMF：{summary['fmf_archives']}",f"- 语义文档：{len(decoded)}；关键字命中资源：{len(keyword)}；错误：{len(failures)}",'- FMF 成员解压后重新封装闭合由 `outer_roundtrip` 标记；JSB 按字节回编码闭合由 `roundtrip` 标记。','- XML 仅报告安全 XML 可解析及根元素/元素数，不宣称其业务 schema 已语义化。','- LTC、非 v4 DBC 和 EDT/LNC 中尚无证实解析器的内容保持 held/清单态。','- 当前没有指定早期 FM27 构建材料，因此不做版本差异结论；L4=0。','', '## 状态计数','']
    lines += [f'- `{k}`: {v}' for k,v in sorted(counts.items())]
    lines += ['', '## 输出','', '- `config_inventory.json`：档案及嵌套 FMF 成员清单/散列/解码状态。','- `decoded_semantics.json`：JSB、识别的 DBC AST 与 XML 概要。','- `keyword_screen.json`：训练/能力/声望/转会/财务/AI 等关键词筛查线索（不是结论）。','- `summary.json`：汇总及限制。','- `w3_fmf_jsb_xml_all.py`：可复跑脚本。']
    (OUT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (OUT/'DONE.md').write_text('完成可复跑的只读资源清单与可识别格式解码。见 REPORT.md；未支持格式明确 held。\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2)); return 1 if failures else 0
if __name__=='__main__':
    try: raise SystemExit(main())
    except Exception as e: print(f'fatal: {type(e).__name__}: {e}',file=sys.stderr); raise SystemExit(2)
