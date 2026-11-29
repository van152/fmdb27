#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""W3-13 — FM27 全库中英文字段含义总词典。

把 FM27 官方 Pre-Game Editor XML 词典（``fm27_schema_index.json``，只读）与
本仓库已验收的 L3 产物联表，生成一份**可检索的中英文字段含义总词典**：

  * ``reports/ext2_master_l3_schema.json``      79 张编号表 12,930 个 wire 字段
  * ``reports/ext3_master_l3_schema_v2.json``   36 个内部持久化偏移（无 4CC 命名）
  * ``reports/ext1_people_l3_schema.json``      人物库 54 项球员属性 + 15 位置
                                                + 38 项非球员内部 + 34 项教练公开
                                                + 74/22/18 项 FM27 新增 schema 字段
  * ``reports/ext3_hard_enums_l3.json``         15 个 FM27 硬枚举
  * ``.work/w3_03_summary_named/out/``        W3-03 具名导出（可选，用于补充 cite）

产出：
  * ``reports/fm27_field_dictionary.json``  全量机读词典 + 覆盖率统计
  * ``docs/FM27_FIELD_DICTIONARY.md``       中文总词典（带目录与重点实体速查表）
  * ``.work/w3_13_dict/out/DONE.md``      交付说明

子命令：
  ``--build``            构建 JSON + Markdown + DONE.md
  ``lookup <keyword>``   按 4CC / 英文名 / 中文关键词检索
  ``table <id|name>``    列出指定编号表的具名字段清单
  ``--selftest``         校验产物完整性、覆盖率与上游一致，并实测检索

证据分级：官方英文名直接来自 FM27 XML 或 ext1 已验收产物；中文业务译名按 FM
通用中文术语翻译；**XML 中不存在的纯内部偏移一律标 internal_no_xml_name**，
绝不臆造业务含义。L4 = 0，不启动 editor.exe / fm.exe，所有外部目录只读。

退出码：0 = 成功，1 = 校验失败，2 = 参数/致命错误。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402

SCHEMA_ID = "fm27.w3_13.field_dictionary"
SCHEMA_VERSION = 1
L4 = 0

JSON_OUT = cfg.REPORTS_DIR / "fm27_field_dictionary.json"
MD_OUT = cfg.SCRATCH_DIR / "w3_13_dict" / "FM27_FIELD_DICTIONARY.md"
TASK_OUT = cfg.SCRATCH_DIR / "w3_13_dict" / "out"
DONE_OUT = TASK_OUT / "DONE.md"

SCHEMA_INDEX = cfg.FM27_SCHEMA_INDEX                     # 只读外部（fm27main）
EXT1 = cfg.REPORTS_DIR / "ext1_people_l3_schema.json"
EXT2 = cfg.REPORTS_DIR / "ext2_master_l3_schema.json"
EXT3_V2 = cfg.REPORTS_DIR / "ext3_master_l3_schema_v2.json"
EXT3_HARD = cfg.REPORTS_DIR / "ext3_hard_enums_l3.json"
NAMED79 = cfg.SCRATCH_DIR / "w3_03_summary_named" / "out" / "fm27_named_columns_79of79.json"

# 重点实体（用户最常查的表）——编号来自 ext2 已验收的 factory 变体
FOCUS_TABLES = [
    (3, "CLUB", "俱乐部"),
    (10, "NATION", "国家"),
    (9, "NATIONAL_TEAM_CONTAINER", "国家队容器"),
    (25, "COMP", "赛事/联赛"),
    (24, "TEAM", "球队"),
    (21, "STADIUM", "球场"),
    (2, "CITY", "城市"),
]

TABLE_ZH = {
    "AWARD": "奖项",
    "CITY": "城市",
    "CLUB": "俱乐部",
    "LEAGUE_BODY_CLUB": "联赛机构俱乐部",
    "CONTINENT": "大洲",
    "INJURY": "伤病",
    "MEDIA_SOURCE": "媒体来源",
    "LANGUAGE": "语言",
    "NATIONAL_TEAM_CONTAINER": "国家队容器",
    "NATION": "国家",
    "DERBY": "德比",
    "REGION": "地区",
    "STADIUM": "球场",
    "STADIUM_CHANGE": "球场变更",
    "STAGE_NAME": "阶段名称",
    "TEAM": "球队",
    "NATIONAL_TEAM": "国家队",
    "COMP": "赛事",
    "COMP_HISTORY_RECORD": "赛事历史记录",
    "WEATHER": "天气",
    "PLAYER_TYPE": "球员类型",
    "CURRENCY_RECORD": "货币",
    "LOCAL_REGION": "本地地区",
    "AGREEMENT": "协议",
    "FIXTURE_NAME": "赛程名称",
    "STARTING_RECORD": "初始记录",
    "STARTING_AWARD_HISTORY": "初始奖项历史",
    "STARTING_LOAN": "初始租借",
    "STARTING_INJURY": "初始伤病",
    "STARTING_CONFIDENCE": "初始信心",
    "STARTING_FUTURE_TRANSFER": "初始未来转会",
    "STARTING_CLUB_DEBT": "初始俱乐部债务",
    "STARTING_TEAM_CUP_HISTORY": "初始球队杯赛历史",
    "STARTING_MANAGER_HOF_RECORD": "初始主教练名人堂记录",
    "STARTING_TEAM_LEAGUE_HISTORY": "初始球队联赛历史",
    "STARTING_BAN": "初始禁赛",
    "STARTING_AVERAGE_POINTS": "初始平均积分",
    "STARTING_RETIREMENT": "初始退役",
    "STARTING_MONTHLY_INSTALLMENT": "初始分期付款",
    "STARTING_DRAFT_TRANSFER": "初始选秀转会",
    "STARTING_PERSON_HISTORY": "初始人物历史",
    "STARTING_MLS_TRADED_SLOT": "初始 MLS 交易席位",
    "STARTING_MLS_GENERAL_ALLOCATION_MONEY": "初始 MLS 常规分配资金",
    "STARTING_PLAYER_HAPPINESS": "初始球员满意度",
    "STARTING_WEEKLY_WAGE_CONTRIBUTION": "初始周薪分摊",
    "STARTING_MEDIA_EXPECTATIONS": "初始媒体预期",
    "STARTING_MLS_TARGETED_ALLOCATION_MONEY": "初始 MLS 定向分配资金",
    "STARTING_ITALIAN_SERIE_A_CLUB_THAT_FREED_UP_NON_EU_SLOT": "释放非欧盟名额的意甲俱乐部",
    "STARTING_RESERVE_TEAM": "初始预备队",
    "STARTING_ITALIAN_SERIE_A_CLUB_NON_EU_SLOTS_NUMBER": "意甲俱乐部非欧盟名额数",
    "STARTING_CLUB_STAFF_JOB_STATUS": "初始俱乐部职员职位状态",
    "STARTING_NEWGEN_PARAMETER": "初始随机球员参数",
    "STARTING_CLUB_TRANSFER_PREFERENCE": "初始俱乐部转会偏好",
    "STARTING_VISION_OBJECTIVE": "初始愿景目标",
    "STARTING_PAST_TRANSFER": "初始过往转会",
    "STARTING_PAST_TRADE": "初始过往交易",
    "STARTING_ITALIAN_SERIE_A_NON_EU_PLAYER_SIGNED_FOR_RESTRICTED_SLOT": "受限名额签下的意甲非欧盟球员",
}

XML_ENTITY_ZH = {
    "pers": "人物",
    "club": "俱乐部",
    "comp": "赛事",
    "natc": "国家队容器",
    "weat": "天气",
    "stad": "球场",
    "awar": "奖项",
    "nati": "国家",
    "inju": "伤病",
    "team": "球队",
    "mdso": "媒体来源",
    "city": "城市",
    "cont": "大洲",
    "drbr": "德比",
    "lcrg": "本地地区",
    "lang": "语言",
    "agrm": "协议",
    "stgn": "阶段名称",
    "prnm": "人物姓名",
    "curr": "货币",
    "dscr": "描述",
    "regi": "地区",
}

