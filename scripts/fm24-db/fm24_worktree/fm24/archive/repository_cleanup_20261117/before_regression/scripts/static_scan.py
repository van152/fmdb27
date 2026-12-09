"""Read-only FM24 PE triage. All output stays under the analysis workspace."""
import collections
import hashlib
import json
import mmap
import re
import struct
from pathlib import Path

import capstone
import pefile

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / 'input' / 'fm.exe'
OUT = ROOT / 'reports'
OUT.mkdir(exist_ok=True)
pe = pefile.PE(str(EXE), fast_load=True)
pe.parse_data_directories(directories=[1, 6, 9, 13])
print('PE headers/imports parsed', flush=True)
base = pe.OPTIONAL_HEADER.ImageBase

def locate(offset):
    for s in pe.sections:
        if s.PointerToRawData <= offset < s.PointerToRawData + s.SizeOfRawData:
            rva = s.VirtualAddress + offset - s.PointerToRawData
            return {'section': s.Name.rstrip(b'\0').decode(errors='replace'),
                    'rva': hex(rva), 'va': hex(base + rva)}
    return {'section': 'overlay/header'}

summary = {
    'file': str(EXE), 'size': EXE.stat().st_size,
    'sha256': hashlib.file_digest(EXE.open('rb'), 'sha256').hexdigest(),
    'image_base': hex(base), 'entry_rva': hex(pe.OPTIONAL_HEADER.AddressOfEntryPoint),
    'image_size': hex(pe.OPTIONAL_HEADER.SizeOfImage),
    'sections': [], 'directories': [], 'imports': {}, 'tls': {},
    'exception_function_count': pe.OPTIONAL_HEADER.DATA_DIRECTORY[3].Size // 12,
}
for s in pe.sections:
    summary['sections'].append({
        'name': s.Name.rstrip(b'\0').decode(errors='replace'),
        'rva': hex(s.VirtualAddress), 'raw_offset': hex(s.PointerToRawData),
        'raw_size': s.SizeOfRawData, 'virtual_size': s.Misc_VirtualSize,
        'entropy': round(s.get_entropy(), 4), 'flags': hex(s.Characteristics),
        'executable': bool(s.Characteristics & 0x20000000),
    })
print('Section entropy calculated', flush=True)
for d in pe.OPTIONAL_HEADER.DATA_DIRECTORY:
    summary['directories'].append({'name': d.name, 'rva': hex(d.VirtualAddress), 'size': d.Size})
for imp in getattr(pe, 'DIRECTORY_ENTRY_IMPORT', []):
    summary['imports'][imp.dll.decode(errors='replace')] = [
        {'name': i.name.decode(errors='replace') if i.name else f'ordinal_{i.ordinal}',
         'iat_va': hex(i.address)} for i in imp.imports]
if hasattr(pe, 'DIRECTORY_ENTRY_TLS'):
    summary['tls'] = {k: hex(getattr(pe.DIRECTORY_ENTRY_TLS.struct, k))
                      for k in ['StartAddressOfRawData','EndAddressOfRawData','AddressOfIndex','AddressOfCallBacks']}
summary['warnings'] = pe.get_warnings()

hits = []
with EXE.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as buf:
    for encoding, pattern in [('ascii', rb'retir'), ('utf-16le', rb'r\x00e\x00t\x00i\x00r\x00')]:
        seen = set()
        for m in re.finditer(pattern, buf, re.IGNORECASE):
            pos = m.start()
            if encoding == 'ascii':
                lo, hi = pos, pos
                while lo > max(0, pos-600) and 32 <= buf[lo-1] <= 126: lo -= 1
                while hi < min(len(buf), pos+1200) and 32 <= buf[hi] <= 126: hi += 1
            else:
                lo, hi = pos, pos
                while lo >= 2 and lo > pos-1200 and 32 <= buf[lo-2] <= 126 and buf[lo-1] == 0: lo -= 2
                while hi+1 < len(buf) and hi < pos+2400 and 32 <= buf[hi] <= 126 and buf[hi+1] == 0: hi += 2
            if lo in seen: continue
            seen.add(lo)
            text = buf[lo:hi].decode(encoding, errors='replace')
            hits.append({'offset': hex(lo), **locate(lo), 'encoding': encoding, 'text': text})
    print(f'Found {len(hits)} retirement strings', flush=True)
    summary['protection_markers'] = {}
    for marker in [b'Denuvo', b'VMProtect', b'Themida', b'Enigma', b'SteamStub', b'UPX!', b'RSDS']:
        positions = [hex(m.start()) for m in re.finditer(re.escape(marker), buf, re.IGNORECASE)]
        summary['protection_markers'][marker.decode()] = positions[:30]
    pdbs = []
    for m in re.finditer(rb'RSDS', buf):
        end = buf.find(b'\0', m.start()+24, m.start()+1024)
        if end > 0:
            pdbs.append({'offset':hex(m.start()), 'path':buf[m.start()+24:end].decode(errors='replace')})
    summary['pdb_candidates'] = pdbs[:30]

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
entry = pe.OPTIONAL_HEADER.AddressOfEntryPoint
summary['entry_disassembly'] = [f'{i.address:016x}  {i.bytes.hex():24s} {i.mnemonic} {i.op_str}'
                                for i in md.disasm(pe.get_data(entry, 256), base+entry)]
summary['retirement_string_count'] = len(hits)
summary['retirement_strings_by_section'] = dict(collections.Counter(h['section'] for h in hits))
(OUT / 'pe_summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
(OUT / 'retirement_strings.json').write_text(json.dumps(hits, indent=2, ensure_ascii=False), encoding='utf-8')
(OUT / 'retirement_strings.tsv').write_text('offset\tva\tsection\tencoding\ttext\n' + '\n'.join(
    '\t'.join([h['offset'], h.get('va',''), h['section'], h['encoding'], h['text']]) for h in hits), encoding='utf-8')
print(json.dumps({k:summary[k] for k in ['sha256','image_base','entry_rva','exception_function_count','retirement_string_count','retirement_strings_by_section','protection_markers']}, indent=2))
print('Sections:', json.dumps(summary['sections'], indent=2))
print('Imports:', {k:len(v) for k,v in summary['imports'].items()})
print('Retirement strings (first 80):')
for h in hits[:80]: print(h.get('va',h['offset']), h['section'], repr(h['text'][:220]))
