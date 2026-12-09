#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T38 Frida 动态插桩 —— 全权限，且能直接调用游戏自己的函数造 oracle
=================================================================

为什么用它而不是 ctypes 调试器
------------------------------
- `Interceptor.attach` 无 4 槽限制，能同时挂几百个函数
- `onLeave` 能拿**返回值**（ctypes 断点做不到）
- `Thread.backtrace` 直接给调用链
- `NativeFunction` 能**直接调用游戏内部函数** —— 这是最关键的一条：
  用任意合成输入喂给 `0x17590D0`（CA 求解器），就能无限量生成
  "输入→输出" 真值对，不需要存档、不需要打比赛。

命令
----
    probe                          看模块/架构
    hook   --rva 0x1605D50 --max 50 [--args 4] [--deref 1:96] [--ret]
    stalk  --rva 0x34B0E0 --max 200         记录目标函数调用了谁
    call   --rva 0x17590D0 --alloc-hex <hex> --arg1 150 --arg2 12 --arg3 0
    scan   --pattern "48 8B ?? E8" [--module game_plugin.dll]
    patch  --rva 0x... --hex 90909090

示例：给 CA 求解器造 oracle
--------------------------
    # 69 字节输入块 = 15 个位置熟练度 + 54 个属性（各 1 字节）
    python t38_frida.py --name fm.exe call --rva 0x17590D0 \\
        --alloc-hex 0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c<54 个属性字节> \\
        --arg1 150 --arg2 12 --arg3 0
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import frida
except ImportError:
    print("需要 frida：pip install frida", file=sys.stderr)
    raise SystemExit(1)

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / "runtime" / "t38"

JS_COMMON = r"""
const MOD = %MOD%;
const RVA = %RVA%;
const ABS = %ABS%;
function base(mod) {
  try { return Module.getBaseAddress(mod); }
  catch (e) { throw new Error('模块未加载: ' + mod); }
}
function target() { return ABS ? ptr(ABS) : base(MOD).add(RVA); }
function hex(p) { try { return p.toString(); } catch (e) { return '0x0'; } }
function dump(p, n) {
  try { return Memory.readByteArray(ptr(p), n); } catch (e) { return null; }
}
"""

JS_PROBE = r"""
rpc.exports = {
  info: function () {
    return {
      arch: Process.arch + '/' + Process.pointerSize,
      modules: Process.enumerateModules()
        .filter(function (m) { return /game_plugin|GameAssembly|fm\.exe|simatch/i.test(m.name); })
        .map(function (m) { return { name: m.name, base: m.base.toString(), size: m.size }; })
    };
  }
};
"""

JS_HOOK = r"""
const MAX = %MAX%, NARGS = %NARGS%, DEREF = %DEREF%, DEREF_SIZE = %DEREF_SIZE%, WANT_RET = %RET%;
let hits = 0;
const addr = target();
Interceptor.attach(addr, {
  onEnter: function (args) {
    if (hits >= MAX) return;
    this._i = hits++;
    const rec = { i: this._i, a: [] };
    for (let i = 0; i < NARGS; i++) rec.a.push(hex(args[i]));
    if (DEREF > 0) {
      rec.d = [];
      for (let i = 0; i < DEREF && i < NARGS; i++) {
        const p = args[i];
        if (p.compare(ptr('0x10000')) > 0) {
          const b = dump(p, DEREF_SIZE);
          rec.d.push(b ? Array.from(new Uint8Array(b)).map(function (x) {
            return ('0' + x.toString(16)).slice(-2); }).join('') : null);
        } else rec.d.push(null);
      }
    }
    try {
      rec.bt = Thread.backtrace(this.context, Backtracer.ACCURATE)
        .slice(0, 6).map(function (x) { return x.toString(); });
    } catch (e) { rec.bt = []; }
    send({ ev: 'call', i: this._i, rec: rec });
    if (hits >= MAX) send({ ev: 'done' });
  },
  onLeave: function (retval) {
    if (WANT_RET && this._i !== undefined)
      send({ ev: 'ret', i: this._i, v: retval.toString() });
  }
});
send({ ev: 'ready', addr: addr.toString() });
"""

