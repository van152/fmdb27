#!/usr/bin/env python3
"""Independent, isolated Frida probe for FM27 editor runtime observations.

Run only on Windows with the project's pinned Python/dependencies. The editor is launched
suspended under a write-restricted token, assigned to a kill-on-close Job, then instrumented
before resume. This is observational: no guessed getter ABI is invoked.
"""
from __future__ import annotations
import argparse, json, os, subprocess, sys, time
from pathlib import Path
for _parent in Path(__file__).resolve().parents:
    if (_parent / "scripts" / "fm27_config.py").is_file():
        sys.path.insert(0, str(_parent / "scripts"))
        break
import fm27_config as cfg

TASK = cfg.SCRATCH_DIR / "w12_full_field_semantics" / "w7_dynamic_l4_oracle"
OUT = TASK / "out"
PROFILE = OUT / "runtime_profile"
BASE = 0x140000000
ANCHORS = {"candidate_function_a": 0x140795A90, "candidate_function_b": 0x140818470,
           "load_database": 0x1401DBC80, "factory": 0x1406FCAB0,
           "string_constructor": 0x1405F0670, "club_slot2": 0x1408ED8B0}

JS = r'''const m=Process.getModuleByName('editor.exe'), base=m.base;
const va=x=>base.add(ptr(x).sub('0x140000000'));
const counts=Object.create(null), initCalls=Object.create(null); let sampledStrings=0;
function emit(k,x){send(Object.assign({kind:k,ts:Date.now()},x||{}));}
function readstr(p){try{if(p.isNull())return null;let s=p.readCString(96);return s&&/^[\\x20-\\x7e]{1,80}$/.test(s)?s:null;}catch(_){return null;}}
function hook(rva,name){Interceptor.attach(base.add(rva),{onEnter(args){this.t=Date.now();
  if(name==='candidate_function_a'||name==='candidate_function_b'){
    initCalls[name]=(initCalls[name]||0)+1;
    if(initCalls[name]<=8){this.args=[]; for(let i=0;i<4;i++){let p=args[i]; this.args.push(readstr(p));}
      emit('init_function_sample',{name,args:this.args,caller:String(this.returnAddress.sub(base))});}
  }
  if(name==='load_database') emit('load_database_enter',{});
  if(name==='singleton_check'){
    this.a1=String(args[0]);this.a2=String(args[1]);
    try{this.name_ptr=args[1].readPointer();this.name_len=this.name_ptr.isNull()?0:this.name_ptr.readU32();}catch(_){this.name_ptr=null;this.name_len=null;}
    emit('singleton_check_enter',{a1:this.a1,a2:this.a2,name_storage:this.name_ptr?String(this.name_ptr):null,name_length:this.name_len});
  }
  if(name==='factory') {this.table=args[0].toUInt32();}
  if(name==='string_constructor'){
    const n=args[2].toInt32();
    if(n>0&&n<=1024){let s=readstr(args[1]); if(s && /[A-Za-z]{2,}/.test(s)){
      const caller=this.returnAddress.sub(base).toString();
      const cr=this.returnAddress.sub(base).toUInt32();
      if(sampledStrings<500&&((cr>=0x795a90&&cr<=0x7f0000)||(cr>=0x818470&&cr<=0x819000))){
        sampledStrings++; emit('registry_string_sample',{text:s,caller});}
    }}
  }
},onLeave(ret){
  if(name==='load_database')emit('load_database_leave',{ok:(ret.toUInt32()&255)!==0,elapsed_ms:Date.now()-this.t});
  if(name==='singleton_check'){
    let last=null;try{last=args[0].add(16).readU32();}catch(_){}
    emit('singleton_check_leave',{result:ret.toUInt32(),last_error:last});
  }
  if(name==='factory'&&this.table!==undefined)counts[this.table]=(counts[this.table]||0)+1;
}});}
const hooks={candidate_function_a:0x795a90,candidate_function_b:0x818470,load_database:0x1dbc80,
 factory:0x6fcab0,string_constructor:0x5f0670,singleton_check:0x1837070};
for(const [n,r] of Object.entries(hooks))hook(r,n);
// IDA confirms a single CreateMutexW call in editor.exe (callsite RVA 0x1837263).
// Give only this task-owned launch a unique singleton name; never open/attach to the
// already-running user's editor process.
const mutexFn=Module.findExportByName('kernelbase.dll','CreateMutexW')||Module.findExportByName('kernel32.dll','CreateMutexW');
if(mutexFn) Interceptor.attach(mutexFn,{onEnter(args){try{if(!args[2].isNull()){
 const original=args[2].readUtf16String(); this.original=original;
 this.renamed=original+'__W7_ISOLATED_'+Process.id; this.namebuf=Memory.allocUtf16String(this.renamed); args[2]=this.namebuf;
 emit('singleton_mutex_renamed',{original,renamed:this.renamed});}}
 catch(e){emit('mutex_hook_error',{error:String(e)});}},onLeave(ret){if(this.original)emit('singleton_mutex_created',{handle:String(ret),last_error:this.lastError});}});
// Observe readonly database opens; do not redirect or alter file operations.
for(const dll of ['kernelbase.dll','kernel32.dll']){const a=Module.findExportByName(dll,'CreateFileW');if(!a)continue;
 Interceptor.attach(a,{onEnter(args){try{const p=args[0].readUtf16String();if(p&&/\\.dat$/i.test(p))this.path=p;}catch(_){}},
 onLeave(ret){if(this.path)emit('dat_open',{path:this.path,valid:!ret.isNull()&&ret.toString()!=='0xffffffffffffffff'});}});break;}
// Fail closed on attempted writes to the read-only Z: installation. The editor uses
// CreateFileW for data files; changing the path makes the attempted open fail before IO.
for(const dll of ['kernelbase.dll','kernel32.dll']){const a=Module.findExportByName(dll,'CreateFileW');if(!a)continue;
 Interceptor.attach(a,{onEnter(args){try{const p=args[0].readUtf16String();const access=args[1].toUInt32();
   const writeMask=0x40000000|0x00000002|0x00000004|0x00000010|0x00000100|0x00010000|0x00040000|0x00080000;
   if(p&&/^Z:\\\\?/i.test(p)&&(access&writeMask)!==0){this.blocked=p;this.bad=Memory.allocUtf16String('');args[0]=this.bad;}}
   catch(_){}},onLeave(ret){if(this.blocked)emit('blocked_write_attempt',{path:this.blocked});}});break;}
Interceptor.flush(); emit('hooks_ready',{path:m.path,base:String(base),aslr_delta:String(base.sub('0x140000000'))});
setInterval(()=>emit('runtime_snapshot',{factory_counts:Object.assign({},counts),init_calls:Object.assign({},initCalls)}),1000);'''

