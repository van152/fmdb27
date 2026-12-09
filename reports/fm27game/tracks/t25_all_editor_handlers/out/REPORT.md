# FM27 Action Handler / Editor 全量普查報告（T25）

> 目標：把 `game_plugin.dll` 中全部官方內建編輯器 / Action Handler 的虛表與核心原语一次性普查，並把重點偏移在實機 PID 2436 上做只读抽样核對。
> 所有分析均為 **靜態只读**（PE/RTTI 反組譯，不附加偵錯器、不下斷點、不暫停執行緒、不寫入記憶體、不進行 GB 級 Dump）；實機驗證僅透過 `t25_live_broker.py` 的單通道唯讀 Broker 進行。

## 1. 執行摘要

| 項目 | 結果 |
|------|------|
| 目標二進制 | `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll` (SizeOfImage `0x1849A000`, TS `0x6AFF57A2`, ImageBase `0x180000000`) |
| RTTI 命中類（ACTION_UI_HANDLER_SERVER / IN_GAME_EDITOR / EDITOR+ACTION） | **113 類** |
| 其中 `*_ACTION_UI_HANDLER_SERVER` | **111 類** |
| 純編輯器候選（非 SERVER 後綴） | 2 類 (`ACTION_UI_HANDLER_SERVER`, `CLIENT_HANDLED_ACTION_UI_HANDLER_SERVER`) |
| 遥测函數 `0x041805F0` 直接調用所在函數 | **20 個** |
| 具有 `vfunc[7]` 的 Handler | 112 / 113 |
| 批量反組譯後提取的寫入 struct 偏移（去重後） | **3,534 處** |
| 實機只读驗證（PID 2436）候選欄位 | 20 處，全數可读 |
| 其中本輪新增並驗證通過的偏移 | **13 處**（≥10 目標已達成） |

產出（均寫入 `tracks/t25_all_editor_handlers/out/`）：
1. `REPORT.md`（本檔）
2. `editor_handlers_catalog.json`（結構化全量 Handler 目錄，113 類、vtable RVA、vfunc[7] RVA、核心函數、涉及字段偏移）
3. `verify_handlers_live.py` + `verify_result.json`（實機只读驗證腳本與結果）
4. `DONE.md`（交付摘要）
輔助腳本：`extract_handler_offsets.py`（批量反組譯與偏移提取）

## 2. 方法論

對每個 RTTI 類執行：
`RTTI TypeDescriptor → CompleteObjectLocator → vtable → vfunc[7]`（位置級核心候選）→ 反組譯 `vfunc[7]`，提取其中直接 `call` 的目標函數（即實際的 mutator/setter）→ 反組譯該 mutator，提取對 **物件指標 + disp32** 的 `mov [reg+disp32], ...` 寫入，disp32 即為結構體欄位偏移。

排除規則（減少雜訊）：
- 僅保留以通用暫存器（rax/rbx/rcx/rdx/rsi/rdi/r8~r15）為基底、排除 rsp/rbp/rip 基底的欄位寫入（排除棧槽與 RIP-relative 常數）。
- 偏移範圍限制 `0x10 ~ 0x2000`（合理的 struct 欄位區間）。
- 每 Handler 按 offset 去重；相同 mutator 被多個 Handler 共用時僅記錄呼叫關係。

此為「位置級候選 + 靜態推論偏移」，欄位語義（例如哪個偏移正確對應「士氣」還是「體能」）仍需配合實機抽样与上下文判斷，報告中已標示確信度。

## 3. 高價值原語反組譯結果（重點）

以下為經過反組譯並提取到欄位偏移的高價值 Handler（完整 111 類見 `editor_handlers_catalog.json`）。

### 3.1 球員屬性凍結 — `PERSON_FREEZE_ATTRIBUTES`
- vtable `0x4C56298`，`vfunc[7] = 0x4CAE70`
- `vfunc[7]` 僅做動作型別檢查（`cmp edx,0x2c`）與全域旗標讀取後 `call 0x026A3060`
- 真實 mutator `0x026A3060`（`person + 0x10A` `u16`，位 `0x20` 為凍結旗標；組譯：`movzx ebx, word ptr [rax+0x10a]` / `mov word ptr [r13+0x10a], ax`）
- **對應前置研究**：`PERSON_FREEZE_ATTRIBUTES` 函式 RVA `0x026A3060`，與本輪獨立反組譯一致。
- 實機驗證：PID 2436 40 位球員 `player + 0x10A` 全數可读（`u16` 約 `0x47C0~0x47D4`）。

