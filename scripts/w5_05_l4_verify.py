#!/usr/bin/env python3
"""W5-05: isolated FM27 editor enum capture and headless league verification."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET

import fm27_config as cfg
from w5_05_enum_probe import JS as ENUM_JS

TASK = cfg.SCRATCH_DIR / 'w5_05_l4_verify'
OUT = TASK / 'out'
FIXTURE = TASK / 'test_league_fields.xml'
AUDIT = cfg.SCRATCH_DIR / 'w5_03_league_changes/out/hard_enums_deep_audit.json'
CHANGES = AUDIT.with_name('league_db_changes_dictionary.json')
RULES = cfg.SCRATCH_DIR / 'w5_02_rule_group_dict/out/fm27_rule_group_dictionary.json'
ENVELOPE = cfg.SCRATCH_DIR / 'w4_05_world_rebuild/out/世界_FM27_Step2_完整赛制.xml'
BASIC = cfg.EDITOR_DIR / 'data' / 'basic comps.fmf'
PIN = '20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002'
CODES = 'Posi afms crrp dfms foms mdbj mdjc mdjz mdnj mj+c nprl ovrl pfms sfms subs'.split()
ENUM_FILE = 'hard_enums_l4_dump.json'
LEAGUE_FILE = 'l4_league_field_verify.json'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def writable_path(path):
    require(path.is_relative_to(TASK) and path.resolve() == path, f'unsafe output: {path}')
    require(not any(path.is_relative_to(p.resolve()) for p in
                    (cfg.GAME_DIR, cfg.EDITOR_DIR, cfg.DB_DIR, cfg.FM24_DB_DIR, cfg.FM27_MAIN_DIR,
                     cfg.FM27_GAME_MAIN_DIR, Path.home())), f'protected output: {path}')
    for part in (path, *path.parents):
        try:
            s = part.lstat()
        except FileNotFoundError:
            continue
        require(not s.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, f'reparse point: {part}')
        if stat.S_ISREG(s.st_mode):
            require(s.st_nlink == 1, f'hard link: {part}')
    return path


def put(path, text):
    writable_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.w5_05_', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(text if isinstance(text, bytes) else text.encode('utf-8'))
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def save(name, value):
    put(OUT / name, json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def protected_snapshot(*, hashes):
    dbrel = Path('shared/data/database/db/2700/2700_fm')
    paths = dict.fromkeys([cfg.EDITOR_EXE, BASIC, *(d / n for d in
                         (cfg.DB_DIR, cfg.GAME_DIR / dbrel, cfg.EDITOR_DIR / dbrel) for n in cfg.THIRTEEN_DAT)])
    result = {}
    for p in paths:
        s = p.stat()
        row = {'size': s.st_size, 'mtime_ns': s.st_mtime_ns}
        if hashes:
            row['sha256'] = digest(p)
            after = p.stat()
            require((after.st_size, after.st_mtime_ns) == (s.st_size, s.st_mtime_ns), f'changed while hashing: {p}')
        result[str(p)] = row
    return result


def editor_pids():
    data = subprocess.check_output(['tasklist.exe', '/FI', 'IMAGENAME eq editor.exe', '/FO', 'CSV', '/NH'],
                                   timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
    rows = list(csv.reader(data.decode('ascii', errors='replace').splitlines()))
    return sorted(int(r[1]) for r in rows if r and r[0].casefold() == 'editor.exe')


def build_fixture():
    from w4_01_fmf_codec import Archive

    rules = load(RULES)
    changes = load(CHANGES)
    bundle = BASIC.read_bytes()
    require(hashlib.sha256(bundle).hexdigest() == rules['basic_comps']['source_sha256'], 'basic comps hash differs from W5-02')
    official = Archive(bundle)
    member = 'basic comps/eng.xml'
    idx, = (i for i in official.content if official.entries[i]['path'] == member)
    rule_group = ET.fromstring(official.content[idx]).find("record[@id='rule_group']")
    nation = int(rule_group.find("*[@id='nation']").attrib['value'])
    require(nation == 765 and any(t['path'] == member and t['nation'] == nation
                                   for t in rules['basic_comps']['templates']), 'England nation/template mismatch')
    envelope = ET.parse(ENVELOPE).getroot()
    for el in envelope:
        key = el.get('id')
        if key in ('verf', 'files', 'db_changes'):
            el[:] = []
        elif key == 'rule_group':
            envelope.remove(el)
            envelope.append(rule_group)
            break
    changes_el = envelope.find("list[@id='db_changes']")
    changes_el[:] = []
    envelope.find("string[@id='description']").set('value', 'W5-05 isolated league field fixture')
    version = envelope.find("integer[@id='version']").attrib['value']

    def add(parent, tag, key, value):
        return ET.SubElement(parent, tag, id=key, value=str(value))

    league0 = rule_group.find("list[@id='league_comps']/record")
    comp = int(league0.find("*[@id='competition']").attrib['value'])
    require(comp == 11 and league0.find("*[@id='level']").attrib['value'] == '0', 'unexpected top flight')
    files_el = envelope.find("list[@id='files']")
    file_el = ET.SubElement(files_el, 'record')
    add(file_el, 'string', 'file_type', 'nation')
    add(file_el, 'integer', 'nation', nation)
    add(file_el, 'string', 'PLgn', 'male')
    dl = ET.SubElement(file_el, 'list', id='division_levels')
    cf = ET.SubElement(file_el, 'list', id='competitions')
    for rec in rule_group.findall("list[@id='league_comps']/record"):
        level = rec.find("*[@id='level']")
        c = rec.find("*[@id='competition']")
        if level is not None and c is not None:
            item = ET.SubElement(dl, 'record')
            add(item, 'large', 'competition', c.attrib['value'])
            ET.SubElement(item, 'list', id='verf')
            item = ET.SubElement(cf, 'record')
            add(item, 'large', 'competition', c.attrib['value'])
            if level.attrib['value'] != '0':
                add(item, 'integer', 'division_level_required', level.attrib['value'])

    # Only touch a basic rule's kickoff time; use_game_rules=active_comp can supersede it in simulation.
    kickoff = league0.find("record[@id='match_days']/integer[@id='time']")
    prior_kickoff = kickoff.attrib['value']
    kickoff.set('value', '1515')
    rule_fields = ['use_game_rules', 'season_update_day', 'league_comps', 'competition', 'minimum_number_teams',
                   'number_rounds', 'match_days', 'time', 'PLgn']
    for code in rule_fields:
        require(code in rules['field_index'], f'W5-02 does not declare {code}')
    fields = []
    for table, entity, dbid, code, tag, value, old in (
        (3, 'club', 680, 'Cyfn', 'integer', '1879', '1878'),
        (3, 'club', 680, 'Csnm', 'string', 'Man Utd W505', 'Man Utd'),
        (25, 'comp', comp, 'cnam', 'string', 'W505 Premier Division', 'Premier League'),
    ):
        entry, = (r for r in changes['entities'][entity]['fields'] if r['property'] == code)
        pid = changes['property_index'][code]['u32']
        require(pid == entry['property_u32'] == int.from_bytes(code.encode('ascii'), 'big') and
                changes['u32_to_property'][str(pid)] == code and tag == entry['value_type'], f'dictionary mismatch: {code}')
        uid = (dbid << 32) | dbid
        rec = ET.SubElement(changes_el, 'record')
        add(rec, 'integer', 'database_table_type', table)
        add(rec, 'large', 'db_unique_id', uid)
        add(rec, 'unsigned', 'property', pid)
        add(rec, tag, 'new_value', value)
        add(rec, 'integer', 'version', version)
        add(rec, 'integer', 'db_random_id', 505000 + len(fields))
        add(rec, tag, 'odvl', old)
        add(rec, 'boolean', 'is_client_field', 'true')
        if tag == 'string':
            add(rec, 'boolean', 'is_language_field', 'true')
        fields.append({'code': code, 'name': entry['name_en'], 'table': table, 'dbid': dbid,
                       'uid': uid, 'property_u32': pid, 'value': value, 'type': tag})
    rule = {'member': member, 'nation': nation, 'lowest_level': 0, 'comp_dbid': comp,
            'dictionary_fields': rule_fields, 'old_kickoff': prior_kickoff, 'kickoff': '1515'}
    ET.indent(envelope, space='\t')
    return ET.tostring(envelope, encoding='unicode') + '\n', fields, rule


def replace_one(s, old, new):
    require(s.count(old) == 1, f'upstream JS drift: {old[:75]}')
    return s.replace(old, new, 1)


def agent(options):
    from w4_06_headless_rule_tester import JS_AGENT

    s = replace_one(JS_AGENT, 'const opt = OPTIONS;', 'const opt = ' + json.dumps(options) + ';')
    s = replace_one(s, 'Math.min(200, end.sub(beg).toInt32() >>> 3)', '(end.sub(beg).toInt32() >>> 3)')
    # Native export immediately after import verifies change-record persistence, not live object values.
    key = '    if (opt.convert_only) {'
    s = replace_one(s, key, '''    const outDir = makeSiStr(opt.out_dir);
    fn_norm_dir(outDir.slot, 0);
    const outFolder = Memory.alloc(32);
    fn_dir_make(outFolder, outDir.slot);
    const outStem = makeSiStr(opt.out_stem);
    const outPath = Memory.alloc(32);
    fn_path_from(outPath, outStem.slot);
    res.import_export_ok = fn_save_data(db, outFolder, outPath, 2, ptr(0), 0, 1) !== 0;
    emit('stage', {stage: 'import_export', ok: res.import_export_ok});
''' + key)
    s = replace_one(s, '        if (!natObj.isNull()) {', "        if (natObj.isNull()) throw new Error('nation lookup returned null');\n        {")
    s = replace_one(s, '          if (!inner96.isNull()) {', "          if (inner96.isNull()) throw new Error('nation has no internal id');\n          {")
    s = replace_one(s, "emit('ready', {base: String(mod.base)});", ENUM_JS + r'''
Interceptor.attach(va(0x1db990), {
  onEnter() { emit('load_default_database_enter', {}); },
  onLeave(ret) {
    emit('load_default_database_leave', {return_low_byte:ret.toUInt32() & 255});
    if (!ranOnce) {
      if (wDatabaseOK) { ranOnce = true; runHeadlessVerification(); }
      else emit('done', {exception:'default database did not report successful load_database'});
    }
  }
});
Interceptor.flush();
emit('ready', {base:String(mod.base), path:mod.path});
''')
    s = replace_one(s, 'let ranOnce = false;', 'let ranOnce = false, wDatabaseOK = false;')
    return replace_one(s, '''    if (ok && !ranOnce) {
      ranOnce = true;
      runHeadlessVerification();
    }''', '    wDatabaseOK = ok;')


def verify_write_boundary(profile, restricted):
    """Probe requested rights with OPEN_EXISTING only; never modify protected files."""
    import pywintypes
    import win32api as api
    import win32con as con
    import win32file as wf
    import win32security as sec
    from win32com.shell import shell, shellcon

    docs = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_PERSONAL, None, 0)).resolve(strict=True)
    protected_dirs = list(dict.fromkeys((cfg.GAME_DIR.parent, cfg.GAME_DIR, cfg.EDITOR_DIR,
                                         cfg.EDITOR_EXE.parent, cfg.DB_DIR, docs)))
    for path in (profile, *protected_dirs):
        drive = path.resolve(strict=True).anchor
        require(wf.GetDriveType(drive) == con.DRIVE_FIXED and api.GetVolumeInformation(drive)[4] == 'NTFS',
                f'restricted-token launch requires local NTFS: {path}')
    share = con.FILE_SHARE_READ | con.FILE_SHARE_WRITE | con.FILE_SHARE_DELETE
    denied = []
    sec.ImpersonateLoggedOnUser(restricted)
    try:
        for p, flags, rights in (
            *((d, con.FILE_FLAG_BACKUP_SEMANTICS, (2, 4, 0x40, 0x10000)) for d in protected_dirs),
            (cfg.EDITOR_EXE, 0, (2, 4, 0x10000)),
            (cfg.dat_path('server_db.dat'), 0, (2, 4, 0x10000)),
        ):
            for right in rights:
                try:
                    handle = wf.CreateFile(str(p), right, share, None, con.OPEN_EXISTING, flags, None)
                except pywintypes.error as exc:
                    # Sharing violations or missing paths are not evidence of an ACL denial.
                    require(exc.winerror == 5, f'could not prove write denial on {p} ({right:#x}): {exc}')
                else:
                    handle.Close()
                    raise ValueError(f'write/delete handle granted on protected path {p} ({right:#x})')
            denied.append(str(p))
        with wf.CreateFile(str(profile / 'output'), 2, share, None, con.OPEN_EXISTING,
                           con.FILE_FLAG_BACKUP_SEMANTICS, None):
            pass
    finally:
        sec.RevertToSelf()
    return denied


def run_live(fields, rule, timeout):
    import frida
    import win32api as api
    import win32con as con
    import win32event as ev
    import win32job as j
    import win32process as proc
    import win32security as sec

    result = {'events': [], 'pid': None, 'stage': 'preflight', 'error': None,
              'job_assigned': False, 'resumed': False, 'process_signalled': None,
              'profile_removed': None, 'spawn_attempted': False}
    profile = None
    token = limited = process = thread = job = session = None
    ready, done, failed = threading.Event(), threading.Event(), threading.Event()
    t0 = time.monotonic()
    canceller = frida.Cancellable()
    timer = None

    def message(msg, _data):
        item = msg['payload'] if msg['type'] == 'send' else {'kind': 'frida_error', 'message': msg}
        item['seconds'] = round(time.monotonic() - t0, 3)
        result['events'].append(item)
        if item['kind'] == 'ready':
            ready.set()
        elif item['kind'] == 'done':
            done.set()
        elif item['kind'] == 'frida_error':
            failed.set()

    try:
        pids = editor_pids()
        if pids:
            result['error'] = f'pre-existing editor.exe PID(s) {pids}; refused single-point launch; no attach/termination'
            return result
        require(digest(cfg.EDITOR_EXE) == PIN, 'editor.exe does not match pinned hook build')
        profile = writable_path(TASK / 'runtime' / secrets.token_hex(12))
        for folder in ('AppData/Roaming', 'AppData/Local', 'Temp', 'Public', 'Documents', 'output'):
            (profile / folder).mkdir(parents=True, exist_ok=False)
        result['profile'] = str(profile)
        # Same write-restricted token design as w3_02_runtime; the fresh SID is granted only
        # on this tree, inherited by future children. No handle inheritance/breakaway.
        result['stage'] = 'write_restricted_token'
        sid = sec.ConvertStringSidToSid('S-1-5-21-' + '-'.join(str(secrets.randbelow(2**31 - 1) + 1) for _ in range(4)))
        acl = sec.GetNamedSecurityInfo(str(profile), sec.SE_FILE_OBJECT, sec.DACL_SECURITY_INFORMATION).GetSecurityDescriptorDacl()
        acl.AddAccessAllowedAceEx(2, 3, 0x1f01ff, sid)
        sec.SetNamedSecurityInfo(str(profile), sec.SE_FILE_OBJECT, sec.DACL_SECURITY_INFORMATION, None, None, acl, None)
        # Existing children receive the inherited ACE by SetNamedSecurityInfo propagation.
        token = sec.OpenProcessToken(api.GetCurrentProcess(), con.TOKEN_ALL_ACCESS)
        limited = sec.CreateRestrictedToken(token, 0x9, [], [], [(sid, 0)])
        require(sec.IsTokenRestricted(limited), 'refusing unrestricted editor launch')
        result['write_restricted_token'] = True
        result['stage'] = 'probe_write_denial'
        result['write_denied_open_existing'] = verify_write_boundary(profile, limited)
        env = dict(os.environ)
        for key, folder in (('USERPROFILE', ''), ('APPDATA', 'AppData/Roaming'), ('LOCALAPPDATA', 'AppData/Local'),
                            ('TEMP', 'Temp'), ('TMP', 'Temp'), ('HOME', ''), ('PUBLIC', 'Public')):
            env[key] = str(profile / folder)
        env['HOMEDRIVE'], env['HOMEPATH'] = profile.drive, str(profile)[len(profile.drive):]
        result['isolated_environment'] = {k: env[k] for k in ('USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'TEMP', 'TMP', 'HOME', 'PUBLIC')}
        shutil.copyfile(FIXTURE, profile / FIXTURE.name)
        options = dict(dir=str(profile), stem=FIXTURE.stem, ext='xml', nation_uid=rule['nation'],
                       div_level=rule['lowest_level'], out_dir=str(profile / 'output'), out_stem='native_import_export',
                       save_fmf=False, save_xml=False, convert_only=False,
                       enum_codes=[int.from_bytes(k.encode('ascii'), 'big') for k in CODES])
        source = agent(options)
        result['stage'] = 'create_job'
        job = j.CreateJobObject(None, '')
        info = j.QueryInformationJobObject(job, j.JobObjectExtendedLimitInformation)
        info['BasicLimitInformation'].update(LimitFlags=0x2000 | 0x8, ActiveProcessLimit=1)
        j.SetInformationJobObject(job, j.JobObjectExtendedLimitInformation, info)
        result['job_limits'] = {'kill_on_close': True, 'active_process_limit': 1}
        require(not editor_pids(), 'another editor.exe appeared before launch')
        result['stage'] = 'create_suspended_process'
        result['spawn_attempted'] = True
        process, thread, result['pid'], _ = proc.CreateProcessAsUser(
            limited, str(cfg.EDITOR_EXE), subprocess.list2cmdline([str(cfg.EDITOR_EXE)]), None, None, False,
            con.CREATE_SUSPENDED | con.CREATE_UNICODE_ENVIRONMENT, env, str(cfg.EDITOR_EXE.parent), proc.STARTUPINFO())
        result['stage'] = 'assign_job'
        j.AssignProcessToJobObject(job, process)
        result['job_assigned'] = True
        result['stage'] = 'install_frida_hooks_before_resume'
        timer = threading.Timer(min(30, timeout), canceller.cancel)
        timer.daemon = True
        timer.start()
        with canceller:
            session = frida.attach(result['pid'])
            script = session.create_script(source)
            script.on('message', message)
            script.load()
        timer.cancel()
        require(ready.wait(3) and not failed.is_set(), 'Frida did not confirm all hooks')
        require(next(x for x in result['events'] if x['kind'] == 'ready')['base'] == '0x140000000', 'unexpected editor image base')
        result['stage'] = 'observe'
        proc.ResumeThread(thread)
        result['resumed'] = True
        deadline = time.monotonic() + timeout
        while not done.wait(.1):
            if failed.is_set() or time.monotonic() >= deadline or ev.WaitForSingleObject(process, 0) == 0:
                result['error'] = ('Frida error' if failed.is_set() else 'observation timeout' if time.monotonic() >= deadline
                                   else f'editor exited: {proc.GetExitCodeProcess(process) & 0xffffffff:#010x}')
                break
        result['stage'] = 'completed' if done.is_set() else result['stage']
        native_xml = profile / 'output/native_import_export.xml'
        if native_xml.is_file():
            writable_path(native_xml)
            result['native_export_sha256'] = digest(native_xml)
            result['readback'] = read_export(native_xml, fields, rule)
            put(OUT / 'native_import_export.xml', native_xml.read_bytes())
    except Exception as exc:
        result['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        if timer is not None:
            timer.cancel()
        try:
            if job is not None:
                job.Close()  # Primary termination (including unwinding).
                job = None
        finally:
            try:
                if process is not None:
                    if not result['job_assigned'] or ev.WaitForSingleObject(process, 5000) != 0:
                        if ev.WaitForSingleObject(process, 0) != 0:
                            api.TerminateProcess(process, 1)
                    result['process_signalled'] = ev.WaitForSingleObject(process, 5000) == 0
            finally:
                for handle in (thread, process, limited, token):
                    if handle is not None:
                        handle.Close()
                if session is not None:
                    try:
                        session.detach()
                    except frida.InvalidOperationError:
                        pass
                if profile is not None and result['process_signalled'] is not False:
                    shutil.rmtree(profile)
                    result['profile_removed'] = not profile.exists()
                result['elapsed_s'] = round(time.monotonic() - t0, 3)
    return result


def read_export(path, fields, rule):
    root = ET.parse(path).getroot()
    rows = root.findall("list[@id='db_changes']/record")

    def v(el, key):
        node = el.find(f"*[@id='{key}']")
        return node.get('value') if node is not None else None

    def prop(raw):
        if raw is None:
            return None
        if len(raw) == 4 and not raw.isdecimal():
            return int.from_bytes(raw.encode('ascii'), 'big')
        return int(raw) & 0xffffffff

    def uid(raw):
        if raw is None:
            return None
        if '/' in raw:
            parts = [int(n.strip()) for n in raw.split('/')]
            return (parts[0] << 32) | parts[1]
        return int(raw)

    result = {}
    for f in fields:
        values = [v(r, 'new_value') for r in rows if v(r, 'database_table_type') == str(f['table'])
                  and uid(v(r, 'db_unique_id')) == f['uid'] and prop(v(r, 'property')) == f['property_u32']]
        result[f['code']] = {'native_values': values, 'matches': values == [f['value']]}
    kickoffs = [v(m, 'time') for r in root.findall("record[@id='rule_group']/list[@id='league_comps']/record")
                if v(r, 'competition') == str(rule['comp_dbid']) for m in r.findall("record[@id='match_days']")]
    result['kickoff'] = {'native_values': kickoffs, 'matches': kickoffs == [rule['kickoff']]}
    return result


def enums_result(audit, live):
    rows = []
    events = live['events']
    startup_seen = any(x['kind'] == 'load_default_database_leave' for x in events)
    for r in audit['rows']:
        hits = [x for x in events if x['kind'] == 'enum_registration' and x['code'] == r['code_int']]
        best = next((x for x in reversed(hits) if x.get('registry_readback_matches')), {})
        entries = best.get('entries', [])
        integers = []
        for e in entries:
            key, eid = e['enum_key'], e['enum_id']
            raw = eid['value'] if eid['type'] != 'missing' else key['value']
            if type(raw) is int:
                integers.append(raw)
            elif isinstance(raw, str) and raw.isascii() and raw.lstrip('-').isdigit():
                integers.append(int(raw))
            else:
                integers.append(None)
        complete = bool(entries and all(n is not None and e['label']['type'] == 'si_utf8' and e['label']['value']
                                        for n, e in zip(integers, entries)))
        static = r.get('static_values')
        comparison = {'grade': r['final_grade'], 'static_values': static, 'static_ranges': r.get('static_ranges'),
                      'l3_int_mapping': r.get('l3_int_mapping'), 'evidence': r.get('static_evidence')}
        if static and entries:
            comparison.update(missing_static_values=sorted(set(static) - set(integers)),
                              extra_runtime_values=sorted({i for i in integers if i is not None} - set(static)),
                              same_order=static == integers)
        status = ('L4_EXTRACTED' if complete else 'LAZY_NOT_TRIGGERED' if startup_seen and not hits
                  else 'L3_STATIC_ONLY')
        rows.append({'code': r['code'], 'code_int': r['code_int'], 'status': status,
                     'registration_count': len(hits), 'runtime_integers': integers, 'entries': entries,
                     'events': hits, 'static_comparison': comparison,
                     'planned_site': r['wave2_frida_hook']['site_va'],
                     'note': ('未观察到注册；不证明存在惰性注册。' if status == 'LAZY_NOT_TRIGGERED'
                              else '未获得完整整数及标签回读。' if not complete else None)})
    return {'editor': str(cfg.EDITOR_EXE), 'registrar_va': '0x1405F6E00', 'startup_observed': startup_seen,
            'L4_extracted': sum(r['status'] == 'L4_EXTRACTED' for r in rows), 'rows': rows}


def league_result(fields, rule, live):
    events = live['events']
    verdict = next((v for v in reversed(events) if v['kind'] == 'done'), {})
    readback = live.get('readback', {})
    checks = {**{f['code']: f for f in fields}, 'kickoff': {'value': rule['kickoff']}}
    for k, v in checks.items():
        v.update(readback.get(k, {}))
        v['status'] = 'L4_NATIVE_XML_RETAINED' if v.get('matches') else 'NOT_VERIFIED'
    failures = [x for x in events if x['kind'] in ('engine_error', 'popup_error', 'frida_error')]
    stamps = {x['stage']: x['seconds'] for x in events if x['kind'] == 'stage'}
    durations = {phase: round(stamps[finish] - stamps[start], 3) for phase, start, finish in (
        ('import', 'importing', 'imported'), ('prepare', 'preparing_rules', 'prepared'),
        ('test', 'running_test', 'run_test_finished')) if start in stamps and finish in stamps}
    sim_pass = bool(verdict.get('verified') and verdict.get('error_buffer') == []
                    and not verdict.get('exception') and live['error'] is None and not failures)
    require(len(checks) == 4, 'fixture field coverage drift')
    return {'rule_fixture': rule, 'fixture_sha256': digest(FIXTURE), 'field_checks': checks,
            'native_functions': {'load_default_database': '0x1401DB990', 'load_database': '0x1401DBC80',
                                 'import': '0x14010E270', 'prepare': '0x14014A1A0', 'test': '0x1401511C0'},
            'native_verdict': verdict or None, 'native_errors': failures, 'native_elapsed_s': durations,
            'fatal_rule_error_count': 0 if sim_pass else None,
            'rule_simulation_pass': sim_pass, 'native_export_sha256': live.get('native_export_sha256'),
            'live': {k: v for k, v in live.items() if k != 'events'},
            'events': [e for e in events if e['kind'] != 'enum_registration']}


def write_report(ens, league):
    ok = league['acceptance_pass']
    live = league['live']
    safety = league['safety']
    lines = ['# W5-05 — FM27 硬枚举与联赛字段真机验收', '',
             f"- UTC：{league['utc']}；验收：{'PASS' if ok else '未通过'}。",
             f"- 运行阶段：`{live['stage']}`；原因：{live.get('error') or '见原生返回状态'}。",
             f"- 原盘校验：{len(safety['before'])} 个文件（默认覆盖游戏与 Editor 的各 13 个 `.dat`、`editor.exe`、`basic comps.fmf`）的 SHA-256、mtime、size 前后一致 = `{safety['unchanged']}`。",
             f"- 进程核验：运行前 `{safety['editor_pids_before']}`；本任务 PID `{live['pid']}`；运行后 `{safety['editor_pids_after']}`。",
             f"- 启动调用={live['spawn_attempted']}；已入 kill-on-close Job={live['job_assigned']}；进程句柄已终止={live['process_signalled']}；隔离 profile 已移除={live['profile_removed']}。",
             '- 已存在进程不挂载、不终止。隔离启动同时使用随机限制 SID 的 write-restricted token；环境变量不是唯一写保护。未对整棵真实文档目录做事后内容扫描。', '',
             f"## A. 硬枚举：{ens['L4_extracted']}/15 完整运行时回读", '',
             '只从 `editor.exe` 注册器 `0x1405F6E00` 入参及返回后 registry 回读取证。部分结果不冒充完整记录；`LAZY_NOT_TRIGGERED` 只表示已观察启动但未命中注册。', '',
             '| 4CC | 状态 | 命中 | 运行时整数项 | Wave 1 |', '|---|---|---:|---:|---|']
    for r in ens['rows']:
        lines.append(f"| `{r['code']}` | `{r['status']}` | {r['registration_count']} | {sum(i is not None for i in r['runtime_integers'])} | `{r['static_comparison']['grade']}` |")
    lines.extend(['', '## B. 联赛字段', '',
                  '- 合成 XML 采用官方 `basic comps/eng.xml` 的男足规则及 W4-05 信封；仅覆盖英超开球时间并写入三个 data change 记录。规则节点经 W5-02 核对，4CC 与十进制 property 经 W5-03 核对。',
                  '- 原生 XML 回读只证明编辑器保留了变更记录／规则节点，不证明数据库对象读值或模拟中实际使用该开球时间。',
                  f"- 模拟通过：`{league['rule_simulation_pass']}`；致命规则错误数：`{league['fatal_rule_error_count']}`；总耗时：`{live.get('elapsed_s')}` 秒。未运行不得写成零错误。", ''])
    for k, v in league['field_checks'].items():
        lines.append(f"- `{k}` = `{v['value']}`：`{v['status']}`。")
    lines.extend(['', '原生返回状态与完整已捕获错误见 `l4_league_field_verify.json`。', ''])
    put(OUT / 'REPORT.md', '\n'.join(lines))
    put(OUT / 'DONE.md', '# W5-05\n\n' + ('PASS\n' if ok else '未通过：不可标记为 L4 PASS。\n') +
        f"\n- A：{ens['L4_extracted']}/15；B：模拟通过={league['rule_simulation_pass']}；见 `REPORT.md`。\n"
        + (f"- 阻塞／错误：{live['error']}\n" if live.get('error') else ''))


def qualifies(ens, league):
    safety, live = league['safety'], league['live']
    return bool(ens['L4_extracted'] == len(CODES) and league['rule_simulation_pass']
                and all(x['status'] == 'L4_NATIVE_XML_RETAINED' for x in league['field_checks'].values())
                and safety['unchanged'] and not safety['editor_pids_before'] and not safety['editor_pids_after']
                and live['job_assigned'] and live['process_signalled'] and live['profile_removed'])


def build(timeout):
    import win32event as ev

    mutex = ev.CreateMutex(None, False, 'Local\\FM27_W5_05_isolated_editor')
    locked = ev.WaitForSingleObject(mutex, 0) in (0, 0x80)
    try:
        require(locked, 'another W5-05 run owns the launch mutex')
        pids_before = editor_pids()
        before = protected_snapshot(hashes=True)
        audit = load(AUDIT)
        require([r['code'] for r in audit['rows']] == CODES and all(
            r['code_int'] == int.from_bytes(r['code'].encode('ascii'), 'big') for r in audit['rows']), 'audit target drift')
        xml, fields, rule = build_fixture()
        assert ET.fromstring(xml).find("record[@id='rule_group']") is not None
        put(FIXTURE, xml)
        # Compile composition even if live is blocked by a pre-existing PID.
        agent({})
        live = {'stage': 'preflight', 'pid': None, 'job_assigned': False, 'resumed': False,
                'spawn_attempted': False, 'process_signalled': None, 'profile_removed': None, 'events': [], 'elapsed_s': 0}
        try:
            if pids_before:
                live['error'] = f'已有 editor.exe PID {pids_before}；为遵守单点验收，未启动、未挂载、未终止。'
            else:
                live = run_live(fields, rule, timeout)
        finally:
            after = protected_snapshot(hashes=True)
            pids_after = editor_pids()
        ens = enums_result(audit, live)
        league = league_result(fields, rule, live)
        league.update(utc=datetime.now(timezone.utc).isoformat(), safety={'before': before, 'after': after,
                      'unchanged': before == after, 'editor_pids_before': pids_before, 'editor_pids_after': pids_after})
        league['acceptance_pass'] = qualifies(ens, league)
        save(ENUM_FILE, ens)
        save(LEAGUE_FILE, league)
        write_report(ens, league)
        print(f"L4 enum {ens['L4_extracted']}/15; simulation={league['rule_simulation_pass']}; {live.get('error') or ''}")
        return 0 if league['acceptance_pass'] else 1
    finally:
        if locked:
            ev.ReleaseMutex(mutex)
        mutex.Close()


def selftest():
    ens, league = load(OUT / ENUM_FILE), load(OUT / LEAGUE_FILE)
    require([r['code'] for r in ens['rows']] == CODES, '15-target coverage invalid')
    statuses = {'L4_EXTRACTED', 'L3_STATIC_ONLY', 'LAZY_NOT_TRIGGERED'}
    require(all(r['status'] in statuses and (r['status'] != 'L4_EXTRACTED' or
                r['runtime_integers'] and all(x is not None for x in r['runtime_integers']) and
                any(x.get('registry_readback_matches') for x in r['events'])) for r in ens['rows']), 'bad enum evidence')
    require(ens['L4_extracted'] == sum(r['status'] == 'L4_EXTRACTED' for r in ens['rows']), 'bad enum tally')
    require(league['fixture_sha256'] == digest(FIXTURE), 'fixture changed')
    require(set(league['field_checks']) == {'Cyfn', 'Csnm', 'cnam', 'kickoff'}, 'field evidence missing')
    fields = [v for k, v in league['field_checks'].items() if k != 'kickoff']
    fixture_fields = read_export(FIXTURE, fields, league['rule_fixture'])
    require(all(v['matches'] for v in fixture_fields.values()), 'fixture fields do not match expected values')
    if league.get('native_export_sha256'):
        saved = OUT / 'native_import_export.xml'
        require(digest(saved) == league['native_export_sha256'], 'native export hash changed')
        readback = read_export(saved, fields, league['rule_fixture'])
        require(all(league['field_checks'][k]['matches'] == v['matches'] and
                    league['field_checks'][k]['native_values'] == v['native_values'] for k, v in readback.items()),
                'native export no longer matches readback evidence')
    s = league['safety']
    require(s['unchanged'] and s['before'] == s['after'], 'recorded source snapshot changed')
    current = protected_snapshot(hashes=False)
    require(current == {p: {k: r[k] for k in ('mtime_ns', 'size')} for p, r in s['after'].items()}, 'source metadata changed')
    require(league['acceptance_pass'] == qualifies(ens, league), 'acceptance evidence inconsistent')
    require(all((OUT / f).stat().st_size > 0 for f in ('REPORT.md', 'DONE.md')), 'missing reports')
    pids = editor_pids()
    if pids or not league['acceptance_pass']:
        print(f"Offline artifacts consistent, but L4 acceptance incomplete; visible editor.exe PID(s): {pids}")
        return 1
    print('Offline evidence and process checks PASS')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build', action='store_true', help='Create XML and run a single isolated live capture')
    mode.add_argument('--selftest', action='store_true', help='Validate existing evidence and current read-only/process checks')
    parser.add_argument('--live', action='store_true', help='Rerun live capture before --selftest')
    parser.add_argument('--timeout', type=float, default=240, help='Seconds to observe the editor after resuming')
    args = parser.parse_args()
    if not 1 <= args.timeout <= 1800 or (args.live and not args.selftest):
        parser.error('require 1 <= --timeout <= 1800; --live requires --selftest')
    try:
        if args.build:
            return build(args.timeout)
        if args.live:
            rc = build(args.timeout)
            if rc:
                return rc
        return selftest()
    except ValueError as exc:
        print(f'Validation error: {exc}', file=sys.stderr)
        return 1
    except Exception as exc:
        print(f'Fatal: {type(exc).__name__}: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
