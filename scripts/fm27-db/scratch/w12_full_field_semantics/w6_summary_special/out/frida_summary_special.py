#!/usr/bin/env python3
"""Isolated single-process Frida probe for FM27 summary.dat/server_db.dat reads.

All writable paths, including Windows profile folders and capture output, are under
this task's out/ directory. editor.exe itself is launched suspended by Frida, assigned
to a kill-on-close Job Object, instrumented, and only then resumed.
"""
from __future__ import annotations
import ctypes
import hashlib
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
import fm27_config as cfg

OUT = Path(__file__).resolve().parent
PROFILE = OUT / "runtime_profile"
CAPTURE = OUT / "frida_readfile_stacks.json"

JS = r'''const seen = new Set();
const paths = new Map();
const out = {events: [], errors: [], cap: 400};
function emit(o) { if (out.events.length < out.cap) { out.events.push(o); send(o); } }
function norm(s) { return s.replace(/^\\\\\?\\/, '').replace(/\//g,'\\').toLowerCase(); }
function relevant(s) { return /\.dat$/i.test(s); }
const hooked = new Set();
for (const dll of ['kernelbase.dll','kernel32.dll']) {
  const p=Module.findExportByName(dll,'CreateFileW');
  if (p && !hooked.has(String(p))) {
    hooked.add(String(p));
    Interceptor.attach(p,{onEnter(args){try{this.p=args[0].readUtf16String(); this.hit=relevant(this.p);}catch(e){}},onLeave(ret){
      if(!this.hit)return; const h=String(ret); const ok=!ret.isNull()&&ret.toUInt32()!=0xffffffff;
      if(ok){paths.set(h,this.p); emit({kind:'CreateFileW',path:this.p,handle:h,returnAddress:String(this.returnAddress)});}
    }});
  }
}
const readSeen = new Set();
for (const dll of ['kernelbase.dll','kernel32.dll']) {
  const p=Module.findExportByName(dll,'ReadFile');
  if (p && !readSeen.has(String(p))) {
    readSeen.add(String(p));
    Interceptor.attach(p,{onEnter(args){
      const h=String(args[0]); const path=paths.get(h); if(!path)return;
      const leaf=path.toLowerCase().split('\\').pop();
      if(leaf!=='summary.dat'&&leaf!=='server_db.dat')return;
      const key=h+':'+String(this.returnAddress); if(seen.has(key))return; seen.add(key);
      const frames={};
      for(const mode of ['accurate','fuzzy']){
        try { const bt=Thread.backtrace(this.context, mode==='accurate'?Backtracer.ACCURATE:Backtracer.FUZZY);
          frames[mode]=bt.map(a=>{const m=Process.findModuleByAddress(a);return {address:String(a),module:m?m.name:null,module_path:m?m.path:null,module_base:m?String(m.base):null,module_offset:m?'0x'+a.sub(m.base).toString(16):null,symbol:DebugSymbol.fromAddress(a).toString()};});
        } catch(e) { frames[mode]={error:String(e)}; }
      }
      emit({kind:'ReadFile',path,handle:h,requested_bytes:args[2].toUInt32(),returnAddress:String(this.returnAddress),stacks:frames});
    }});
  }
}
send({kind:'hooks_ready',pid:Process.id,base:String(Process.getModuleByName('editor.exe').base),hooks:Array.from(hooked),read_hooks:Array.from(readSeen),modules:Process.enumerateModules().filter(m=>/kernel(base|32)\.dll/i.test(m.name)).map(m=>({name:m.name,path:m.path}))});
rpc.exports.snapshot=()=>({event_count:out.events.length,known_handles:paths.size,deduped_read_sites:seen.size});'''

class BASIC_LIMIT(ctypes.Structure):
    _fields_ = [('PerProcessUserTimeLimit', ctypes.c_longlong), ('PerJobUserTimeLimit', ctypes.c_longlong),
      ('LimitFlags', wintypes.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t), ('MaximumWorkingSetSize', ctypes.c_size_t),
      ('ActiveProcessLimit', wintypes.DWORD), ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD),
      ('SchedulingClass', wintypes.DWORD)]
class IO_COUNTERS(ctypes.Structure):
    _fields_ = [('ReadOperationCount',ctypes.c_ulonglong),('WriteOperationCount',ctypes.c_ulonglong),('OtherOperationCount',ctypes.c_ulonglong),
      ('ReadTransferCount',ctypes.c_ulonglong),('WriteTransferCount',ctypes.c_ulonglong),('OtherTransferCount',ctypes.c_ulonglong)]
class EXT_LIMIT(ctypes.Structure):
    _fields_=[('BasicLimitInformation',BASIC_LIMIT),('IoInfo',IO_COUNTERS),('ProcessMemoryLimit',ctypes.c_size_t),('JobMemoryLimit',ctypes.c_size_t),('PeakProcessMemoryUsed',ctypes.c_size_t),('PeakJobMemoryUsed',ctypes.c_size_t)]

