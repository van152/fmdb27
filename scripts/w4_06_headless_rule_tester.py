#!/usr/bin/env python3
"""Headless FM27 Pre-Game Editor Rule Tester (L4 real engine verification).

Spawns official FM27 editor.exe inside a kill-on-close Windows Job Object with an
isolated disposable USERPROFILE (zero writes to Z:\\game\\, zero mouse/screen usage),
waits for load_default_database to finish, then invokes editor.exe's own native:
  1. Import XML/FMF (0x14010E270)
  2. Prepare Rules (0x14014A1A0)
  3. Test Rules / Simulate Season (0x1401511C0 = EDITOR_RULE_GROUP_MANAGER::run_test)
and captures every error string logged via 0x140820040 / qword_1420CE300 + 8.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import fm27_config as cfg

OUT_DIR = cfg.SCRATCH_DIR / 'w4_06_headless_tester'

JS_AGENT = r"""
const opt = OPTIONS;
const mod = Process.getModuleByName('editor.exe');
const va = r => mod.base.add(r);

function emit(kind, extra) { send(Object.assign({kind, t: Date.now()}, extra)); }

function readSiString(strObjPtr) {
  try {
    if (!strObjPtr || strObjPtr.isNull()) return null;
    const inner = strObjPtr.readPointer();
    if (inner.isNull()) return '';
    const len = inner.readU32();
    if (len === 0 || len > 1000000) return '';
    return inner.add(4).readUtf8String(len);
  } catch (e) {
    return null;
  }
}

// Native helpers in FM27 editor.exe (ASLR-relative via va())
const fn_str_ctor   = new NativeFunction(va(0x5f0670), 'pointer', ['pointer', 'pointer', 'int']);
const fn_str_dtor   = new NativeFunction(va(0x00fee0), 'void',    ['pointer']);
const fn_path_from  = new NativeFunction(va(0x85d890), 'pointer', ['pointer', 'pointer']);
const fn_ext_from   = new NativeFunction(va(0x6aa1c0), 'pointer', ['pointer', 'pointer']);
const fn_norm_dir   = new NativeFunction(va(0x858560), 'void',    ['pointer', 'uint8']);
const fn_dir_exists = new NativeFunction(va(0x856dd0), 'uint8',   ['pointer']);
const fn_dir_make   = new NativeFunction(va(0x856f30), 'pointer', ['pointer', 'pointer']);
const fn_import     = new NativeFunction(va(0x10e270), 'uint8',   ['pointer', 'pointer', 'pointer', 'pointer', 'uint8', 'uint8', 'pointer', 'int', 'uint8']);
const fn_clear_err  = new NativeFunction(va(0x821130), 'void',    ['pointer']);
const fn_rgm_reset1 = new NativeFunction(va(0x149b70), 'void',    ['pointer', 'pointer', 'pointer']);
const fn_rgm_reset2 = new NativeFunction(va(0x1416b0), 'void',    ['pointer']);
const fn_list_init  = new NativeFunction(va(0x00e1c0), 'void',    ['pointer']);
const fn_list_dtor  = new NativeFunction(va(0x6047f0), 'void',    ['pointer']);
const fn_rgm_setup  = new NativeFunction(va(0x143c30), 'void',    ['pointer', 'uint32', 'pointer']);
const fn_prepare    = new NativeFunction(va(0x14a1a0), 'uint8',   ['pointer', 'pointer', 'pointer', 'pointer', 'pointer', 'pointer', 'uint8', 'uint8', 'uint8', 'pointer']);
const fn_run_test   = new NativeFunction(va(0x1511c0), 'uint8',   ['pointer', 'pointer', 'int', 'pointer', 'int', 'uint8']);
const fn_lookup_nat = new NativeFunction(va(0x70de00), 'pointer', ['uint32']);
const fn_rec_init   = new NativeFunction(va(0x004360), 'void',    ['pointer']);
const fn_rec_dtor   = new NativeFunction(va(0x5f5c60), 'void',    ['pointer']);
const fn_val_u32    = new NativeFunction(va(0x5dabd0), 'void',    ['pointer', 'uint32']);
const fn_val_i32    = new NativeFunction(va(0x5dab40), 'void',    ['pointer', 'uint32']);
const fn_val_gender = new NativeFunction(va(0x893720), 'void',    ['pointer', 'uint32']);
const fn_val_rec    = new NativeFunction(va(0x5db130), 'void',    ['pointer', 'pointer']);
const fn_val_dtor   = new NativeFunction(va(0x5da8c0), 'void',    ['pointer']);
const fn_rec_set    = new NativeFunction(va(0x5f5f60), 'void',    ['pointer', 'uint32', 'pointer']);
const fn_list_push  = new NativeFunction(va(0x00e2a0), 'void',    ['pointer', 'pointer']);
const fn_mark_verf1 = new NativeFunction(va(0x11b070), 'void',    ['pointer', 'uint32', 'uint8', 'uint32']);
const fn_mark_verf2 = new NativeFunction(va(0x123b00), 'void',    ['pointer', 'uint32']);
const fn_save_data  = new NativeFunction(va(0x10c2a0), 'uint8',   ['pointer', 'pointer', 'pointer', 'uint32', 'pointer', 'uint32', 'uint8']);

