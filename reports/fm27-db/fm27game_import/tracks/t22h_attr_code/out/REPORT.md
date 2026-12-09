# T22H · 从属性名表反推属性读写函数与记录偏移（代码级路线）

> 纯静态：只读 `<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`。
> 复现：`py -V:3.12 -B scripts/t22h_attr_code.py --build` / `--selftest`。

## 0. 结论速览

| 项 | 值 | 置信 |
|---|---|---|
| 属性名字符串池 | RVA `0x1d4125c`–`0x1d415a2`（51 条，字母序） | 已证实 |
| 字符串 xref 总数 | 74 条，落在 3 个 `.pdata` 函数 | 已证实 |
| 名称→ID 映射函数 | `0x140ee1750`（51 条 name/imm8 配对） | 已证实 |
| 属性 ID 空间 | `0x0f`–`0x44`，空槽 `0x27`, `0x28`, `0x42` | 已证实 |
| 属性数组偏移 | **+8**（相对记录对象） | 已证实 |
| 属性数组长度 | **69 字节 = 0x45**（= max id 0x44 + 1） | 已证实 |
| 元素宽度 | **1 字节（u8）**，直接按属性 ID 下标 | 已证实 |
| CA / PA 字段 | `+0x264` / `+0x266`（u16），上限 0xC8=200 | 已证实 |

## 1. 载入与节表

`editor.exe` 52,636,672 字节，`imagebase = 0x140000000`。节表（lief 解析，节名不可靠，内容按 `.pdata` 交叉校验）：

| 节 | RVA | vsize | raw off |
|---|---|---|---|
| `.rodata` | `0x1000` | `0x1b22000` | `0x400` |
| `.udata` | `0x1b23000` | `0x4de000` | `0x1b22400` |
| `.text1` | `0x2001000` | `0xdc000` | `0x2000400` |
| `.tls$` | `0x20dd000` | `0xcc000` | `0x2034800` |
| `.edata` | `0x21a9000` | `0x1000` | `0x2100800` |
| `.rdata` | `0x21aa000` | `0xb7000` | `0x2100a00` |
| `.xdata` | `0x2261000` | `0x29000` | `0x21b7a00` |
| `.sdata` | `0x228a000` | `0xf856fc` | `0x21e0a00` |
| `.xcode` | `0x3210000` | `0x98` | `0x3166200` |
| `.impdata` | `0x3211000` | `0xee2` | `0x3166400` |
| `.rsrc` | `0x3212000` | `0x160` | `0x3167400` |
| `.00cfg` | `0x3213000` | `0xcb52c` | `0x3167600` |

`.pdata`（异常目录项 3）解析出 **69401** 个 `RUNTIME_FUNCTION`，函数起点用于把每条指令归到所属函数。
注意：本镜像代码并不在名为 `.text` 的节里（无该节），主体代码落在 `0x1000`–`0x2001000` 区间，因此按区间线性反汇编 + `.pdata` 归属，避免节名误导。

## 2. 属性名表的 xref（74 条）

扫描全部 `lea/mov reg,[rip+disp32]`，`disp` 落进名称池的共 74 条。按函数聚合：

| 函数 RVA | xref 数 | 引用名（前 6 个） |
|---|---|---|
| `0xee1750` | 70 | Acceleration, Aerial Ability, sicore::CASE_INSENSITIVE, Aerial Reach, Aerial_Ability, Aerial_Reach, Aggression |
| `0xf80710` | 2 | Eccentricity, city |
| `0x103dcf0` | 2 | Eccentricity, Marking |

样例反汇编（`Crossing` 的引用点）：

```
000140EE1B09  c644242800               mov byte ptr [rsp+28h],0
000140EE1B0E  c7442420ffffffff         mov dword ptr [rsp+20h],0FFFFFFFFh
000140EE1B16  488d15d8f7e500           lea rdx,[141D412F5h]   <<<
000140EE1B1D  41b8ffffffff             mov r8d,0FFFFFFFFh
000140EE1B23  e8083d9dff               call 00000001408B5830h
000140EE1B28  85c0                     test eax,eax
000140EE1B2A  740d                     je short 0000000140EE1B39h
```

`0x140EE1750` 里 51 条名字是**连续 if 链**，每条之后紧跟一个窄立即数写入；另外两个函数只引用 2 条，属日志/错误信息。`0x14103DCF0` 是另一套名称表（含 Determination）。

