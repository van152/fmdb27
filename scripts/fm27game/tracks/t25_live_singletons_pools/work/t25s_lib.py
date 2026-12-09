#!/usr/bin/env python3
"""T25-S : static RTTI / vtable / global-slot resolver for game_plugin.dll (read-only mmap).

Design notes
------------
* No process memory, no debugger. Only mmap of the DLL file on disk.
* Uses the real MSVC x64 RTTI layout:
      TypeDescriptor  : vfptr(+0x00) spare(+0x08) name_ptr(+0x10) name[](+0x14)
      RTTIClassHierarchyDescriptor: sig(+0) attr(+4) numBase(+8) baseArray(+0xC)
      RTTIBaseClassArray*:  [0]=class's own CompleteObjectLocator  (extra +0x0C)
      RTTICompleteObjectLocator: sig(+0)=1 offset(+4) cdOffset(+8) pTypeDescriptor(+0xC)
                                 pClassDescriptor(+0x10) pSelf(+0x14)
* A vtable starts with qword(COL_VA) and its vfunc array follows.
"""
from __future__ import annotations

import json
import mmap
import re
import struct
from pathlib import Path

import numpy as np

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
RTTI_CACHE = Path(r"<fm27game>/runtime/live_t25/rtti_all.txt")

# Region of the plugin that holds relocatable global data (the .xdata/.sdata/.tls$
# block where every `static` singleton slot in FM27 lives, see meta.json 0x586BEE8 etc.)
GLOBAL_REGION = (0x057E8000, 0x05AEB000)