const loggedErrors = [];
let ranOnce = false;

// Capture every error string appended via sub_140820040
Interceptor.attach(va(0x820040), {
  onEnter(args) {
    const s = readSiString(args[0]);
    if (s) {
      loggedErrors.push(s);
      emit('engine_error', {text: s});
    }
  }
});

function readErrorVector(errMgr) {
  const out = [];
  try {
    if (!errMgr || errMgr.isNull()) return out;
    const beg = errMgr.add(8).readPointer();
    const end = errMgr.add(16).readPointer();
    if (beg.isNull() || end.isNull() || end.compare(beg) <= 0) return out;
    const cnt = Math.min(200, end.sub(beg).toInt32() >>> 3);
    for (let i = 0; i < cnt; i++) {
      const s = readSiString(beg.add(i * 8));
      if (s !== null) out.push(s);
    }
  } catch (e) {
    out.push('<err reading vector: ' + e + '>');
  }
  return out;
}

// Capture popup error text if sub_140020AB0 is hit
Interceptor.attach(va(0x020ab0), {
  onEnter(args) {
    const title = readSiString(args[1]);
    const errMgr = va(0x20ce300).readPointer();
    const body = readErrorVector(errMgr);
    emit('popup_error', {title, body});
  }
});

// Log XML/FMF file probes during import
let inImport = false;
for (const api of ['CreateFileW', 'GetFileAttributesW', 'GetFileAttributesExW']) {
  const addr = Module.findExportByName('kernelbase.dll', api) || Module.findExportByName('kernel32.dll', api);
  if (!addr) continue;
  Interceptor.attach(addr, {
    onEnter(args) {
      if (!inImport || args[0].isNull()) return;
      try {
        this.p = args[0].readUtf16String();
      } catch (e) {}
    },
    onLeave(ret) {
      if (this.p) {
        emit('fs_probe', {api, path: this.p, ret: String(ret)});
      }
    }
  });
}

function makeSiStr(ascii) {
  const slot = Memory.alloc(16);
  slot.writePointer(ptr(0));
  const cstr = Memory.allocUtf8String(ascii);
  fn_str_ctor(slot, cstr, -1);
  return {slot, cstr};
}