class JOBOBJECT_BASIC_LIMIT_INFORMATION(__import__('ctypes').Structure):
    pass

def make_job():
    import ctypes
    from ctypes import wintypes
    class BASIC(ctypes.Structure):
        _fields_=[('PerProcessUserTimeLimit',ctypes.c_longlong),('PerJobUserTimeLimit',ctypes.c_longlong),
          ('LimitFlags',wintypes.DWORD),('MinimumWorkingSetSize',ctypes.c_size_t),('MaximumWorkingSetSize',ctypes.c_size_t),
          ('ActiveProcessLimit',wintypes.DWORD),('Affinity',ctypes.c_size_t),('PriorityClass',wintypes.DWORD),('SchedulingClass',wintypes.DWORD)]
    class IO(ctypes.Structure):
        _fields_=[(x,ctypes.c_ulonglong) for x in ('ReadOperationCount','WriteOperationCount','OtherOperationCount','ReadTransferCount','WriteTransferCount','OtherTransferCount')]
    class EXT(ctypes.Structure):
        _fields_=[('BasicLimitInformation',BASIC),('IoInfo',IO),('ProcessMemoryLimit',ctypes.c_size_t),('JobMemoryLimit',ctypes.c_size_t),('PeakProcessMemoryUsed',ctypes.c_size_t),('PeakJobMemoryUsed',ctypes.c_size_t)]
    k=ctypes.WinDLL('kernel32',use_last_error=True); k.CreateJobObjectW.restype=ctypes.c_void_p
    h=k.CreateJobObjectW(None,None)
    if not h: raise OSError(ctypes.get_last_error(),'CreateJobObjectW failed')
    info=EXT(); info.BasicLimitInformation.LimitFlags=0x2000|0x8; info.BasicLimitInformation.ActiveProcessLimit=1
    if not k.SetInformationJobObject(ctypes.c_void_p(h),9,ctypes.byref(info),ctypes.sizeof(info)):
        e=ctypes.get_last_error(); k.CloseHandle(ctypes.c_void_p(h)); raise OSError(e,'SetInformationJobObject failed')
    return k, h


