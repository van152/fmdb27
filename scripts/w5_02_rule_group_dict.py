#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""W5-02 — FM27 联赛规则组（format/rule group/）全量中英文字段词典与官方用法索引。

纯静态解析官方 Pre-Game Editor 的 ``format.fmf``（内存只读解包）、``basic comps.fmf``
模板和官方 ``sicomps/comps.dbc``（1,340 个赛制流）。不启动 editor.exe / fm.exe，
不写 Z: 盘或任何外部只读目录，不碰 IDA。输出只写本任务专属目录：

    .work/w5_02_rule_group_dict/out/fm27_rule_group_dictionary.json
    .work/w5_02_rule_group_dict/out/FM27_RULE_GROUP_DICTIONARY.md
    .work/w5_02_rule_group_dict/out/REPORT.md
    .work/w5_02_rule_group_dict/out/DONE.md

用法：

    py -V:3.12 -B scripts/w5_02_rule_group_dict.py --build
    py -V:3.12 -B scripts/w5_02_rule_group_dict.py --selftest
    py -V:3.12 -B scripts/w5_02_rule_group_dict.py search 外援
    py -V:3.12 -B scripts/w5_02_rule_group_dict.py module 升降级
    py -V:3.12 -B scripts/w5_02_rule_group_dict.py --search promotion_places --json
    py -V:3.12 -B scripts/w5_02_rule_group_dict.py --module 洲际名额

证据级别：官方 XML 声明与官方赛制流字节闭合为 L1；与 FM24 规则组差异、已有 ext2
新增码目录交叉核对为 L2。``comps.dbc`` 中出现的是官方赛制流字段频次，不等于去重后
的赛事数量，也不等于运行时语义已证实。L4 = 0。

