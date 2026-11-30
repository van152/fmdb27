"""Windows-only restricted launch and observational Frida hooks for W3-02."""
from __future__ import annotations

import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
import time

import fm27_config as cfg

JS = r'''
const opt = OPTIONS;
const m = Process.getModuleByName('editor.exe');
const va = r => m.base.add(r);
const seq = Object.create(null), rows = Object.create(null), candidates = Object.create(null);
const sampled = Object.create(null);
const classes = {
  3: ['CLUB',0x1d09cf8,0x8c9f00,0x8ed8b0],
  9: ['NATIONAL_TEAM_CONTAINER',0x1d16bc8,0xad46f0,0xadcd50],
  10: ['NATION',0x1d167b8,0xabd160,0xac2910],
  25: ['COMP',0x1cf25f8,0x811a00,0x80b800]
};
function event(kind, fields) { send(Object.assign({kind, tid: Process.getCurrentThreadId()}, fields)); }
function hook(rva, callback) { Interceptor.attach(va(rva), callback); }
function globals() {
  return {version_a: va(0x20cdbd8).readU16(), version_b: va(0x20cdbe0).readU16(),
          factory_guard_a: va(0x20cdbc8).readU8(), factory_guard_b: va(0x20cdd35).readU8()};
}
function pathKey(s) { return s.replace(/^\\\\\?\\/, '').replace(/\//g, '\\').toLowerCase(); }
const copies = Object.create(null);
for (const [original, copy] of opt.redirects) copies[pathKey(original)] = copy;
const installed = [];
for (const module of ['kernelbase.dll', 'kernel32.dll']) {
  const addr = Module.findExportByName(module, 'CreateFileW');
  if (addr === null || installed.some(x => x.equals(addr))) continue;
  installed.push(addr);
  Interceptor.attach(addr, {
    onEnter(args) {
      if (args[0].isNull()) return;
      let path;
      try { path = args[0].readUtf16String(); } catch (_) { return; }
      if (!/\.dat$/i.test(path)) return;
      const access = args[1].toUInt32(), disposition = args[4].toUInt32();
      const key = pathKey(path);
      const resolved = /^(?:[a-z]:|\\)/.test(key) ? key : pathKey(opt.cwd) + '\\' + key;
      // GENERIC_READ and specific rights that cannot modify the file; OPEN_EXISTING only.
      const readOnly = (access & ~0x801200a9) === 0 && disposition === 3 &&
                       (args[5].toUInt32() & 0x04000000) === 0;
      const copy = readOnly ? copies[resolved] : undefined;
      this.info = {module, path, access, disposition, redirect: copy || null};
      if (copy) { this.buf = Memory.allocUtf16String(copy); args[0] = this.buf; }
    },
    onLeave(ret) {
      if (!this.info) return;
      const valid = !ret.isNull() && !ret.equals(ptr('0xffffffffffffffff'));
      event('file_open', Object.assign(this.info, {valid, handle:String(ret), win32_error:valid ? null : this.lastError}));
    }
  });
}
if (!installed.length) throw new Error('CreateFileW missing');
for (const [name, rva] of Object.entries({process_command_line:0x1dca30, load_default_database:0x1db990, load_database:0x1dbc80})) {
  hook(rva, {
    onEnter() { event(name + '_enter', {globals:globals()}); },
    onLeave(ret) { event(name + '_leave', {return_low_byte:ret.toUInt32() & 255, globals:globals()}); }
  });
}
// This builds strings, not just errors. Preserve text and caller instead of assuming every hit is an error.
hook(0x5f0670, {onEnter(args) {
  if (args[1].isNull()) return;
  const length = args[2].toInt32();
  try {
    const text = length < 0 ? args[1].readCString() : args[1].readCString(Math.min(length, 4096));
    if (text && (length !== 0) && (!seq.strings || seq.strings < 1000 || /error|fail|invalid|corrupt|loading|loaded/i.test(text))) {
      seq.strings = (seq.strings || 0) + 1;
      event('log_string', {text:text.slice(0,4096), caller:String(this.returnAddress.sub(m.base))});
    }
  } catch (e) { if (!seq.string_error) { seq.string_error = 1; event('string_read_error', {error:String(e)}); } }
}});
// The verified direct call at 0x1406e5346 returns to 0x1406e534b.
hook(0x6fcab0, {
  onEnter(args) {
    if (!this.returnAddress.equals(va(0x6e534b))) return;
    this.table = args[0].toUInt32(); this.flag = args[1].toUInt32() & 255;
  },
  onLeave(ret) {
    if (this.table === undefined) return;
    const key = this.table + ':' + this.flag + ':' + ret.isNull();
    if (!seq[key]) {
      seq[key] = true;
      event('factory_return_sample', {table:this.table, flag:this.flag, object:String(ret), globals:globals()});
    }
  }
});
// Instruction hook: this is not a function entry. Read the verified registers/stack, not Frida args.
hook(0x6e5374, function () {
  const c = this.context, table = c.rsp.add(0x20).readU32(), ordinal = c.rsp.add(0x28).readU32();
  if (ordinal === 0 || (!rows[table] && ordinal < 8)) {
    rows[table] = true;
    event('slot17_table_start', {table, ordinal, object:String(c.rcx), reader:String(c.r10.add(0x88).readPointer()), globals:globals()});
  }
  if (ordinal < 5 && classes[table] && c.rcx.readPointer().equals(va(classes[table][1]))) {
    candidates[this.threadId] = {table, ordinal, object: c.rcx};
  }
});
for (const [className, vtable, reader, property] of Object.values(classes)) {
  hook(reader, {
    onEnter(args) {
      const info = candidates[this.threadId];
      if (info && this.returnAddress.equals(va(0x6e537b)) && args[0].equals(info.object)) {
        delete candidates[this.threadId];
        this.row = info;
      }
    },
    onLeave(ret) {
      if (!this.row) return;
      const {object, table, ordinal} = this.row;
      const ok = (ret.toUInt32() & 255) !== 0;
      event('slot17_sample_return', {className, table, ordinal, object:String(object), ok});
      if (!ok) return;
      sampled[String(object)] = {className, ordinal};
      if (table === 3 && ordinal === 0) {
        try {
          // CLUB reader 0x1408c9f00 passes this+0xc0 to 0x140001a00;
          // the retained string handle points to length:u32 followed by UTF-8.
          const str = object.add(0xc0).readPointer();
          const length = str.isNull() ? 0 : str.readU32();
          const value = length > 0 && length <= 1024 ? str.add(4).readUtf8String(length) : null;
          event('club_name_readback', {table, ordinal, object:String(object), value, length, object_offset:0xc0});
        } catch (e) { event('readback_error', {table, ordinal, error:String(e)}); }
      }
    }
  });
  // Slot 2 expects a polymorphic value parameter. Observe real calls; never synthesize that ABI.
  hook(property, {
    onEnter(args) {
      const sample = sampled[String(args[0])];
      if (!sample || sample.className !== className || !args[0].readPointer().equals(va(vtable))) return;
      const code = args[1].toUInt32();
      const key = className + ':' + args[0] + ':' + code;
      if (seq[key]) return;
      seq[key] = true;
      this.sample = {className, ordinal:sample.ordinal, object:String(args[0]),
                     code:code.toString(16), fourcc:String.fromCharCode(code>>>24,(code>>>16)&255,(code>>>8)&255,code&255)};
    },
    onLeave(ret) {
      if (this.sample) event('slot2_sample', Object.assign(this.sample, {return_low_byte:ret.toUInt32() & 255}));
    }
  });
}
Interceptor.flush();
event('hooks_ready', {module:m.path, base:String(m.base), aslr_delta:String(m.base.sub('0x140000000')),
                     create_file_exports:installed.map(String)});
'''