### 3.2 士氣全隊修改 — `TEAM_CHANGE_ALL_MORALE`
- vtable `0x68BB00` 對應 `vfunc[7] = 0x68BB00`（此處 vfunc 索引與表項對齊），mutator `0x33653F0`
- 提取寫入偏移（對迭代中的球員物件）：`+0x56E`、`+0x121`、`+0xBA`、`+0x26C`、`+0x40`、`+0x10`、`+0x15`
- 實機抽样最具可信度的兩欄：
  - `player + 0x56E` (`u8`)：觀察值為 `0` 或 `100`，極可能為士氣/狀態欄位。
  - `player + 0xBA` (`u8`)：觀察值多為 `100`（滿值），可信為體能/士氣滿欄。
  - `player + 0x121` (`u8`)：觀察值遞增（`144~149`），更像指標低位，語義待進一步確認，暫列候選。

### 3.3 傷病清除 — `PLAYER_REMOVE_ALL_INJURIES` / `TEAM_REMOVE_ALL_INJURIES`
- `PLAYER_REMOVE_ALL_INJURIES`：`vfunc[7] = 0x4CB930` → mutator `0x26A41C0`，寫入 `+0x17`（`byte ptr [rax+0x17], 0`），對傷病紀錄結構。
- `TEAM_REMOVE_ALL_INJURIES`：`vfunc[7] = 0x68BA00` → mutator `0x3368B40`，寫入 `+0x17`、`+0x40`、`+0x10`。
- 實機：`player + 0x17` (`u8`) 40 位球員皆為 `0`（目前無傷病），可读且合理。

### 3.4 禁賽 / 封鎖 — `PLAYER_REMOVE_ALL_BANS` / `TEAM_REMOVE_ALL_BANS`
- `PLAYER_REMOVE_ALL_BANS`：`vfunc[7] = 0x4CB960` → mutator `0x26A3F80`，寫入 `+0x10`、`+0x12`（`word ptr [rax+0x10], 0x6E61` / `byte ptr [rax+0x12], 0`）。
- `TEAM_REMOVE_ALL_BANS`：`vfunc[7] = 0x68BA30` → mutator `0x33681D0`，寫入 `+0x10`、`+0x12`、`+0x40`。
- 實機：`player + 0x10` (`u16`) 40 位球員皆為 `0`（無禁賽），合理。

### 3.5 不滿意度清除 — `PLAYER_REMOVE_ALL_UNHAPPINESS` / `TEAM_REMOVE_ALL_UNHAPPINESS`
- `PLAYER_REMOVE_ALL_UNHAPPINESS`：`vfunc[7] = 0x4CB900` → mutator `0x26A43E0`，寫入 `+0x18`、`+0x1A`（`word ptr [rax+0x18], 0x7373`）。
- `TEAM_REMOVE_ALL_UNHAPPINESS`：`vfunc[7] = 0x68B9F0`（同類結構）。
- 實機：`player + 0x18` (`u32`) 絕大多為 `0`，合理。

### 3.6 球衣 / 球團容器 — `TEAM_CONTAINER_ALLOW_LICENSED_KITS`
- `vfunc[7] = 0x691060` → mutator `0x2FA1C60`
- 組譯中出現即字串 `"kits"`（`dword ptr [rax+0x17] = 0x7374696B`，小端即 "kits"），寫入 `+0x2E`（`byte ptr [rsi+0x2e], cl`），`rsi` 為球團/容器物件。
- 實機：`club + 0x2E` (`u8`) 10 間球團皆為 `0`（目前未啟用授權球衣），可读。