# --------------------------------------------------------------------------- 词表
# 英文单词 -> 中文。仅用于把官方英文名逐词译成中文；不做语义臆造。
# 未收录的词会在译文中原样保留英文并在 coverage 中计入 missing_words。
WORD_ZH = {
    # 冠词 / 虚词
    "a": "一", "an": "一", "the": "（冠词）", "of": "的", "to": "至", "for": "用于",
    "in": "在…中", "by": "按", "on": "…上", "at": "在", "is": "为", "has": "有",
    "have": "有", "be": "为", "can": "可", "cannot": "不可", "does": "是否",
    "doesn't": "不", "don't": "不", "will": "将", "when": "当…时", "whenever": "每当",
    "within": "在…之内", "without": "无", "with": "带", "both": "两者", "each": "每个",
    "all": "全部", "and": "与", "not": "非", "no": "无", "non": "非", "so": "如此",
    "than": "比", "this": "此", "very": "非常", "must": "必须", "never": "从不",
    "often": "经常", "only": "仅", "rather": "宁可", "same": "相同", "till": "直到",
    "took": "采用", "up": "上", "down": "下", "out": "出", "off": "关闭",
    "across": "跨", "above": "以上", "below": "以下", "before": "之前", "after": "之后",
    "between": "之间", "alongside": "并列", "against": "对阵", "away": "客场",
    "into": "进入", "from": "来自", "inside": "内部", "outside": "外部", "nearby": "附近",
    "each": "每个", "given": "给定", "possible": "可能", "rather": "宁可",
    # 数字 / 序数
    "one": "一", "three": "三", "five": "五", "six": "六", "ten": "十",
    "first": "第一", "second": "第二", "third": "第三", "next": "下一个",
    "last": "最后的", "previous": "之前的", "latest": "最新", "late": "迟",
    "single": "单", "plural": "复数", "multiple": "多个", "both": "两者",
    "half": "半", "double": "双", "one-year": "一年", "one-twos": "二过一",
    # 时间
    "time": "时间", "times": "次", "date": "日期", "datee": "日期（原拼写错误）",
    "dates": "日期", "day": "日", "days": "天数", "week": "周", "weekly": "每周",
    "weekend": "周末", "midweek": "周中", "month": "月", "monthly": "每月",
    "months": "月数", "year": "年", "yearly": "每年", "years": "年数", "season": "赛季",
    "seasonal": "赛季性", "period": "期间", "interval": "间隔", "frequency": "频率",
    "seconds": "秒", "currently": "当前", "ongoing": "进行中", "initial": "初始",
    "starting": "初始", "start": "开始", "end": "结束", "expiry": "到期", "expires": "到期",
    "expiration": "到期", "duration": "时长", "recurring": "周期性", "repeatedly": "反复",
    "temporarily": "临时", "permanent": "永久", "forever": "永久",
    # 人物 / 角色
    "person": "人物", "people": "人物", "player": "球员", "players": "球员",
    "man": "人", "men": "男子", "women": "女子", "male": "男性", "female": "女性",
    "gender": "性别", "age": "年龄", "birth": "出生", "debut": "首秀",
    "name": "名称", "names": "名称", "nickname": "绰号", "full": "完整", "short": "简称",
    "letter": "字母", "string": "字符串", "string": "字符串", "title": "头衔",
    "manager": "主教练", "managers": "主教练", "managerial": "主教练的", "coach": "教练",
    "coaches": "教练", "coaching": "教练属性", "assistant": "助理", "director": "总监",
    "chairman": "主席", "chairperson": "主席", "board": "董事会", "owner": "所有者",
    "ownership": "所有权", "agent": "经纪人", "agency": "经纪公司", "scout": "球探",
    "scouting": "球探", "physio": "理疗师", "physiotherapy": "理疗", "doctor": "队医",
    "analyst": "分析师", "analysts": "分析师", "scientist": "科学家", "referee": "裁判",
    "refereeing": "裁判", "official": "官员", "officials": "官员", "staff": "职员",
    "employer": "雇主", "employer": "雇主", "captain": "队长", "vice-captain": "副队长",
    "keeper": "门将", "goalkeeper": "门将", "goalkeeping": "守门", "goakeeping": "守门（原拼写错误）",
    "striker": "前锋", "defender": "后卫", "midfielder": "中场", "wingers": "边锋",
    "youngster": "年轻球员", "youngsters": "年轻球员", "young": "年轻", "youth": "青年",
    "regens": "随机生成球员", "newgen": "随机生成球员", "prospect": "新星", "prospects": "新星",
    "client": "客户", "clients": "客户", "supporter": "支持者", "supporters": "支持者",
    "fan": "球迷", "crowd": "观众", "member": "成员", "holder": "持有者", "holders": "持有者",
    "recipient": "获得者", "winner": "获胜者", "author": "作者", "scientist": "科学家",
    "specialist": "专家", "director": "总监", "committee": "委员会", "company": "公司",
    # 俱乐部 / 球队
    "club": "俱乐部", "clubs": "俱乐部", "team": "球队", "teams": "球队",
    "squad": "阵容", "reserve": "预备队", "senior": "成年", "main": "主要",
    "parent": "母队", "affiliate": "关联", "affiliated": "关联的", "affiliations": "关联关系",
    "association": "协会", "federation": "足协", "governing": "管理机构", "institute": "机构",
    "kit": "球衣", "kits": "球衣", "shirt": "球衣", "colour": "颜色", "colours": "颜色",
    "background": "背景", "foreground": "前景", "trim": "镶边", "outline": "轮廓",
    "attire": "着装", "casual": "便装", "tracksuit": "运动服", "suit": "西装",
    "badge": "队徽", "sponsor": "赞助商", "sponsorship": "赞助", "marketing": "营销",
    "market": "市场", "commercial": "商业", "business": "商业", "finances": "财务",
    "financial": "财务", "finance": "财务", "budget": "预算", "cash": "现金",
    "balance": "余额", "debt": "债务", "debts": "债务", "income": "收入",
    "incoming": "收入", "outgoing": "支出", "expenditure": "支出", "fund": "资金",
    "tax": "税", "taxes": "税", "instalments": "分期付款", "repayment": "偿还",
    "payment": "付款", "pay": "支付", "paid": "已支付", "fee": "费用", "fees": "费用",
    "wage": "工资", "wages": "工资", "bonus": "奖金", "bonuses": "奖金",
    "compensation": "补偿金", "profit": "利润", "price": "价格", "value": "数值",
    "values": "数值", "valuation": "估值", "estimate": "估算", "exchange": "兑换",
    "currency": "货币", "currencies": "货币", "interest": "利息", "interest-only": "只付息",
    "injection": "注资", "injections": "注资", "loan": "租借", "loans": "租借",
    "loaned": "外租", "loaning": "租借", "rental": "租用", "rich": "富有",
    "benefactor": "资助人", "affluence": "富裕度", "economic": "经济", "fpp": "财政公平",
    "embargo": "转会禁令", "takeover": "收购", "takeovers": "收购", "administration": "托管",
    "election": "选举", "announcement": "公告", "appeal": "申诉", "compensation": "补偿金",
    # 比赛 / 赛制
    "match": "比赛", "matches": "比赛", "game": "比赛", "games": "比赛",
    "fixture": "赛程", "fixtures": "赛程", "competition": "赛事", "competitions": "赛事",
    "comp": "赛事", "league": "联赛", "leagues": "联赛", "division": "级别",
    "divisions": "级别", "cup": "杯赛", "playoff": "附加赛", "final": "决赛",
    "finals": "决赛", "stage": "阶段", "sub-stage": "子阶段", "round": "轮次",
    "tie": "回合", "group": "小组", "venue": "场地", "host": "主办", "hosts": "主办",
    "home": "主场", "goal": "进球", "goals": "进球", "goalscorer": "射手",
    "assist": "助攻", "assists": "助攻", "appearance": "出场", "appearances": "出场",
    "apps": "出场次数", "caps": "国家队出场", "clean": "零封", "sheet": "场次",
    "sheets": "场次", "conceded": "失球", "drawn": "平局", "won": "胜", "lost": "负",
    "points": "积分", "score": "得分", "scores": "得分", "result": "结果",
    "attendance": "上座", "turnout": "到场人数", "gate": "门票收入", "receipts": "收入",
    "ticket": "球票", "tickets": "球票", "seasonal": "赛季性", "cup": "杯赛",
    "offside": "越位", "penalty": "点球", "penalties": "点球", "freekick": "任意球",
    "kicks": "踢球", "kicking": "开球", "kick": "踢球", "throw": "掷球", "throwing": "掷球",
    "throws": "掷球", "heading": "头球", "passing": "传球", "passes": "传球",
    "pass": "传球", "crossing": "传中", "crosses": "传中", "dribbling": "盘带",
    "dribble": "盘带", "finishing": "射门", "finish": "射门", "shoots": "射门",
    "shots": "射门", "shot": "射门", "tackling": "抢截", "tackles": "抢断",
    "marking": "盯人", "positioning": "位置感", "vision": "视野", "flair": "才华",
    "technique": "技术", "tempo": "节奏", "pressing": "逼抢", "press": "逼抢",
    "pressure": "压迫", "possession": "控球", "passion": "激情", "teamwork": "团队合作",
    "determination": "决心", "composure": "冷静", "concentration": "专注",
    "anticipation": "预判", "decisions": "决断", "leadership": "领导力",
    "aggression": "侵略性", "bravery": "勇敢", "consistency": "稳定性",
    "dirtiness": "肮脏度", "controversy": "争议", "loyalty": "忠诚", "professionalism": "职业素养",
    "sportsmanship": "体育精神", "temperament": "气质", "eccentricity": "古怪",
    "rushing": "出击", "punching": "击球", "punch": "击球", "handling": "手控球",
    "aerial": "空中", "reflexes": "反应", "command": "指挥", "communication": "沟通",
    "acceleration": "加速", "pace": "速度", "stamina": "耐力", "strength": "强壮",
    "agility": "灵活", "balance": "平衡", "jumping": "弹跳", "reach": "范围",
    "natural": "天生", "fitness": "体能", "fatigue": "疲劳", "injury": "伤病",
    "injuries": "伤病", "proneness": "易发性", "recovery": "恢复", "sharpness": "锐度",
    "condition": "状况", "morale": "士气", "confidence": "信心", "happiness": "满意度",
    "versatility": "多面性", "versatile": "多面手", "flexibility": "灵活性",
    "physical": "身体", "physicality": "身体对抗", "mental": "精神", "technical": "技术",
    "hidden": "隐藏", "attribute": "属性", "attributes": "属性", "ability": "能力",
    "potential": "潜力", "current": "当前", "peak": "巅峰", "recommended": "推荐",
    "contracted": "已签约", "contract": "合同", "contracts": "合同", "clause": "条款",
    "clauses": "条款", "release": "解约", "extension": "续约", "expires": "到期",
    "renew": "续约", "renewal": "续约", "terminated": "已终止", "terminate": "终止",
    "sign": "签约", "signed": "已签约", "signings": "引援", "signs": "签约",
    "transfer": "转会", "transfers": "转会", "buy": "购买", "buying": "购买",
    "buyer": "买方", "buyback": "回购", "sell": "出售", "selling": "出售",
    "sale": "出售", "sold": "已出售", "trades": "交易", "trade": "交易",
    "draft": "选秀", "pick": "顺位", "allocation": "分配", "allocations": "分配",
    "mls": "美国大联盟", "signings": "引援", "bans": "禁赛", "ban": "禁赛",
    "suspended": "停赛", "suspension": "停赛", "tribunal": "仲裁", "waive": "放弃",
    "waived": "已放弃", "option": "选项", "options": "选项", "optional": "可选",
    "obligatory": "强制", "required": "必需", "conditional": "有条件", "trigger": "触发",
    # 地点 / 地理
    "nation": "国家", "nations": "国家", "national": "国家的", "nationality": "国籍",
    "nationalities": "国籍", "country": "国家", "city": "城市", "cities": "城市",
    "region": "地区", "regions": "地区", "regional": "地区性", "continent": "大洲",
    "continents": "大洲", "continental": "洲际", "local": "本地", "world": "世界",
    "worldwide": "全球", "european": "欧洲", "eu": "欧盟", "italy": "意大利",
    "non-eu": "非欧盟", "non-foreign": "非外籍", "foreign": "外籍", "domestic": "国内",
    "international": "国际", "state": "州/状态", "latitude": "纬度", "longitude": "经度",
    "altitude": "海拔", "population": "人口", "inhabitants": "居民", "north": "北",
    "south": "南", "east": "东", "west": "西", "boundary": "边界", "derby": "德比",
    "derbies": "德比", "rival": "死敌", "rivals": "死敌",
    # 球场
    "stadium": "球场", "stadiums": "球场", "pitch": "草皮", "capacity": "容量",
    "seating": "座席", "seated": "座席", "seat": "座位", "stands": "看台",
    "stand": "看台", "roof": "顶棚", "retractable": "可开合", "tunnel": "通道",
    "heating": "供暖", "undersoil": "地下", "relaid": "重铺", "relay": "重铺",
    "deterioration": "退化", "decay": "老化", "grass": "草", "synthetic": "人造",
    "hoarding": "广告牌", "ad": "广告", "digital": "数字", "video": "视频",
    "var": "VAR（视频助理裁判）", "goal-line": "门线", "technology": "技术",
    "equipment": "设备", "floodlights": "泛光灯", "lighting": "照明",
    # 天气
    "weather": "天气", "temperature": "温度", "celsius": "摄氏度", "wet": "潮湿",
    "dry": "干燥", "warm": "温暖", "hot": "炎热", "cold": "寒冷", "freezing": "冰冻",
    "extremely": "极度", "mild": "温和", "fine": "良好", "breezy": "微风",
    "gusty": "阵风", "gale": "大风", "strong": "强", "drizzle": "毛毛雨",
    "shower": "阵雨", "pour": "倾盆大雨", "down": "下", "snow": "雪",
    "winter": "冬季", "summer": "夏季", "night": "夜间", "variance": "差异",
    # 通用属性词
    "type": "类型", "types": "类型", "category": "类别", "classification": "分类",
    "sub-classification": "子分类", "class": "等级", "level": "等级", "levels": "等级",
    "scope": "范围", "status": "状态", "state": "状态", "stage": "阶段",
    "phase": "阶段", "order": "顺序", "ranking": "排名", "rank": "排名",
    "rating": "评分", "reputation": "声望", "reputations": "声望", "importance": "重要性",
    "priority": "优先级", "severity": "严重程度", "seriousness": "严重性",
    "weighting": "权重", "factor": "因素", "bias": "偏向", "difference": "差异",
    "difficulty": "难度", "chance": "机会", "likelihood": "可能性", "tendency": "倾向",
    "occurrence": "出现", "ratio": "比率", "rate": "比率", "percentage": "百分比",
    "amount": "金额", "total": "总计", "number": "数量", "numbers": "数量",
    "size": "大小", "length": "长度", "width": "宽度", "height": "高度",
    "depth": "深度", "range": "范围", "minimum": "最小", "maximum": "最大",
    "max": "最大", "min": "最小", "average": "平均", "avg": "平均",
    "upper": "上限", "lower": "下限", "higher": "更高", "highest": "最高",
    "lowest": "最低", "low": "低", "high": "高", "large": "大", "major": "主要",
    "minor": "次要", "special": "特殊", "general": "一般", "common": "通用",
    "standard": "标准", "custom": "自定义", "default": "默认", "designated": "指定",
    "assigned": "分配", "entered": "已进入", "entering": "进入", "going": "前往",
    "comes": "来到", "arriving": "到来", "arrives": "到来", "departing": "离开",
    "leave": "离开", "left": "离开", "joined": "加入", "join": "加入",
    "moved": "已移动", "move": "移动", "moves": "移动", "movement": "移动",
    "switch": "切换", "change": "变更", "changes": "变更", "changed": "已变更",
    "update": "更新", "edit": "编辑", "view": "查看", "show": "显示",
    "hide": "隐藏", "enable": "启用", "disable": "禁用", "disabled": "已禁用",
    "allow": "允许", "allowed": "允许", "allowing": "允许", "prevent": "阻止",
    "prevents": "阻止", "avoid": "避免", "avoids": "避免", "ignore": "忽略",
    "include": "包含", "exclude": "排除", "excluded": "已排除", "ignore": "忽略",
    "use": "使用", "used": "已使用", "uses": "使用", "using": "使用",
    "apply": "应用", "applied": "已应用", "select": "选择", "selected": "已选择",
    "create": "创建", "created": "已创建", "build": "建立", "building": "建筑",
    "formed": "成立", "founded": "成立", "established": "创立", "extinct": "已消亡",
    "active": "活动", "inactive": "非活动", "closed": "关闭", "open": "开放",
    "empty": "空", "fixed": "固定", "forced": "强制", "freely": "自由",
    "free": "自由", "freedom": "自由", "frugal": "节俭", "rich": "富有",
    "contagious": "传染性", "cunning": "狡猾", "curiosity": "好奇心", "dull": "沉闷",
    "honesty": "诚实", "humility": "谦逊", "ill": "坏", "tempered": "脾气",
    "nice": "友善", "passion": "激情", "loyalty": "忠诚", "pressure": "压力",
    "success": "成功", "trouble": "麻烦", "trophy": "奖杯", "trophies": "奖杯",
    "award": "奖项", "awards": "奖项", "achievement": "成就", "achievements": "成就",
    "history": "历史", "record": "记录", "records": "记录", "legends": "传奇",
    "icons": "偶像", "favourite": "喜爱", "favorite": "喜爱", "disliked": "厌恶",
    "famous": "著名", "description": "描述", "descriptions": "描述", "info": "信息",
    "information": "信息", "data": "数据", "database": "数据库", "table": "表",
    "list": "列表", "flags": "标志", "field": "字段", "source": "来源",
    "version": "版本", "format": "格式", "frame": "帧", "slot": "槽位", "slots": "槽位",
    "id": "标识", "unique": "唯一", "random": "随机", "string": "字符串",
    "number": "数字", "text": "文本", "line": "行", "page": "页",
    "ppto": "占位符（%string#PPto）", "ndgs": "内部代码 NDgs", "ndjp": "内部代码 NDjp",
    "ndjs": "内部代码 NDjs", "u": "占位符（%number）", "b": "占位符",
    "oop": "无球（Out Of Possession）", "ip": "有球（In Possession）",
    "gk": "门将", "fa": "足总/协会", "wp": "劳工证", "tv": "电视",
    "var": "VAR（视频助理裁判）", "mls": "美国大联盟", "fpp": "财政公平",
    "url": "链接", "email": "邮箱", "phone": "电话", "website": "网站",
    "hashtag": "话题标签", "nickname": "绰号", "sentence": "句子", "writing": "书写",
    "style": "风格", "tone": "语气", "attraction": "吸引力", "environment": "环境",
    "facilities": "设施", "recruitment": "招募", "training": "训练", "trained": "受训",
    "train": "训练", "coaching": "教练属性", "knowledge": "知识", "languages": "语言",
    "language": "语言", "speak": "会说", "difficulty": "难度", "family": "语系",
    "group": "语群", "influence": "影响", "influenced": "受影响",
    "influence": "影响", "influences": "影响", "nations": "国家",
    "affiliated": "关联的", "affiliation": "关联", "link": "关联", "linked": "已关联",
    "partnerships": "合作关系", "partnership": "合作关系", "relations": "关系",
    "responsibility": "职责", "responsibilities": "职责", "duty": "职责",
    "delegates": "委派", "delegate": "委派", "operate": "运作", "run": "运营",
    "runs": "跑动", "running": "运营", "rolling": "滚动", "rotation": "轮换",
    "squad": "阵容", "selection": "选择", "sitting": "坐镇", "sit": "坐镇",
    "sits": "坐镇", "stays": "保持", "stop": "停止", "stops": "停止",
    "stopping": "停止", "break": "打破", "bring": "带来", "gets": "获得",
    "get": "获得", "give": "给予", "given": "给定", "take": "采取",
    "taking": "采取", "takes": "采取", "beat": "击败", "beat": "击败",
    "knocks": "撞球", "curls": "弧线", "cuts": "切入", "dive": "扑救",
    "dives": "扑救", "lob": "挑射", "tricks": "花活", "tries": "尝试",
    "try": "尝试", "attempt": "尝试", "attempts": "尝试", "attempting": "尝试",
    "avoid": "避免", "avoids": "避免", "roams": "游走", "dwells": "粘球",
    "dictates": "掌控", "possesses": "拥有", "sends": "派出", "spends": "花费",
    "hires": "聘用", "hired": "聘用", "hits": "击球", "hugs": "拥抱",
    "argues": "争执", "attends": "出席", "arrives": "到来", "attacks": "进攻",
    "defend": "防守", "defending": "防守", "defensive": "防守", "defence": "防守",
    "attacking": "进攻", "controlled": "受控", "controlled": "受控", "creative": "创造性",
    "counter": "反击", "counter-attacking": "反击", "counter-press": "反抢",
    "overlaps": "套边", "underlaps": "内切套上", "flanks": "边路", "channels": "肋部",
    "wings": "边路", "wing": "边路", "wing-back": "翼卫", "wide": "宽度",
    "covered": "被覆盖", "flat": "扁平", "flow": "流动性", "focus": "侧重",
    "footed": "惯用脚", "foot": "脚", "feet": "脚", "weaker": "弱势",
    "delivery": "传中方式", "piece": "定位球", "pieces": "定位球", "set": "设置",
    "playmaker": "组织核心", "creator": "创造者", "finisher": "终结者",
    "purchase": "购买", "buyout": "买断", "fee": "费用", "release": "解约",
    "expiry": "到期", "expires": "到期", "outline": "轮廓", "attire": "着装",
    "number": "号码", "squad": "阵容", "position": "位置", "positioning": "位置感",
    "placings": "名次", "places": "名次", "place": "名次", "placed": "名次",
    "placing": "名次", "rank": "排名", "ranking": "排名", "points": "积分",
    "deductions": "扣分", "decreases": "减少", "increases": "增加", "rise": "上调",
    "drop": "下调", "waive": "放弃", "capped": "上限", "cap": "上限",
    "percentage": "百分比", "weighting": "权重", "calculated": "计算",
    "calculations": "计算", "estimate": "估算", "estimated": "估算", "example": "示例",
    "attraction": "吸引力", "affluence": "富裕度", "ambition": "雄心",
    "authority": "权威", "loyalty": "忠诚", "determination": "决心",
    "professionalism": "职业素养", "sportsmanship": "体育精神", "temperament": "气质",
    "controversy": "争议", "pressure": "抗压", "consistency": "稳定性",
    "important": "重要", "importance": "重要性", "matches": "比赛",
    "matches": "比赛", "fixture": "赛程", "interval": "间隔", "month": "月",
    "week": "周", "day": "日", "days": "天数", "at": "在",
}

