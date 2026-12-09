#!/usr/bin/env python3
"""只读核验 T32 可验证的静态入口/实机镜像；不读写非目标内存。"""
from __future__ import annotations
import argparse, json, struct, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BROKER = ROOT / "scripts" / "t25_live_broker.py"
OUT = Path(__file__).resolve().parent / "verify_result.json"

def read_rva(pid: int, rva: int, size: int):
    p = subprocess.run([sys.executable, str(BROKER), "--pid", str(pid), "read-rva", hex(rva), str(size)], capture_output=True, text=True, timeout=45)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or p.stdout.strip())
    return json.loads(p.stdout)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--pid',type=int,default=29412); a=ap.parse_args()
    checks=[]; base=None
    def add(name, ok, detail): checks.append({"name":name,"ok":bool(ok),"detail":detail})
    try:
        d=read_rva(a.pid,0x1B6640,7); base=int(d['module_base'],16); code=bytes.fromhex(d['hex'])
        add('live_MATCH_PLAYER_distance_function_signature',code==bytes.fromhex('488b8180020000'),f"pid={a.pid}, base={hex(base)}, bytes={code.hex()}")
        block=read_rva(a.pid,0x1B6691,51); block_bytes=bytes.fromhex(block['hex'])
        expected_block=bytes.fromhex('f20f108140010000f20f100a0f5cc10f59c0f30f16c8f30f58c80f57c0f30f51c1488b81201e0000f30f584068f30f114068eb')
        add('live_MATCH_PLAYER_SSE_arithmetic_block',block_bytes==expected_block,f"rva=0x1B6691, bytes={block_bytes.hex()}")
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from reimpl_me_duels_engine import self_test
        test=self_test(5000)
        add('reimplementation_5000_vector_software_self_test',test['failed']==0,f"{test}; not a native game backtest")
        v=read_rva(a.pid,0x4E1D4E0,8); raw=bytes.fromhex(v['hex']); fn=struct.unpack('<Q',raw)[0]
        expected=base+0xECC870
        add('live_MATCH_COORDINATOR_vtable_first_entry',fn==expected,f"entry={hex(fn)}, expected={hex(expected)}")
        g=read_rva(a.pid,0x586B690,8); gp=struct.unpack('<Q',bytes.fromhex(g['hex']))[0]
        canonical=0x10000 <= gp < 0x0000800000000000
        add('live_MATCH_COORDINATOR_singleton_pointer_canonical',canonical,f"global_value={hex(gp)}")
        try:
            p=subprocess.run([sys.executable,str(BROKER),'--pid',str(a.pid),'read-va',hex(gp),'8'],capture_output=True,text=True,timeout=45)
            target=json.loads(p.stdout) if p.stdout.strip() else {}
            readable=p.returncode==0 and 'hex' in target
            first=struct.unpack('<Q',bytes.fromhex(target['hex']))[0] if readable else 0
            add('live_MATCH_COORDINATOR_singleton_target_readable',readable,target.get('hex',p.stderr.strip() or target.get('error','unreadable')))
            add('live_MATCH_COORDINATOR_singleton_vtable_matches',readable and first==base+0x4E1D4E0,f"object_vtable={hex(first)}, expected={hex(base+0x4E1D4E0)}")
        except Exception as e:
            add('live_MATCH_COORDINATOR_singleton_target_readable',False,f'{type(e).__name__}: {e}')
    except Exception as e:
        add('live_read_channel',False,f"read failed: {type(e).__name__}: {e}")
    passed=sum(c['ok'] for c in checks); failed=len(checks)-passed
    result={"track":"T32-02","pid":a.pid,"module_base":hex(base) if base else None,"all_pass":failed==0,"checks":checks,"summary":{"total":len(checks),"passed":passed,"failed":failed},"safety":"仅调用 t25_live_broker.py ReadProcessMemory 只读接口；未调试、未写内存、未挂起线程、未全量 dump。","scope_note":"PASS 表示原生入口/运算块/vtable/对象指针检查及重实现的确定性软件自检通过；5,000 输入非原生回测，不代表五类对抗公式已验证。"}
    OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8'); print(json.dumps(result,ensure_ascii=False,indent=2)); return 0 if failed==0 else 1
if __name__=='__main__': raise SystemExit(main())