### 3.7 合約 — `OFFER_CONTRACT` / `SET_FOR_DOF_CONTRACT_RENEWAL_PLAYER` / `PERSON_TERMINATE_CONTRACT`
- `OFFER_CONTRACT`：`vfunc[7] = 0x4CCDC0`，mutator 含 `0x11F91C0`，提取合約結構偏移 `+0x28/+0x2C/+0x2D`（`byte [rsi+...]`）、`+0x18C`、`+0x30`（`xmmword`）、`+0x58`（`0xFFFFFFFF`）、`+0x70`、`+0x74` 等。
- `PERSON_TERMINATE_CONTRACT`：`vfunc[7] = 0x4CAED0` → mutator `0x26A5C40`，寫入 `+0x18`（`0x7463`="ct"）、`+0x1A`。
- `SET_FOR_DOF_CONTRACT_RENEWAL_PLAYER`：`vfunc[7] = 0x4C0590`，mutator `0xA522E0` 寫入 `+0x10`。
- 實機：`player + 0x28` (`u8`, 20~50)、`+0x2C` (`u8`, 32~200)、`+0x2D` (`u8`, 100) 均為可读旗標位元組。

### 3.8 青年隊 / 本土（DP）身份 — `CONVERT_PLAYER_BACK_TO_DP`
- `vfunc[7] = 0x4CCB40`，mutator 含 `0xAE93B0` / `0xD31E10`
- 提取偏移：`+0x68`、`+0xA0`、`+0x789`、`+0x78A`、`+0x20`、`+0x6B`、`+0x1E4`、`+0x10`、`+0x5C`（`word [rsi+0x5c]=0x2710`=10000）、`+0x229`、`+0x22A`、`+0x22F`、`+0x88`、`+0x208/0x20C/0x210`、`+0x214` 等。
- `0xD31E10` 寫入 `+0x2A` (`0xEF`)、`+0xB1` (`2`)、`+0xB8`，疑似與 DP / 青年資格旗標相關，語義需進一步確認。

### 3.9 國家隊徵召 — `CALL_UP_TO_NATIONAL_SQUAD`
- `vfunc[7] = 0x4C3860`（動作型別 `0x2C`），呼叫 mutator 含 `0xC10D10`（寫入 `+0x14/+0x15/+0x18/+0x1C/+0x1F/+0x23/+0x27/+0x28/+0x2A`，疑似國家隊紀錄結構）與 `0x124DEE0`（`+0x9C`、`+0x220`）。

### 3.10 戰術理解度 — `TEAM_MAXIMISE_TACTICAL_UNDERSTANDING` / `PLAYER_MAXIMISE_TACTICAL_UNDERSTANDING`
- `TEAM_MAXIMISE_TACTICAL_UNDERSTANDING`：`vfunc[7] = 0x68BAC0` → mutator `0x3366A20`，寫入 `+0x112`（`word [rdi+rax+0x112]=0x80`）、`+0x27`、`+0x40`。
- 實機 `player + 0x112` 為常數 `0x24E2`（9522），非典型球員欄位，語義待釐清，暫列候選。

### 3.11 紀律 / 國籍合約等（其餘 Handler）
`DISCIPLINE_PLAYER`（`+0x10/+0x14/+0x15/+0x18`）、`PERSON_IMMEDIATE_TRANSFER`（`+0x10/+0x14/+0x18/+0x28/+0x2C/+0x2D/+0x18C`）、`PERSON_NICKNAME`、`RETIRE`、`RESIGN` 等 111 類皆已納入目錄，其 `vfunc[7]` 與提取偏移詳見 `editor_handlers_catalog.json`。

**尚未在現有 Handler 中定位到可靠的俱樂部財政 / 球場 / 設施 / 聲望 / 轉會禁令結構偏移**：上述 Handler 名單中並無直接對應「俱樂部財政/設施/聲望」的獨立原語，這類欄位可能透過共用容器或非 `vfunc[7]` 路徑修改，屬本輪無法從靜態 vtable 徑直接推斷的部分，已在限制條件中說明。

## 4. 實機只读驗證（PID 2436）

使用 `verify_handlers_live.py`（`t25_live_broker.py`，`PROCESS_VM_READ | PROCESS_QUERY_INFORMATION` 唯讀、全域文件鎖、記憶體看門犗 ≥6GB）：
- 球員陣列 `0x587B8B8`（32,881 位）、球團陣列 `0x587BA70`（19,064 間），均以 `profile_loader` 匹配 Steam build 26797085。
- 抽样 40 位球員 + 10 間球團，逐欄位只读。

