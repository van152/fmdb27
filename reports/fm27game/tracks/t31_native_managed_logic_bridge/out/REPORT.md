# T31-02：`game_plugin.dll` ↔ `GameAssembly.dll` 跨语言桥接调查

## 结论与边界

本次对用户指定的本地 Steam build 文件做了只读 PE / IL2CPP 元数据核验，并把所有原生导出写入机器可读目录。**能确认的是导出 ABI 表面及与既有名称映射的关联；不能据现有证据声称已逐一确认 P/Invoke 调用边、完整参数、托管函数 RVA 或业务规则归属。**原始逻辑主要证据仍是 T25–T29 已记录的 `game_plugin.dll` RVA/反汇编；该插件桥接导出是接口/回调边界，并非下文提到的全部游戏规则入口。

进程存在性检查已修复并通过：任务管理器输出确认 PID 29412 为 `fm.exe`。**本轨道仍未执行进程内存读取**，因此不能称为模块基址/实机逻辑验证。最新 `verify_result.json` 的 `all_pass=true` 表示其 6 项列明检查全部通过，其中运行态检查仅确认 PID 存在；`live_validation` 明确为 `process detected but no memory read performed`。

## 输入文件与静态核验

- `game_plugin.dll`：406,938,072 B；ImageBase `0x180000000`；SizeOfImage `0x1849A000`；SHA-256 `4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee`。
- `GameAssembly.dll`：59,904,472 B；SHA-256 `8b5707a924a6c8cb493cd67bc620be25a456ae5dc6b6f313f3f1d4f70fdeb552`。
- `global-metadata.dat`：15,803,380 B；magic `0xFAB11BAF`、版本 39；SHA-256 `a307ba7844c35d9e9ee2c63ac6dd2d4dac74ffb730ea903444fc1f0b0baac8fd`。直接核验元数据头：20,104 TypeDefinition、143,695 MethodDefinition、91,932 Field。
- 目标 DLL 实际 PE 导出表解析得到 **284 个命名导出**。T16 旧盘点/映射缓存只有 282 个，差异为两个目标文件中新发现的名称：`get_simatchplayback__si__match__camera_focal_point_layout_signature` 与 `simatchplayback__si__match__i_plugin_match_playback_interface_get_camera_focal_point`。以这次目标文件解析为准；不把旧缓存误报成完整。
- 目标 DLL 导出按旧 T16 名称启发式分类：接口方法、82 个 ABI layout/signature getter、13 个接口单件 getter、10 个 callback setter、模块生命周期与 marshalling glue。旧缓存中约 123 项为同类型+方法名匹配、15 项类型/方法分别命中、103 项仅类型命中、3 项仅方法命中、38 项未命中；这些只是命名相关性，不是 P/Invoke 调用边证明。新发现的两个符号作为未映射项留在目录内。

## 桥接形态、ABI 与业务域

原生导出名体现自动生成的 C ABI 外观，如 `模块__命名空间__i_接口_方法`、`*_set_func_ptr`、`get_*_signature`。T16 已记录常见门面导出先调用 `WaitForActivation` 再跳至函数体；此处不把导出地址误称为业务逻辑实现地址。旧 T16 声称 280/282 导出遵循该门面形式；本轨道的验证脚本当前核验的是导出表/RVA，不重新断言每个 thunk 的真实函数体 RVA。原生导出 RVA 全量在 `native_managed_bridge_catalog.json`。

- **比赛/回放、动画/角色**：以 `simatchplayback`、`simatch`、`sianim`、character/ball 等名称为特征归类。接口描述覆盖回放、比赛画面数据、动画/角色；这不能证明比赛规则计算都通过该 ABI 调用。
- **日期/事件/核心调度**：`game_plugin`、`sicore`、event/tick/channel 导出可视为插件生命周期与事件/通道边界。它们是宿主互操作/API 入口，不是全部日期推进模拟的完整调用图。
- **转会、训练、球探、财务、社交互动、战术**：目录按符号词面进行弱分类；本次静态证据没有闭合这些域的原生导出到特定托管方法的参数级调用链。没有相应名称的类别不代表系统没有该逻辑。

`*_set_func_ptr` 表明存在托管函数指针注册入口；T16 统计 10 个 setter。setter 名称只能说明注册面，具体 delegate 签名、调用方向、线程/生命周期保证须由对应函数体与托管绑定代码验证，当前标为 `UNRESOLVED`。`*_signature` 导出提供结构布局签名边界，T16 关联到托管同名类型并报告 70 个类型命中、483 个字段；但本次没有逐项重新解码签名字符串并与字段偏移进行二进制一致性比较，不能将字段顺序直接说成已验证的物理偏移或完整参数 ABI。

## 哪些逻辑留在原生层、哪些属于托管层

- **原生层明确拥有的逻辑**：T25–T29 对大量游戏规则函数的反汇编和实机只读证据，例如训练成长 `0x01450290`、球员身价 `0x01605D50`、财务预算 `0x01475350`、比赛/裁判等原生引擎逻辑，以及插件导出门面/互操作代码。其细节以 T25–T29 总报告与对应轨道为证。插件导出表本身不等于这些规则核心的完整清单。
- **托管层明确存在的规则/应用逻辑**：IL2CPP 中有大量方法（元数据统计如上）；已知示例 `FMStarRatingSettings`（`FM.UI`）及其属性颜色/阈值成员由 T27 的 metadata/usym 定位，星级规则并非可从本次原生插件导出列表推出。没有全量方法 RVA / 调用点反编译，不能判断所有具体规则在 C# 或 C++ 的归属。
- **P/Invoke / `il2cpp_resolve_icall` / 注册表**：虽然元数据包含 `DllImportAttribute`、`MonoPInvokeCallbackAttribute` 相关证据（T03），当前未从 GameAssembly 机器码对完整 P/Invoke wrapper、icall resolver 和函数指针表做穷举解析及 RVA 交叉核验。因此，不宣称已回答全部托管到原生的绑定清单，目录中的 managed match 仅是名称交叉索引。