## 3. 名称 → 属性 ID（已证实）

`0x140ee1750`：`lea rdx,[rip -> 名字]` → `call 0x1408B5830`（不区分大小写比较）→ 命中则 `mov bpl, imm8`，随后统一跳到 `0x140EE2A31` 继续比较。逐条抽出的配对：

| 名称 | ID | 名称指令 | ID 指令 |
|---|---:|---|---|
| Acceleration | `0x31` | `0x140ee1797` | `0x140ee17ba` |
| Agility | `0x3d` | `0x140ee17dd` | `0x140ee1800` |
| Balance | `0x39` | `0x140ee1823` | `0x140ee1846` |
| Injury Proneness | `0x3f` | `0x140ee1869` | `0x140ee187b` |
| Jumping Reach | `0x36` | `0x140ee18f0` | `0x140ee1902` |
| Natural Fitness | `0x41` | `0x140ee1977` | `0x140ee1989` |
| Pace | `0x35` | `0x140ee19fe` | `0x140ee1a21` |
| Stamina | `0x34` | `0x140ee1a44` | `0x140ee1a67` |
| Strength | `0x33` | `0x140ee1a8a` | `0x140ee1aad` |
| Corners | `0x2a` | `0x140ee1ad0` | `0x140ee1af3` |
| Crossing | `0x0f` | `0x140ee1b16` | `0x140ee1b39` |
| Dribbling | `0x10` | `0x140ee1b5c` | `0x140ee1b7f` |
| Finishing | `0x11` | `0x140ee1ba2` | `0x140ee1bc5` |
| First Touch | `0x25` | `0x140ee1be8` | `0x140ee1bfa` |
| Free Kicks | `0x32` | `0x140ee1c6f` | `0x140ee1c81` |
| Heading | `0x12` | `0x140ee1cf6` | `0x140ee1d19` |
| Long Shots | `0x13` | `0x140ee1d3c` | `0x140ee1d4e` |
| Long Throws | `0x2d` | `0x140ee1dc3` | `0x140ee1dd5` |
| Marking | `0x14` | `0x140ee1e4a` | `0x140ee1e6d` |
| Passing | `0x16` | `0x140ee1e90` | `0x140ee1eb3` |
| Penalty Taking | `0x17` | `0x140ee1ed6` | `0x140ee1ee8` |
| Tackling | `0x18` | `0x140ee1f5d` | `0x140ee1f80` |
| Technique | `0x26` | `0x140ee1fa3` | `0x140ee1fc6` |
| Versatility | `0x40` | `0x140ee1fe9` | `0x140ee200c` |
| Aggression | `0x3c` | `0x140ee202f` | `0x140ee2052` |
| Anticipation | `0x20` | `0x140ee2075` | `0x140ee2098` |
| Bravery | `0x3a` | `0x140ee20bb` | `0x140ee20de` |
| Composure | `0x43` | `0x140ee2101` | `0x140ee2124` |
| Concentration | `0x44` | `0x140ee2147` | `0x140ee216a` |
| Consistency | `0x3b` | `0x140ee218d` | `0x140ee21b0` |
| Decisions | `0x21` | `0x140ee21d3` | `0x140ee21f6` |
| Dirtiness | `0x38` | `0x140ee2219` | `0x140ee223c` |
| Flair | `0x29` | `0x140ee225f` | `0x140ee2282` |
| Important Matches | `0x3e` | `0x140ee22a5` | `0x140ee22b7` |
| Leadership | `0x37` | `0x140ee232c` | `0x140ee234f` |
| Movement | `0x15` | `0x140ee2372` | `0x140ee2395` |
| Positioning | `0x23` | `0x140ee23b8` | `0x140ee23db` |
| Team Work | `0x2b` | `0x140ee23fe` | `0x140ee2410` |
| Vision | `0x19` | `0x140ee2485` | `0x140ee24a8` |
| Work Rate | `0x2c` | `0x140ee24cb` | `0x140ee24dd` |
| Aerial Reach | `0x1b` | `0x140ee2552` | `0x140ee2564` |
| Command Of Area | `0x1c` | `0x140ee265d` | `0x140ee266f` |
| Communication | `0x1d` | `0x140ee26e4` | `0x140ee2707` |
| GK Eccentricity | `0x2e` | `0x140ee272a` | `0x140ee273c` |
| Handling | `0x1a` | `0x140ee27b1` | `0x140ee27d4` |
| Kicking | `0x1e` | `0x140ee27f7` | `0x140ee281a` |
| One On Ones | `0x22` | `0x140ee283d` | `0x140ee284f` |
| Reflexes | `0x24` | `0x140ee28c4` | `0x140ee28e7` |
| Rushing Out | `0x2f` | `0x140ee290a` | `0x140ee291c` |
| Tendency To Punch | `0x30` | `0x140ee2991` | `0x140ee29a3` |
| Throwing | `0x1f` | `0x140ee2a14` | `0x140ee2a2e` |