def existing_editor_pids():
    # Inventory only; never attach to, signal, or otherwise operate on these PIDs.
    ps = "@(Get-CimInstance Win32_Process -Filter \"name='editor.exe'\" | Select-Object -ExpandProperty ProcessId) | ConvertTo-Json -Compress"
    raw = subprocess.check_output(['powershell.exe','-NoProfile','-Command',ps],text=True,errors='replace').strip()
    if not raw or raw == 'null': return []
    try:
        value=json.loads(raw)
        return [int(x) for x in (value if isinstance(value,list) else [value])]
    except Exception: return []

def main():
    if os.name != 'nt': raise RuntimeError('Windows required for Job Object and editor.exe instrumentation')
    import frida,win32con,win32event,win32process
    PROFILE.mkdir(parents=True,exist_ok=True)
    for name in ('APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE','HOME'):
        (PROFILE/name.lower()).mkdir(parents=True,exist_ok=True)
    env=dict(os.environ)
    for key in ('APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE','HOME'): env[key]=str(PROFILE/key.lower())
    env['HOMEDRIVE'],env['HOMEPATH']=str(PROFILE.drive),str(PROFILE)[2:]
    preexisting=existing_editor_pids()
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateJobObjectW.restype=wintypes.HANDLE
    k.CreateJobObjectW.argtypes=[ctypes.c_void_p,wintypes.LPCWSTR]
    job=k.CreateJobObjectW(None,'FM27_W6_'+str(os.getpid()))
    if not job: raise ctypes.WinError(ctypes.get_last_error())
    child=None; thread=None; session=None; script=None; pid=None; events=[]; started=time.time(); err=None
    try:
        lim=EXT_LIMIT(); lim.BasicLimitInformation.LimitFlags=0x2000
        if not k.SetInformationJobObject(job,9,ctypes.byref(lim),ctypes.sizeof(lim)): raise ctypes.WinError(ctypes.get_last_error())
        exe=str(cfg.EDITOR_EXE)
        cmdline=subprocess.list2cmdline([exe])
        child,thread,pid,_=win32process.CreateProcess(None,cmdline,None,None,False,
          win32con.CREATE_SUSPENDED|win32con.CREATE_UNICODE_ENVIRONMENT,env,str(cfg.EDITOR_DIR),win32process.STARTUPINFO())
        if pid in preexisting: raise RuntimeError('newly returned PID was present before launch; refusing to touch that PID')
        if not k.AssignProcessToJobObject(job,int(child)):
            raise ctypes.WinError(ctypes.get_last_error())
        session=frida.attach(pid)
        script=session.create_script(JS)
        def on_message(msg,data):
            if msg.get('type')=='send': events.append(msg['payload'])
            else: events.append({'kind':'frida_error','message':msg})
        script.on('message',on_message); script.load()
        deadline=time.time()+150
        while time.time()<deadline:
            if any(e.get('kind')=='hooks_ready' for e in events): break
            time.sleep(.1)
        if not any(e.get('kind')=='hooks_ready' for e in events): raise RuntimeError('Frida hooks_ready not observed')
        win32process.ResumeThread(thread)
        deadline=time.time()+25
        while time.time()<deadline:
            if any(e.get('kind')=='ReadFile' and e.get('path','').lower().endswith('\\summary.dat') for e in events):
                # Leave a short window for all initial native reads and backtraces.
                if time.time()>started+15: break
            time.sleep(.2)
            try:
                if win32event.WaitForSingleObject(child,0)!=win32event.WAIT_OBJECT_0: pass
                else: break
            except Exception: pass
        result={'status':'CAPTURED' if any(e.get('kind')=='ReadFile' for e in events) else 'NO_TARGET_READ_OBSERVED',
          'pid':pid,'preexisting_editor_pids_left_untouched':preexisting,'editor_exe':exe,'profile':str(PROFILE),'job_kill_on_close':True,
          'duration_seconds':round(time.time()-started,3),'events':events,'error':err,
          'readfile_events':sum(e.get('kind')=='ReadFile' for e in events),
          'sha256':hashlib.sha256(json.dumps(events,sort_keys=True).encode()).hexdigest()}
        CAPTURE.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({k:result[k] for k in ('status','pid','readfile_events','duration_seconds','profile')},ensure_ascii=False))
        return 0 if result['readfile_events'] else 1
    except Exception as e:
        err=f'{type(e).__name__}: {e}'
        result={'status':'FAILED','pid':pid,'preexisting_editor_pids_left_untouched':preexisting,'editor_exe':str(cfg.EDITOR_EXE),'profile':str(PROFILE),'job_kill_on_close':True,'events':events,'error':err}
        CAPTURE.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(err,file=sys.stderr); return 2
    finally:
        if session:
            try: session.detach()
            except Exception: pass
        # The process is ours (spawned by this script), and the job handle is a final backstop.
        if child is not None:
            try:
                if win32event.WaitForSingleObject(child,0)!=win32event.WAIT_OBJECT_0:
                    win32process.TerminateProcess(child,1)
            except Exception: pass
            for h in (thread,child):
                try:
                    if h is not None:h.Close()
                except Exception:pass
        k.CloseHandle(job)  # KILL_ON_JOB_CLOSE terminates every process we placed in this private job.

if __name__=='__main__': raise SystemExit(main())