JS_STALK = r"""
const MAX = %MAX%;
const addr = target();
const seen = {};
let calls = 0;
Interceptor.attach(addr, {
  onEnter: function () {
    const tid = Process.getCurrentThreadId();
    Stalker.follow(tid, {
      events: { call: true },
      onCallSummary: function (summary) {
        for (const k in summary) {
          const p = ptr(k);
          const m = Process.findModuleByAddress(p);
          const key = m ? (m.name + '+' + p.sub(m.base).toString()) : p.toString();
          seen[key] = (seen[key] || 0) + summary[k];
          calls += summary[k];
        }
      }
    });
    setTimeout(function () { try { Stalker.unfollow(tid); } catch (e) {} }, 30);
  }
});
setTimeout(function () {
  send({ ev: 'summary', calls: calls, funcs: seen });
}, %SECONDS% * 1000);
"""

JS_CALL = r"""
const RET = %RET%, ARGS = %ARGS%, ALLOC = %ALLOC%;
const addr = target();
const argTypes = ARGS.map(function () { return 'pointer'; });
const f = new NativeFunction(addr, RET, argTypes);
let blob = null;
if (ALLOC) {
  blob = Memory.alloc(ALLOC.length);
  blob.writeByteArray(ALLOC);
}
const vals = %VALS%;
const args = vals.map(function (v, i) {
  if (i === 0 && blob) return blob;
  return ptr(v);
});
try {
  const r = f.apply(null, args);
  send({ ev: 'result', v: r.toString(), ret_type: RET });
} catch (e) {
  send({ ev: 'error', msg: e.message });
}
"""

JS_SCAN = r"""
const PAT = %PAT%, MOD = %MOD%, MAX = %MAX%;
const ranges = Process.enumerateRanges('r--').concat(Process.enumerateRanges('rw-'));
let hits = [];
for (let i = 0; i < ranges.length && hits.length < MAX; i++) {
  const r = ranges[i];
  try {
    const res = Memory.scanSync(r.base, r.size, PAT);
    for (let j = 0; j < res.length && hits.length < MAX; j++) hits.push(res[j].address.toString());
  } catch (e) {}
}
send({ ev: 'scan', hits: hits });
"""

JS_PATCH = r"""
const HEX = %HEX%;
const bytes = [];
for (let i = 0; i < HEX.length; i += 2) bytes.push(parseInt(HEX.substr(i, 2), 16));
const addr = target();
Memory.patchCode(addr, bytes.length, function (code) {
  code.writeByteArray(bytes);
});
const back = [];
for (let i = 0; i < bytes.length; i++) back.push(('0' + addr.add(i).readU8().toString(16)).slice(-2));
send({ ev: 'patched', addr: addr.toString(), wrote: HEX, readback: back.join('') });
"""


class Session:
    def __init__(self, name: str | None, pid: int | None):
        self.dev = frida.get_local_device()
        if pid is None:
            procs = [p for p in self.dev.enumerate_processes()
                     if p.name.lower() == (name or "fm.exe").lower()]
            if not procs:
                raise RuntimeError(f"进程 {name or 'fm.exe'} 未运行")
            pid = procs[0].pid
        self.pid = pid
        self.session = self.dev.attach(pid)
        self.events: list[dict] = []

    def run(self, js: str, timeout: float = 30.0, until: str = "done",
            quiet: bool = False) -> list[dict]:
        script = self.session.create_script(js)
        done = {"flag": False}

        def on_msg(msg, data):
            if msg.get("type") == "send":
                p = msg["payload"]
                self.events.append(p)
                if not quiet:
                    print(json.dumps(p, ensure_ascii=False))
                if p.get("ev") == until:
                    done["flag"] = True
            elif msg.get("type") == "error":
                print("[JS ERROR]", msg.get("description", "")[:300], file=sys.stderr)

        script.on("message", on_msg)
        script.load()
        t0 = time.time()
        while not done["flag"] and time.time() - t0 < timeout:
            time.sleep(0.05)
        try:
            script.unload()
        except Exception:
            pass
        return self.events

    def close(self):
        try:
            self.session.detach()
        except Exception:
            pass