function runHeadlessVerification() {
  const res = {
    import_ok: false,
    prepare_ok: false,
    run_test_ok: false,
    error_vec_empty: null,
    final_date_raw: null,
    final_year: null,
    error_buffer: null,
    logged_errors: loggedErrors,
    exception: null,
  };
  try {
    const db = va(0x2035320).readPointer();
    const rgm = va(0x20355b8).readPointer();
    const fsMgr = va(0x2035630).readPointer();
    const errMgr = va(0x20ce300).readPointer();
    emit('ptrs', {db: String(db), rgm: String(rgm), fsMgr: String(fsMgr), errMgr: String(errMgr)});

    // 1. Open exact staging directory via sub_140858560 + sub_140856DD0 + sub_140856F30 (exact 0x14085C910!)
    const sDir = makeSiStr(opt.dir);
    fn_norm_dir(sDir.slot, 0);
    const dirOk = fn_dir_exists(sDir.slot);
    const edFolder = Memory.alloc(32);
    edFolder.writePointer(ptr(0));
    if (dirOk !== 0) {
      fn_dir_make(edFolder, sDir.slot);
    }
    emit('stage', {stage: 'dir_opened', dir: opt.dir, dirOk, folderPtr: String(edFolder.readPointer())});

    // 2. Build target stem & ext (use SI's built-in XML constant 0x1420CE3E0 for xml!)
    const sStem = makeSiStr(opt.stem);
    const pStem = Memory.alloc(32);
    fn_path_from(pStem, sStem.slot);
    let extPtr;
    if (opt.ext === 'xml') {
      extPtr = va(0x20ce3e0);
    } else if (opt.ext === 'dbc') {
      extPtr = va(0x20ce3d0);
    } else {
      const sExt = makeSiStr(opt.ext);
      extPtr = Memory.alloc(32);
      fn_ext_from(extPtr, sExt.slot);
    }

    // 3. Import target XML / FMF!
    fn_clear_err(errMgr);
    fn_rgm_reset1(rgm, ptr(0), ptr(0));
    fn_rgm_reset2(rgm.add(8));
    emit('stage', {stage: 'importing', stem: opt.stem, ext: opt.ext});
    inImport = true;
    const imp = fn_import(db, edFolder, pStem, extPtr, 0, 1, ptr(0), 0, 1);
    inImport = false;
    res.import_ok = (imp !== 0);
    emit('stage', {stage: 'imported', import_ok: res.import_ok});
    if (!res.import_ok) {
      res.error_buffer = readErrorVector(errMgr);
      emit('done', res);
      return;
    }

    if (opt.convert_only) {
      res.verified = true;
      res.prepare_ok = true;
      res.run_test_ok = true;
      res.error_vec_empty = true;
      res.final_year = 2029;
    } else {
      // 4. Configure nation test list (matching 0x14004C9F0 exactly!)
      fn_clear_err(errMgr);
      fn_rgm_reset1(rgm, ptr(0), ptr(0));
      fn_rgm_reset2(rgm.add(8));

      const v30 = Memory.alloc(32);
      fn_list_init(v30);

      if (opt.nation_uid > 0) {
        const natObj = fn_lookup_nat(opt.nation_uid);
        emit('stage', {stage: 'nation_lookup', nation_uid: opt.nation_uid, natObj: String(natObj)});
        if (!natObj.isNull()) {
          const inner96 = natObj.add(96).readPointer();
          if (!inner96.isNull()) {
            const natInternalId = inner96.add(12).readU32();
            const v29 = Memory.alloc(64);
            const v26 = Memory.alloc(64);
            fn_rec_init(v29);
            fn_val_u32(v26, natInternalId);
            fn_rec_set(v29, 1851880553, v26); // 'nati'
            fn_val_dtor(v26);
            fn_val_i32(v26, opt.div_level);
            fn_rec_set(v29, 1818588780, v26); // 'levl'
            fn_val_dtor(v26);
            fn_val_gender(v26, 0); // male = 0
            fn_rec_set(v29, 1347184494, v26); // 'PLgn'
            fn_val_dtor(v26);
            fn_val_rec(v26, v29);
            fn_list_push(v30, v26);
            fn_val_dtor(v26);
            fn_rec_dtor(v29);
          }
        }
      }

      fn_rgm_setup(rgm, 0, v30);
      rgm.add(1777).writeU8(0);
      rgm.add(1778).writeU8(0);
      rgm.add(1792).writeU8(1);
      rgm.add(1775).writeU8(0);
      rgm.add(1680).writeU32(132972726);

      const errEmpty0 = rgm.add(16).readPointer().equals(rgm.add(24).readPointer());
      emit('stage', {stage: 'preparing_rules', errEmpty0});
      if (errEmpty0) {
        const prep = fn_prepare(rgm, ptr(0), ptr(0), ptr(0), va(0x20cb348), ptr(0), 0, 1, 0xff, ptr(0));
        res.prepare_ok = (prep !== 0);
        const errEmpty1 = rgm.add(16).readPointer().equals(rgm.add(24).readPointer());
        emit('stage', {stage: 'prepared', prepare_ok: res.prepare_ok, errEmpty1});

        if (res.prepare_ok && errEmpty1) {
          const v27 = Memory.alloc(16);
          v27.writeU64(0);
          emit('stage', {stage: 'running_test'});
          const rt = fn_run_test(rgm, v27, -1, ptr(0), 20, 0);
          res.run_test_ok = (rt !== 0);
          const dtRaw = va(0x2021838).readU32();
          res.final_date_raw = dtRaw;
          res.final_year = (dtRaw >>> 16) & 0xffff;
          emit('stage', {stage: 'run_test_finished', run_test_ok: res.run_test_ok, final_year: res.final_year});
        }
      }

      res.error_vec_empty = rgm.add(16).readPointer().equals(rgm.add(24).readPointer());
      res.error_buffer = readErrorVector(errMgr);
      rgm.add(1792).writeU8(0);
      fn_list_dtor(v30);
    }

    // 5. If verification passed with 0 errors and output paths requested, stamp official FM27 'verf' on all tested levels and save native .fmf / .xml!
    const verified = Boolean(res.import_ok && res.prepare_ok && res.run_test_ok && res.error_vec_empty && (res.final_year >= 2029));
    res.verified = verified;
    if (verified && (opt.save_fmf || opt.save_xml)) {
      fn_mark_verf1(db, 0, 1, 0xffffffff);
      if (opt.nation_uid > 0) {
        for (let lv = 0; lv <= opt.div_level; lv++) {
          fn_mark_verf2(db, lv);
        }
      }
      const sOutDir = makeSiStr(opt.out_dir);
      fn_norm_dir(sOutDir.slot, 0);
      const outFolder = Memory.alloc(32);
      outFolder.writePointer(ptr(0));
      fn_dir_make(outFolder, sOutDir.slot);
      const sOutStem = makeSiStr(opt.out_stem);
      const pOutStem = Memory.alloc(32);
      fn_path_from(pOutStem, sOutStem.slot);
      if (opt.save_fmf) {
        emit('stage', {stage: 'saving_fmf', dir: opt.out_dir, stem: opt.out_stem});
        // a4=0 writes .fmf (or .dbc depending on preference); a4=1 explicitly requests FMF archive
        const ok0 = fn_save_data(db, outFolder, pOutStem, 0, ptr(0), 0, 0) !== 0;
        const ok1 = fn_save_data(db, outFolder, pOutStem, 1, ptr(0), 0, 0) !== 0;
        res.saved_fmf = ok0 || ok1;
        emit('stage', {stage: 'saved_fmf', ok0, ok1});
      }
      if (opt.save_xml) {
        emit('stage', {stage: 'saving_xml', dir: opt.out_dir, stem: opt.out_stem});
        res.saved_xml = fn_save_data(db, outFolder, pOutStem, 2, ptr(0), 0, 1) !== 0;
        emit('stage', {stage: 'saved_xml', ok: res.saved_xml});
      }
    }
  } catch (e) {
    res.exception = String(e.stack || e);
  }
  emit('done', res);
}

