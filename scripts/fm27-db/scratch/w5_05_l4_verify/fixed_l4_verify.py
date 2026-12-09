#!/usr/bin/env python3
"""W5-05: isolated FM27 editor enum capture and headless league verification."""
from __future__ import annotations

import argparse
import csv
import ctypes
from ctypes import wintypes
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

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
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
try {
  const getLastError = new NativeFunction(Module.getExportByName('kernel32.dll', 'GetLastError'), 'uint32', []);
  const traceExit = (kind, args) => {
    const frames = Thread.backtrace(this.context, Backtracer.ACCURATE).slice(0, 16);
    emit('process_exit', {
      kind, code: args[0].toUInt32(), last_error: getLastError(),
      return_address: String(this.returnAddress),
      backtrace: frames.map(a => String(a)),
      modules: frames.map(a => {
        const m = Process.findModuleByAddress(a);
        return m ? `${m.name}+${a.sub(m.base)}` : null;
      })
    });
  };
  Interceptor.attach(Module.getExportByName('kernel32.dll', 'ExitProcess'), {
    onEnter(args) { traceExit('ExitProcess', args); }
  });
  Interceptor.attach(Module.getExportByName('ntdll.dll', 'RtlExitUserProcess'), {
    onEnter(args) { traceExit('RtlExitUserProcess', args); }
  });
} catch (hookError) {
  emit('exit_hook_error', {message:String(hookError)});
}
Interceptor.flush();
emit('ready', {base:String(mod.base), path:mod.path});
''')
    s = replace_one(s, 'let ranOnce = false;', 'let ranOnce = false, wDatabaseOK = false;')
    return replace_one(s, '''    if (ok && !ranOnce) {
      ranOnce = true;
      runHeadlessVerification();
    }''', '    wDatabaseOK = ok;')


class _SID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [('Sid', ctypes.c_void_p), ('Attributes', wintypes.DWORD)]


class _SECURITY_CAPABILITIES(ctypes.Structure):
    _fields_ = [('AppContainerSid', ctypes.c_void_p),
                ('Capabilities', ctypes.POINTER(_SID_AND_ATTRIBUTES)),
                ('CapabilityCount', wintypes.DWORD), ('Reserved', wintypes.DWORD)]


class _STARTUPINFO(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('lpReserved', wintypes.LPWSTR),
                ('lpDesktop', wintypes.LPWSTR), ('lpTitle', wintypes.LPWSTR),
                ('dwX', wintypes.DWORD), ('dwY', wintypes.DWORD),
                ('dwXSize', wintypes.DWORD), ('dwYSize', wintypes.DWORD),
                ('dwXCountChars', wintypes.DWORD), ('dwYCountChars', wintypes.DWORD),
                ('dwFillAttribute', wintypes.DWORD), ('dwFlags', wintypes.DWORD),
                ('wShowWindow', wintypes.WORD), ('cbReserved2', wintypes.WORD),
                ('lpReserved2', ctypes.POINTER(ctypes.c_byte)),
                ('hStdInput', wintypes.HANDLE), ('hStdOutput', wintypes.HANDLE),
                ('hStdError', wintypes.HANDLE)]


class _STARTUPINFOEX(ctypes.Structure):
    _fields_ = [('StartupInfo', _STARTUPINFO), ('lpAttributeList', ctypes.c_void_p)]


class _PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', wintypes.HANDLE), ('hThread', wintypes.HANDLE),
                ('dwProcessId', wintypes.DWORD), ('dwThreadId', wintypes.DWORD)]


class _TOKEN_APPCONTAINER_INFORMATION(ctypes.Structure):
    _fields_ = [('TokenAppContainer', ctypes.c_void_p)]


class _TOKEN_MANDATORY_LABEL(ctypes.Structure):
    _fields_ = [('Label', _SID_AND_ATTRIBUTES)]


def _win32():
    """Bind only the AppContainer APIs missing from pywin32, with explicit x64 layouts."""
    userenv = ctypes.WinDLL('userenv', use_last_error=True)
    advapi = ctypes.WinDLL('advapi32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    userenv.CreateAppContainerProfile.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR,
        ctypes.POINTER(_SID_AND_ATTRIBUTES), wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)]
    userenv.CreateAppContainerProfile.restype = ctypes.c_long
    userenv.DeleteAppContainerProfile.argtypes = [wintypes.LPCWSTR]
    userenv.DeleteAppContainerProfile.restype = ctypes.c_long
    advapi.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p)]
    advapi.ConvertSidToStringSidW.restype = wintypes.BOOL
    advapi.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
        wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    advapi.GetTokenInformation.restype = wintypes.BOOL
    kernel.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p,
        ctypes.c_void_p, wintypes.BOOL, wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR,
        ctypes.POINTER(_STARTUPINFO), ctypes.POINTER(_PROCESS_INFORMATION)]
    kernel.CreateProcessW.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    kernel.InitializeProcThreadAttributeList.argtypes = [ctypes.c_void_p, wintypes.DWORD,
        wintypes.DWORD, ctypes.POINTER(ctypes.c_size_t)]
    kernel.InitializeProcThreadAttributeList.restype = wintypes.BOOL
    kernel.UpdateProcThreadAttribute.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_size_t,
        ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p]
    kernel.UpdateProcThreadAttribute.restype = wintypes.BOOL
    kernel.DeleteProcThreadAttributeList.argtypes = [ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    return userenv, advapi, kernel


def create_appcontainer_profile(name):
    userenv, advapi, kernel = _win32()
    sid_ptr = ctypes.c_void_p()
    hr = userenv.CreateAppContainerProfile(name, 'FM27 W5-05 one-time verifier',
        'One-time isolated FM27 L4 verification profile', None, 0, ctypes.byref(sid_ptr))
    if hr < 0:
        raise ctypes.WinError(ctypes.get_last_error())
    require(bool(sid_ptr.value), 'CreateAppContainerProfile returned no SID')
    sid_text_ptr = ctypes.c_wchar_p()
    if not advapi.ConvertSidToStringSidW(sid_ptr, ctypes.byref(sid_text_ptr)):
        kernel.LocalFree(sid_ptr)
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        sid_text = sid_text_ptr.value
    finally:
        kernel.LocalFree(sid_text_ptr)
    return sid_ptr, sid_text


def delete_appcontainer_profile(name):
    userenv, _, _ = _win32()
    hr = userenv.DeleteAppContainerProfile(name)
    if hr < 0:
        raise ctypes.WinError(ctypes.get_last_error())


def grant_appcontainer_profile(profile, app_sid_text):
    """Grant the unique lowbox SID full control only beneath the one-time profile."""
    import win32security as sec

    app_sid = sec.ConvertStringSidToSid(app_sid_text)
    acl = sec.GetNamedSecurityInfo(str(profile), sec.SE_FILE_OBJECT,
        sec.DACL_SECURITY_INFORMATION).GetSecurityDescriptorDacl()
    # Both OBJECT_INHERIT_ACE and CONTAINER_INHERIT_ACE: every copied file is writable,
    # not merely directories. No broad user/group SID is added.
    acl.AddAccessAllowedAceEx(0x3, 0x3, 0x1f01ff, app_sid)
    sec.SetNamedSecurityInfo(str(profile), sec.SE_FILE_OBJECT, sec.DACL_SECURITY_INFORMATION,
        None, None, acl, None)
    return app_sid_text


def spawn_lowbox(app_sid_ptr, executable, env, cwd):
    """Create a suspended AppContainer process using the documented STARTUPINFOEX path."""
    import win32api as api
    import win32con as con

    _, _, kernel = _win32()
    size = ctypes.c_size_t()
    if kernel.InitializeProcThreadAttributeList(None, 2, 0, ctypes.byref(size)):
        raise ValueError('unexpected successful two-pass attribute-list sizing')
    require(ctypes.get_last_error() == 122 and size.value, 'could not size AppContainer attribute list')
    attributes = ctypes.create_string_buffer(size.value)
    if not kernel.InitializeProcThreadAttributeList(attributes, 2, 0, ctypes.byref(size)):
        raise ctypes.WinError(ctypes.get_last_error())
    pi = _PROCESS_INFORMATION()
    raw_handles = []
    try:
        capabilities = _SECURITY_CAPABILITIES(app_sid_ptr, None, 0, 0)
        if not kernel.UpdateProcThreadAttribute(attributes, 0, 0x20009, ctypes.byref(capabilities),
                                                ctypes.sizeof(capabilities), None, None):
            raise ctypes.WinError(ctypes.get_last_error())
        # The pinned editor has a .reloc section but no DYNAMICBASE flag. Lowbox loading
        # otherwise collides with a reserved system-DLL range (ERROR_ILLEGAL_DLL_RELOCATION).
        # Force relocation; Frida addresses are already relative to Process.getModuleByName().
        relocation_policy = wintypes.DWORD(0x1)  # PROCESS_CREATION_MITIGATION_POLICY_FORCE_RELOCATE_IMAGES
        if not kernel.UpdateProcThreadAttribute(attributes, 0, 0x20007, ctypes.byref(relocation_policy),
                                                ctypes.sizeof(relocation_policy), None, None):
            raise ctypes.WinError(ctypes.get_last_error())
        startup = _STARTUPINFOEX()
        startup.StartupInfo.cb = ctypes.sizeof(startup)
        startup.lpAttributeList = ctypes.addressof(attributes)
        env_text = ''.join(f'{k}={v}\0' for k, v in sorted(env.items(), key=lambda item: item[0].upper())) + '\0'
        env_buffer = ctypes.create_string_buffer(env_text.encode('utf-16-le'))
        command = ctypes.create_unicode_buffer(subprocess.list2cmdline([str(executable)]))
        flags = con.CREATE_SUSPENDED | con.CREATE_UNICODE_ENVIRONMENT | 0x00080000
        if not kernel.CreateProcessW(str(executable), command, None, None, False,
                flags, env_buffer, str(cwd), ctypes.cast(ctypes.byref(startup), ctypes.POINTER(_STARTUPINFO)),
                ctypes.byref(pi)):
            raise ctypes.WinError(ctypes.get_last_error())
        raw_handles = [pi.hProcess, pi.hThread]
        pid, tid = pi.dwProcessId, pi.dwThreadId
    finally:
        kernel.DeleteProcThreadAttributeList(attributes)
    # Convert native handles to pywin32 handles; the process remains suspended throughout.
    process = thread = None
    try:
        process = api.OpenProcess(con.PROCESS_ALL_ACCESS, False, pid)
        thread = api.OpenThread(0x1fffff, False, tid)  # THREAD_ALL_ACCESS
    except Exception:
        if pi.hProcess:
            api.TerminateProcess(pi.hProcess, 1)
        raise
    finally:
        for handle in raw_handles:
            kernel.CloseHandle(handle)
        if thread is None and process is not None:
            process.Close()
    return process, thread, pid


def token_appcontainer_info(token):
    """Query the actual process token; never infer lowbox status from launch arguments."""
    _, advapi, kernel = _win32()

    def query(cls):
        needed = wintypes.DWORD()
        advapi.GetTokenInformation(int(token), cls, None, 0, ctypes.byref(needed))
        error = ctypes.get_last_error()
        require(error == 122 and needed.value, f'GetTokenInformation({cls}) sizing failed: {error}')
        buffer = ctypes.create_string_buffer(needed.value)
        if not advapi.GetTokenInformation(int(token), cls, buffer, needed.value, ctypes.byref(needed)):
            raise ctypes.WinError(ctypes.get_last_error())
        return buffer

    is_app = ctypes.c_uint32.from_buffer(query(29)).value != 0
    number = ctypes.c_uint32.from_buffer(query(32)).value
    info = _TOKEN_APPCONTAINER_INFORMATION.from_buffer(query(31))
    sid_text = None
    if info.TokenAppContainer:
        sid = ctypes.c_wchar_p()
        if not advapi.ConvertSidToStringSidW(info.TokenAppContainer, ctypes.byref(sid)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            sid_text = sid.value
        finally:
            kernel.LocalFree(sid)
    return {'is_appcontainer': is_app, 'appcontainer_number': number, 'appcontainer_sid': sid_text}


def token_integrity_info(token):
    """Read the actual process token integrity SID and attributes."""
    _, advapi, kernel = _win32()
    needed = wintypes.DWORD()
    advapi.GetTokenInformation(int(token), 25, None, 0, ctypes.byref(needed))
    require(ctypes.get_last_error() == 122 and needed.value, 'could not size TokenIntegrityLevel')
    buffer = ctypes.create_string_buffer(needed.value)
    if not advapi.GetTokenInformation(int(token), 25, buffer, needed.value, ctypes.byref(needed)):
        raise ctypes.WinError(ctypes.get_last_error())
    label = _TOKEN_MANDATORY_LABEL.from_buffer(buffer)
    require(bool(label.Label.Sid), 'TokenIntegrityLevel returned no SID')
    sid = ctypes.c_wchar_p()
    if not advapi.ConvertSidToStringSidW(label.Label.Sid, ctypes.byref(sid)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        sid_text = sid.value
    finally:
        kernel.LocalFree(sid)
    return {'sid': sid_text, 'attributes': label.Label.Attributes}


def create_low_integrity_sandbox(profile):
    """Create only the one-time sandbox tree with a Low mandatory-integrity label."""
    import win32file as wf
    import win32security as sec

    require(not profile.exists(), f'sandbox path already exists: {profile}')
    low_sid = sec.ConvertStringSidToSid('S-1-16-4096')
    sacl = sec.ACL()
    # AddMandatoryAce(AceRevision, AccessMask, AceFlags, Sid). Inherit to files/directories.
    sacl.AddMandatoryAce(2, sec.SYSTEM_MANDATORY_LABEL_NO_WRITE_UP, 0x3, low_sid)
    descriptor = sec.SECURITY_DESCRIPTOR()
    descriptor.Initialize()
    descriptor.SetSecurityDescriptorSacl(True, sacl, False)
    attributes = sec.SECURITY_ATTRIBUTES()
    attributes.SECURITY_DESCRIPTOR = descriptor
    attributes.bInheritHandle = False
    wf.CreateDirectory(str(profile), attributes)
    return 'S-1-16-4096'


def verify_write_boundary(profile, process_token, sandbox_editor, sandbox_game, sandbox_basic):
    """Probe requested rights with OPEN_EXISTING only; never modify protected files."""
    import pywintypes
    import win32api as api
    import win32con as con
    import win32file as wf
    import win32security as sec
    from win32com.shell import shell, shellcon

    docs = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_PERSONAL, None, 0)).resolve(strict=True)
    system32 = (Path(os.environ['WINDIR']) / 'System32').resolve(strict=True)
    protected_dirs = list(dict.fromkeys((cfg.GAME_DIR.parent, cfg.GAME_DIR, cfg.EDITOR_DIR,
        cfg.EDITOR_EXE.parent, cfg.DB_DIR, docs, system32, OUT)))
    protected_files = list(dict.fromkeys((cfg.EDITOR_EXE, cfg.dat_path('server_db.dat'), Path(__file__).resolve())))
    for path in (profile, *protected_dirs):
        drive = path.resolve(strict=True).anchor
        require(wf.GetDriveType(drive) == con.DRIVE_FIXED and api.GetVolumeInformation(drive)[4] == 'NTFS',
                f'lowbox launch requires local NTFS: {path}')
    share = con.FILE_SHARE_READ | con.FILE_SHARE_WRITE | con.FILE_SHARE_DELETE
    denied, sandbox_writes, system_reads = [], [], []

    def open_existing(path, rights, flags=0):
        handle = wf.CreateFile(str(path), rights, share, None, con.OPEN_EXISTING, flags, None)
        handle.Close()

    sec.ImpersonateLoggedOnUser(process_token)
    try:
        for p, flags, rights in (
            *((d, con.FILE_FLAG_BACKUP_SEMANTICS, (2, 4, 0x40, 0x10000, 0x100)) for d in protected_dirs),
            *((f, 0, (2, 4, 0x10000, 0x100)) for f in protected_files),
        ):
            for right in rights:
                try:
                    open_existing(p, right, flags)
                except pywintypes.error as exc:
                    # Sharing violations or missing paths are not evidence of an ACL denial.
                    require(exc.winerror == 5, f'could not prove write denial on {p} ({right:#x}): {exc}')
                else:
                    raise ValueError(f'write/delete handle granted on protected path {p} ({right:#x})')
            denied.append(str(p))
        for directory in (profile, sandbox_editor.parent, sandbox_game,
                          sandbox_game / 'shared/data/database/db/2700/2700_fm', profile / 'output'):
            for right in (0x1, 0x20, 0x80):
                open_existing(directory, right, con.FILE_FLAG_BACKUP_SEMANTICS)
        sandbox_files = dict.fromkeys((sandbox_basic, profile / FIXTURE.name,
            sandbox_game / 'shared/data/database/db/2700/2700_fm' / cfg.THIRTEEN_DAT[0]))
        for file_path in sandbox_files:
            for right in (2, 4, 0x100, 0x10000):
                open_existing(file_path, right)
            sandbox_writes.append(str(file_path))
        read_files = dict.fromkeys([sandbox_editor, sandbox_basic, *(d / n for d in
                                    (sandbox_editor.parent / 'shared/data/database/db/2700/2700_fm',
                                     sandbox_game / 'shared/data/database/db/2700/2700_fm')
                                    for n in cfg.THIRTEEN_DAT)])
        for file_path in read_files:
            open_existing(file_path, 0x80000000)
        for name in ('kernel32.dll', 'ntdll.dll', 'user32.dll', 'ole32.dll'):
            file_path = system32 / name
            open_existing(file_path, 0x80000000 | 0x20)
            system_reads.append(str(file_path))
    finally:
        sec.RevertToSelf()
    return {'write_denied': denied, 'sandbox_write_grants': sandbox_writes, 'system_read_exec': system_reads}


def run_live(fields, rule, timeout):
    import win32api as api
    import win32con as con
    import win32event as ev
    import win32job as j
    import win32process as proc
    import win32security as sec

    result = {'events': [], 'pid': None, 'stage': 'preflight', 'error': None,
              'job_assigned': False, 'resumed': False, 'process_signalled': None,
              'profile_removed': None, 'spawn_attempted': False,
              'launch_model': 'low_integrity_unique_sandbox'}
    profile = None
    frida = None
    process_token = process = thread = job = session = None
    ready, done, failed = threading.Event(), threading.Event(), threading.Event()
    t0 = time.monotonic()
    started_wall_ns = time.time_ns()
    canceller = timer = None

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
        result['profile'] = str(profile)
        result['stage'] = 'create_low_integrity_sandbox'
        result['sandbox_integrity_sid'] = create_low_integrity_sandbox(profile)
        for folder in ('AppData/Roaming', 'AppData/Local', 'Temp', 'Public', 'Documents', 'output'):
            (profile / folder).mkdir(parents=True, exist_ok=False)
        result['stage'] = 'copy_sandbox_assets'
        sandbox_editor = profile / 'editor'
        sandbox_game = profile / 'game'
        # The Low label is installed before copying, so the complete sandbox tree inherits it.
        shutil.copytree(cfg.EDITOR_DIR, sandbox_editor)
        shutil.copytree(cfg.GAME_DIR / 'shared/data/database/db/2700/2700_fm',
                        sandbox_game / 'shared/data/database/db/2700/2700_fm')
        sandbox_basic = sandbox_editor / 'data' / 'basic comps.fmf'
        sandbox_editor_exe = sandbox_editor / 'editor.exe'
        require(digest(sandbox_editor_exe) == PIN, 'sandbox editor hash mismatch')
        require(sandbox_basic.is_file(), 'sandbox basic comps missing')
        result['sandbox_assets'] = {'editor': str(sandbox_editor), 'game_database': str(sandbox_game)}
        shutil.copyfile(FIXTURE, profile / FIXTURE.name)
        env = dict(os.environ)
        for key, folder in (('USERPROFILE', ''), ('APPDATA', 'AppData/Roaming'), ('LOCALAPPDATA', 'AppData/Local'),
                            ('TEMP', 'Temp'), ('TMP', 'Temp'), ('HOME', ''), ('PUBLIC', 'Public')):
            env[key] = str(profile / folder)
        env['HOMEDRIVE'], env['HOMEPATH'] = profile.drive, str(profile)[len(profile.drive):]
        env['FM27_GAME_DIR'] = str(sandbox_game)
        env['FM27_EDITOR_DIR'] = str(sandbox_editor)
        env['FM27_DB_DIR'] = str(sandbox_game / 'shared/data/database/db/2700/2700_fm')
        result['isolated_environment'] = {k: env[k] for k in
            ('USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'TEMP', 'TMP', 'HOME', 'PUBLIC')}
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
        result['stage'] = 'create_suspended_low_integrity_process'
        result['spawn_attempted'] = True
        process, thread, result['pid'], _ = proc.CreateProcess(
            str(sandbox_editor_exe), subprocess.list2cmdline([str(sandbox_editor_exe)]), None, None, False,
            con.CREATE_SUSPENDED | con.CREATE_UNICODE_ENVIRONMENT, env, str(sandbox_editor), proc.STARTUPINFO())
        result['stage'] = 'assign_job'
        j.AssignProcessToJobObject(job, process)
        result['job_assigned'] = True
        result['stage'] = 'verify_actual_process_token'
        process_token = sec.OpenProcessToken(process, con.TOKEN_ALL_ACCESS)
        integrity = token_integrity_info(process_token)
        result['process_token'] = {'integrity': integrity}
        result['low_integrity_token'] = integrity['sid'] == 'S-1-16-4096'
        require(result['low_integrity_token'], 'spawned token is not Low integrity')
        result['stage'] = 'probe_write_denial_and_system_read'
        boundary = verify_write_boundary(profile, process_token, sandbox_editor_exe, sandbox_game, sandbox_basic)
        result['write_denied_open_existing'] = boundary['write_denied']
        result['boundary_probes'] = {'sandbox_write_grants': boundary['sandbox_write_grants'],
                                     'system_read_exec': boundary['system_read_exec']}
        result['stage'] = 'install_frida_hooks_before_resume'
        # Frida 16 unpacks its agent beneath the client's TEMP. Keep that extraction inside
        # the same one-time profile so the lowbox target can read/execute it without any
        # grant on the real user or system directories.
        saved_temp = {key: os.environ.get(key) for key in ('TEMP', 'TMP')}
        os.environ['TEMP'] = os.environ['TMP'] = str(profile / 'Temp')
        try:
            import frida as frida_module
            frida = frida_module
            result['frida_version'] = frida.__version__
            canceller = frida.Cancellable()
            timer = threading.Timer(min(30, timeout), canceller.cancel)
            timer.daemon = True
            timer.start()
            with canceller:
                session = frida.attach(result['pid'])
                script = session.create_script(source)
                script.on('message', message)
                script.load()
            timer.cancel()
        finally:
            for key, value in saved_temp.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
        require(ready.wait(3) and not failed.is_set(), 'Frida did not confirm all hooks')
        ready_event = next(x for x in result['events'] if x['kind'] == 'ready')
        require(int(ready_event['base'], 16) > 0 and
                Path(ready_event.get('path', '')).name.casefold() == 'editor.exe', 'unexpected editor module')
        result['editor_base'] = ready_event['base']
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
        if result['stage'] == 'install_frida_hooks_before_resume':
            result['injection_boundary'] = ('Frida attach/script-load did not complete in the suspended '
                'Low-integrity process; editor was never resumed')
            if process_token is not None and profile is not None:
                import pywintypes
                import win32file as wf
                candidates = sorted((profile / 'Temp').glob('frida-*/x86_64/frida-agent.dll'),
                                    key=lambda p: p.stat().st_mtime_ns)
                result['frida_agent_candidates'] = [str(p) for p in candidates]
                if candidates:
                    sec.ImpersonateLoggedOnUser(process_token)
                    try:
                        handle = wf.CreateFile(str(candidates[-1]), 0x80000000 | 0x20,
                            con.FILE_SHARE_READ | con.FILE_SHARE_WRITE | con.FILE_SHARE_DELETE,
                            None, con.OPEN_EXISTING, 0, None)
                        handle.Close()
                        result['frida_agent_read_exec_under_process_token'] = True
                    except pywintypes.error as probe_exc:
                        result['frida_agent_read_exec_under_process_token'] = False
                        result['frida_agent_probe_error'] = f'winerror={probe_exc.winerror}: {probe_exc}'
                    finally:
                        sec.RevertToSelf()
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
                for handle in (thread, process, process_token):
                    if handle is not None:
                        handle.Close()
                if session is not None and frida is not None:
                    try:
                        session.detach()
                    except frida.InvalidOperationError:
                        pass
                cleanup_errors = []
                if profile is not None and result['process_signalled'] is not False:
                    if result.get('error') and profile.exists():
                        diagnostics = []
                        candidates = [p for p in profile.rglob('*') if p.is_file()
                            and p.stat().st_size <= 5 * 1024 * 1024
                            and (p.stat().st_mtime_ns >= started_wall_ns
                                 or any(part in ('AppData', 'Temp', 'output') for part in p.parts))
                            and p.suffix.lower() in ('.log', '.txt', '.xml', '.json', '.dmp', '.cfg', '.ini')]
                        for source_path in sorted(candidates, key=lambda p: str(p))[:30]:
                            target_path = OUT / 'diagnostics' / profile.name / source_path.relative_to(profile)
                            put(target_path, source_path.read_bytes())
                            diagnostics.append(str(target_path))
                        if diagnostics:
                            result['diagnostics'] = diagnostics
                    try:
                        shutil.rmtree(profile)
                        result['profile_removed'] = not profile.exists()
                    except Exception as cleanup_exc:
                        cleanup_errors.append(f'profile: {type(cleanup_exc).__name__}: {cleanup_exc}')
                        result['profile_removed'] = False
                if cleanup_errors:
                    result['cleanup_error'] = '; '.join(cleanup_errors)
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
             '- 已存在进程不挂载、不终止。隔离启动采用低完整性强制标签：只有一次性 sandbox 树被标为 Low，原盘 Editor/游戏/文档保持原标签；环境变量不是唯一写保护。未对整棵真实文档目录做事后内容扫描。', '',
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
                and live.get('low_integrity_token') and live.get('sandbox_integrity_sid') == 'S-1-16-4096'
                and live.get('boundary_probes', {}).get('system_read_exec')
                and live.get('boundary_probes', {}).get('sandbox_write_grants')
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