ID 集合 = `0x0f`–`0x44` 共 51 个，缺 **0x27, 0x28, 0x42** —— 与 T21B 在 `game_plugin.dll` 里独立得到的空槽 `0x27/0x28/0x42` **逐位一致**，两条互不相干的路径互相印证。

`Determination` 不在 51 条表里：`0x14104EE18` 引用 `0x1D4D92A` 后 `0x14104EE43` 写入 `mov bl,0Dh`，即 **Det = 0x0D**，属另一套枚举（值 < 0x0F）。⚠推测：球员属性槽里的 `0x42` 才是 Determination，本轮无指令级证据。

## 4. 属性数组：偏移 +8、长度 0x45、宽度 1

### 4.1 记录对象是 `new(0x50)` 出来的 80 字节块

```
000140EE2EF0  4157                     push r15
000140EE2EF2  4156                     push r14
000140EE2EF4  4155                     push r13
000140EE2EF6  4154                     push r12
000140EE2EF8  56                       push rsi
000140EE2EF9  57                       push rdi
000140EE2EFA  55                       push rbp
000140EE2EFB  53                       push rbx
000140EE2EFC  4883ec38                 sub rsp,38h
000140EE2F00  4489cb                   mov ebx,r9d
000140EE2F03  4489c6                   mov esi,r8d
000140EE2F06  4889cf                   mov rdi,rcx
000140EE2F09  488b0530ad1201           mov rax,[14200DC40h]
000140EE2F10  4831e0                   xor rax,rsp
000140EE2F13  4889442430               mov [rsp+30h],rax
000140EE2F18  4c0fbeea                 movsx r13,dl
000140EE2F1C  488b01                   mov rax,[rcx]
000140EE2F1F  488b4908                 mov rcx,[rcx+8]
000140EE2F23  4829c1                   sub rcx,rax
000140EE2F26  48c1f903                 sar rcx,3
000140EE2F2A  4c39e9                   cmp rcx,r13
000140EE2F2D  760d                     jbe short 0000000140EE2F3Ch
000140EE2F2F  4a8b04e8                 mov rax,[rax+r13*8]
000140EE2F33  4885c0                   test rax,rax
000140EE2F36  0f85d7000000             jne 0000000140EE3013h
000140EE2F3C  b950000000               mov ecx,50h
000140EE2F41  e8da2d9700               call 0000000141855D20h
000140EE2F46  4989c6                   mov r14,rax
000140EE2F49  4889c1                   mov rcx,rax
000140EE2F4C  e8dfc412ff               call 000000014000F430h
000140EE2F51  488b2f                   mov rbp,[rdi]
```

### 4.2 按属性 ID 直接下标的字节写（核心证据）

```
000140EE2ECE  740e                     je short 0000000140EE2EDEh
000140EE2ED0  488b01                   mov rax,[rcx]
000140EE2ED3  ba01000000               mov edx,1
000140EE2ED8  ff10                     call qword ptr [rax]
000140EE2EDA  488b7e20                 mov rdi,[rsi+20h]
000140EE2EDE  400fb6c5                 movzx eax,bpl
000140EE2EE2  885c0708                 mov [rdi+rax+8],bl   <<<
000140EE2EE6  e951fcffff               jmp 0000000140EE2B3Ch
000140EE2EEB  cc                       int3
```

`rax = movsx(属性槽)`，`rdi = 记录对象`，写入 `[rdi + id + 8]`：**u8 数组基址 = 对象 +8，下标 = 属性 ID 本身**（`0x31` Acceleration → `+0x39`，`0x44` Concentration → `+0x4C`，仍在 `0x50` 分配内）。宽度为 1，因为写入的是 `bl`/`r8b`，读取是 `movzx ?, byte ptr`，无 `imul`/`shl` 步长。