class PluginStatic:
    def __init__(self, path: Path = DLL):
        self.path = path
        self.f = open(path, "rb")
        self.mm = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        e_lfanew = struct.unpack_from("<I", self.mm, 0x3C)[0]
        nsec = struct.unpack_from("<H", self.mm, e_lfanew + 6)[0]
        optsz = struct.unpack_from("<H", self.mm, e_lfanew + 20)[0]
        opt = e_lfanew + 24
        self.image_base = struct.unpack_from("<Q", self.mm, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.mm, opt + 56)[0]
        sh = opt + optsz
        self.secs = []
        for i in range(nsec):
            o = sh + i * 40
            name = self.mm[o : o + 8].rstrip(b"\0").decode("latin1")
            vsz, va, rsz, rp = struct.unpack_from("<IIII", self.mm, o + 8)
            chars = struct.unpack_from("<I", self.mm, o + 36)[0]
            self.secs.append(dict(name=name, va=va, vsz=vsz, rp=rp, rsz=rsz, chars=chars))
        self.exec_ranges = [
            (s["va"], s["va"] + max(s["vsz"], s["rsz"])) for s in self.secs if s["chars"] & 0x20000000
        ]
        self._init_qword_index()

    # ------------------------------------------------------------------ helpers
    def close(self):
        self.mm.close()
        self.f.close()

    def rva2off(self, rva: int):
        for s in self.secs:
            if s["va"] <= rva < s["va"] + s["rsz"]:
                return s["rp"] + (rva - s["va"])
        return None

    def read_rva(self, rva: int, size: int) -> bytes:
        o = self.rva2off(rva)
        if o is None or o + size > len(self.mm):
            return b""
        return self.mm[o : o + size]

    def is_exec(self, rva: int) -> bool:
        return any(a <= rva < b for a, b in self.exec_ranges)

    def sec_of(self, rva: int):
        for s in self.secs:
            if s["va"] <= rva < s["va"] + max(s["vsz"], s["rsz"]):
                return s["name"]
        return None

    # -------------------------------------------------------- global qword index
    def _init_qword_index(self):
        """Memory-map view of the global-data region as u64 for O(1) slot lookups."""
        a, b = GLOBAL_REGION
        o = self.rva2off(a)
        self.region_va = a
        self.region = np.frombuffer(self.mm, dtype="<u8", count=(b - a) // 8, offset=o)
        self.region_u32 = np.frombuffer(self.mm, dtype="<u4", count=(b - a) // 4, offset=o)
        self.region_bytes = self.mm[o : o + (b - a)]

    def slots_holding(self, va: int):
        """All 8-byte aligned RVA slots in the global region whose value == va."""
        idx = np.nonzero(self.region == np.uint64(va))[0]
        return [self.region_va + int(i) * 8 for i in idx]

    def qword_at(self, rva: int) -> int:
        o = self.rva2off(rva)
        if o is None or o + 8 > len(self.mm):
            return 0
        return struct.unpack_from("<Q", self.mm, o)[0]

    # ----------------------------------------------------------------- RTTI ----
    def find_td(self, mangled: str):
        """Locate the TypeDescriptor RVA for a mangled class name (self-consistent check)."""
        raw = mangled.encode("latin1") + b"\x00"
        pos = self.mm.find(raw, 0)
        while pos > 0:
            td_off = pos - 16
            td_rva = None
            for s in self.secs:
                if s["rp"] <= td_off < s["rp"] + s["rsz"]:
                    td_rva = s["va"] + (td_off - s["rp"])
                    break
            if td_rva is not None:
                name_ptr = struct.unpack_from("<Q", self.mm, td_off + 16 - 8)[0]
                if name_ptr == self.image_base + td_rva + 0x10:
                    return td_rva
            pos = self.mm.find(raw, pos + 1)
        return None

    def find_cols(self, td_rva: int, limit: int = 8):
        """Find CompleteObjectLocators pointing at this TypeDescriptor (numpy, 4-byte scan)."""
        hits = []
        arr = self.region_u32
        idx = np.nonzero(arr == np.uint32(td_rva))[0]
        for i in idx:
            i = int(i)
            if i < 3:
                continue
            sig, offset, cd = (
                int(arr[i - 3]),
                int(arr[i - 2]),
                int(arr[i - 1]),
            )
            if sig != 1:
                continue
            col_rva = self.region_va + (i - 3) * 4
            p_self = int(self.region_u32[i + 2])
            if p_self != td_rva + 0:  # pSelf is a full RVA into the col itself
                # pSelf field is +0x14 from col start -> index i+2 == col+0x14
                if p_self != col_rva:
                    continue
            p_cd = int(self.region_u32[i + 1])
            hits.append({"col_rva": col_rva, "offset": offset, "cd_off": cd, "p_cd": p_cd})
            if len(hits) >= limit:
                break
        return hits

    def vtables_of_td(self, td_rva: int, max_scan=64):
        """Vtables whose COL references this TD."""
        out = []
        for col in self.find_cols(td_rva):
            col_va = self.image_base + col["col_rva"]
            for slot in self.slots_holding(col_va):
                vt_rva = slot + 8
                if vt_rva not in [v["vt_rva"] for v in out]:
                    out.append({"vt_rva": vt_rva, "col_rva": col["col_rva"], "offset": col["offset"]})
        return out

    def vfuncs_of(self, vt_rva: int, max_vfuncs: int = 48):
        arr = []
        for k in range(max_vfuncs):
            q = self.qword_at(vt_rva + k * 8)
            r = q - self.image_base
            if q and self.is_exec(r):
                arr.append(r)
            else:
                break
        return arr

    def vtable_to_rtti(self, vt_rva: int):
        col_va = self.qword_at(vt_rva - 8)
        if not col_va:
            return None
        col_rva = col_va - self.image_base
        col_off = self.rva2off(col_rva)
        if col_off is None:
            return None
        td_rva = struct.unpack_from("<I", self.mm, col_off + 12)[0]
        td_off = self.rva2off(td_rva)
        if td_off is None:
            return None
        end = self.mm.find(b"\x00", td_off + 16, td_off + 512)
        if end < 0:
            return None
        return self.mm[td_off + 16 : end].decode("latin1", errors="replace")

    # ------------------------------------------------------------- name utils --
    @staticmethod
    def demangle(mangled: str) -> str:
        """`?AVFOO@bar@@` -> `bar::FOO`. Templates kept as-is in angle brackets."""
        s = mangled
        if s.startswith("?AV") or s.startswith("?AU"):
            s = s[3:]
        elif s.startswith("?A"):
            s = s[3:]
        s = s.replace("@@", "")
        if s.endswith("@"):
            s = s[:-1]
        parts = s.split("@")
        # split off template args
        if "<" in parts[0]:
            head, rest = parts[0].split("<", 1)
            inner = parts[1:] if len(parts) > 1 else []
            return head + "<" + rest + (">" if not rest.endswith(">") else "")
        return "::".join(reversed(parts))


def load_rtti() -> list[str]:
    return RTTI_CACHE.read_text(encoding="utf-8").splitlines()


def candidate_classes(names: list[str]):
    """Select every class the task asks for: MANUAL_SINGLETON<*>, *MANAGER, *ENGINE, *SYSTEM, *SERVICE."""
    cand = {}
    rx_single = re.compile(r"^\?AV\?\$MANUAL_SINGLETON@V(.+?)@@@sicore@@$")
    rx_top = re.compile(r"^\?AV([A-Za-z0-9_]+_MANAGER|[A-Za-z0-9_]+_ENGINE|[A-Za-z0-9_]+_SYSTEM|[A-Za-z0-9_]+_SERVICE)@@$")
    for n in names:
        m = rx_single.match(n)
        if m:
            cand.setdefault(m.group(1), set()).add("MANUAL_SINGLETON")
            continue
        m = rx_top.match(n)
        if m:
            cand.setdefault(m.group(1), set()).add("engine_symbol")
    return cand


if __name__ == "__main__":
    st = PluginStatic()
    print("image_base", hex(st.image_base), "soi", hex(st.size_of_image))
    for cls in (".?AVTRAINING_MANAGER@@", ".?AVTACTICS_MANAGER@@", ".?AVRETIREMENT_MANAGER@@", ".?AVGAME_UI@game_plugin@@"):
        td = st.find_td(cls)
        print(cls, "td", hex(td) if td else None)
        if td:
            vts = st.vtables_of_td(td)
            for v in vts[:4]:
                sl = st.slots_holding(st.image_base + v["col_rva"])
                print("   vt", hex(v["vt_rva"]), "nfv", len(st.vfuncs_of(v["vt_rva"])),
                      "global_slots", [hex(s) for s in sl])
    st.close()
