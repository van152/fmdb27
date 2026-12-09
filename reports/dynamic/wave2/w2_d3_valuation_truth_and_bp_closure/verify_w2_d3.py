from __future__ import annotations
import collections, json, struct
from pathlib import Path
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

ROOT = Path(__file__).resolve().parents[2]
CAP = ROOT / 'captures' / 'wave2_dynamic'
OUT = Path(__file__).resolve().parent


def load_snap(tag):
    folder = CAP / f'clean_snap_{tag}'
    meta = json.loads((folder / 'players_sample.json').read_text(encoding='utf-8'))
    raw = (folder / 'players_sample.bin').read_bytes()
    return meta, raw


def signed32(buf, off):
    return struct.unpack_from('<i', buf, off)[0]


def main():
    snaps = {tag: load_snap(tag) for tag in ('t0', 't1', 't30')}
    counts = {}
    for tag, (meta, raw) in snaps.items():
        counts[tag] = {
            'metadata_players': len(meta), 'binary_bytes': len(raw),
            'shift_histogram': {str(k): v for k, v in collections.Counter(x['shift'] for x in meta).items()},
            'status_ptr_nonnull': sum(x.get('status_ptr') is not None for x in meta),
            'contract_ptr_nonnull': sum(x.get('contract_ptr') is not None for x in meta),
            'fam_ptr_nonnull': sum(x.get('fam_ptr') is not None for x in meta),
        }

    field_rows = {}
    pairs = [('t0', 't1'), ('t0', 't30')]
    for off in (0x1F4, 0x234, 0x238, 0x1F8):
        row = {'offset': hex(off), 'comparisons': {}, 't0_i32': {'min': None, 'max': None, 'positive': 0, 'zero': 0, 'negative': 0}}
        m0, b0 = snaps['t0']
        values = []
        for p in m0:
            if p['shift'] != 0 or p['bin_size'] < off + 4 or p['bin_offset'] + off + 4 > len(b0):
                continue
            values.append(signed32(b0, p['bin_offset'] + off))
        row['t0_i32'] = {
            'n_shift0': len(values), 'min': min(values) if values else None,
            'max': max(values) if values else None, 'positive': sum(x > 0 for x in values),
            'zero': sum(x == 0 for x in values), 'negative': sum(x < 0 for x in values),
        }
        for ta, tb in pairs:
            ma, ba = snaps[ta]; mb, bb = snaps[tb]
            byptr = {x['ptr']: x for x in mb}
            compared = changed = 0
            delta32 = collections.Counter(); byte_delta = [collections.Counter() for _ in range(4)]
            examples = []
            for a in ma:
                c = byptr.get(a['ptr'])
                if c is None or a['shift'] != 0 or c['shift'] != 0 or min(a['bin_size'], c['bin_size']) < off + 4:
                    continue
                ia, ib = a['bin_offset'] + off, c['bin_offset'] + off
                if ia + 4 > len(ba) or ib + 4 > len(bb):
                    continue
                x, y = ba[ia:ia+4], bb[ib:ib+4]
                compared += 1
                if x != y:
                    changed += 1
                    delta32[(signed32(bb, ib) - signed32(ba, ia)) & 0xffffffff] += 1
                    for j in range(4): byte_delta[j][(y[j] - x[j]) & 255] += 1
                    if len(examples) < 5:
                        examples.append({'ptr':a['ptr'], 'old_hex':x.hex(), 'new_hex':y.hex(), 'old_i32':signed32(ba,ia), 'new_i32':signed32(bb,ib)})
            row['comparisons'][f'{ta}_to_{tb}'] = {
                'same_ptr_shift0_n': compared, 'changed': changed,
                'changed_fraction': changed / compared if compared else None,
                'top_u32_wrapped_deltas': [{'delta_hex':hex(k), 'count':v} for k,v in delta32.most_common(15)],
                'bytewise_wrapped_delta_top': [[{'delta':k,'count':v} for k,v in c.most_common(5)] for c in byte_delta],
                'examples': examples,
            }
        field_rows[hex(off)] = row

    # Verify selected static instructions directly from the local PE (RVA-based).
    pe = pefile.PE(str(ROOT / 'bin' / 'game_plugin.dll'))
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    static = {'image_base': hex(pe.OPTIONAL_HEADER.ImageBase), 'size_of_image': hex(pe.OPTIONAL_HEADER.SizeOfImage), 'windows': {}}
    for start, end, name in [(0x1605D50,0x1605D80,'valuation_entry'),(0x1407F89,0x1407FC1,'hysteresis_1f4_to_234')]:
        ins = []
        for i in md.disasm(pe.get_data(start, end-start), pe.OPTIONAL_HEADER.ImageBase + start):
            ins.append({'rva':hex(i.address-pe.OPTIONAL_HEADER.ImageBase),'bytes':i.bytes.hex(),'mnemonic':i.mnemonic,'op_str':i.op_str})
        static['windows'][name] = ins

    bp_path = CAP / 'live_breakpoints_passb.json'
    bp = json.loads(bp_path.read_text(encoding='utf-8'))
    bp_summary = {'source':str(bp_path.relative_to(ROOT)), 'top_keys':list(bp.keys()), 'valuation_entries':len(bp.get('valuation_0x1605d50',[])), 'payload':bp.get('valuation_0x1605d50',[]), 'dynamic_register_evidence_available':bool(bp.get('valuation_0x1605d50'))}
    trace = json.loads((CAP/'breakpoint_traces_live.json').read_text(encoding='utf-8'))
    bp_summary['trace_total_debug_events'] = trace.get('total_debug_events')
    bp_summary['trace_valuation_hits'] = trace.get('hit_counts',{}).get('valuation_0x1605D50')
    bp_summary['trace_valuation_errors'] = trace.get('hits',{}).get('valuation_0x1605D50',[])

    result = {
        'status':'PASS_EVIDENCE_AUDIT_FORMULA_AND_LIVE_ABI_NOT_CLOSED',
        'provenance':'Metrics below are calculated by this verifier from local Wave2 snapshots, breakpoint artifacts, and the local PE; no live target process was accessed.',
        'snapshots':counts, 'raw_field_audit':field_rows, 'static_disassembly':static,
        'breakpoint_artifact_audit':bp_summary,
        'conclusions':{
            'plus_1f4_is_contiguous_gbp_i32_proven':False,
            'actual_valuation_object_identity_proven':False,
            '0x1605d50_input_abi_proven':False,
            'reason':'The supplied pass-B valuation collection is empty; secondary trace records an invalid ReadProcessMemory breakpoint read and DebugActiveProcess access denied. Snapshot bytes at +0x1F4 show highly non-GBP-looking signed values and patterned temporal deltas; static +0x1407F89 proves only that another routine treats RCX as a record with +0x1F4 input and +0x234 output, not the dynamic identity of 0x1605D50 RCX.'
        },
        'next_oracle_call_spec':{
            'status':'NOT_SAFE_TO_BATCH_CALL_YET',
            'required_before_5000_calls':['validate exact callable entry and target ABI with successful native breakpoint/known-good trampoline','capture RCX/RDX/R8/R9 and stack at an actual 0x1605D50 caller; determine whether RCX is player or status/valuation subobject','validate all pointer lifetimes, required globals/context and side effects; use a disposable process or snapshot/restore','prove return value and exact output store semantics with one controlled known player'],
            'do_not_assume':['RCX is ACTUAL_PLAYER','RAX is transfer value','function is a pure leaf callable from arbitrary player pointers','status_ptr/contract_ptr are the object consumed by this function']
        },
        'all_pass':False
    }
    (OUT/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':result['status'],'snapshot_counts':counts,'offset_1f4':field_rows['0x1f4'],'bp_audit':bp_summary,'all_pass':False},ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