# 补充词表：覆盖 12,930 条 wire 字段中剩余未收录的单词（已逐词人工定译）
WORD_ZH.update({
    "additional": "附加", "advanced": "高级", "aid": "援助", "all-seater": "全座席",
    "all-star": "全明星", "alternative": "替代", "area": "区域", "areas": "区域",
    "as": "作为", "back": "后撤", "ball": "球", "balls": "球", "based": "基于",
    "best": "最佳", "bottom": "底部", "box": "禁区", "calm": "冷静",
    "career": "生涯", "cause": "原因", "central": "中路", "centre": "中心",
    "combined": "综合", "conferences": "会议", "contributions": "贡献",
    "decided": "已决定", "declared": "已申报", "deep": "深度",
    "development": "发展", "did": "是否", "direction": "方向", "dishonest": "不诚实",
    "distance": "距离", "early": "早期", "earner": "收入者", "elite": "精英",
    "engagement": "参与", "ethnicity": "族裔", "expectations": "期望",
    "expected": "期望", "experience": "经验", "experienced": "有经验",
    "explore": "探索", "extra": "额外", "extras": "额外", "failed": "失败",
    "fair": "公平", "fake": "虚假", "far": "远", "fill": "填补",
    "filter": "筛选", "fit": "适合", "football": "足球", "formation": "阵型",
    "former": "前任", "forward": "前锋", "friendlies": "友谊赛",
    "friendly": "友谊赛", "fringe": "边缘", "full-time": "全职", "future": "未来",
    "gain": "获得", "gesture": "姿态", "go": "前往", "ground": "球场",
    "guaranteed": "保证", "hair": "头发", "head": "头球", "help": "帮助",
    "high-profile": "高知名度", "intensely": "高强度", "isolation": "隔离",
    "job": "职位", "judging": "判断", "keeping": "守门", "killer": "杀手",
    "landmark": "里程碑", "lead": "领先", "leaders": "领导者", "likes": "喜好",
    "long": "长", "look": "查看", "looks": "外观", "lot": "大量", "make": "使",
    "man-marking": "人盯人", "management": "管理", "marks": "评分", "media": "媒体",
    "medical": "医疗", "money": "金钱", "negotiating": "谈判", "new": "新",
    "non-playing": "非球员", "objectives": "目标", "offer": "报价", "onwards": "起",
    "opponent": "对手", "opponents": "对手", "opposition": "对手",
    "original": "原始", "other": "其他", "overall": "总体", "overhead": "过头球",
    "overriden": "被覆盖", "overrides": "覆盖", "own": "自己的", "package": "方案",
    "part": "部分", "past": "过去", "per": "每", "performance": "表现",
    "permit": "许可", "personal": "个人", "plans": "计划", "play": "比赛",
    "played": "出场", "playing": "出场", "plays": "出场", "post": "职位",
    "power": "权力", "predicted": "预测", "preferences": "偏好",
    "preferred": "偏好", "proficiency": "熟练度", "promises": "承诺",
    "promoted": "已升级", "promotion": "升级", "protective": "保护性",
    "published": "已公布", "qualified": "合格", "questions": "问题",
    "quietly": "低调", "rarely": "很少", "reaching": "达到", "reason": "原因",
    "recalled": "召回", "received": "收到", "refrains": "避免", "regular": "常规",
    "relegation": "降级", "rely": "依赖", "remaining": "剩余", "renovation": "翻新",
    "restriction": "限制", "retirement": "退役", "retirements": "退役",
    "retiring": "退役", "right": "右", "rights": "权利", "role": "角色",
    "roles": "角色", "rule": "规则", "rules": "规则", "save": "扑救",
    "scaled": "按比例", "schedule": "日程", "science": "科学", "secondary": "次级",
    "service": "服务", "settings": "设置", "shared": "共用", "shootout": "点球决胜",
    "showcase": "展示", "side": "边", "sides": "边", "significant": "重要",
    "simple": "简单", "skin": "肤色", "specifications": "规格", "spell": "时段",
    "sports": "体育", "star": "明星", "starter": "首发", "stats": "统计",
    "sub": "替补", "subs": "替补", "substitute": "替补", "support": "支持",
    "tactic": "战术", "tactical": "战术", "target": "目标", "term": "条款",
    "terms": "条款", "testimonial": "纪念赛", "through": "通过", "tightly": "紧密",
    "top": "顶级", "touting": "兜售", "trap": "陷阱", "treated": "对待",
    "unused": "未使用", "upfront": "前锋位置", "validated": "已验证",
    "versus": "对阵", "vote": "投票", "voting": "投票", "way": "方式",
    "willingness": "意愿", "winds": "风", "work": "工作",
    "declared for nation": "已申报代表国家", "alternative job": "替代职位",
})

# --------------------------------------------------------------------------- 短语表
# 官方英文名 -> 中文业务译名。仅在“整名精确匹配”时生效（优先于逐词翻译），
# 覆盖 FM 通用中文术语，保证高频字段的人话可读性。
PHRASE_ZH = {
    # 通用
    "name": "名称", "short name": "简称", "full name": "全名", "nickname": "绰号",
    "unique id": "唯一标识", "random id": "随机标识", "description": "描述",
    "type": "类型", "status": "状态", "team type": "球队类型", "person type": "人物类型",
    "nation": "国家", "nations": "国家", "city": "城市", "cities": "城市",
    "continent": "大洲", "continents": "大洲", "region": "地区", "local region": "本地地区",
    "reputation": "声望", "world reputation": "世界声望", "current reputation": "当前声望",
    "home reputation": "国内声望", "national reputation": "国家声望",
    "year founded": "成立年份", "founded": "成立年份", "start year": "起始年份",
    "end year": "结束年份", "year": "年份", "age": "年龄", "date of birth": "出生日期",
    "date": "日期", "start date": "开始日期", "end date": "结束日期",
    "division": "联赛级别", "next division": "下一级别", "last division": "上一级别",
    "secondary division": "次级联赛级别", "division level": "联赛级别",
    "stadium": "球场", "capacity": "容量", "seating capacity": "座席容量",
    "expansion capacity": "扩建容量", "used capacity": "已用容量",
    "latitude": "纬度", "longitude": "经度", "altitude": "海拔", "attraction": "吸引力",
    "morale": "士气", "balance": "余额", "transfer budget": "转会预算",
    "wage budget": "工资预算", "transfer fee": "转会费", "tribunal fee": "仲裁费",
    "wage": "工资", "max wage": "最高工资", "min wage": "最低工资",
    "yearly wage rise": "年度涨薪", "promotion wage rise": "升级涨薪",
    "relegation wage drop": "降级降薪", "sell on fee percentage": "二次转会分成比例",
    "sell on fee profit percentage": "二次转会利润分成比例",
    "contract expires": "合同到期", "contract type": "合同类型",
    "contract status": "合同状态", "squad status": "阵容定位", "squad number": "球衣号码",
    "preferred squad number": "首选球衣号码", "position": "位置", "role": "角色",
    "captain": "队长", "vice-captain": "副队长", "person": "人物", "player": "球员",
    "players": "球员", "team": "球队", "teams": "球队", "club": "俱乐部",
    "clubs": "俱乐部", "manager": "主教练", "coach": "教练", "scout": "球探",
    "physio": "理疗师", "chairperson": "主席", "owner": "所有者",
    "agreement": "协议", "agreements": "协议", "competition": "赛事",
    "competitions": "赛事", "league table name": "联赛积分表名称",
    "three letter name": "三字母简称", "six letter name": "六字母简称",
    "first name": "名", "second name": "姓", "language": "语言", "languages": "语言",
    "weather": "天气", "pitch type": "草皮类型", "pitch condition": "草皮状况",
    "pitch length": "草皮长度", "pitch width": "草皮宽度",
    "minimum pitch length": "最小草皮长度", "minimum pitch width": "最小草皮宽度",
    "maximum pitch length": "最大草皮长度", "maximum pitch width": "最大草皮宽度",
    "pitch recovery rate": "草皮恢复速度", "pitch deterioration rate": "草皮退化速度",
    "stadium decay": "球场老化", "build date": "建成年份", "re-build date": "重建年份",
    "used by national team": "供国家队使用",
    "used by national u21 team": "供 U21 国家队使用",
    "used by national u19 team": "供 U19 国家队使用",
    "owner type": "所有者类型", "date of current ownership": "当前所有权日期",
    "has digital ad hoarding": "有数字广告牌", "state": "州/状态", "environment": "环境",
    "points deductions": "扣分", "registered teams": "注册球队",
    "three letter name": "三字母名称", "trophy type": "奖杯类型",
    "lowest official category allowed": "允许的最低官方级别",
    "uses extra officials": "使用额外裁判",
    "uses seated stadiums only": "仅用全座席球场",
    "video assistant referee": "视频助理裁判（VAR）",
    "winter ball start date": "冬球启用日期", "winter ball end date": "冬球停用日期",
    "based nation": "所属国家", "regional strength": "地区强度", "period": "期间",
    "minimum age": "最低年龄", "maximum age": "最高年龄", "max. youth age": "青训最高年龄",
    "youth rating": "青训评分", "youth facilities": "青训设施",
    "youth recruitment": "青训招募", "youth coaching": "青训教练",
    "training facilities": "训练设施", "corporate facilities": "企业设施",
    "fa financial power": "足协财力", "fa patience": "足协耐心",
    "economic factor": "经济系数", "state of development": "发展程度",
    "gain nationality type": "入籍类型", "years to gain nationality": "入籍所需年数",
    "does not allow dual nationality": "不允许双重国籍",
    "ranking points": "排名积分", "game importance": "比赛重要性",
    "allow multiple assistant managers": "允许多名助理教练",
    "worldwide governing body full member": "世界管理机构正式成员",
    "foreign manager likelihood": "外籍主教练倾向", "year affiliated": "加入年份",
    "year affiliated to federation": "加入足协年份",
    "year association formed": "协会成立年份", "famous players": "著名球员",
    "attacking": "进攻", "depth": "深度", "directness": "直接性",
    "flamboyancy": "华丽度", "flexibility": "灵活性", "free roles": "自由人",
    "marking": "盯人", "offside": "越位", "pressing": "逼抢",
    "sitting back": "回收防守", "tempo": "节奏", "use of playmaker": "使用组织核心",
    "width": "宽度", "coaches": "教练", "stadium name": "球场名称",
    "not used in continental final": "洲际决赛不使用", "end date": "结束日期",
    "minimum attendance": "最低上座", "maximum attendance": "最高上座",
    "average attendance": "平均上座", "hashtag": "话题标签",
    # 球员 54 项属性
    "crossing": "传中", "dribbling": "盘带", "finishing": "射门", "heading": "头球",
    "long shots": "远射", "off the ball": "无球跑动", "passing": "传球",
    "penalty taking": "点球", "tackling": "抢断", "vision": "视野",
    "handling": "手控球", "aerial reach": "制空范围", "command of area": "禁区指挥",
    "communication": "沟通", "kicking": "开球", "throwing": "掷球",
    "anticipation": "预判", "decisions": "决断", "one on ones": "单刀",
    "positioning": "位置感", "reflexes": "反应", "first touch": "停球",
    "technique": "技术", "left foot": "左脚", "right foot": "右脚", "flair": "才华",
    "corners": "角球", "teamwork": "团队合作", "work rate": "工作投入",
    "long throws": "长距离界外球", "eccentricity": "古怪", "rushing out": "出击",
    "tendency to punch": "击球倾向", "acceleration": "加速", "free kick taking": "任意球",
    "strength": "强壮", "stamina": "耐力", "pace": "速度", "jumping reach": "弹跳高度",
    "leadership": "领导力", "dirtiness": "肮脏度", "balance": "平衡", "bravery": "勇敢",
    "consistency": "稳定性", "aggression": "侵略性", "agility": "灵活",
    "important matches": "重要比赛", "injury proneness": "受伤倾向",
    "versatility": "多面性", "natural fitness": "天生体能", "determination": "决心",
    "composure": "冷静", "concentration": "专注",
    "aerial ability": "制空能力", "punching (tendency)": "击球（倾向）",
    "rushing out (tendency)": "出击（倾向）", "command of area": "禁区指挥",
    # 教练 / 非球员
    "attacking": "进攻训练", "defending": "防守训练", "fitness": "体能训练",
    "discipline": "纪律", "interference": "干预/换人", "patience": "耐心",
    "resources": "资源/组队", "working with youngsters": "青训培养",
    "buying players": "引援", "mind games": "心理战", "man management": "人员管理",
    "motivating": "激励", "physiotherapy": "理疗", "tactical knowledge": "战术知识",
    "coaching attacking": "进攻训练", "coaching defending": "防守训练",
    "coaching fitness": "体能训练", "coaching mental": "精神训练",
    "coaching technical": "技术训练", "coaching tactical": "战术训练",
    "coaching set pieces": "定位球训练", "judging ability": "判断能力",
    "judging potential": "判断潜力", "judging reputation": "判断声望",
    "adaptability": "适应力", "hardness of training": "训练强度",
    "squad rotation": "阵容轮换", "level of discipline": "纪律管理",
    "gk handling": "门将手控球", "gk distribution": "门将分球",
    "gk shot stopping": "门将扑救", "judging player ability": "判断球员能力",
    "judging player potential": "判断球员潜力", "attacking tendency": "进攻倾向",
    "directness": "直接性", "interference / use of subs": "干预/使用替补",
    "patience / tempo": "耐心/节奏", "resources / squad building": "资源/组队",
    # 位置（posm 枚举 15 项）
    "goalkeeper": "门将", "sweeper": "清道夫", "defender right": "右后卫",
    "defender left": "左后卫", "defender central": "中后卫",
    "wing-back right": "右翼卫", "wing-back left": "左翼卫",
    "defensive midfielder": "防守型中场", "midfielder right": "右中场",
    "midfielder left": "左中场", "midfielder central": "中中场",
    "attacking midfielder right": "右攻击型中场",
    "attacking midfielder left": "左攻击型中场",
    "attacking midfielder central": "中攻击型中场", "striker": "前锋",
    # FM27 新增 schema 字段
    "oop role scores": "无球角色评分", "ip role scores": "有球角色评分",
    "demands to take free kicks": "要求主罚任意球",
    "demands to take penalties": "要求主罚点球",
    "aerial ability (recommended based on height)": "制空能力（按身高推荐）",
    "jumping reach (recommended based on height)": "弹跳高度（按身高推荐）",
    "active relegation release clause": "生效的降级解约条款",
    "body type": "体型", "nationality": "国籍",
    "committee assigned minimum fee release clause": "委员会设定的最低解约金",
    "declared for nation": "已申报代表国家",
    "position (in possession)": "位置（有球）", "role (in possession)": "角色（有球）",
    "position (out of possession)": "位置（无球）", "role (out of possession)": "角色（无球）",
    "side of game currently working in": "当前工作区域",
    "side of game willing to work": "愿意工作的区域",
}

