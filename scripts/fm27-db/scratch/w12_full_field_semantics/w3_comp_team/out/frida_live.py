import frida,os,json,time,subprocess
from pathlib import Path
OUT=Path(__file__).resolve().parent
EXE=r'<game-root>/FootballManager27Pre-GameEditor_0.9.58.0/editor.exe'
JS=r'''const mod=Process.getModuleByName('editor.exe'),base=ptr('0x140000000');let counts={},events=[];
function sendx(x){send(x)}
function readmem(p,n){try{let r=Process.findRangeByAddress(p);if(!r||r.protection.indexOf('r')<0)return null;return hexdump(p,{length:Math.min(n,r.base.add(r.size).sub(p).toInt32()),ansi:false})}catch(e){return 'ERR:'+e}}
const hooks={comp_reader:0x7ee200,comp_slot_wrapper:0x811a00,team_reader:0xf9d460,comp_property_dispatch:0x80b800,team_helper_a:0xa999b0,team_helper_b:0xbe82d0,cmdline_loader:0x1dca30,default_loader:0x1db990,db_loader:0x1dbc80};
for(let [name,rva] of Object.entries(hooks)){try{Interceptor.attach(base.add(rva),{onEnter(args){this.n=counts[name]=(counts[name]||0)+1;if(this.n<=120){let e={kind:'entry',name,va:'0x'+(0x140000000+rva).toString(16),n:this.n,tid:Process.getCurrentThreadId(),args:[]};for(let i=0;i<8;i++)e.args.push(String(args[i]));e.arg0mem=readmem(args[0],256);e.arg1mem=readmem(args[1],64);if(name==='comp_property_dispatch'){let code=args[1].toUInt32();e.code_value='0x'+code.toString(16);e.code_le=String.fromCharCode(code&255,(code>>>8)&255,(code>>>16)&255,(code>>>24)&255);e.code_be=String.fromCharCode(code>>>24,(code>>>16)&255,(code>>>8)&255,code&255)}sendx(e)}},onLeave(ret){let n=counts[name+'ret']=(counts[name+'ret']||0)+1;if(n<=120)sendx({kind:'leave',name,n,result:String(ret)})}});sendx({kind:'hook_ok',name,va:'0x'+(0x140000000+rva).toString(16)})}catch(e){sendx({kind:'hook_error',name,error:String(e)})}}
const cfw=Module.findExportByName('kernelbase.dll','CreateFileW');if(cfw)Interceptor.attach(cfw,{onEnter(args){try{let p=args[0].readUtf16String();if(/\.dat$/i.test(p)||/\.(db|sqlite)$/i.test(p))sendx({kind:'file_open',path:p,access:args[1].toUInt32(),disp:args[4].toUInt32()})}catch(e){}}});
sendx({kind:'ready',base:String(mod.base),path:mod.path,arch:Process.arch});'''
def main():
 profile=OUT/'frida_profile';profile.mkdir(exist_ok=True)
 env=dict(os.environ)
 for k in ('APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE','HOME','PUBLIC'):env[k]=str(profile)
 env['HOMEDRIVE'],env['HOMEPATH']=profile.drive,str(profile.relative_to(profile.anchor))
 pid=None;session=None;messages=[]
 try:
  pid=frida.spawn([EXE],env=env,cwd=str(OUT),stdio='pipe')
  print('spawned',pid,flush=True)
  session=frida.attach(pid);script=session.create_script(JS)
  script.on('message',lambda m,d:messages.append(m.get('payload',{'kind':'error','message':m})))
  script.load();frida.resume(pid)
  deadline=time.time()+40
  while time.time()<deadline:
   try:
    if frida.get_local_device().enumerate_processes(): pass
    time.sleep(.25)
   except KeyboardInterrupt:break
 finally:
  if pid is not None:
   try:frida.kill(pid)
   except Exception as e:messages.append({'kind':'cleanup_note','error':str(e)})
  if session:
   try:session.detach()
   except Exception:pass
  (OUT/'frida_events.json').write_text(json.dumps(messages,ensure_ascii=False,indent=2),encoding='utf8')
 print('events',len(messages),'kinds', {k:sum(x.get('kind')==k for x in messages) for k in sorted({x.get('kind') for x in messages})})
if __name__=='__main__':main()
