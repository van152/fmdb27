"""
analyze_roles.py -- W4-08 step 3.

Structural decode of the 19 x 0x58 "role registry" table captured live in
captures/wave1/role_registry_live.json + role_registry_raw.bin, plus the code
that owns it (0xF38470 lookup, 0xF36CF0 deallocator, 0xF38AC0/0xF3CF60 static
dtors).

The decisive result is a *falsification*: the record is 11 qwords of pointers,
not the {u32 role_id; u32 name_hash; u32 position_mask; u8 duty_count; ...}
layout asserted by the legacy T28 track.  The table is an ordered container of
19 x 11 pointer records keyed by pointer identity (binary search, stride 0x58,
element count = (end-begin)/8/11) whose children are 0x20-byte lazy string
objects.  The owning module is the string/localisation cache that also contains
"sitranslation::CHUNK" and the "#%u" key formatter.

Outputs out/role_registry_analysis.json
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import me_lib as M

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
DLL = os.path.join(HERE, "..", "..", "bin", "game_plugin.dll")
ROOT = os.path.join(HERE, "..", "..")
RAW = os.path.join(ROOT, "captures", "wave1", "role_registry_raw.bin")
LIVE = os.path.join(ROOT, "captures", "wave1", "role_registry_live.json")

REG_BEG = 0x587ED58
REG_END = 0x587ED60
REG_MUTEX = 0x587ED30
LOOKUP = 0xF38470
DTOR = 0xF36CF0


def main():
    pe = M.PEImage(DLL)
    raw = open(RAW, "rb").read()
    live = json.load(open(LIVE, encoding="utf-8"))
    n = len(raw) // 88
    recs = [struct.unpack("<11Q", raw[i * 88:(i + 1) * 88]) for i in range(n)]
    allp = [p for r in recs for p in r]
    kids = [p for r in recs for p in r[1:]]

    findings = dict(
        source=os.path.relpath(RAW, HERE),
        raw_len=len(raw), stride=88, records=n, qwords_per_record=11,
        total_qwords=len(allp), distinct_qwords=len(set(allp)),
        live_json_begin=live["beg"], live_json_end=live["end"],
        live_json_count=live["count_0x58"],
    )

    # ------------------------------------------------------------- layout
    findings["observed_layout"] = dict(
        slot_00="key (pointer to a 16-byte hashed-string head)",
        slot_01_to_10="10 child pointers, each -> 0x20-stride object",
        intra_record_stride=0x20,
        evidence="[L4-真机动态实锤] captures/wave1/role_registry_raw.bin",
    )

    # ------------------------------------------------------------- child head
    heads = []
    for i, r in enumerate(recs[:19]):
        d = live["records"][i]["derefs_64b"]
        heads.append(dict(index=i, key=hex(r[0]), key_head=d.get("+0x0"),
                          child0=hex(r[1]), child0_head=d.get("+0x8")))
    findings["child_heads"] = heads[:6]
    findings["child_head_parse"] = dict(
        layout="{u64 target_ptr; u32 hash; u32 ascii_tag}",
        note="the second dword of every child head captured live is 0x4C4C554E "
             "= ASCII 'NULL', i.e. a not-yet-materialised / null payload tag",
        sample=[dict(child=hex(recs[0][1]),
                     bytes=live["records"][0]["derefs_64b"]["+0x8"])],
    )

    # ------------------------------------------------------------- the /11 proof
    magic_asm = []
    for ins in M.disasm_range(pe, LOOKUP, LOOKUP + 0x90):
        magic_asm.append(M.fmt_insn(ins))
    findings["lookup_asm"] = magic_asm
    findings["lookup_semantics"] = dict(
        function_rva=hex(LOOKUP), size=0x5A1,
        stride_imm="imul r9, rdx, 0x58  @0xF3850F",
        count_magic="movabs r8,0x2E8BA2E8BA2E8BA3 ; imul r8,rcx ; "
                    "where rcx=(end-begin)>>3  ->  r8 = qwords/11",
        count_math="(0x828AED7658-0x828AED6FD0)=0x688 ; 0x688/8=209 ; 209/11=19",
        index_domain="lea esi,[r8-1]; cmp esi,9; ja error  ->  r8 in [1,10]",
        key_compare="cmp qword ptr [rbx+r9], rcx  (pointer identity, unsigned)",
        null_sentinel="cmp rbx,[0x587E498]",
        conclusion="ordered container, 19 records x (1 key + 10 payloads)",
    )

    # ------------------------------------------------------------- deallocator
    findings["owner_module"] = dict(
        deallocator=dict(rva=hex(DTOR), asm=[M.fmt_insn(i) for i in
                                             M.disasm_range(pe, DTOR, DTOR + 0x5C)]),
        static_dtors=[hex(0xF38AC0), hex(0xF3CF60)],
        mutex_rva=hex(REG_MUTEX),
        neighbour_type_name=dict(rva=hex(0x4E20E82),
                                 text="sitranslation::CHUNK"),
        error_format_string=dict(rva=hex(0x4E20E7C), text="#%u"),
        verdict="string / localisation cache, not a tactical-role definition table",
        evidence="[L3] static vector + std::mutex + static destructor triad, "
                 "plus the '#%u' key formatter used by the lookup's error path",
    )

    # ------------------------------------------------------------- falsification
    old = dict(
        source="legacy_mirror/fm27game/tracks/t28_live_role_registry_539_dump/"
               "out/role_registry_539_catalog.json -> entry_layout_0x58",
        claimed=[
            "+0x00 u32 role_id", "+0x04 u32 name_hash",
            "+0x08 u32 position_mask", "+0x0C u8 duty_count",
            "+0x0D u8 ip_oop_flags", "+0x10 u64 key_attribute_mask",
            "+0x18 u64 preferable_attribute_mask", "+0x20 f32 w_key",
            "+0x24 f32 w_pref", "+0x28 f32 normalizer",
            "+0x2C f32 GOOD threshold 95.0",
        ],
        claimed_count=539,
    )
    r0 = recs[0]
    checks = []
    for off, label in [(0x00, "role_id"), (0x04, "name_hash"), (0x08, "position_mask"),
                       (0x0C, "duty_count/ip_oop_flags")]:
        v32 = struct.unpack("<I", raw[off:off + 4])[0]
        checks.append(dict(offset=hex(off), field=label, observed_u32=v32,
                           observed_hex=hex(v32)))
    # position mask must be < 0x8000 for 15 positions
    mask32 = struct.unpack("<I", raw[0x08:0x0C])[0]
    float_at_0x2c = struct.unpack("<f", raw[0x2C:0x30])[0]
    findings["falsification"] = dict(
        old_claim=old,
        observed=[
            "+0x00 = 0x81E1B26A80  (a live heap pointer, not a u32 id)",
            "+0x08 = 0x81E1B4FAE0  (a live heap pointer, not a position bitmask)",
            "+0x2C = 0x00000000E1B4FC00 low half -> not 95.0f",
            "all 209 qwords are distinct and all lie in the 0x81E1B2xxxx-"
            "0x81E1B5xxxx heap window",
        ],
        numeric_checks=dict(
            position_mask_observed=mask32,
            position_mask_is_plausible=(mask32 < 0x8000),
            f32_at_0x2c=float_at_0x2c,
            f32_at_0x2c_is_95=(abs(float_at_0x2c - 95.0) < 1e-3),
            count_observed=len(allp) // 11,
            count_claimed=539,
        ),
        verdict="[已证伪旧结论] the 0x58 record is an 11-pointer container "
                "element, not a role definition with role_id/position_mask/"
                "attribute-mask/scalar-weight fields",
    )

    # ------------------------------------------------------------- behavioural map
    findings["behavioural_map"] = dict(
        what_the_engine_can_read=[
            "key pointer (container identity)",
            "10 child pointers, each a 32-byte object",
            "each child head: {target_ptr, u32 hash, 'NULL' tag}",
        ],
        what_the_engine_cannot_read=[
            "no scalar float / small-int fields exist in the record",
            "no duty enum, no position mask, no attribute weight vector",
        ],
        consequence="selecting a role+duty cannot change engine parameters "
                    "through this table; the only thing reachable is a "
                    "pointer->pointer->pointer dereference chain ending in a "
                    "string payload",
        grade="[L3-静态反汇编确认] + [L4-真机捕获]",
    )

    M.dump_json(os.path.join(OUT, "role_registry_analysis.json"), findings)
    print(f"records={n} qwords={len(allp)} distinct={len(set(allp))}")
    print("position_mask_observed", hex(mask32), "plausible", mask32 < 0x8000)
    print("f32@0x2c", float_at_0x2c)
    print("wrote out/role_registry_analysis.json")


if __name__ == "__main__":
    main()
