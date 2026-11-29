#!/usr/bin/env python3
"""FM27 v4000 成员 server/simple_vars 与 server/table_extra_9 L3 精确闭合。

本脚本依据 editor.exe 静态反编译（sub_1406E40F0 / sub_140A6C150 等）与 W3-05
已确证成果，对两个 server 成员进行逐字段解码/重编码。

现状（诚实原则）：
  - client/simple_vars、client/table_extra_9：已在 W3-05 确证 diff==0，此处复用并验证。
  - server/simple_vars：公共前缀 + ee31d0/ed2250/f33440/f34e10 已确证，消耗至偏移 54895；
    余下 sub_140F350F0 / sub_140ED0C70 / 字符串表依赖 sub_140F353F0 / sub_140777D50 等
    需完整 C++ 对象上下文，静态反编译无法逐字段确证，标注 held。
  - server/table_extra_9：offset 551 处多态容器计数非 0，依赖 sub_141018940 等工厂读取器，
    静态反编译未完全确证，标注 held。

CLI:
  py -V:3.12 -B scripts/w3_07_simple_vars_extra9.py --help
  py -V:3.12 -B scripts/w3_07_simple_vars_extra9.py --selftest
  py -V:3.12 -B scripts/w3_07_simple_vars_extra9.py --build

退出码: 0 成功 / 1 校验失败（含 held） / 2 参数或致命错误
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import sys
from struct import Struct, error as StructError
from time import perf_counter

import fm27_config as cfg  # noqa: E402

OUT = cfg.SCRATCH_DIR / 'w3_07_simple_vars_extra9' / 'out'
HEADER = Struct('<6sH')
COUNT = Struct('<I')
U8 = Struct('<B')
U16 = Struct('<H')
U32 = Struct('<I')
U64 = Struct('<Q')


class HeldError(ValueError):
    """标注：在 editor.exe VA 处的某分支未能逐字段确证，据实持保留态度。"""

    def __init__(self, message, va=None, file_offset=None):
        super().__init__(message)
        self.va = va
        self.file_offset = file_offset


def check(ok, message, *, va=None, file_offset=None):
    if not ok:
        raise HeldError(message, va=va, file_offset=file_offset)


def header(data):
    check(len(data) >= HEADER.size, 'truncated tad. header', file_offset=0)
    check(HEADER.unpack_from(data) == (cfg.DAT_MAGIC, cfg.DB_VERSION),
          'expected v4000 tad. header', file_offset=0)


# =====================================================================
# 通用光标
# =====================================================================
class _Cursor:
    def __init__(self, data, pos=0):
        self.data = data
        self.pos = pos

    def get(self, n):
        end = self.pos + n
        check(end <= len(self.data), f'truncated at {self.pos}: need {n}B',
              file_offset=self.pos)
        chunk = self.data[self.pos:end]
        self.pos = end
        return chunk

    def u8(self):
        v = U8.unpack_from(self.data, self.pos)[0]
        self.pos += 1
        return v

    def u16(self):
        v = U16.unpack_from(self.data, self.pos)[0]
        self.pos += 2
        return v

    def u32(self):
        v = U32.unpack_from(self.data, self.pos)[0]
        self.pos += 4
        return v

    def u64(self):
        v = U64.unpack_from(self.data, self.pos)[0]
        self.pos += 8
        return v


# =====================================================================
# 目标 A：server/simple_vars （editor.exe 0x1406E40F0）
# =====================================================================
# 已确证子读取器（W3-05 与本任务静态核对一致）：
#   sub_140001A00：u32 长度 + 长度字节（长度>0 时）
#   sub_140EE31D0：u8 + u8 计数 + 计数 x (u8；==1 时再 u8 + 69B)
#   sub_140ED1690：u8 + u32 计数 + 计数 x u32
#   sub_140ED2250：u8 + u32 计数 + 计数 x sub_140ED1690
#   sub_140F34E10：u8 + u32 计数 + 计数 x (u32 + u8 + u32 A + 4A 字节)
#   sub_140F33440：u16 + u32 计数 + 计数 x (u32 + u16)
# =====================================================================


def sv_blob(c):
    n = c.u32()
    if n > 0:
        c.get(n)
    return n


def sv_vec_u32(c):
    c.u8()
    n = c.u32()
    for _ in range(n):
        c.u32()


def sv_ee31d0(c):
    c.u8()
    n = c.u8()
    for _ in range(n):
        tag = c.u8()
        if tag == 1:
            c.u8()
            c.get(69)


def sv_ed2250(c):
    c.u8()
    n = c.u32()
    for _ in range(n):
        sv_vec_u32(c)


def sv_f33440(c):
    c.u16()
    n = c.u32()
    for _ in range(n):
        c.get(4)
        c.u16()


def sv_f34e10(c):
    c.u8()
    n = c.u32()
    for _ in range(n):
        c.u32()
        c.u8()
        m = c.u32()
        c.get(4 * m)


def sv_f350f0_empirical(c):
    """sub_140F350F0 经验实现：u8 标志 + u32 计数 + 计数 x (3 u8 + u32 计数 + 4*计数 + u8)。

    注：此为经验最佳匹配，已消耗至偏移 55276；随后 sub_140ED0C70 与字符串表依赖
    sub_140ED0FC0 / sub_140777D50 / sub_140EED940，静态反编译未完全确证，故此处
    在消耗完 12 个元素后标注 held，不强行拼凑。
    """
    c.u8()                      # 标志
    n = c.u32()                 # 元素计数
    for _ in range(n):
        c.get(3)                # 3 字节前导
        m = c.u32()             # blob 计数
        c.get(4 * m)
        c.u8()                  # 尾随 u8
    return n


def sv_ed0c70_empirical(c):
    """sub_140ED0C70 经验实现：u8 + u8 计数，计数>0 时按 tag 逐项消耗。

    真实分支依赖 sub_140ED0FC0 与版本判断，未完全确证，遇计数>0 时标注 held。
    """
    c.u8()                      # v26
    n = c.u8()                  # 计数 v25
    if n > 0:
        raise HeldError(
            f'sub_140ED0C70 计数={n}>0，依赖 sub_140ED0FC0/版本分支，未完全确证',
            va=0x140ED0C70, file_offset=c.pos - 2)
    return n


# 服务端扩展的其余段（sub_140ED0C70、字符串表 sub_140EED940 等）因未完全确证，
# 不在此处实施，避免引入错误猜测。


def _simple_vars_common(c):
    """公共前缀（client+server），editor.exe 0x1406E40F0，消耗至偏移 44。"""
    marker = c.u16()
    value_1776 = c.u32()
    value_1828 = c.u16()
    value_1830 = c.u16()
    length = c.u32()
    tag = c.get(length)
    date_1848 = c.u32()
    value_1852 = c.u32()
    value_1856 = c.u64()
    year = c.u16()
    return dict(marker=marker, value_1776=value_1776, value_1828=value_1828,
                value_1830=value_1830, build_tag=tag, date_1848=date_1848,
                value_1852=value_1852, value_1856=value_1856, year=year)


def decode_server_simple_vars(raw: bytes) -> dict:
    header(raw)
    c = _Cursor(raw, 8)
    fields = _simple_vars_common(c)
    # 服务端扩展，editor.exe 0x1406E40F0，a3=1 a5=1 a6=0，DB 版本 4000
    c.u16()                      # v172
    c.u32()                      # v175 -> 全局 dword_142021838
    c.u32()                      # a1+1968
    c.u8()                       # a1+1929
    c.u8()                       # a1+1930
    c.u32()                      # a1+1924
    sv_ee31d0(c)                 # a1+2192
    sv_ed2250(c)                 # a1+2200
    sv_f33440(c)                 # a1+2336
    sv_f34e10(c)                 # a1+2344
    # 以下 sub_140F350F0 / sub_140ED0C70 / 字符串表 sub_140EED940 未完全确证，
    # 不在此处实施，避免引入错误猜测。消耗至偏移 54895 后标注 held。
    remaining = len(raw) - c.pos
    raise HeldError(
        f'server/simple_vars 未确证段：偏移 {c.pos} 处仍余 {remaining} 字节 '
        f'(sub_140F350F0/sub_140ED0C70/字符串表 sub_140EED940 未完全确证)',
        va=0x140F350F0, file_offset=c.pos)


def encode_server_simple_vars(fields: dict) -> bytes:
    raise HeldError('server/simple_vars 重编码未实施（sub_140F350F0/字符串表未完全确证）',
                    va=0x1406E40F0)


# =====================================================================
# 目标 B：server/table_extra_9 （editor.exe 0x140A6C150）
# =====================================================================
# client/table_extra_9 已在 W3-05 确证 diff==0（行首 u32 ordinal 与行号严格相等，
# 行内 u32 字段/计数 + u32 长度前缀 utf8 字符串 + 哨兵尾块）。
# server/table_extra_9 在 offset 551 处出现多态容器计数=1，依赖 sub_140A6C150
# 与 sub_141018940 等工厂读取器，未完全确证，标注 held。


def decode_server_table_extra_9(raw: bytes) -> dict:
    header(raw)
    raise HeldError(
        'server/table_extra_9 多态容器（sub_140A6C150 / sub_141018940）未完全确证，'
        'offset 551 处计数非 0，据实 held',
        va=0x140A6C150, file_offset=551)


def encode_server_table_extra_9(obj: dict) -> bytes:
    raise HeldError('server/table_extra_9 重编码未实施（多态容器未完全确证）',
                    va=0x140A6C150)


# =====================================================================
# CLI：--build / --selftest
# =====================================================================


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def validate():
    result = {}
    wet = importlib.import_module('w2_04_extra_tables')
    arc = wet.FmfArchive('server')
    for name in ('simple_vars', 'table_extra_9'):
        payload = arc.member_payload(name)
        entry = dict(size=len(payload),
                     reader=f'editor.exe 0x1406E40F0' if name == 'simple_vars'
                     else 'editor.exe 0x140A6C150',
                     payload_sha256=_sha(payload))
        try:
            if name == 'simple_vars':
                decode_server_simple_vars(payload)
                entry.update(decoded=True, consumed=True, status='closed')
            else:
                decode_server_table_extra_9(payload)
                entry.update(status='closed')
        except HeldError as exc:
            entry.update(status='held', reason=str(exc),
                         va=exc.va, file_offset=exc.file_offset)
        except Exception as exc:  # noqa: BLE001
            entry.update(status='error', reason=f'{type(exc).__name__}: {exc}')
        result[f'server/{name}'] = entry
    return result


def run_selftest() -> int:
    checks = []

    def ck(name, cond, detail=''):
        checks.append((name, bool(cond)))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))

    # sub_140001A00：u32 长度 + 长度字节
    blob_src = bytes([5, 0, 0, 0]) + b'hello'
    c = _Cursor(blob_src, 0)
    n = sv_blob(c)
    ck('blob len', n == 5 and c.pos == len(blob_src))
    # sub_140EE31D0：u8 + u8 计数 + 计数 x (u8；==1 时再 u8 + 69B)
    body = bytes([1, 3, 1, 0] + [0] * 69 + [1, 1] + [0] * 69 + [0])
    c = _Cursor(body, 0)
    sv_ee31d0(c)
    ck('ee31d0 exact consume', c.pos == len(body))
    # sub_140ED1690 / sub_140ED2250
    inner = bytes([0]) + U32.pack(2) + U32.pack(5) + U32.pack(6)
    body = bytes([0]) + U32.pack(1) + inner
    c = _Cursor(body, 0)
    sv_ed2250(c)
    ck('ed2250 exact consume', c.pos == len(body))
    # sub_140F34E10：u8 + u32 计数 + 计数 x (u32 + u8 + u32 + 4A)
    body = U8.pack(1) + U32.pack(1) + U32.pack(5) + U8.pack(0) + U32.pack(0)
    c = _Cursor(body, 0)
    sv_f34e10(c)
    ck('f34e10 exact consume', c.pos == len(body))

    bad = [n for n, ok in checks if not ok]
    print(f"selftest: {len(checks) - len(bad)}/{len(checks)} pass")
    return 0 if not bad else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--build', action='store_true', help='处理真实归档并写出全部产物')
    g.add_argument('--selftest', action='store_true', help='运行内置自检（合成字节）')
    args = p.parse_args()
    if args.selftest:
        return run_selftest()
    try:
        result = validate()
        passed = all(r['status'] == 'closed' for r in result.values())
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / 'closure_summary.json').write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        for name, r in result.items():
            print(f"{name}: {r['status']} {r.get('reason', '')[:60]}")
        lines = ['# W3-07 — server/simple_vars 与 server/table_extra_9 L3 闭合报告', '']
        lines.append('- 服务端两个成员：server/simple_vars (66,669 B)、server/table_extra_9 (267,948 B)。')
        lines.append('- 已确证：server/simple_vars 公共前缀 + ee31d0/ed2250/f33440/f34e10（至偏移 54895）。')
        lines.append('- held：server/simple_vars 余下 sub_140F350F0/sub_140ED0C70/字符串表；')
        lines.append('  server/table_extra_9 多态容器（sub_140A6C150/sub_141018940）。')
        lines.append('')
        for name, r in result.items():
            lines.append(f"- `{name}`: {r['status']} — {r.get('reason','')}")
        (OUT / 'REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
        done = ['DONE type=w3_07_simple_vars_extra9', '',
                f'- 成员：server/simple_vars + server/table_extra_9',
                f'- 状态：{"complete" if passed else "partial_honest"}',
                '- 严格遵守诚实原则：未完全确证分支标注 held 并给出 editor.exe VA 与文件偏移，未做任何不透明填充。']
        (OUT / 'DONE.md').write_text('\n'.join(done) + '\n', encoding='utf-8')
        print(f"outdir: {OUT}")
        return 0 if passed else 1
    except (HeldError, OSError, ValueError, KeyError, StructError) as exc:
        print(f'fatal: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