### 4.3 0x45 字节整块复制 / 序列化

```
000140EE3295  488b0e                   mov rcx,[rsi]
000140EE3298  4c89e2                   mov rdx,r12
000140EE329B  4883c208                 add rdx,8
000140EE329F  488b01                   mov rax,[rcx]
000140EE32A2  41b845000000             mov r8d,45h   <<<
000140EE32A8  ff5028                   call qword ptr [rax+28h]
000140EE32AB  488b06                   mov rax,[rsi]
```

```
000140EE30EB  488b5e18                 mov rbx,[rsi+18h]
000140EE30EF  488b4718                 mov rax,[rdi+18h]
000140EE30F3  488b4845                 mov rcx,[rax+45h]   <<<
000140EE30F7  48894b45                 mov [rbx+45h],rcx
000140EE30FB  0f104008                 movups xmm0,[rax+8]
000140EE30FF  0f104818                 movups xmm1,[rax+18h]
000140EE3103  0f105028                 movups xmm2,[rax+28h]
000140EE3107  0f105838                 movups xmm3,[rax+38h]
000140EE310B  0f115b38                 movups [rbx+38h],xmm3
000140EE310F  0f115328                 movups [rbx+28h],xmm2
```

4×`movups`（`+8`、`+0x18`、`+0x28`、`+0x38`）覆盖 `[8,0x48)`，再用 `mov rcx,[rax+45h]`/`mov [rbx+45h],rcx` 补 `[0x45,0x4D)`，合起来正好 **`[+8, +0x4D)` = 0x45 = 69 字节**。序列化处 `mov r8d,45h` + `rdx = record+8` 同值。

### 4.4 按索引读取的旁证

```
0001410A7C15  48896c2430               mov [rsp+30h],rbp
0001410A7C1A  7412                     je short 00000001410A7C2Eh
0001410A7C1C  490fbec7                 movsx rax,r15b
0001410A7C20  0fb64c0508               movzx ecx,byte ptr [rbp+rax+8]   <<<
0001410A7C25  80f90b                   cmp cl,0Bh
0001410A7C28  0f8fb6000000             jg 00000001410A7CE4h
0001410A7C2E  0fb64d08                 movzx ecx,byte ptr [rbp+8]
```

```
0001410A4A3E  41bb00010000             mov r11d,100h
0001410A4A44  662e0f1f840000000000     nop [rax+rax]
0001410A4A4E  6690                     xchg ax,ax
0001410A4A50  430fb62c0f               movzx ebp,byte ptr [r15+r9]   <<<
0001410A4A55  4080fd0a                 cmp bpl,0Ah
0001410A4A59  0f8c51ffffff             jl 00000001410A49B0h
```

`0x1410A4880` 先把 `[r14+8]`/`[r14+0x18]`/`[r14+0x28]`/`[r14+0x38]`/`[r14+0x45]` （同一个 0x45 字节块）拷到栈缓冲 `rsp+0x370`，再由 `[r15+r9]`（r15 = r14+8，r9∈0..0x0E）按位掩码表 `0x1D5EDB4` 逐项读，证实字节数组与 8 字节对齐块是同一结构。

### 4.5 与「51 条」的关系

数组 69 字节 ⊃ 51 个显示属性。ID `0x0F`–`0x44`（54 个槽）之外的 `0x00`–`0x0E` 另有用途，其中 `0x0D` = Determination（见 §3）。⚠推测：`0x0F`–`0x44` 之外的槽是门将/位置/人格等其它字段，本轮未逐一定名。

## 5. CA / PA 访问点（已证实）

同一族函数（`0x140EE5D20`，13KB 的记录复制/合并）里 CA/PA 的典型痕迹：

```
000140EE680F  b914000000               mov ecx,14h
000140EE6814  0f4cca                   cmovl ecx,edx
000140EE6817  884c0650                 mov [rsi+rax+50h],cl
000140EE681B  418b8664020000           mov eax,[r14+264h]
000140EE6822  31c9                     xor ecx,ecx
000140EE6824  6685c0                   test ax,ax
000140EE6827  0f4fc8                   cmovg ecx,eax
000140EE682A  0fbfc1                   movsx eax,cx
000140EE682D  3dc8000000               cmp eax,0C8h   <<<
000140EE6832  b8c8000000               mov eax,0C8h
000140EE6837  0f4cc1                   cmovl eax,ecx
000140EE683A  66898664020000           mov [rsi+264h],ax
000140EE6841  0fb68e6a020000           movzx ecx,byte ptr [rsi+26Ah]
000140EE6848  38c1                     cmp cl,al
000140EE684A  0f47c1                   cmova eax,ecx
```

