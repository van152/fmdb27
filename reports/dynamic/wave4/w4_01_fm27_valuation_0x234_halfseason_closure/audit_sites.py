"""Decode listed game-logic routines. Addresses in listings are RVAs."""
import bisect
import json
import struct
from pathlib import Path

import capstone as cs
import pefile

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
SITES = tuple(int(x, 16) for x in 'af4852 cbb682 cbb7ef d26633 d57963 ee6e8d ee70be ee7247 f7eca5 116e74e 1407fbb 15d6ff2 18d988e 19319c7 1dd91d9 214aad2 316f2ed 3739815 378c3a2 38285e9 39ae378 39ae55e 4bf4367'.split())


class GameCode:
    def __init__(self, path, section):
        self.pe = pefile.PE(str(path), fast_load=True)
        self.section = next(s for s in self.pe.sections if s.Name.rstrip(b'\0') == section)
        directory = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        self.entries = sorted(struct.iter_unpack('<III', self.pe.get_data(directory.VirtualAddress, directory.Size)))
        self.starts = [e[0] for e in self.entries]
        self.md = cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)

    def bounds(self, addr):
        for entry, site in [(0x1407f20, 0x1407fbb), (0x2625970, 0x262597d)]:
            if addr == site:
                assert self.section.contains_rva(entry) and self.pe.get_data(entry - 1, 1) == b'\xcc'
                next_entry = self.starts[bisect.bisect_right(self.starts, entry)]
                code = self.pe.get_data(entry, next_entry - entry).rstrip(b'\xcc')
                assert code.endswith(b'\xc3')
                return entry, entry + len(code)
        lo, hi, _ = self.entries[bisect.bisect_right(self.starts, addr) - 1]
        assert lo <= addr < hi and self.section.contains_rva(lo) and self.section.contains_rva(hi - 1), hex(addr)
        return lo, hi

    def lines(self, addr):
        lo, hi = self.bounds(addr)
        code = self.pe.get_data(lo, hi - lo)
        rows = []
        for i in self.md.disasm(code, lo):
            rows.append((i.address, i.bytes.hex(), i.mnemonic, i.op_str))
        return rows


def audit():
    records = []
    with (OUT / 'functions.asm').open('w', encoding='utf8') as listing:
        for game, file, section, sites in [('FM27', 'game_plugin.dll', b'.xtext', (*SITES, 0x1605d50, 0x166e970, 0x31546d0, 0x159e275, 0x15ae6ca, 0x163e450, 0xf1863e, 0x1685fb0, 0x110720, 0x16721f0, 0xb24109, 0xcf0d4d, 0x18d9733, 0x316b7da, 0x27aac17, 0xee72e6)), ('FM24', 'fm24/fm.exe', b'.sdata', (0x262597d,))]:
            binary = GameCode(ROOT / 'bin' / file, section)
            seen = set()
            for site in sites:
                lo, hi = binary.bounds(site)
                rows = binary.lines(site)
                seq = [r for r in rows if r[0] <= site < r[0] + len(r[1]) // 2]
                assert len(seq) == 1, hex(site)
                end = rows[-1][0] + len(rows[-1][1]) // 2
                records.append(dict(game=game, rva=hex(site), instruction_rva=hex(seq[0][0]), start=hex(lo), end=hex(hi), bytes=seq[0][1], instruction=' '.join(seq[0][2:]), linear_decoded_bytes=end-lo, extent_bytes=hi-lo))
                if lo in seen:
                    continue
                seen.add(lo)
                listing.write(f'\n; {game} {lo:#x}..{hi:#x} exclusive\n')
                for address, raw, mnemonic, operands in rows:
                    listing.write(f'{address:08x}  {raw:<24} {mnemonic:<8} {operands}\n')
            binary.pe.close()
    return records


def rtti_names():
    binary = GameCode(ROOT / 'bin/game_plugin.dll', b'.xtext')
    pe = binary.pe
    names = {}
    for vtable, slot, target in [(0x504b6f8, 8, 0x31546d0), (0x4e10658, 0x28, 0x39add20), (0x4e1e168, 8, 0xf173e0), (0x4e893d8, None, None), (0x50eaaf8, None, None), (0x520e138, None, None)]:
        base = pe.OPTIONAL_HEADER.ImageBase
        locator = struct.unpack('<Q', pe.get_data(vtable - 8, 8))[0] - base
        _, _, _, type_desc, _, self_rva = struct.unpack('<6I', pe.get_data(locator, 24))
        assert self_rva == locator
        if slot is not None:
            assert struct.unpack('<Q', pe.get_data(vtable + slot, 8))[0] - base == target
        names[hex(vtable)] = pe.get_data(type_desc + 16, 96).split(b'\0')[0].decode('ascii')
    pe.close()
    return names


if __name__ == '__main__':
    print(json.dumps(audit(), indent=1))
