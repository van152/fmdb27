#!/usr/bin/env python3
"""Read live fm.exe player objects + transfer_value for formula verification."""
import sys, struct, json, math, time
sys.path.insert(0, "<fm27game>/scripts")
import t25_live_broker as b

PTR_MIN, PTR_MAX = 0x10000, 0x7FFFFFFFFFFF

# Player field offsets (from t25 / layout)
PLAYER_VTABLE   = 0x000
PLAYER_UID      = 0x008
PLAYER_POSITION = 0x150   # u8/role
PLAYER_CA       = 0x264   # u16
PLAYER_PA       = 0x266   # i16
PLAYER_DOB      = 0x310   # u32 packed date
PLAYER_TEAM     = 0x130   # ptr
PLAYER_CONTRACT = 0x330   # ptr (plus shift)
PLAYER_VAL_WORK = 0x1F4   # i32 working transfer value (written by 0x1605D50 when -1)
PLAYER_VAL      = 0x234   # i32 final transfer_value
PLAYER_ASK      = 0x238   # i32 asking price

CONTRACT_CLAUSES= 0x68
CONTRACT_WAGE   = 0x20    # i32 weekly wage
CONTRACT_SIGNED = 0x44
CONTRACT_EXPIRES= 0x48
CONTRACT_JOINED = 0x4C
CONTRACT_TYPE   = 0xC3

def valid_ptr(p): return PTR_MIN < p < PTR_MAX

def main():
    with b.FileLock(b.LOCK_PATH):
        pid, mod, prof, mem = b.connect_fm(2436)
        base = mod.base
        try:
            pair = mem.read_bytes(base + int(prof["arrays"]["players"]), 16)
            beg, end = struct.unpack("<QQ", pair)
            cnt = (end - beg)//8
            ptrs = struct.unpack(f"<{cnt}Q", mem.read_bytes(beg, cnt*8))
            date = b.read_u32(mem, base+int(prof["current_date"])) or 0
            print(f"players={cnt} date={date} ({b.decode_fm_date(date)})")

            # sample: every k-th player up to N
            N = 2000
            step = max(1, cnt//N)
            indices = list(range(0, cnt, step))[:N]
            rows = []
            for i in indices:
                p = ptrs[i]
                if not valid_ptr(p): continue
                raw = mem.read_bytes(p, 0x438)
                if not raw or len(raw) < 0x438: continue
                vt = struct.unpack_from("<Q", raw, 0)[0]
                pos = raw[PLAYER_POSITION]
                ca = struct.unpack_from("<H", raw, PLAYER_CA)[0]
                pa = struct.unpack_from("<h", raw, PLAYER_PA)[0]
                dob = struct.unpack_from("<I", raw, PLAYER_DOB)[0]
                work = struct.unpack_from("<i", raw, PLAYER_VAL_WORK)[0]
                val = struct.unpack_from("<i", raw, PLAYER_VAL)[0]
                ask = struct.unpack_from("<i", raw, PLAYER_ASK)[0]
                # age
                year = (dob >> 16) & 0xFFFF
                doy = dob & 0x1FF
                # approximate age using current date
                cyear = (date >> 16) & 0xFFFF
                cdoy = date & 0x1FF
                age = cyear - year
                if cdoy < doy: age -= 1
                # contract
                shift = 0x160 if (base <= vt < base+mod.size and False) else 0
                cp = struct.unpack_from("<Q", raw, PLAYER_CONTRACT)[0]
                wage = 0; ctype=None; signed=0; expires=0; joined=0
                if valid_ptr(cp):
                    cr = mem.read_bytes(cp, 0xC8)
                    if cr and len(cr)>=0xC4:
                        wage = struct.unpack_from("<i", cr, CONTRACT_WAGE)[0]
                        signed = struct.unpack_from("<I", cr, CONTRACT_SIGNED)[0]
                        expires = struct.unpack_from("<I", cr, CONTRACT_EXPIRES)[0]
                        joined = struct.unpack_from("<I", cr, CONTRACT_JOINED)[0]
                        ctype = cr[CONTRACT_TYPE]
                rows.append({
                    "idx": i, "ptr": hex(p), "vt": hex(vt), "pos": pos,
                    "ca": ca, "pa": pa, "age": age, "dob": dob,
                    "work_val": work, "transfer_value": val, "asking": ask,
                    "wage": wage, "ctype": ctype, "signed": signed, "expires": expires, "joined": joined,
                })
            # save
            out = {"meta":{"count":len(rows),"player_count":cnt,"date":b.decode_fm_date(date)},"rows":rows}
            with open("<fm27game>/tracks/t27_transfer_value_0x1605d50_decomp/out/live_players.json","w") as f:
                json.dump(out, f)
            print("wrote", len(rows), "rows")
            # preview
            for r in rows[:5]:
                print(r)
        finally:
            mem.close()

if __name__=="__main__":
    main()
