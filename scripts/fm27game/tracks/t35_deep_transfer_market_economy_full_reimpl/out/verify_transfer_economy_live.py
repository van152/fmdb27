#!/usr/bin/env python3
"""PID 29412 read-only live smoke/regression verification; no writes or debugger."""
from __future__ import annotations
import json, struct, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
import t25_live_broker as broker
from reimpl_transfer_economy import Clause, renewal_wage, capped_component
PID=29412
OUT=Path(__file__).with_name('verify_result.json')
PTR_MIN,PTR_MAX=0x10000,0x7FFFFFFFFFFF

def ptr_ok(p): return PTR_MIN < p < PTR_MAX

def main():
    checks=[]
    def add(name,ok,details): checks.append({'name':name,'passed':bool(ok),'details':details})
    with broker.FileLock(broker.LOCK_PATH):
        pid,mod,profile,mem=broker.connect_fm(PID)
        try:
            base=mod.base
            # Module/build identity returned by profile matching.
            add('pid_module_build_identity',pid==PID and profile['name']=='FM27 Steam build 26797085',
                {'pid':pid,'module_base':hex(base),'size_of_image':hex(mod.size),'profile':profile['name']})
            def read(addr,n):
                b=mem.read_bytes(addr,n)
                if not b or len(b)!=n: raise RuntimeError(f'read failed at 0x{addr:x} ({n})')
                return b
            def check_singleton(label,rva,expected_vt):
                ptr=struct.unpack('<Q',read(base+rva,8))[0]
                vt=struct.unpack('<Q',read(ptr,8))[0] if ptr_ok(ptr) else 0
                add(label,ptr_ok(ptr) and vt==base+expected_vt,{'global_rva':hex(rva),'ptr':hex(ptr),'vtable_rva':hex(vt-base) if vt else None,'expected':hex(expected_vt)})
            check_singleton('contract_manager_singleton',0x586C740,0x4EF4A88)
            check_singleton('transfer_manager_singleton',0x586CA40,0x4DFF338)
            # Pool headers are read-only; validate current layout, count and slot size.
            def pool_header(label,rva,slot_size,vt_rva,sample_n):
                raw=read(base+rva,64)
                chunk_list=struct.unpack_from('<Q',raw,16)[0]
                used=struct.unpack_from('<I',raw,52)[0]
                got_slot=struct.unpack_from('<I',raw,56)[0]
                first=struct.unpack('<Q',read(chunk_list,8))[0] if ptr_ok(chunk_list) else 0
                tested=good=0
                for i in range(min(used,sample_n)):
                    obj=first+i*slot_size
                    b=read(obj,8)
                    v=struct.unpack('<Q',b)[0]
                    tested+=1; good += int(v==base+vt_rva)
                ok=got_slot==slot_size and used>0 and tested>0 and good==tested
                add(label,ok,{'pool_rva':hex(rva),'used':used,'slot_size':got_slot,'expected_slot_size':slot_size,'first_chunk':hex(first),'sampled':tested,'vtable_matches':good})
                return used
            # AGENT chunk array points to first contiguous object slot.
            agent_used=pool_header('agent_pool_live_samples',0x587F430,0xE0,0x4F9E068,500)
            # FULL_CONTRACT slot storage layout is pool-specific; contract objects are sampled
            # through live player references below instead of assuming stale chunk addresses.
            wage_raw=read(base+0x4C5D400,4)
            mult=struct.unpack('<f',wage_raw)[0]
            add('renewal_float32_constant',wage_raw==bytes.fromhex('cdcc8c3f') and mult>1.0999 and mult<1.1001,{'rva':'0x4c5d400','raw':wage_raw.hex(),'value':mult})
            # Read current live player pointer array, sample evenly across >=5000 entries.
            arr_rva=profile['arrays']['players']
            pair=read(base+arr_rva,16)
            begin,end=struct.unpack('<QQ',pair)
            count=(end-begin)//8 if end>=begin else 0
            n=min(5000,count)
            ptr_blob=read(begin,count*8)
            all_players=struct.unpack(f'<{count}Q',ptr_blob)
            indices=[(i*count)//n for i in range(n)] if n else []
            contracts_seen=set(); clause_count=0; bad=0; bad_vectors=0; bad_entries=0; bad_kinds=0; valid_players=0; raw_samples=0
            for idx in indices:
                pp=all_players[idx]
                if not ptr_ok(pp): continue
                raw=mem.read_bytes(pp,0x450)
                if not raw or len(raw)<0x338: continue
                valid_players+=1
                candidates=[]
                for off in (0x330,0x428):
                    if off+8<=len(raw):
                        cp=struct.unpack_from('<Q',raw,off)[0]
                        if ptr_ok(cp):
                            cr=mem.read_bytes(cp,0x10)
                            if cr and len(cr)>=8 and struct.unpack_from('<Q',cr)[0]==base+0x4C5DFB8:
                                candidates.append(cp)
                if not candidates: continue
                cp=candidates[0]
                if cp in contracts_seen: continue
                contracts_seen.add(cp)
                cv=mem.read_bytes(cp+0x68,24)
                if not cv or len(cv)!=24: bad+=1; bad_vectors+=1; continue
                vb,ve,vc=struct.unpack('<QQQ',cv)
                if (vb,ve,vc)==(0,0,0):
                    continue  # empty vector is a valid no-clause contract
                if not (ptr_ok(vb) and ptr_ok(ve) and ptr_ok(vc) and vb<=ve<=vc and (ve-vb)%8==0 and (ve-vb)//8<=512): bad+=1; bad_vectors+=1; continue
                for j in range((ve-vb)//8):
                    row=mem.read_bytes(vb+j*8,8)
                    if not row or len(row)!=8: bad+=1; bad_entries+=1; continue
                    c=Clause.from_record(row)
                    if c.kind>63: bad+=1; bad_kinds+=1
                    clause_count+=1; raw_samples+=1
            add('player_contract_clause_live_sample',valid_players>=n*0.8 and len(contracts_seen)>0 and clause_count>0 and bad==0,
                {'player_array_count':count,'players_sampled':n,'players_readable':valid_players,'unique_contracts':len(contracts_seen),'clauses_read':clause_count,'bad_records_or_vectors':bad,'bad_vectors':bad_vectors,'bad_entries':bad_entries,'kind_over_63':bad_kinds,'kind_domain':'0..63'})
            # Deterministic implementation checks are separate from live-memory checks.
            add('engine_known_arithmetic_regression',renewal_wage(10000)==11000 and capped_component(2_000_000,20)==30_000_000,
                {'renewal_wage_10000':renewal_wage(10000),'capped_component':capped_component(2_000_000,20)})
            result={'all_pass':all(c['passed'] for c in checks),'checks':checks,'summary':{'passed':sum(c['passed'] for c in checks),'failed':sum(not c['passed'] for c in checks),'pid':pid,'module_base':hex(base),'build':profile['name'],'live_pid_29412_checked':True,'agent_pool_used':agent_used,'live_player_contract_sample':n,'live_clause_entries':clause_count,'test_scope':'live read-only structural/sample validation plus exact known subformulas; does not validate unknown 1:1 negotiation or clause settlement logic','task_complete_1_to_1':False}}
            OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            print(json.dumps(result,ensure_ascii=False,indent=2))
        finally: mem.close()
if __name__=='__main__': main()
