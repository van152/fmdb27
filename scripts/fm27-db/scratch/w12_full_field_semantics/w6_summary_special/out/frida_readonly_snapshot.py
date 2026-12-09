#!/usr/bin/env python3
"""Read-only Frida attach to the explicitly authorized existing editor PID."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/'scripts'))
import fm27_config as cfg
PID=27880
OUT=Path(__file__).resolve().parent/'frida_readonly_snapshot.json'
JS=r'''const base=Process.getModuleByName('editor.exe');
const expected=OPTIONS.expected.toLowerCase();
if(base.path.toLowerCase()!==expected) throw new Error('PID module path mismatch: '+base.path);
const target=ptr('0x141d25918');
const b=[];for(let i=0;i<8;i++)b.push(((BigInt('0x141d25918')>>BigInt(8*i))&255n).toString(16).padStart(2,'0'));
const pattern=b.join(' '), hits=[], ranges=Process.enumerateRanges({protection:'rw-',coalesce:true});
let scanned=0;
for(const r of ranges){
  scanned+=r.size;
  for(let off=0;off<r.size;off+=0x800000){
    const n=Math.min(0x800000,r.size-off);
    try{for(const h of Memory.scanSync(r.base.add(off),n,pattern)){
      if(hits.length>=64)break;
      let bytes='';try{const a=new Uint8Array(h.address.readByteArray(0x80));bytes=Array.from(a).map(x=>x.toString(16).padStart(2,'0')).join(' ');}catch(e){}
      hits.push({object_candidate:String(h.address),vtable:String(target),preview_0x80:bytes});
    }}catch(e){}
    if(hits.length>=64)break;
  }
  if(hits.length>=64)break;
}
send({pid:Process.id,module_path:base.path,module_base:String(base.base),target_vftable:String(target),writable_ranges:ranges.length,writable_bytes_scanned:scanned,match_count:hits.length,matches:hits,method:'read-only Memory.scanSync and readByteArray; no hooks or writes'});'''
def main():
 import frida
 dev=frida.get_local_device()
 proc=next((p for p in dev.enumerate_processes() if p.pid==PID),None)
 if proc is None: raise RuntimeError(f'explicit target PID {PID} is not present')
 session=None
 try:
  session=frida.attach(PID); script=session.create_script(JS.replace('OPTIONS',json.dumps({'expected':str(cfg.EDITOR_EXE)})))
  result=[];errors=[]
  def on_message(m,data):
   if m.get('type')=='send':result.append(m['payload'])
   else:errors.append(m)
  script.on('message',on_message);script.load();time.sleep(1)
  if errors: raise RuntimeError(str(errors))
  if not result: raise RuntimeError('agent returned no read-only scan result')
  payload=result[-1];payload['authorized_pid_name']=proc.name;payload['pid']=PID
  OUT.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
  print(json.dumps({k:payload[k] for k in ('pid','module_path','target_vftable','writable_ranges','writable_bytes_scanned','match_count')}))
  return 0
 finally:
  if session:
   try:session.detach()
   except Exception:pass
if __name__=='__main__':raise SystemExit(main())