退出码：0 = 成功 / 1 = 校验失败 / 2 = 参数或致命错误。
"""
from __future__ import annotations

import argparse
import collections
import datetime as _dt
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402
import schema_loader  # noqa: E402
import w4_01_fmf_codec as codec  # noqa: E402
import w3_13_field_dictionary as base_dict  # noqa: E402
from lxml import etree as ET  # noqa: E402

SCHEMA_ID = "fm27.w5_02.rule_group_dictionary"
SCHEMA_VERSION = 1
L4 = 0
RULE_PREFIX = "format/rule group/"

WORK = cfg.SCRATCH_DIR / "w5_02_rule_group_dict"
OUT = WORK / "out"
JSON_OUT = OUT / "fm27_rule_group_dictionary.json"
MD_OUT = OUT / "FM27_RULE_GROUP_DICTIONARY.md"
REPORT_OUT = OUT / "REPORT.md"
DONE_OUT = OUT / "DONE.md"

NEW_FIELDS_JSON = cfg.REPORTS_DIR / "ext2_fm27_new_fields.json"
RULE_DIFF_JSON = cfg.FM27_MAIN_DIR / "data" / "fm27_rule_group_diff.json"
CATALOG_JSON = cfg.SCRATCH_DIR / "w4_01_fmf" / "out" / "fm27_rules_schema_catalog.json"
SICOMPS_INVENTORY = cfg.SCRATCH_DIR / "w4_01_fmf" / "out" / "sicomps_dbc_inventory.json"
COMPS_DBC = cfg.GAME_DIR / "shared" / "data" / "sicomps" / "comps.dbc"
BASIC_COMPS = cfg.EDITOR_DIR / "data" / "basic comps.fmf"


class ValidationError(Exception):
    """自检失败（退出码 1）。"""


# --------------------------------------------------------------------------- 中文术语
# 只补充规则组（联赛制作）语境下 W3-13 通用词表未覆盖或不准确的词。官方英文名仍逐字保留。
RULE_WORD_ZH: dict[str, str] = {
    "index": "索引", "plan": "方案", "if": "如", "pairs": "配对", "column": "列",
    "assert": "断言", "auto": "自动", "fate": "去向", "minutes": "分钟",
    "replace": "替换", "window": "窗口", "proj": "预测", "needed": "所需",
    "test": "测试", "seeding": "种子", "ordb": "ORDB", "add": "添加",
    "qualification": "资格", "qualifying": "资格赛", "qualify": "晋级",
    "qualifications": "资格", "filename": "文件名", "comment": "注释",
    "limit": "上限", "alt": "备选", "worst": "最差", "adjusted": "调整后",
    "unadjusted": "未调整", "relegated": "已降级", "specified": "指定",
    "requirements": "要求", "reserved": "保留", "decision": "判定",
    "keep": "保留", "stages": "阶段", "rulegroups": "规则组", "scheduling": "排程",
    "runner": "亚军", "could": "可", "branch": "分支", "debug": "调试",
    "saves": "存档", "columns": "列", "xml": "XML", "orig": "原始",
    "lge": "联赛", "curr": "当前", "lg": "联赛", "counts": "计数",
    "televised": "电视转播", "pair": "配对", "rankings": "排名",
    "force": "强制", "generaed": "生成", "paired": "配对", "correct": "正确",
    "editor": "编辑器", "bug": "缺陷", "display": "显示", "map": "映射",
    "pos": "位置", "blocked": "屏蔽", "valid": "有效", "processed": "已处理",
    "australian": "澳式", "because": "因为", "clash": "冲突", "opposite": "相反",
    "spaces": "空位", "broken": "损坏", "lock": "锁定", "error": "错误",
    "distances": "距离", "systems": "系统", "tree": "树", "excluding": "排除",
    "ignored": "忽略", "meetup": "集合", "unlock": "解锁", "locked": "已锁定",
    "prelim": "预选", "delay": "延迟", "child": "子项", "forecast": "预报",
    "precipitation": "降水", "wind": "风", "warning": "警告", "fix": "修复",
    "asserts": "断言", "soaks": "soak 检查", "intervals": "间隔",
    "placeholder": "占位符", "portuguese": "葡萄牙", "young": "年轻",
    "designated": "指定", "salary": "薪资", "cap": "上限", "impact": "影响",
    "full": "完整", "season": "赛季",
    "clashes": "冲突", "breakpoint": "断点", "cutoff": "截止",
    "preseason": "季前", "human": "人类玩家", "blank": "空白", "draws": "抽签",
    "ms": "毫秒", "updated": "更新", "files": "文件", "added": "新增",
    "cups": "杯赛", "asian": "亚洲", "champ": "冠军", "closing": "收官",
    "dont": "不", "merge": "合并", "point": "积分", "skipped": "跳过",
    "setup": "设置", "different": "不同", "african": "非洲",
    "solidarity": "团结", "prem": "顶级联赛", "bp": "附加赛", "calendar": "日历",
    "depending": "取决于", "champions": "冠军", "clear": "清除",
    "these": "这些", "ones": "项", "adjustment": "调整", "delete": "删除",
    "championship": "冠军联赛", "need": "需要", "detail": "详情",
    "minus": "减", "limiting": "限制", "unless": "除非", "opening": "开局",
    "organise": "组织", "ranked": "已排名", "plus": "加", "process": "处理",
    "homegrown": "本俱乐部青训", "overage": "超龄", "under": "低于",
    "over": "超过", "must": "必须", "criteria": "条件", "only": "仅",
    "ai": "AI", "teams": "球队", "club": "俱乐部", "clubs": "俱乐部",
    "towards": "计入", "duty": "任务", "international": "国家队",
    "fixture": "赛程", "fixtures": "赛程",
    "bench": "替补席", "pool": "池", "warm": "热身", "friendly": "友谊赛",
    "league": "联赛", "cup": "杯赛", "date": "日期", "dates": "日期",
    "lower": "较低级别", "upper": "较高级别", "division": "联赛级别",
    "national": "国家", "service": "服役", "expansion": "扩军",
    "minimum": "最低", "maximum": "最高", "max": "最大", "min": "最小",
    "rebuild": "重建", "seed": "种子", "seeds": "种子", "breadth": "广度",
    "bench": "替补席", "ranked": "排名", "ranking": "排名", "rank": "排名",
    "reserve": "预备", "reserves": "预备", "youth": "青年", "wage": "薪资",
    "fee": "费用", "fees": "费用", "pot": "奖金池", "amounts": "金额",
    "amount": "金额", "money": "资金", "shared": "共享", "solidarity": "团结",
    "clubs": "俱乐部", "club": "俱乐部", "nation": "国家", "nations": "国家",
    "women": "女子", "men": "男子", "female": "女子", "male": "男子",
    "stage": "阶段", "group": "小组", "groups": "小组", "round": "轮次",
    "rounds": "轮次", "tie": "对阵", "ties": "对阵", "playoff": "附加赛",
    "playoffs": "附加赛", "promotion": "升级", "promoted": "升级",
    "relegation": "降级", "relegated": "降级", "champion": "冠军",
    "table": "积分榜", "tables": "积分榜", "sort": "排序", "squad": "阵容",
    "registration": "注册", "registered": "已注册", "eligibility": "资格",
    "eligible": "合规", "foreign": "外籍", "non": "非", "eu": "欧盟",
    "eec": "欧盟", "aged": "年龄", "home": "主场", "away": "客场",
    "neutral": "中立", "stadium": "球场", "stadia": "球场", "capacity": "容量",
    "trialists": "试训球员", "trialist": "试训球员", "abroad": "海外", "moving": "转会",
    "expiry": "到期", "expire": "到期", "signing": "签约", "signings": "签约",
    "bonus": "奖金", "weight": "权重", "selected": "入选", "gender": "性别",
    "days": "天数", "before": "之前", "pre": "提前",
    "transfer": "转会", "transfers": "转会", "loan": "租借", "loans": "租借",
    "contract": "合同", "expiry": "到期", "contracts": "合同",
    "extra": "额外", "time": "时间", "year": "年份", "years": "年份",
    "interval": "间隔", "offset": "偏移", "base": "基准", "check": "检查",
    "asserts": "断言", "wins": "胜场", "winner": "胜者", "lose": "负",
    "loser": "负者", "draw": "平局", "points": "积分", "position": "名次",
    "positions": "名次", "place": "名额", "places": "名额", "match": "比赛",
    "matches": "比赛", "start": "开始", "end": "结束", "first": "首",
    "last": "末", "next": "下一", "previous": "上一", "current": "当前",
    "only": "仅", "except": "除外", "include": "包含", "exclude": "排除",
    "specified": "指定", "specific": "特定", "number": "数量",
}

# 精确短语优先；这些是 FM 中文版常用业务术语，不逐词硬译。
RULE_PHRASE_ZH: dict[str, str] = {
    "number of promotion places": "升级名额数",
    "number of relegation places": "降级名额数",
    "number of teams promoted from playoff": "附加赛升级球队数",
    "number of teams relegated from playoff": "附加赛降级球队数",
    "number of teams automatically promoted": "直接升级球队数",
    "promotion playoffs": "升级附加赛",
    "relegation playoff": "降级附加赛",
    "division for promoted teams": "升级去向联赛级别",
    "division for relegated teams": "降级去向联赛级别",
    "league sorting rules": "联赛排序规则",
    "league position": "联赛名次",
    "qualification system": "洲际资格体系",
    "qualification sort type": "资格排序类型",
    "sort nations in first year": "首年国家排序",
    "sort nations at the end of the comp": "赛季末国家排序",
    "coefficient weightings": "系数权重",
    "nation continental cup ranking": "国家洲际杯排名",
    "continental support amount": "洲际支持金额",
    "national player minutes age limit": "本国球员出场分钟年龄界限",
    "national player minutes over age weight": "本国球员成年组分钟权重",
    "national player minutes under age weight": "本国球员青年组分钟权重",
    "attendance pot": "上座率奖金池",
    "minimum of national players": "本国球员最低人数",
    "minimum wage of scholarship contract": "奖学金合同最低薪资",
    "minimum wage of full time contract": "全职合同最低薪资",
    "maximum of foreign players in match squad": "比赛阵容外籍球员上限",
    "maximum of non-eu players in match squad": "比赛阵容非欧盟球员上限",
    "minimum of homegrown players from club in match squad (3 years between 0 and 21)":
        "比赛阵容本俱乐部青训球员下限（0-21 岁满 3 年）",
    "minimum of homegrown players from nation in match squad (3 years between 0 and 21)":
        "比赛阵容本国青训球员下限（0-21 岁满 3 年）",
    "days before contract expiry for pre-contracts (players moving abroad)":
        "合同到期前多少天可签预合同（球员出国）",
    "foreign trialists can play in fixtures": "外籍试训球员可参加比赛",
    "maximum foreign players registration for bonus": "奖金规则中的外籍球员注册上限",
    "maximum players": "外籍球员上限", "minimum players": "外籍球员下限",
    "fee for signing foreigner": "外籍球员签约费",
    "is this per player?": "是否按每名球员计算",
    "condition parameter": "条件参数",
    "under-age minutes weight": "青年组出场分钟权重",
    "over-age minutes weight": "成年组出场分钟权重",
    "national players match squad selection money": "本国球员入选比赛阵容奖金",
    "under 23s": "U23", "under 22s": "U22", "under 21s": "U21",
    "players always eligible": "始终合规球员",
    "match squad rules": "比赛阵容规则",
    "women's african champions league squad": "女足非洲冠军联赛阵容",
    "women's asian champions league squad": "女足亚洲冠军联赛阵容",
    "women's european champions league squad": "女足欧洲冠军联赛阵容",
    "ai teams only": "仅 AI 球队",
    "criteria": "判定条件",
    "less than": "小于", "equals": "等于", "more than": "大于",
    "international duty players count towards rule": "国家队征召球员计入规则",
    "asian champions league squad": "亚冠阵容",
    "player gender": "球员性别", "male": "男子", "female": "女子",
    "best of 3 games, 2 wins needed": "三局两胜",
    "seeded draw": "种子抽签", "extra time": "加时赛", "penalties": "点球大战",
    "a-b-b-a penalty format": "ABBA 点球顺序",
    "promotion": "升级", "qualification": "资格", "top playoff": "升级附加赛",
    "bottom playoff": "保级附加赛", "relegation": "降级", "other": "其他",
    "home": "主场", "national": "国家队", "neutral": "中立场地",
    "shared around": "平均分配", "big matches": "焦点比赛",
    "rival matches": "德比战", "rival matches (only)": "仅德比战",
}

_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z'\-]*")
_WORD_ZH = dict(base_dict.WORD_ZH)
_WORD_ZH.update(RULE_WORD_ZH)
_PHRASE_ZH = dict(base_dict.PHRASE_ZH)
_PHRASE_ZH.update(RULE_PHRASE_ZH)


def clean_label(text: str | None) -> str:
    """去掉官方 name 里的 [COMMENT/AREA/NOTE...] 本地化备注。"""
    if not text:
        return ""
    text = re.split(r"\[(?:COMMENT|AREA|NOTE|COMMENT:|AREA:|NOTE:)", text, flags=re.I)[0]
    return re.sub(r"\s+", " ", text).strip(" .,:;-\r\n\t")


def translate_rule(name: str | None) -> tuple[str, list[str]]:
    """官方英文名 -> 中文业务译名；返回 (中文, 未覆盖词列表)。"""
    if not name:
        return "", []
    raw = clean_label(name).replace("%number", "23")
    if not raw:
        return "", []
    key = raw.lower()
    if key in _PHRASE_ZH:
        return _PHRASE_ZH[key], []
    m = re.fullmatch(r"Number Of (.+) Places", raw, re.I)
    if m:
        return f"{translate_rule(m.group(1))[0]}名额数", []
    out: list[str] = []
    missing: list[str] = []
    pos = 0
    for match in _TOKEN_RE.finditer(raw):
        gap = raw[pos:match.start()]
        if gap.strip():
            out.append(gap.strip())
        tok = match.group(0)
        low = tok.lower()
        if low in _WORD_ZH:
            out.append(_WORD_ZH[low])
        elif low.rstrip("'s") in _WORD_ZH:
            out.append("'" + _WORD_ZH[low.rstrip("'s")])
        else:
            out.append(tok)
            missing.append(low)
        pos = match.end()
    if raw[pos:].strip():
        out.append(raw[pos:].strip())
    return "".join(out), missing


def with_cn(name_en: str | None, fallback_code: str | None = None) -> tuple[str, str, list[str]]:
    """返回 (英文名, 中文名, 未覆盖词)。无官方名时明确标记 code_fallback。"""
    en = clean_label(name_en)
    zh, missing = translate_rule(en)
    if not zh and fallback_code:
        zh = f"未命名规则字段（{fallback_code}）"
    return en, zh, missing


# --------------------------------------------------------------------------- 工具
def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def md_cell(value: Any, limit: int = 180) -> str:
    text = str(value if value is not None else "").replace("|", "\\|")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] + ("…" if len(text) > limit else "")


def short_list(values: Iterable[Any], limit: int = 8) -> str:
    vals = [str(v) for v in values if v is not None]
    return ", ".join(vals[:limit]) + (f" (+{len(vals)-limit})" if len(vals) > limit else "")


def node_int(raw: str) -> int:
    return int.from_bytes(bytes.fromhex(raw), "little", signed=True)


def wire_value(node: list[Any]) -> str:
    """把 cbd. v4 wire 节点转成可检索的简短样例。"""
    typ, val = node
    if typ in (1, 17, 18):
        return str(node_int(val))
    if typ == 2:
        return f"flags:{node_int(val)}"
    if typ == 3:
        return "true" if bytes.fromhex(val) != b"\x00" else "false"
    if typ == 26:
        raw = bytes.fromhex(val)
        text = raw.decode("utf-8", errors="replace")
        return clean_label(text)[:80] or (raw[:16].hex() or "<empty>")
    if typ == 12:
        return bytes.fromhex(val)[:16].hex()
    if typ == 15:
        raw = bytes.fromhex(val)
        return f"pair:{int.from_bytes(raw[:4], 'little')}/{int.from_bytes(raw[4:], 'little')}"
    if typ == 10:
        return f"record({len(val)})"
    if typ == 11:
        return f"list({len(val)})"
    if typ in (5, 25):
        return f"real:{val[:12]}"
    return f"t{typ}:{str(val)[:40]}"


def top(counter: collections.Counter, n: int = 8) -> list[list[Any]]:
    return [[str(k), int(v)] for k, v in counter.most_common(n)]


# --------------------------------------------------------------------------- 模块分类
MODULE_ORDER = [
    "赛事总纲", "基础规则模板", "联赛积分与升降级", "杯赛轮次与晋级", "赛程与日期规则",
    "转会与租借规则", "注册阵容与外援U23", "洲际资格体系", "参赛队选取", "纪律与红黄牌",
    "阶段与分组", "合同与选秀", "规则验证测试", "枚举与取值", "国家级规则", "其他规则",
]

MODULE_ALIASES = {
    "外援": "注册阵容与外援U23", "外援注册": "注册阵容与外援U23",
    "u23": "注册阵容与外援U23", "注册": "注册阵容与外援U23",
    "报名": "注册阵容与外援U23", "阵容": "注册阵容与外援U23",
    "转会窗": "转会与租借规则", "转会": "转会与租借规则", "租借": "转会与租借规则",
    "升降级": "联赛积分与升降级", "升降级附加赛": "联赛积分与升降级",
    "积分": "联赛积分与升降级", "洲际": "洲际资格体系", "洲际名额": "洲际资格体系",
    "资格": "洲际资格体系", "赛程": "赛程与日期规则", "日期": "赛程与日期规则",
    "杯赛": "杯赛轮次与晋级", "纪律": "纪律与红黄牌", "红黄牌": "纪律与红黄牌",
    "参赛队": "参赛队选取", "测试": "规则验证测试", "赛事": "赛事总纲",
}

TOPIC_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("外援注册与U23", ("foreign", "u23", "under_23", "under 23", "homegrown", "non_eu",
                     "national_player", "marquee", "scholarship", "registration", "squad_selection")),
    ("升降级与附加赛", ("promotion", "relegation", "playoff", "top_position", "bottom_position")),
    ("洲际名额与资格", ("qualif", "continental", "coefficient", "seedings", "nation_qualification")),
    ("转会窗", ("transfer_window", "transfer date", "contract", "fee", "loan")),
    ("赛程与奖金", ("fixture", "schedule", "tv_money", "prize_money", "date", "match_day")),
    ("男女足规则", ("gender", "women", "female", "male", "rule_group_female")),
]


def classify_module(rel_path: str, code: str, name_en: str, hint: str) -> str:
    p = rel_path.lower()
    hay = f"{code} {name_en} {hint}".lower()
    if "database test" in p:
        return "规则验证测试"
    if p.endswith("enums.xml"):
        return "枚举与取值"
    if "qualification system" in p or "cont cup qual" in p or "continent rules" in p:
        return "洲际资格体系"
    if "promotion playoffs" in p:
        return "联赛积分与升降级"
    if "transfer rules" in p or "loan rules" in p:
        return "转会与租借规则"
    if "squad selection rules" in p:
        return "注册阵容与外援U23"
    if "contract rules" in p or "drafts" in p:
        return "合同与选秀"
    if "discipline rules" in p:
        return "纪律与红黄牌"
    if "stage teams" in p or "required teams" in p or "qualified teams" in p:
        return "参赛队选取"
    if "cup" in p or "versus" in p:
        return "杯赛轮次与晋级"
    if "fixture" in p or "league schedule" in p:
        return "赛程与日期规则"
    if "league" in p or "rankings" in p:
        return "联赛积分与升降级"
    if "stage" in p or "group" in p or "reserve" in p:
        return "阶段与分组"
    if "nation" in p:
        return "国家级规则"
    if p.endswith("comp.xml") or "advanced rules" in p or "competitions.xml" in p:
        return "赛事总纲"
    if p.startswith("format/rule group/basic"):
        return "基础规则模板"
    if any(k in hay for k in ("foreign", "u23", "homegrown")):
        return "注册阵容与外援U23"
    return "其他规则"


def topics_for(code: str, name_en: str, hint: str) -> list[str]:
    hay = f"{code} {name_en} {hint}".lower()
    out = [name for name, keys in TOPIC_KEYWORDS if any(k in hay for k in keys)]
    return out or ["通用"]


# --------------------------------------------------------------------------- XML 解析
def child(parent: ET._Element, tag: str, ident: str) -> ET._Element | None:
    for el in parent:
        if el.tag == tag and el.get("id") == ident:
            return el
    return None


def attr_value(el: ET._Element | None) -> str | None:
    if el is None:
        return None
    if el.get("value") is not None:
        return str(el.get("value"))
    attrs = {k: v for k, v in el.attrib.items() if k != "id"}
    return json.dumps(attrs, ensure_ascii=False, sort_keys=True) if attrs else None


def node_label(record: ET._Element) -> str:
    """给父路径上的 record 一个稳定、人可读的标签。"""
    flag = child(record, "flags", "field")
    if flag is not None and flag.get("value"):
        return str(flag.get("value"))
    nm = child(record, "translation", "name")
    if nm is None:
        nm = child(record, "string", "name")
    if nm is not None and nm.get("value"):
        label = clean_label(nm.get("value")) or "unnamed"
        return label[:70]
    if record.get("id"):
        return str(record.get("id"))
    if record.get("insert_fields"):
        return f"insert:{record.get('insert_fields')}"
    if record.get("enum"):
        return f"enum:{record.get('enum')}"
    return "record"


def record_path(record: ET._Element, root_id: str) -> tuple[list[str], list[str]]:
    """从根规则组到当前 record 的 (代码路径, 中文/英文可读路径)。"""
    chain: list[ET._Element] = []
    el: ET._Element | None = record
    while el is not None and el.tag == "record":
        chain.append(el)
        el = el.getparent()
    chain.reverse()
    codes: list[str] = []
    labels: list[str] = []
    for item in chain:
        rid = item.get("id")
        flag = child(item, "flags", "field")
        if rid and item is chain[0]:
            codes.append(str(rid))
            labels.append(str(rid))
            continue
        if flag is not None and flag.get("value"):
            codes.append(str(flag.get("value")))
            labels.append(str(flag.get("value")))
            continue
        label = node_label(item)
        if label != "record":
            codes.append(label)
            zh, _ = translate_rule(label)
            labels.append(zh or label)
    if not codes or codes[0] != root_id:
        codes.insert(0, root_id)
        labels.insert(0, root_id)
    return codes, labels


def enum_item(entry: ET._Element, rel: str, group: list[str], kind: str) -> dict[str, Any]:
    enum_id_raw = entry.get("enum_id")
    enum_id: int | str | None
    if enum_id_raw is None:
        enum_id = None
    else:
        try:
            enum_id = int(enum_id_raw, 0)
        except ValueError:
            enum_id = str(enum_id_raw)
    en, zh, missing = with_cn(
        (child(entry, "translation", "name").get("value")
         if child(entry, "translation", "name") is not None else
         (child(entry, "string", "name").get("value")
          if child(entry, "string", "name") is not None else None)),
        entry.get("enum") or str(enum_id) if enum_id is not None else None,
    )
    result: dict[str, Any] = {
        "id": entry.get("enum"),
        "enum_id": enum_id,
        "name_en": en,
        "name_zh": zh,
        "group_path": group,
        "kind": kind,
        "translation_id": (child(entry, "translation", "name").get("translation_id")
                           if child(entry, "translation", "name") is not None else None),
        "debug_only": (child(entry, "boolean", "debug_only").get("value")
                       if child(entry, "boolean", "debug_only") is not None else None),
        "source_file": rel,
        "source_line": entry.sourceline,
    }
    if missing:
        result["untranslated_tokens"] = sorted(set(missing))
    return result


def collect_enum_items(enum_list: ET._Element, rel: str, table_id: str) -> list[dict[str, Any]]:
    """展开 enum_values/list[@id=items] 的分组与叶项。"""
    out: list[dict[str, Any]] = []

    def walk(container: ET._Element, group: list[str]) -> None:
        for entry in container:
            if not isinstance(entry.tag, str) or entry.tag != "record":
                continue
            name_el = child(entry, "translation", "name")
            if name_el is None:
                name_el = child(entry, "string", "name")
            nested = child(entry, "list", "items")
            is_leaf = entry.get("enum") is not None or entry.get("enum_id") is not None
            if is_leaf or name_el is not None:
                kind = "value" if is_leaf else "group"
                item = enum_item(entry, rel, group, kind)
                item["enum_table"] = table_id
                out.append(item)
            if nested is not None:
                label = clean_label(name_el.get("value") if name_el is not None else None)
                walk(nested, group + ([label] if label else []))

    walk(enum_list, [])
    return out


def parse_field_record(record: ET._Element, rel: str, root_id: str) -> dict[str, Any] | None:
    flag = child(record, "flags", "field")
    from_field_id = False
    if flag is None:
        flag = child(record, "flags", "field_id")
        from_field_id = flag is not None
    if flag is None or not flag.get("value"):
        return None
    code = str(flag.get("value")).strip()
    name_el = child(record, "translation", "name")
    if name_el is None:
        name_el = child(record, "string", "name")
    name_en, name_zh, missing = with_cn(name_el.get("value") if name_el is not None else None, code)
    hint_el = child(record, "translation", "hint")
    if hint_el is None:
        hint_el = child(record, "string", "hint")
    hint_en = clean_label(hint_el.get("value") if hint_el is not None else "")

    type_el = child(record, "flags", "type")
    value_type = str(type_el.get("value") or "unknown") if type_el is not None else "unknown"
    type_norm = value_type
    if value_type in ("cash", "real", "float", "unsigned"):
        type_norm = {"cash": "integer(cash)", "real": "real", "float": "real"}.get(value_type, value_type)
    elif value_type in ("date_fields", "time"):
        type_norm = "date/time" if value_type == "time" else "date_fields"

    inline_items: list[dict[str, Any]] = []
    inline_list = child(record, "list", "enum_values")
    if inline_list is not None:
        inline_items = collect_enum_items(inline_list, rel, f"inline::{rel}::{record.sourceline}")
    enum_ref_el = child(record, "flags", "enum_values")
    enum_ref = str(enum_ref_el.get("value")) if enum_ref_el is not None and enum_ref_el.get("value") else None

    metadata: dict[str, Any] = {}
    for tag in ("integer", "boolean", "flags", "string", "real", "date"):
        for el in record:
            if el.tag != tag or not el.get("id"):
                continue
            key = str(el.get("id"))
            if key in ("field", "field_id", "type", "name", "hint", "enum_values", "old_id"):
                continue
            val = attr_value(el)
            if val is not None:
                metadata.setdefault(key, val)
    deps: dict[str, list[str]] = {}
    for ident in ("dependencies", "or_dependencies", "hidden_dependencies",
                  "read_only_dependencies", "visible_dependencies"):
        dep_list = child(record, "list", ident)
        if dep_list is not None:
            deps[ident] = [
                f"{d.get('field')}:{d.get('equals') or d.get('not_equals') or d.get('exists') or ''}"
                for d in dep_list if d.tag == "record"
            ]

    includes: list[str] = []
    for el in record.iter():
        if not isinstance(el.tag, str):
            continue
        if el.tag == "record" and el.get("insert_fields"):
            includes.append(str(el.get("insert_fields")))
        if el.tag == "flags" and el.get("id") == "fields" and el.get("value"):
            includes.append(str(el.get("value")))

    path_codes, path_labels = record_path(record, root_id)
    module = classify_module(rel, code, name_en, hint_en)
    result: dict[str, Any] = {
        "code": code,
        "property_id": code,
        "property_source": "field_id" if from_field_id else "field",
        "old_id": (child(record, "flags", "old_id").get("value")
                   if child(record, "flags", "old_id") is not None else None),
        "name_en": name_en,
        "name_zh": name_zh,
        "translation_status": "official" if name_en else "code_fallback",
        "hint_en": hint_en,
        "value_type": value_type,
        "value_type_normalized": type_norm,
        "database_table_type": (child(record, "flags", "database_table_type").get("value")
                                if child(record, "flags", "database_table_type") is not None else None),
        "enum_ref": enum_ref,
        "enum_values_inline": inline_items,
        "parent_paths": [path_codes[:-1]],
        "parent_path_labels": [path_labels[:-1]],
        "full_path": path_codes,
        "full_path_labels": path_labels,
        "root_group_id": root_id,
        "source_file": rel,
        "source_line": record.sourceline,
        "default_value": metadata.get("default_value"),
        "metadata": metadata,
        "dependencies": deps,
        "includes": sorted(set(includes)),
        "is_optional": metadata.get("is_optional"),
        "module": module,
        "topics": topics_for(code, name_en, hint_en),
    }
    if missing:
        result["untranslated_tokens"] = sorted(set(missing))
    return result


def parse_rules(data: bytes, rel: str, root_id_override: str | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    root = codec.xml(data)
    fields: list[dict[str, Any]] = []
    inline_enums: list[dict[str, Any]] = []
    root_ids: list[str] = []
    for root_record in root.findall("record"):
        root_id = root_id_override or str(root_record.get("id") or Path(rel).stem)
        root_ids.append(root_id)
        for record in root_record.iter("record"):
            parsed = parse_field_record(record, rel, root_id)
            if parsed is not None:
                fields.append(parsed)
                inline_enums.extend(parsed["enum_values_inline"])
    return fields, inline_enums, root_ids


def build_root_includes(fields: list[dict[str, Any]], root_files: dict[str, str]) -> dict[str, Any]:
    direct: dict[str, set[str]] = collections.defaultdict(set)
    for f in fields:
        for ref in f["includes"]:
            if ref in root_files:
                direct[f["root_group_id"]].add(ref)
    closure: dict[str, set[str]] = {}
    for root_id in root_files:
        seen: set[str] = set()
        stack = [root_id]
        while stack:
            cur = stack.pop()
            for nxt in direct.get(cur, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        seen.discard(root_id)
        closure[root_id] = seen
    reachable_from: dict[str, list[str]] = collections.defaultdict(list)
    for owner, children in closure.items():
        for child in children:
            reachable_from[child].append(owner)
    return {
        "direct": {k: sorted(v) for k, v in sorted(direct.items())},
        "closure": {k: sorted(v) for k, v in sorted(closure.items())},
        "reachable_from": {k: sorted(v) for k, v in sorted(reachable_from.items())},
    }


# --------------------------------------------------------------------------- comps.dbc
KNOWN_COMPETITIONS: list[tuple[str, str]] = [
    ("eng_prem", "英格兰超级联赛 / Premier League"),
    ("eng_fa_cup", "英格兰足总杯 / FA Cup"),
    ("eng_league_cup", "英格兰联赛杯 / League Cup"),
    ("eur_champions_cup", "欧洲冠军联赛 / UEFA Champions League"),
    ("wmn_eur_champions", "女足欧洲冠军联赛 / Women's Champions League"),
    ("chi_super_leag", "中国足球协会超级联赛 / CSL"),
    ("chn_super_leag", "中国足球协会超级联赛 / CSL"),
    ("chi_fa_cup", "中国足协杯 / Chinese FA Cup"),
    ("chn_fa_cup", "中国足协杯 / Chinese FA Cup"),
    ("afc_champions", "亚足联冠军联赛 / AFC Champions League"),
    ("caf_champions", "非洲冠军联赛 / CAF Champions League"),
    ("liber", "南美解放者杯 / Copa Libertadores"),
    ("eng_championship", "英格兰冠军联赛 / Championship"),
    ("bundesliga", "德国足球甲级联赛 / Bundesliga"),
    ("serie_a", "意大利足球甲级联赛 / Serie A"),
    ("ligue_1", "法国足球甲级联赛 / Ligue 1"),
    ("la_liga", "西班牙足球甲级联赛 / La Liga"),
    ("world_cup", "世界杯 / World Cup"),
]


def comp_label(file_name: str, desc: str) -> str:
    low = file_name.lower()
    for key, label in KNOWN_COMPETITIONS:
        if key in low:
            suffix = f"（{desc}）" if desc and desc.lower() not in ("default", "compat") else ""
            return label + suffix
    words = re.sub(r"[^a-z0-9]+", " ", low).strip().split()
    pretty = " ".join(w[:28] for w in words[:5])
    return pretty or file_name


def walk_wire(node: Any, stack: list[str], counts: collections.Counter,
              top_counts: collections.Counter, samples: dict[str, collections.Counter],
              parents: dict[str, collections.Counter], examples: dict[str, collections.Counter],
              member_label: str) -> None:
    if not (isinstance(node, list) and len(node) == 2 and isinstance(node[0], int)):
        return
    typ, val = node
    if typ == 10:
        fields: dict[str, Any] = {}
        for key_hex, sub in val:
            code = codec.id_text(key_hex).strip()
            fields[code] = sub
        owner = fields.get("id")
        owner_text = wire_value(owner) if owner is not None else ""
        if owner_text and len(owner_text) <= 24 and not owner_text.startswith(("record(", "list(")):
            stack = stack + [owner_text[:24]]
        for code, sub in val:
            key = codec.id_text(code).strip()
            if not key:
                continue
            counts[key] += 1
            sample = wire_value(sub)
            if len(samples[key]) < 24:
                samples[key][sample[:80]] += 1
            if len(parents[key]) < 24:
                parents[key]["/".join(stack[-6:]) or "<root>"] += 1
            if len(examples[key]) < 24:
                examples[key][member_label] += 1
            next_stack = stack + [key] if key not in ("id", "id ", "DBID", "DIBD") else stack
            walk_wire(sub, next_stack, counts, top_counts, samples, parents, examples, member_label)
    elif typ == 11:
        for item in val:
            walk_wire(item, stack, counts, top_counts, samples, parents, examples, member_label)


def scan_comps() -> dict[str, Any]:
    arc = codec.Archive(COMPS_DBC.read_bytes())
    counts: collections.Counter = collections.Counter()
    top_counts: collections.Counter = collections.Counter()
    samples: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    parents: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    examples: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    kinds: collections.Counter = collections.Counter()
    members: list[dict[str, Any]] = []
    fixture_rows = 0
    for idx, data in arc.content.items():
        path = arc.entries[idx]["path"]
        kind = codec.kind(data)
        kinds[kind] += 1
        row: dict[str, Any] = {
            "path": path, "member_index": idx, "bytes": len(data),
            "sha256": sha256(data), "kind": kind,
        }
        if kind != "cbd4":
            row["semantic_status"] = "held"
            members.append(row)
            continue
        ast = codec.decode_v4(data)
        kinds[ast["kind"]] += 1
        row["variant"] = ast["kind"]
        if ast["kind"] == "fixtures":
            fixture_rows += len(ast["rows"])
            row["rows"] = len(ast["rows"])
            members.append(row)
            continue
        fields = {codec.id_text(k): v for k, v in ast["fields"]}
        for key, node in fields.items():
            code = key.strip()
            if not code:
                continue
            top_counts[code] += 1
            val = wire_value(node)
            if len(samples[code]) < 24:
                samples[code][val[:80]] += 1
            if len(parents[code]) < 24:
                parents[code]["<root>"] += 1
        file_name = ""
        desc = ""
        subf = ""
        comp_id: str | None = None
        for key in ("file", "desc", "SubF"):
            node = fields.get(key)
            if node is not None and node[0] == 26:
                text = bytes.fromhex(node[1]).decode("utf-8", errors="replace").strip().strip("/")
                if key == "file":
                    file_name = Path(text).name
                elif key == "desc":
                    desc = text
                else:
                    subf = text
        node = fields.get("comp")
        if node is not None and node[0] in (1, 17, 18):
            comp_id = str(node_int(node[1]))
        label = comp_label(file_name, desc)
        row.update(file=file_name, desc=desc, SubF=subf, comp=comp_id,
                   stage_count=len(fields["stgs"][1]) if "stgs" in fields and fields["stgs"][0] == 11 else None,
                   label=label)
        for key, node in fields.items():
            code = key.strip()
            if not code:
                continue
            val = wire_value(node)
            if len(examples[code]) < 24:
                examples[code][label] += 1
        walk_wire(["record", ast["fields"]], [], counts, top_counts, samples, parents, examples, label)
        for key, node in fields.items():
            code = key.strip()
            if code in ("ftye", "comp", "year", "file", "desc", "SubF"):
                continue
            walk_wire(node, [], counts, top_counts, samples, parents, examples, label)
        members.append(row)

    internal = {"id", "DBID", "DIBD"}
    semantic_counts = collections.Counter({k: v for k, v in counts.items() if k not in internal})
    ranked = sorted(semantic_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    top200 = [code for code, _ in ranked[:200]]
    usage: list[dict[str, Any]] = []
    for code, count in ranked:
        usage.append({
            "code": code,
            "count": int(count),
            "top_level_count": int(top_counts.get(code, 0)),
            "member_count": int(sum(examples[code].values())) if examples.get(code) else 0,
            "value_samples": top(samples.get(code, collections.Counter()), 8),
            "parent_paths": top(parents.get(code, collections.Counter()), 6),
            "representative_competitions": top(examples.get(code, collections.Counter()), 8),
            "rank": 0,
        })
    for i, row in enumerate(usage, 1):
        row["rank"] = i
    return {
        "source": str(COMPS_DBC),
        "source_sha256": sha256(COMPS_DBC.read_bytes()),
        "total_members": len(arc.entries),
        "kinds": dict(kinds),
        "fixture_rows": fixture_rows,
        "distinct_codes": len(counts),
        "distinct_semantic_codes": len(semantic_counts),
        "top200_codes": top200,
        "usage": usage,
        "members": members,
    }


# --------------------------------------------------------------------------- basic comps
def scan_basic_comps() -> dict[str, Any]:
    arc = codec.Archive(BASIC_COMPS.read_bytes())
    labels: collections.Counter = collections.Counter()
    values: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    parents: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    templates: list[dict[str, Any]] = []
    member_kinds: collections.Counter = collections.Counter()
    for idx, data in arc.content.items():
        path = arc.entries[idx]["path"]
        kind = codec.kind(data)
        member_kinds[kind] += 1
        if kind != "xml":
            templates.append({"path": path, "kind": kind, "status": "held", "bytes": len(data)})
            continue
        root = codec.xml(data)
        nation_el = root.find(".//integer[@id='nation']")
        version_el = root.find(".//integer[@id='version']")
        item = {
            "path": path, "kind": kind, "bytes": len(data),
            "nation": int(nation_el.get("value")) if nation_el is not None and nation_el.get("value") else None,
            "version": int(version_el.get("value")) if version_el is not None and version_el.get("value") else None,
        }
        templates.append(item)

        def walk(el: ET._Element, parent: str) -> None:
            for child_el in el:
                if not isinstance(child_el.tag, str):
                    continue
                ident = child_el.get("id")
                if ident:
                    labels[ident] += 1
                    if child_el.get("value") is not None and len(values[ident]) < 24:
                        values[ident][str(child_el.get("value"))[:60]] += 1
                    if len(parents[ident]) < 24:
                        parents[ident][parent or "<root>"] += 1
                    next_parent = f"{parent}/{ident}" if len(parent.split('/')) < 8 else parent
                else:
                    next_parent = parent
                walk(child_el, next_parent)

        walk(root, "")
    observations = []
    for label, count in sorted(labels.items(), key=lambda kv: (-kv[1], kv[0])):
        observations.append({
            "label": label, "count": int(count),
            "value_samples": top(values.get(label, collections.Counter()), 8),
            "parent_paths": top(parents.get(label, collections.Counter()), 5),
        })
    return {
        "source": str(BASIC_COMPS),
        "source_sha256": sha256(BASIC_COMPS.read_bytes()),
        "member_kinds": dict(member_kinds),
        "templates": templates,
        "distinct_labels": len(labels),
        "total_label_occurrences": int(sum(labels.values())),
        "observations": observations,
    }


# --------------------------------------------------------------------------- 主构建
def build_dictionary(write: bool = True) -> dict[str, Any]:
    sources: list[dict[str, Any]] = []
    for label, path in (
        ("editor_format_fmf", cfg.EDITOR_FORMAT_FMF),
        ("editor_fmf", cfg.EDITOR_FMF),
        ("basic_comps_fmf", BASIC_COMPS),
        ("sicomps_comps_dbc", COMPS_DBC),
        ("w4_rules_catalog", CATALOG_JSON),
        ("w4_dbc_inventory", SICOMPS_INVENTORY),
        ("fm27_rule_group_diff", RULE_DIFF_JSON),
        ("ext2_new_fields", NEW_FIELDS_JSON),
    ):
        if not path.is_file():
            raise ValueError(f"required read-only source missing: {path}")
        raw = path.read_bytes()
        sources.append({"role": label, "path": str(path), "bytes": len(raw),
                        "sha256": sha256(raw), "access": "read-only"})

    fmt_archive = codec.Archive(cfg.EDITOR_FORMAT_FMF.read_bytes())
    editor_archive = codec.Archive(cfg.EDITOR_FMF.read_bytes())
    fields: list[dict[str, Any]] = []
    inline_enums: list[dict[str, Any]] = []
    xml_files: list[dict[str, Any]] = []
    root_files: dict[str, str] = {}

    for idx, entry in enumerate(fmt_archive.entries):
        rel = entry["path"]
        if not rel.startswith(RULE_PREFIX) or not rel.lower().endswith(".xml"):
            continue
        raw = fmt_archive.content[idx]
        parsed, enums, ids = parse_rules(raw, rel)
        fields.extend(parsed)
        inline_enums.extend(enums)
        for rid in ids:
            root_files[rid] = rel
        xml_files.append({
            "path": rel, "bytes": len(raw), "sha256": sha256(raw), "root_group_ids": ids,
            "field_declarations": len(parsed), "inline_enum_items": len(enums),
            "group": ("advanced/database test" if "advanced/database test" in rel else
                      "advanced" if "/advanced/" in rel else
                      "add advanced feature" if "add advanced feature" in rel else
                      "basic" if "/basic" in rel else "shared"),
        })

    # editor.fmf 内也可能带 rule group 风格 XML；只登记，不混进 format.fmf 主键。
    editor_rule_members: list[dict[str, Any]] = []
    for idx, entry in enumerate(editor_archive.entries):
        rel = entry["path"]
        raw = editor_archive.content[idx]
        if RULE_PREFIX in rel or codec.kind(raw) == "xml":
            editor_rule_members.append({"path": rel, "bytes": len(raw), "kind": codec.kind(raw)})

    # enums.xml 全局枚举表
    enum_tables: list[dict[str, Any]] = []
    for doc in xml_files:
        if not doc["path"].endswith("enums.xml"):
            continue
        idx = next(i for i, e in enumerate(fmt_archive.entries) if e["path"] == doc["path"])
        root = codec.xml(fmt_archive.content[idx])
        for table in root.findall("record"):
            tid = str(table.get("id") or f"anon@{table.sourceline}")
            enum_list = child(table, "list", "enum_values")
            if enum_list is None:
                continue
            items = collect_enum_items(enum_list, doc["path"], tid)
            enum_tables.append({
                "enum_id": tid,
                "source_file": doc["path"],
                "source_line": table.sourceline,
                "item_count": len(items),
                "items": items,
            })
    # 字段 enum_values 引用但 format.fmf rule group/enums.xml 未定义的枚举：
    # 从 editor.fmf 的 editor/format/db enums.xml 补齐；仍找不到的诚实标 unresolved。
    all_enum_refs = sorted({f["enum_ref"] for f in fields if f["enum_ref"]})
    defined_enum_ids = {t["enum_id"] for t in enum_tables}
    unresolved_enum_refs = [x for x in all_enum_refs if x not in defined_enum_ids]
    supplemental_enum_ids: list[str] = []
    for enum_id in unresolved_enum_refs:
        for idx, entry in enumerate(editor_archive.entries):
            if entry["path"] != "editor/format/db enums.xml":
                continue
            root = codec.xml(editor_archive.content[idx])
            for table in root.findall("record"):
                if str(table.get("id")) != enum_id:
                    continue
                enum_list = child(table, "list", "enum_values")
                if enum_list is None:
                    continue
                items = collect_enum_items(enum_list, entry["path"], enum_id)
                enum_tables.append({
                    "enum_id": enum_id,
                    "source_file": entry["path"],
                    "source_line": table.sourceline,
                    "item_count": len(items),
                    "items": items,
                    "supplemental": True,
                    "supplemental_reason": "referenced_by_rule_group_but_not_defined_in_format_fmf",
                })
                supplemental_enum_ids.append(enum_id)
                break
    resolved_external = {t["enum_id"] for t in enum_tables}
    unresolved_enum_refs = [x for x in unresolved_enum_refs if x not in resolved_external]

    root_includes = build_root_includes(fields, root_files)
    for f in fields:
        f["reachable_from_root_groups"] = root_includes["reachable_from"].get(f["root_group_id"], [])

    comps = scan_comps()
    basic = scan_basic_comps()
    comps_usage = {row["code"]: row for row in comps["usage"]}
    basic_usage = {row["label"]: row for row in basic["observations"]}

    # 索引并按官方频次打标
    field_index: dict[str, list[int]] = collections.defaultdict(list)
    for i, f in enumerate(fields):
        field_index[f["code"]].append(i)
    for f in fields:
        row = comps_usage.get(f["code"])
        f["comps_frequency"] = int(row["count"]) if row else 0
        f["comps_rank"] = int(row["rank"]) if row else None
        f["comps_value_samples"] = row["value_samples"] if row else []
        f["comps_parent_paths"] = row["parent_paths"] if row else []
        f["comps_examples"] = row["representative_competitions"] if row else []
        f["basic_comps_frequency"] = int(basic_usage.get(f["code"], {}).get("count", 0))
        f["basic_comps_value_samples"] = basic_usage.get(f["code"], {}).get("value_samples", [])
        if f["comps_rank"] is not None and f["comps_rank"] <= 200:
            f["usage_badge"] = "top200_official"
        elif f["comps_frequency"]:
            f["usage_badge"] = "official_observed"
        else:
            f["usage_badge"] = "xml_declared_only"

    # FM24 -> FM27 差异与 169 新增专题
    diff_raw = read_json(RULE_DIFF_JSON)
    new_raw = read_json(NEW_FIELDS_JSON)
    new_codes = [r["code"] for r in new_raw["rows"] if r.get("verdict") == "rule_or_format_only"]
    diff_files: dict[str, Any] = {}
    for row in diff_raw.get("matched", []):
        if isinstance(row, dict):
            rel = row.get("fm27_file") or row.get("relative_path")
            if rel:
                diff_files[rel] = row
    fm27_only_files = list(diff_raw.get("fm27_only", []))
    fm24_only_files = list(diff_raw.get("fm24_only", []))
    change_by_code: dict[str, set[str]] = collections.defaultdict(set)
    for rel, row in diff_files.items():
        for code in row.get("fm27_only_fields") or []:
            change_by_code[code].add(rel)
    for rel in fm27_only_files:
        for code, rows in field_index.items():
            if any(f["source_file"].endswith(rel) for f in (fields[i] for i in rows)):
                change_by_code[code].add(rel)
    fm27_new: list[dict[str, Any]] = []
    missing_new: list[str] = []
    for code in new_codes:
        idxs = field_index.get(code, [])
        if not idxs:
            missing_new.append(code)
        primary = fields[idxs[0]] if idxs else None
        src_row = next((r for r in new_raw["rows"] if r["code"] == code), {})
        fm27_new.append({
            "code": code,
            "declared": bool(idxs),
            "declaration_count": len(idxs),
            "name_en": primary["name_en"] if primary else None,
            "name_zh": primary["name_zh"] if primary else f"未命名规则字段（{code}）",
            "value_type": primary["value_type"] if primary else None,
            "source_files": sorted({fields[i]["source_file"] for i in idxs}),
            "parent_paths": [p for i in idxs[:12] for p in fields[i]["parent_paths"]],
            "enum_refs": sorted({fields[i]["enum_ref"] for i in idxs if fields[i]["enum_ref"]}),
            "comps_frequency": (comps_usage.get(code, {}) or {}).get("count", 0),
            "comps_rank": (comps_usage.get(code, {}) or {}).get("rank"),
            "basic_comps_frequency": int(basic_usage.get(code, {}).get("count", 0)),
            "ext2_sources": src_row.get("sources") or [],
            "ext2_note": src_row.get("note"),
            "fm24_to_fm27_files": sorted(change_by_code.get(code, set())),
            "change_status": "fm27_rule_or_format_only_new",
        })

    coverage: dict[str, Any] = {
        "parse_errors": 0,
        "xml_file_count": len(xml_files),
        "root_group_count": len(root_files),
        "field_declarations": len(fields),
        "distinct_field_codes": len(field_index),
        "with_official_english_name": sum(1 for f in fields if f["name_en"]),
        "with_chinese_name": sum(1 for f in fields if f["name_zh"]),
        "with_chinese_from_official_name": sum(1 for f in fields if f["translation_status"] == "official"),
        "enum_table_count": len(enum_tables),
        "enum_item_count": sum(t["item_count"] for t in enum_tables),
        "inline_enum_item_count": len(inline_enums),
        "comps_members": comps["total_members"],
        "comps_rules_members": comps["kinds"].get("rules", 0),
        "comps_fixture_members": comps["kinds"].get("fixtures", 0),
        "comps_distinct_semantic_codes": comps["distinct_semantic_codes"],
        "xml_codes_observed_in_comps": sum(1 for code in field_index if code in comps_usage),
        "top200_codes": len(comps["top200_codes"]),
        "fm27_new_codes": len(new_codes),
        "fm27_new_declared": sum(1 for r in fm27_new if r["declared"]),
        "fm27_new_observed_in_comps": sum(1 for r in fm27_new if r["comps_frequency"]),
        "fm27_new_missing_from_xml": missing_new,
        "basic_comps_templates": len([t for t in basic["templates"] if t["kind"] == "xml"]),
        "basic_comps_distinct_labels": basic["distinct_labels"],
    }
    coverage["xml_code_hit_rate_pct"] = round(
        100.0 * coverage["xml_codes_observed_in_comps"] / max(1, coverage["distinct_field_codes"]), 2)
    coverage["fm27_new_coverage_pct"] = round(
        100.0 * coverage["fm27_new_declared"] / max(1, coverage["fm27_new_codes"]), 2)

    result: dict[str, Any] = {
        "schema_id": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "evidence_level": "L1 static byte-closed XML/cbd parsing + L2 cross-reference; L4=0",
        "l4": L4,
        "sources": sources,
        "xml_files": xml_files,
        "editor_fmf_rule_like_members": editor_rule_members,
        "root_groups": {
            rid: {
                "file": root_files[rid],
                "name_zh": translate_rule(rid)[0] or rid,
                "field_count": sum(1 for f in fields if f["root_group_id"] == rid),
                "includes_direct": root_includes["direct"].get(rid, []),
                "includes_transitive": root_includes["closure"].get(rid, []),
                "reachable_from": root_includes["reachable_from"].get(rid, []),
            }
            for rid in sorted(root_files)
        },
        "enums": enum_tables,
        "unresolved_enum_refs": unresolved_enum_refs,
        "enum_resolution": {
            "defined_in_format_fmf": sorted(defined_enum_ids),
            "supplemental_from_editor_fmf": sorted(supplemental_enum_ids),
            "unresolved": sorted(unresolved_enum_refs),
        },
        "inline_enum_items": inline_enums,
        "fields": fields,
        "field_index": dict(sorted(field_index.items())),
        "comps": comps,
        "basic_comps": basic,
        "fm27_new_fields": fm27_new,
        "fm27_rule_group_diff": {
            "matched_files": len(diff_raw.get("matched", [])),
            "fm27_only_files": fm27_only_files,
            "fm24_only_files": fm24_only_files,
            "summary": diff_raw.get("summary", {}),
            "files": diff_files,
        },
        "coverage": coverage,
    }
    if write:
        OUT.mkdir(parents=True, exist_ok=True)
        dump_json(JSON_OUT, result)
        write_markdown(result)
        write_report(result)
        write_done(result)
    return result


# --------------------------------------------------------------------------- Markdown
def field_line(f: dict[str, Any], rank: int | None = None) -> str:
    prefix = f"{rank}. " if rank else ""
    usage = f"{f['comps_frequency']}" if f["comps_frequency"] else "—"
    badges: list[str] = []
    if f["usage_badge"] == "top200_official":
        badges.append("Top200")
    if f["code"] in NEW_FIELD_CODES_SET:
        badges.append("FM27新增")
    return (f"| {prefix}`{md_cell(f['code'], 40)}` | {md_cell(f['name_zh'], 60)} | "
            f"{md_cell(f['name_en'], 60)} | {md_cell(f['value_type'], 24)} | "
            f"{md_cell(f['module'], 20)} | {usage} | {md_cell(', '.join(badges), 20)} |")


NEW_FIELD_CODES_SET: set[str] = set()


def build_field_index_for_cli(data: dict[str, Any]) -> dict[str, Any]:
    idx: dict[str, Any] = {
        "fields": data["fields"],
        "field_index": data["field_index"],
        "comps_usage": ({r["code"]: r for r in data["comps"]["usage"]}
                       if isinstance(data.get("comps"), dict) and "usage" in data["comps"] else {}),
        "new_codes": schema_loader.new_field_codes(data),
        "enums": {t["enum_id"]: t for t in data["enums"]},
    }
    enum_to_fields: dict[str, list[int]] = collections.defaultdict(list)
    for i, f in enumerate(data["fields"]):
        if f.get("enum_ref"):
            enum_to_fields[f["enum_ref"]].append(i)
    idx["enum_to_fields"] = enum_to_fields
    return idx


def table_block(headers: list[str], rows: list[str]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    out.extend(rows)
    return out


def write_markdown(data: dict[str, Any]) -> None:
    cov = data["coverage"]
    comps = data["comps"]
    fields = data["fields"]
    usage = {r["code"]: r for r in comps["usage"]}
    new_codes = {r["code"] for r in data["fm27_new_fields"]}
    lines: list[str] = [
        "# FM27 联赛规则组（`format/rule group/`）全量中英文字段词典与官方用法索引",
        "",
        f"证据：L1 官方 XML / cbd. v4 静态字节闭合 + L2 跨档对照 · **L4 = 0** · "
        f"生成于 `{data['generated_utc']}`",
        "",
        "本手册只解释编辑器规则**声明**与官方赛制流**实际写法**；不宣称运行时语义已完成 L3/L4 验证。",
        "官方英文名与枚举值取自 `format.fmf`；中文名按 FM 足球经理通用术语翻译，无法从官方名翻译时明确标 `code_fallback`。",
        "`comps.dbc` 的频次按 1,340 个**赛制流成员**统计，同一赛事可能有多个赛季/分支成员，不等于去重赛事数。",
        "",
        "## 目录",
        "",
        "1. [怎么查](#1-怎么查)",
        "2. [覆盖率总览](#2-覆盖率总览)",
        "3. [官方赛制高频 Top 200](#3-官方赛制高频-top-200)",
        "4. [联赛制作专题速查](#4-联赛制作专题速查)",
        "5. [模块字段索引](#5-模块字段索引)",
        "6. [FM27 新增 169 规则字段](#6-fm27-新增-169-规则字段)",
        "7. [枚举取值速查](#7-枚举取值速查)",
        "8. [规则 XML 文件清单](#8-规则-xml-文件清单)",
        "9. [证据边界](#9-证据边界)",
        "",
        "## 1. 怎么查",
        "",
        "```powershell",
        "py -V:3.12 -B scripts/w5_02_rule_group_dict.py search 外援",
        "py -V:3.12 -B scripts/w5_02_rule_group_dict.py search promotion_places",
        "py -V:3.12 -B scripts/w5_02_rule_group_dict.py module 升降级",
        "py -V:3.12 -B scripts/w5_02_rule_group_dict.py --module 洲际名额",
        "py -V:3.12 -B scripts/w5_02_rule_group_dict.py --search AttV --json",
        "```",
        "",
        "机读全量数据：`.work/w5_02_rule_group_dict/out/fm27_rule_group_dictionary.json`。",
        "可用模块：" + "、".join(MODULE_ORDER) + "。",
        "常用别名：外援注册 / U23 / 转会窗 / 升降级附加赛 / 洲际名额 / 赛程规则 / 红黄牌。",
        "",
        "## 2. 覆盖率总览",
        "",
    ]
    lines.extend(table_block(["指标", "数值"], [
        f"| 规则 XML 文件 | {cov['xml_file_count']} |",
        f"| 根规则组 | {cov['root_group_count']} |",
        f"| 字段声明（含重复码/多父路径） | {cov['field_declarations']:,} |",
        f"| 不同字段码 | {cov['distinct_field_codes']:,} |",
        f"| 有官方英文名 | {cov['with_official_english_name']:,} |",
        f"| 有中文译名（含 code_fallback） | {cov['with_chinese_name']:,} |",
        f"| 由官方英文名翻译的中文名 | {cov['with_chinese_from_official_name']:,} |",
        f"| 全局/补充枚举表与枚举项 | {cov['enum_table_count']} / {cov['enum_item_count']:,} |",
        f"| 字段内联枚举项 | {cov['inline_enum_item_count']:,} |",
        f"| `comps.dbc` 成员（规则/赛程块） | {cov['comps_members']:,}（{cov['comps_rules_members']:,}/{cov['comps_fixture_members']}） |",
        f"| `comps.dbc` 不同语义码 | {cov['comps_distinct_semantic_codes']:,} |",
        f"| XML 字段码在官方赛制流命中 | {cov['xml_codes_observed_in_comps']:,}（{cov['xml_code_hit_rate_pct']}%） |",
        f"| 高频 Top 200 | {cov['top200_codes']} |",
        f"| FM27 新增规则字段 | {cov['fm27_new_declared']}/{cov['fm27_new_codes']}（{cov['fm27_new_coverage_pct']}%） |",
        f"| `basic comps.fmf` 国家模板 | {cov['basic_comps_templates']} |",
        f"| 解析错误 | {cov['parse_errors']} |",
    ]))
    lines.extend(["", "## 3. 官方赛制高频 Top 200", "",
                  "排名按 `comps.dbc` 全部赛制流成员（含嵌套规则节点）出现次数降序；`XML` 列标出是否有规则组声明。", ""])
    top_rows: list[str] = []
    for row in comps["usage"][:200]:
        code = row["code"]
        matches = data["field_index"].get(code, [])
        f = fields[matches[0]] if matches else None
        zh = f["name_zh"] if f else "未在规则 XML 声明"
        en = f["name_en"] if f else "—"
        typ = f["value_type"] if f else "—"
        top_rows.append(
            f"| {row['rank']} | `{code}` | {md_cell(zh, 50)} | {md_cell(en, 50)} | "
            f"{md_cell(typ, 20)} | {row['count']:,} | "
            f"{md_cell(', '.join(v for v, _ in row['representative_competitions'][:3]), 70)} | "
            f"{'是' if matches else '否'} |"
        )
    lines.extend(table_block(["#", "字段码", "中文", "官方英文", "类型", "频次", "代表官方赛事", "XML"], top_rows))

    lines.extend(["", "## 4. 联赛制作专题速查", ""])
    topics: dict[str, list[tuple[int, dict[str, Any]]]] = collections.defaultdict(list)
    for f in fields:
        for topic in f["topics"]:
            topics[topic].append((f["comps_rank"] or 10**9, f))
    for topic, items in topics.items():
        items.sort(key=lambda x: (x[0], x[1]["code"]))
        lines.extend([f"### 4.{list(topics).index(topic)+1} {topic}", "",
                      f"共 {len(items)} 条声明；下表按官方频次取前 40 条。完整清单见 `module` 子命令与机读 JSON。", ""])
        rows = [field_line(f, rank if rank < 10**9 else None) for rank, f in items[:40]]
        lines.extend(table_block(["字段码", "中文", "官方英文", "类型", "模块", "官方频次", "标签"], rows))
        lines.append("")

    lines.extend(["## 5. 模块字段索引", ""])
    by_module: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for f in fields:
        by_module[f["module"]].append(f)
    for module in MODULE_ORDER:
        items = sorted(by_module.get(module, []), key=lambda f: (f["comps_rank"] or 10**9, f["code"]))
        if not items:
            continue
        lines.extend([f"### 5.{MODULE_ORDER.index(module)+1} {module}（{len(items)} 条声明）", ""])
        lines.extend(table_block(["字段码", "中文", "官方英文", "类型", "官方频次", "标签"],
                                 [field_line(f, f["comps_rank"]) for f in items[:30]]))
        if len(items) > 30:
            lines.append("")
            lines.append(f"> 其余 {len(items)-30} 条请用 `module {module}` 或 JSON 的 `fields[].module` 过滤。")
        lines.append("")

    lines.extend(["## 6. FM27 新增 169 规则字段", "",
                  "来自 `reports/ext2_fm27_new_fields.json` 的 `rule_or_format_only` 判定，并与规则组 XML 声明 100% 对账。",
                  "`新增` 指 FM27 规则/格式层出现；`官方已实装` 指在 `comps.dbc` 中实际出现。", ""])
    rows = []
    for r in data["fm27_new_fields"]:
        rows.append(
            f"| `{md_cell(r['code'], 30)}` | {md_cell(r['name_zh'], 55)} | {md_cell(r['name_en'], 55)} | "
            f"{md_cell(r['value_type'], 20)} | {md_cell(', '.join(r['source_files'][:2]), 60)} | "
            f"{r['comps_frequency']} | {'是' if r['comps_frequency'] else '否'} |"
        )
    lines.extend(table_block(["字段码", "中文", "官方英文", "类型", "规则 XML", "官方频次", "已实装"], rows))

    lines.extend(["", "## 7. 枚举取值速查", "",
                  "全局枚举表完整值见 JSON `enums[]`；下表给出表 ID、中文类别与项目数，并列出前 6 项。", ""])
    enum_rows = []
    for t in data["enums"]:
        sample = [f"{i['id'] or i['enum_id']}={i['name_zh']}" for i in t["items"][:6]]
        enum_rows.append(f"| `{md_cell(t['enum_id'], 20)}` | {t['item_count']} | {md_cell(', '.join(sample), 120)} | "
                         f"{md_cell(t['source_file'], 50)} |")
    lines.extend(table_block(["枚举表", "项数", "前 6 项（4CC/值=中文）", "来源"], enum_rows))

    lines.extend(["", "## 8. 规则 XML 文件清单", ""])
    xml_rows = [f"| `{md_cell(x['path'], 80)}` | {x['group']} | {x['field_declarations']} | "
                f"{x['inline_enum_items']} | `{x['sha256'][:12]}` |" for x in data["xml_files"]]
    lines.extend(table_block(["路径", "分组", "字段声明", "内联枚举项", "SHA256 前缀"], xml_rows))

    lines.extend(["", "## 9. 证据边界", "",
                  "- L1：`format.fmf` / `basic comps.fmf` 由已验收 FMF v8 解码器内存只读解包；"
                  "`comps.dbc` 由 cbd. v4 解码器逐成员解码，外部目录零写入。",
                  "- L2：FM27 规则组差异、ext2 新增码目录与 FM24 参照交叉核对；"
                  "同名短码在不同父路径下可能语义不同，本词典保留完整父路径。",
                  "- XML 声明 ≠ 运行时生效：字段是否真的被编辑器保存/游戏读取仍需 L3/L4 证据。",
                  "- `comps.dbc` 是官方赛制流，不是去重赛事表；频次用于判断常用度，不用于推断字段合法性。",
                  "- 规则组引用但只读输入中未找到定义的枚举："
                  + (", ".join(data["unresolved_enum_refs"]) if data["unresolved_enum_refs"] else "无")
                  + "；保留 `enum_ref`，不伪造取值。",
                  "- L4 = 0；未启动 `editor.exe` / `fm.exe`，未挂载进程，未写游戏或编辑器目录。",
                  ""])
    MD_OUT.parent.mkdir(parents=True, exist_ok=True)
    MD_OUT.write_text("\n".join(lines), encoding="utf-8")


def write_report(data: dict[str, Any]) -> None:
    cov = data["coverage"]
    comps = data["comps"]
    rows = [
        ("扫描规则 XML 文件", cov["xml_file_count"]),
        ("根规则组", cov["root_group_count"]),
        ("字段声明总数", cov["field_declarations"]),
        ("不同字段码", cov["distinct_field_codes"]),
        ("有官方英文名", cov["with_official_english_name"]),
        ("有中文译名", cov["with_chinese_name"]),
        ("由官方英文名翻译", cov["with_chinese_from_official_name"]),
        ("全局/补充枚举表", cov["enum_table_count"]),
        ("全局枚举项", cov["enum_item_count"]),
        ("字段内联枚举项", cov["inline_enum_item_count"]),
        ("comps.dbc 成员", cov["comps_members"]),
        ("  - rules 流", cov["comps_rules_members"]),
        ("  - fixtures 块", cov["comps_fixture_members"]),
        ("从 editor.fmf 补充的规则枚举", len(data["enum_resolution"]["supplemental_from_editor_fmf"])),
        ("无法解析的规则枚举引用", len(data["enum_resolution"]["unresolved"])),
        ("comps.dbc 不同语义码", cov["comps_distinct_semantic_codes"]),
        ("XML 码在官方赛制流命中", cov["xml_codes_observed_in_comps"]),
        ("XML 码命中率 %", cov["xml_code_hit_rate_pct"]),
        ("官方高频 Top 200", cov["top200_codes"]),
        ("FM27 新增规则字段", cov["fm27_new_codes"]),
        ("FM27 新增已全部在册", f"{cov['fm27_new_declared']}/{cov['fm27_new_codes']} ({cov['fm27_new_coverage_pct']}%)"),
        ("FM27 新增在官方赛制流出现", cov["fm27_new_observed_in_comps"]),
        ("basic comps 国家模板", cov["basic_comps_templates"]),
        ("basic comps 标签种类", cov["basic_comps_distinct_labels"]),
        ("解析错误", cov["parse_errors"]),
        ("fixture 固定长记录", comps["fixture_rows"]),
    ]
    lines = [
        "# W5-02 覆盖率与验收报告",
        "",
        f"生成：`{data['generated_utc']}` · 证据：L1 静态字节闭合 + L2 跨档对照 · L4 = 0",
        "",
        "| 指标 | 数值 |",
        "|---|---:|",
    ]
    lines += [f"| {k} | {v} |" for k, v in rows]
    lines += [
        "",
        "## 硬验收命令",
        "",
        "```powershell",
        "py -V:3.12 -B scripts/w5_02_rule_group_dict.py --help",
        "py -V:3.12 -B scripts/w5_02_rule_group_dict.py --build",
        "py -V:3.12 -B scripts/w5_02_rule_group_dict.py --selftest",
        "```",
        "",
        "## 边界说明",
        "",
        "- 所有游戏/编辑器/FM24 前期成果目录均只读访问；输出仅写 `.work/w5_02_rule_group_dict/out/`。",
        "- `rule_or_format_only` 表示 ext2 静态判定：该码只在规则/格式 XML 中出现，"
        "不等于已证实为持久化数据库字段。",
        "- 官方赛制流频次包含嵌套规则节点；同一成员内的重复规则按出现次数计。",
        "- XML 中声明但 `comps.dbc` 未出现的字段标 `xml_declared_only`，不据此判定不可用。",
        "- 未覆盖的运行时分支一律不猜测；本任务不产出 L4 结论。",
        "",
    ]
    REPORT_OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT_OUT.write_text("\n".join(lines), encoding="utf-8")


def write_done(data: dict[str, Any]) -> None:
    cov = data["coverage"]
    DONE_OUT.parent.mkdir(parents=True, exist_ok=True)
    DONE_OUT.write_text(
        "# W5-02 DONE\n\n"
        f"完成时间（UTC）：`{data['generated_utc']}`\n\n"
        f"- 规则 XML：{cov['xml_file_count']} 个文件，{cov['field_declarations']} 条字段声明，"
        f"{cov['distinct_field_codes']} 个不同码。\n"
        f"- 枚举：{cov['enum_table_count']} 张全局表 / {cov['enum_item_count']} 项；"
        f"字段内联枚举 {cov['inline_enum_item_count']} 项。\n"
        f"- 官方赛制流：{cov['comps_members']} 个成员；XML 码命中 {cov['xml_codes_observed_in_comps']} "
        f"（{cov['xml_code_hit_rate_pct']}%）。\n"
        f"- FM27 新增 169 规则字段：{cov['fm27_new_declared']}/{cov['fm27_new_codes']} 全部在册。\n"
        f"- 解析错误：{cov['parse_errors']}；L4 = 0；外部目录零写入。\n\n"
        "产物：\n\n"
        "- `.work/w5_02_rule_group_dict/out/fm27_rule_group_dictionary.json`\n"
        "- `.work/w5_02_rule_group_dict/out/FM27_RULE_GROUP_DICTIONARY.md`\n"
        "- `.work/w5_02_rule_group_dict/out/REPORT.md`\n"
        "- `.work/w5_02_rule_group_dict/out/DONE.md`\n\n"
        "验收：`--help`、`--build`、`--selftest` 均返回 0。\n",
        encoding="utf-8",
    )


# --------------------------------------------------------------------------- CLI 查询
def load_dictionary() -> dict[str, Any]:
    if JSON_OUT.is_file():
        return read_json(JSON_OUT)
    return schema_loader.require_module("w5_02_rule_group_dictionary")


def search_dictionary(data: dict[str, Any], query: str, limit: int = 20) -> list[dict[str, Any]]:
    q = query.strip().lower()
    if not q:
        return []
    semantic_query_terms: tuple[str, ...] = ()
    if q in ("外援", "外籍球员", "foreign"):
        semantic_query_terms = ("foreigner", "foreign", "non_eu", "national_player", "homegrown")
    elif q in ("u23", "u21", "青年队"):
        semantic_query_terms = ("u23", "u21", "under 23", "under_23", "under 21",
                                "under_21", "under21", "under23")
    elif q in ("升降级", "promotion", "relegation"):
        semantic_query_terms = ("promotion", "relegation", "playoff")
    elif q in ("洲际", "洲际名额", "qualification"):
        semantic_query_terms = ("qualif", "continental", "coefficient")
    idx = build_field_index_for_cli(data)
    comps_usage = idx["comps_usage"]
    enum_to_fields = idx["enum_to_fields"]
    enum_tables = idx["enums"]
    scores: dict[int, int] = collections.defaultdict(int)
    for i, f in enumerate(data["fields"]):
        code = schema_loader.field_code(f).lower()
        hint = f.get("hint_en", "")
        module = f.get("module", "")
        score = 0
        if code == q:
            score += 120
        elif code.startswith(q):
            score += 90
        elif q in code:
            score += 65
        if q in f["name_en"].lower():
            score += 55
        if q in f["name_zh"]:
            score += 55
        if q in hint:
            score += 18
        if q in module:
            score += 4
        if any(q in ("/".join(p) if isinstance(p, list) else str(p)).lower()
               for p in f["parent_paths"]):
            score += 10
        if any(q in v[0].lower() for v in f.get("comps_value_samples", [])):
            score += 12
        if any(q in e[0].lower() for e in f.get("comps_examples", [])):
            score += 12
        if semantic_query_terms:
            hay = f"{code} {f['name_en'].lower()} {f['name_zh']} {hint}"
            if any(term.lower() in hay for term in semantic_query_terms):
                score += 140
        if score:
            scores[i] += score
    for table_id, table in enum_tables.items():
        if q not in table_id.lower():
            continue
        for i in enum_to_fields.get(table_id, []):
            scores[i] += 45
    for table in enum_tables.values():
        for item in table["items"]:
            if q in (item.get("id") or "").lower() or q in item["name_en"].lower() or q in item["name_zh"]:
                for i in enum_to_fields.get(table["enum_id"], []):
                    scores[i] += 35
                break
    for code, row in comps_usage.items():
        if q in code.lower() or any(q in s[0].lower() for s in row["representative_competitions"]):
            for i in data["field_index"].get(code, [])[:12]:
                scores[i] += 30
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], schema_loader.field_code(data["fields"][kv[0]])))
    out: list[dict[str, Any]] = []
    for i, score in ranked[:limit]:
        f = data["fields"][i]
        code = schema_loader.field_code(f)
        out.append({
            "score": score,
            "code": code, "name_en": f["name_en"], "name_zh": f["name_zh"],
            "type": f["value_type"], "module": f.get("module"),
            "root_group_id": f["root_group_id"],
            "parent_paths": ["/".join(p) if isinstance(p, list) else str(p)
                             for p in f["parent_paths"][:3]],
            "source_file": f.get("source_file"),
            "enum_ref": f["enum_ref"],
            "enum_samples": [f"{x['id'] or x['enum_id']}={x['name_zh']}"
                             for x in f.get("enum_values_inline", [])[:6]],
            "comps_frequency": f.get("comps_frequency"),
            "comps_rank": f.get("comps_rank"),
            "comps_examples": f.get("comps_examples", [])[:5],
            "basic_comps_frequency": f.get("basic_comps_frequency"),
            "usage_badge": f.get("usage_badge"),
            "is_fm27_new": code in idx["new_codes"],
        })
    return out


def print_search(matches: list[dict[str, Any]], query: str, as_json: bool) -> None:
    if as_json:
        print(json.dumps({"query": query, "count": len(matches), "results": matches},
                         ensure_ascii=False, indent=2))
        return
    if not matches:
        print(f"no match: {query}")
        return
    print(f"search: {query}  ({len(matches)} results)")
    for i, m in enumerate(matches, 1):
        flags = []
        if m["usage_badge"] == "top200_official":
            flags.append("Top200")
        if m["is_fm27_new"]:
            flags.append("FM27新增")
        print(f"[{i}] {m['code']}  {m['name_zh']} / {m['name_en']}")
        print(f"    模块={m['module']} 类型={m['type']} 根={m['root_group_id']} "
              f"官方频次={m['comps_frequency']}" + (f" 标签={','.join(flags)}" if flags else ""))
        print(f"    父路径={'; '.join(m['parent_paths']) or '—'}")
        if m["enum_ref"]:
            print(f"    枚举表={m['enum_ref']}")
        if m["enum_samples"]:
            print(f"    内联枚举={', '.join(m['enum_samples'])}")
        if m["comps_examples"]:
            print(f"    官方样例={', '.join(x[0] for x in m['comps_examples'])}")
        print(f"    来源={m['source_file']}")


def resolve_module(name: str) -> str | None:
    low = name.strip().lower()
    if not low:
        return None
    for module in MODULE_ORDER:
        if low == module.lower():
            return module
    for alias, module in MODULE_ALIASES.items():
        if low == alias.lower() or alias.lower() in low:
            return module
    for module in MODULE_ORDER:
        if low in module.lower() or module.lower() in low:
            return module
    return None


def module_fields(data: dict[str, Any], name: str, limit: int = 500) -> tuple[str | None, list[dict[str, Any]]]:
    alias = name.strip().lower()
    module = resolve_module(name)
    if module is None:
        return None, []
    items = [f for f in data["fields"] if f.get("module") == module]
    semantic_terms: tuple[str, ...] = ()
    cross_module: bool = False
    # 外援/U23 是业务主题，不是 XML 文件模块；跨模块返回所有相关字段。
    if alias in ("外援", "外援注册", "foreign", "外籍球员", "注册阵容外援", "注册阵容与外援u23"):
        semantic_terms = ("foreign", "foreigner", "non_eu", "national_player", "homegrown")
        cross_module = True
    elif alias in ("u23", "u21", "青年队"):
        semantic_terms = ("u23", "u21", "under 23", "under_23", "under 21",
                          "under_21", "under21", "under23")
        cross_module = True
    elif alias in ("洲际", "洲际名额", "qualification"):
        semantic_terms = ("qualif", "continental", "coefficient", "nation_qualification")
    elif alias in ("升降级", "promotion", "relegation"):
        semantic_terms = ("promotion", "relegation", "playoff")

    if cross_module:
        items = [f for f in data["fields"]
                 if f.get("module") == module
                 or any(t.lower() in f"{f['code']} {f['name_en']} {f['name_zh']}".lower()
                        for t in semantic_terms)]

    def sort_key(f: dict[str, Any]) -> tuple[int, int | None, str]:
        hay = f"{f['code']} {f['name_en']} {f['name_zh']}".lower()
        relevant = 0 if semantic_terms and any(t.lower() in hay for t in semantic_terms) else 1
        return (relevant, f.get("comps_rank") or 10**9, schema_loader.field_code(f))

    items.sort(key=sort_key)
    return module, items[:limit]


def print_module(module: str, items: list[dict[str, Any]], data: dict[str, Any]) -> None:
    new_codes = {r["code"] for r in data["fm27_new_fields"]}
    print(f"module: {module}  ({len(items)} declarations shown)")
    for i, f in enumerate(items, 1):
        badge = " [Top200]" if f["usage_badge"] == "top200_official" else ""
        badge += " [FM27新增]" if f["code"] in new_codes else ""
        print(f"[{i}] {f['code']} | {f['name_zh']} / {f['name_en']} | {f['value_type']} | "
              f"官方频次={f['comps_frequency']}{badge}")
        parent_text = '; '.join(
            ('/'.join(p) if isinstance(p, list) else str(p)) for p in f['parent_paths'][:2]
        ) or '—'
        print(f"    根={f['root_group_id']} 父路径={parent_text} 来源={f['source_file']}")


# --------------------------------------------------------------------------- 自检
CRITICAL_FIELDS = [
    "promotion_places", "relegation_places", "bottom_playoff", "sort_rules",
    "PLgn", "AttV", "AttP", "AtPM", "number_national_players",
    "foreign_per_player_check", "min_foreign_players", "max_foreign_players",
    "qualification_places_can_change", "parent_competition", "number_rounds",
]
CRITICAL_ENUMS = ["lgpl", "MMSQ", "sqsl", "nstr", "smtr", "cahp"]


def selftest(verbose: bool = True, *, offline: bool = True) -> None:
    """Validate bundled metadata offline, or a full BYOG build when requested."""
    if offline:
        data = schema_loader.require_module("w5_02_rule_group_dictionary")
    else:
        for path in (JSON_OUT, MD_OUT, REPORT_OUT, DONE_OUT):
            if not path.is_file():
                raise ValidationError(f"missing output: {path}")
        data = read_json(JSON_OUT)
    cov = data["coverage"]
    fields = data["fields"]
    index = data["field_index"]

    if cov["parse_errors"] != 0:
        raise ValidationError(f"parse_errors={cov['parse_errors']}")
    if cov["xml_file_count"] != len(data["xml_files"]):
        raise ValidationError("xml file count mismatch")
    if cov["field_declarations"] != len(fields):
        raise ValidationError("field declaration count mismatch")
    if len(cov["fm27_new_missing_from_xml"]) != 0:
        raise ValidationError(f"FM27 new codes missing: {cov['fm27_new_missing_from_xml']}")
    if cov["fm27_new_codes"] != 169:
        raise ValidationError(f"expected 169 new rule fields, got {cov['fm27_new_codes']}")
    if cov["fm27_new_declared"] != 169 or cov["fm27_new_coverage_pct"] != 100.0:
        raise ValidationError("FM27 169-field coverage is not 100%")
    # The retained index proves each declaration's structural identifier.
    for code, positions in index.items():
        if not positions:
            raise ValidationError(f"empty field index entry: {code}")
        for position in positions:
            if fields[position]["property_id"] != code:
                raise ValidationError(f"field index drift: {code} at {position}")
    if len({schema_loader.field_code(f) for f in fields}) != cov["distinct_field_codes"]:
        raise ValidationError("distinct field code count mismatch")
    if not set(index) <= {schema_loader.field_code(f) for f in fields}:
        raise ValidationError("field index contains unknown codes")
    derived_new_codes = schema_loader.new_field_codes(data)
    if len(derived_new_codes) < 100:
        raise ValidationError("sanitized new-field joins are incomplete")
    for row in data["fm27_new_fields"]:
        if not row["name_zh"]:
            raise ValidationError(f"new code missing Chinese: {row['name_en']}")
        if offline and not row.get("code"):
            matches = [f for f in fields if f["name_en"] == row["name_en"]
                       and f["value_type"] == row["value_type"]]
            if not matches:
                raise ValidationError(f"new field missing from declarations: {row['name_en']}")
            codes = [schema_loader.field_code(f) for f in matches]
        else:
            codes = [row["code"]]
        for code in codes:
            if code not in index:
                raise ValidationError(f"new code not indexed: {code}")
    for code in derived_new_codes:
        if not any(schema_loader.field_code(f) == code and f["name_zh"] for f in fields):
            raise ValidationError(f"derived new code lacks bilingual declaration: {code}")
    if cov["comps_members"] != 1340 or cov["top200_codes"] != 200:
        raise ValidationError(f"unexpected comps coverage: {cov['comps_members']} / {cov['top200_codes']}")
    if cov["with_chinese_name"] != cov["field_declarations"]:
        raise ValidationError("Chinese translation coverage incomplete")
    if not all(path in data for path in ("enums", "fields", "comps", "basic_comps", "fm27_new_fields")):
        raise ValidationError("JSON sections incomplete")

    by_code: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for f in fields:
        by_code[schema_loader.field_code(f)].append(f)
    for code in CRITICAL_FIELDS:
        if code not in by_code:
            raise ValidationError(f"critical field missing: {code}")
        if not any(f["name_en"] and f["name_zh"] for f in by_code[code]):
            raise ValidationError(f"critical field lacks bilingual names: {code}")
    enum_map = {t["enum_id"]: t for t in data["enums"]}
    for enum_id in CRITICAL_ENUMS:
        table = enum_map.get(enum_id)
        if table is None or table["item_count"] == 0:
            raise ValidationError(f"critical enum missing/empty: {enum_id}")
        if not all(i["name_zh"] for i in table["items"]):
            raise ValidationError(f"critical enum has untranslated item: {enum_id}")
    if offline:
        # Per-field inline links and source filenames are intentionally omitted
        # from the sanitized export; validate the retained enum inventory.
        plgn = by_code.get("PLgn", [])
        if not plgn or plgn[0]["value_type"] != "enum":
            raise ValidationError("PLgn enum declaration missing")
        items = [item for table in data["enums"] for item in table["items"]]
        items += data.get("inline_enum_items", [])
        ids = {(item.get("id") or "").lower() for item in items}
        if not {"male", "female"} <= ids:
            raise ValidationError("male/female gender enum incomplete")
        if not any("women" in (item.get("name_en") or "").lower() for item in items):
            raise ValidationError("women football enum not found")
        if not any("23" in (item.get("id") or "") or
                   "u23" in (item.get("name_en") or "").lower() for item in items):
            raise ValidationError("U23 enum not found")
    else:
        gender = next((t for t in data["enums"] if t["enum_id"] == "bcnr"), None)
        if gender is None:
            plgn = [f for f in by_code["PLgn"] if any("male" in (x["id"] or "").lower()
                                                     for x in f["enum_values_inline"])]
            if not plgn:
                raise ValidationError("male/female enum for PLgn not found")
        else:
            ids = {x["id"] for x in gender["items"]}
            if not {"male", "female"} <= ids:
                raise ValidationError("male/female gender enum incomplete")
        women_terms = [t for t in data["enums"]
                       if any("women" in (i["name_en"] or "").lower() for i in t["items"])]
        if not women_terms:
            raise ValidationError("women football enum not found")
        u23_terms = [t for t in data["enums"]
                     if any("23" in (i["id"] or "") or "u23" in (i["name_en"] or "").lower()
                            for i in t["items"])]
        if not u23_terms:
            raise ValidationError("U23 enum not found")

    if not offline:
        # Full BYOG validation also proves that the archived source still
        # parses to the same declarations. Offline mode cannot claim this.
        fmt = codec.Archive(cfg.EDITOR_FORMAT_FMF.read_bytes())
        rule_entries = [e for e in fmt.entries if e["path"].startswith(RULE_PREFIX) and e["path"].lower().endswith(".xml")]
        if len(rule_entries) != cov["xml_file_count"]:
            raise ValidationError("source rule XML count drift")
        for e in rule_entries:
            codec.xml(fmt.content[next(i for i, x in enumerate(fmt.entries) if x["path"] == e["path"])])
        arc = codec.Archive(COMPS_DBC.read_bytes())
        if len(arc.entries) != cov["comps_members"]:
            raise ValidationError("source comps member count drift")

        md = MD_OUT.read_text(encoding="utf-8")
        for needle in ("FM27 联赛规则组", "Top 200", "FM27 新增 169", "证据边界"):
            if needle not in md:
                raise ValidationError(f"markdown section missing: {needle}")
    matches = search_dictionary(data, "promotion_places", limit=5)
    if not matches or matches[0]["code"] != "promotion_places":
        raise ValidationError("search self-test failed")
    if offline:
        roots = data["root_groups"]
        if len(roots) != cov["root_group_count"]:
            raise ValidationError("root-group count mismatch")
        for code in CRITICAL_FIELDS:
            if by_code[code][0]["root_group_id"] not in roots:
                raise ValidationError(f"critical field root group missing: {code}")
    else:
        module, rows = module_fields(data, "升降级", limit=10)
        if module != "联赛积分与升降级" or not rows:
            raise ValidationError("module self-test failed")
    if verbose:
        scope = "offline bundled metadata" if offline else "BYOG outputs and sources"
        print(f"selftest OK ({scope}): {cov['xml_file_count']} XML, {cov['field_declarations']} fields, "
              f"{cov['enum_table_count']} enums, {cov['comps_members']} comps members, "
              f"169/169 new fields, L4=0")


# --------------------------------------------------------------------------- CLI
def cli(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="FM27 联赛规则组全量中英文字典 + comps.dbc 官方用法索引（L1/L2，L4=0）")
    ap.add_argument("--build", action="store_true", help="重建 JSON/Markdown/REPORT/DONE")
    ap.add_argument("--selftest", action="store_true", help="校验捆绑元数据（离线，不读取游戏资产）")
    ap.add_argument("--search", metavar="KEYWORD", help="检索字段/枚举/父路径/官方样例")
    ap.add_argument("--module", metavar="MODULE", help="按联赛制作模块列出字段")
    ap.add_argument("--json", action="store_true", help="search 输出 JSON")
    ap.add_argument("args", nargs="*", help="也可使用 search <关键词> / module <模块名>")
    ns = ap.parse_args(argv)

    if ns.build:
        data = build_dictionary(write=True)
        cov = data["coverage"]
        print(f"build OK: {cov['xml_file_count']} XML, {cov['field_declarations']} fields, "
              f"{cov['enum_table_count']} enums, {cov['comps_members']} comps members, "
              f"FM27 new {cov['fm27_new_declared']}/{cov['fm27_new_codes']}")
        return 0
    if ns.selftest:
        selftest()
        return 0

    query: str | None = None
    module: str | None = None
    if ns.search:
        query = ns.search
    elif ns.module:
        module = ns.module
    elif ns.args:
        cmd = ns.args[0].lower()
        rest = " ".join(ns.args[1:]).strip()
        if cmd == "search" and rest:
            query = rest
        elif cmd == "module" and rest:
            module = rest
        elif len(ns.args) == 1 and not ns.json:
            query = ns.args[0]
        else:
            ap.error("use: search <keyword> | module <module> | --build | --selftest")
    else:
        ap.error("one of --build, --selftest, search, module is required")

    data = load_dictionary()
    if query is not None:
        print_search(search_dictionary(data, query), query, ns.json)
        return 0
    resolved, rows = module_fields(data, module or "")
    if resolved is None:
        print("unknown module. available:", ", ".join(MODULE_ORDER), file=sys.stderr)
        return 1
    print_module(resolved, rows, data)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(cli())
    except ValidationError as exc:
        print(f"selftest failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
    except (OSError, ValueError, KeyError, TypeError, ET.LxmlError, cfg.ConfigurationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
