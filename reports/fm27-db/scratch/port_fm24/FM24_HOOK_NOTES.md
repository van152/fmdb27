# FM24 editor hook 逆向记录

> **已废弃（2026-12-08）**：FM24→FM27 迁移方向取消，这条 hook 支线停止维护。已确证的 RVA/全局仅作历史参考，不要据此继续拼 `fm24_rule_tester.py`。

目标：把 FM27 的 `w4_06_headless_rule_tester`（Import → Prepare → Test → Save）搬到 FM24 编辑器，
让验证和导出 .fmf 不需要人点 GUI。

二进制：`<steam-lib>\steamapps\common\Football Manager 2024 Editor\editor.exe`
（74,807,296 B，ImageBase `0x140000000`，代码明文，但节名错乱：代码在 `.rdata` 里）

## 已确证

### 三个入口函数（静态定位，字符串交叉引用）

| 功能 | FM24 RVA | FM27 对应 | 定位依据 |
|---|---|---|---|
| Import XML/FMF | `0x1089B0` | `0x10E270` | 函数体内引用 `Could not parse xml file [%string#1]` |
| Prepare Rules | `0x98C10` | `0x14A1A0` | `Could not create test as comps dbcs has no xml files` |
| Test Rules | `0x9CF00` | `0x1511C0` | `Cannot run test that has been loaded without a database` |

`0x1089B0` 反汇编确认同一函数：8 push + `sub rsp, 0x138`（FM27 是 `0x148`），
9 个参数（rcx=db, rdx=edFolder, r8=pStem, r9=extPtr, 之后 5 个栈参）。

### 全局指针（运行时 Frida 实测，不是推测）

探针 `probe_fm24_globals.py --no-isolate` 实测值：

| 名字 | FM24 全局地址 | FM27 | 实测对象 | vtable |
|---|---|---|---|---|
| db | `0x1ABD878` | `0x2035320` | `0x743d40` | `0x14185C5B8` |
| rgm | `0x1ABD830` | `0x20355B8` | `0xbae3a50` | `0x141762238` |

两者都在编辑器启动 ~1.2 s、DB 加载完成后非空。静态来源：
- db：`0x39053` `mov rcx,[rip+0x1a8481e]` → `0x1ABD878`
- rgm：`0x1421A`（prepare 调用点）、`0x138E1`（runtest 调用点）都读 `0x1ABD830`

候选但未确证：`0x1ABD468`（→ 对象带 vtable `0x14185F008`）、`0x1ABDFF0`（→ `0x14176C510`）、
`0x1ABF5C0`（prepare 内被引用 13 次，运行 1.2 s 时仍为 0）。

## 尚未拿到

| 需要 | FM27 地址 | 说明 |
|---|---|---|
| SiString 构造 | `0x5F0670` | 拼路径必需；无特征字符串，需按布局指纹找 |
| path_from / ext_from | `0x85D890` / `0x6AA1C0` | 构造路径对象 |
| norm_dir / dir_exists / dir_make | `0x858560` / `0x856DD0` / `0x856F30` | 打开暂存目录 |
| clear_err | `0x821130` | 清错误向量 |
| error vector 全局 | `0x20CE300` | 读错误文本（begin/end 在 +8/+16） |
| rgm_reset1 / reset2 | `0x149B70` / `0x1416B0` | 导入前重置 |
| rgm_setup | `0x143C30` | 测试前设置 |
| **save / export .fmf** | `0x10C2A0` | 未定位；`.fmf` 字符串（RVA `0x19081DD`）的 4 个 xref 都是死路 |

## 一个必须知道的约束

**FM24 编辑器在重定向 USERPROFILE 的隔离环境里会直接退出**（进程 <10 s 消失，无窗口）。
FM27 编辑器可以，FM24 不行。实测：

- `--no-isolate`（真实用户环境）→ 正常启动，窗口 `Editor 2024`，db/rgm 1.2 s 内就绪
- 隔离 profile（`APPDATA`/`LOCALAPPDATA`/`TEMP`/`USERPROFILE` 全指向 scratch）→ 秒退

所以 FM24 的 harness 只能跑在真实用户环境下（仍可放在 kill-on-close Job 对象里，
不会写游戏安装目录，但会读写用户自己的 `Documents\Sports Interactive`）。

## 复现

```powershell
py -V:3.12 -B scratch/port_fm24/fm24_editor_re.py --callers-of 0x1089B0 --context
py -V:3.12 -B scratch/port_fm24/probe_fm24_globals.py --no-isolate --timeout 60
```

## 下一步（按依赖顺序）

1. 定位 SiString 构造：在 FM24 里找「写 u32 长度 + 拷贝字节」的小函数，
   用 `readSiString` 的布局反推（对象 → 缓冲指针 → u32 len + UTF-8）。
2. 用 SiString 构造反查 path_from / dir_make 的调用者（它们都吃 SiString）。
3. 找错误向量全局：运行时扫 `.data`，找「+8/+16 构成合法 begin/end 指针对」的全局。
4. 找 save：从 Prepare/Test 的兄弟函数入手，或直接 hook 「另存为」菜单动作的 slot。
5. 组装 `fm24_rule_tester.py`，参数化 EXE 与 VA 表，先跑通 Import+Prepare+Test。
