"""Rebuild the offline audit, check measured invariants, and write a fail-closed verdict."""
import json
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
import fm24_vs_fm27_ca_struct_diff as audit

OUT = Path(__file__).resolve().parent


def save(name, data):
    path = OUT / name
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    temp.replace(path)


def verify():
    d = audit.analyze()
    rows, feet, pens, pools = (d[k] for k in ('matrix','feet24','penalties24','pools'))
    checks = {}
    for k, n in [('matrix_model',1540),('matrix_shifted',1540),('alternate',1540),('weights27_model',756),
                 ('feet_shifted',205),('feet_model27',205),('penalty24',130),('penalty27',234),('penalty_common',6)]:
        checks[k] = d[k]['n'] == d[k]['exact'] == n and d[k]['max_abs'] == 0
    checks['paired_output_difference'] = d['matrix_native']['exact']==0 and d['matrix_native']['n']==1540
    checks['matrix_distribution'] = Counter(r['fm24'] for r in rows)=={1:1526,2:14}
    checks['sensitivity'] = d['sensitivity']['n']==1512 and d['sensitivity']['exact']==572
    checks['weakfoot_profiles'] = Counter(r['kind'] for r in feet)=={'st_lf_sweep_r100':50,'st_rf_sweep_l100':50,'mc_grid':100,'multipos':5} and d['feet_native_key_overlap']==0 and Counter(r['rca'] for r in feet)=={1:204,87:1}
    checks['penalty_outputs'] = all([r['out_r8'],r['out_r9']]==r['model_out'] for r in pens)
    checks['back_front_masks'] = {r['mask']:r['rax'] for r in pens if r['back_front']}=={0x4004:5,0x4008:5,0x4010:5,0x601c:11,0x7ffd:100,0x7fff:100}
    checks['penalty_keys'] = len({r['mask'] for r in pens})==130 and audit.load(audit.F24/'WAVE4_FM24_DONE.json')['f1_oracles']=={'ca_14x54_calls':1540,'pos_pen_calls':130,'weakfoot_calls':205}
    checks['fallback'] = all(tuple(d['binary'][y]['fallback'])==audit.model.FALLBACK for y in ('24','27'))
    for y, first, branch, bytecode in [('24',0x1a8,'0x19cf5d0','0f 43 c3'),('27',0x1ec,'0x175c0f5','44 0f 43 ce')]:
        s = d['binary'][y]
        checks['branch_'+y] = any(i['rva']==branch and i['code']==bytecode for i in s['asm'])
        checks['updater_'+y] = [(r['src'],r['dst']) for r in s['slots']]==[(first+4*i,first+4*i+64) for i in range(16)] and sum('0x3d091' in i['op'] for i in s['updater'])==16 and sum('0x61a8' in i['op'] for i in s['updater'])==16
        checks['rtti_'+y] = s['container_rtti']==('.?AVNATIONAL_TEAM_CONTAINER@db@@',0)
    checks['pool_identity'] = [(r['t0'],r['t1'],r['same_ptr'],r['same_vptr'],r['differing_bytes']) for r in pools]==[(3000,3000,0,0,0),(3000,3000,0,0,0),(3000,40,10,10,9)]
    pl = pools[1]
    checks['player_shape'] = pl['t0_types']['0x5a4e958']['count']==1771 and pl['t0_types']['0x5c7e798']['count']==1229 and pl['pos_valid']==pl['attrs_valid']==3000
    checks['player_fields'] = all([pl['fields'][k]['min'],pl['fields'][k]['max']]==v for k,v in {'ca':[14,184],'pa':[14,200],'rep0':[421,9991],'rep1':[608,10000],'rep2':[10,10000],'valuation':[0,300000000]}.items())
    checks['layout27'] = d['fm27_layout']['n']==12815 and set(d['fm27_layout']['exact'].values())=={12815}
    checks['hook_window'] = d['hooks']['upd_0x1407F20']['total_hits']==0
    save('comparison.json',d)
    return dict(all_pass=all(checks.values()), scope='离线证据和回归校验通过率。未取得 FM24 运行时原表或正确 ABI 的动态矩阵。', checks=checks,
                metrics={k:v for k,v in d.items() if isinstance(v,dict) and 'mae' in v},
                ca_original_equal=False, raw_weights24_equal_to_27=None, correct_abi_fm24_matrix_calls=0,
                alternate_weight_witness={'position':'DL','attr_index':0,'original':2,'alternative':3,'matrix_changes':1540-d['alternate']['exact']},
                findings={'ca':'[L4-真机动态实锤] 同一采集缓冲的两代返回值 0/1540 相等。模型按 FM24 ABI 错位解释后 1540/1540 命中。',
                          'pos':'[L4-真机动态实锤] FM24 有 130 个唯一输入。与 FM27 的同参交集为 6 个，返回值全部匹配。',
                          'feet':'[L3-静态反汇编确认] 两脚选择分支及 15 个回退 float 一致。两套 205 行实测的模式和完整预期输入交集为空。',
                          'pools':'[L4-真机动态实锤] pool1 T0 为 3000 个球员或球员兼职员对象，T1 同指针数为 0。',
                          'updater':'[L3-静态反汇编确认] 两代各 16 对槽，成对偏移差 +0x40，跨代同号槽迁移 +0x44。'},
                samples={'matrix_each':len(rows),'feet24':len(feet),'feet27':len(d['feet27']),'feet_native_key_overlap':d['feet_native_key_overlap'],
                         'penalty24':len(pens),'penalty27':d['penalty27']['n'],'penalty_common':d['penalty_common']['n'],
                         'pools':[{'t0':r['t0'],'t1':r['t1'],'same_ptr':r['same_ptr'],'changed_bytes':r['differing_bytes']} for r in pools]},
                detail_file='comparison.json')


if __name__=='__main__':
    try:
        if not __debug__:
            raise RuntimeError('Run without -O so input assertions are active')
        result=verify()
    except Exception as exc:
        save('verification.json',dict(all_pass=False,error=f'{type(exc).__name__}: {exc}'))
        raise
    save('verification.json',result)
    print(json.dumps({'all_pass':result['all_pass'],'checks':len(result['checks']),'failed':[k for k,v in result['checks'].items() if not v]}))
    sys.exit(0 if result['all_pass'] else 1)