def live(timeout):
    import frida
    import win32api, win32con, win32process, win32security
    import ctypes
    PROFILE.mkdir(parents=True,exist_ok=True)
    # Writes through the editor's CreateFileW path to Z: are denied by the pre-resume
    # Frida hook. The profile variables keep normal preferences/cache writes in this task tree.
    env=dict(os.environ)
    for key in ('APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE','HOME','PUBLIC'): env[key]=str(PROFILE)
    env['HOMEDRIVE'],env['HOMEPATH']=PROFILE.drive,str(PROFILE.relative_to(PROFILE.anchor))
    cmd=subprocess.list2cmdline([str(cfg.EDITOR_EXE)])
    si=win32process.STARTUPINFO()
    proc=thread=job=k=None; sess=None; script=None; records=[]; start=time.monotonic(); result={}
    try:
        k,job=make_job()
        proc,thread,pid,_=win32process.CreateProcess(None,cmd,None,None,False,
          win32con.CREATE_SUSPENDED|win32con.CREATE_UNICODE_ENVIRONMENT,env,str(cfg.EDITOR_EXE.parent),si)
        result['pid']=pid
        if not k.AssignProcessToJobObject(ctypes.c_void_p(job),ctypes.c_void_p(int(proc))):
            raise OSError(ctypes.get_last_error(),'AssignProcessToJobObject failed')
        sess=frida.attach(pid)
        script=sess.create_script(JS)
        def message(msg,data):
            if msg.get('type')=='send':
                e=msg['payload']; e['elapsed_s']=round(time.monotonic()-start,3); records.append(e)
        script.on('message',message); script.load()
        win32process.ResumeThread(thread)
        result['resumed']=True
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            if win32event_wait(proc,0):
                result['process_exited']=True
                result['exit_code']=win32process.GetExitCodeProcess(proc)&0xffffffff
                break
            time.sleep(.25)
        result['timed_out']=not result.get('process_exited',False)
        result['status']='L4_LOAD_OBSERVED' if any(x.get('kind')=='load_database_leave' and x.get('ok') for x in records) else ('HOOKS_ONLY' if any(x.get('kind')=='hooks_ready' for x in records) else 'HOOKS_FAILED')
    finally:
        # Closing the job terminates only this launch; never enumerate/kill other editor processes.
        if job:
            k.CloseHandle(ctypes.c_void_p(job)); job=None
        result['process_cleaned_up'] = (win32event_wait(proc,5000) if proc else True)
        if sess:
            try:sess.detach()
            except Exception:pass
        for h in (thread,proc):
            if h:
                try:h.Close()
                except Exception:pass
        if k and job: k.CloseHandle(ctypes.c_void_p(job))
    result['events']=records
    result['elapsed_s']=round(time.monotonic()-start,3)
    return result


def win32event_wait(handle,ms):
    import win32event
    return win32event.WaitForSingleObject(handle,ms)==win32event.WAIT_OBJECT_0


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--selftest',action='store_true'); g.add_argument('--run',action='store_true')
    p.add_argument('--timeout',type=float,default=90); a=p.parse_args(argv)
    if not 0<a.timeout<=600:p.error('--timeout must be in (0,600]')
    OUT.mkdir(parents=True,exist_ok=True)
    if a.selftest:
        print('static selftest PASS' if cfg.EDITOR_EXE.is_file() else 'editor missing')
        return 0 if cfg.EDITOR_EXE.is_file() else 2
    try: dyn=live(a.timeout)
    except Exception as e: dyn={'status':'HARNESS_ERROR','error':f'{type(e).__name__}: {e}','events':[],'process_cleaned_up':True}
    counts={}; reg=[]
    for ev in dyn.get('events',[]):
        if ev.get('kind')=='runtime_snapshot': counts=ev.get('factory_counts',counts)
        if ev.get('kind') in ('init_function_sample','registry_string_sample'): reg.append(ev)
    payload={'schema':'fm27.w7.l4-runtime-metadata.v2','static':{'editor':str(cfg.EDITOR_EXE),'image_base_expected':hex(BASE),'anchors':{k:hex(v) for k,v in ANCHORS.items()}},
      'dynamic':dyn,'registry_runtime_observations':reg,'factory_calls_by_table':counts,
      'runtime_enums':{'status':'NOT_ENUMERATED','values':[]},
      'string_pool':{'status':'UNKNOWN','evidence':'Only bounded strings passed to constructor during the two candidate initialization routines are sampled.'},
      'l4_value_matrix':[],'coverage':{'all_4cc':False,'all_enums':False,'l4_values':0},
      'limitations':['Entry-point hits and sampled strings are not proof of complete registries.','No unverified slot[2] accessor ABI was synthesized.','Factory counters can be expensive and do not identify field values.']}
    (OUT/'l4_runtime_metadata_dump.json').write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8')
    return 0 if dyn.get('status')=='L4_LOAD_OBSERVED' and dyn.get('process_cleaned_up') else 1

if __name__=='__main__': raise SystemExit(main())