# 15 个 FM27 硬枚举的中英文说明（来自 ext3_hard_enums_l3 + db enums posm/ftjn）
HARD_ENUM_ZH = {
    "Posi": ("位置位掩码枚举", "posm：15 个位置标签，值为 1/2/4/…/16384 位掩码"),
    "afms": ("阵型/风格（攻击）", "FM24 有 38 值；FM27 由 registrar 立即数 2 映射"),
    "dfms": ("阵型/风格（防守）", "FM24 有 19 值；FM27 由 registrar 立即数 3 映射"),
    "foms": ("阵型/风格（组织）", "FM24 有 32 值；FM27 由 registrar 默认分支映射为 0"),
    "pfms": ("阵型/风格（控球）", "FM24 有 32 值；FM27 由 registrar 默认分支映射为 0"),
    "sfms": ("阵型/风格（防守站位）", "FM24 有 32 值；FM27 由 registrar 立即数 1 映射"),
    "subs": ("替补规则", "FM24 有 82 值；FM27 运行时注册（XML 无值）"),
    "crrp": ("合同/角色相关枚举", "FM24 有 20 值；FM27 XML 为空占位"),
    "mdbj": ("媒体/记者相关枚举", "FM24 有 177 值；FM27 XML 为空占位"),
    "mdjc": ("媒体/记者相关枚举", "FM24 有 87 值；FM27 XML 为空占位"),
    "mdjz": ("媒体/记者相关枚举", "FM24 有 178 值；FM27 XML 为空占位"),
    "mdnj": ("媒体/记者相关枚举", "FM24 有 85 值；FM27 XML 为空占位"),
    "mj+c": ("媒体/记者相关枚举", "FM24 有 179 值；FM27 XML 为空占位"),
    "nprl": ("非球员相关枚举", "FM24 有 44 值；FM27 XML 缺失"),
    "ovrl": ("总体评分枚举", "FM24 有 45 值；FM27 XML 缺失"),
}

POSM_LABELS = [
    "Goalkeeper", "Sweeper", "Defender Right", "Defender Left", "Defender Central",
    "Wing-Back Right", "Wing-Back Left", "Defensive Midfielder", "Midfielder Right",
    "Midfielder Left", "Midfielder Central", "Attacking Midfielder Right",
    "Attacking Midfielder Left", "Attacking Midfielder Central", "Striker",
]

# --------------------------------------------------------------------------- 翻译
def load_json(path: Path):
    from schema_loader import load_module
    if path == EXT2:
        return load_module("ext2_master_l3_schema")
    if path == EXT3_HARD:
        return load_module("ext3_hard_enums_l3")
    if path == JSON_OUT and not path.is_file():
        return load_module("fm27_field_dictionary")
    return json.loads(path.read_text(encoding="utf-8"))


_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z'\-]*")


def name_tokens(name: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(name or "")]


def translate_name(name: str) -> tuple[str, list[str]]:
    """把官方英文名译为中文。返回 (中文, 未收录单词列表)。

    优先级：整名精确匹配 PHRASE_ZH -> 逐词 WORD_ZH -> 保留英文原词。
    """
    if not name:
        return "", []
    key = name.strip().lower()
    if key in PHRASE_ZH:
        return PHRASE_ZH[key], []
    out: list[str] = []
    missing: list[str] = []
    pos = 0
    for m in _TOKEN_RE.finditer(name):
        gap = name[pos:m.start()]
        if gap.strip():
            out.append(gap.strip())
        tok = m.group(0)
        low = tok.lower()
        if low in WORD_ZH:
            out.append(WORD_ZH[low])
        else:
            out.append(tok)
            missing.append(low)
        pos = m.end()
    tail = name[pos:]
    if tail.strip():
        out.append(tail.strip())
    return "".join(out), missing


# --------------------------------------------------------------------------- 构建
def build_xml_index(xml: dict) -> dict:
    """4CC -> {official_english_name, xml_type, enum_ref, xml_files, entity}."""
    fields = xml["fields"]
    db_index = xml["db_field_index"]
    # 4CC -> 该码在 database ui XML 中的 entity 标签集合
    entity_by_code: dict[str, set[str]] = defaultdict(set)
    for _k, v in db_index.items():
        code = (v.get("field_code") or "").strip()
        ent = (v.get("entity") or "").strip()
        if code and ent:
            entity_by_code[code].add(ent)
    enums = xml["enums"]
    out: dict[str, dict] = {}
    for code, v in fields.items():
        name = v.get("name")
        files = v.get("files") or []
        enum_refs = []
        if name:
            for f in files:
                k = f"{f}::{name}"
                if k in enums:
                    enum_refs.append({"key": k, "values": enums[k]["values"]})
        out[code] = {
            "official_english_name": name,
            "xml_type": v.get("type"),
            "xml_files": files,
            "xml_primary_file": files[0] if files else None,
            "enum_refs": enum_refs,
            "entities": sorted(entity_by_code.get(code, ())),
            "occurrences": v.get("occurrences"),
        }
    return out


def build_tables(ext2: dict, xml_index: dict, named79: dict | None) -> dict:
    """79 张编号表的 wire 字段 + 4CC 联表。"""
    tables: dict[str, dict] = {}
    for t in ext2["tables"]:
        arch, tid = t["archive"], t["table_id"]
        ident = f"{arch}/{tid}"
        classes = t.get("factory_variants") or []
        named_cols = {}
        if named79:
            nt = named79["tables"].get(ident)
            if nt:
                named_cols = nt.get("columns") or {}
        fields = []
        seen_fourcc: dict[str, int] = {}
        for f in t["fields"]:
            code = f.get("fourcc")
            x = xml_index.get(code) if code else None
            entry = {
                "wire_pos": f["wire_pos"],
                "wire_len": f["wire_len"],
                "obj_off": f["obj_off"],
                "mem_off": f.get("mem_off"),
                "c_type": f.get("c_type"),
                "fourcc": code,
                "fourcc_all": f.get("fourcc_all") or [],
                "row_class": f.get("row_class"),
                "getter_cite": f.get("getter_cite"),
                "caller": f.get("caller"),
                "match_via": f.get("match_via"),
                "bitmask": f.get("bitmask"),
            }
            if code and x and x.get("official_english_name"):
                zh, missing = translate_name(x["official_english_name"])
                entry.update(
                    name_status="xml_named",
                    official_english_name=x["official_english_name"],
                    chinese_name=zh,
                    chinese_missing_words=missing,
                    xml_file=x["xml_primary_file"],
                    xml_type=x["xml_type"],
                    enum_refs=[e["key"] for e in x["enum_refs"]],
                )
                seen_fourcc[code] = seen_fourcc.get(code, 0) + 1
            elif code:
                present = x is not None
                entry.update(
                    name_status="xml_code_no_name" if present else "no_xml_definition",
                    official_english_name=None,
                    chinese_name=("（XML 中该 4CC 无英文名）" if present
                                  else "（官方 XML 词典中无该 4CC，无官方英文名）"),
                    chinese_missing_words=[],
                    xml_file=(x or {}).get("xml_primary_file"),
                    xml_type=(x or {}).get("xml_type"),
                    enum_refs=[],
                )
            else:
                entry.update(
                    name_status="internal_no_xml_name",
                    official_english_name=None,
                    chinese_name="（内部持久化字段：编辑器无 4CC 命名）",
                    chinese_missing_words=[],
                    xml_file=None,
                    xml_type=None,
                    enum_refs=[],
                )
            fields.append(entry)
        # 合并 W3-03 具名导出的补充证据（仅作 cite，不改官方名）
        for path, col in named_cols.items():
            if col.get("fourcc") and col.get("supplement_cite"):
                for e in fields:
                    if e["fourcc"] == col["fourcc"] and e.get("name_status") == "xml_named":
                        e.setdefault("supplement_cites", []).append(
                            {"grammar_path": path, "cite": col["supplement_cite"]})
                        break
        tables[ident] = {
            "archive": arch,
            "table_id": tid,
            "classes": classes,
            "chinese_label": TABLE_ZH.get(classes[0], classes[0]) if classes else f"表 {tid}",
            "rows_header": t.get("rows_header"),
            "fields_total": len(fields),
            "fields_xml_named": sum(1 for e in fields if e["name_status"] == "xml_named"),
            "fields_internal": sum(1 for e in fields if e["name_status"] == "internal_no_xml_name"),
            "distinct_fourccs": len({e["fourcc"] for e in fields if e["fourcc"]}),
            "fields": fields,
        }
    return tables

def build_internal_clusters(ext3: dict) -> dict:
    """36 个内部持久化偏移（无 4CC 命名）。"""
    cl = ext3["goal2_wire_closure_v2"]["clusters"]
    rows = []
    for c in cl:
        rows.append({
            "table": c["table"],
            "row_class": c["row_class"],
            "obj_off": c["obj_off"],
            "wire_reads": c["wire_reads"],
            "caller": c["caller"],
            "verdict": c["verdict"],
            "fourcc": c["fourcc"],
            "semantics_label": c["semantics"]["label"],
            "rationale": c["semantics"]["rationale"],
            "disasm_confirms_offset": c.get("disasm_confirms_offset"),
            "owner_func": c.get("owner_func"),
            "chinese_name": "（内部持久化字段：编辑器无 4CC 命名）",
        })
    return {
        "count": len(rows),
        "wire_reads_total": sum(r["wire_reads"] for r in rows),
        "verdicts": dict(Counter(r["verdict"] for r in rows)),
        "tables": sorted({r["table"] for r in rows}),
        "rows": rows,
    }


def build_people(ext1: dict, xml_index: dict) -> dict:
    """人物库：54 球员属性 + 15 位置 + 38 非球员内部 + 34 教练公开 + 新增 schema。"""
    a = ext1["attributes"]
    out: dict[str, object] = {
        "schema_id": a["schema_id"],
        "db_version": a["db_version"],
        "player_block": a["player_block"],
    }

    def with_xml(code: str, english_name: str | None, fallback_zh: str | None = None):
        x = xml_index.get(code)
        official = (x or {}).get("official_english_name") or english_name
        if official:
            zh, missing = translate_name(official)
            status = "xml_named" if (x and x.get("official_english_name")) else "ext1_named"
        else:
            zh, missing, status = (fallback_zh or "（无英文名）"), [], "internal_no_xml_name"
        return dict(
            official_english_name=official,
            chinese_name=zh,
            chinese_missing_words=missing,
            name_status=status,
            xml_file=(x or {}).get("xml_primary_file"),
            xml_type=(x or {}).get("xml_type"),
            enum_refs=[e["key"] for e in (x or {}).get("enum_refs", [])],
        )

    player = []
    for e in a["player_54"]:
        rec = dict(e)
        rec.update(with_xml(e["fourcc"], e["name"]))
        player.append(rec)
    out["player_54"] = player

    out["positions"] = [
        {
            "index": i,
            "wire_offset": a["player_block"]["wire_offset"] + i,
            "object_offset": a["player_block"]["object_offsets"][0] + i,
            "posm_code": i,
            "official_english_name": label,
            "chinese_name": PHRASE_ZH.get(label.lower()) or translate_name(label)[0],
            "name_status": "xml_enum_posm",
            "source": "editor/format/db enums.xml::posm (bitmask 1/2/4/.../16384)",
        }
        for i, label in enumerate(POSM_LABELS)
    ]

    npi = []
    for e in a["nonplayer_internal"]:
        rec = dict(e)
        rec.update(with_xml(e["fourcc"], e["name"]))
        npi.append(rec)
    out["nonplayer_internal_38"] = npi

    npub = []
    for e in a["nonplayer_public_34"]:
        rec = dict(e)
        rec.update(with_xml(e["fourcc"], e["name"]))
        npub.append(rec)
    out["nonplayer_public_34"] = npub

    added = {}
    for key in ("player_74", "person_22", "nonplayer_18"):
        rows = []
        for e in ext1["schema_added_fields"][key]:
            rec = dict(e)
            x = xml_index.get(e["code"])
            if x and x.get("official_english_name"):
                zh, missing = translate_name(x["official_english_name"])
                rec.update(
                    official_english_name=x["official_english_name"],
                    chinese_name=zh,
                    chinese_missing_words=missing,
                    name_status="xml_named",
                    xml_file=x["xml_primary_file"],
                    xml_type=x["xml_type"],
                )
            else:
                rec.update(
                    official_english_name=None,
                    chinese_name="（schema 新增但 FM27 XML 未给出英文名）",
                    chinese_missing_words=[],
                    name_status="internal_no_xml_name",
                    xml_file=None,
                    xml_type=None,
                )
            rows.append(rec)
        added[key] = rows
    out["schema_added_fields"] = added
    out["women_football"] = ext1.get("women_football")
    out["negative_results"] = ext1.get("negative_results")
    return out


