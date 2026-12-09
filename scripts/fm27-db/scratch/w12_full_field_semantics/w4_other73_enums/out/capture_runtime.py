from __future__ import annotations
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts'))
import w3_02_runtime as rt
import fm27_config as cfg

JS = r'''const m=Process.getModuleByName('editor.exe'); const va=r=>m.base.add(r); const out=[]; let ctor=0;
function txt(p){try{if(p.isNull())return null; return p.readUtf8String(2048);}catch(e){try{return p.readUtf16String(2048);}catch(_){return null;}}}
function emit(kind,o){send(Object.assign({kind,ts:Date.now()},o));}
Interceptor.attach(va(0x795a90),{onEnter(){ctor++;emit('enum_constructor_enter',{n:ctor,caller:String(this.returnAddress.sub(m.base))});},onLeave(){emit('enum_constructor_leave',{n:ctor});}});
Interceptor.attach(va(0x818470),{onEnter(args){this.rec={code:args[2].toUInt32(),code_hex:'0x'+args[2].toUInt32().toString(16),code_le:String.fromCharCode(args[2].toUInt32()&255,(args[2].toUInt32()>>>8)&255,(args[2].toUInt32()>>>16)&255,(args[2].toUInt32()>>>24)&255),text:txt(args[1]),fourcc_arg: String.fromCharCode(args[2].toUInt32()>>>24,(args[2].toUInt32()>>>16)&255,(args[2].toUInt32()>>>8)&255,args[2].toUInt32()&255),arg0:String(args[0]),arg1:String(args[1]),arg3:String(args[3]),caller:String(this.returnAddress.sub(m.base))};},onLeave(ret){if(this.rec)emit('registration',Object.assign(this.rec,{result:String(ret)}));}});
Interceptor.flush();emit('hooks_ready',{module:m.path,base:String(m.base),hooked:['0x140795a90','0x140818470']});'''

if __name__ == '__main__':
    outdir = Path(__file__).resolve().parent
    profile = outdir / 'runtime_profile'
    profile.mkdir(exist_ok=True)
    rt.JS = JS
    capture = dict(L4=0, status='INCOMPLETE', argv=[], timeout_seconds=90, pid=None,
                   spawn_attempted=False, attach_attempted=False, attached=False, resumed=False,
                   exit_code=None, win32_error=None, events=[])
    rt._run_info(profile, [], 90, (), capture, True)
    capture['status'] = 'CAPTURED' if any(x.get('kind') == 'registration' for x in capture['events']) else 'NO_REGISTRATIONS'
    (outdir / 'runtime_capture.json').write_text(json.dumps(capture, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k:capture.get(k) for k in ['status','pid','exit_code','failed_stage','error','process_cleaned_up','terminated_by_harness']},ensure_ascii=False))
    print('events:',len(capture['events']),'registrations:',sum(x.get('kind')=='registration' for x in capture['events']))
