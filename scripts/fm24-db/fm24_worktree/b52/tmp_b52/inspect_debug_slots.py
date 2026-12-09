from pathlib import Path
import struct
import pefile

path = Path('input/editor.exe')
raw = path.read_bytes()
pe = pefile.PE(data=raw, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
size = pe.OPTIONAL_HEADER.SizeOfImage
print('base', hex(base), 'size', hex(size), 'file', len(raw))
for section in pe.sections:
    print(section.Name.rstrip(b'\0').decode('ascii', 'replace'),
          hex(base + section.VirtualAddress), hex(section.Misc_VirtualSize),
          hex(section.PointerToRawData), hex(section.SizeOfRawData),
          hex(section.Characteristics))
for va in [0x1419486A0, 0x141948890, 0x1419488B8,
           0x1419488D0, 0x1419488D8, 0x141948900]:
    offset = pe.get_offset_from_rva(va - base)
    value = struct.unpack_from('<Q', raw, offset)[0]
    target = base + value if value < size else value
    section = next((item for item in pe.sections
                    if item.VirtualAddress <= target - base < item.VirtualAddress + max(item.Misc_VirtualSize, item.SizeOfRawData)), None) if base <= target < base + size else None
    if section is None:
        target_bytes = '-'
        section_name = 'not-image'
    else:
        section_name = section.Name.rstrip(b'\0').decode('ascii', 'replace')
        target_offset = pe.get_offset_from_rva(target - base)
        target_bytes = raw[target_offset:target_offset + 24].hex()
    print(hex(va), 'file_off', hex(offset), 'qword', hex(value),
          'base_plus_value', hex(target), 'section', section_name,
          'target_bytes', target_bytes)
