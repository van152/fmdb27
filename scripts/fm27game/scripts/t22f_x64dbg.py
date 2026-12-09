#!/usr/bin/env python3
# T22F · editor.exe 断点取证脚本（降级交付，单实例互斥导致无第二实例，rc=1）
# 运行：py -V:3.12 -B scripts/t22f_x64dbg.py --selftest
import sys, os, json

# 复用工作区随带的 Python 库（lief / iced_x86），不落 __pycache__（-B 已由调用方保证）
TOOLS_PY = r"<work-root>/tools/python"
if TOOLS_PY not in sys.path:
    sys.path.insert(0, TOOLS_PY)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tracks", "t22f_x64dbg", "out")
EXE = r"<game-root>/FootballManager27Pre-GameEditor_0.9.58.0/editor.exe"

def load_json(name):
    p = os.path.join(OUT, name)
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f), p

def selftest():
    import lief
    anchors, ap = load_json("anchors.json")
    hits, hp = load_json("hits.json")

    # 1. 文件存在
    assert os.path.isfile(ap), "anchors.json 缺失"
    assert os.path.isfile(hp), "hits.json 缺失"

    # 2. 从 PE 文件重新推导 Crossing RVA（静态真值，未编造）
    pe = lief.PE.parse(EXE)
    assert pe is not None, "editor.exe 解析失败"
    assert abs(int(pe.optional_header.imagebase, 0) if isinstance(pe.optional_header.imagebase, str) else pe.optional_header.imagebase - 0x140000000) == 0

    cross_rva = int(anchors["strings"]["Crossing"], 0)
    # 定位所在段
    sec = None
    for s in pe.sections:
        if s.virtual_address <= cross_rva < s.virtual_address + s.virtual_size:
            sec = s.name
            break
    assert sec is not None, "Crossing RVA 未落在任何段内"
    assert cross_rva < pe.optional_header.sizeof_image, "Crossing RVA 超出镜像范围"

    # 3. hits.json 为可读 JSON（本次降级交付为空数组）
    assert isinstance(hits, list)

    print(f"[selftest] anchors OK: Crossing=0x{cross_rva:X} 段={sec}")
    print(f"[selftest] hits: {len(hits)} 条（降级交付为空）")
    print("[selftest] RC=0")
    return 0

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    else:
        print("用法：py -V:3.12 -B scripts/t22f_x64dbg.py --selftest")
        sys.exit(2)