## 验证与复现

运行：`python tracks/t31_native_managed_logic_bridge/out/verify_bridge_map.py`。脚本只读目标 PE、metadata 和 Windows 进程列表，并输出/更新 catalog 与验证 JSON；不会启动游戏、附加调试器或写进程内存。当前 6/6 checks 通过、`all_pass=true`。此前失败是脚本使用 Python 默认 UTF-8 严格解码 `tasklist` 的本机代码页输出，异常被宽泛捕获后错误地报告 PID 不存在；修复为 `encoding='mbcs', errors='replace'` 并按 CSV 的 PID 列匹配后，确认 PID 29412 存在。此 check 只验证进程存在，不宣称 broker 内存验证；若需模块基址/运行时逻辑核对，仍须单独通过只读 broker 读取。

**未闭合清单**：逐个 P/Invoke/native wrapper 到 284 个 export 的调用边；`il2cpp_resolve_icall` 完整目标/RVA；setter 对应托管 delegate ABI；所有接口参数的精确类型/调用约定；业务域规则调用图及 C#/C++ 规则归属；指定 PID 的实机只读校验。

---

## 深挖增补：T19 选定托管代码切片的字节级复核

新增 `reimpl_bridge_catalog_audit.py` 对现存 T19 `match_tactics_callgraph.json` 的 **351 个 `.pdata` 边界函数切片**逐项重算 sha256，并使用 Capstone 从原 DLL 字节复解其中记录的 direct `call/jmp` 目标。目标 GameAssembly 哈希与 T19 基线一致；351/351 函数切片一致、全部已记录 direct edge 一致，`deep_audit_result.json` 为 3/3 PASS。此项仅验证既有选定集合，不能外推成全量托管方法覆盖。

选定样本的静态证据进一步明确：

1. **战术 tweak 构造路径（托管应用/命令准备层）**：`FM.UI.TacticalTweakHandlerModule::BuildAbsoluteOverrides` / `TryReadScope` 共用代码体 `RVA 0x912BC0–0x912DE3`；`BuildShiftOverrides` 位于 `0x912F40–0x913163`。两者先检查 `this` 及列表指针非空，构造结果集合，遍历两组输入列表，逐项创建对象并将 `RVA 0xC1D320` 调用的立即数 key 写入/传入，随后调用 `0xC7CCD0` 组装结果；结果集合容量不足时走 `0xED5D90` 扩容分支，否则在当前数组尾部插入并走 `0x1E0F20` 写屏障/引用登记路径。绝对项可见立即数 `0x55554B6F` 与 `0x54663370`；shift 项可见 `0x55554B6F` 与 `0x68596261`。这些是指令级常数，key 的业务名称、输入字段语义、后续原生解释尚未闭合，不能伪装成已解码的战术公式。
2. **冲突与名称路径**：`ResolveTweakName` 在 `0x913870–0x913956`，通过若干全局对象/数组及 helper 调用解析传入 byte-sized key；空对象或 helper false 走 fallback 路径。当前缺少全局槽位的完整 metadata-usage→字符串/类型解析，故不猜测名称映射。
3. **比赛事件列表路径**：`FM.Match.MatchEventList::AddMatchEvent` 与 `MatchEventDataForFrame` 共用切片 `0x429C00–0x429E99`。机器码可见根据事件整数键遍历/定位列表、相同键时覆盖记录中的 64-bit 与 32-bit 数据、无匹配时构造新记录并按列表容量选择直接追加或扩容 helper；多条空指针/无效索引路线转入 `0x1E1DF0` 后 `int3`。它显示托管回放层会维护事件数据列表，但不能据此推出比赛结果模拟在托管层执行。
4. **跨层拓扑（已证/未知分层）**：

```text
原生 game_plugin.dll --[事件/状态回调 setter：导出存在，delegate ABI 未全解]--> IL2CPP 回调
IL2CPP MatchPlaybackController::OnEventFromPlugin (T19 method#98165)
  --> Match3DAnimation::OnEventFromPlugin (method#99932) / MatchTick (method#99933)
  --> MatchEventList::AddMatchEvent（0x429C00 切片）
IL2CPP TacticalTweakHandlerModule 构造 tweak payload / DispatchTweakInterop
  --> 中间 interop/channel 命令派发 [具体 export、序列化格式与绑定仍未闭合]
  --> 原生 game_plugin.dll [目标 handler 未定位]
```

箭头只对已定位的代码/命名关系表达方向；所有虚调用、delegate 间接调用或未闭合 native target 均非实证 call edge。当前证据支持“托管回放/互动层处理事件与 UI tactic tweak payload，插件暴露 native interface 和回调入口”的架构切分；不能证实属性、完整战术规则、转会或财务规则迁移到托管层。

### 该次深挖的范围限制

全量 IL2CPP 元数据有 143,695 MethodDefinition，但当前 T19 代码图仅切片 351 个被选中的 native 函数；USYM 行可多个托管方法共用同一个 native 代码体（泛型共享、内联或别名），元数据方法数不能等同于独立机器函数数。对其他比赛/战术样本之外的所有类，以及 transfer/training/scouting/finance/social/date 领域，未完成广泛方法筛选与函数体反汇编。未通过这些证据推造 Python 数值重实现、MAE/RMSE/R² 或 5,000 条误差结果；不存在可诚实报告的迭代回测精度。`DEEP_DONE.md` 明确标记本增补为未完成的部分阶段。

更强静态审计输出：`deep_static_audit.json`、`deep_audit_result.json`。