def _js(tpl: str, module: str, rva: int | None, addr: int | None = None,
        raw: tuple[str, ...] = (), **kw) -> str:
    """替换 %KEY%。raw 里的键按原样插入（JS 字面量），其余走 json.dumps。"""
    head = (JS_COMMON.replace("%MOD%", json.dumps(module))
            .replace("%RVA%", str(rva or 0))
            .replace("%ABS%", str(addr or 0)))
    body = tpl
    for k, v in kw.items():
        lit = v if k in raw else json.dumps(v)
        body = body.replace(f"%{k}%", lit)
    return head + body


def _rva(a):
    return int(a.rva, 0) if getattr(a, "rva", None) else 0


def _addr(a):
    return int(a.addr, 0) if getattr(a, "addr", None) else 0


def cmd_probe(s: Session, a) -> None:
    s.run(JS_PROBE, timeout=10, until="__never__")
    for e in s.events:
        pass
    # probe 用 rpc，单独处理
    script = s.session.create_script(JS_PROBE)
    script.load()
    info = script.exports_sync.info()
    print(f"PID {s.pid}  {info['arch']}")
    for m in info["modules"]:
        print(f"  {m['name']:32s} {m['base']:>18s}  {m['size']/2**20:8.1f} MB")
    script.unload()


def cmd_hook(s: Session, a) -> None:
    js = _js(JS_HOOK, a.module, _rva(a), _addr(a),
             raw=("RET",), MAX=a.max, NARGS=a.args, DEREF=a.deref,
             DEREF_SIZE=a.deref_size, RET="true" if a.ret else "false")
    ev = s.run(js, timeout=a.seconds, until="done")
    calls = [e["rec"] for e in ev if e.get("ev") == "call"]
    rets = {e["i"]: e["v"] for e in ev if e.get("ev") == "ret"}
    RUNTIME.mkdir(parents=True, exist_ok=True)
    p = RUNTIME / f"hook_{_rva(a) or _addr(a):x}_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    with p.open("w", encoding="utf-8") as f:
        for c in calls:
            c["ret"] = rets.get(c["i"])
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"\n命中 {len(calls)} 次 -> {p}")
    if calls:
        print("首个调用参数:", calls[0].get("a"))
        print("调用链:", " <- ".join(calls[0].get("bt", [])[:4]))


def cmd_stalk(s: Session, a) -> None:
    js = _js(JS_STALK, a.module, _rva(a), _addr(a), MAX=a.max, SECONDS=a.seconds)
    ev = s.run(js, timeout=a.seconds + 5, until="summary")
    summ = next((e for e in ev if e.get("ev") == "summary"), None)
    if not summ:
        print("未收到摘要")
        return
    items = sorted(summ["funcs"].items(), key=lambda x: -x[1])
    print(f"\n目标函数调用下游 {len(items)} 个函数，共 {summ['calls']} 次调用")
    for k, n in items[:30]:
        print(f"  {n:6d}  {k}")
    RUNTIME.mkdir(parents=True, exist_ok=True)
    p = RUNTIME / f"stalk_{_rva(a) or _addr(a):x}_{datetime.now():%Y%m%d_%H%M%S}.json"
    p.write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"-> {p}")


