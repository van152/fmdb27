# editor.exe DBC operation dispatcher evidence (IDA)

Target binary: `input/editor.exe` (read-only). IDA database: existing workspace IDB `ida/editor_merge_v2.i64` for `editor.exe`; focused analysis used `ida_focus.py --db ida/editor_merge_v2.i64 --pe input/editor.exe` and transient IDA 9.4 headless decompilation. No game/editor process was launched. Addresses below are image VAs.

## 1. `lsop` switch and key/snapshot handling

The generic list-change implementation is **`sub_141430CE0` (`0x141430CE0–0x1414313D4`)**, not the interior validation block at `0x1414EB608`. A typed-property handler `sub_144331700` calls it at **`0x1443318B4`** and returns its `eax` status at `0x1443318B9`.

- `0x141430D30` / `0x141430D36`: scan record fields for raw `posl` (`lsop`); missing field follows the zero/failure exit.
- `0x141430FBF` / `0x141430FD6`: `lsop` value switch, six cases; `cmp eax,5` at `0x141430FBF`, `ja` default at `0x141430FC2`.
- Case targets are the switch table's direct branch VAs:

| lsop | Case VA | Static behavior in `sub_141430CE0` | Key/snapshot and failure path |
|---:|---:|---|---|
| 0 | `0x141430FD8` | Existing-property/target-presence path (`sub_141728740`; returns non-null as success). It does not perform list-item field mutation in this helper; whole-property value handling is in the surrounding property executor. This matches the corpus-known “modify existing” path. | No `olvl` read in this case. Missing target returns 0. |
| 1 | `0x141430FEC` | Update one field on one existing item. Reads `olvl` at `0x141431002`, resolves the matching current item through `sub_141431690` at `0x141431145`, reads `valu` at `0x141431178`, reads field selector `id` at `0x141431313`, then writes the selected typed field (`0x14143138A` / `0x1414313A1`). | `sub_141431690` thunk → `sub_14434C270`, which scans the current collection, compares the item against the supplied snapshot, returns its index or `-1`; no matching item / null item branches to default false (`0x14143114A`, `0x141431161`). `id` is a FourCC field selector, and `olvl` is the pre-change record snapshot. |
| 2 | `0x14143101C` | Remove one item from the list. Reads `olvl`, resolves the matching item with `sub_141431690` at `0x1414311BB`, removes its pointer from the collection with the vector erase/memmove path at `0x141431228–0x141431234`. | Snapshot lookup failure or missing item branches to default false (`0x1414311C0–0x1414311D3`). **Not seen in the corpus.** |
| 3 | `0x141431048` | Clear the current list: reverse-iterates the current item view (`a1[1]`) and erases each item pointer from the underlying property vector (`0x141431067–0x141431073`). An already-empty list is a successful no-op. | The outer `(dtty,duni,prty)` identifies the list; this branch does not read `olvl` or an item selector. Return status is success (`dil=1`) after traversal. |
| 4 | `0x1414310D0` | Existing-item full-field merge/update path: reads `olvl`, obtains the current target object (`sub_141728740` at `0x141431240`), walks typed fields and writes 16-/32-bit members (`0x14143128A–0x1414312F3`, `0x14143138A–0x1414313B2`). | Requires the snapshot record and an existing target; absent target yields false at `0x1414312F5`. **Not seen in the corpus.** |
| 5 | `0x1414310F8` | Delegates collection pruning to `sub_1414313E0(a1,0)`; thunk resolves to `sub_14434BD60`. In mode 0 that helper compares each supplied item and erases matching members from the target collection. | Returns success after the helper call (`0x141431102–0x141431105`). **Not seen in the corpus.** |
| other | `0x141430FC2` → default; common return `0x141431213–0x141431227` | No case for values above 5 in this switch; default status is 0. | Unknown values fail this helper. No values >5 in corpus. |

`sub_14434C270` (`0x14434C270–0x14434C464`) is the snapshot-key lookup behind the `olvl` cases: it compares the supplied item snapshot against the current collection and returns a matching index, or `-1`. `sub_14434BD60` (`0x14434BD60–0x14434BFD0`) is the lsop=5 list-prune helper; its mode-0 branch erases matched target list members. The raw disassembly and pseudocode are retained as `target_141430ce0.c`, `target_14434c270.c`, and `target_14434bd60.c`.

