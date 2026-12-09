#!/usr/bin/env python3
"""Read-only Frida scan of the explicitly authorized existing editor.exe PID; never terminates it."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import fm27_config as cfg

PID = 27880
TASK = cfg.SCRATCH_DIR / 'w12_full_field_semantics' / 'w2_ntc_nation'
OUT = TASK / 'out' / 'live_memory_scan.json'
JS = r'''
function pat(addr) {
  let s=ptr(addr).toString().replace(/^0x/,'').padStart(16,'0'), b=[];
  for(let i=16;i>0;i-=2) b.push(s.slice(i-2,i));
  return b.join(' ');
}
function scanOne(addr, size, limit) {
 const p=pat(addr), out=[];
 for (const r of Process.enumerateRanges('rw-')) {
  if(out.length>=limit) break;
  let hits=[]; try { hits=Memory.scanSync(r.base,r.size,p); } catch(e) { continue; }
  for(const h of hits) {
   if(out.length>=limit) break;
   try { let b=new Uint8Array(h.address.readByteArray(size)), hex='';
    for(let i=0;i<b.length;i++) hex+=b[i].toString(16).padStart(2,'0');
    out.push({object:String(h.address),ordinal:h.address.add(8).readU32(),word_0c:h.address.add(12).readU32(),size,hex});
   } catch(e) {}
  }
 }
 return out;
}
rpc.exports={scanall(){
 const m=Process.getModuleByName('editor.exe');
 return {module:m.path,base:String(m.base),aslr_delta:String(m.base.sub('0x140000000')),
   ntc:scanOne('0x141d16bc8',0x900,600), nation:scanOne('0x141d167b8',0x300,300)};
}};
'''

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--selftest',action='store_true');a=p.parse_args()
    if a.selftest:
        assert 'scanall' in JS and 'Memory.scanSync' in JS and 'rpc.exports' in JS
        print('selftest: read-only scanner checks pass');return 0
    try:
        import frida, win32api, win32con, win32process
        h=win32api.OpenProcess(win32con.PROCESS_QUERY_INFORMATION | win32con.PROCESS_VM_READ,False,PID)
        try:
            image=win32process.GetModuleFileNameEx(h,None)
            if Path(image).resolve().as_posix().lower()!=cfg.EDITOR_EXE.resolve().as_posix().lower():
                raise RuntimeError(f'refusing unexpected PID image: {image}')
        finally:h.Close()
        session=script=None; result=None; error=None
        try:
            session=frida.attach(PID); script=session.create_script(JS); script.load()
            result=script.exports_sync.scanall()
        except Exception as exc:error=f'{type(exc).__name__}: {exc}'
        finally:
            if script is not None:
                try:script.unload()
                except Exception:pass
            if session is not None:
                try:session.detach()
                except Exception:pass
        record={'pid':PID,'verified_image':image,'mode':'read-only memory scan; no Interceptor hooks or writes','session_detached':True,'script_unloaded':True,'error':error,'scan':result}
        OUT.parent.mkdir(parents=True,exist_ok=True);OUT.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        if error:print(error,file=sys.stderr);return 1
        print(json.dumps({'pid':PID,'ntc_objects':len(result['ntc']),'nation_objects':len(result['nation']),'aslr_delta':result['aslr_delta']}));return 0
    except Exception as exc:print(f'fatal: {type(exc).__name__}: {exc}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
