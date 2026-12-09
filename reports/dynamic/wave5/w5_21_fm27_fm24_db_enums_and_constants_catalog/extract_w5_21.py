"""Read business strings and narrowly scoped numeric mappings from W5-21 images."""

from collections import defaultdict
import re
import struct

from capstone.x86_const import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

L3 = '[L3-静态反汇编确认]'
L4 = '[L4-真机动态实锤]'
RULES = {
    'contract_clause_kind': ('合同条款', r'condition_kind|effect_kind|appearance fee|goal bonus|clean sheet bonus|unused substitute fee|promotion wage rise|relegation wage drop|yearly wage rise|match highest earner|contract extension|sell[- ]on clause|buy[- ]back clause'),
    'injury_type': ('伤病类型', r'injury_uid|injury_severity_id|concussion|food poisoning|flu|common cold|hernia|illness|(?:broken|fractured|sprained|pulled|torn|bruised|damaged) (?:[a-z]+ ){0,3}(?:ankle|ligament|tendon|hamstring|muscle|foot|arm|leg|wrist|rib|toe|knee|calf|groin)'),
    'injury_body_part': ('伤病部位', r'injury_location_id'),
    'weather': ('天气', r'weather|sunny|(?:partly |mostly )?cloudy|overcast|showers|(?:light |heavy )?(?:rain|snow)|rainy|drizzle|sleet|fog(?:gy)?|misty|windy|storm|thunderstorms?'),
    'pitch_condition': ('草皮状况', r'pitch condition'),
    'personality': ('性格标签', r'personality|\[%personality#1(?:-female)?\]|model citizen|model professional|fairly (?:professional|determined|ambitious|loyal|sporting)|light[- ]hearted|spirited|resolute|driven|perfectionist|iron willed|born leader|temperamental|unambitious|unsporting|mercenary|low determination|low self[- ]belief|balanced personality'),
    'media_handling': ('媒体处理风格', r'media[- ]friendly|media[- ]shy|level[- ]headed|evasive|unflappable|volatile|confrontational|outspoken|short[- ]tempered|reserved|media[ _]handling(?: style)?|scale_by_interviewee_media_handling'),
    'transfer_status': ('转会状态', r'transfer listed|transfer list status|not for sale|listed for transfer|available for transfer|requested transfer|transfer request|set for release|unattached|free agent|transfer_status'),
    'loan_type': ('租借类型', r'loan listed|loan back|loan with (?:option|obligation) to buy|short[- ]term loan|long[- ]term loan|emergency loan|season[- ]long loan|youth loan|domestic loan|international loan|(?:mandatory |optional )?future fee|loan_effects'),
    'release_clause_type': ('解约金类型', r'(?:[a-z]+ ){0,4}(?:minimum fee release clause|min fee release clause|release fee clause|release clause)|release_fee_rules'),
    'competition_flag': ('赛事标志', r'[a-z0-9_]*(?:competition_flags|league_flags|work_permit_appeal_flags|stage_flags|fixture_rules_flags)[a-z0-9_]*|(?:[a-z0-9]+_){1,8}(?:stoppages|subs|playoffs|play_offs|et_sub)|subs_rules|uses_bosman_rules|uses_chinese_first_contract_priority_rule|extended_injury_time'),
    'registration_rule': ('报名规则', r'(?:[a-z]+ ){0,4}squad registration(?: [a-z ]+)?|(?:[a-z0-9]+_){0,6}(?:registration|home_grown|homegrown|non_eu|foreign_players|work_permit)(?:_[a-z0-9]+){0,6}|injury_lists?_players_dont_count'),
    'position': ('球员位置', r'\[%position#1(?:-short)?\]|goalkeeper|sweeper|centre[- ]back|central defender|left back|right back|defensive midfielder|central midfielder|attacking midfielder|left winger|right winger|centre[- ]forward|striker'),
    'award_type': ('奖项类型', r'(?:(?:women.s |men.s |young |world |european |best |top )?(?:player|manager|coach|goal|team|goalkeeper) of the (?:match|week|month|season|year)|golden boot|golden glove|golden ball|ballon d.or|top goalscorer|footballer of the year)'),
    'transfer_offer_display_flag': ('报价显示标志', r'agent fee|min fee release clause'),
}
PATTERNS = {key: re.compile(pattern, re.I) for key, (_, pattern) in RULES.items()}
ASSETS = {
    'injury_body_part': re.compile(r'icons/custom/injury silhouette/([a-z][a-z0-9 -]{1,40})$', re.I),
    'pitch_condition': re.compile(r'icons/custom/pitch condition/([a-z][a-z0-9 -]{1,40})$', re.I),
    'weather': re.compile(r'(?:icons/(?:custom/)?weather|dynamic_images/weather)/([a-z][a-z0-9 -]{1,40})$', re.I),
}
STRINGS = (
    (re.compile(rb'(?<![\x20-\x7e])[\x20-\x7e]{3,200}\x00'), 'ascii', 1),
    (re.compile(rb'(?:[\x20-\x7e]\x00){3,200}\x00\x00'), 'utf-16le', 2),
)


def normalize(label):
    return re.sub(r'[-_\s]+', ' ', label.casefold()).strip()


def inventory(image):
    rows = {key: [] for key in RULES}
    for section in image.business_data:
        base, data, end = image.area(section)
        for pattern, encoding, terminator in STRINGS:
            for hit in pattern.finditer(data, 0, end):
                literal = hit.group()[:-terminator].decode(encoding)
                matches = [(key, literal, 'literal') for key, rule in PATTERNS.items() if rule.fullmatch(literal)]
                for key, asset in ASSETS.items():
                    match = asset.search(literal)
                    if match:
                        matches.append((key, match.group(1), 'asset_suffix'))
                for key, label, role in matches:
                    rows[key].append({'label': label, 'literal': literal, 'encoding': encoding, 'representation': role,
                                      **image.evidence(base + hit.start(), len(hit.group()))})
    return rows
