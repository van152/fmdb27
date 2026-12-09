#!/usr/bin/env python3
"""Read NEWGEN_TEMPLATE pool from live fm.exe PID 2436 and dump raw bytes for analysis."""
import sys, struct, json
from pathlib import Path

sys.path.insert(0, str(Path(r"<fm27game>/scripts")))
sys.path.insert(0, str(Path(r"<work-root>/fmrte/fmrte2.0")))
sys.path.insert(0, str(Path(r"<work-root>/fmrte/fmrte2.0/research")))

from t25_live_broker import read_live_bytes, valid_ptr
from t25_re_toolkit import PluginToolkit

OUT = Path(r"<fm27game>/tracks/t28_newgen_template_560_and_dynamic_rep/out")
OUT.mkdir(parents=True, exist_ok=True)

PID = 2436
TEMPLATE_POOL_RVA = 0x588CFD0
PARAMETER_POOL_RVA = 0x588D080
TEMPLATE_SLOT = 296
TEMPLATE_COUNT = 560
PARAMETER_SLOT = 16

# Read pool headers
def read_rva(rva, size):
    res = read_live_bytes(rva, size, is_rva=True, pid=PID)
    if "hex" not in res:
        print(f"ERROR reading RVA 0x{rva:X}: {res}")
        return None
    return bytes.fromhex(res["hex"])

print("=== Reading NEWGEN_TEMPLATE pool header ===")
hdr = read_rva(TEMPLATE_POOL_RVA, 0x80)
if hdr:
    print(f"Header ({len(hdr)} bytes): {hdr.hex()}")
    # Parse pool header
    n, fl, cb, ce, cc, ff = struct.unpack_from("<QQQQQQ", hdr, 0)
    fc, uc, ss, cs, fcs = struct.unpack_from("<IIIII", hdr, 0x30)
    print(f"  n(first_chunk)=0x{n:X} fl=0x{fl:X}")
    print(f"  cb(chunks_beg)=0x{cb:X} ce(chunks_end)=0x{ce:X} cc(curr_chunk)=0x{cc:X} ff(first_free)=0x{ff:X}")
    print(f"  fc(free_count)={fc} uc(used_count)={uc} ss(slot_size)={ss} cs(chunk_slots)={cs} fcs(first_chunk_slots)={fcs}")

print("\n=== Reading NEWGEN_PARAMETER pool header ===")
hdr2 = read_rva(PARAMETER_POOL_RVA, 0x80)
if hdr2:
    print(f"Header ({len(hdr2)} bytes): {hdr2.hex()}")
    n, fl, cb, ce, cc, ff = struct.unpack_from("<QQQQQQ", hdr2, 0)
    fc, uc, ss, cs, fcs = struct.unpack_from("<IIIII", hdr2, 0x30)
    print(f"  n=0x{n:X} fl=0x{fl:X}")
    print(f"  cb=0x{cb:X} ce=0x{ce:X} cc=0x{cc:X} ff=0x{ff:X}")
    print(f"  fc={fc} uc={uc} ss={ss} cs={cs} fcs={fcs}")

# Read the actual template data from chunks
# The chunks are heap memory, so we read from absolute VA
print("\n=== Reading template chunk data ===")
if hdr:
    chunks_beg = cb
    chunks_end = ce
    chunk_size = chunks_end - chunks_beg
    print(f"Chunks range: 0x{chunks_beg:X} - 0x{chunks_end:X} (size=0x{chunk_size:X} = {chunk_size} bytes)")
    print(f"Expected template data: {TEMPLATE_COUNT} * {TEMPLATE_SLOT} = {TEMPLATE_COUNT * TEMPLATE_SLOT} bytes")

    # Read chunk data
    # Use read_live_bytes with VA (not RVA)
    res = read_live_bytes(chunks_beg, min(chunk_size, 16*1024*1024), is_rva=False, pid=PID)
    if "hex" in res:
        chunk_data = bytes.fromhex(res["hex"])
        print(f"Read {len(chunk_data)} bytes from chunk")
        
        # Save raw chunk data
        (OUT / "newgen_template_chunks.bin").write_bytes(chunk_data)
        print(f"Saved raw chunk data to {OUT / 'newgen_template_chunks.bin'}")
        
        # Parse first few template entries (296 bytes each)
        print("\n=== First 5 template entries (296B each) ===")
        for i in range(min(5, TEMPLATE_COUNT)):
            off = i * TEMPLATE_SLOT
            if off + TEMPLATE_SLOT > len(chunk_data):
                break
            entry = chunk_data[off:off + TEMPLATE_SLOT]
            print(f"\n--- Template[{i}] (offset 0x{off:X}) ---")
            # Print as u32 array
            u32s = struct.unpack_from(f"<{TEMPLATE_SLOT//4}I", entry, 0)
            for j in range(0, len(u32s), 8):
                chunk = u32s[j:j+8]
                hex_str = " ".join(f"{v:08X}" for v in chunk)
                print(f"  +{off + j*4:04X}: {hex_str}")
            # Print key u16 values
            print(f"  u16 fields: ", end="")
            u16s = struct.unpack_from(f"<{TEMPLATE_SLOT//2}H", entry, 0)
            print(" ".join(f"{v:04X}" for v in u16s[:20]), "...")
    else:
        print(f"ERROR reading chunks: {res}")

# Also read a sample of template entries directly from different offsets
# to see if the data is contiguous or in separate chunks
print("\n=== Checking if template data is at pool header directly ===")
# Read first 5 template slots from pool header + some offset
sample = read_rva(TEMPLATE_POOL_RVA, TEMPLATE_SLOT * 3)
if sample:
    for i in range(3):
        off = i * TEMPLATE_SLOT
        entry = sample[off:off + TEMPLATE_SLOT]
        u32s = struct.unpack_from(f"<{TEMPLATE_SLOT//4}I", entry, 0)
        print(f"\nTemplate[{i}] @ header+0x{off:X}:")
        for j in range(0, min(20, len(u32s)), 8):
            chunk = u32s[j:j+8]
            hex_str = " ".join(f"{v:08X}" for v in chunk)
            print(f"  +{off + j*4:04X}: {hex_str}")