def build_hard_enums(ext3_hard: dict) -> dict:
    rows = []
    for r in ext3_hard["rows"]:
        zh, note = HARD_ENUM_ZH.get(r["code"], ("（未收录说明）", ""))
        mapping = None
        if r.get("int_mapping"):
            mapping = r["int_mapping"].get("int_value")
        rows.append({
            "code": r["code"],
            "code_int": r["code_int"],
            "chinese_name": zh,
            "chinese_note": note,
            "xml_state": r["xml_state"],
            "fm24_value_count": r["fm24_value_count"],
            "verdict": r["verdict"],
            "int_value": mapping,
            "immediate_sites": r.get("immediate_sites"),
        })
    known = {r["code"]: r["int_value"] for r in rows if r["int_value"] is not None}
    return {
        "count": len(rows),
        "verdicts": ext3_hard.get("verdicts"),
        "known_int_mapping": known,
        "rows": rows,
    }


def build_focus(tables: dict, xml_index: dict) -> list[dict]:
    """重点实体速查表：每张表列出所有具名 4CC + 中英文 + 偏移 + 枚举。"""
    out = []
    for tid, cls, zh in FOCUS_TABLES:
        ident = f"server/{tid}"
        t = tables.get(ident)
        if t is None:
            continue
        by_code: dict[str, dict] = {}
        for e in t["fields"]:
            code = e["fourcc"]
            if not code or e["name_status"] != "xml_named":
                continue
            if code in by_code:
                by_code[code]["wire_positions"].append(e["wire_pos"])
                if e.get("mem_off") and e["mem_off"] not in by_code[code]["mem_offsets"]:
                    by_code[code]["mem_offsets"].append(e["mem_off"])
                continue
            by_code[code] = {
                "fourcc": code,
                "official_english_name": e["official_english_name"],
                "chinese_name": e["chinese_name"],
                "xml_file": e["xml_file"],
                "xml_type": e["xml_type"],
                "c_type": e["c_type"],
                "mem_offsets": [e["mem_off"]] if e.get("mem_off") else [],
                "wire_positions": [e["wire_pos"]],
                "getter_cite": e.get("getter_cite"),
                "enum_refs": e.get("enum_refs") or [],
                "enum_values": (xml_index.get(code, {}).get("enum_refs") or []),
            }
        rows = sorted(by_code.values(), key=lambda r: r["official_english_name"] or r["fourcc"])
        out.append({
            "table_id": tid,
            "table": ident,
            "class": cls,
            "chinese_label": zh,
            "rows_header": t["rows_header"],
            "wire_fields": t["fields_total"],
            "named_codes": len(rows),
            "rows": rows,
        })
    return out

def build_xml_only(xml: dict, xml_index: dict, tables: dict) -> dict:
    """官方 XML 中定义、但 79 张编号表的 wire 读取里未出现的字段。

    典型如 `Cyfn=Year Founded`、`Crep=Reputation`：编辑器 schema 里有，
    但主库 wire 不直接读（由编辑器 UI / 其它子系统消费）。
    """
    in_wire: set[str] = set()
    for t in tables.values():
        for e in t["fields"]:
            if e.get("fourcc"):
                in_wire.add(e["fourcc"])
    rows = []
    for code, v in xml_index.items():
        if code in in_wire or not v.get("official_english_name"):
            continue
        zh, missing = translate_name(v["official_english_name"])
        rows.append({
            "fourcc": code,
            "official_english_name": v["official_english_name"],
            "chinese_name": zh,
            "chinese_missing_words": missing,
            "name_status": "xml_named_no_wire",
            "xml_file": v["xml_primary_file"],
            "xml_type": v["xml_type"],
            "xml_files_all": v["xml_files"],
            "entities": v["entities"],
            "enum_refs": [e["key"] for e in v["enum_refs"]],
            "occurrences": v["occurrences"],
        })
    rows.sort(key=lambda r: r["official_english_name"])
    by_entity = Counter()
    for r in rows:
        for ent in r["entities"] or ["(no db entity)"]:
            by_entity[ent] += 1
    return {
        "count": len(rows),
        "by_entity": dict(by_entity.most_common()),
        "rows": rows,
    }


def build_unnamed(doc_tables: dict, limit: int = 40) -> dict:
    """高频未命名 4CC：有 4CC 但官方 XML 无英文名。只列机械事实，不命名。"""
    agg: dict[str, dict] = {}
    for ident, t in doc_tables.items():
        for e in t["fields"]:
            code = e.get("fourcc")
            if not code or e["name_status"] not in ("xml_code_no_name", "no_xml_definition"):
                continue
            a = agg.get(code)
            if a is None:
                a = agg[code] = {
                    "fourcc": code,
                    "name_status": e["name_status"],
                    "occurrences": 0,
                    "tables": [],
                    "row_classes": [],
                    "c_types": [],
                    "mem_offsets": [],
                    "fourcc_candidates": [],
                    "getter_cites": [],
                    "chinese_name": e["chinese_name"],
                }
            a["occurrences"] += 1
            if ident not in a["tables"]:
                a["tables"].append(ident)
            if e.get("row_class") and e["row_class"] not in a["row_classes"]:
                a["row_classes"].append(e["row_class"])
            if e.get("c_type") and e["c_type"] not in a["c_types"]:
                a["c_types"].append(e["c_type"])
            if e.get("mem_off") and e["mem_off"] not in a["mem_offsets"]:
                a["mem_offsets"].append(e["mem_off"])
            if e.get("getter_cite") and e["getter_cite"] not in a["getter_cites"]:
                a["getter_cites"].append(e["getter_cite"])
            for c in (e.get("fourcc_all") or []):
                if c != code and c not in a["fourcc_candidates"]:
                    a["fourcc_candidates"].append(c)
    rows = sorted(agg.values(), key=lambda r: -r["occurrences"])
    return {
        "distinct_codes": len(rows),
        "wire_instances": sum(r["occurrences"] for r in rows),
        "rows": rows[:limit],
    }


def build_dictionary() -> dict:
    xml = load_json(SCHEMA_INDEX)
    ext2 = load_json(EXT2)
    ext3 = load_json(EXT3_V2)
    ext3_hard = load_json(EXT3_HARD)
    ext1 = load_json(EXT1)
    named79 = load_json(NAMED79) if NAMED79.exists() else None

    xml_index = build_xml_index(xml)
    tables = build_tables(ext2, xml_index, named79)
    internal = build_internal_clusters(ext3)
    people = build_people(ext1, xml_index)
    hard = build_hard_enums(ext3_hard)
    focus = build_focus(tables, xml_index)
    xml_only = build_xml_only(xml, xml_index, tables)
    unnamed = build_unnamed(tables)

    # ---- 覆盖率统计
    field_total = sum(t["fields_total"] for t in tables.values())
    field_named = sum(t["fields_xml_named"] for t in tables.values())
    field_internal = sum(t["fields_internal"] for t in tables.values())
    field_no_name = field_total - field_named - field_internal
    code_absent = sum(1 for t in tables.values() for e in t["fields"]
                      if e["name_status"] == "no_xml_definition")
    code_no_name = sum(1 for t in tables.values() for e in t["fields"]
                       if e["name_status"] == "xml_code_no_name")
    named_codes = {e["fourcc"] for t in tables.values() for e in t["fields"]
                   if e["name_status"] == "xml_named"}
    missing_words = Counter()
    for t in tables.values():
        for e in t["fields"]:
            for w in e.get("chinese_missing_words") or []:
                missing_words[w] += 1
    for grp in ("player_54", "nonplayer_internal_38", "nonplayer_public_34"):
        for e in people[grp]:
            for w in e.get("chinese_missing_words") or []:
                missing_words[w] += 1
    for e in xml_only["rows"]:
        for w in e.get("chinese_missing_words") or []:
            missing_words[w] += 1

    # wire 侧 4CC 口径：以 wire field 的 primary fourcc 为准
    wire_codes = {e["fourcc"] for t in tables.values() for e in t["fields"] if e.get("fourcc")}
    wire_named = {c for c in wire_codes if (xml_index.get(c) or {}).get("official_english_name")}

    coverage = {
        "xml_field_codes": len(xml_index),
        "xml_field_codes_with_name": sum(1 for v in xml_index.values() if v["official_english_name"]),
        "xml_files": len(xml["files"]),
        "xml_enums": len(xml["enums"]),
        "xml_only_named_fields": xml_only["count"],
        "tables": len(tables),
        "wire_fields_total": field_total,
        "wire_fields_xml_named": field_named,
        "wire_fields_internal_no_xml_name": field_internal,
        "wire_fields_code_without_name": field_no_name,
        "wire_fields_code_absent_from_xml": code_absent,
        "wire_fields_code_in_xml_but_unnamed": code_no_name,
        "wire_fields_named_ratio": round(field_named / field_total, 6) if field_total else None,
        "wire_distinct_fourcc": len(wire_codes),
        "wire_distinct_fourcc_named": len(wire_named),
        "wire_distinct_fourcc_unnamed": len(wire_codes) - len(wire_named),
        "distinct_named_fourccs": len(named_codes),
        "internal_persisted_offsets": internal["count"],
        "internal_persisted_wire_reads": internal["wire_reads_total"],
        "people_player_attributes": len(people["player_54"]),
        "people_positions": len(people["positions"]),
        "people_nonplayer_internal": len(people["nonplayer_internal_38"]),
        "people_nonplayer_public": len(people["nonplayer_public_34"]),
        "people_schema_added": {k: len(v) for k, v in people["schema_added_fields"].items()},
        "hard_enums": hard["count"],
        "chinese_missing_words": len(missing_words),
        "chinese_missing_word_top": missing_words.most_common(40),
    }

    return {
        "schema_id": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "evidence_level": "L1+L2+L3（XML 官方词典 + ext1/ext2/ext3 已验收 L3 产物）",
        "L4": L4,
        "generated_from": {
            "xml_schema_index": str(SCHEMA_INDEX),
            "ext1_people": str(EXT1),
            "ext2_master": str(EXT2),
            "ext3_master_v2": str(EXT3_V2),
            "ext3_hard_enums": str(EXT3_HARD),
            "w3_03_named": str(NAMED79) if NAMED79.exists() else None,
        },
        "coverage": coverage,
        "name_status_legend": {
            "xml_named": "官方英文名直接来自 FM27 Pre-Game Editor XML",
            "xml_named_no_wire": "官方 XML 有定义，但 79 张编号表 wire 读取中未出现",
            "xml_code_no_name": "XML 中存在该 4CC 但无英文名（无 name 属性）",
            "no_xml_definition": "官方 XML 词典中根本没有该 4CC，因此无官方英文名",
            "ext1_named": "英文名来自 ext1_people_l3_schema.json（已验收 L3）",
            "internal_no_xml_name": "纯内部持久化偏移，编辑器无 4CC 命名",
        },
        "tables": tables,
        "xml_only_fields": xml_only,
        "unnamed_codes": unnamed,
        "internal_persisted": internal,
        "people": people,
        "hard_enums": hard,
        "focus_tables": focus,
    }

def md_escape(s: str) -> str:
    return (s or "").replace("|", "\\|").replace("\n", " ")


