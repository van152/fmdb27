#!/usr/bin/env python3
"""Task-local isolated one-shot editor observer for W5. Reads only; cleans only its own Job."""
from __future__ import annotations
import json, secrets, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg
import w3_02_runtime as runtime

OUT=cfg.ROOT/'scratch/w12_full_field_semantics/w5_people_hist_lang/out'
JS=r'''const opt=OPTIONS, m=Process.getModuleByName('editor.exe'), base=ptr('0x140000000');
function va(x){return ptr(x)} function emit(kind,x){send(Object.assign({kind,ts:Date.now()},x||{}));}
const seen=Object.create(null), events=Object.create(null), count=Object.create(null);
const vt={1:'0x141d292e8',2:'0x141d2dff8',3:'0x141da2c98',4:'0x141d5e0c8',5:'0x141d1f9a8'};
const readers={1:'0x140cb0e50',2:'0x140d527e0',3:'0x1415064c0',4:'0x14109eb30',5:'0x140cfa3c0'};
function snap(p,n){try{return hexdump(p,{length:n,header:false,ansi:false});}catch(e){return 'ERR:'+e;}}
function hook(addr,name,cb){Interceptor.attach(va(addr),Object.assign({onEnter(args){this.t=Date.now();}},cb||{}));}
// Official loader windows
for(const [name,rva] of Object.entries({process_command_line:'0x1401dca30',load_default_database:'0x1401db990',load_database:'0x1401dbc80'}))hook(rva,name,{onEnter(){this.t=Date.now();},onLeave(r){emit('loader',{name,ok:(r.toUInt32()&255)!==0,ms:Date.now()-this.t});}});
// The person slot-17 readers are the exact per-type archive readers from EXT-1; record invocation args and bounded object snapshots.
for(const [type,addr] of Object.entries(readers)) hook(addr,'person_reader_'+type,{onEnter(args){
 let obj=args[0]; try {const v=obj.readPointer().toString().toLowerCase(); if(v!==vt[type]) return;}catch(e){return;}
 const k=type+':'+obj; if(seen[k]) return; seen[k]=1; count[type]=(count[type]||0)+1;
 this.hit={type,obj:String(obj),vtable:obj.readPointer().toString(),returnAddress:this.returnAddress.toString(),first256:snap(obj,256),first512:snap(obj,512)};
},onLeave(ret){if(this.hit){this.hit.reader_ok=(ret.toUInt32()&255)!==0;emit('person_object_snapshot',this.hit);}}});
// Catch normal property GET/SET dispatch calls without invoking the ABI ourselves.
const props={basic_get:'0x140c3a190',basic_set:'0x140c3c9e0',player_get:'0x140d71390',player_set:'0x140d14b50',nonplayer_get:'0x140cb32c0'};
for(const [name,addr] of Object.entries(props))hook(addr,name,{onEnter(args){try{const obj=args[0], v=obj.readPointer().toString().toLowerCase();let type=Object.keys(vt).find(k=>vt[k]===v);if(!type)return;
 const code=args[1].toUInt32(), rec={name,type,object:String(obj),code:'0x'+code.toString(16),fourcc:String.fromCharCode(code>>>24,(code>>>16)&255,(code>>>8)&255,code&255),returnAddress:this.returnAddress.toString(),bytes:snap(obj,128)};
 const key=name+':'+rec.object+':'+rec.code;if(!events[key]){events[key]=1;emit('property_dispatch',rec);}
 }catch(e){}}});
// Instrument the FM27 people loader family, including the specified interior anchor; it is observational only.
for(const [name,addr] of Object.entries({people_loader_family:'0x140d50e25',player_reader:'0x140d527e0',basic_reader:'0x140c38db0',factory:'0x1406fcab0'}))hook(addr,name,{onEnter(args){emit('anchor_enter',{name,returnAddress:this.returnAddress.toString(),args:[String(args[0]),String(args[1]),String(args[2])]});},onLeave(r){emit('anchor_leave',{name,ret:String(r)});}});
Interceptor.flush();emit('hooks_ready',{path:m.path,base:String(m.base),delta:String(m.base.sub(base)),arch:Process.arch});
rpc.exports.summary=()=>({reader_objects:count,property_dispatches:Object.keys(events).length});
'''

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    # Current user-owned editor.exe is never targeted. This harness only creates and cleans its own process.
    import psutil
    pre=[p.pid for p in psutil.process_iter(['name']) if (p.info.get('name') or '').lower()=='editor.exe']
    profile=OUT/'runtime'/secrets.token_hex(8);profile.mkdir(parents=True)
    (profile/'workspace.txt').write_text('Disposable W5 restricted workspace\n',encoding='utf-8')
    cap={'L4':0,'status':'INCOMPLETE','existing_editor_pids_before':pre,'events':[],'timeout_seconds':90}
    # Reuse the audited restricted-token + kill-on-close job launcher; no database redirection or writes to game paths.
    runtime.JS=JS
    runtime._run_info(profile,[],90,[],cap,False)
    cap['events_summary']={}
    for e in cap.get('events',[]): cap['events_summary'][e.get('kind','?')]=cap['events_summary'].get(e.get('kind','?'),0)+1
    cap['status']='OBSERVED' if any(e.get('kind')=='hooks_ready' for e in cap.get('events',[])) else 'BLOCKED'
    (OUT/'l4_probe_capture.json').write_text(json.dumps(cap,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':cap['status'],'failed_stage':cap.get('failed_stage'),'error':cap.get('error'),'existing_editor_pids_before':pre,'pid':cap.get('pid'),'cleanup':cap.get('process_cleaned_up'),'event_counts':cap['events_summary']},indent=2))
if __name__=='__main__': main()
