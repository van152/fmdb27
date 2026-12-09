# LSOP 执行器 v2：`sub_141430CE0` 逐分支静态解剖（b39）

上一期：`reports/editor_gen/LSOP_SEMANTICS.md`（b31，结论不改，本文件只追加/细化）。
证据：`reports/editor_gen/b39_evidence/disasm_141430CE0.txt` + `.json`（1,780 B / 503 指令）、
`disasm_14434BD60.txt`（lsop=5 helper）、`disasm_14474C920.txt`（目标对象 getter thunk）。
等级：**L3（静态）**。语料频率来自 `reports/editor_gen/LSOP_CENSUS.json`。

## 0. 数字

- `lsop` 频率（12 用户档 + 官方 `Stadium improvements` + CMT）：`0=1,081`、`1=15,695`、`2=0`、`3=40`、`4=0`、`5=0`。
- 另有 83,150 条普通 DBC 记录无嵌套 `nwvl.lsop`；DBC 行数 105,488，CMT 10,646，合计 116,134。
- 函数内 `lsop` 扫描：`0x141430d30` 匹配 FourCC `0x6c736f70`（LE "lsop"），条目步进 `0x10`；
  无 `lsop` 或 `>5` → default `0x141431213` 返回 0。

## 1. 分发结构

```
0x141430d30  scan records for fcc 'lsop' (stride 0x10)
0x141430fbf  cmp eax,5                       ; >5 -> 0x141431213 (ret 0)
0x141430fc8  jmp table @0x1414313bc          ; 6 entries
   0 -> 0x141430FD8   1 -> 0x141430FEC   2 -> 0x14143101C
   3 -> 0x141431048   4 -> 0x1414310D0   5 -> 0x1414310F8
```

| lsop | 入口 | 语义（静态可证） | 语料条数 |
|---:|---|---|---:|
| 0 | `0x141430FD8` | 调当前目标 getter `0x141728740`，`setne dil` → 返回"目标是否存在"；不读 `olvl` | 1,081 |
| 1 | `0x141430FEC` | 扫 `olvl` → `0x141431690`（快照键查列表，未命中返回 `-1`）→ 扫 `valu`/`id  ` → `0x14143133b` 经虚表 `+0x50` 取字段类型后按宽度写入；成功 `dil=1` | 15,695 |
| 2 | `0x14143101C` | 扫 `olvl`，缺省 `0x1414311AA` → `0x141431690` 查项 → `0x141758A00`（IAT thunk→`VCRUNTIME140!memmove`）搬移后 `[rsi+0x68]-=8`；**先置 `dil=1`**，无匹配也返回 1 | 0 |
| 3 | `0x141431048` | 清空当前列表：反向遍历 `a1[1]`，逐项经 `0x141758A00`（`memmove`）搬移并 `[rbp+0x68]-=8`；空列表 no-op 返回 1；不读 `olvl` | 40 |
| 4 | `0x1414310D0` | 扫 `olvl` → 取当前目标对象（`0x141728740`），缺目标 `dil=0`；无 `olvl` 走 `0x14143123D`；按类型写 16/32-bit（掩码 `0x200801` @ `0x141431282`） | 0 |
| 5 | `0x1414310F8` | 委托 `sub_1414313E0(a1, 0)` = `jmp 0x14434BD60` 做列表 prune，返回 1 | 0 |

## 2. 字段写入宽度（lsop=1 / 4 共用）

虚表 `+0x50` 返回字段类型四字码（LE 存储，人读反转）：

| 立即数 | 人读 | 写宽度 | 证据 |
|---|---|---|---|
| `0x43636173` | `Ccas`（Assists） | `word [r14+4]` | `0x43636173` 分支 |
| `0x43636276` | `Ccbv`（Cash） | `word` | `0x43636276` 分支 |
| `0x43636976` | `Cciv`（International Apps） | `word` | `0x43636976` 分支 |
| `0x43637776` | `Ccwv`（Wage） | `dword [r14]` | `0x43637776` 分支 |

掩码 `0x200801`（bit 0/11/21）对应 `agcC`/`lgcC`/`vgcC` 三码走 16-bit；
`entities.json` 另确认 `Ccgl`=Goals、`Ccga`=Goals+Assists、`Ccgv`=Apps。

## 3. helper 函数

- `sub_14434BD60`（624 B / 170 指令，lsop=5 路径）：检查全局门控 `0x141abd470`；`r14d`（mode）非零时反向遍历
  删除匹配项（匹配 `0x141728790`、经 `0x141758A00` 做 `memmove` 搬移、`[r13+0x68]-=8`）；`r14d==0` 走另一分支。
  lsop=5 固定传 mode 0。
- `sub_14474C920`（73 B / 25 指令）：目标 getter 尾部 thunk。读 `[rcx]`、`[rsi+0x18]`→edx、`[rcx+0x28]`→edi；
  `lea eax,[rdi-3]; cmp al,0x26; ja` → 表 `0x1418d1278` 取 word；`call 0x140ef57d0`；尾调 `jmp 0x14142a280`。
- `0x141758A00` 是 `.rdata` IAT thunk：`jmp qword ptr [0x1419486d0]`；PE 导入表将该 slot 解析为 `VCRUNTIME140.dll!memmove`。因此“erase”是上层的搬移+长度递减效果，不是此地址内含业务删除逻辑。
- `0x141431690` → `jmp 0x14434C270`（快照键查列表，未命中返回 `-1`）。
- `0x1414313E0` → `jmp 0x14434BD60`；`0x141728740` → `jmp 0x14474C920`。

## 4. 记录级 opcode（与 lsop 无关的一层）

| opcode | handler | 关键点 |
|---|---|---|
| `ADDR` | `sub_140E47030` | `0x140E47052` 比较 `ADDR`；`0x140E47514` 调 `sub_140F4AAF0` 建 relation-add |
| `COPY` | `sub_140FE2700` | `0x140FE27A2` 比较 `COPY`；`0x140FE2ABE` 调 `sub_1407EB170 → sub_1436846E0` |
| `DELE` | `sub_140FE3F20` | `0x140FE403A` 比较 `DELE`；`0x140FE43B5` 建删除状态；`0x140FE48EC–0x140FE4907` 查并反转 DELE 布尔打包 |

**DELE 的最终物理 row erase 在静态材料中未观察到**——handler 只设置删除/变更状态。

## 5. 与 b31 的差异（只追加）

1. 新增 lsop=5 具体实现（`0x14434BD60`）与 mode 参数语义；b31 只写"列表清理"。
2. 新增 `0x14474C920` 目标 getter 内部结构（`[rdi-3] ≤ 0x26` 查 `0x1418d1278` word 表）。
3. 明确 lsop=2 的"无匹配仍返回 1"提前置 `dil=1` 行为（`0x1414311xx`），即**删除失败不报错**。
4. b31 的 6 分支跳表地址、四种字段宽度、掩码 `0x200801` 与本文件一致，无冲突。

## 6. 未证

- lsop=2 / 4 / 5 的**运行期真实语义**：静态分支存在但语料 0 条，无任何真实输入形状可对照。
- lsop=3 "清空列表"作用于哪个逻辑列表（`a1[1]`）与 DBC 层的对应关系未证实。
- `0x1414E90B0`（更大的 typed change 分发）与本执行器的调用先后顺序未恢复。
- `dil` 返回值最终如何被上层转换为错误/警告未追。

## 7. 重放

```powershell
python -I scripts/editor_b39_dump.py 0x141430CE0 0x14434BD60 0x14434C270 0x14474C920
python -I scripts/editor_lsop_census.py        # -> reports/editor_gen/LSOP_CENSUS.json
```
