#!/usr/bin/env python3
"""Read-only static/provenance and optional PID verification for T31-03.

No debugger, process suspension, memory writes, or process dumps. Live reads are
routed only through the existing t25_live_broker single-channel interface.
"""
from __future__ import annotations
import json, os, subprocess, sys
from pathlib import Path

ROOT = Path('<fm27game>')
if not ROOT.exists():
    ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'tracks/t31_tactics_ip_oop_and_match_event_bridge/out'
CATALOG = OUT / 'ip_oop_match_bridge_catalog.json'
checks = []
def add(name, ok, detail, status=None):
    checks.append({'name': name, 'passed': bool(ok), 'status': status or ('PASS' if ok else 'FAIL'), 'detail': detail})

try:
    cat = json.loads(CATALOG.read_text(encoding='utf-8'))
    add('catalog_json', True, 'catalog parses')
except Exception as e:
    cat = {}
    add('catalog_json', False, str(e))

required = [
    ROOT/'tracks/t28_tactics_roles_duties_weights_decomp/out/REPORT.md',
    ROOT/'tracks/t28_live_role_registry_539_dump/out/REPORT.md',
    ROOT/'tracks/t28_simatch_jsb_tables_full_extract/out/REPORT.md',
    ROOT/'tracks/t27_match_ai_decision_pass_shoot/out/REPORT.md',
]
for p in required:
    add('prior_evidence:'+p.name, p.is_file(), str(p))

# Validate static binary identity through the project's read-only PE toolkit.
try:
    sys.path.insert(0, str(ROOT/'scripts'))
    from t25_re_toolkit import PluginToolkit
    dll = Path('<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll')
    if not dll.exists():
        dll = Path('/z/game/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll')
    if dll.exists():
        t = PluginToolkit(dll)
        identity = {'image_base': hex(t.image_base), 'size_of_image': hex(t.size_of_image)}
        t.close()
        ok = identity['image_base'] == '0x180000000' and identity['size_of_image'] == '0x1849a000'
        add('game_plugin_pe_identity', ok, json.dumps(identity))
    else:
        add('game_plugin_pe_identity', False, 'DLL path unavailable', 'BLOCKED')
except Exception as e:
    add('game_plugin_pe_identity', False, repr(e), 'BLOCKED')

# Validate executable evidence-bounded data helpers and decoded source counts.
try:
    sys.path.insert(0, str(OUT))
    import reimpl_ip_oop_tactics as reimpl
    summary = reimpl.self_test()
    add('reimplementation_helper_self_test', True, summary)
except Exception as e:
    add('reimplementation_helper_self_test', False, repr(e))

# Live probe: broker PID explicitly specified; broker is read-only and lock-serialized.
pid = int(os.environ.get('FM27_PID', '29412'))
broker = ROOT/'scripts/t25_live_broker.py'
try:
    proc = subprocess.run([sys.executable, str(broker), '--pid', str(pid), 'read-rva', '0x586F940', '8'],
                          text=True, capture_output=True, timeout=45)
    live_ok = proc.returncode == 0
    add('live_pid_'+str(pid), live_ok, (proc.stdout + proc.stderr).strip()[:2000], 'PASS' if live_ok else 'BLOCKED')
    if live_ok:
        def broker_read(kind, address, size):
            q = subprocess.run([sys.executable, str(broker), '--pid', str(pid), kind, hex(address), str(size)],
                               text=True, capture_output=True, timeout=45)
            if q.returncode != 0:
                raise RuntimeError((q.stdout + q.stderr)[:1000])
            return bytes.fromhex(json.loads(q.stdout)['hex'])
        import struct
        bounds = broker_read('read-rva', 0x587ED58, 16)
        begin, end = struct.unpack('<QQ', bounds)
        span = end-begin
        count = span//0x58 if end >= begin and span%0x58 == 0 else -1
        add('live_role_registry_bounds', count >= 0, {'begin':hex(begin), 'end':hex(end), 'span':hex(span), 'entry_stride':0x58, 'entry_count':count})
        if count > 0:
            whole = broker_read('read-va', begin, span)
            records = [whole[i*0x58:(i+1)*0x58] for i in range(count)]
            add('live_role_registry_full_current_span', len(whole)==count*0x58 and all(len(r)==0x58 for r in records),
                {'entries_read':len(records), 'bytes_read':len(whole), 'first_entry_qwords':[hex(x) for x in struct.unpack('<11Q',records[0])]})
        manager = struct.unpack('<Q', broker_read('read-rva', 0x586F940, 8))[0]
        ip = broker_read('read-va', manager+0x118, 0x20)
        oop = broker_read('read-va', manager+0x438, 0x20)
        add('live_tactics_manager_ip_oop_regions', len(ip)==0x20 and len(oop)==0x20,
            {'manager':hex(manager), 'ip_region_hex':ip.hex(), 'oop_region_hex':oop.hex(), 'note':'readability only; field semantics not inferred'})
except Exception as e:
    add('live_pid_'+str(pid), False, repr(e), 'BLOCKED')

# This check validates that the unresolved research boundary is accurately
# disclosed in both machine-readable catalog and report. It does NOT assert the
# event enum/managed bridge has been reverse engineered.
try:
    report_text = (OUT/'REPORT.md').read_text(encoding='utf-8')
    event_state = cat.get('native', {}).get('event_state_machine', '')
    managed_state = cat.get('event_bridge', {}).get('Unity_or_IL2CPP_consumer_rvas', '')
    disclosed = ('UNRESOLVED' in event_state and 'UNRESOLVED' in managed_state
                 and '尚未提取完整枚举表' in report_text
                 and '未闭合' in report_text)
    add('event_bridge_limitations_disclosed', disclosed,
        {'native_event_state_machine':event_state, 'managed_consumer':managed_state,
         'meaning':'documentation-integrity check only; event bridge remains unverified'})
except Exception as e:
    add('event_bridge_limitations_disclosed', False, repr(e))
passed = sum(c['passed'] for c in checks)
result = {'all_pass': all(c['passed'] for c in checks), 'checks': checks,
          'summary': {'total': len(checks), 'passed': passed, 'failed': len(checks)-passed},
          'target_pid': pid, 'read_only': True,
          'verification_scope':'artifact integrity, source availability, helper tests, and requested live read checks',
          'domain_complete': False,
          'domain_completion_note':'IP/OOP formulas and full event-to-Unity state machine remain unresolved; all_pass is not a claim of research completion.'}
(OUT/'verify_result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
print(json.dumps(result, indent=2, ensure_ascii=False))
sys.exit(0 if result['all_pass'] else 1)
