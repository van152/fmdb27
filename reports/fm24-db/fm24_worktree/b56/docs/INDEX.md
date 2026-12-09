# 文档索引

先读 [当前状态](STATUS.md)，再按主题查报告。以下报告有各自日期、样本和证据范围，不能把历史标题中的“完整/全量”当作整个项目完成。

## 日常使用与维护

- [根入口](../README.md) / [AI 操作规则](../AGENTS.md)
- [脚本目录](../scripts/README.md)：由 `repository_inventory.py` 生成
- [仓库布局](REPOSITORY_LAYOUT.md) / [后续路线](ROADMAP.md)
- [报告目录导航](../reports/README.md)
- [整理记录](maintenance/REPOSITORY_CLEANUP_20261117.md) / [旧→新文件清单](maintenance/cleanup_20261117.moves.json)

## XML、字段、规则

- [统一 CLI 与历史验收口径](../reports/FMEDIT.md)
- [Schema 提取报告](../reports/EDITOR_SCHEMA.md) / [字段列表](../reports/EDITOR_SCHEMA_FIELDS.md)
- [字段真源 master.json](../reports/editor_schema/master.json)
- [EXE 枚举补充与限制](../reports/editor_schema/EXE_ENUMS.md)
- [规则模板](../reports/RULE_TEMPLATES.md)
- [编辑器数据库测试定义](../reports/editor_schema/DB_TESTS.md)
- [校验规则映射与未覆盖项](../reports/editor_gen/VALIDATOR_PARITY_V2.md)
- [本次国际邀请 XML 候选](../reports/editor_gen/invitation_v2/README.md)

## DBC / FMF 容器与写回研究

**格式研究不等于生成器已可靠，不作为当前推荐交付路径。**

- [容器格式总览](../reports/CONTAINER_SPEC.md)
- [AFE 容器](../reports/editor_fmf/AFE_FORMAT.md) / [AOM 元信息](../reports/editor_fmf/AOM_FORMAT.md)
- [DBC 记录格式](../reports/editor_fmf/DBC_FORMAT.md) / [字段编码问题](../reports/editor_fmf/DBC_FIELD_ROOTCAUSE.md)
- [数据库 property 映射](../reports/editor_gen/PROPERTY_MAP.md)
- [列表操作语义](../reports/editor_gen/LSOP_SEMANTICS.md)
- [XML→DBC 研究边界](../reports/editor_gen/XML2DBC.md)
- [官方预设语义](../reports/editor_presets/PRESET_SEMANTICS.md)

## 数据库字段

- [DBDAT 格式](../reports/DBDAT_FORMAT.md)
- [人员字段](../reports/dbdat_decode/PEOPLE_FIELDS.md)
- [大表与明确负结果](../reports/dbdat_decode/DB_TABLES_BIG.md)
- [服务端表普查](../reports/dbdat_decode/DB_SERVER_TABLES.md)
- [语言层](../reports/dbdat_decode/LANG_LAYER.md)
- [b47 原始交接](history/HANDOFF_B47.md)

## 运行链、合并与存档研究

- [多档案合并研究 V2](../reports/MULTI_FILE_SEMANTICS_V2.md)
- [合并证据审计](../reports/MERGE_AUDIT.md)
- [引擎规则工作区](../reports/strongai_rules/README.md)
- [反编译证据入口](../reports/reverse_engineering/README.md)
- [IDA 来源与重放口径](../reports/qa/IDA_PROVENANCE.md)
- [存档写回需求](../reports/SAVE_WRITE_REQUIREMENTS.md) / [原型与限制](../reports/SAVE_WRITE_PROTO.md)

## 历史任务与发布

- [历史入口快照](history/README.md)
- [停机记录](../reports/qa/SHUTDOWN_RESUME_20261117.md)
- `prompts/`：原任务书；`logs/`：原始日志，保留固定路径。
- [开源发布规划](../opensource/PLAN.md) / [原进包评估](../opensource/SCRIPTS_INVENTORY.md)
- [开源包骨架](../opensource/repo/README.md)：与本研究仓库分开，不以它推断当前脚本总数。