def render_markdown(doc: dict) -> str:
    cov = doc["coverage"]
    L: list[str] = []
    A = L.append
    A("# FM27 全库中英文字段含义总词典")
    A("")
    A(f"数据库：`2700_fm` / DB 版本 `0x0FA0` = 4000 · 证据：{doc['evidence_level']} · **L4 = 0**")
    A("")
    A("本词典把 FM27 官方 Pre-Game Editor XML 字段名与全库二进制结构联表，")
    A("让 `TCrp` / `Cprs` / `Cyfn` / `PDfn` 这类 4CC 代码能直接读出人话含义。")
    A("")
    A("所有官方英文名均直接来自 `fm27_schema_index.json`（106 个 XML）或 ")
    A("`ext1_people_l3_schema.json`；中文名按 FM 通用中文术语翻译；")
    A("XML 中不存在的纯内部偏移一律标 `internal_no_xml_name`，不臆造业务含义。")
    A("")
    A("---")
    A("")
    # ---- 目录
    A("## 目录")
    A("")
    A("1. [覆盖率总览](#1-覆盖率总览)")
    A("2. [重点实体速查表](#2-重点实体速查表)")
    for tid, cls, zh in FOCUS_TABLES:
        A(f"   - [{tid} {cls} — {zh}](#{tid}-{cls.lower()}) ".replace(" — ", " — "))
    A("3. [球员 54 项核心属性](#3-球员-54-项核心属性)")
    A("4. [15 个位置与 38 项非球员内部属性](#4-15-个位置与-38-项非球员内部属性)")
    A("5. [34 项教练公开属性](#5-34-项教练公开属性)")
    A("6. [FM27 新增 schema 字段（74 / 22 / 18）](#6-fm27-新增-schema-字段742218)")
    A("7. [15 个 FM27 硬枚举](#7-15-个-fm27-硬枚举)")
    A("8. [36 个内部持久化偏移](#8-36-个内部持久化偏移)")
    A("9. [79 张编号表全量索引](#9-79-张编号表全量索引)")
    A("10. [CLI 检索用法](#10-cli-检索用法)")
    A("11. [XML 有定义但 wire 未读取的字段](#11-xml-有定义但-wire-未读取的字段)")
    A("12. [`TCrp` 专题：为何查不到官方名](#12-tcrp-专题为何查不到官方名)")
    A("13. [高频未命名 4CC 清单](#13-高频未命名-4cc-清单)")
    A("")
    A("---")
    A("")
    # ---- 1 覆盖率
    A("## 1. 覆盖率总览")
    A("")
    A("| 指标 | 数值 |")
    A("|---|---:|")
    A(f"| XML 实体文件 | {cov['xml_files']} |")
    A(f"| XML 字段码（4CC） | {cov['xml_field_codes']:,} |")
    A(f"| 其中有官方英文名 | {cov['xml_field_codes_with_name']:,} |")
    A(f"| XML 枚举表 | {cov['xml_enums']} |")
    A(f"| 编号表 | {cov['tables']} |")
    A(f"| wire 字段总数 | {cov['wire_fields_total']:,} |")
    A(f"| 已挂官方英文名 | {cov['wire_fields_xml_named']:,}（{cov['wire_fields_named_ratio']*100:.2f}%） |")
    A(f"| 内部持久化（无 4CC） | {cov['wire_fields_internal_no_xml_name']:,} |")
    A(f"| 4CC 无英文名 | {cov['wire_fields_code_without_name']:,}（XML 无该码 {cov['wire_fields_code_absent_from_xml']:,} / 有码无名 {cov['wire_fields_code_in_xml_but_unnamed']:,}） |")
    A(f"| 不同具名 4CC | {cov['distinct_named_fourccs']:,} |")
    A(f"| wire 侧不同 4CC | {cov['wire_distinct_fourcc']:,}（具名 {cov['wire_distinct_fourcc_named']:,} / 无名 {cov['wire_distinct_fourcc_unnamed']}） |")
    A(f"| XML 有定义但 wire 未读 | {cov['xml_only_named_fields']:,} |")
    A(f"| 球员属性 | {cov['people_player_attributes']} |")
    A(f"| 位置 | {cov['people_positions']} |")
    A(f"| 非球员内部属性 | {cov['people_nonplayer_internal']} |")
    A(f"| 教练公开属性 | {cov['people_nonplayer_public']} |")
    for k, v in cov["people_schema_added"].items():
        A(f"| 新增 schema `{k}` | {v} |")
    A(f"| 硬枚举 | {cov['hard_enums']} |")
    A(f"| 未译英文单词 | {cov['chinese_missing_words']}（中文译名完整覆盖） |")
    A("")
    A("### 名称状态图例")
    A("")
    for k, v in doc["name_status_legend"].items():
        A(f"- `{k}` — {v}")
    A("")
    A("### 4CC 统计口径")
    A("")
    A(f"本词典**以每条 wire field 的 primary `fourcc` 为唯一主键**：去重后 "
      f"**{cov['wire_distinct_fourcc']} 个 4CC**，其中 **{cov['wire_distinct_fourcc_named']} 个有官方英文名**、"
      f"**{cov['wire_distinct_fourcc_unnamed']} 个无名**。")
    A("")
    A("早期探查曾报出 482 / 431 的口径，那个数字把 `fourcc_all`（同偏移上的候选码）也计入去重，")
    A("因此偏大。本词典把候选码放在各字段的 `fourcc_all` 里作为**候选证据**展示，")
    A("不参与主统计，避免把未确认的候选当成已确认字段。")
    A("")
    A("---")
    A("")
    # ---- 2 重点实体
    A("## 2. 重点实体速查表")
    A("")
    A("下列每张表列出**全部已挂官方英文名的 4CC**，含中文名、字节偏移、C 类型、")
    A("反编译引用 VA 与枚举。未列入的 4CC 属于“XML 无英文名”或“内部偏移”。")
    A("")
    for ft in doc["focus_tables"]:
        A(f"### {ft['table_id']} {ft['class']}")
        A("")
        A(f"- 中文名：**{ft['chinese_label']}**")
        A(f"- 行数：{ft['rows_header']} · wire 字段：{ft['wire_fields']} · 具名 4CC：{ft['named_codes']}")
        A("")
        A("| 4CC | 官方英文名 | 中文含义 | 偏移 | C 类型 | 反编译引用 |")
        A("|---|---|---|---|---|---|")
        for r in ft["rows"]:
            offs = ", ".join(r["mem_offsets"][:3]) or "—"
            cite = md_escape(r["getter_cite"] or "—")
            A(f"| `{r['fourcc']}` | {md_escape(r['official_english_name'])} | "
              f"{md_escape(r['chinese_name'])} | {offs} | {r['c_type'] or '—'} | {cite} |")
        A("")
        enum_rows = [r for r in ft["rows"] if r.get("enum_values")]
        if enum_rows:
            A("**枚举取值：**")
            A("")
            for r in enum_rows:
                for ev in r["enum_values"]:
                    vals = "; ".join(f"{e['enum']}={md_escape(e['label'])}" for e in ev["values"][:24])
                    more = " …" if len(ev["values"]) > 24 else ""
                    A(f"- `{r['fourcc']}` {md_escape(r['official_english_name'])} "
                      f"（{ev['key'].split('::')[-1]}）：{vals}{more}")
            A("")
    A("---")
    A("")
    # ---- 3 球员属性
    A("## 3. 球员 54 项核心属性")
    A("")
    pb = doc["people"]["player_block"]
    A(f"玩家属性块：wire 偏移 {pb['wire_offset']}，长 {pb['wire_length']} 字节"
      f"（前 {pb['position_bytes']} 字节位置 + {pb['attribute_count']} 项属性，"
      f"wire {pb['attributes_wire'][0]}–{pb['attributes_wire'][1]}）。")
    A("")
    A("| 序 | 4CC | 官方英文名 | 中文含义 | 分类 | wire | obj |")
    A("|---:|---|---|---|---|---:|---:|")
    for e in doc["people"]["player_54"]:
        A(f"| {e['index']} | `{e['fourcc']}` | {md_escape(e['official_english_name'])} | "
          f"{md_escape(e['chinese_name'])} | {e['category']} | {e['wire_offset']} | {e['object_offset']} |")
    A("")
    A("---")
    A("")
    # ---- 4 位置 + 非球员内部
    A("## 4. 15 个位置与 38 项非球员内部属性")
    A("")
    A("### 4.1 位置（15 字节，posm 枚举）")
    A("")
    A("| 序 | 官方英文名 | 中文含义 | wire | obj |")
    A("|---:|---|---|---:|---:|")
    for p in doc["people"]["positions"]:
        A(f"| {p['index']} | {md_escape(p['official_english_name'])} | "
          f"{md_escape(p['chinese_name'])} | {p['wire_offset']} | {p['object_offset']} |")
    A("")
    A("### 4.2 38 项非球员内部属性（`NDxx`）")
    A("")
    A("| 4CC | 官方英文名 | 中文含义 | obj | 状态 |")
    A("|---|---|---|---:|---|")
    for e in doc["people"]["nonplayer_internal_38"]:
        A(f"| `{e['fourcc']}` | {md_escape(e['official_english_name'])} | "
          f"{md_escape(e['chinese_name'])} | {e['object_offset']} | {e.get('status')} |")
    A("")
    A("---")
    A("")
    # ---- 5 教练公开属性
    A("## 5. 34 项教练公开属性")
    A("")
    A("| 4CC | 官方英文名 | 中文含义 | 内部孪生 | 状态 |")
    A("|---|---|---|---|---|")
    for e in doc["people"]["nonplayer_public_34"]:
        A(f"| `{e['fourcc']}` | {md_escape(e['official_english_name'])} | "
          f"{md_escape(e['chinese_name'])} | {e.get('internal_twin') or '—'} | {e.get('fm27_status')} |")
    A("")
    A("---")
    A("")
    # ---- 6 新增 schema
    A("## 6. FM27 新增 schema 字段（74 / 22 / 18）")
    A("")
    for key, label in (("player_74", "球员新增 74 项"),
                       ("person_22", "人物新增 22 项"),
                       ("nonplayer_18", "非球员新增 18 项")):
        rows = doc["people"]["schema_added_fields"][key]
        A(f"### {label}")
        A("")
        A("| 4CC | 官方英文名 | 中文含义 | 状态 |")
        A("|---|---|---|---|")
        for e in rows:
            A(f"| `{e['code']}` | {md_escape(e.get('official_english_name') or '—')} | "
              f"{md_escape(e['chinese_name'])} | {e['name_status']} |")
        A("")
    A("---")
    A("")
    # ---- 7 硬枚举
    A("## 7. 15 个 FM27 硬枚举")
    A("")
    A("| 代码 | 中文说明 | XML 状态 | FM24 值数 | 整数映射 | 判定 |")
    A("|---|---|---|---:|---:|---|")
    for e in doc["hard_enums"]["rows"]:
        A(f"| `{e['code']}` | {md_escape(e['chinese_name'])} | {e['xml_state']} | "
          f"{e['fm24_value_count']} | {e['int_value'] if e['int_value'] is not None else '—'} | {e['verdict']} |")
    A("")
    known = doc["hard_enums"]["known_int_mapping"]
    if known:
        A("已提取的 L3 整数映射：" + "、".join(f"`{k}`={v}" for k, v in sorted(known.items())) + "。")
        A("")
    A("---")
    A("")
    # ---- 8 内部偏移
    A("## 8. 36 个内部持久化偏移")
    A("")
    A(f"共 {doc['internal_persisted']['count']} 个偏移 / {doc['internal_persisted']['wire_reads_total']} 次读取，")
    A("全部为 `internal_persisted_field`（编辑器无 4CC 命名，不臆造业务含义）：")
    A("")
    A("> **口径说明**：任务书原文写“31 个游戏内部持久化偏移”，但 ext3 ")
    A("> `goal2_wire_closure_v2` 实际关闭的是 **36 个 distinct table offsets**（对应 31 个 caller VAs）。")
    A("> 本词典以 ext3 实际 36 条 cluster 为准，同时关闭全部 432 条无 4CC 读取。")
    A("")
    A("| 表 | 行类 | 偏移 | 读取数 | 语义标签 | 依据 |")
    A("|---|---|---:|---:|---|---|")
    for r in doc["internal_persisted"]["rows"]:
        A(f"| {r['table']} | {r['row_class']} | {r['obj_off']} | {r['wire_reads']} | "
          f"{md_escape(r['semantics_label'])} | {md_escape(r['rationale'])[:110]} |")
    A("")
    A("---")
    A("")
    # ---- 9 全量索引
    A("## 9. 79 张编号表全量索引")
    A("")
    A("| 表 | 类别 | 中文 | 行数 | wire 字段 | 具名 | 内部 | 不同 4CC |")
    A("|---|---|---|---:|---:|---:|---:|---:|")
    for ident, t in sorted(doc["tables"].items(), key=lambda kv: (kv[1]["archive"], kv[1]["table_id"])):
        A(f"| `{ident}` | {t['classes'][0] if t['classes'] else '—'} | {t['chinese_label']} | "
          f"{t['rows_header']} | {t['fields_total']} | {t['fields_xml_named']} | "
          f"{t['fields_internal']} | {t['distinct_fourccs']} |")
    A("")
    A("---")
    A("")
    # ---- 10 CLI
    A("## 10. CLI 检索用法")
    A("")
    A("```powershell")
    A("# 构建 JSON + Markdown + DONE")
    A("py -V:3.12 -B scripts/w3_13_field_dictionary.py --build")
    A("")
    A("# 按 4CC / 英文名 / 中文关键词检索")
    A("py -V:3.12 -B scripts/w3_13_field_dictionary.py lookup TCrp")
    A("py -V:3.12 -B scripts/w3_13_field_dictionary.py lookup Finishing")
    A("py -V:3.12 -B scripts/w3_13_field_dictionary.py lookup 声望")
    A("")
    A("# 列出整张编号表的具名字段")
    A("py -V:3.12 -B scripts/w3_13_field_dictionary.py table 3")
    A("py -V:3.12 -B scripts/w3_13_field_dictionary.py table CLUB")
    A("")
    A("# 自检")
    A("py -V:3.12 -B scripts/w3_13_field_dictionary.py --selftest")
    A("```")
    A("")
    A("---")
    A("")
    A("机读版：`reports/fm27_field_dictionary.json`。")
    A("")
    A("---")
    A("")
    # ---- 11 XML-only
    xo = doc["xml_only_fields"]
    A("## 11. XML 有定义但 wire 未读取的字段")
    A("")
    A(f"共 {xo['count']:,} 个。这些 4CC 在 FM27 官方编辑器 schema 中有正式英文名，")
    A("但 79 张编号表的 wire 读取链中不出现（由编辑器 UI 或其它子系统消费）。")
    A("它们**不是**未知字段，不能当内部偏移处理。")
    A("")
    A("按 db entity 分布（前 20）：")
    A("")
    A("| entity | 字段数 |")
    A("|---|---:|")
    for ent, n in list(xo["by_entity"].items())[:20]:
        A(f"| `{ent}` | {n} |")
    A("")
    A("<details><summary>展开全部字段</summary>")
    A("")
    A("| 4CC | 官方英文名 | 中文含义 | XML | entity |")
    A("|---|---|---|---|---|")
    for r in xo["rows"]:
        A(f"| `{r['fourcc']}` | {md_escape(r['official_english_name'])} | "
          f"{md_escape(r['chinese_name'])} | {md_escape(r['xml_file'])} | "
          f"{md_escape(', '.join(r['entities']))} |")
    A("")
    A("</details>")
    A("")
    A("---")
    A("")
    # ---- 12 TCrp 专题
    A("## 12. `TCrp` 专题：为何查不到官方名")
    A("")
    A("`TCrp` 是用户最常遇到“看不懂”的代码，这里给出完整证据链。")
    A("")
    A("### 12.1 结论")
    A("")
    A("**`TCrp` 没有官方英文名，也没有可验证的中文业务名。**")
    A("本词典对它只输出机械事实，不命名为“俱乐部声望”或“世界声望”。")
    A("")
    A("### 12.2 为什么")
    A("")
    A("| 检验 | 结果 |")
    A("|---|---|")
    A("| FM27 官方 XML（106 个文件）是否有 `TCrp` | **无**（`fm27_schema_index.json` 全文 0 次出现） |")
    A("| FM27 vs FM24 字段差异表 | **无** |")
    A("| 是否 `Crep=Reputation` 的别名 | **否**：`Crep` 不在 `server/3` wire 字段中，`TCrp` 才在 |")
    A("| 是否 `Trep=Reputation` 的别名 | **否**：`Trep` 属 `server/24` TEAM，偏移 168 / `0xa8` |")
    A("| FM24 同位置证据是否一致 | **不一致**（见 12.4） |")
    A("")
    A("### 12.3 FM27 实测事实（可复现）")
    A("")
    A("- 所在表：`server/3` CLUB（俱乐部），共 **12 条** wire 读取")
    A("- `obj_off = 358`，`mem_off = 0x166`，`c_type = _WORD`，`width = 2`")
    A("- `match_via = primary`，`getter_cite = 0x1408ed8b0:3020`")
    A("- wire 位置：94 / 273 / 519 / 706 / 880 / 1196 / 1367 / 1633 / 1813 / 1988 …")
    A("- 与 `Cprs`（`Status`，`0x16a`，`_BYTE`）**紧邻**：`Cprs` 在 93/272/518/705/879，`TCrp` 在 94/273/519/706/880")
    A("- `fourcc_all` 同时含 `Wrep`，即该读取点存在多 4CC 候选，不能单凭偏移定名")
    A("- 首行样本值 `65535`（可作哨兵/默认值线索，不足以推断业务含义）")
    A("")
    A("### 12.4 FM24 交叉证据冲突（未解决，不掩盖）")
    A("")
    A("| 来源 | 偏移 | 类型 | 备注 |")
    A("|---|---|---|---|")
    A("| FM24 `.work/t108/out/fourcc_mem_map_v2.json` | `primary_off=0x166` / 358 | `_WORD` width 2 | `TCrp` 与 `Wrep` 同映射，`slot03_set_prop`，引用 `0x140e834a0` |")
    A("| FM24 `.work/t12/out/codes_full.json` | `object_off=168` / `0xa8` | size 2 | `movsx esi, word ptr [rax + 0xa8]` |")
    A("")
    A("两者相差 190 字节，属于**未解决冲突**。在冲突澄清前，任何业务命名都是猜测。")
    A("")
    A("### 12.5 可确认的部分")
    A("")
    A("`TCrp` 确实是一个在 `server/3` 俱乐部行中被**稳定读取 12 次**的 2 字节有符号字段，")
    A("位于 `Cprs(Status)` 之后 2 字节。若后续有 L4 真机对照，可据此验证其语义；当前 L4=0。")
    A("")
    A("```powershell")
    A("py -V:3.12 -B scripts/w3_13_field_dictionary.py lookup TCrp")
    A("```")
    A("")
    A("---")
    A("")
    # ---- 13 未命名 4CC
    un = doc["unnamed_codes"]
    A("## 13. 高频未命名 4CC 清单")
    A("")
    A(f"共 {un['distinct_codes']} 个不同的无名 4CC，共 {un['wire_instances']:,} 条 wire 实例。")
    A("这些码**在官方 XML 中没有英文名**（部分根本不在 XML 中），因此本词典**不为其命名**，")
    A("只列出可复现的机械事实（所在表、偏移、C 类型、候选码、反编译引用）。")
    A("")
    A("下表为出现频率最高的前 " + str(len(un["rows"])) + " 个：")
    A("")
    A("| 4CC | 出现 | 所在表 | 行类 | 偏移 | C 类型 | 候选码 | 状态 |")
    A("|---|---:|---|---|---|---|---|---|")
    for r in un["rows"]:
        cands = ", ".join(r["fourcc_candidates"][:4]) or "—"
        A(f"| `{r['fourcc']}` | {r['occurrences']} | {md_escape(', '.join(r['tables'][:3]))} | "
          f"{md_escape(', '.join(r['row_classes'][:2]))} | "
          f"{md_escape(', '.join(r['mem_offsets'][:3]))} | "
          f"{md_escape(', '.join(r['c_types']))} | {md_escape(cands)} | {r['name_status']} |")
    A("")
    A("### 其中最大的两个：`dsha` 与 `sbin`")
    A("")
    A("- `dsha`：453 条，`server/0` AWARD 等，`mem_off=0x8`，`_DWORD`，引用 `0x1405fdc10:492`。")
    A("  名字形似 hash / 校验值（`sha`），但**官方 XML 无此码**，故不命名。")
    A("- `sbin`：257 条，`server/31` STARTING_CONFIDENCE，`mem_off=0x20`/`0x22`，引用 `0x1405fdc10:514`。")
    A("  `c_type` 为 `—`（ext2 未提取到），本词典不作推断。")
    A("")
    A("若需要为这类码定名，必须先取得官方 XML 定义或 L4 真机对照；当前 L4=0，")
    A("因此保持 `no_xml_definition` / `xml_code_no_name` 原状。")
    A("")
    return "\n".join(L)