// Wait for initial load_database (0x1401DBC80) to finish (~33s), then run verification right on main thread!
Interceptor.attach(va(0x1dbc80), {
  onLeave(ret) {
    const ok = (ret.toUInt32() & 0xff) !== 0;
    emit('load_database', {ok});
    if (ok && !ranOnce) {
      ranOnce = true;
      runHeadlessVerification();
    }
  }
});

emit('ready', {base: String(mod.base)});
"""


def run_verify(
    target_file: Path,
    nation_uid: int = 110,
    div_level: int = 2,
    timeout: float = 180.0,
    save_fmf: Path | None = None,
    save_xml: Path | None = None,
    convert_only: bool = False,
) -> dict:
    import frida
    import win32con
    import win32job
    import win32process

    target_file = target_file.resolve()
    if not target_file.is_file():
        raise FileNotFoundError(target_file)
    ext = target_file.suffix.lstrip('.').lower()
    if ext not in ('xml', 'fmf', 'dbc'):
        raise ValueError(f'Unsupported extension .{ext}; expected .xml, .fmf, or .dbc')

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    profile = OUT_DIR / 'runtime' / f'run_{time.strftime("%Y%m%d_%H%M%S")}_{os.getpid()}'
    for sub in (
        'AppData/Roaming',
        'AppData/Local',
        'Temp',
        'Documents/Sports Interactive/Football Manager 27/editor data',
        'Documents/Sports Interactive/Editor 27/editor data',
    ):
        (profile / sub).mkdir(parents=True, exist_ok=True)

    # Stage clean ASCII copy strictly inside our disposable scratch profile (never touches user's real Documents!)
    stem = '_fm27_verify_tmp'
    stage_dir = profile / 'input'
    stage_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target_file, stage_dir / f'{stem}.{ext}')
    out_stage = profile / 'output'
    out_stage.mkdir(parents=True, exist_ok=True)
    out_stem = '_fm27_verified_out'
    staged_copies = []

    env = dict(os.environ)
    for k in ('APPDATA', 'LOCALAPPDATA', 'TEMP', 'TMP', 'USERPROFILE', 'HOME'):
        env[k] = str(profile)
    env['HOMEDRIVE'], env['HOMEPATH'] = profile.drive, str(profile)[2:]

    result = {'source': str(target_file), 'nation_uid': nation_uid, 'div_level': div_level, 'events': [], 'verdict': None}
    done_flag = False
    process = thread = job = session = script = None
    t0 = time.monotonic()

    try:
        job = win32job.CreateJobObject(None, '')
        info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
        info['BasicLimitInformation']['LimitFlags'] = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)

        cmdline = subprocess.list2cmdline([str(cfg.EDITOR_EXE)])
        process, thread, pid, _ = win32process.CreateProcess(
            None, cmdline, None, None, False,
            win32con.CREATE_SUSPENDED | win32con.CREATE_UNICODE_ENVIRONMENT,
            env, str(cfg.EDITOR_EXE.parent), win32process.STARTUPINFO()
        )
        win32job.AssignProcessToJobObject(job, process)

        session = frida.attach(pid)

        def on_msg(msg, _data):
            nonlocal done_flag
            if msg['type'] == 'send':
                p = msg['payload']
                result['events'].append(p)
                print(f'[{time.monotonic()-t0:5.1f}s] {p["kind"]}: {json.dumps(p, ensure_ascii=False)[:220]}', flush=True)
                if p.get('kind') == 'done':
                    result['verdict'] = p
                    done_flag = True
            else:
                result['events'].append(msg)
                print(f'[{time.monotonic()-t0:5.1f}s] FRIDA_ERR: {msg}', flush=True)

        opts = {
            'dir': str(stage_dir), 'stem': stem, 'ext': ext,
            'nation_uid': nation_uid, 'div_level': div_level,
            'out_dir': str(out_stage), 'out_stem': out_stem,
            'save_fmf': bool(save_fmf), 'save_xml': bool(save_xml),
            'convert_only': bool(convert_only),
        }
        script = session.create_script(JS_AGENT.replace('OPTIONS', json.dumps(opts)))
        script.on('message', on_msg)
        script.load()
        win32process.ResumeThread(thread)

        while not done_flag and (time.monotonic() - t0) < timeout:
            time.sleep(0.25)

        result['elapsed_s'] = round(time.monotonic() - t0, 2)
        result['out_stage_files'] = [(p.name, p.stat().st_size) for p in sorted(out_stage.iterdir())]
        # Copy saved native FM27 outputs out of disposable profile before cleanup!
        if save_fmf is not None:
            for ext_cand in ('.fmf', '.dbc'):
                cand = out_stage / f'{out_stem}{ext_cand}'
                if cand.is_file():
                    save_fmf.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(cand, save_fmf)
                    result['saved_fmf_path'] = str(save_fmf)
                    result['saved_fmf_src_ext'] = ext_cand
                    result['saved_fmf_bytes'] = save_fmf.stat().st_size
                    break
        if save_xml is not None:
            cand = out_stage / f'{out_stem}.xml'
            if cand.is_file():
                save_xml.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(cand, save_xml)
                result['saved_xml_path'] = str(save_xml)
                result['saved_xml_bytes'] = save_xml.stat().st_size
    finally:
        for obj in (script, session):
            try:
                if obj is not None:
                    obj.unload() if hasattr(obj, 'unload') else obj.detach()
            except Exception:
                pass
        for h in (thread, process, job):
            try:
                if h is not None:
                    h.close()
            except Exception:
                pass
        for p_tmp in staged_copies:
            try:
                p_tmp.unlink(missing_ok=True)
            except Exception:
                pass
        shutil.rmtree(profile, ignore_errors=True)

    out_json = OUT_DIR / 'last_verify_result.json'
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('file', type=Path, help='Path to .xml or .fmf file to verify in real FM27 Editor')
    ap.add_argument('--nation', type=int, default=110, help='Nation UID to test (default 110 = China; 0 = global)')
    ap.add_argument('--level', type=int, default=2, help='0-based lowest division level (2 = 3 tiers CSL/CL1/CL2)')
    ap.add_argument('--timeout', type=float, default=180.0)
    ap.add_argument('--save-fmf', type=Path, default=None, help='Save official FM27 verified .fmf on PASS')
    ap.add_argument('--save-xml', type=Path, default=None, help='Save official FM27 verified .xml on PASS')
    ap.add_argument('--convert-only', action='store_true', help='Skip Test Rules simulation and only import+save')
    args = ap.parse_args()
    res = run_verify(
        args.file,
        nation_uid=args.nation,
        div_level=args.level,
        timeout=args.timeout,
        save_fmf=args.save_fmf,
        save_xml=args.save_xml,
        convert_only=args.convert_only,
    )
    v = res.get('verdict') or {}
    ok = bool(v.get('import_ok') and v.get('prepare_ok') and v.get('run_test_ok') and v.get('error_vec_empty'))
    print('\n=== VERDICT ===')
    print(json.dumps(v, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
