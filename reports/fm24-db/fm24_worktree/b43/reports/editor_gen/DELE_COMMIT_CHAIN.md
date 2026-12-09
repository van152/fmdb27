# DELE 物理提交链：已知边界与未闭环（b43）

## Verdict

`DELE` 的记录级处理链已追到 bool 值构造/访问及间接对象更新；尚未追到可确认的“删除目标行 → 提交序列化/写回”闭环。**静态材料不支持声称 DELE 已物理移除 DBC 行，也不支持声称物理移除绝不存在。** L4=0。

## VA 级链图（L3）

```text
sub_141039400 / sub_14109AD50
   └─ E8 → sub_140FE3F20（直接 caller 共 3 个 site）
        ├─ 0x140fe403a: cmp esi, 'DELE'
        │    └─ 0x140fe4040 → 0x140fe43b5
        │         分配值对象；0x140fe43be 写 byte [rbp+8] = 0
        │         → 0x140fe43d7 / 0x140fe4407 经 vtable +0x10 更新间接对象
        │         → 0x140fe4f65 公共返回
        ├─ 0x140fe48e9: 另一分支读取名为 DELE 的布尔属性
        │    └─ 0x140fe48f1 → 0x1407eb4d0 → jmp 0x143686540（VM/间接目标未定性）
        │         后续反转 al 再构造 bool；不等于上面的 DELE FourCC case
        └─ 0x140fe40a4 → 0x141758a00（此处在 DELE 分支 0x43b5 之外）
             0x141758a00 是 VCRUNTIME140!memmove 的 IAT thunk（slot 0x1419486d0），不是 erase handler
```

- `sub_140FE3F20` 的三个直接 caller site：`0x1410398b1`（`sub_141039400`）、`0x1410a48dc` 和 `0x1410a500d`（均在 `sub_14109AD50`）。caller scan 只覆盖 PE unwind 函数范围内的直接 E8，无法发现表驱动/vtable 调用。
- `sub_141039400` 的 DELE 字段分支（约 `0x14103973d–0x1410398b1`）读取 `[rdi+0x34]`、比较 `-1`，并返回布尔式结果；这是字段访问/输出构造，不是行删除提交。
- `sub_14109AD50` 是大型 FourCC/属性访问分发函数；DELE 的两个直接调用分别在 `0x1410a48dc`、`0x1410a500d`。调用上下文进入共享虚表/属性分派，未证实它们会写 DBC。
- `0x1407eb4d0` 和 `0x14103fbf0` 分别为跳板 `jmp 0x143686540`、`jmp 0x143ec6fe0`；二者无 unwind。前者直接 caller 165 个，后者 5 个。不能仅凭通用跳板归类为删除提交函数。

## 相关但不同的列表擦除路径

`sub_141430CE0` 是已恢复的 lsop 执行器，不等同于 `sub_140FE3F20` 的 DELE opcode 分支：

- `0x141430fc8–0x141430fd6` 读取 lsop 值并跳转六项表；无 lsop 或 `lsop>5` 返回失败。
- `lsop=2` 路径从 `0x14143101c` 起搜索列表项；`0x141431067` 调 `memmove`、`0x141431073` 将 `[rbp+0x68]` 长度减 8。
- `lsop=3` 路径从 `0x141431048` 起遍历列表，`0x14143106e` 调 `memmove`、`0x141431073` 同样减小向量长度。
- `0x141758a00` 在这里仍是 `memmove`，表示运行期对象内的列表元素搬移/压紧。此操作确证的是 typed value list 的内存更新，不是 DBC 外层记录删除或 AFE 文件提交。
- `sub_141430CE0` 的唯一直接 E8 caller 是 `0x1443318b4` in `sub_144331700`。`sub_144331700` 以多个 FourCC 分支后调用 lsop executor；直接 E8 caller census 为 0（可能经间接接口），没有证据将其接到 `sub_140FE3F20` 的 DELE 分支。
- 语料中 lsop=2/4/5 都为 0（`LSOP_CENSUS.json`）；静态支路不等于有真实档案样本证明。

## AFE writer 形状对照

### Editor.exe 静态 writer（L3）

`sub_14408E3B0`（`0x14408e3b0–0x14408e4bc`，268 B / 79 指令）呈现 per-member 加密信封写入：

- `0x14408e3d4` 调 `sub_1415F7F50` 生成随机材料。
- `0x14408e3d9` / `0x14408e3f3` 分别准备 16-byte key/IV 长度；`0x14408e3f0`、`0x14408e40a`、`0x14408e41c`、`0x14408e42f` 通过输出流 vtable `+0x28` 写长度、key/IV 字节。
- 随后取得加密上下文并交给流/加密辅助函数；该 writer 在直接 E8 census 中为 0 个 caller，故其到某个具体 save UI/DELE 路径的连接仍未证实。

### 本工作区 Python writer（结构对照，不是官方加载验证）

`scripts/modding_editor_fmf_write.py::build_archive` 对每个成员生成 `key=16B`、`iv=16B`，写 `struct.pack("<II",16,16) + key + iv`（40-byte envelope），使用 AES-128-CTR 加密 body；之后生成 `fmf.` Zstd 目录。它和 exe 的 writer 在 envelope 字段形状上相符。既有 round-trip 为自解密/逐字节内容校验（L1），不是 L4。

| 维度 | exe `sub_14408E3B0` | Python `build_archive` |
|---|---|---|
| 长度字段 | 两次写 16（VA `0x14408e3d9`、`0x14408e3f3`） | `<II` 两个 16 |
| key / IV | 各写 16 bytes（流 vtable `+0x28`） | `key`/`iv` 各 16 bytes |
| body | 取得加密流后写 body | AES-128-CTR |
| 与 DELE 连接 | 未证 | 不处理 DBC `DELE` 语义，只包装传入成员 |

**链路断点：**当前没有从 `sub_140FE3F20` 的 DELE 分支到 `sub_141430CE0`、DBC 外层 row collection erase、`sub_14408E3B0` 或保存调用点的静态闭链。直接 E8 scan 不能排除间接/vtable 链；不得把“未观察到”写成“确定不存在”。

## 重放（VA → 命令）

```powershell
py -V:3.12 -I scripts/editor_pe_disasm.py func 0x140fe3f20 0x141039400 0x14109ad50
py -V:3.12 -I scripts/editor_pe_disasm.py func 0x141430ce0 0x144331700 0x14408e3b0
py -V:3.12 -I scripts/editor_pe_disasm.py thunk 0x141758a00 0x1407eb4d0 0x14103fbf0
py -V:3.12 -I scripts/editor_pe_disasm.py iat VCRUNTIME140.dll:memmove
py -V:3.12 -I scripts/b43_pe_callers.py 0x140fe3f20 0x141430ce0 0x14408e3b0 0x144331700
py -V:3.12 -I scripts/editor_pe_disasm.py func 0x14408e3b0
```

`b43_pe_callers.py` 扫描 50,141 条 PE unwind 函数范围（23,571,467 字节），只统计直接 CALL immediate，不含 indirect/vtable。exe 与 junction 输入均只读；没有启动或 attach 进程。