## 2. `ADDR` / `COPY` / `DELE` are separate `prty` opcodes

These values are record-operation dispatch tags, not schema properties and not `lsop` values. The DBC handlers take the opcode in a property/type argument and a separately parsed `nwvl` payload.

| Opcode | VA evidence and handler behavior | Payload/key observed in the corpus | Failure/return boundary |
|---|---|---|---|
| `ADDR` | `sub_140E47030`: compare `edx,0x41444452` at **`0x140E47052`**; relation resolver `sub_140E475B0` gates the dedicated branch; when its record/policy tests pass, `0x140E47514` calls `sub_140F4AAF0` with the `ADDR` tag and parsed payload. `sub_140F4AAF0` builds/registers an internal relation-add operation; the final downstream relation commit is outside the recovered branch. | Outer owner key `(dtty,duni)`; `nwvl` relation-target tuple `(dtty,dcty,duni)`. `id=nwvl` is present in 5,301 of 5,302 DBC ADDR rows; the `工农杯` row is a real variant without the marker, so preflight allows it to be absent but validates it if present. | Resolver/policy gate can bypass the add helper; handler status is boolean. Exact final relation-store error reporting is delegated to helper/caller and was not fully named in IDA. |
| `COPY` | `sub_140FE2700`: compare `esi,0x434F5059` at **`0x140FE27A2`**; lookup/resolve through `sub_140E475B0` at `0x140FE2A98`; on a valid destination, **`0x140FE2ABE`** calls `sub_1407EB170` → `sub_1436846E0`. The latter walks source fields and copies matching fields into the destination through its field setter; fields absent from the destination are skipped. | Outer `(dtty,duni)` destination key; `nwvl` tuple `(dtty,dcty,duni)` resolves the source to copy. | Destination validation failure returns false; target resolution failure returns false; successful copy handler returns true. The nested target tuple is required. |
| `DELE` | `sub_140FE3F20`: compare `esi,0x44454C45` at **`0x140FE403A`**, branch to the delete-state path at `0x140FE43B5`; later **`0x140FE48EC–0x140FE4907`** queries the current DELE flag, inverts it, and packages the resulting boolean state. | Outer key `(dtty,duni)`; observed DBC and CMT payload is `nwvl=true`. | The inspected callback emits/updates the delete marker/state and returns its handler status. It does **not** itself show the final physical table erase; that downstream commit behavior is not recovered here. Caller must already have resolved the outer database key. |

`sub_140FE2700` also contains generic `lsop` field scans at `0x140FE2B50` and `0x140FE2E45`; these are in a separate control-flow arm. The COPY arm resolves at `0x140FE2A98`, calls the copy helper at `0x140FE2ABE`, then jumps to `0x140FE2B6D`, bypassing the scan at `0x140FE2B50`. This does not show a COPY+lsop envelope; corpus co-occurrence is zero.

As an independent opcode-tag xref, `sub_141CE4350` reads `prty` and compares the same three constants at `0x141CE444B`, `0x141CE4452`, and `0x141CE4472`; that function is an operation-counting path, not used as proof of mutation semantics. The operation-specific DBC payload shapes above are independently observed in the full corpus.

## 3. Why the requested `0x1414EB608` is not the `lsop` switch

IDA places `0x1414EB608` inside **`sub_1414E90B0` (`0x1414E90B0–0x1414EC0F4`)**, a larger typed change-validation/handler dispatch function. Its nearby checks include:

- `0x1414EB627` compares the encoded version/type word; `0x1414EB637` masks the low `0x1FF` bits and compares with 1; invalid start-date diagnostic construction begins at `0x1414EB643`.
- `0x1414EB6C0` references “Old stadium doesn't match with current entry”; the comparison failure path begins around `0x1414EB6A4` and sets the error state.
- `0x1414EB798` references “Invalid change type”.

These are useful validation/error paths but are not an `lsop` enumeration. The actual generic `lsop` switch is `sub_141430CE0`; opcode handlers are the `ADDR`/`COPY`/`DELE` branches above. The focused per-source VA/xref snapshot is in `ida_opcode_trace.json`.