def cmd_call(s: Session, a) -> None:
    blob = None
    if a.alloc_hex:
        blob = [int(a.alloc_hex[i:i + 2], 16) for i in range(0, len(a.alloc_hex), 2)]
    vals = [int(a.arg0, 0) if a.arg0 else 0,
            int(a.arg1, 0) if a.arg1 else 0,
            int(a.arg2, 0) if a.arg2 else 0,
            int(a.arg3, 0) if a.arg3 else 0]
    nargs = a.nargs
    vals = vals[:nargs]
    js = _js(JS_CALL, a.module, _rva(a), _addr(a),
             RET=a.ret_type, ARGS=["pointer"] * nargs, ALLOC=blob, VALS=vals)
    ev = s.run(js, timeout=15, until="result")
    res = next((e for e in ev if e.get("ev") in ("result", "error")), None)
    if res is None:
        print("无返回（可能超时或崩溃）")
        return
    if res["ev"] == "error":
        print("调用出错:", res["msg"])
        return
    v = int(res["v"], 16) if res["v"].startswith("0x") else int(res["v"])
    print(f"{a.module}+{a.rva} = {v}  ({res['v']})")


def cmd_scan(s: Session, a) -> None:
    js = _js(JS_SCAN, a.module, 0, PAT=a.pattern, MAX=a.max)
    ev = s.run(js, timeout=a.seconds, until="scan")
    hits = next((e["hits"] for e in ev if e.get("ev") == "scan"), [])
    print(f"{len(hits)} 命中")
    for h in hits[:a.max]:
        print(" ", h)


def cmd_patch(s: Session, a) -> None:
    js = _js(JS_PATCH, a.module, _rva(a), _addr(a), HEX=a.hex)
    ev = s.run(js, timeout=10, until="patched")
    for e in ev:
        if e.get("ev") == "patched":
            ok = e["wrote"].lower() == e["readback"].lower()
            print(f"patch {e['addr']}: 写入 {e['wrote']} 读回 {e['readback']}  "
                  f"{'OK' if ok else '不一致'}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="T38 Frida 全权限插桩")
    ap.add_argument("--pid", type=int)
    ap.add_argument("--name", default="fm.exe")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("probe")

    p = sub.add_parser("hook")
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--rva"); g.add_argument("--addr")
    p.add_argument("--module", default="game_plugin.dll")
    p.add_argument("--max", type=int, default=50); p.add_argument("--args", type=int, default=4)
    p.add_argument("--deref", type=int, default=0); p.add_argument("--deref-size", type=int, default=96)
    p.add_argument("--ret", action="store_true"); p.add_argument("--seconds", type=float, default=60)

    p = sub.add_parser("stalk")
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--rva"); g.add_argument("--addr")
    p.add_argument("--module", default="game_plugin.dll")
    p.add_argument("--max", type=int, default=200); p.add_argument("--seconds", type=float, default=10)

    p = sub.add_parser("call")
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--rva"); g.add_argument("--addr")
    p.add_argument("--module", default="game_plugin.dll")
    p.add_argument("--ret-type", default="uint32",
                   choices=["uint8", "int8", "uint16", "int16", "uint32", "int32",
                            "uint64", "int64", "float", "double", "pointer", "void"])
    p.add_argument("--nargs", type=int, default=4)
    p.add_argument("--alloc-hex", help="分配一块内存写入该 hex，作为 arg0 指针")
    for i in range(4):
        p.add_argument(f"--arg{i}", default="0")

    p = sub.add_parser("scan")
    p.add_argument("--pattern", required=True); p.add_argument("--module", default="game_plugin.dll")
    p.add_argument("--max", type=int, default=20); p.add_argument("--seconds", type=float, default=60)

    p = sub.add_parser("patch")
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--rva"); g.add_argument("--addr")
    p.add_argument("--module", default="game_plugin.dll")
    p.add_argument("--hex", required=True)

    a = ap.parse_args(argv)
    s = Session(a.name, a.pid)
    try:
        {"probe": cmd_probe, "hook": cmd_hook, "stalk": cmd_stalk,
         "call": cmd_call, "scan": cmd_scan, "patch": cmd_patch}[a.cmd](s, a)
    finally:
        s.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