def _run_info(profile, argv, timeout, redirects, capture, resume_first):
    import frida
    import win32api as api
    import win32con as con
    import win32event as event
    import win32job as job_api
    import win32process as proc
    import win32security as sec

    process = thread = job = session = script = token = limited = None
    stage = 'prepare_write_restricted_token'
    owned_by_job = False
    cwd = str(cfg.EDITOR_EXE.parent)
    try:
        # Only this disposable profile grants the random restricting SID write access.
        # WRITE_RESTRICTED applies the additional SID check to writes, not asset reads.
        sid = sec.ConvertStringSidToSid('S-1-5-21-' + '-'.join(
            str(secrets.randbelow(2**31 - 1) + 1) for _ in range(4)))
        acl = sec.GetNamedSecurityInfo(str(profile), sec.SE_FILE_OBJECT, sec.DACL_SECURITY_INFORMATION).GetSecurityDescriptorDacl()
        acl.AddAccessAllowedAceEx(2, 3, 0x1f01ff, sid)
        sec.SetNamedSecurityInfo(str(profile), sec.SE_FILE_OBJECT, sec.DACL_SECURITY_INFORMATION, None, None, acl, None)
        token = sec.OpenProcessToken(api.GetCurrentProcess(), con.TOKEN_ALL_ACCESS)
        limited = sec.CreateRestrictedToken(token, 0x9, [], [], [(sid, 0)])  # DISABLE_MAX_PRIVILEGE | WRITE_RESTRICTED
        if not sec.IsTokenRestricted(limited):
            raise RuntimeError('refusing unrestricted editor launch')
        capture['isolation'] = {'write_restricted_token': True, 'workspace': str(profile),
                                'inherited_handles': False, 'job_active_process_limit': 1}
        env = dict(os.environ)
        home = str(profile)
        for key in ('APPDATA', 'LOCALAPPDATA', 'TEMP', 'TMP', 'USERPROFILE', 'HOME', 'PUBLIC'):
            env[key] = home
        env['HOMEDRIVE'], env['HOMEPATH'] = profile.drive, str(profile.relative_to(profile.anchor))
        stage = 'create_job'
        job = job_api.CreateJobObject(None, '')
        info = job_api.QueryInformationJobObject(job, job_api.JobObjectExtendedLimitInformation)
        info['BasicLimitInformation']['LimitFlags'] = 0x2000 | 0x8  # kill-on-close, active process limit
        info['BasicLimitInformation']['ActiveProcessLimit'] = 1
        job_api.SetInformationJobObject(job, job_api.JobObjectExtendedLimitInformation, info)
        stage = 'create_suspended_process'
        capture['spawn_attempted'] = True
        process, thread, pid, _ = proc.CreateProcessAsUser(
            limited, str(cfg.EDITOR_EXE), subprocess.list2cmdline([str(cfg.EDITOR_EXE), *argv]),
            None, None, False, con.CREATE_SUSPENDED | con.CREATE_UNICODE_ENVIRONMENT, env, cwd, proc.STARTUPINFO())
        capture['pid'] = pid
        stage = 'assign_job'
        job_api.AssignProcessToJobObject(job, process)
        owned_by_job = True
        if resume_first:
            stage = 'resume_before_attach'
            proc.ResumeThread(thread)
            capture['resumed'] = True
        stage = 'frida_attach'
        capture['attach_attempted'] = True
        session = frida.attach(pid)
        capture['attached'] = True
        stage = 'load_hooks'
        script = session.create_script(JS.replace('OPTIONS', json.dumps(dict(redirects=redirects, cwd=cwd))))

        ready = threading.Event()

        def message(msg, _data):
            item = msg['payload'] if msg['type'] == 'send' else {'kind': 'frida_error', 'message': msg}
            item['seconds'] = round(time.monotonic() - start, 3)
            capture['events'].append(item)
            if item['kind'] == 'hooks_ready':
                ready.set()

        start = time.monotonic()
        script.on('message', message)
        script.load()
        if not ready.wait(2):
            raise RuntimeError('Frida did not confirm all hooks installed')
        if not resume_first:
            stage = 'resume'
            proc.ResumeThread(thread)
            capture['resumed'] = True
        stage = 'observe'
        wait = event.WaitForSingleObject(process, int(timeout * 1000))
        capture['observation_end'] = 'process_exit' if wait == 0 else 'timeout'
        if wait == 0:
            rc = proc.GetExitCodeProcess(process) & 0xffffffff
            capture.update(exit_code=rc, exit_code_hex=f'0x{rc:08x}')
        else:
            import win32gui
            windows = []

            def window(hwnd, _):
                if proc.GetWindowThreadProcessId(hwnd)[1] == pid and win32gui.IsWindowVisible(hwnd):
                    windows.append({'title': win32gui.GetWindowText(hwnd), 'class': win32gui.GetClassName(hwnd)})
                return True

            win32gui.EnumWindows(window, None)
            capture['visible_windows'] = windows
    except Exception as exc:
        capture.update(failed_stage=stage, exception_type=type(exc).__name__, error=str(exc),
                       win32_error=getattr(exc, 'winerror', None))
    finally:
        # Kill before detaching to keep the target inside the hook lifetime.
        try:
            if process is not None:
                capture['terminated_by_harness'] = bool(event.WaitForSingleObject(process, 0))
                if not capture['terminated_by_harness']:
                    rc = proc.GetExitCodeProcess(process) & 0xffffffff
                    capture.update(exit_code=rc, exit_code_hex=f'0x{rc:08x}')
                if capture['terminated_by_harness']:
                    if owned_by_job:
                        job.Close()
                        job = None
                    else:
                        api.TerminateProcess(process, 1)
                capture['process_cleaned_up'] = event.WaitForSingleObject(process, 5000) == 0
        finally:
            for handle in (job, thread, process, limited, token):
                if handle is not None:
                    handle.Close()
            if session is not None:
                try:
                    session.detach()
                except frida.InvalidOperationError:
                    pass


def run_live(task, argv, timeout, redirects=(), *, resume_first=False):
    from w3_02_frida_probe import save

    # The save guard rejects redirected task/workspace directories before writes.
    profile = task / 'runtime' / secrets.token_hex(8)
    save(profile / 'workspace.txt', b'Disposable W3-02 process workspace\n')
    capture = dict(L4=0, status='INCOMPLETE', argv=list(argv), timeout_seconds=timeout, pid=None,
                   spawn_attempted=False, attach_attempted=False, attached=False, resumed=False,
                   exit_code=None, win32_error=None, events=[])
    capture['resume_before_attach'] = resume_first
    _run_info(profile, argv, timeout, redirects, capture, resume_first)
    events = capture['events']
    ready = next((x for x in events if x['kind'] == 'hooks_ready'), {})
    capture['aslr_delta'] = ready.get('aslr_delta')
    capture['last_hook'] = next((x for x in reversed(events) if x['kind'] != 'frida_error'), None)
    capture['dat_paths'] = list(dict.fromkeys(x['path'] for x in events if x['kind'] == 'file_open'))
    capture['status'] = 'OBSERVED' if any(x['kind'] == 'slot17_table_start' for x in events) else 'BLOCKED'
    return capture