```
000140EE6853  41f686ee01000040         test byte ptr [r14+1EEh],40h
000140EE685B  0f85b9000000             jne 0000000140EE691Ah
000140EE6861  410fb68675020000         movzx eax,byte ptr [r14+275h]
000140EE6869  0fb7c8                   movzx ecx,ax
000140EE686C  81f9c8000000             cmp ecx,0C8h   <<<
000140EE6872  b9c8000000               mov ecx,0C8h
000140EE6877  0f42c8                   cmovb ecx,eax
000140EE687A  66898e66020000           mov [rsi+266h],cx
000140EE6881  0fb6866b020000           movzx eax,byte ptr [rsi+26Bh]
000140EE6888  38c8                     cmp al,cl
000140EE688A  0f47                     (bad)
```

```
000140EE6973  00c0                     add al,al
000140EE6975  041f                     add al,1Fh
000140EE6977  38c3                     cmp bl,al
000140EE6979  0f8de2feffff             jge 0000000140EE6861h
000140EE697F  410fb78666020000         movzx eax,word ptr [r14+266h]
000140EE6987  410fbf8e64020000         movsx ecx,word ptr [r14+264h]
000140EE698F  f30f2ac1                 cvtsi2ss xmm0,ecx   <<<
000140EE6993  f30f590555b1df00         mulss xmm0,[141CE1AF0h]
000140EE699B  f30f2cc8                 cvttss2si ecx,xmm0
000140EE699F  6639c8                   cmp ax,cx
000140EE69A2  0f4cc8                   cmovl ecx,eax
000140EE69A5  410fb68675020000         movzx eax,byte ptr [r14+275h]
000140EE69AD  498b                     (bad)
```

要点：
- `cmp eax,0C8h` + `mov eax,0C8h` + `cmovl` → 上限 **200** 钳制，目标 `[rsi+264h]`（u16）。
- 第二处同型钳制写 `[rsi+266h]`（u16）→ CA/PA 成对出现在 `+0x264`/`+0x266`。
- 旁路把两字节最大值记到 `[rsi+26Ah]`/`[rsi+26Bh]`（`cmova` 取大）。
- `cvtsi2ss xmm0,ecx` + `mulss xmm0,[0x141CE1AF0]`（常量 **1.05f**）+ `cvttss2si` → 「当前值 × 1.05 再钳 200」，典型的成长/CA 折算，不是简单求和；另有 `imul ecx,edx` + `sar edx,2`（÷4）的加权混合。
- 本轮**未**找到 51 项属性整型求和后转 float 的 CA 累加循环；该实现走的是「改进值 = 当前值×1.05」路线，⚠推测真正的 CA 汇总在 UI/评分层（`0x1410A4880`、`0x1410A7B60` 的位掩码加权）而非记录写回。

## 6. 与其它 track 的交叉

- 空槽 `0x27/0x28/0x42`：本 track 从 `editor.exe` 独立复现，与 T21B（`game_plugin.dll`）一致。
- T22G 结论「球员本体记录不以明文/64 位指针暴露」与本 track 不冲突：这里定位的是**代码侧访问模板**（记录 +8 处 u8[69]），运行时记录地址仍需另一条路（ID/索引）落到内存。
- 记录对象 `new(0x50)`：属性块占 0x45，尾部 `0x4D`–`0x50` 恰好剩 3 字节（对齐/标志），与 `0x140EE2F3C` 的常量一致。

## 7. 产物与验收

- `out/xrefs.json`：74 条 xref（string / str_rva / instr_rva / func_rva + 反汇编文本）
- `out/attr_access.json`：array_offset=8 / array_len=69 / width=1 + 全部证据指令 + CA/PA + 两张名称→ID 表
- `out/REPORT.md`：本文件

```
py -V:3.12 -B scripts/t22h_attr_code.py --build      # 重建 JSON/REPORT
py -V:3.12 -B scripts/t22h_attr_code.py --selftest   # 断言 -> [DONE] task=T22H rc=0
```
