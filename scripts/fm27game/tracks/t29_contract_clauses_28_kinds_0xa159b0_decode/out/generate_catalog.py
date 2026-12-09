#!/usr/bin/env python3
"""Generate clauses_28_kinds_catalog.json from verify_result.json + RE evidence."""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
vr = json.loads((OUT / "verify_result.json").read_text(encoding="utf-8"))

# Jump table (0xA16A0E -> table base RVA 0x04DDBF40) index -> handler RVA (observed)
jt_handler = {
    0: "0xA16A1E", 1: "0xA16AC3", 2: "0xA16A86", 3: "0xA16AA9", 4: "0xA16A74",
    5: "0xA16AD6", 6: "0xA16AE2", 7: "0xA16ABD", 8: "0xA16AEE", 9: "0xA16A80",
    10: "0xA16AE8", 11: "0xA16A44", 12: "0xA16A7A", 13: "0xA16ADC", 14: "0xA1B6C6",
}
# kinds >=15 mostly fall to default 0xA1B690 (shared handler)

entries = []
for k in vr["clauses"]["kind_enum"]:
    kind = k["kind"]
    entries.append({
        "kind": kind,
        "frequency": k["frequency"],
        "amount_class": k["amount_class"],
        "class_reason": k["class_reason"],
        "amount_none_count": k["amount_none_count"],
        "min_amount": k["min_amount"],
        "max_amount": k["max_amount"],
        "mean_amount": k["mean_amount"],
        "median_amount": k["median_amount"],
        "domain_ok": k["domain_ok"],
        "domain_detail": k["domain_detail"],
        "name": None,
        "name_status": "UNCONFIRMED",
        "name_evidence": "no per-kind value->display-name table located in game_plugin.dll .rodata or rtti_all.txt",
        "kind_read_disasm": {
            "0xA15D83": "movzx eax, word ptr [r9 + 6] ; rol ax, 8   (kind u16 big-endian at clause+6)",
            "0xA15F29": "movzx eax, word ptr [r9 + 6] ; rol ax, 8",
            "0xA16599": "movsx  r9d,  word ptr [r9 + 6]",
        },
        "kind_jump_table_handler": jt_handler.get(kind, "0xA1B690 (default/shared)"),
    })

catalog = {
    "track": "t29_contract_clauses_28_kinds_0xa159b0_decode",
    "title": "FM27 contract clause u16 kind enum (28 kinds) - precise decode + live verification",
    "build": vr["meta"]["build"],
    "pid": vr["meta"]["pid"],
    "module": "game_plugin.dll",
    "module_base": vr["meta"]["module_base"],
    "size_of_image": vr["meta"]["size_of_image"],
    "permissions": vr["meta"]["permissions"],
    "generated": vr["meta"]["timestamp"],
    "current_date_str": vr["meta"]["current_date_str"],
    "structure": {
        "contract_clause_vector_offset": "contract + 0x68",
        "vector_layout": "(begin, end, capacity) of qword pointers",
        "entry_size": 8,
        "entry_record": "u32 amount (offset 0x00), u16 condition (offset 0x04), u16 kind (offset 0x06)",
        "kind_storage": "big-endian u16 (disasm: movzx eax, word ptr [r9+6]; rol ax, 8 @ 0xA15D83/0xA15F29)",
        "amount_none_sentinel": "0xFFFFFFFF",
        "condition_none_sentinel": "0xFFFF",
    },
    "disassembly_evidence": vr["disassembly_evidence"],
    "rtti_confirmed_clause_types": [
        "IS_SELL_ON_CLAUSE_PRESENT_IN_TRANSFER_OFFER  (sell-on / 二次转会分成)",
        "IS_LOAN_BACK_CLAUSE_PRESENT_IN_TRANSFER_OFFER  (loan-back / 回租)",
        "MIN_FEE_RELEASE_CLAUSE  (release clause min fee / 解约金-最低释放费)",
        "TRANSFER_APPEARANCE_CLAUSE  (appearance clause / 出场费)",
        "BUY_BACK_LOAN_CLAUSE  (buy-back / 买断)",
        "CONTRACT_EXTENSION_CLAUSE",
    ],
    "rtti_note": "RTTI (runtime/live_t25/rtti_all.txt) confirms the above clause TYPEs exist and the UI "
                 "handlers CLUB_TRANSFER_CLAUSES_UI_HANDLER / TRANSFER_OFFER_CLAUSE_UI_HANDLER "
                 "(@game_plugin), but no per-kind value->display-name table was located. Therefore every "
                 "kind name is UNCONFIRMED; amount_class is derived solely from live amount distribution.",
    "kind_count_observed": vr["clauses"]["kind_count_observed"],
    "total_entries_examined": vr["clauses"]["entries_examined"],
    "unique_contracts_examined": vr["clauses"]["unique_contracts_examined"],
    "kind_catalog": entries,
    "validation": vr["clauses"],
}

(OUT / "clauses_28_kinds_catalog.json").write_text(json.dumps(catalog, indent=2), encoding="utf-8")
print(f"wrote clauses_28_kinds_catalog.json ({len(entries)} kinds)")
