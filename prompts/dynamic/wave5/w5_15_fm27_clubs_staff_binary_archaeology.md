# W5-15｜FM27 5,000 俱乐部二进制全字节热力图 + 3,000 职员全谱与俱乐部声望/财政/设施关联考古

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_15_fm27_clubs_staff_binary_archaeology`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_15.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
继 `W5-14` 成功对 FM27 球员 `0x3C8` 做全 968 字节热力图并挖出 `+0x200` 日期、`+0x220` 步进、`+0x26C` 士气候选、`+0x348` PPM 掩码后，请你用同样硬核的原始二进制数据侦探方法，把 **FM27 5,000 家实机俱乐部（`clubs_sample.bin`）** 与 **3,000 名实机职员（`staff_live_3000.json`）** 彻底挖穿：
1. **俱乐部二进制对象跨 8天/33天/46天全字节变化热力图**：
   - 对比 `captures\wave2_dynamic\clean_snap_t0 / t1 / t30` 与 `captures\wave4_fm27\snap_t0 / snap_t_hook10 / snap_t_d243` 中的 `clubs_sample.bin`（及 `clubs_corpus_5000.json`）；
   - 测定俱乐部对象的精确结构大小与 vtable，逐字节统计跨 8d/33d/46d 变化率、均值回归性、单调性，自动定位俱乐部余额（Balance）、转会预算、工资预算、青训设施/招募/教练等级、声望、球场上座率/季票、董事会信心等核心字段的精确偏移！
2. **俱乐部声望 → 球员身价/工资/CA 的真实链接验证**：
   - 实证验证 `club+0x18 → [begin] → team+0xA8`（`Crep`）在全部 5,000 家俱乐部上的覆盖率与分布，统计俱乐部声望分档下的队内平均 CA、平均身价 `+0x234`、平均周薪、工资/预算比，以及 33天/46天内俱乐部声望变动的精确步长与触发条件。
3. **3,000 名实机职员（`captures\wave1\staff_live_3000.json`）全谱分析**：
   - 拆解主帅、助教、球探、队医、青训主管、总监等各岗位的 CA/PA、属性分布（含 `Nrot`、JPA/JPP、Physiotherapy、Working with Youngsters、Determination/Discipline/Motivating）、年龄与声望结构，校验是否存在隐藏哨兵或异常职员。
4. **交付**：`analyze_clubs_staff.py`、`verify_w5_15.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 严禁编造，无法确认的偏移/字段必须 fail-closed 标注，每条结论标 `[L4-真机动态实锤]` / `[L3-静态反汇编确认]` / `[已证伪旧结论]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
