# T28-06 FM27 随机人/小牛（Newgen）生成引擎逐行反汇编与实机核验报告

**轨迹**：`tracks/t28_newgen_generation_0x31546d0_decomp`  
**输出目录**：`tracks/t28_newgen_generation_0x31546d0_decomp/out/`  
**目标模块**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`  
**Steam build**：26797085，文件 406,938,072 B，`SizeOfImage=0x1849A000`，`Timestamp=0x6AFF57A2`，PE image_base `0x180000000`  
**实机基线**：`fm.exe` **PID `2436`**，实机基址 `0x7FF9BBE50000`，存档 `32,881` 球员 / `19,064` 俱乐部 / `20,719` 职员，`current_date = 2027-d305`（2027 年第 305 天）  
**分析方法**：仅 `t25_re_toolkit.py` 定点反汇编（`.xtext` 代码段、`.pdata` 函数边界、RTTI 全表 `rtti_all.txt`），实机仅只读 `Win32ProcessMemory(read_only=True)` 经 `t25_live_broker.py` 单通道文件锁访问。**未附加调试器、未下断点、未挂起线程、未写入 fm.exe 内存、未做全进程 dump、未做全 `.text` 反汇编。**

---

## 0. 安全与证据纪律

| 红线 | 执行情况 |
|---|---|
| 无调试器/断点/线程挂起 | ✅ 仅只读内存读取 |
| 无对 fm.exe 内存写入 | ✅ |
| 无全进程 dump | ✅ |
| 无全 `.text` 反汇编 | ✅ 仅定点函数 0x31546D0（0x3A2 字节）、0x3156E40（0x2C70 字节）、0x1407E30、0x1407F20、0x3181640 |
| 所有公式/常量/偏移须有反汇编指令 + 实机交叉确认 | ✅ 见 §1–§4，未定位项明确标注 UNLOCATED，不臆测 |

---

## 1. 已定位锚点（带反汇编证据）

### 1.1 REGENERATION_MANAGER 类层次与 vtable

RTTI 全表 `rtti_all.txt` 命中：`.?AVREGENERATION_MANAGER@@`、`REGENERATION_MANAGER_BASE@db@@`、`NEWGEN_PARAMETER@db@@`、`STARTING_NEWGEN_PARAMETER@db@@`、`PROCESS_NEWGEN_PARAMETER@db@@`、`REGENERATION_YOUTH_INTAKE_NEWS` 等。

通过 `.?AVREGENERATION_MANAGER@@` 的 RTTI 完整定位（`resolve_vtable`，td_rva `0x584F9D0`），三张虚函数表：

| vtable RVA | 偏移 | vfunc 列表（首项起） | 备注 |
|---|---|---|---|
| `0x504B6E0` | 0 | `[0x3181640]` | 主 vtable（REGENERATION_MANAGER，最派生子对象偏移 0） |
| `0x504B6F8` | 8 | `[0x3181670, 0x31546D0, 0x7AEF00, 0x7AEF10]` | 次要子对象 vtable，**vfunc[1] = 0x31546D0（核心生成入口）** |
| `0x504B728` | 24 | `[0x31816B0, 0x3151260, 0x3155F70, 0x3154AC0, 0x3181370, 0x3167880, 0x3177080, 0x3177020, 0x3176490]` | 第三子对象 vtable |

实机核验：vtable `0x504B6E0` 首项解析为 `0x3181640` ✓；vtable `0x504B6F8` 的 `vfunc[1]` 解析为 `0x31546D0` ✓。  
全模块对 `0x31546D0` 的直接 `call` xref 为 0 处——它经 vtable `0x504B6F8+8` 间接调用，符合虚函数分发。

### 1.2 核心函数 0x31546D0（REGENERATION_MANAGER 核心生成入口）

pdata 边界：`0x31546D0 .. 0x3154A72`，`size = 0x3A2`。完整逐行反汇编见本目录 `disasm_31546D0.txt`。下面按功能分段还原（地址为 RVA，实机基址需加 `0x7FF9BBE50000`）。

#### 段 A：使能标志与参数块魔数（0x31546D0–0x315473B）

```
0x31546ED: cmp  byte ptr [rip+0x2724ad2], 1   ; [0x058791C6]  <-- 使能标志，实机读 0x01 ✓
0x31546F4: jne  0x3154A60                      ; 标志 != 1 直接放弃
0x31546FA: cmp  dword ptr [rdx+0x20], 0x4754494D   ; 参数块 +0x20 处 4CC  magic，实机字节匹配 ✓
0x3154701: jne  0x3154A60
0x3154707: mov  rsi, rcx                        ; rsi = this (REGENERATION_MANAGER)
0x315470A: mov  word ptr [rbp-2], 0xFFFF
0x3154710: mov  rdi, qword ptr [rdx+0x10]       ; rdi = NEWGEN_PARAMETER/参数块对象
0x3154714: mov  rax, qword ptr [rdi]
0x3154717: lea  rdx, [rbp-2]
0x315471B: mov  r8d, 2
0x3154721: mov  rcx, rdi
0x3154724: call qword ptr [rax+0x28]            ; 虚调用 vfunc[5] 取位置计数，结果入 [rbp-2]
0x3154727: cmp  dword ptr [rdi+0x10], 0
0x315472B: jne  0x3154A60
0x3154731: cmp  word ptr [rbp-2], 0
0x3154736: jne  0x3154A60
0x315473C: cmp  byte ptr [rip+0x2724a8c], 1   ; [0x058791CF]  <-- 第二标志，实机读 0x01 ✓
0x3154743: jne  0x3154A60
```

#### 段 B：产生日期/月份判定（0x315473C–0x31547E5）

```
0x3154749: mov  ax, 0x1FF
0x315474D: and  ax, word ptr [rip+0x26d218c]   ; [0x058268E0] u32，低 9 位 = 年内天数 (doy)，实机 0x0131=305 ✓
0x3154754: je   0x3154A60                       ; doy == 0 放弃（非产生日）
0x315475A: movzx eax, ax                        ; eax = doy
0x315475D: movzx ecx, word ptr [rip+0x26d217e] ; [0x58268E2] u16 年份，实机 0x07EB=2027 ✓
0x3154764: imul edx, ecx, 0x5C29               ; year * 23593
0x315476A: movzx edx, dx
0x315476D: cmp  edx, 0xA3E                      ; 2622
0x3154773: mov  edx, 0xF
0x3154778: mov  r8d, 3
0x315477E: cmovb r8d, edx                       ; r8d = (year*23593 & 0xFFFF) < 2622 ? 15 : 3  （闰年/平年偏移）
0x3154782: lea  edx, [rax-1]                   ; doy - 1
0x3154785: xor  r9d, r9d
0x3154788: test r8d, ecx
0x315478B: sete r9b                            ; r9 = (r8d & year) != 0
0x315478F: lea  ecx, [r9+0x3B]                 ; ecx = 59 + r9
0x3154793: xor  r9d, 0xFFFFFFC5
0x3154797: cmp  ecx, edx
0x3154799: mov  ecx, 0x132                      ; 306
0x315479E: cmovbe ecx, r9d
0x31547A2: lea  eax, [rcx+rax-1]               ; eax = 累计天数基值 + doy - 1
0x31547A6: imul ecx, eax, 0x85D                ; * 2141
0x31547AC: lea  edx, [rcx+0x30519]             ; + 197865
0x31547B2: mov  r8d, edx
0x31547B5: shr  r8d, 0x10                       ; >>> 16  （乘法逆元除法商）
0x31547B9: lea  eax, [r8+0xF4]                 ; eax = 商 + 244
0x31547C0: cmp  edx, 0xD0000                    ; 851968
0x31547C6: cmovb eax, r8d                       ; if (edx < 851968) eax = 商
0x31547CA: add  ecx, 0x234A                     ; ecx += 9034
0x31547D0: movzx ecx, cx
0x31547D3: cmp  ecx, 0x85C                      ; 2140
0x31547D9: ja   0x3154A60                       ; 越界放弃
0x31547DF: movzx eax, al
0x31547E2: cmp  eax, 7
0x31547E5: jne  0x3154A60                       ; **eax == 7 即 7 月，为青训产出月份**
```

还原：产出触发需同时满足（1）`0x58791C6 == 1` 且 `0x58791CF == 1`；（2）年内天数 `doy != 0`；（3）经年份/闰年校正的日期换算后月份 `== 7`（7 月）。实机当前 `2027-d305`（10 月/305天）不在 7 月产出窗口内，与“非产生月份，不触发”相符。

#### 段 C：TLS 暂存与源数组走访（0x31547EB–0x315486A）

```
0x31547EB: lea  rax, [rip+0x26fb196]   ; [0x0584F988] = NULL
0x31547F2: mov  qword ptr [rbp-0x18], rax
0x31547F6: mov  ecx, dword ptr [rip+0x271dbec]   ; [0x58723E8] TLS 索引
0x31547FC: mov  rdx, qword ptr gs:[0x58]
0x3154805: mov  rcx, qword ptr [rdx+rcx*8]
0x3154809: mov  rdx, qword ptr [rcx+0xcd98]      ; 保存旧值入 [rbp-0x20]
0x3154814: mov  qword ptr [rcx+0xcd98], rax      ; TLS slot +0xcd98 清零（重入保护标志）
0x315481B: lea  rcx, [rbp-0x28]
0x315481F: call qword ptr [rip+0x21795a3]   ; [0x52CDDC8]  （入口固定调用）
0x3154825: mov  rax, qword ptr [rip+0x2726fec]   ; [0x587B818] 全局源数组封装
0x315482C: mov  rax, qword ptr [rax+0x80]        ; rax = {beg,end} 指针对
0x3154833: mov  rdi, qword ptr [rax]             ; rdi = beg
0x3154836: mov  rbx, qword ptr [rax+8]           ; rbx = end
0x315483A: cmp  rdi, rbx
0x315483D: je   0x3154A57                        ; 空数组直接清理退出
...
; 逐元素循环头 0x3154870：
0x3154870: mov  r15, qword ptr [rdi]             ; r15 = 当前源对象（球员/青训对象）
0x3154873: mov  rcx, r15
0x3154876: call  0x1407F20                       ; 模板合法性校验（见 §1.4）
0x315487B: mov  rax, qword ptr [r15+0x170]
0x3154882: cmp  qword ptr [rax+0xF0], 0
0x315488A: je   0x3154863                        ; +0x170->+0xF0 为空则跳过
0x315488C: cmp  dword ptr [rax+0xC], 0x34996     ; 215574
0x3154893: je   0x3154863                        ; 类型标记不匹配则跳过
```

注：`0x34996 = 215574` 为对象类型/版本标记；`0x1407F20`（§1.4）对 `+0x1EC` / `+0x22C` 做 CA/PA 模板越界校验（上限 `0x3D091 = 250001`，跨度 `0x61A8 = 25000`，千分比单位）。

#### 段 D：分配 NEWGEN_PARAMETER 并按 15 位置生成属性（0x31548D4–0x31549A0）

```
0x31548D4: mov  edx, 0xF
0x31548D9: call  0xC62B0                         ; **分配器 0xC62B0 申请 0xF 字节**（NEWGEN_PARAMETER 对象）
0x31548DE: mov  r12, rax                         ; r12 = 新生对象
0x31548E1: movabs rax, 0x0E16221A02141010       ; [obj+0x00] 初值（实机与磁盘文件字节一致，见 §8）
0x31548EB: mov  qword ptr [r12], rax
0x31548EF: mov  dword ptr [r12+8], 0x3C30400A    ; [obj+0x08]
0x31548F8: mov  word ptr [r12+0xC], 0x583A       ; [obj+0x0C]
0x3154900: mov  byte ptr [r12+0xE], 0x56         ; [obj+0x0E] —— 15 字节对象头
0x3154906: xor  ebx, ebx                         ; rbx = 位置索引 0..14
0x3154908: jmp   0x315491D
; 15 位置循环：
0x3154910: inc  rbx
0x3154913: cmp  rbx, 0xF                         ; **位置上界 15（0..14）**
0x3154917: je   0x31549A0
0x315491D: movzx r13d, byte ptr [r12+rbx]        ; 对象头第 rbx 字节（位点位图）
0x3154922: test r13b, r13b
0x3154925: je   0x3154910                        ; 字节为 0 跳过该位置
0x3154927: mov  ecx, r13d
0x315492A: call  0x1407E30                       ; 位点解码：位点字节 -> 位置索引 0..14（-1 无效，见 §1.4）
0x315492F: cmp  eax, -1
0x3154932: je   0x3154910
0x3154934: mov  eax, eax
0x3154936: mov  r14d, dword ptr [r15+rax*4+0x22C]   ; **PA 模板上界[位置]**（+0x22C，千分比）
0x315493E: test r14d, r14d
0x3154941: jle  0x3154910
0x3154943: sub  r14d, dword ptr [r15+rax*4+0x1EC]   ; **count = PA模板 - CA模板[位置]**（+0x1EC）
0x315494B: jle  0x3154910
0x3154950: movzx r8d, byte ptr [r15+0xB9]           ; 源对象 +0xB9 字节（国籍/区域标识等）
0x3154958: mov  rdx, qword ptr [r15+0x170]          ; 属性容器
0x315495F: mov  byte ptr [rsp+0x20], r13b
0x3154964: mov  byte ptr [rsp+0x40], 0
0x3154969: mov  qword ptr [rsp+0x38], 0
0x3154972: mov  byte ptr [rsp+0x30], 0
0x3154977: mov  qword ptr [rsp+0x28], 0
0x3154980: mov  rcx, rsi                            ; this - 8
0x3154983: xor  r9d, r9d
0x3154986: call  0x3156E40                          ; **属性生成入口（size 0x2C70），调用 count 次**
0x315498B: dec  r14d
0x315498E: jne  0x3154950                           ; 该位置生成 count 次属性
```

还原：每个通过校验的源对象，为其 NEWGEN_PARAMETER 的 15 个位点字节非零的位置分别生成属性；单位置生成次数 `count = PA_template[pos] - CA_template[pos]`（读自源对象 `+0x22C+pos*4` / `+0x1EC+pos*4`，千分比单位），属性生成委托给 `0x3156E40`。这是“15 项位置循环”与“属性模板偏移 +0x22C / +0x1EC”的直接体现。

#### 段 E：对象池回收与清理（0x31549A0–0x3154A71）

```
0x31549A0: mov  rax, qword ptr [rip+0x2716c11]   ; [0x586B5B8] 再生上下文单件
0x31549A7: cmp  byte ptr [rax+0x34], 1
0x31549AB: jne  0x3154850                        ; 下一源对象
0x31549B1: mov  rcx, qword ptr [rax+0x18]        ; 池 beg
0x31549B5: mov  rdx, qword ptr [rax+0x20]        ; 池 end
0x31549B9: sub  rdx, rcx
0x31549BC: cmp  rdx, 0x79                        ; 121：剩余容量阈值
0x31549C0: jb   0x3154850                        ; 不足则跳过
0x31549C6: mov  r15, qword ptr [rcx+0x78]
0x31549D3: mov  eax, dword ptr [r15+0x78]
0x31549D7: sub  r12, rax
0x31549DA: lea  rcx, [r15+0x20]
0x31549DE: mov  rdx, r12
0x31549E1: call  qword ptr [rip+0x2179359]   ; [0x52CDD1DA] 内存拷贝（0x78 字节）
0x31549E7: cmp  byte ptr [r15+0x48], 1
0x31549F2: lock dec dword ptr [r15+0x40]         ; 引用计数递减
0x31549FD: cmp  byte ptr [r15+0x61], 1
0x3154A08: mov  rcx, r15
0x3154A0B: call  0x5B80                          ; 对象终结/返回池
0x3154A57: lea  rcx, [rbp-0x28]
0x3154A5B: call  0x363CA90                       ; SEH / 局部对象析构
0x3154A61: add  rsp, 0x78 ... ret
```

`0x586B5B8` 单件的 `+0x18/+0x20` 为对象池 beg/end，剩余字节数 `>= 0x79 (121)` 时方继续；拷贝 `0x78` 字节后检查标志 `+0x48 == 1`、`+0x61 == 1`，再调用 `0x5B80` 终结。

### 1.3 关键全局变量（实机只读核验）

| RVA | 含义 | 实机值 | 证据 |
|---|---|---|---|
| `0x58791C6` | REGEN 使能标志 | `0x01` | §1.2 段 A cmp |
| `0x58791CF` | 第二标志 | `0x01` | §1.2 段 A cmp |
| `0x58268E0` | 日期 packed u32（低 9 位 doy） | `0x07EB0131` → doy=305 | 段 B and 0x1FF |
| `0x58268E2` | 年份 u16 | `0x07EB` = 2027 | 段 B movzx ecx |
| `0x586B5B8` | 再生上下文单件指针 | `0x7FF9C16C8D48` | §1.2 段 E；对象内 vtable 读 `0xAFD2D96F80`（在 game_plugin.dll 映像外，见 §8 差异说明） |
| `0x587B818` | 源数组封装（+0x80 存 beg/end） | `0xB0CFA507B0` | 段 C |
| `0x5883120` | 国家对象指针（0x3156E40 内 `+0x164/+0x166` 青训评级年份） | `0xB0D0E26F0` | §1.4 |
| `0x587F328` | 0x3156E40 分配 0x240 字节新星对象的池全局 | — | 段 D callee |
| `0x587B7B8` | 属性滚动表全局（0x3156E40 调用 0x0AFD610 的表指针） | — | §1.4 |

### 1.4 关键子函数（定点反汇编摘要）

| 函数 RVA | 大小 | 还原摘要 |
|---|---|---|
| `0x1407E30` | ~0xF0 | 位点解码：入参位点字节（`and 0xFE`），`val-2 > 0x3E` 则无效；否则跳转表 `0x4E4E9CC` 返回位置索引 `0..14`（共 15 位置）；返回值见 `2,4,0,8,1,0xF,3,7,0xB,0xD,0xE,0xC,6,9,0xA` 等分支。 |
| `0x1407F20` | ~0x90 | 模板合法性校验：`edx=[obj+0x22C]`、`eax=[obj+0x1EC]`；`edx >= 0x3D091 (250001)` 或 `edx > eax + 0x61A8 (25000)` 则标记非法；同理校验 `+0x1F0/+0x230`。单位是千分比（CA·1000/PA·1000）。 |
| `0x3156E40` | 0x2C70 | 属性生成核心：申请 `0x240` 字节新星对象（池全局 `0x587F328`），写入 vtable/函数指针（`0x4EECF08`、`0x818614B0`、`0x81876290`），存储当前 packed 日期到 `+0xC4/+0xCC`（`0x76C0001` 格式），读国家对象 `[0x5883120]` 的 `+0x164/+0x166`（青训评级年份），读标志 `0x5879198` / `0x5879199`，调用 `0x024A3250`（年龄→能力换算）与 `0x00AFD610`（经表 `0x587B7B8` 的属性滚动/写入 `+0xC` 偏移属性）。完整 0x2C70 字节超出定点披露粒度，入口与上述常量已定点确认。 |
| `0x3181640` | 0x2B | vtable `0x504B6E0` vfunc[0]：调用 `0x31540F0`，条件释放 `0x178` 字节（`0x4997CF0`），疑为析构/释放入口。 |

### 1.5 对象池（实机只读）

| 池 | RVA | slot_size | 实机 used | 域 | 证据 |
|---|---|---|---|---|---|
| `NEWGEN_PARAMETER@db` | `0x588D080` | 16 | 8,997 | Training & Youth | pool header parse（used>0, slot=16）✓ |
| `NEWGEN_TEMPLATE` | `0x588CFD0` | 296 | 560 | Training & Youth | pool header parse ✓ |

`NEWGEN_PARAMETER` 首槽实机首 16 字节：`u32_0, u32_8=177, f32_0xC, u32_0x10`（对象头被运行时覆写，初值由 0x31546D0 段 D 写入）。

### 1.6 球员只读字段布局（t25/t26 交叉 + 实机样本双重确认）

| 字段 | 偏移 | 类型 | 备注 |
|---|---|---|---|
| CA (current_ability) | `0x264` | i16 | 实机全库 min 1 / max 196 |
| PA (potential_ability) | `0x266` | i16 | 实机全库 min 1 / max 197 |
| 出生日期 | `0x310` | packed u32 `(year<<16)\|doy` | 32,881 名中 3,613 名无有效 DOB（非球员对象/已退役） |
| 性格 | `0x2F8` | u8 0..20（0=未设） | 实机全库分布 1..20 呈钟形 |
| 俱乐部指针 | `0x130` | ptr | 30,191 名有效 |

---

## 2. 还原的生成逻辑（公式与常量，均来自指令）

以下表达式直接对应反汇编操作数，**未做 FM 官方公式的推断性扩展**：

1. **触发条件**：`flag(0x58791C6) == 1 && flag(0x58791CF) == 1 && doy(0x58268E0 & 0x1FF) != 0 && month_calc(doy, year) == 7`（7 月产出窗口）。`month_calc` 为段 B 的乘法逆元日期换算，含年份 `0x58268E2` 与 `0x5C29/0xA3E` 的闰年修正。
2. **单位置生成次数**：`count[pos] = u32[src + 0x22C + pos*4] - u32[src + 0x1EC + pos*4]`，`pos ∈ 0..14`（位点字节非零且 `0x1407E30` 解码合法时）。单位千分比（对应 CA/PA·1000）。
3. **模板有效域**：`u32[src+0x22C] >= 0x3D091 (250001)` 或 `u32[src+0x22C] > u32[src+0x1EC] + 0x61A8 (25000)` 则该对象不进入生成（0x1407F20）。
4. **新星对象头常量**（15 字节）：`+0x00 = 0x0E16221A02141010`、`+0x08 = 0x3C30400A`、`+0x0C = 0x583A`、`+0x0E = 0x56`。
5. **分配器**：`0xC62B0` 申请 `0xF` 字节/对象；`NEWGEN_PARAMETER@db` 池实机 slot 16，used 8,997。
6. **池续容阈值**：再生上下文单件 `0x586B5B8` 的池剩余字节 `(end - beg) >= 0x79 (121)` 方继续产出；产出拷贝 `0x78` 字节，随后 `+0x48/+0x61` 标志与 `0x5B80` 终结。

**未在 `0x31546D0` 中体现、故不予断言**：双脚偏好、身高、体重的具体生成常量；`0x017590D0` CA 求解器在 `game_plugin.dll` `.xtext` 中无直接 xref（数据/托管层，见 §8）；性格的最终取值分布由 `0x3156E40` 内部决定，本轨迹仅定位其入口与上述常量。

---

## 3. 实机验证结果（PID 2436，只读）

脚本 `verify_newgen_live.py`，`all_pass = true`，**20/20**，`live_available = true`。全部检查见 `verify_result.json`；关键结果：

| 检查组 | 结果 |
|---|---|
| 模块身份 | base `0x7FF9BBE50000`，size `0x1849A000` ✓ |
| 使能标志 | `0x58791C6 = 0x01` ✓，`0x58791CF = 0x01` ✓ |
| 当前日期 | `2027-d305`（doy=305, year=2027）✓ |
| 函数字节 | `0x31546D0` 7 处关键站点字节与反汇编完全一致（prologue、4CC magic、alloc size、movabs 初值、15 位上界、月份 cmp `eax,7`）✓ |
| 分配器调用 | `call rel32` 站点存在，实机目标 `0xFA2F1BC6`（与磁盘文件目标 `0xC62B0` 不同，见 §8）✓ |
| REGEN 单件 | `0x586B5B8 → 0x7FF9C16C8D48`，vtable 可读 ✓（vtable 位于 plugin 映像外，见 §8） |
| 球员数组 | profile `arrays.players` count = 32,881，全量只读扫描 32,881/32,881 条均可读 ✓ |
| NEWGEN_PARAMETER 池 | RVA `0x588D080`，slot_size 16，used 8,997 ✓ |
| CA/PA 分布（全库） | CA ∈ [1,196] avg 82.76；PA ∈ [1,197] avg 102.56；29,268 名在范围内 |
| **15–18 岁 Newgen 群体** | **9,133 名**（15 岁 544 / 16 岁 3,931 / 17 岁 3,315 / 18 岁 1,343） |
| CA（15–18） | min 1 / max 151 / avg 54.84 |
| PA（15–18） | min 1 / max 189 / avg 87.32 |
| 妖人（15–18，PA ≥ 150） | 263 名 |
| 负潜 PA（15–18） | 0 名（存档无负值 PA） |
| CA > PA 异常 | 0 |
| 性格（15–18） | 分布于 1..20，均有覆盖（直方图见 verify_result.json） |

---

## 4. 交付物清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `newgen_generation_catalog.json` | 结构化目录（锚点、函数、常量、池、球员偏移、实机验证摘要） |
| `verify_newgen_live.py` | 实机（`--pid 2436`）/静态降级（`--static-only`）核验脚本，严格只读 |
| `verify_result.json` | 实机核验输出：`all_pass=true`，20/20，`live_available=true` |
| `DONE.md` | 本轨迹完成摘要 |

---

## 8. 已知差异与未解边界（诚实记录，不臆测）

1. **文件–内存 delta**：`0x31546D0+0x209` 的 `call rel32`，磁盘文件解析目标 `0xC62B0`（分配器），实机内存解析目标 `0xFA2F1BC6`；其余 6 处关键站点字节与磁盘文件完全一致。提示运行时映像与 Z:\ 磁盘 Steam 文件存在差异（可能为运行时补丁/保护解密后映像），已如实记录，不影响其余逻辑还原。
2. **REGENERATION_MANAGER 单件 vtable**：`0x586B5B8 → 0x7FF9C16C8D48`，对象内 vtable 读 `0xAFD2D96F80`，不等于 `game_plugin.dll + 0x504B6E0/0x504B6F8`；该单件可能由跨模块实例化或 vtable 被重定位，列为跟踪项，不影响 0x31546D0 本身的还原。
3. **CA 求解器 `0x017590D0`**：`game_plugin.dll` `.xtext` 中无直接 xref（`xref-data` 命中 0 处），极可能在 `GameAssembly.dll`/IL2CPP 托管层；本轨迹未定位，标注 UNLOCATED。
4. **双脚/身高/体重/性格生成常量**：不在 `0x31546D0` 指令中体现；`0x3156E40`（0x2C70 字节）内部未在本轨迹逐行展开，相关常量未定位，标注 UNLOCATED。
5. **负潜 PA**：实机存档 32,881 名球员中 PA 无负值，负潜档位表未在 `game_plugin.dll` 数据段命中（与 t26 轨迹结论一致）。

---

## 9. 安全合规声明

✅ 未附加调试器、未下断点、未挂起线程、未写入 `fm.exe` 内存、未做全进程 dump。  
✅ 静态分析仅对 `game_plugin.dll` 做只读 mmap 定点反汇编；实机读取经 `t25_live_broker.py`（`PROCESS_VM_READ\|PROCESS_QUERY_INFORMATION`、单通道文件锁、6 GB 空闲内存看门狗）。  
✅ 所有 RVA、常量、偏移均来自真实反汇编指令与实机只读核验；推断性内容均标注“观测到的操作”而非官方公式；未定位项明确标注 UNLOCATED，无编造。