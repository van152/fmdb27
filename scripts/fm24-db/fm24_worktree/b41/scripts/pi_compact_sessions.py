#!/usr/bin/env python
r"""批量压缩已完成的 pi agent 会话（pi --mode rpc, type=compact）。

按用户要求：每分钟压缩一个，减少并发压缩对端点/机器的压力。

判定"已完成"：会话 .jsonl 最近 --min-age 秒内无写入（活跃会话正在被
pi 进程追加，压缩会冲突）。已压缩过（末条目 type=compaction）的跳过。

用法（PowerShell）:
  python scripts\pi_compact_sessions.py             # 全量候选
  python scripts\pi_compact_sessions.py --dry-run   # 只列出候选
  python scripts\pi_compact_sessions.py --only 01a1dabb-d7f5
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


def pi_command(session_path: Path) -> list[str]:
    """解析 pi 可执行（Windows 上是 pi.cmd，需经 cmd /c 启动）。"""
    resolved = shutil.which("pi") or "pi"
    if resolved.lower().endswith((".cmd", ".bat")):
        return ["cmd", "/c", resolved, "--mode", "rpc", "--session", str(session_path)]
    return [resolved, "--mode", "rpc", "--session", str(session_path)]

ROOT = Path(__file__).resolve().parents[1]
SESSION_DIR = Path.home() / ".pi/agent/sessions" / ("--" + "".join(
    ch if ch.isalnum() else "-" for ch in str(ROOT)) + "--")
LOG_FILE = ROOT / "logs" / "pi_compact.log"
CWD = str(ROOT)


def log(msg: str) -> None:
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def last_entry_type(path: Path) -> str | None:
    """读 jsonl 最后一个非空行的 type 字段。"""
    try:
        with path.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 65536))
            tail = f.read().decode("utf-8", "replace")
        lines = [l for l in tail.splitlines() if l.strip()]
        if not lines:
            return None
        return json.loads(lines[-1]).get("type")
    except Exception:
        return None


def has_pending_work(path: Path) -> bool:
    """最后一条 assistant 消息若仍挂着工具调用/非纯文本内容，视为回合未结束，不压。"""
    try:
        with path.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 131072))
            tail = f.read().decode("utf-8", "replace")
        lines = [l for l in tail.splitlines() if l.strip()]
        if not lines:
            return True
        d = json.loads(lines[-1])
    except Exception:
        return True  # 解析不了就保守跳过
    if d.get("type") != "message":
        return True
    msg = d.get("message") or {}
    if msg.get("role") != "assistant":
        return True
    content = msg.get("content")
    if isinstance(content, str):
        return False
    if not isinstance(content, list) or not content:
        return True
    return any(b.get("type") != "text" for b in content if isinstance(b, dict))


def candidates(min_age: float) -> list[Path]:
    now = time.time()
    out = []
    for p in sorted(SESSION_DIR.glob("*.jsonl"), key=lambda p: p.stat().st_mtime):
        age = now - p.stat().st_mtime
        if age < min_age:
            continue  # 活跃会话，跳过
        if last_entry_type(p) == "compaction":
            continue  # 已压缩过
        if has_pending_work(p):
            continue  # 回合未结束（工具调用挂着）——b22 卡死教训
        out.append(p)
    return out


def compact_one(path: Path, timeout: float) -> tuple[bool, str]:
    """对单个会话执行 compact；返回 (成功?, 摘要)。"""
    proc = subprocess.Popen(
        pi_command(path),
        cwd=CWD,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
    )
    try:
        proc.stdin.write(json.dumps({"id": "c1", "type": "compact"}) + "\n")
        proc.stdin.flush()  # stdin 保持打开（无 shutdown 命令，靠 terminate 收尾）
    except Exception as e:
        proc.kill()
        return False, f"发送指令失败: {e}"

    deadline = time.time() + timeout
    events = 0
    try:
        while time.time() < deadline:
            line = proc.stdout.readline()
            if not line:
                break
            try:
                obj = json.loads(line)
            except Exception:
                continue
            t = obj.get("type")
            if t == "response" and obj.get("id") == "c1":
                ok = bool(obj.get("success"))
                data = obj.get("data")
                err = obj.get("error")
                summary = json.dumps(data, ensure_ascii=False)[:300] if data else str(err)
                return ok, summary
            events += 1  # 其他事件（agent 事件流）只计数
        return False, f"超时({timeout:.0f}s)或流提前结束，期间事件数={events}"
    finally:
        proc.kill()
        try:
            proc.wait(timeout=10)
        except Exception:
            pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-age", type=float, default=3600.0,
                    help="会话静默多少秒才算完成（默认 3600；b22 曾在长操作中被 600s 误判压缩卡死）")
    ap.add_argument("--interval", type=float, default=60.0,
                    help="两个会话之间间隔秒数（默认 60，用户指定每分钟一个）")
    ap.add_argument("--timeout", type=float, default=900.0,
                    help="单个 compact 的最长等待秒数（默认 900）")
    ap.add_argument("--only", action="append", default=[],
                    help="只处理会话 ID 含此子串的（可多次）")
    ap.add_argument("--watch", action="store_true",
                    help="守护模式：持续扫描，新交卷的会话逐个压缩（每个间隔 --interval）")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    todo = candidates(args.min_age)
    if args.only:
        todo = [p for p in todo if any(s in p.name for s in args.only)]
    log(f"候选 {len(todo)} 个会话（min_age={args.min_age:.0f}s, interval={args.interval:.0f}s）")
    for p in todo:
        mb = p.stat().st_size / 1e6
        log(f"  候选: {p.stem[-12:]}  {mb:.1f}MB")

    if args.dry_run:
        return

    ok_n = fail_n = 0
    round_no = 0
    while True:  # 单次模式只在第一轮处理后 break
        round_no += 1
        todo = candidates(args.min_age)
        if args.only:
            todo = [p for p in todo if any(s in p.name for s in args.only)]
        if args.watch and not todo:
            time.sleep(args.interval)
            continue
        for i, p in enumerate(todo):
            mb = p.stat().st_size / 1e6
            log(f"开始 compact {i+1}/{len(todo)}: ...{p.stem[-12:]} ({mb:.1f}MB)")
            ok, msg = compact_one(p, args.timeout)
            if ok:
                ok_n += 1
                log(f"完成: ...{p.stem[-12:]} -> {msg}")
            else:
                fail_n += 1
                log(f"失败: ...{p.stem[-12:]} -> {msg}")
            time.sleep(args.interval)
        if not args.watch:
            break
        if round_no == 1:
            log("watch 模式：首轮候选已处理，此后持续扫描新交卷会话（Ctrl+C / kill 结束）")


if __name__ == "__main__":
    main()
