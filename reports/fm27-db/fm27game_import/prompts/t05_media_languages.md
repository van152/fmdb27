# T05 — FM27 剧情对话树 `media.fmf`（651 XML）、隐藏设定/成就/筛选器 & `languages.fmf` 深度挖掘

先阅读 `<fm27game>\AGENTS.md` 并严格遵守所有只读边界与隔离规则。

## 任务目标（深度长任务）
你是 **Track 05** 负责人，独占写路径：`scripts/t05_verify.py`、`tracks/t05_media_languages/`。
你的任务是使用 `lib/afe_codec.py`（纯只读解包）深度挖掘 `<steam-lib>\steamapps\common\Football Manager 27\data\game_simulation\` 下的全部模拟/叙事/配置档案，揭开 FM27 剧情事件触发器、隐藏设置项、人物筛选字段以及多语言大包里的隐藏彩蛋：

## 具体工作项
1. **`media.fmf`（651 个 XML 文件）全量解析与逻辑图谱**：
   - 使用 `afe_codec.Archive` 解包全部 651 个文件，验证 `Archive(data).build() == data`。
   - 统计所有子目录与事件分类（`alternative answers`, `backroom advice`, 董事会/财团收购、转会报价、球员对话、新闻发布会、更衣室化学反应、媒体传闻等）。
   - 解析 XML 中的触发条件节点（conditions/requirements）、情绪/士气/关系效果（effects/impacts）、选项分支结构，挖掘玩家最关心的**高价值隐藏触发器**（例如：财团收购/换老板、球场新建/扩建、球员闹转会/续约、更衣室领袖叛变、化学反应/助教建议规则）。
2. **`achievements.fmf` + `filters.fmf` + `settings.fmf` + `versus comps/` 深度剖析**：
   - `achievements.fmf`：提取全部 Steam/游戏成就及精确达成条件。
   - `filters.fmf`（`person_filter_metadata.xml`）：提取 FM27 暴露的全部可筛选人物属性与隐藏过滤维度。
   - `settings.fmf`：横向对比 `windows` / `mac` / `console` / `fmt_console` / `handheld` / `ios` / `switch` 7 个平台的 `application_settings.xml`，列出平台差异项与**PC 版默认关闭但引擎支持的隐藏开关/调试选项**！
   - `data/game_simulation/versus comps/*.xml`：总结 4 套官方轻量对战模板结构。
3. **`languages.fmf`（199.6 MB）容器结构与隐藏词条挖掘**：
   - 解析 `languages.fmf` 的成员列表、语言列表与 `.ltc`/语言文件二进制头结构（只读采样解析，不要把 200MB 文本全量转存到硬盘造成磁盘膨胀）。
   - 如能解析文本表（如英文/中文 `.ltc` 或 `.ltf`），统计词条总数，并检索有趣/罕见/隐藏事件词条（如 `takeover`、`tycoon`、`son`（主帅之子）、`brexit`、`covid`/`pandemic`、`super league`、`women`、`world cup` 等新旧彩蛋线索）。

## 必须交付物
1. `<fm27game>\scripts\t05_verify.py`（支持 `--build` 和 `--selftest`，断言 `media.fmf` 651 文件及 `achievements`/`filters`/`settings`/`languages` 全部解析与校验通过，`RC=0`）。
2. `<fm27game>\tracks\t05_media_languages\out\media_logic_catalog.json`（651 文件分类统计、关键事件触发器与效果矩阵）。
3. `<fm27game>\tracks\t05_media_languages\out\hidden_events_and_settings.json`（成就清单、人物筛选字段全集、7 平台 `settings.fmf` 差异与隐藏开关）。
4. `<fm27game>\tracks\t05_media_languages\out\languages_fmf_spec.json`（`languages.fmf` 成员清单、格式头分析、彩蛋/关键词检索结果）。
5. `<fm27game>\tracks\t05_media_languages\out\REPORT.md`（简体中文深度报告，重点呈现玩家最感兴趣的隐藏机制、彩蛋、平台隐藏开关与媒体/对话系统改造思路）。
6. `<fm27game>\tracks\t05_media_languages\out\DONE.md`

完成后请运行 `py -V:3.12 -B scripts/t05_verify.py --selftest` 确认 `RC=0` 后再结束。
