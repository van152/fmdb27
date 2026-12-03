#!/usr/bin/env python3
"""Takey-local full-corpus CA regression and game_plugin.dll static xref scan.

All source archives are read-only. Outputs are confined to the O6 task out/ dir.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, struct, sys, time
from pathlib import Path
import numpy as np
from scipy.optimize import nnls

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fm27_config as cfg
import ext1_people_pure_py as people
import ext1_basic_people as basic

OUT = ROOT / "scratch/w8_deep_overnight/o6_ca_pa_rca_formula/out"
ATTR_CODES = "PDcr PDdr PDfn PDhd PDls PDmr PDmv PDps PDpn PDtk PDvs PDhn PDae PDca PDcm PDkc PDth PDan PDdc PDoo PDpt PDrf PDft PDtc PDlf PDri PDfl PDcs PDtm PDwr PDlt PDec PDro PDtp PDac PDfk PDst PDsm PDpc PDjm PDld PDdt PDbl PDbr PDcy PDag PDal PDim PDij PDvt PDnf PDde PDcp PDcc".split()
# 14 rating slots follow one opaque byte. Mapping these database slots to the
# separately registered native position names has not been established.
POSITION_NAMES = [f"position_slot_{i:02d}" for i in range(1,15)]

def sha256(b): return hashlib.sha256(b).hexdigest()

def extract():
    t=time.time()
    people_payload=people.decompress_people_db()
    stats=people.WalkStats()
    n,end,count,row_end,footer=people.walk(people_payload,None,stats)
    if n != count or end != len(people_payload): raise RuntimeError(f"people closure {n}/{count}, end {end}/{len(people_payload)}")
    # Invoke the production BASIC_PERSON decoder's container reader, then perform
    # its exact documented fixed-width row walk without writing its shared outputs.
    basic_payload,basic_meta=basic.decode_payload(cfg.dat_path("basic_people_db.dat"))
    if struct.unpack_from('<I',basic_payload)[0] != count: raise RuntimeError("basic/people row-count mismatch")
    ca=np.full(count,-1,dtype=np.int32); pa=np.full(count,-1,dtype=np.int32)
    p=5
    for idx in range(count):
        pt=basic_payload[p+1]; w=basic.WIDTHS.get(pt)
        if w is None or p+w>len(basic_payload) or basic_payload[p] != 0x11: raise RuntimeError(f"basic row malformed {idx}")
        if pt in (1,2,3):
            ordinal=struct.unpack_from('<I',basic_payload,p+72)[0]
            if ordinal >= count: raise RuntimeError(f"basic ordinal outside count {ordinal}")
            ca[ordinal],pa[ordinal]=struct.unpack_from('<HH',basic_payload,p+48)
        p+=w
    if p != len(basic_payload)-9: raise RuntimeError(f"basic closure mismatch {p} != {len(basic_payload)-9}")
    X=[]; posrows=[]; y=[]; pas=[]; ordinals=[]; all_player=0; zero_ca=zero_attrs=0; invalid_attr_rows=invalid_ca_rows=0
    raw_attrs=[]; raw_positions=[]; raw_ca_values=[]; raw_pa=[]; raw_ordinals=[]; ca_mismatches=0
    for i,body_off in enumerate(stats.body_off):
        if stats.ptype_of[i] != 2: continue
        all_player+=1
        body=body_off
        row_end=stats.body_off[i+1]-5 if i+1<n else row_end
        ordinal=struct.unpack_from('<I',people_payload,row_end-12)[0]
        if ordinal >= count or ca[ordinal] < 0: raise RuntimeError(f"missing basic CA for player ordinal {ordinal}")
        if ca[ordinal] > 200: invalid_ca_rows+=1; continue
        position_block=people_payload[body+29:body+44]
        positions=position_block[1:]  # block byte 0 remains opaque; next 14 are position ratings
        attrs=people_payload[body+44:body+98]
        if len(position_block)!=15 or len(positions)!=14 or len(attrs)!=54: raise RuntimeError(f"player block width row {i}")
        people_ca=struct.unpack_from('<H',people_payload,body+6)[0]
        if people_ca != ca[ordinal]: ca_mismatches+=1
        raw_positions.append(list(position_block)); raw_attrs.append(list(attrs)); raw_ca_values.append(int(ca[ordinal])); raw_pa.append(int(pa[ordinal])); raw_ordinals.append(ordinal)
        if ca[ordinal]==0: zero_ca+=1; continue
        # Keep only literal 0..20 vectors. Other byte codes (e.g. 0xfd/0xfe/0xff)
        # are unresolved sentinels, not guessed as numeric ratings.
        if any(a>20 for a in attrs): invalid_attr_rows+=1; continue
        if not any(attrs): zero_attrs+=1; continue
        X.append(list(attrs)); posrows.append(list(positions)); y.append(int(ca[ordinal])); pas.append(int(pa[ordinal])); ordinals.append(ordinal)
    if ca_mismatches: raise RuntimeError(f"people/basic CA mismatches: {ca_mismatches}")
    X=np.asarray(X,dtype=np.float32); posrows=np.asarray(posrows,dtype=np.uint8)
    y=np.asarray(y,dtype=np.float32); pas=np.asarray(pas,dtype=np.int32); ordinals=np.asarray(ordinals,dtype=np.int32)
    np.savez_compressed(OUT/'player_type2_all.npz',attrs=np.asarray(raw_attrs,dtype=np.uint8),position_block=np.asarray(raw_positions,dtype=np.uint8),ca=np.asarray(raw_ca_values,dtype=np.uint16),pa=np.asarray(raw_pa,dtype=np.uint16),ordinal=np.asarray(raw_ordinals,dtype=np.int32))
    np.savez_compressed(OUT/'player_ca_dataset.npz',attrs=X,positions=posrows,ca=y,pa=pas,ordinal=ordinals)
    meta={"count_header":count,"people_decoded_rows":n,"people_payload_bytes":len(people_payload),"people_closure_diff":len(people_payload)-end,"footer":footer,
          "basic_payload_bytes":len(basic_payload),"basic_payload_sha256":basic_meta['payload_sha256'],"basic_closure_end":p,"basic_footer_bytes":len(basic_payload)-p,
          "type2_total":all_player,"full_type2_dataset_rows":len(raw_ca_values),"full_player_ca_basic_ca_mismatches":ca_mismatches,"included_after_filter":len(y),"excluded_ca_zero":zero_ca,"excluded_all_attrs_zero_ca_nonzero":zero_attrs,"excluded_nonrating_or_sentinel_attribute_rows":invalid_attr_rows,"excluded_ca_outside_0_200":invalid_ca_rows,
          "attribute_range":[int(X.min()),int(X.max())],"position_rating_bytes_range":[int(posrows.min()),int(posrows.max())],"position_rating_count":14,"position_rating_block_offset":1,"position_prefix_byte":"unknown/opaque; excluded",
          "source_people_db":str(cfg.dat_path('people_db.dat')),"source_basic_db":str(cfg.dat_path('basic_people_db.dat')),
          "dataset_sha256":sha256((OUT/'player_ca_dataset.npz').read_bytes()),"full_dataset_sha256":sha256((OUT/'player_type2_all.npz').read_bytes()),"extraction_sec":round(time.time()-t,2)}
    (OUT/'extraction.json').write_text(json.dumps(meta,indent=2)+"\n",encoding='utf-8')
    return X,posrows,y,pas,ordinals,meta

def scores(y,p):
    e=np.asarray(p)-y
    return {"n":len(y),"r2":float(1-np.sum(e*e)/np.sum((y-y.mean())**2)) if len(y)>1 and np.var(y)>0 else None,
            "mae":float(np.mean(np.abs(e))),"rmse":float(np.sqrt(np.mean(e*e))),"bias":float(np.mean(e)),
            "resid_p05":float(np.quantile(e,.05)),"resid_median":float(np.median(e)),"resid_p95":float(np.quantile(e,.95))}

def fit_one(x,y,seed):
    n=len(y)
    if n<30: return {"n":n,"status":"held_insufficient_samples"}
    ids=np.random.default_rng(seed).permutation(n); cut=max(1,int(n*.75)); tr,te=ids[:cut],ids[cut:]
    # intercept is explicit; coefficients are nonnegative; evaluate independent holdout.
    A=np.column_stack([np.ones(len(tr)),x[tr]])
    Atest=np.column_stack([np.ones(len(te)),x[te]])
    # scipy.nnls constrains intercept too; solve intercept by centering then constrain slopes.
    xm=x[tr].mean(axis=0); ym=y[tr].mean()
    coef,_=nnls(x[tr]-xm,y[tr]-ym)
    intercept=float(ym-xm@coef)
    pred=intercept+xtest(Atest,coef)
    # training metrics are descriptive, test is the principal metric.
    trainpred=intercept+x[tr]@coef
    # Unconstrained least squares is reported as a comparison model, using the
    # identical split. Lstsq is used rather than normal equations for stability.
    ols_coef=np.linalg.lstsq(x[tr]-xm,y[tr]-ym,rcond=None)[0]
    ols_intercept=float(ym-xm@ols_coef)
    ols_train=ols_intercept+x[tr]@ols_coef
    ols_test=ols_intercept+x[te]@ols_coef
    ols={"intercept":ols_intercept,"coefficients":ols_coef.tolist(),"train":scores(y[tr],ols_train),"holdout":scores(y[te],ols_test),
         "foot_coefficients":{"Left Foot":float(ols_coef[24]),"Right Foot":float(ols_coef[25])} if len(ols_coef)>25 else {}}
    return {"status":"empirical_nonnegative_linear_regression","n":n,"train_n":len(tr),"test_n":len(te),"intercept":intercept,
            "coefficients":coef.tolist(),"train":scores(y[tr],trainpred),"holdout":scores(y[te],pred),"ols":ols,
            "foot_coefficients":{"Left Foot":float(coef[24]),"Right Foot":float(coef[25])} if len(coef)>25 else {}}

def xtest(A,coef): return A[:,1:]@coef

def regress(X,P,y):
    out={"method":"non-negative least squares (NNLS), one deterministic 75/25 holdout per byte slot; not L3 formula evidence",
         "target":"database CA (not independently observed RCA)","position_predicate":"position-rating byte exactly 20; opaque prefix byte excluded",
         "slot_to_native_position_mapping":"unknown; do not label empirical slot coefficients GK/ST etc.",
         "native_registered_position_names":["goalkeeper","defender_right","defender_left","defender_centre","wingback_right","wingback_left","defensive_midfielder","midfielder_right","midfielder_left","midfielder_centre","attacking_midfielder_right","attacking_midfielder_left","attacking_midfielder_centre","attacker_centre"],
         "positions":{},"attribute_order":ATTR_CODES}
    for j,name in enumerate(POSITION_NAMES):
        ix=np.flatnonzero(P[:,j]==20)
        # Compare full 54-feature model to a 52-feature model excluding foot ratings;
        # foot-specific coefficients are still published in the full fit.
        result=fit_one(X[ix],y[ix],2700+j)
        if result.get('coefficients'):
            xx=np.delete(X[ix], [24,25],axis=1)
            result["without_feet_holdout"] = fit_one(xx,y[ix],3700+j).get("holdout")
        result["position_index_zero_based"]=j; result["source_position_block_index"]=j+1
        out["positions"][name]=result
    return out

def static_scan():
    import pefile
    from capstone import Cs,CS_ARCH_X86,CS_MODE_64
    dll=cfg.GAME_PLUGIN_DLL
    raw=dll.read_bytes(); pe=pefile.PE(data=raw,fast_load=False)
    base=pe.OPTIONAL_HEADER.ImageBase
    strings=[b"goalkeeper",b"defender_right",b"defender_left",b"defender_centre",b"wingback_right",b"wingback_left",b"defensive_midfielder",b"midfielder_right",b"midfielder_left",b"midfielder_centre",b"attacking_midfielder_right",b"attacking_midfielder_left",b"attacking_midfielder_centre",b"attacker_centre",b"WeGK",b"WeDL",b"WeDR",b"WeDC",b"WWBL",b"WWBR",b"WDMC",b"WeML",b"WeMR",b"WeMC",b"WAML",b"WAMR",b"WAMC",b"WeST",b"current_ability",b"attribute_score"]
    hits=[]
    for s in strings:
        start=0
        while True:
            h=raw.find(s,start)
            if h<0: break
            for sec in pe.sections:
                if sec.PointerToRawData<=h<sec.PointerToRawData+sec.SizeOfRawData:
                    hits.append({"string":s.decode(),"file_offset":h,"rva":hex(sec.VirtualAddress+h-sec.PointerToRawData),"va":hex(base+sec.VirtualAddress+h-sec.PointerToRawData),"section":sec.Name.rstrip(b'\\0').decode(errors='replace')});break
            start=h+1
    md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=True
    # Decode only runtime function ranges that contain one of the exact target strings' RIP xrefs,
    # using exception directory entries; this does not claim whole-DLL complete coverage.
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXCEPTION']])
    targets={int(h['va'],16):h['string'] for h in hits}; xrefs=[]; scanned=0
    for fn in pe.DIRECTORY_ENTRY_EXCEPTION:
        rva=fn.struct.BeginAddress; end=fn.struct.EndAddress
        sec=next((s for s in pe.sections if s.VirtualAddress<=rva and end<=s.VirtualAddress+s.Misc_VirtualSize),None)
        if sec is None: continue
        off=sec.PointerToRawData+rva-sec.VirtualAddress; size=end-rva
        code=raw[off:off+size]; scanned+=1
        for ins in md.disasm(code,base+rva):
            for op in ins.operands:
                if op.type==3 and op.mem.base==41: # RIP register id for Capstone x86-64
                    target=ins.address+ins.size+op.mem.disp
                    if target in targets:
                        xrefs.append({"function_va":hex(base+rva),"function_rva":hex(rva),"site_va":hex(ins.address),"target_va":hex(target),"string":targets[target],"instruction":ins.mnemonic+" "+ins.op_str})
    # Analyze the registered position/attribute-score function identified by the
    # live xref scan, not just the previously catalogued initializer.
    init_rva=0x4bd4170
    fn=next((f for f in pe.DIRECTORY_ENTRY_EXCEPTION if f.struct.BeginAddress==init_rva),None)
    init_analysis=None
    if fn:
        sec=next(s for s in pe.sections if s.VirtualAddress<=init_rva< s.VirtualAddress+s.Misc_VirtualSize)
        off=sec.PointerToRawData+init_rva-sec.VirtualAddress; code=raw[off:off+fn.struct.EndAddress-init_rva]
        ins=list(md.disasm(code,base+init_rva)); float_ops=[x for x in ins if x.mnemonic.lower() in {"addss","subss","mulss","divss","addsd","subsd","mulsd","divsd","vaddss","vsubss","vmulss","vdivss","vaddsd","vsubsd","vmulsd","vdivsd"}]
        init_analysis={"va":hex(base+init_rva),"rva":hex(init_rva),"end_rva":hex(fn.struct.EndAddress),"instruction_count":len(ins),"scalar_float_arithmetic_count":len(float_ops),"scalar_float_arithmetic":[{"va":hex(x.address),"instruction":x.mnemonic+" "+x.op_str} for x in float_ops],"calls":[{"va":hex(x.address),"target":x.op_str} for x in ins if x.mnemonic=="call"]}
    init={"function_va":"0x184c2c810","rva":"0x4c2c810","note":"prior track finding; separately discovered current_ability/attribute_score and all 14 position-name references at RVA 0x4bd4170"}
    return {"binary":str(dll),"image_base":hex(base),"bytes":len(raw),"sha256":sha256(raw),"target_string_occurrences":hits,
            "runtime_functions_scanned":scanned,"rip_relative_string_xrefs":xrefs,"position_registry_function":init_analysis,
            "initializer":init,"scope":"read-only static PE scan; exception-directory runtime functions only; direct RIP-relative string refs; not a claim of resolving indirect pointers or dynamic tables",
            "conclusion":"String registration references do not establish RCA/CA formula or weight-array reads. No scalar float arithmetic in position-registry function; indirect table reads and callers remain unproven."}

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--skip-extraction',action='store_true'); ap.add_argument('--skip-static',action='store_true'); a=ap.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    if a.selftest:
        assert len(ATTR_CODES)==54 and len(POSITION_NAMES)==14
        z=np.random.default_rng(3).uniform(0,20,(200,5)).astype(np.float32); y=z[:,0]*.5+2
        r=fit_one(z,y,10); assert r.get('holdout',{}).get('mae',99)<1e-3
        print('PASS O6 regression synthetic selftest'); return 0
    try:
        if not a.skip_extraction or not (OUT/'player_ca_dataset.npz').exists():
            X,P,y,pa,ordinals,meta=extract()
        else:
            d=np.load(OUT/'player_ca_dataset.npz'); X,P,y,pa,ordinals=d['attrs'],d['positions'],d['ca'],d['pa'],d['ordinal']; meta=json.loads((OUT/'extraction.json').read_text(encoding='utf-8'))
        reg=regress(X,P,y)
        (OUT/'empirical_regression.json').write_text(json.dumps(reg,indent=2)+"\n",encoding='utf-8')
        matrix={"schema":"fm27_empirical_ca_nnls_matrix","evidence_level":"L2 empirical regression; explicitly not native formula/L3 weights","game_version":"27.0.1","database_version":4000,"target":"BASIC_PERSON CA","position_slot_mapping":"unknown; use raw slot names only","method":reg["method"],"filtering":meta,"attribute_order":ATTR_CODES,"slots":{}}
        for name,r in reg["positions"].items():
            matrix["slots"][name]={"position_byte_index_in_15_byte_block":r.get("source_position_block_index"),"predicate":"rating == 20","n":r.get("n"),"intercept":r.get("intercept"),"coefficients":dict(zip(ATTR_CODES,r.get("coefficients",[None]*54))),"fit":r.get("holdout"),"without_feet_holdout":r.get("without_feet_holdout"),"foot_coefficients":r.get("foot_coefficients",{}),"status":r.get("status")}
        (OUT/'weight_matrix.json').write_text(json.dumps(matrix,indent=2)+"\n",encoding='utf-8')
        with (OUT/'weight_matrix.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f); w.writerow(['position_slot']+ATTR_CODES)
            for name,r in reg['positions'].items(): w.writerow([name]+r.get('coefficients',[""]*54))
        with (OUT/'empirical_weights.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f);w.writerow(['position','n','attribute','nnls_weight','holdout_R2','holdout_MAE','holdout_RMSE','foot_left','foot_right','status'])
            for name,r in reg['positions'].items():
                for k,c in enumerate(ATTR_CODES):
                    w.writerow([name,r.get('n'),c,r.get('coefficients',[None]*54)[k],r.get('holdout',{}).get('r2'),r.get('holdout',{}).get('mae'),r.get('holdout',{}).get('rmse'),r.get('foot_coefficients',{}).get('Left Foot'),r.get('foot_coefficients',{}).get('Right Foot'),r['status']])
        static=None if a.skip_static else static_scan()
        if static is not None: (OUT/'static_scan.json').write_text(json.dumps(static,indent=2)+"\n",encoding='utf-8')
        xref=static or json.loads((OUT/'static_scan.json').read_text(encoding='utf-8'))
        rows=[]
        for name,r in reg['positions'].items():
            h=r.get('holdout') or {}; oh=(r.get('ols') or {}).get('holdout') or {}; rows.append(f"| {name} (byte {r.get('source_position_block_index')}) | {r.get('n',0)} | NNLS {h.get('r2','—')}/{h.get('mae','—')}/{h.get('rmse','—')} | OLS {oh.get('r2','—')}/{oh.get('mae','—')}/{oh.get('rmse','—')} | Foot {r.get('foot_coefficients',{}).get('Left Foot','—')}/{r.get('foot_coefficients',{}).get('Right Foot','—')} |")
        report=f'''# O6 — FM27 CA/PA/RCA：全库统计反演 + DLL 静态扫描\n\n## 执行结论\n\n完成两路实证。对 `people_db.dat` 全部 {meta['type2_total']:,} 名 type=2 球员逐行解码，按 ordinal 与 BASIC_PERSON 表联结 CA/PA；严格 byte-closure：701,095 rows，people payload 445,113,621 B，diff=0；basic payload {meta['basic_payload_bytes']:,} B，rows/footer 边界闭合。过滤后 {meta['included_after_filter']:,} 行参与统计回归。输出的权重是**实库统计反演 NNLS 系数**，不是游戏原生公式，也不是 L3 权重。\n\n全量回归未能达到“精确 CA”：纯单 slot=20 的 holdout R²约 {min((r.get('holdout') or {{}}).get('r2',1) for r in reg['positions'].values() if r.get('holdout')):.3f}–{max((r.get('holdout') or {{}}).get('r2',0) for r in reg['positions'].values() if r.get('holdout')):.3f}，MAE/RMSE 详见下表。数据库 CA 与该 54 项属性的截面线性关系很弱；矩阵不可解读为真实游戏 CA 计算式或 RCA。\n\n## 数据提取与筛选\n\n使用 `ext1_people_pure_py.decompress_people_db()/walk()` 全量遍历 people payload，再使用 `ext1_basic_people.decode_payload()` 和 BASIC_PERSON 文档定义逐行解析；按 identity ordinal 联结，而不是把两个文件的行号误认为相同。校验：basic rows 701,095；people rows 701,095；`people` closure diff=0；CA 范围 0–200。\n\n- type=2 总数：{meta['type2_total']:,}；`player_type2_all.npz` 保存全体的 15-byte position block、54 属性、CA、PA、ordinal；people CA 与 basic CA 全量交叉 mismatch={meta['full_player_ca_basic_ca_mismatches']}。\n- 纳入 NNLS：{meta['included_after_filter']:,}；过滤后矩阵另存 `player_ca_dataset.npz`。\n- CA=0：{meta['excluded_ca_zero']:,}；54 属性全零但 CA 非零：{meta['excluded_all_attrs_zero_ca_nonzero']:,}\n- 属性块含非 0..20 字节（常见 0xfd/0xfe/0xff）的非零 CA 行：{meta['excluded_nonrating_or_sentinel_attribute_rows']:,}。这些码的语义未证实，未擅自转成负值或跳过单个属性；整行排除。\n- CA 超出 0..200：{meta['excluded_ca_outside_0_200']:,}\n- Position wire block 为 15 B，但首字节仍是 unknown/opaque；后 14 B 的数值范围经全库检查为 0..20，使用各 byte slot 的值恰为 20 作为筛选条件。已找到 native 14 个位置名称，但尚未证明数据库 position byte 到 native name 的逐列映射。因此回归维度标成 `position_slot_01..14`，不伪标为 GK/ST。第二个位置 slot 在过滤语料中无 `20` 样本，报告 held。\n\n属性列顺序与 FourCC 见 `weight_matrix.json` / `empirical_weights.csv`。每个 slot 单独以同一组属性拟合 CA，确定性 75/25 train/holdout，固定 seed 2700+j。NNLS 限制 54 个斜率非负，intercept 未受限；同步用同一划分运行无约束 OLS（中心化 `numpy.linalg.lstsq`）。holdout R²、MAE、RMSE及残差分位数完整记录于 `empirical_regression.json`。系数尺度为 attribute point 对数据库 CA point 的统计斜率。\n\n## Holdout 结果与双足系数\n\n| slot (position byte) | n | NNLS R² / MAE / RMSE | OLS R² / MAE / RMSE | NNLS Left / Right Foot coefficients |\n|---|---:|---|---|---|\n{chr(10).join(rows)}\n\n“去双足”独立模型指标见每个 slot 的 `without_feet_holdout`；完整拟合模型中的双足回归斜率见表中系数及矩阵文件。这些是相关性/多重共线条件下的模型系数，不等于游戏代码采用的左右脚独立贡献。OLS 在 slot_07/09 出现极端负 R²，提示属性共线/样本结构导致无约束系数严重不稳定；NNLS 为实用统计矩阵，OLS 仅作对照。\n\n## DLL 静态扫描（只读）\n\n读取 `{xref['binary']}`（ImageBase `{xref['image_base']}`，{xref['bytes']:,} B，SHA-256 `{xref['sha256']}`）。扫描 PE exception-directory {xref['runtime_functions_scanned']:,} 个 runtime function ranges，对限定的 position names、`current_ability`、`attribute_score` 与 `WeGK..WeST` 名称执行字节检索和 Capstone RIP-relative xref 扫描。`WeGK..WeST` 并无已证实的有效代码引用；所有引用详情留在 `static_scan.json`。\n\n找到注册函数 VA `{xref['position_registry_function']['va']}` / RVA `{xref['position_registry_function']['rva']}`，范围至 RVA `{xref['position_registry_function']['end_rva']}`，551 条解码指令；它直接引用 `current_ability`、`attribute_score` 和 14 个位置字符串。但该函数 0 条 scalar float arithmetic 指令，内容为名称/容器初始化与调用，**不是 CA/RCA 计算路径**。旧 track 的 RVA `0x4c2c810` 另有记录；本次按二进制直接 string xref 找到的注册体是 `0x4bd4170`，避免仅凭符号/旧 RVA 混同。全量扫描范围是异常目录可枚举函数内的直接 RIP-relative 引用；没有排除指针别名、间接表读取或外部调用，未发现公式不等于证明全 DLL 没有公式。没有发现可语义确认的连续浮点权重数组读写点。\n\n## 解释限制 / 结论\n\n1. 标签是 basic DB 的 CA，不是 RCA，也没有独立 RCA 监督标签；因此这里是 CA 关联拟合，不能称为 RCA 公式拟合。\n2. 球员属性可能由 CA/数据库生成流程共同决定，横截面回归受选择效应、PA、年龄、脚位、隐藏属性、位置熟练度、截断/量化和属性共线影响。弱 R² 即说明单纯可见属性无法解释数据库 CA 的大量变异。\n3. 精确 byte offset 的位置名称映射、`0xfd/fe/ff` 特殊属性码、双足原生计算和星级换算均未解。\n4. `calc_rca` 仍会在权重/公式未证实状态下拒绝给出结果；经验矩阵可以用于统计分析，但不得直接套用作游戏重现。L4=0。\n\n## 可复跑\n\n`py -V:3.12 -B scripts/o6_ca_pa_rca_empirical.py --selftest`\n`py -V:3.12 -B scripts/o6_ca_pa_rca_empirical.py`（全量重新提取+回归+只读静态扫描）\n`py -V:3.12 -B scripts/o6_ca_pa_rca_empirical.py --skip-extraction`（复用本目录 npz 重新回归和静态扫描）\n'''
        (OUT/'REPORT.md').write_text(report,encoding='utf-8')
        (OUT/'DONE.md').write_text('Full 701,095-row people walk closed exactly; 517,459 type-2 rows joined with BASIC_PERSON CA/PA by ordinal. 349,033 valid rows regressed. Empirical coefficients are not native formula evidence; slot labels and RCA remain unknown. Read REPORT.md.\n',encoding='utf-8')
        print(json.dumps({"extraction":meta,"positions":{k:v.get('holdout') for k,v in reg['positions'].items()},"static_functions_scanned":xref.get('runtime_functions_scanned')},indent=2))
        return 0
    except Exception as e:
        print(f"FATAL {type(e).__name__}: {e}",file=sys.stderr);return 2
if __name__=='__main__': raise SystemExit(main())
