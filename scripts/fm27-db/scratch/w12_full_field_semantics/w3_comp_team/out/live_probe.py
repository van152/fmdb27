from __future__ import annotations
import json, os, subprocess, time, secrets
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'scripts'))
import fm27_config as cfg

OUT=Path(__file__).resolve().parent
JS=r'''const m=Process.getModuleByName('editor.exe'); const base=ptr('0x140000000');
function emit(x){send(x)}; const counts={}, seen={};
function safeDump(p,n){try{return hexdump(p,{length:n,ansi:false});}catch(e){return 'ERR '+e;}}
const targets={COMP_row_reader:0x811a00,TEAM_prefix_reader:0xf9d460,COMP_dispatch:0x80b800,COMP_row_loader:0x7ee200,TEAM_reader_candidate:0xae200};
for(const [name,rva] of Object.entries(targets)){
 try{Interceptor.attach(base.add(rva),{onEnter(args){let n=counts[name]=(counts[name]||0)+1;if(n<=80){let rec={kind:'hit',name,va:'0x'+(0x140000000+rva).toString(16),n,tid:Process.getCurrentThreadId(),args:[]};for(let i=0;i<4;i++)rec.args.push(String(args[i]));
 // Object candidates are recorded, not dereferenced unless readable.
 for(let i=0;i<3;i++){try{if(!args[i].isNull())rec['arg'+i+'_head']=safeDump(args[i],96)}catch(e){}}
 emit(rec)}}});emit({kind:'hook_ok',name,rva:'0x'+rva.toString(16)})}catch(e){emit({kind:'hook_error',name,rva:'0x'+rva.toString(16),error:String(e)})}
}
Interceptor.attach(Module.getExportByName('kernelbase.dll','CreateFileW'),{onEnter(args){try{let p=args[0].readUtf16String();if(/\.dat$/i.test(p)){emit({kind:'dat_open',path:p,access:args[1].toUInt32(),disposition:args[4].toUInt32()})}}catch(e){}}});
emit({kind:'ready',base:String(m.base),path:m.path});'''

def main():
 import frida, win32api as api, win32con as con, win32event as ev, win32job as jobs, win32process as proc, win32security as sec
 profile=OUT/'runtime_profile'; profile.mkdir(exist_ok=True)
 # The editor runs with a write-restricted token whose only allowed write SID is granted to this disposable workspace.
 sid=sec.ConvertStringSidToSid('S-1-5-21-'+'-'.join(str(secrets.randbelow(2**31-1)+1) for _ in range(4)))
 sd=sec.GetNamedSecurityInfo(str(profile),sec.SE_FILE_OBJECT,sec.DACL_SECURITY_INFORMATION); acl=sd.GetSecurityDescriptorDacl(); acl.AddAccessAllowedAceEx(2,3,0x1f01ff,sid)
 sec.SetNamedSecurityInfo(str(profile),sec.SE_FILE_OBJECT,sec.DACL_SECURITY_INFORMATION,None,None,acl,None)
 tok=sec.OpenProcessToken(api.GetCurrentProcess(),con.TOKEN_ALL_ACCESS); limited=sec.CreateRestrictedToken(tok,0x9,[],[],[(sid,0)])
 if not sec.IsTokenRestricted(limited): raise RuntimeError('restricted token unavailable')
 job=jobs.CreateJobObject(None,''); info=jobs.QueryInformationJobObject(job,jobs.JobObjectExtendedLimitInformation); info['BasicLimitInformation']['LimitFlags']=0x2008; info['BasicLimitInformation']['ActiveProcessLimit']=1; jobs.SetInformationJobObject(job,jobs.JobObjectExtendedLimitInformation,info)
 env=dict(os.environ)
 for key in ('APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE','HOME','PUBLIC'):env[key]=str(profile)
 env['HOMEDRIVE'],env['HOMEPATH']=profile.drive,str(profile.relative_to(profile.anchor))
 pi=thread=None; sess=None; capture={'L4':0,'events':[],'timeout':45,'own_process_only':True}
 try:
  pi,thread,pid,_=proc.CreateProcessAsUser(limited,str(cfg.EDITOR_EXE),subprocess.list2cmdline([str(cfg.EDITOR_EXE)]),None,None,False,con.CREATE_SUSPENDED|con.CREATE_UNICODE_ENVIRONMENT,env,str(cfg.EDITOR_EXE.parent),proc.STARTUPINFO());capture['pid']=pid
  jobs.AssignProcessToJobObject(job,pi);proc.ResumeThread(thread);time.sleep(1);sess=frida.attach(pid);sc=sess.create_script(JS);sc.on('message',lambda msg,data:capture['events'].append(msg.get('payload',{'kind':'agent_error','message':msg})));sc.load()
  wait=ev.WaitForSingleObject(pi,45000);capture['end']='exit' if wait==0 else 'timeout'
  if wait==0:capture['exit_code']=proc.GetExitCodeProcess(pi)
 finally:
  if pi is not None:
   if ev.WaitForSingleObject(pi,0)!=0: job.Close();job=None
   else: capture['exit_code']=proc.GetExitCodeProcess(pi)
  if sess:
   try:sess.detach()
   except Exception:pass
  for h in (job,thread,pi,limited,tok):
   if h is not None:
    try:h.Close()
    except Exception:pass
  (OUT/'runtime_probe.json').write_text(json.dumps(capture,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in capture.items() if k!='events'},ensure_ascii=False));print('events',len(capture['events']))
if __name__=='__main__':main()
