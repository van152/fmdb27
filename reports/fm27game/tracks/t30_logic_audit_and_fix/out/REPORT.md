# T30-01 逻辑审计与修复记录

## 执行结果

本轮已在 Windows 实机对指定进程 `fm.exe` PID **29412** 使用现有只读 broker 实际复跑 T25/T28/T29 verifier。未使用调试器、断点、内存写入、线程挂起或全进程 dump。

- **T25 singleton/pools：通过。** 补充 `out/verify_result.json` 生成逻辑，并实际复跑：PID 29412、326 个全局指针 / 301 个单例实例、243 个活跃池 / 3,629,422 个活跃对象，4/4 audit assertions PASS。
- **T29 world atlas：10/10 PASS。** 两处历史池 RVA 原先多加了 `0x50`（旧 `0x587C2F8`/`0x587AA38`）；按 T25 `active_pools_enriched.json` 中正式核实的 pool RVA 修正为 `0x587C2A8` / `0x587A9E8`。另外对于期望为空且当前池头完整为零的历史池，验证器报告 `zero-initialized / not instantiated`，不再把合法空池当作不可解析失败。其他字段仍按实际值检查。
- **T28 role registry：仍未全绿。** PID 29412 实读 bounds 为 `0x82273F1FA0..0x82273F2788`，指针数 253；253 个对象可读，但按旧 catalog 的 0x58 字段布局解析后数值域与该布局不吻合，`live_good_threshold_95` 仍 FAIL，catalog 角色交叉核对仍 WARN（0/200）。验证器的错误门控已修正：以前 `cnt != 539` 导致未读取任何条目并造成伪失败；现在读取全部当前可枚举的 253 个指针和对应对象。**此结果不证明实际注册表只有 253 项，也不证明字段布局正确；539 项的边界/条目语义仍需从 lookup 函数和对象层级进一步闭合，故没有伪造 PASS 或更改原生游戏逻辑。**
- **QME：** 检查现有报告与 20/20 assertions 结果，仅补 DONE 盘点文件；没有声称刷新该轨道的 PID 29412 验证。

## 汇总器与盘点

`scripts/t30_unified_live_regression.py`（路径为 `scripts/...`）修正了状态识别：识别 `overall_ok`、`summary.result == PASS`、summary 计数、checks/assertions 与 pools 列表；警告不会冒充通过。脚本采用仓库相对路径，非 Windows 环境会诚实记录 live 检查不可用；本次在 Windows 执行环境重新产出统一审计 JSON。

清理了根目录 `nul` 和 `scripts/_tmp_*.py` 临时调试脚本。嵌套 `tracks/tracks/.../verify_result.json` 与正式目录的文件不同，包含正式目录未包含的旧失败证据；因用户要求仅在确认内容已入正式目录后删除，**保留该唯一证据**，没有误删。

## 未完成项

T30 总体验证保持 FAIL，原因仅为 T28 role registry 尚未闭合（字段/对象层级解释和 539 项边界）。其余 T25、T29 的实时验证已完成并产出证据。未从旧进程记录或静态推测修改游戏行为。
