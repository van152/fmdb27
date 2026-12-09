#!/usr/bin/env python3
"""Offline static evidence collector for FM27 skin methods/callers (no process attach)."""
import argparse,json,sys,struct,re,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]; LIB=ROOT/'fm27game_import'/'lib'; sys.path.insert(0,str(LIB))
import fm27_config as cfg
from il2cpp_v39 import UnityFrontend
from capstone import Cs,CS_ARCH_X86,CS_MODE_64
BASE=Path(r'<game-root>/Football Manager 27 v27.0.1')
DLL=BASE/'GameAssembly.dll'; MD=BASE/'fm_Data/il2cpp_data/Metadata/global-metadata.dat'; US=BASE/'fm_Data/il2cpp_data/il2cpp.usym'

def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--selftest',action='store_true',help='run an offline Capstone/config smoke test'); args=parser.parse_args()
    if args.selftest:
        assert cfg.REPO_ROOT.exists()
        test=Cs(CS_ARCH_X86,CS_MODE_64); ins=list(test.disasm(bytes.fromhex('e800000000c3'),0x1000)); assert [x.mnemonic for x in ins]==['call','ret']
        print('O9 skin static selftest OK: config import and Capstone x64 decoder'); return
    api=UnityFrontend(MD,DLL,US); pe=api.pe; methods=api.methods; rvamap=api.method_rva(); md=api.md
    targets=[]
    terms=('SkinCatalog','SkinManifest','FileSkinAssetLoader','ConfinedSkinResolver','SkinReloadInput','SkinAssetLoader','SIStylesheetParser','UssAssetResolver','StyleSheetLocalResourceProvider','LatticeSubsystem','VisualTreeAsset','Skin')
    for ty in api.types:
        full=api.type_full_name(ty)
        if any(x.lower() in full.lower() for x in terms):
            rec=api.type_record(ty)
            targets.append(rec)
    # Locate precise RuntimeFunction bounds from IMAGE_DIRECTORY_ENTRY_EXCEPTION (.pdata).
    er,es=pe.directory(3); eo=pe.rva_to_offset(er); pdata=[]
    if eo is None: raise RuntimeError('missing PE exception directory')
    for off in range(eo,eo+es-es%12,12):
        b,e,u=struct.unpack_from('<III',pe.data,off)
        if b and e>b: pdata.append((b,e,u))
    starts=[x[0] for x in pdata]
    def bounds(rva):
        import bisect
        i=bisect.bisect_right(starts,rva)-1
        if i>=0 and pdata[i][0]<=rva<pdata[i][1]: return pdata[i]
        return None
    md_methods=[]
    for ty in api.types:
        full=api.type_full_name(ty)
        if any(x.lower() in full.lower() for x in terms):
            for m in md.type_methods(ty):
                mi=int(m['index']); rva=rvamap.get(mi)
                if rva is not None:
                    b=bounds(rva)
                    md_methods.append({'owner':full,'method':m['name'],'index':mi,'rva':rva,'bounds':b})
    # Include all USYM records tied to methods of target types; method RVA often is an interior point.
    wanted={m['index'] for m in md_methods}
    md_methods=[m for m in md_methods if m['bounds']]
    funcs={ (m['bounds'][0],m['bounds'][1]) for m in md_methods }
    cs=Cs(CS_ARCH_X86,CS_MODE_64); cs.detail=True
    dis=[]
    for b,e in sorted(funcs):
        off=pe.rva_to_offset(b); endoff=pe.rva_to_offset(e-1)
        if off is None or endoff is None: continue
        code=pe.data[off:endoff+1]
        ins=list(cs.disasm(code,pe.image_base+b))
        rel=[]
        for i in ins:
            if i.mnemonic in ('call','jmp') and i.operands and i.operands[0].type==2:
                rel.append({'va':hex(i.address),'mnemonic':i.mnemonic,'target':hex(i.operands[0].imm-pe.image_base)})
        dis.append({'begin_rva':hex(b),'end_rva':hex(e),'methods':[{'owner':m['owner'],'name':m['method'],'index':m['index'],'usym_rva':hex(m['rva'])} for m in md_methods if m['bounds'][:2]==(b,e)],'instructions':[{'rva':hex(i.address-pe.image_base),'bytes':i.bytes.hex(),'mnemonic':i.mnemonic,'op_str':i.op_str} for i in ins],'direct_calls':rel})
    # Resolve direct calls against all native method RVAs (not just skin methods).
    all_rvas={}
    for mi,rva in rvamap.items(): all_rvas.setdefault(rva,[]).append((methods[mi],api._ns.get(mi,'')))
    for f in dis:
        for c in f['direct_calls']:
            tr=int(c['target'],16)
            c['resolved_methods']=[{'name':n,'namespace':ns} for n,ns in all_rvas.get(tr,[])]
            ur=api.usym.lookup(tr)
            c['usym_nearest_at_or_before']=(None if ur is None else {'rva':hex(ur['address']),'symbol':ur['symbol'],'method_index':ur['method_index'],'source_file':ur['source_file'],'line':ur['line']})
    # Static direct-callsite scan over executable sections, to target each discovered method RVA and function start.
    targetmap={}
    for m in md_methods:
        targetmap.setdefault(m['rva'],[]).append(m['owner']+'.'+m['method'])
        if m['bounds']: targetmap.setdefault(m['bounds'][0],[]).append(m['owner']+'.'+m['method']+' [function entry]')
    callsites=[]
    for sec in pe.sections:
        if '0x20000000' not in str(sec['characteristics']) and not (int(str(sec['characteristics']),16)&0x20000000): continue
        va=int(sec['virtual_address']); sz=min(int(sec['raw_size']),int(sec['virtual_size']) or int(sec['raw_size'])); off=int(sec['raw_offset'])
        code=pe.data[off:off+sz]
        for i in cs.disasm(code,pe.image_base+va):
            if i.mnemonic=='call' and i.operands and i.operands[0].type==2:
                tr=i.operands[0].imm-pe.image_base
                if tr in targetmap:
                    fn=bounds(i.address-pe.image_base)
                    callsites.append({'call_rva':hex(i.address-pe.image_base),'target_rva':hex(tr),'target_methods':targetmap[tr],'caller_function':([hex(fn[0]),hex(fn[1])] if fn else None),'bytes':i.bytes.hex()})
    res={'input_sha256':{'GameAssembly.dll':hashlib.sha256(DLL.read_bytes()).hexdigest(),'global-metadata.dat':hashlib.sha256(MD.read_bytes()).hexdigest(),'il2cpp.usym':hashlib.sha256(US.read_bytes()).hexdigest()},'method_type_records':targets,'functions':dis,'direct_callers':callsites,'scope_note':'direct relative call/jmp only; virtual/delegate/interface/reflection calls are not statically resolved; USYM address can be interior to .pdata function'}
    out=Path(__file__).resolve().parent/'skin_static_disasm.json';out.write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('types',len(targets),'methods',len(md_methods),'functions',len(dis),'callers',len(callsites),'output',out)
if __name__=='__main__': main()