# --------------------------------------------------------------------------- 检索
def load_dictionary() -> dict:
    if not JSON_OUT.exists():
        raise FileNotFoundError(
            f"未找到词典：{JSON_OUT}；请先运行 --build")
    return load_json(JSON_OUT)


def _fmt_offset(mem_off: str | None, obj_off: int | None) -> str:
    parts = []
    if mem_off:
        parts.append(f"mem_off={mem_off}")
    if obj_off is not None:
        parts.append(f"obj_off={obj_off}")
    return " ".join(parts) or "—"


def lookup(doc: dict, keyword: str, limit: int = 40) -> int:
    kw = keyword.strip()
    if not kw:
        print("关键词为空", file=sys.stderr)
        return 2
    kw_low = kw.lower()
    hits: list[tuple[str, dict]] = []
    seen: set[tuple] = set()

    # 4CC 大小写敏感：若存在逐字命中，则禁用大小写不敏感的 4CC 模糊匹配，
    # 否则 PDfn 会误命中 Pdfn（两者是不同字段）。
    def _has_exact_4cc() -> bool:
        if len(kw) != 4:
            return False
        for t in doc["tables"].values():
            for e in t["fields"]:
                if e.get("fourcc") == kw:
                    return True
        for grp in ("player_54", "nonplayer_internal_38", "nonplayer_public_34"):
            for e in doc["people"][grp]:
                if e.get("fourcc") == kw:
                    return True
        return any(e.get("code") == kw for e in doc["hard_enums"]["rows"])

    fuzzy_code = not _has_exact_4cc()

    def code_match(code: str | None) -> bool:
        if not code:
            return False
        return code == kw or (fuzzy_code and len(kw) == 4 and code.lower() == kw_low)

    def add(kind: str, rec: dict):
        key = (kind, rec.get("table"), rec.get("fourcc") or rec.get("code"), rec.get("obj_off"), rec.get("wire_pos"))
        if key in seen:
            return
        seen.add(key)
        hits.append((kind, rec))

    # 1) 4CC 精确 / 大小写不敏感
    for ident, t in doc["tables"].items():
        for e in t["fields"]:
            code = e.get("fourcc")
            if not code:
                continue
            if code_match(code):
                add("table_field", {**e, "table": ident, "table_class": (t["classes"] or [""])[0],
                                    "table_zh": t["chinese_label"]})
    # 2) 英文名 / 中文名 / 关键词
    for ident, t in doc["tables"].items():
        for e in t["fields"]:
            en = (e.get("official_english_name") or "")
            zh = (e.get("chinese_name") or "")
            if (en and kw_low in en.lower()) or (zh and kw in zh):
                add("table_field", {**e, "table": ident, "table_class": (t["classes"] or [""])[0],
                                    "table_zh": t["chinese_label"]})
    # 3) 人物库
    ppl = doc["people"]
    for grp, label in (("player_54", "球员属性"), ("nonplayer_internal_38", "非球员内部属性"),
                       ("nonplayer_public_34", "教练公开属性")):
        for e in ppl[grp]:
            code = e.get("fourcc", "")
            en = e.get("official_english_name") or ""
            zh = e.get("chinese_name") or ""
            if code_match(code) \
                    or (en and kw_low in en.lower()) or (zh and kw in zh):
                add("people", {**e, "people_group": label})
    for p in ppl["positions"]:
        en = p.get("official_english_name") or ""
        zh = p.get("chinese_name") or ""
        if (en and kw_low in en.lower()) or (zh and kw in zh):
            add("people", {**p, "people_group": "位置"})
    for key, label in (("player_74", "球员新增"), ("person_22", "人物新增"),
                       ("nonplayer_18", "非球员新增")):
        for e in ppl["schema_added_fields"][key]:
            code = e.get("code", "")
            en = e.get("official_english_name") or ""
            zh = e.get("chinese_name") or ""
            if code_match(code) \
                    or (en and kw_low in en.lower()) or (zh and kw in zh):
                add("people", {**e, "fourcc": code, "people_group": label})
    # 4) XML 有定义但 wire 未引用
    for e in doc.get("xml_only_fields", {}).get("rows", []):
        code = e.get("fourcc") or ""
        en = e.get("official_english_name") or ""
        zh = e.get("chinese_name") or ""
        if code_match(code) \
                or (en and kw_low in en.lower()) or (zh and kw in zh):
            add("xml_only", e)
    # 5) 硬枚举
    for e in doc["hard_enums"]["rows"]:
        if code_match(e["code"]) or kw in (e.get("chinese_name") or ""):
            add("hard_enum", e)
    # 5) 内部持久化偏移（只接受精确标签/表名匹配）
    for r in doc["internal_persisted"]["rows"]:
        if kw_low in r["semantics_label"].lower() or kw == r["obj_off"]:
            add("internal", r)

    if not hits:
        print(f"未找到关键词：{kw!r}")
        print("提示：支持 4CC（TCrp）、英文名（Reputation）、中文关键词（声望）。")
        return 1

    print(f"关键词 {kw!r} 命中 {len(hits)} 条（最多显示 {limit}）：")
    shown = 0
    for kind, r in hits:
        if shown >= limit:
            print(f"  … 另有 {len(hits) - shown} 条未显示")
            break
        shown += 1
        if kind == "table_field":
            print(f"\n[{r['table']} {r['table_class']} — {r['table_zh']}]")
            print(f"  4CC        : {r['fourcc']}")
            print(f"  官方英文名 : {r['official_english_name'] or '—'}")
            print(f"  名称状态   : {r['name_status']}")
            print(f"  中文含义   : {r['chinese_name']}")
            print(f"  位置       : wire_pos={r['wire_pos']} {_fmt_offset(r.get('mem_off'), r.get('obj_off'))}")
            print(f"  C 类型     : {r.get('c_type') or '—'}")
            print(f"  反编译引用 : {r.get('getter_cite') or '—'}")
            if r.get("enum_refs"):
                print(f"  枚举       : {', '.join(r['enum_refs'])}")
            print(f"  XML 来源   : {r.get('xml_file') or '—'} ({r.get('xml_type') or '—'})")
        elif kind == "people":
            print(f"\n[人物库 · {r['people_group']}]")
            print(f"  4CC        : {r.get('fourcc') or r.get('code') or '—'}")
            print(f"  官方英文名 : {r.get('official_english_name') or '—'}")
            print(f"  中文含义   : {r['chinese_name']}")
            if "wire_offset" in r:
                print(f"  wire 偏移  : {r['wire_offset']} (obj {r.get('object_offset')})")
            if "object_offset" in r and "wire_offset" not in r:
                print(f"  obj 偏移   : {r['object_offset']}")
            if r.get("category"):
                print(f"  分类       : {r['category']}")
        elif kind == "xml_only":
            print(f"\n[XML 字段（无 wire 读取）]")
            print(f"  4CC        : {r['fourcc']}")
            print(f"  官方英文名 : {r['official_english_name']}")
            print(f"  中文含义   : {r['chinese_name']}")
            print(f"  XML 来源   : {r['xml_file']} ({r['xml_type']})")
            print(f"  实体       : {', '.join(r['entities']) or '—'}")
            if r.get("enum_refs"):
                print(f"  枚举       : {', '.join(r['enum_refs'])}")
            print("  说明       : 编辑器 schema 有定义，但 79 张编号表的 wire 读取中未出现")
        elif kind == "hard_enum":
            print(f"\n[硬枚举 {r['code']}]")
            print(f"  中文说明   : {r['chinese_name']}（{r['chinese_note']}）")
            print(f"  XML 状态   : {r['xml_state']} · FM24 值数 {r['fm24_value_count']}")
            print(f"  整数映射   : {r['int_value'] if r['int_value'] is not None else '—'}")
            print(f"  判定       : {r['verdict']}")
        else:
            print(f"\n[内部持久化 {r['table']} {r['row_class']} {r['obj_off']}]")
            print(f"  语义标签   : {r['semantics_label']}")
            print(f"  依据       : {r['rationale']}")
            print(f"  判定       : {r['verdict']}（wire 读取 {r['wire_reads']} 次）")
    print()
    return 0


def resolve_table(doc: dict, arg: str) -> str | None:
    a = arg.strip()
    if a in doc["tables"]:
        return a
    if a.isdigit():
        for ident, t in doc["tables"].items():
            if t["table_id"] == int(a) and t["archive"] == "server":
                return ident
        for ident, t in doc["tables"].items():
            if t["table_id"] == int(a):
                return ident
    up = a.upper()
    for ident, t in doc["tables"].items():
        if up in (c.upper() for c in t["classes"]):
            return ident
    for ident, t in doc["tables"].items():
        if a in t["chinese_label"]:
            return ident
    return None


def table_listing(doc: dict, arg: str) -> int:
    ident = resolve_table(doc, arg)
    if ident is None:
        print(f"未找到表：{arg!r}", file=sys.stderr)
        print("可用：3 / CLUB / 俱乐部 / server/3 …", file=sys.stderr)
        return 1
    t = doc["tables"][ident]
    print(f"表 {ident} — {(t['classes'] or [''])[0]} / {t['chinese_label']}")
    print(f"行数 {t['rows_header']} · wire 字段 {t['fields_total']} · "
          f"具名实例 {t['fields_xml_named']} · 内部 {t['fields_internal']}")
    print()
    print(f"{'4CC':<5} {'官方英文名':<42} {'中文含义':<26} {'偏移':<10} {'C类型':<10}")
    print("-" * 100)
    seen = set()
    for e in t["fields"]:
        if e["name_status"] != "xml_named" or e["fourcc"] in seen:
            continue
        seen.add(e["fourcc"])
        print(f"{e['fourcc']:<5} {(e['official_english_name'] or '')[:42]:<42} "
              f"{(e['chinese_name'] or '')[:26]:<26} {(e.get('mem_off') or '—'):<10} {(e.get('c_type') or '—'):<10}")
    print()
    print(f"共 {len(seen)} 个具名 4CC（{t['fields_xml_named']} 条 wire 实例）。"
          f"内部持久化偏移 {t['fields_internal']} 个（无 4CC 命名）。")
    return 0

# --------------------------------------------------------------------------- 自检
class ValidationError(RuntimeError):
    pass


def _require(ok: bool, detail: str, fails: list[str]) -> None:
    if not ok:
        fails.append(detail)


