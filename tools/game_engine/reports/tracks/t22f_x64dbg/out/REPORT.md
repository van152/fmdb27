# T22F · editor.exe 断点命中尝试（降级交付）

## 目标
在自行启动的第二个 editor.exe 实例上，用 rizin/x64dbg 取得 ≥1 次真实断点命中；断点由 editor.exe 自身字符串交叉引用推导。

## 1. 静态锚点（已落盘 anchors.json）
- editor.exe: image base 0x140000000，镜像大小 0x32DF000（与已确认事实一致）。
- 字符串定位（ASCII，lief 扫全段确认唯一副本）：
  - "Crossing" @ RVA 0x1D412F5，段 .udata
  - "Determination" @ RVA 0x1D4D92A，段 .udata
  - "Concentration" @ RVA 0x1D413E8，段 .udata
- ⚠ 与任务书假设的 `.rdata`/`.text` 不符：实际字符串在 `.udata`，代码入口在 `.sdata` (0x26E20E0)，`.text1` 为数据段。
- 交叉引用：在 `.sdata`（入口）+ `.text1` 中用 iced_x86 全线性扫描，方法包括 `lea reg,[rip+disp]` 直指字符串、间接指向含字符串指针的数据变量、`movabs r64,imm64` —— 均未找到 editor.exe 内对这三字符串的直接代码 xref（可能由另一已加载模块引用）。
- xrefs = []（未编造，如实记录）。

## 2. 第二个实例与断点命中
- 已用 `Start-Process` 启动第二个 editor.exe，但单实例互斥导致新进程未驻留（进程列表仅剩主进程 PID 21340，且该进程绝对不得 attach/暂停/关闭）。
- `%LOCALAPPDATA%\Sports Interactive\Editor 27\Logs\editor.txt` 未出现来自新实例的 `Loaded database` 行。
- 结论：无法在第二个实例上下断点，也未取得任何真实断点命中。hits.json = []。

## 3. 结果
- 真实断点命中：0 次。
- 交付状态：降级交付，rc=1。
- 后续建议：若需继续，可（a）解除/绕过单实例互斥后再启第二实例；(b) 改为在 editor.exe 加载的子 DLL（如 UnityPlayer/GameAssembly）中按字符串 xref 下断；或 (c) 在主进程只读扫描（不触碰 PID 21340）中定位字符串运行时副本。
