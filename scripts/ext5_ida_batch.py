"""EXT-5: batch-decompile missing readers into the ta<redacted>private IDB copy.

Sources (editor.exe 9.4 IDB copied to scratch/ext5_server_extra/fm27_editor_work.i64):
  - simple_vars chain : 0x1401495E0 0x140777D50 0x140F01BB0 0x140C41A00 0x140C41DF0
                        0x140F355F0 0x140EDFF60 0x140DCA3D0 0x140064140 0x1400644B0
                        0x1400644C0 0x1400644D0 0x1400644E0
  - extra3 CLUB chain : 0x140A6BAB0 0x1413F7410 0x1407783A0 0x140A66C10 0x140F33050
                        0x140F38450 0x1413F6EC0 0x141400F60 0x1408C24A0 0x1408C22A0
  - extra9 poly       : vtable slot 18 (offset 144) of every db:: class vtable that
                        sub_141018940 can build (incl. off_141Dxxxxx indirections).
"""
import sys

sys.path.insert(0, r'<source repo>\scripts')
import fm27_config as cfg  # noqa: E402

cfg.ensure_vendor()
sys.path.insert(0, str(cfg.IDA_LIB_DIR))

WORK = cfg.SCRATCH_DIR / 'ext5_server_extra'
OUT = WORK / 'ida'

EXPLICIT = [
    0x1401495E0, 0x140777D50, 0x140F01BB0, 0x140C41A00, 0x140C41DF0,
    0x140F355F0, 0x140EDFF60, 0x140DCA3D0, 0x140064140, 0x1400644B0,
    0x1400644C0, 0x1400644D0, 0x1400644E0,
    0x140A6BAB0, 0x1413F7410, 0x1407783A0, 0x140A66C10, 0x140F33050,
    0x140F38450, 0x1413F6EC0, 0x141400F60, 0x1408C24A0, 0x1408C22A0,
    # EED940 deep helpers + 1495E0 helpers
    0x14078EBA0, 0x141405F20, 0x140FC80F0, 0x14005BF20, 0x1401A36D0, 0x141529F20,
]
# off_XXXX vtable indirections used by sub_141018940 (object vptr = qword(off))
OFF_VTABLES = [
    0x141D54168, 0x141D4BF38, 0x141D54688, 0x141D57758, 0x141D57C58, 0x141D58258,
]


def main():
    import idapro
    if idapro.open_database(str(WORK / 'fm27_editor_work.i64'), False):
        return 2
    try:
        import ida_bytes
        import ida_funcs
        import ida_hexrays
        import idautils
        OUT.mkdir(parents=True, exist_ok=True)

        todo = {}

        def add(va, why):
            fn = ida_funcs.get_func(va)
            if fn:
                todo.setdefault(fn.start_ea, why)

        for va in EXPLICIT:
            add(va, 'explicit')
        # every db:: vtable (RTTI vf tables of the polymorphic info classes)
        n_vt = 0
        for ea, name in idautils.Names():
            if name.startswith('??_7') and '@db@@6B@' in name:
                add(ida_bytes.get_qword(ea + 144), f'slot18 {name}')
                n_vt += 1
        for off in OFF_VTABLES:
            vt = ida_bytes.get_qword(off)
            add(ida_bytes.get_qword(vt + 144), f'slot18 off_{off:X}')
            n_vt += 1
        done = 0
        for va in sorted(todo):
            path = OUT / f'{va:x}.c'
            if path.exists():
                continue
            try:
                code = str(ida_hexrays.decompile(va))
            except Exception as ex:  # noqa: BLE001
                print(f'{va:x} FAIL {ex}', flush=True)
                continue
            path.write_text(code, encoding='utf8')
            done += 1
        print(f'vtables={n_vt} targets={len(todo)} written={done}')
        return 0
    finally:
        idapro.close_database(False)


if __name__ == '__main__':
    sys.exit(main())
