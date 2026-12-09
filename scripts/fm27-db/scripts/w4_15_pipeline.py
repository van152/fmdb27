#!/usr/bin/env python3
"""FM27 XML -> 官方 .fmf -> 回验 的完整 CLI 流程。

子命令
------
check FILE          离线体检（.xml 或 .fmf），不启动编辑器
build FILE          真机全流程：导入 -> 准备规则 -> 模拟 3 赛季 -> 存 .fmf/.xml -> 回验
verify FILE         离线回验 .fmf（成员/行数/哈希，可对比源 XML）
install FILE        把验证过的产物放进 editor data（单文件，先备份，需 --yes）
report              打印最近一次 build 的报告
selftest            离线自检（不启动 editor.exe）

设计原则
--------
* 真机阶段全部复用 w4_06_headless_rule_tester.run_verify，不重复实现 Frida 逻辑；
* 编辑器进程使用 kill-on-close Job 对象 + 一次性隔离 profile，绝不写 <game-root>\\ 与真实文档目录；
* 任何一步失败都保留现场（stage 轨迹、窗口标题、错误全文），不伪造 PASS；
* 退出码 0=通过 / 1=校验失败 / 2=参数或致命错误。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import fm27_config as cfg

TASK_DIR = cfg.SCRATCH_DIR / 'w4_15_pipeline'
OUT_DIR = TASK_DIR / 'out'
LAST_BUILD = OUT_DIR / 'last_build.json'
WAREHOUSE = cfg.SCRATCH_DIR / 'w2_03_warehouse' / 'out' / 'fm27_warehouse.sqlite'
TABLE_TYPES = cfg.SCRATCH_DIR / 'w4_04_user_migration' / 'out' / 'fm27_database_table_types.json'

SCALAR_TAGS = {'string', 'integer', 'boolean', 'date', 'real', 'null', 'unsigned', 'large'}
FALLBACK_TABLE_NAMES = {
    0: 'award', 1: 'person', 3: 'club', 5: 'continent', 9: 'national_team_container',
    10: 'nation', 21: 'stadium', 25: 'competition', 54: 'held_table_54',
    55: '新建对象(ADDR)', 56: 'agreement', 57: 'fixture_name',
}
CONTINENT_FALLBACK = {1: '非洲', 2: '亚洲', 3: '欧洲', 4: '南美洲', 5: '北美洲', 6: '大洋洲'}


# ----------------------------------------------------------------------------
# 基础工具
# ----------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def s4(value: int | str) -> str:
    """FM27 的 4CC property 是字节倒序存放的，还原成可读字符串。"""
    v = int(value) & 0xFFFFFFFF
    return bytes([(v >> 24) & 255, (v >> 16) & 255, (v >> 8) & 255, v & 255]).decode('latin1')


def table_name(table_type: int, names: dict[int, str]) -> str:
    name = names.get(int(table_type))
    if name:
        return name
    return FALLBACK_TABLE_NAMES.get(int(table_type), f'table_{table_type}')


def load_table_type_names() -> dict[int, str]:
    if TABLE_TYPES.is_file():
        try:
            data = json.loads(TABLE_TYPES.read_text(encoding='utf-8'))
            return {int(e['id']): e['name'] for e in data.get('entries', [])}
        except Exception:
            pass
    return dict(FALLBACK_TABLE_NAMES)


def load_lang_names() -> dict[int, dict[int, str]]:
    """从只读仓库取 赛事/国家/大洲 的中文名；仓库不存在时返回空表，不影响体检。"""
    out: dict[int, dict[int, str]] = {}
    if not WAREHOUSE.is_file():
        return out
    try:
        import sqlite3
        con = sqlite3.connect(f'file:{WAREHOUSE.as_posix()}?mode=ro', uri=True)
        try:
            for tt in (25, 9, 5):
                rows = con.execute(
                    "select row_key, text from lang_zh_cn where table_type=? and slot='s0'", (tt,)
                ).fetchall()
                out[tt] = {int(k): v for k, v in rows}
        finally:
            con.close()
    except Exception:
        return {}
    return out


def load_base_dbid(table: str) -> set[int]:
    if not WAREHOUSE.is_file():
        return set()
    try:
        import sqlite3
        con = sqlite3.connect(f'file:{WAREHOUSE.as_posix()}?mode=ro', uri=True)
        try:
            return {int(r[0]) for r in con.execute(f'select dbid from {table}')}
        finally:
            con.close()
    except Exception:
        return set()


def severity_rank(sev: str) -> int:
    return {'block': 0, 'warn': 1, 'info': 2}.get(sev, 3)


# ----------------------------------------------------------------------------
# 离线体检
# ----------------------------------------------------------------------------

def _record_parts(rec: ET.Element):
    tt = rec.find("integer[@id='database_table_type']")
    uid = rec.find("large[@id='db_unique_id']")
    prop = rec.find("unsigned[@id='property']")
    nv = rec.find("*/[@id='new_value']")
    if nv is None:
        nv = rec.find("record[@id='new_value']")
    if nv is None:
        nv = rec.find("list[@id='new_value']")
    if tt is None or uid is None or prop is None:
        return None
    try:
        return int(tt.get('value')), int(uid.get('value')), int(prop.get('value')), nv
    except (TypeError, ValueError):
        return None


def inspect_xml(path: Path, names: dict[int, str], zh: dict[int, dict[int, str]]) -> dict:
    tree = ET.parse(path)
    root = tree.getroot()
    info: dict = {
        'path': str(path),
        'size': path.stat().st_size,
        'sha256': sha256_file(path),
        'root_tag': root.tag,
        'root_attrs': dict(root.attrib),
        'findings': [],
        'tables': Counter(),
        'properties': Counter(),
        'deleted': [],
        'added': set(),
        'duplicates': Counter(),
        'ccti': {},
        'ncti': {},
        'crgt': {},
        'db_changes': 0,
        'files': 0,
        'verf': [],
        'has_bom': path.read_bytes()[:3] == b'\xef\xbb\xbf',
    }

    def add(sev, code, msg, detail=None):
        info['findings'].append({'severity': sev, 'code': code, 'message': msg, 'detail': detail})

    if root.tag != 'record':
        add('block', 'XML_ROOT', f'根节点是 <{root.tag}>，FM27 编辑器要求 <record>')
    verf = root.find("list[@id='verf']")
    if verf is not None:
        info['verf'] = [e.get('value') for e in verf.findall('string')]

    files = root.find("list[@id='files']")
    info['files'] = len(files) if files is not None else 0
    # Pure international competitions may be registered under
    # international_rule_group.cup_comps instead of files/.  Accept either
    # mount point; only flag when both are empty.
    intl_cups = root.find("record[@id='international_rule_group']/list[@id='cup_comps']")
    info['intl_cups'] = len(intl_cups) if intl_cups is not None else 0
    if not info['files'] and not info['intl_cups']:
        add('block', 'NO_FILES', 'files 与 international_rule_group.cup_comps 均为空：编辑器打开后不会挂任何国家/赛事')
    elif not info['files'] and info['intl_cups']:
        add('info', 'INTL_ONLY_RULES',
            f'files 为空但 international_rule_group.cup_comps 有 {info["intl_cups"]} 项国际赛事：纯国际赛事补丁的合法形态')

    changes = root.find("list[@id='db_changes']")
    if changes is None:
        add('warn', 'NO_DB_CHANGES', '没有 db_changes 段：这是纯规则文件，改不动物价/球队等数据')
        return info
    info['db_changes'] = len(changes)

    dup = Counter()
    dangling = defaultdict(set)
    for rec in changes:
        parts = _record_parts(rec)
        if parts is None:
            add('warn', 'BAD_RECORD', '存在缺少 database_table_type / db_unique_id / property 的变更记录')
            continue
        tt, uid, prop, nv = parts
        code = s4(prop)
        hi = uid >> 32
        info['tables'][tt] += 1
        info['properties'][code] += 1
        if nv is None:
            add('warn', 'BAD_NEW_VALUE', f'{table_name(tt, names)} {hi} 的 {code} 没有 new_value')
            continue
        if code == 'DELE':
            info['deleted'].append((table_name(tt, names), hi))
        elif code in ('ADDR', 'COPY'):
            inner = nv.find("large[@id='db_unique_id']") if nv.tag == 'record' else None
            info['added'].add(int(inner.get('value')) if inner is not None else uid)
        elif nv.tag in SCALAR_TAGS:
            dup[(tt, uid, code)] += 1
        elif code == 'ccti' and nv.tag == 'record':
            dbid = nv.find("integer[@id='DBID']")
            if dbid is not None:
                info['ccti'][hi] = int(dbid.get('value'))
        elif code == 'Ncti' and nv.tag == 'record':
            dbid = nv.find("integer[@id='DBID']")
            if dbid is not None:
                info['ncti'][hi] = int(dbid.get('value'))
        elif code == 'crgt' and nv.tag == 'list':
            info['crgt'][hi] = len(nv)
        if tt in (25, 10, 3, 0, 5, 21):
            dangling[tt].add(uid)

    info['duplicates'] = Counter({k: v for k, v in dup.items() if v > 1})

    # --- 逐项判定 ---
    if info['deleted']:
        names_txt = '、'.join(f'{t} {u}' for t, u in info['deleted'][:5])
        add('warn', 'DELETE_RECORDS',
            f'有 {len(info["deleted"])} 条删除记录（{names_txt}）。删除赛事会让后面的赛事序号整体前移，'
            '而奖项是按序号挂赛事的，可能造成奖项错位或不再颁发。')

    if info['duplicates']:
        top = info['duplicates'].most_common(5)
        detail = [f'{table_name(t, names)} {u} {c} x{n}' for (t, u, c), n in top]
        add('warn', 'DUPLICATE_SCALAR',
            f'{len(info["duplicates"])} 个实体字段存在多条历史值（同字段重复写入）。最终值取最后一条，'
            '但文件会变大且旧值链容易误导；可用 w4_09_dedupe_changes.py 清理。', detail)

    # 国家大洲 vs 赛事大洲
    moved_comps = {hi: c for hi, c in info['ccti'].items()}
    if moved_comps and info['ncti']:
        comp_cont = Counter(moved_comps.values())
        nation_cont = set(info['ncti'].values())
        odd = {c: n for c, n in comp_cont.items() if c not in nation_cont}
        if odd:
            add('warn', 'CONTINENT_MISMATCH',
                '有赛事的 ccti 指向的大洲，没有任何被改动的国家 Ncti 指向它：'
                f'{ {CONTINENT_FALLBACK.get(c, c): n for c, n in odd.items()} }。'
                '如果这是“联赛入欧、国家队留亚洲”的有意设计，可以忽略。')
    elif moved_comps and not info['ncti']:
        add('info', 'COMP_ONLY_CONTINENT',
            f'{len(moved_comps)} 个赛事改了 ccti，但没有国家改 Ncti：俱乐部会去新大洲，国家队留在原大洲。')

    if info['crgt']:
        detail = [f'{zh.get(25, {}).get(hi, hi)}: {n} 队' for hi, n in list(info['crgt'].items())[:8]]
        add('warn', 'CRGT_REWRITE',
            f'{len(info["crgt"])} 个赛事的注册名单被整表重写。名单长度必须和原版一致，'
            '多一队或少一队都会破坏分组数学。', detail)

    # 悬空 UID
    base_tables = {25: 'comps', 10: 'nations', 3: 'clubs', 0: 'awards', 5: 'continents', 21: 'stadiums'}
    for tt, uids in dangling.items():
        if tt not in base_tables:
            continue
        known = load_base_dbid(base_tables[tt])
        if not known:
            continue
        added_hi = {u >> 32 for u in info['added']}
        missing = sorted(u >> 32 for u in uids
                         if (u >> 32) not in known and (u >> 32) not in added_hi)
        if missing:
            add('warn', 'DANGLING_UID',
                f'{table_name(tt, names)} 有 {len(missing)} 个 UID 在基础库里找不到（前 8 个：{missing[:8]}），'
                '且没有对应的新建记录，编辑器可能报“对象不存在”。')

    if any(ord(ch) > 127 for ch in str(path)):
        add('info', 'NON_ASCII_PATH',
            '输入路径含非 ASCII 字符。真机流程会先复制到隔离 profile 的纯 ASCII 临时名再导入，不受影响。')
    if info['verf']:
        add('info', 'ALREADY_VERIFIED', f'文件已带官方验证标记 verf={info["verf"]}。')

    info['findings'].sort(key=lambda f: severity_rank(f['severity']))
    return info


def inspect_fmf(path: Path) -> dict:
    sys.path.insert(0, str(cfg.SCRIPTS_DIR))
    import w4_04_user_fmf_codec as fmfc  # noqa: E402  (延迟导入，--help 不需要重依赖)

    raw = path.read_bytes()
    kind, plain, ast = fmfc.decode(raw)
    members = [m.entry for m in fmfc.Archive(raw).members] if kind == 'afe8' else []
    rows = len(ast['db_changes'])
    return {
        'path': str(path),
        'size': path.stat().st_size,
        'sha256': sha256_file(path),
        'kind': kind,
        'plaintext_sha256': hashlib.sha256(plain).hexdigest(),
        'members': members,
        'rows': rows,
    }


def check_fmf(path: Path, source_xml: Path | None = None) -> dict:
    info = inspect_fmf(path)
    info['findings'] = []
    if info['kind'] not in ('afe8', 'pmt6', 'cbd6-clear') and not str(info['kind']).startswith('cbd'):
        info['findings'].append({'severity': 'block', 'code': 'FMF_KIND',
                                 'message': f'无法识别的容器类型 {info["kind"]}', 'detail': None})
    if not info['members']:
        info['findings'].append({'severity': 'warn', 'code': 'FMF_NO_MEMBERS',
                                 'message': 'FMF 里没有成员目录（不是 afe. v8 归档），可能不是编辑器补丁',
                                 'detail': None})
    dbc = [m for m in info['members'] if str(m.get('ext', '')).lower() == '.dbc']
    if not dbc:
        info['findings'].append({'severity': 'warn', 'code': 'FMF_NO_DBC',
                                 'message': 'FMF 内没有 .dbc 数据成员，只有资源文件', 'detail': None})
    info['dbc_members'] = dbc

    if source_xml is not None:
        try:
            root = ET.parse(source_xml).getroot()
            changes = root.find("list[@id='db_changes']")
            expect = len(changes) if changes is not None else 0
            info['source_db_changes'] = expect
            info['rows_match_source'] = (expect == info['rows'])
            if expect != info['rows']:
                info['findings'].append({
                    'severity': 'block', 'code': 'FMF_ROW_MISMATCH',
                    'message': f'FMF 内 {info["rows"]} 条变更，源 XML 有 {expect} 条：产物可能被截断或合并',
                    'detail': None})
            else:
                info['findings'].append({
                    'severity': 'info', 'code': 'FMF_ROW_MATCH',
                    'message': f'FMF 变更条数与源 XML 一致（{expect} 条）', 'detail': None})
        except Exception as exc:
            info['findings'].append({'severity': 'warn', 'code': 'SOURCE_XML_UNREADABLE',
                                     'message': f'源 XML 读不了：{exc}', 'detail': None})
    return info


def has_blocking(findings: list[dict]) -> bool:
    return any(f['severity'] == 'block' for f in findings)


def print_findings(findings: list[dict]) -> None:
    icon = {'block': '✗', 'warn': '!', 'info': '·'}
    for f in findings:
        print(f'  {icon.get(f["severity"], "?")} [{f["code"]}] {f["message"]}')
        for line in (f.get('detail') or [])[:8]:
            print(f'      - {line}')


# ----------------------------------------------------------------------------
# 真机流程
# ----------------------------------------------------------------------------

def _stage_printer(event: dict) -> None:
    kind = event.get('kind')
    if kind == 'stage':
        print(f'    · {event.get("stage")}', flush=True)
    elif kind == 'engine_error':
        print(f'    ! 引擎报错: {event.get("text")}', flush=True)
    elif kind == 'popup_error':
        print(f'    ! 弹窗: {event.get("title")} {event.get("body")}', flush=True)
    elif kind == 'heartbeat':
        wins = event.get('windows') or []
        extra = f' 窗口={wins}' if wins else ''
        print(f'    … {event.get("elapsed")}s stage={event.get("stage")} alive={event.get("alive")}{extra}', flush=True)


def editor_pids() -> list[int]:
    try:
        import psutil
        return [p.info['pid'] for p in psutil.process_iter(['pid', 'name'])
                if (p.info.get('name') or '').lower() == 'editor.exe']
    except Exception:
        return []


def run_build(args) -> int:
    src = Path(args.file).resolve()
    if not src.is_file():
        print(f'找不到文件：{src}', file=sys.stderr)
        return 2

    busy = editor_pids()
    if busy:
        print(f'✗ 已有 editor.exe 在运行（PID {", ".join(map(str, busy))}）。', file=sys.stderr)
        print('  FM27 编辑器是单实例程序，第二个进程会卡在启动阶段（只发 ready，不加载数据库）。', file=sys.stderr)
        print('  请先关闭已打开的编辑器，再重新运行。', file=sys.stderr)
        return 2

    stem = src.stem
    out_dir = Path(args.out_dir).resolve() if args.out_dir else OUT_DIR / f'{stem}_{time.strftime("%Y%m%d_%H%M%S")}'
    out_dir.mkdir(parents=True, exist_ok=True)
    fmf_out = out_dir / f'{stem}.fmf'
    xml_out = out_dir / f'{stem}.已验证.xml'

    print(f'== 1/4 离线体检 ==\n   {src}')
    names = load_table_type_names()
    zh = load_lang_names()
    if src.suffix.lower() == '.xml':
        info = inspect_xml(src, names, zh)
        print(f'   大小 {info["size"]:,} B  db_changes {info["db_changes"]:,}  files {info["files"]}')
        print_findings(info['findings'])
        if has_blocking(info['findings']):
            print('\n体检发现阻塞项，已停止（未启动编辑器）。', file=sys.stderr)
            return 1
    else:
        info = check_fmf(src)
        print_findings(info['findings'])
        if has_blocking(info['findings']):
            return 1

    print('\n== 2/4 真机：导入 → 准备规则 → 模拟 3 赛季 ==')
    sys.path.insert(0, str(cfg.SCRIPTS_DIR))
    import w4_06_headless_rule_tester as tester  # noqa: E402

    t0 = time.monotonic()
    try:
        result = tester.run_verify(
            src,
            nation_uid=args.nation,
            div_level=args.level,
            timeout=args.timeout,
            save_fmf=fmf_out,
            save_xml=xml_out,
            convert_only=args.convert_only,
            event_sink=_stage_printer,
        )
    except RuntimeError as exc:
        print(f'   ✗ {exc}', file=sys.stderr)
        print('\n未启动编辑器，也没有产生任何产物。', file=sys.stderr)
        return 2
    verdict = result.get('verdict') or {}
    elapsed = round(time.monotonic() - t0, 1)
    ok = bool(verdict.get('import_ok') and verdict.get('prepare_ok')
              and verdict.get('run_test_ok') and verdict.get('error_vec_empty'))
    if args.convert_only:
        ok = bool(verdict.get('import_ok'))
    print(f'   用时 {elapsed}s  import={verdict.get("import_ok")} prepare={verdict.get("prepare_ok")} '
          f'test={verdict.get("run_test_ok")} errors_empty={verdict.get("error_vec_empty")} '
          f'final_year={verdict.get("final_year")}')
    if result.get('timed_out'):
        print(f'   ! 超时：最后阶段 {result.get("last_stage")}，窗口 {result.get("windows")}', file=sys.stderr)
    for err in (verdict.get('error_buffer') or [])[:20]:
        print(f'   ! {err}')

    artifact = {'fmf': None, 'xml': None}
    artifact_findings: list[dict] = []
    if fmf_out.is_file():
        print('\n== 3/4 离线回验产物 ==')
        fmf_info = check_fmf(fmf_out, source_xml=src if src.suffix.lower() == '.xml' else None)
        print(f'   {fmf_out.name}  {fmf_info["size"]:,} B  kind={fmf_info["kind"]}  rows={fmf_info["rows"]:,}')
        print_findings(fmf_info['findings'])
        artifact['fmf'] = {k: fmf_info[k] for k in ('path', 'size', 'sha256', 'kind', 'rows', 'members')}
        artifact['fmf']['source_db_changes'] = fmf_info.get('source_db_changes')
        artifact_findings = fmf_info['findings']
    else:
        print('\n== 3/4 离线回验产物 ==\n   ! 没有生成 .fmf（真机未通过或未请求保存）', file=sys.stderr)
    if xml_out.is_file():
        artifact['xml'] = {'path': str(xml_out), 'size': xml_out.stat().st_size, 'sha256': sha256_file(xml_out)}

    reverify = None
    if args.reverify and fmf_out.is_file():
        print('\n== 4/4 把 .fmf 重新导入再验一次 ==')
        reverify = tester.run_verify(
            fmf_out,
            nation_uid=args.nation,
            div_level=args.level,
            timeout=args.timeout,
            save_fmf=None,
            save_xml=None,
            convert_only=False,
            event_sink=_stage_printer,
        )
        rv = reverify.get('verdict') or {}
        rv_ok = bool(rv.get('import_ok') and rv.get('prepare_ok') and rv.get('run_test_ok') and rv.get('error_vec_empty'))
        print(f'   回验结果：{"PASS" if rv_ok else "FAIL"}  final_year={rv.get("final_year")}')
        reverify = {'verdict': rv, 'pass': rv_ok, 'elapsed_s': reverify.get('elapsed_s')}
    else:
        print('\n== 4/4 回验 ==\n   跳过（--no-reverify 或没有 .fmf）')

    overall = ok and not has_blocking(artifact_findings) and (reverify is None or reverify['pass'])
    report = {
        'generated_at': time.strftime('%Y-%m-%d %H:%M:%S'),
        'source': str(src),
        'source_sha256': sha256_file(src),
        'out_dir': str(out_dir),
        'preflight': {k: info.get(k) for k in ('size', 'sha256', 'db_changes', 'files', 'verf')},
        'preflight_findings': info['findings'],
        'live': {
            'pass': ok,
            'elapsed_s': elapsed,
            'verdict': verdict,
            'timed_out': bool(result.get('timed_out')),
            'last_stage': result.get('last_stage'),
            'windows': result.get('windows'),
        },
        'artifacts': artifact,
        'artifact_findings': artifact_findings,
        'reverify': reverify,
        'overall_pass': overall,
    }
    (out_dir / 'build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    LAST_BUILD.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

    md = render_report_md(report)
    (out_dir / 'build_report.md').write_text(md, encoding='utf-8')

    print('\n=== 结论 ===')
    print(f'  {"PASS" if overall else "FAIL"}   产物目录：{out_dir}')
    for key, val in artifact.items():
        if val:
            print(f'  {Path(val["path"]).name}  {val["size"]:,} B')
    return 0 if overall else 1


def render_report_md(report: dict) -> str:
    live = report['live']
    v = live.get('verdict') or {}
    lines = [
        '# FM27 XML → FMF 验证报告',
        '',
        f'- 时间：{report["generated_at"]}',
        f'- 源文件：`{report["source"]}`',
        f'- SHA-256：`{report["source_sha256"]}`',
        f'- 结论：**{"PASS" if report["overall_pass"] else "FAIL"}**',
        '',
        '## 真机结果',
        '',
        '| 项目 | 结果 |',
        '|---|---|',
        f'| 导入 XML/FMF | {v.get("import_ok")} |',
        f'| 准备规则 | {v.get("prepare_ok")} |',
        f'| 模拟 3 赛季 | {v.get("run_test_ok")} |',
        f'| 错误向量为空 | {v.get("error_vec_empty")} |',
        f'| 结束年份 | {v.get("final_year")} |',
        f'| 耗时 | {live.get("elapsed_s")} s |',
    ]
    if live.get('timed_out'):
        lines.append(f'| 超时阶段 | {live.get("last_stage")} |')
        lines.append(f'| 当时窗口 | {live.get("windows")} |')
    errs = v.get('error_buffer') or []
    if errs:
        lines += ['', '## 引擎报错', '']
        lines += [f'- {e}' for e in errs[:50]]

    lines += ['', '## 产物', '']
    fmf = report['artifacts'].get('fmf')
    xml = report['artifacts'].get('xml')
    if fmf:
        lines += [
            f'- `.fmf`：`{fmf["path"]}`',
            f'  - 大小 {fmf["size"]:,} B，kind `{fmf["kind"]}`，变更 {fmf["rows"]:,} 条',
            f'  - SHA-256 `{fmf["sha256"]}`',
        ]
        if fmf.get('source_db_changes') is not None:
            lines.append(f'  - 源 XML 变更 {fmf["source_db_changes"]:,} 条 → '
                         f'{"一致" if fmf["source_db_changes"] == fmf["rows"] else "不一致"}')
    if xml:
        lines += [f'- 已验证 `.xml`：`{xml["path"]}`（{xml["size"]:,} B）']
    if not fmf and not xml:
        lines.append('- 无产物')

    lines += ['', '## 体检发现', '']
    for f in report['preflight_findings']:
        lines.append(f'- `{f["severity"]}` **{f["code"]}**：{f["message"]}')
        for d in (f.get('detail') or [])[:8]:
            lines.append(f'  - {d}')
    if not report['preflight_findings']:
        lines.append('- 无')

    if report.get('reverify') is not None:
        lines += ['', '## 产物回验', '',
                  f'- 把生成的 `.fmf` 重新导入再跑一次：**{"PASS" if report["reverify"]["pass"] else "FAIL"}**']
    return '\n'.join(lines) + '\n'


# ----------------------------------------------------------------------------
# 其余子命令
# ----------------------------------------------------------------------------

def cmd_check(args) -> int:
    path = Path(args.file).resolve()
    if not path.is_file():
        print(f'找不到文件：{path}', file=sys.stderr)
        return 2
    if path.suffix.lower() == '.xml':
        names = load_table_type_names()
        info = inspect_xml(path, names, load_lang_names())
        print(f'{path.name}  {info["size"]:,} B  sha256={info["sha256"][:16]}…')
        print(f'files={info["files"]}  db_changes={info["db_changes"]:,}  verf={info["verf"]}')
        if info['tables']:
            print('改动分布：' + '  '.join(f'{table_name(t, names)}={n:,}'
                                       for t, n in info['tables'].most_common()))
        print('体检：')
        print_findings(info['findings'])
        if args.json:
            out = {k: v for k, v in info.items() if k not in ('tables', 'properties')}
            print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
        return 1 if has_blocking(info['findings']) else 0

    info = check_fmf(path, Path(args.source).resolve() if args.source else None)
    print(f'{path.name}  {info["size"]:,} B  kind={info["kind"]}  rows={info["rows"]:,}')
    print(f'sha256={info["sha256"]}')
    for m in info['members'][:20]:
        print(f'  - {m.get("path")}  {m.get("size"):,} B')
    print('体检：')
    print_findings(info['findings'])
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2, default=str))
    return 1 if has_blocking(info['findings']) else 0


def cmd_verify(args) -> int:
    path = Path(args.file).resolve()
    if not path.is_file():
        print(f'找不到文件：{path}', file=sys.stderr)
        return 2
    info = check_fmf(path, Path(args.source).resolve() if args.source else None)
    print(f'{path.name}  {info["size"]:,} B  kind={info["kind"]}  rows={info["rows"]:,}')
    print_findings(info['findings'])
    return 1 if has_blocking(info['findings']) else 0


def cmd_install(args) -> int:
    src = Path(args.file).resolve()
    dest = Path(args.dest).resolve()
    if not src.is_file():
        print(f'找不到文件：{src}', file=sys.stderr)
        return 2
    if not dest.is_dir():
        print(f'目标目录不存在：{dest}', file=sys.stderr)
        return 2
    target = dest / src.name
    if target.exists():
        same = sha256_file(target) == sha256_file(src)
        print(f'目标已存在：{target}（{"内容相同" if same else "内容不同，将被备份后覆盖"}）')
        if same and not args.force:
            print('内容一致，无需复制。')
            return 0
    if not args.yes:
        print('这是预演。确认写入请加 --yes。')
        return 0
    if target.exists():
        backup_dir = dest / f'_backup_{time.strftime("%Y%m%d_%H%M%S")}'
        backup_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup_dir / target.name)
        print(f'已备份到 {backup_dir / target.name}')
    shutil.copy2(src, target)
    print(f'已写入 {target}  ({target.stat().st_size:,} B)')
    return 0


def cmd_report(args) -> int:
    if not LAST_BUILD.is_file():
        print('还没有 build 记录。', file=sys.stderr)
        return 2
    data = json.loads(LAST_BUILD.read_text(encoding='utf-8'))
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(render_report_md(data))
    return 0


def selftest() -> int:
    checks: list[tuple[str, bool, str]] = []

    def add(name, ok, detail=''):
        checks.append((name, bool(ok), detail))

    add('editor.exe 存在', cfg.EDITOR_EXE.is_file(), str(cfg.EDITOR_EXE))
    try:
        import frida  # noqa: F401
        add('frida 可用', True)
    except Exception as exc:
        add('frida 可用', False, str(exc))
    try:
        import win32job  # noqa: F401
        add('pywin32 可用', True)
    except Exception as exc:
        add('pywin32 可用', False, str(exc))

    add('4CC 解码', s4(1315140713) == 'Ncti' and s4(1668178285) == 'cnam')

    demo = {
        'generated_at': 'demo', 'source': 'demo.xml', 'source_sha256': '0' * 64,
        'out_dir': 'demo', 'preflight': {}, 'preflight_findings': [],
        'live': {'pass': True, 'elapsed_s': 1.0, 'verdict': {'import_ok': True, 'prepare_ok': True,
                                                            'run_test_ok': True, 'error_vec_empty': True,
                                                            'final_year': 2029}, 'timed_out': False},
        'artifacts': {'fmf': {'path': 'demo.fmf', 'size': 1, 'sha256': '0' * 64, 'kind': 'afe8',
                              'rows': 1, 'members': [], 'source_db_changes': 1}, 'xml': None},
        'artifact_findings': [], 'reverify': None, 'overall_pass': True,
    }
    add('报告模板可渲染', 'PASS' in render_report_md(demo) and 'final_year' not in render_report_md(demo))

    sample_xml = cfg.SCRATCH_DIR / 'w4_05_world_rebuild' / 'out' / '世界_FM27_已验证可开档.xml'
    sample_fmf = sample_xml.with_suffix('.fmf')
    if sample_xml.is_file():
        info = inspect_xml(sample_xml, load_table_type_names(), load_lang_names())
        add('样例 XML 可解析', info['db_changes'] > 0, f'{info["db_changes"]} 条')
        if sample_fmf.is_file():
            fmf = check_fmf(sample_fmf, sample_xml)
            add('样例 FMF 行数 == 源 XML', fmf.get('rows_match_source') is True,
                f'{fmf["rows"]} vs {fmf.get("source_db_changes")}')
            add('样例 FMF 无阻塞项', not has_blocking(fmf['findings']))
        else:
            add('样例 FMF 存在', False, str(sample_fmf))
    else:
        add('样例 XML 存在', False, str(sample_xml))

    width = max(len(n) for n, _, _ in checks)
    failed = 0
    for name, ok, detail in checks:
        print(f'  [{"PASS" if ok else "FAIL"}] {name.ljust(width)}  {detail}')
        failed += 0 if ok else 1
    print(f'\n{len(checks) - failed}/{len(checks)} PASS')
    return 0 if failed == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description='FM27 XML → 官方 .fmf → 回验 全 CLI 流程',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''示例:
  py -V:3.12 -B scripts/w4_15_pipeline.py check "世界v1.2(原版).xml"
  py -V:3.12 -B scripts/w4_15_pipeline.py build "世界v1.2(原版).xml" --out-dir scratch/w4_15_pipeline/out/v12
  py -V:3.12 -B scripts/w4_15_pipeline.py verify out/v12/世界v1.2(原版).fmf --source "世界v1.2(原版).xml"
  py -V:3.12 -B scripts/w4_15_pipeline.py install out/v12/世界v1.2(原版).fmf --dest "…/editor data" --yes
''')
    sub = ap.add_subparsers(dest='cmd')

    c = sub.add_parser('check', help='离线体检 .xml 或 .fmf')
    c.add_argument('file')
    c.add_argument('--source', help='FMF 对应的源 XML，用于比对变更条数')
    c.add_argument('--json', action='store_true')

    b = sub.add_parser('build', help='真机全流程：导入→测试→存 .fmf/.xml→回验')
    b.add_argument('file')
    b.add_argument('--out-dir')
    b.add_argument('--nation', type=int, default=110)
    b.add_argument('--level', type=int, default=2)
    b.add_argument('--timeout', type=float, default=240.0)
    b.add_argument('--convert-only', action='store_true', help='只导入并保存，不跑 3 赛季模拟')
    b.add_argument('--no-reverify', dest='reverify', action='store_false', help='不把产物 .fmf 再验一次')
    b.set_defaults(reverify=True)

    v = sub.add_parser('verify', help='离线回验 .fmf')
    v.add_argument('file')
    v.add_argument('--source')

    i = sub.add_parser('install', help='把产物复制进 editor data（先备份）')
    i.add_argument('file')
    i.add_argument('--dest', required=True)
    i.add_argument('--yes', action='store_true')
    i.add_argument('--force', action='store_true')

    r = sub.add_parser('report', help='打印最近一次 build 报告')
    r.add_argument('--json', action='store_true')

    sub.add_parser('selftest', help='离线自检')
    return ap


def main() -> int:
    ap = build_parser()
    args = ap.parse_args()
    if args.cmd == 'check':
        return cmd_check(args)
    if args.cmd == 'build':
        return run_build(args)
    if args.cmd == 'verify':
        return cmd_verify(args)
    if args.cmd == 'install':
        return cmd_install(args)
    if args.cmd == 'report':
        return cmd_report(args)
    if args.cmd == 'selftest':
        return selftest()
    ap.print_help()
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