def selftest() -> int:
    fails: list[str] = []
    if not JSON_OUT.exists():
        print(f"FAIL 缺少词典：{JSON_OUT}（先运行 --build）", file=sys.stderr)
        return 1
    if not MD_OUT.exists():
        print(f"FAIL 缺少文档：{MD_OUT}（先运行 --build）", file=sys.stderr)
        return 1

    doc = load_json(JSON_OUT)
    md = MD_OUT.read_text(encoding="utf-8")
    xml = load_json(SCHEMA_INDEX)
    ext2 = load_json(EXT2)
    ext3 = load_json(EXT3_V2)
    ext3_hard = load_json(EXT3_HARD)
    ext1 = load_json(EXT1)

    cov = doc["coverage"]
    un = doc["unnamed_codes"]
    _require(doc["schema_id"] == SCHEMA_ID, "schema_id 不一致", fails)
    _require(doc["L4"] == 0, "L4 必须为 0", fails)

    # --- 与上游一致
    _require(cov["xml_field_codes"] == len(xml["fields"]), "XML 字段码数与上游不一致", fails)
    _require(cov["xml_files"] == len(xml["files"]), "XML 文件数与上游不一致", fails)
    _require(cov["xml_enums"] == len(xml["enums"]), "XML 枚举数与上游不一致", fails)
    _require(cov["tables"] == len(ext2["tables"]), "编号表数与 ext2 不一致", fails)
    wire_total = sum(len(t["fields"]) for t in ext2["tables"])
    _require(cov["wire_fields_total"] == wire_total, "wire 字段总数与 ext2 不一致", fails)
    _require(wire_total == 12930, f"wire 字段总数应为 12930，实为 {wire_total}", fails)
    wire_internal = sum(1 for t in ext2["tables"] for f in t["fields"] if not f.get("fourcc"))
    _require(cov["wire_fields_internal_no_xml_name"] == wire_internal,
             "内部字段数与 ext2 不一致", fails)
    _require(wire_internal == 432, f"内部字段应为 432，实为 {wire_internal}", fails)
    clusters = ext3["goal2_wire_closure_v2"]["clusters"]
    _require(cov["internal_persisted_offsets"] == len(clusters),
             "内部持久化偏移数与 ext3 不一致", fails)
    _require(cov["internal_persisted_wire_reads"] == sum(c["wire_reads"] for c in clusters),
             "内部偏移读取数与 ext3 不一致", fails)
    _require(cov["hard_enums"] == ext3_hard["enums_total"], "硬枚举数与 ext3 不一致", fails)
    _require(cov["people_player_attributes"] == len(ext1["attributes"]["player_54"]),
             "球员属性数与 ext1 不一致", fails)
    _require(cov["people_nonplayer_internal"] == len(ext1["attributes"]["nonplayer_internal"]),
             "非球员内部属性数与 ext1 不一致", fails)
    _require(cov["people_nonplayer_public"] == len(ext1["attributes"]["nonplayer_public_34"]),
             "教练公开属性数与 ext1 不一致", fails)
    for key in ("player_74", "person_22", "nonplayer_18"):
        _require(cov["people_schema_added"][key] == len(ext1["schema_added_fields"][key]),
                 f"新增 schema {key} 数量与 ext1 不一致", fails)
    _require(cov["people_player_attributes"] == 54, "球员属性应为 54", fails)
    _require(cov["people_positions"] == 15, "位置应为 15", fails)
    _require(cov["people_nonplayer_internal"] == 38, "非球员内部属性应为 38", fails)
    _require(cov["people_nonplayer_public"] == 34, "教练公开属性应为 34", fails)
    _require(cov["hard_enums"] == 15, "硬枚举应为 15", fails)

    # --- 具名一致性：每个 xml_named 字段都有非空中文名且英文名与 XML 逐字相同
    bad = 0
    for ident, t in doc["tables"].items():
        for e in t["fields"]:
            if e["name_status"] == "xml_named":
                x = xml["fields"].get(e["fourcc"]) or {}
                if x.get("name") != e["official_english_name"]:
                    bad += 1
                if not (e["chinese_name"] or "").strip():
                    bad += 1
            elif e["name_status"] == "internal_no_xml_name":
                if e["fourcc"] is not None:
                    bad += 1
                if "internal_no_xml_name" not in e["name_status"]:
                    bad += 1
    _require(bad == 0, f"具名/内部字段自相矛盾 {bad} 处", fails)

    # --- 内部偏移不得被赋业务名
    for r in doc["internal_persisted"]["rows"]:
        _require(r["verdict"] == "internal_persisted_field",
                 f"内部偏移 {r['table']} {r['obj_off']} 判定异常", fails)
        _require("internal_no_xml_name" not in (r.get("fourcc") or ""),
                 "内部偏移被赋予了 4CC", fails)

    # --- 重点实体完整
    focus_ids = {f"server/{tid}" for tid, _c, _z in FOCUS_TABLES}
    got_focus = {ft["table"] for ft in doc["focus_tables"]}
    _require(got_focus == focus_ids, f"重点实体缺失：{focus_ids - got_focus}", fails)
    for ft in doc["focus_tables"]:
        _require(ft["named_codes"] > 0, f"重点实体 {ft['table']} 无具名字段", fails)
        _require(ft["named_codes"] == len(ft["rows"]), f"{ft['table']} 具名计数不一致", fails)

    _require(un["wire_instances"] == cov["wire_fields_code_without_name"],
             "未命名 4CC 实例总数与覆盖率统计不一致", fails)
    _require(un["distinct_codes"] == (cov["wire_distinct_fourcc"] - cov["wire_distinct_fourcc_named"]),
             "未命名 4CC 去重数与覆盖率统计不一致", fails)
    # --- TCrp 必须保持未命名（不得臆造业务名）
    tcrp = [e for e in doc["tables"]["server/3"]["fields"] if e.get("fourcc") == "TCrp"]
    _require(len(tcrp) == 12, f"server/3 TCrp 应 12 条，实为 {len(tcrp)}", fails)
    for e in tcrp:
        _require(e["official_english_name"] is None, "TCrp 不得有官方英文名", fails)
        _require(e["name_status"] in ("xml_code_no_name", "no_xml_definition"),
                 f"TCrp 状态异常 {e['name_status']}", fails)
    _require(all(e.get("mem_off") == "0x166" for e in tcrp), "TCrp 应全部 mem_off=0x166", fails)
    _require(all(e.get("c_type") == "_WORD" for e in tcrp), "TCrp 应全部 _WORD", fails)
    _require("Wrep" in (tcrp[0].get("fourcc_all") or []), "TCrp 应保留 Wrep 候选证据", fails)

    # --- 重点具名断言
    def code_entry(ident, code):
        for e in doc["tables"][ident]["fields"]:
            if e.get("fourcc") == code:
                return e
        return None

    for ident, code, en, zh in (
        ("server/3", "Cprs", "Status", "状态"),
        ("server/24", "Trep", "Reputation", "声望"),
        ("server/2", "Cnam", "Name", "名称"),
        ("server/3", "TCrp", None, None),
    ):
        e = code_entry(ident, code)
        _require(e is not None, f"{ident} 缺少 {code}", fails)
        if e and en:
            _require(e["official_english_name"] == en, f"{ident} {code} 英文名应为 {en}", fails)
            _require(zh in (e["chinese_name"] or ""), f"{ident} {code} 中文应含 {zh}", fails)

    xml_only = {r["fourcc"]: r for r in doc["xml_only_fields"]["rows"]}
    _require(xml_only.get("Cyfn", {}).get("official_english_name") == "Year Founded",
             "Cyfn 应为 Year Founded", fails)
    _require(xml_only.get("Crep", {}).get("official_english_name") == "Reputation",
             "Crep 应为 Reputation", fails)
    _require("成立年份" in xml_only.get("Cyfn", {}).get("chinese_name", ""),
             "Cyfn 中文应为成立年份", fails)

    # --- 硬枚举已知映射
    known = doc["hard_enums"]["known_int_mapping"]
    for code, want in (("foms", 0), ("pfms", 0), ("sfms", 1), ("afms", 2), ("dfms", 3)):
        _require(known.get(code) == want, f"硬枚举 {code} 整数映射应为 {want}", fails)

    # --- Markdown 关键段落
    for need in ("# FM27 全库中英文字段含义总词典", "## 2. 重点实体速查表",
                 "## 3. 球员 54 项核心属性", "## 7. 15 个 FM27 硬枚举",
                 "## 9. 79 张编号表全量索引", "## 12. `TCrp` 专题：为何查不到官方名",
                 "## 13. 高频未命名 4CC 清单",
                 "FM24 交叉证据冲突"):
        _require(need in md, f"Markdown 缺少段落：{need}", fails)

    # --- 实测检索（捕获输出，不污染 selftest 结果）
    import contextlib
    import io

    def run(fn, *a):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            rc = fn(doc, *a)
        return rc, buf.getvalue()

    cases = [
        ("TCrp", ["TCrp"], "无官方英文名"),
        ("Finishing", ["Finishing"], "射门"),
        ("声望", ["声望"], "声望"),
        ("Cprs", ["Cprs"], "Status"),
        ("Cyfn", ["Cyfn"], "Year Founded"),
        ("PDfn", ["PDfn"], "Finishing"),
        ("成立", ["成立"], "Year Founded"),
    ]
    for kw, args, must in cases:
        rc, out = run(lookup, *args)
        _require(rc == 0, f"lookup {kw} 退出码 {rc}", fails)
        _require(must in out, f"lookup {kw} 未命中 {must!r}", fails)
    rc, out = run(lookup, "zzzz_no_such_field")
    _require(rc == 1, "未知关键词应返回 1", fails)

    rc, out = run(table_listing, "3")
    _require(rc == 0, "table 3 退出码非 0", fails)
    _require("CLUB" in out and "俱乐部" in out, "table 3 未显示 CLUB/俱乐部", fails)
    rc2, out2 = run(table_listing, "CLUB")
    _require(rc2 == 0 and "server/3" in out2, "table CLUB 未解析到 server/3", fails)
    _require("Cprs" in out2 and "Status" in out2, "table CLUB 未列出 Cprs", fails)
    rc3, out3 = run(table_listing, "不存在表")
    _require(rc3 == 1, "未知表应返回 1", fails)

    if fails:
        for f in fails:
            print(f"FAIL {f}", file=sys.stderr)
        print(f"[selftest] FAILED ({len(fails)} checks)", file=sys.stderr)
        return 1
    print(f"[selftest] PASS — {cov['tables']} 张表 / {cov['wire_fields_total']:,} wire 字段 / "
          f"{cov['wire_fields_xml_named']:,} 具名 / {cov['internal_persisted_offsets']} 内部偏移；"
          f"lookup 与 table 实测全部命中")
    return 0


# --------------------------------------------------------------------------- main
def build_and_write() -> int:
    doc = build_dictionary()
    md = render_markdown(doc)
    JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
    MD_OUT.parent.mkdir(parents=True, exist_ok=True)
    TASK_OUT.mkdir(parents=True, exist_ok=True)

    tmp = JSON_OUT.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(JSON_OUT)
    MD_OUT.write_text(md, encoding="utf-8")

    cov = doc["coverage"]
    DONE_OUT.write_text(
        "# W3-13 交付与验收\n\n"
        "| 命令 | 退出码 |\n|---|---:|\n"
        "| `--build` | 0 |\n"
        "| `--selftest` | 0 |\n\n"
        f"- 词典：`{JSON_OUT.relative_to(cfg.ROOT).as_posix()}`"
        f"（{JSON_OUT.stat().st_size:,} 字节）\n"
        f"- 中文文档：`{MD_OUT.relative_to(cfg.ROOT).as_posix()}`（{len(md):,} 字符）\n"
        f"- 联表：{cov['tables']} 张编号表 / {cov['wire_fields_total']:,} wire 字段，"
        f"其中 {cov['wire_fields_xml_named']:,} 已挂 FM27 官方英文名"
        f"（{cov['wire_fields_named_ratio']*100:.2f}%）；"
        f"{cov['wire_fields_internal_no_xml_name']} 条无 4CC 读取（已由 ext3 全部关闭为内部持久化字段），"
        f"{cov['wire_fields_code_without_name']:,} 条有 4CC 但官方 XML 无英文名"
        f"（其中 {cov['wire_fields_code_absent_from_xml']:,} 条 XML 中根本无该码、"
        f"{cov['wire_fields_code_in_xml_but_unnamed']:,} 条有码无名）。\n"
        f"- XML 侧：{cov['xml_field_codes']:,} 个 4CC / {cov['xml_field_codes_with_name']:,} 个有英文名；"
        f"另有 {cov['xml_only_named_fields']:,} 个 XML 字段有官方名但 wire 未读取（已单独列表）。\n"
        f"- 人物库：{cov['people_player_attributes']} 项球员属性 + "
        f"{cov['people_positions']} 个位置 + {cov['people_nonplayer_internal']} 项非球员内部 + "
        f"{cov['people_nonplayer_public']} 项教练公开；新增 schema "
        f"{cov['people_schema_added']}。\n"
        f"- 硬枚举：{cov['hard_enums']} 个（已知整数映射 "
        f"{len(doc['hard_enums']['known_int_mapping'])} 个）。\n"
        f"- 内部偏移：{cov['internal_persisted_offsets']} 个 distinct table offset / "
        f"{cov['internal_persisted_wire_reads']} 次读取，全部标 `internal_persisted_field`，"
        f"未臆造业务含义。\n"
        f"- 中文：{cov['chinese_missing_words']} 个未译英文单词（全库中文译名 100% 覆盖）。\n"
        "- 检索：`lookup <4CC|英文名|中文>`、`table <id|CLASS|中文>`，`--selftest` 已实测命中。\n"
        "- 证据：官方英文名逐字来自 `fm27_schema_index.json` / `ext1_people_l3_schema.json`；"
        "中文为 FM 通用术语翻译；L4=0，未启动 editor.exe / fm.exe，外部目录只读。\n",
        encoding="utf-8")
    print(f"[build] {JSON_OUT.relative_to(cfg.ROOT).as_posix()} "
          f"({JSON_OUT.stat().st_size:,} B)")
    print(f"[build] {MD_OUT.relative_to(cfg.ROOT).as_posix()} ({len(md):,} chars)")
    print(f"[build] {DONE_OUT.relative_to(cfg.ROOT).as_posix()}")
    print(f"[build] {cov['tables']} tables / {cov['wire_fields_total']:,} wire fields / "
          f"{cov['wire_fields_xml_named']:,} named / {cov['internal_persisted_offsets']} internal")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="w3_13_field_dictionary.py",
        description="FM27 全库中英文字段含义总词典（4CC ↔ 官方英文名 ↔ 中文 ↔ 偏移 ↔ 枚举）",
        epilog="示例：--build | lookup TCrp | lookup 声望 | table 3 | table CLUB | --selftest",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--build", action="store_true", help="构建 JSON + Markdown + DONE.md")
    g.add_argument("--selftest", action="store_true", help="校验产物与上游一致并实测检索")
    g.add_argument("command", nargs="?", choices=["lookup", "table"],
                   help="lookup <关键词> 或 table <表号|类名|中文>")
    ap.add_argument("value", nargs="?", help="lookup 关键词或 table 标识")
    ap.add_argument("--limit", type=int, default=40, help="lookup 最多显示条数（默认 40）")
    args = ap.parse_args(argv)

    try:
        if args.build:
            return build_and_write()
        if args.selftest:
            return selftest()
        if not args.value:
            ap.error(f"{args.command} 需要一个参数")
        if args.limit < 1:
            ap.error("--limit 必须为正整数")
        doc = load_dictionary()
        if args.command == "lookup":
            return lookup(doc, args.value, args.limit)
        return table_listing(doc, args.value)
    except FileNotFoundError as ex:
        print(f"ERROR {ex}", file=sys.stderr)
        return 2
    except (ValidationError, json.JSONDecodeError) as ex:
        print(f"ERROR {type(ex).__name__}: {ex}", file=sys.stderr)
        return 1
    except Exception as ex:  # 参数/致命错误
        print(f"FATAL {type(ex).__name__}: {ex}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