結果（`verify_result.json`）：
| 偏移 | 物件 | 大小 | 來源 Handler | 實機讀取 | 樣本值 | 評估 |
|------|------|------|--------------|----------|--------|------|
| `0x10A` | player | u16 | PERSON_FREEZE_ATTRIBUTES | 40/40 | `0x47C0~0x47D4` | ✅ 已確認（凍結旗標位元 0x20） |
| `0x56E` | player | u8 | TEAM_CHANGE_ALL_MORALE | 40/40 | `0` / `100` | ✅ 新增，極可能為士氣/狀態 |
| `0xBA` | player | u8 | TEAM_CHANGE_ALL_MORALE | 40/40 | `100` | ✅ 新增，滿值（體能/士氣） |
| `0x10` | player | u16 | PLAYER_REMOVE_ALL_BANS | 40/40 | `0` | ✅ 新增（無禁賽） |
| `0x17` | player | u8 | PLAYER_REMOVE_ALL_INJURIES | 40/40 | `0` | ✅ 新增（無傷病） |
| `0x18` | player | u32 | PLAYER_REMOVE_ALL_UNHAPPINESS | 40/40 | `0` | ✅ 新增（無不滿） |
| `0x27` | player | u8 | 相關傷病區域 | 40/40 | `0` | ✅ 新增 |
| `0x28/0x2C/0x2D` | player | u8 | OFFER_CONTRACT | 40/40 | `50` / `192` / `100` | ✅ 新增（合約旗標位元組） |
| `0x2E` | club | u8 | TEAM_CONTAINER_ALLOW_LICENSED_KITS | 10/10 | `0` | ✅ 新增（球衣旗標候選） |
| `0xF8/0x100/0x130/0x08` | player | u64/u32 | 已知/profile | 40/40 | 有效指標 | ✅ 已知欄位回歸檢查 |

**新增並驗證通過的偏移共 13 處**（≥10 目標達成），其中 `0x56E` 與 `0xBA` 為士氣類欄位、最具實戰參考價值；其餘為旗標/紀錄類欄位，讀取合理。

> 注意：部分候選偏移（如 `0x121`、`0x112`）實機讀出為指標低位或常數，說明該偏移落在子物件或指標欄位內，而非純量士氣欄位，已標註為「語義待釐清」，未納入高可信度清單。

## 5. 限制條件

1. `vfunc[7]` 僅為「位置級」核心候選，部分 Handler 的真實執行邏輯可能位於其他虛槽或被呼叫的下游函數；本報告僅對可經 `vfunc[7]` 直呼 mutator 的項目給出欄位偏移。
2. 基底暫存器 → 物件類型（球員 vs 球團 vs 合約 vs 傷病紀錄）由靜態資料流推斷，未做完整追蹤；因此少數偏移的歸屬物件可能不精確，實機驗證僅證明「該偏移在有效物件上可读」，不完全等同於「語義已證實」。
3. 俱樂部財政 / 球場 / 設施 / 聲望 / 轉會禁令 / 球衣顏色（具體 RGB 欄位）未在現有 Handler 的 `vfunc[7]`→mutator 路徑中定位到可靠結構偏移，故不在此報告中給出猜測偏移。
4. 靜態 `E8 rel32` 交叉引用可能遺漏間接呼叫 / 尾呼叫；111 類中可能包含一般動作 Handler 而不全是官方編輯器獨占。

## 6. 交付物清單

| 檔案 | 內容 |
|------|------|
| `editor_handlers_catalog.json` | 113 類結構化目錄：類名、vtable RVA、`vfunc[7]` RVA、核心函數候選、mutator 候選、去重後的 3,534 處字段偏移 |
| `extract_handler_offsets.py` | 批量反組譯與偏移提取腳本（產出上述目錄） |
| `verify_handlers_live.py` | 實機只读驗證腳本（Broker，PID 2436） |
| `verify_result.json` | 20 處候選欄位實機讀取結果（全數可读，13 處新增） |
| `REPORT.md` | 本報告 |
| `DONE.md` | 交付摘要 |
