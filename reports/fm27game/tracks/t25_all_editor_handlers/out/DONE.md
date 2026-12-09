# T25 交付摘要 — FM27 官方內建編輯器 Handler 全量普查

## 成果

已在 `tracks/t25_all_editor_handlers/out/` 完成 FM27 `game_plugin.dll` 官方內建編輯器 / Action Handler 全量靜態普查，並把 13 處新增結構偏移在實機 PID 2436 上做了只读抽样核對。

| 指標 | 數值 |
|------|------|
| RTTI 命中類 | 113 |
| 其中 `*_ACTION_UI_HANDLER_SERVER` | 111 |
| 純編輯器候選 | 2 |
| 遥测 `0x041805F0` 直接調用函數 | 20 |
| 具有 `vfunc[7]` 的 Handler | 112 / 113 |
| 提取的寫入 struct 偏移（去重） | 3,534 處 |
| 實機驗證候選欄位 | 20 處（全數可读） |
| 本輪新增並驗證通過 | 13 處（目標 ≥10 已達成） |

## 已確認 / 新增驗證的關鍵偏移（PID 2436 只读）

- `player + 0x10A` (`u16`，凍結旗標位元 0x20) — PERSON_FREEZE_ATTRIBUTES，與前置研究 `0x026A3060` 一致，已確認。
- `player + 0x56E` (`u8`，0/100) — TEAM_CHANGE_ALL_MORALE，新增，極可能為士氣/狀態欄位。
- `player + 0xBA` (`u8`，100 滿值) — TEAM_CHANGE_ALL_MORALE，新增。
- `player + 0x10` (`u16`，0) — PLAYER_REMOVE_ALL_BANS，新增。
- `player + 0x17` (`u8`，0) — PLAYER_REMOVE_ALL_INJURIES，新增。
- `player + 0x18` (`u32`，0) — PLAYER_REMOVE_ALL_UNHAPPINESS，新增。
- `player + 0x27/0x28/0x2C/0x2D` — 契約/傷病旗標位元組，新增。
- `club + 0x2E` (`u8`，0) — TEAM_CONTAINER_ALLOW_LICENSED_KITS（球衣旗標候選），新增。
- 已知欄位回歸檢查：`player + 0x08` uid、`+0xF8` 狀態塊指標、`+0x100` 家人指標、`+0x130` 球隊指標，皆可读。

## 方法

`RTTI → CompleteObjectLocator → vtable → vfunc[7]` → 反組譯 `vfunc[7]`，提取其直接呼叫的 mutator → 反組譯 mutator，提取 `mov [reg+disp32]` 寫入偏移（排除棧/RIP 基底、去重）。全程靜態只读，未附加偵錯器、未寫入記憶體。

## 未完成 / 限制

- 俱樂部財政 / 球場 / 設施 / 聲望 / 轉會禁令 / 球衣具體 RGB 欄位：未在現有 Handler 的 `vfunc[7]`→mutator 路徑中定位到可靠結構偏移，故未給出猜測偏移。
- `vfunc[7]` 僅為位置級候選；部分 Handler 的真實執行邏輯可能位於其他虛槽或下游函數，欄位歸屬物件（球員 vs 球團 vs 合約）由靜態推斷，部分需語義進一步確認。

## 產出檔案

- `REPORT.md` — 全量 Handler 清單 + 重點原語反組譯偏移與擬代碼說明
- `editor_handlers_catalog.json` — 113 類結構化目錄（類名、vtable RVA、核心函數 RVA、3,534 處字段偏移）
- `extract_handler_offsets.py` — 批量反組譯提取腳本
- `verify_handlers_live.py` + `verify_result.json` — 實機只读驗證腳本與結果（PID 2436）
- `DONE.md` — 本檔
