#!/usr/bin/env python3
"""Rebuild the user's FM24 '世界0.3.8.xml' cleanly on FM27 native XML envelope.

Outputs:
  1. 世界_FM27_Step1_纯资产.xml       (32 esports clubs + 545 created people + 9 created comps + comp renames; NO rules, NO FM24 legacy club edits)
  2. 世界_FM27_Step2_完整赛制.xml     (Step 1 + 14 advanced rules <list id="files"> with PLgn="male" + clean FM27 China-in-Europe edits)
"""
from __future__ import annotations

import copy
import json
import random
import sqlite3
import struct
from pathlib import Path
from lxml import etree as ET

SRC_FM24 = Path(r'<user documents>/Sports Interactive/Football Manager 2024\editor data\世界0.3.8.xml')
REF_FM27 = Path(r'<user documents>/Sports Interactive/Football Manager 27\editor data\中国5级联赛入欧稳定版27v3.xml')
WH_FM27 = Path(r'<source repo>\scratch\w2_03_warehouse\out\fm27_warehouse.sqlite')
OUT_DIR = Path(r'<source repo>\scratch\w4_05_world_rebuild\out')
FM27_ED = Path(r'<user documents>/Sports Interactive/Football Manager 27\editor data')

# Safe blank FM27 UID range (>= 2003000000 is 100% unused across all FM27 tables)
COMP_REMAP_DBID = {
    2000340058: 2003000001,  # China Champions Super Cup
    2000341001: 2003000002,  # LCK
    2000341002: 2003000003,  # OCT
    2000341010: 2003000004,  # LEC 联赛
    2000341012: 2003000005,  # LPL 联赛
    2000341014: 2003000006,  # LCK 联赛
    2000341016: 2003000007,  # OCT 联赛
    2000341018: 2003000008,  # 中乙先锋赛
    2000341019: 2003000009,  # 中乙季中赛
}

# Existing FM27 competitions renamed by user for the custom pyramid
RENAMED_EXISTING_COMPS = {
    1002872,   # LEC
    1002873,   # LPL
    5628191,   # China U23 Mixed Cup
    23359921,  # 国际邀请
}

# Existing FM27 Chinese competitions whose continent (ccti) is moved to Europe (3)
CHINA_EUROPE_COMPS = {
    130931, 131126, 130932, 135941, 1001961, 1002872, 1002873,
    5628191, 2000066026, 23043714, 23356307, 23356308, 23359921,
    2000340047, 2000340048, 2000340052, 2000340053,
}

# FM27 vanilla CL2 North (1002872, 9 clubs) & CL2 South (1002873, 10 clubs)
# Cleared from Cdvi/Cndi so LEC (1002872) and LPL (1002873) have exact 8 esports clubs each.
FM27_VANILLA_CL2_CLUBS = [
    # CL2 North (1002872) - 9 clubs
    23009360, 23359269, 34054269, 2000183924, 2000208910,
    2000260968, 2000439193, 2000439195, 2000461700,
    # CL2 South (1002873) - 10 clubs
    1035522, 23385913, 2000269035, 2000337867, 2000337886,
    2000383177, 2000439190, 2000439191, 2000439192, 2000529336,
]

# Nation 4CCs that moved from Nation(10) to National Team Container(9) in FM27
NTC_4CCS = {'Ne10', 'Neu6', 'Neu7', 'Nfap', 'Nntp'}


def u32_to_4cc(v: str | int) -> str:
    return struct.pack('>I', int(v)).decode('latin1')


def make_u64(dbid: int) -> int:
    return (dbid << 32) | dbid


def strip_legacy_record_id(elem: ET._Element) -> None:
    """Remove redundant FM24 <unsigned id="id" value="1853322860"/> wrapper tags."""
    for u in list(elem.xpath('.//unsigned[@id="id" and @value="1853322860"]')):
        par = u.getparent()
        if par is not None:
            par.remove(u)


def remap_comp_refs_in_subtree(elem: ET._Element, old_u64_to_new: dict[int, int]) -> int:
    """Consistently remap both 64-bit u64 and 32-bit DBID references for remapped created comps."""
    hits = 0
    for node in elem.iter():
        val = node.get('value')
        if not val or not val.isdigit():
            continue
        iv = int(val)
        if iv in old_u64_to_new:
            node.set('value', str(old_u64_to_new[iv]))
            hits += 1
        elif iv in COMP_REMAP_DBID:
            nid = COMP_REMAP_DBID[iv]
            node.set('value', str(nid))
            hits += 1
        else:
            hi = (iv >> 32) & 0xFFFFFFFF
            lo = iv & 0xFFFFFFFF
            if hi != 0 and hi in COMP_REMAP_DBID:
                node.set('value', str(make_u64(COMP_REMAP_DBID[hi])))
                hits += 1
            elif hi != 0 and lo in COMP_REMAP_DBID:
                node.set('value', str(make_u64(COMP_REMAP_DBID[lo])))
                hits += 1
    return hits


def build_fm27_envelope(description: str, with_rules: bool, r24: ET._Element,
                        old_u64_to_new: dict[int, int]) -> ET._Element:
    root = ET.Element('record')
    ET.SubElement(root, 'list', id='verf')
    ET.SubElement(root, 'integer', id='XSvC', value='1')
    ET.SubElement(root, 'string', id='EdBr', value='fm27-rel-04-update1')
    ET.SubElement(root, 'date', id='EdDt', day='29', month='11', year='2026', time='0')
    ET.SubElement(root, 'integer', id='version', value='3754')
    ET.SubElement(root, 'integer', id='rule_group_version', value='1684')
    ET.SubElement(root, 'boolean', id='beta', value='false')
    ET.SubElement(root, 'string', id='orvs', value='2700')
    ET.SubElement(root, 'string', id='svvs', value='2700')

    if with_rules:
        files_el = copy.deepcopy(r24.find('list[@id="files"]'))
        # 1. Add mandatory FM27 <string id="PLgn" value="male"/> to nation rule & nation required_teams
        for f in files_el:
            ft = f.find('string[@id="file_type"]')
            if ft is not None and ft.get('value') == 'nation':
                if f.find('string[@id="PLgn"]') is None:
                    nat_el = f.find('integer[@id="nation"]')
                    idx = list(f).index(nat_el) + 1 if nat_el is not None else 1
                    plgn = ET.Element('string', id='PLgn', value='male')
                    f.insert(idx, plgn)
                for req in f.xpath('./list[@id="required_teams"]/record'):
                    if req.find('integer[@id="nation"]') is not None and req.find('string[@id="PLgn"]') is None:
                        nat_el = req.find('integer[@id="nation"]')
                        req.insert(list(req).index(nat_el) + 1, ET.Element('string', id='PLgn', value='male'))
        # 2. Remap all 9 created comp references cleanly
        remap_comp_refs_in_subtree(files_el, old_u64_to_new)
        # 3. Clean legacy 1853322860 inside rules? Keep competition/team record ids inside files as FM27 uses them too; only strip in db_changes.
        root.append(files_el)
    else:
        ET.SubElement(root, 'list', id='files')

    ET.SubElement(root, 'string', id='description', value=description)
    ET.SubElement(root, 'string', id='author', value='')
    ET.SubElement(root, 'integer', id='EDvb', value='1')
    ET.SubElement(root, 'string', id='EDfb', value='')

    if with_rules:
        rg = copy.deepcopy(r24.find('record[@id="rule_group"]'))
        # Remove FM24-only <unsigned id="id" value="1919706994"/> inside rule_group
        old_id = rg.find('unsigned[@id="id"]')
        if old_id is not None:
            rg.remove(old_id)
        # Shift basic start_date/end_date to 2026 (FM27 base season)
        for tag_id in ('start_date', 'end_date'):
            d = rg.find(f'date[@id="{tag_id}"]')
            if d is not None and d.get('year') == '2023':
                d.set('year', '2026')
        remap_comp_refs_in_subtree(rg, old_u64_to_new)
        root.append(rg)
    else:
        ET.SubElement(root, 'null', id='rule_group')

    ET.SubElement(root, 'null', id='continent_rule_group')
    ET.SubElement(root, 'null', id='international_rule_group')
    ET.SubElement(root, 'null', id='versus_rules')
    ET.SubElement(root, 'string', id='UNTX', value='')
    return root


def main() -> int:
    rng = random.Random(20261129)
    r24 = ET.parse(str(SRC_FM24)).getroot()
    dbc24 = r24.find('list[@id="db_changes"]')

    # Load FM27 warehouse sets for strict FK verification
    wh = sqlite3.connect(f'file:{WH_FM27}?mode=ro', uri=True)
    fm27_clubs = set(r[0] for r in wh.execute('SELECT dbid FROM clubs'))
    fm27_comps = set(r[0] for r in wh.execute('SELECT dbid FROM comps'))
    fm27_all_uids = set()
    for tbl in ('awards', 'basic_people', 'cities', 'clubs', 'comps', 'nations', 'national_team_containers', 'stadiums'):
        for u, d in wh.execute(f'SELECT uid, dbid FROM "{tbl}"'):
            fm27_all_uids.add(u)
            fm27_all_uids.add(d)

    # Confirm all remapped comp IDs are 100% collision-free in FM27
    for nid in COMP_REMAP_DBID.values():
        assert nid not in fm27_all_uids, f'Remap ID {nid} collides with FM27!'

    # Collect all ADDR-created entities (545 people, 32 clubs, 9 comps)
    created_u64: dict[tuple[int, int], int] = {}
    old_comp_u64_to_new: dict[int, int] = {}
    for rec in dbc24:
        if u32_to_4cc(rec.find('unsigned[@id="property"]').get('value')) == 'ADDR':
            nv = rec.find('record[@id="new_value"]')
            ct = int(nv.find('integer[@id="database_table_type"]').get('value'))
            du = int(nv.find('large[@id="db_unique_id"]').get('value'))
            dbid = du & 0xFFFFFFFF
            created_u64[(ct, du)] = dbid
            if ct == 25 and dbid in COMP_REMAP_DBID:
                old_comp_u64_to_new[du] = make_u64(COMP_REMAP_DBID[dbid])

    # Verify created people & clubs don't collide with FM27 global UIDs
    for (ct, _), dbid in created_u64.items():
        if ct in (1, 3):
            assert dbid not in fm27_all_uids, f'Created tt={ct} dbid={dbid} collides with FM27!'

    def normalize_record(rec: ET._Element, *, force_tt: int | None = None) -> ET._Element:
        c = copy.deepcopy(rec)
        if force_tt is not None:
            c.find('integer[@id="database_table_type"]').set('value', str(force_tt))
        v = c.find('integer[@id="version"]')
        if v is not None:
            v.set('value', '3754')
        strip_legacy_record_id(c)
        # Fix FM27 strict XML type checks:
        # 1. ADDR <unsigned id="dcty"> -> <integer id="dcty"> (required by FM27 XML importer!)
        for dc in c.xpath('.//unsigned[@id="dcty"]'):
            dc.tag = 'integer'
        # 2. Club Crmb (remaining wage budget) uses <real> in FM27, not <integer>
        pr = c.find('unsigned[@id="property"]')
        if pr is not None and u32_to_4cc(pr.get('value')) == 'Crmb':
            nv = c.find('integer[@id="new_value"]')
            if nv is not None:
                nv.tag = 'real'
                nv.set('value', f'{float(nv.get("value")):.6f}')
        remap_comp_refs_in_subtree(c, old_comp_u64_to_new)
        # Ensure DBCI exists (FM27 Editor writes unique integer DBCI)
        if c.find('integer[@id="DBCI"]') is None:
            ET.SubElement(c, 'integer', id='DBCI', value=str(rng.randint(100000, 99999999)))
        return c

    # Build clean db_changes for Step 1 (assets only) and Step 2 (assets + China-in-Europe)
    step1_rows: list[ET._Element] = []
    skipped_stats = {'cdbt_list': 0, 'dangling_pcti': 0, 'legacy_other': 0}

    for rec in dbc24:
        tt = int(rec.find('integer[@id="database_table_type"]').get('value'))
        du = int(rec.find('large[@id="db_unique_id"]').get('value'))
        dbid = du & 0xFFFFFFFF
        code = u32_to_4cc(rec.find('unsigned[@id="property"]').get('value'))

        # 1. Keep all ADDR creations (32 clubs, 545 people, 9 comps)
        if code == 'ADDR':
            step1_rows.append(normalize_record(rec))
            continue

        # 2. Keep all property edits on our created entities (except raw <list id="new_value"> Cdbt & 1 dangling Pcti->2000339433)
        if (tt, du) in created_u64:
            if code == 'Cdbt' and rec.find('list[@id="new_value"]') is not None:
                skipped_stats['cdbt_list'] += 1
                continue
            if code == 'Pcti':
                nv = rec.find('record[@id="new_value"]')
                d_el = nv.find('integer[@id="DBID"]') if nv is not None else None
                if d_el is not None and int(d_el.get('value')) == 2000339433:
                    skipped_stats['dangling_pcti'] += 1
                    continue
            step1_rows.append(normalize_record(rec))
            continue

        # 3. Keep renames/short names of the 4 existing FM27 competitions used in our pyramid (LEC, LPL, U23, 国际邀请)
        if tt == 25 and dbid in RENAMED_EXISTING_COMPS and code in ('cnam', 'csnm', 'c3ln', 'crep', 'cext'):
            step1_rows.append(normalize_record(rec))
            continue

        skipped_stats['legacy_other'] += 1

    # Clear FM27 vanilla CL2 North (9) & South (10) clubs from Cdvi/Cndi so LEC/LPL hold exact 8 esports clubs each
    for cl2_dbid in FM27_VANILLA_CL2_CLUBS:
        for prop_code in (b'Cdvi', b'Cndi'):
            clr = ET.Element('record')
            ET.SubElement(clr, 'integer', id='database_table_type', value='3')
            ET.SubElement(clr, 'large', id='db_unique_id', value=str(make_u64(cl2_dbid)))
            ET.SubElement(clr, 'unsigned', id='property', value=str(struct.unpack('>I', prop_code)[0]))
            ET.SubElement(clr, 'null', id='new_value')
            ET.SubElement(clr, 'integer', id='version', value='3754')
            ET.SubElement(clr, 'integer', id='db_random_id', value=str(rng.randint(100000000, 999999999)))
            ET.SubElement(clr, 'integer', id='DBCI', value=str(rng.randint(100000, 99999999)))
            step1_rows.append(clr)

    # Step 2 adds clean FM27 China-in-Europe edits (using exact FM27 27v3 pattern!)
    step2_extra_rows: list[ET._Element] = []
    for rec in dbc24:
        tt = int(rec.find('integer[@id="database_table_type"]').get('value'))
        dbid = int(rec.find('large[@id="db_unique_id"]').get('value')) & 0xFFFFFFFF
        code = u32_to_4cc(rec.find('unsigned[@id="property"]').get('value'))
        # China (110) continent/region/European coefficients
        if tt == 10 and dbid == 110 and code in ('Necf', 'Nrgi', 'Nfap', 'Neu6', 'Neu7', 'Ne10'):
            target_tt = 9 if code in NTC_4CCS else 10
            step2_extra_rows.append(normalize_record(rec, force_tt=target_tt))
        # Existing FM27 Chinese competitions ccti -> Europe (3)
        elif tt == 25 and dbid in CHINA_EUROPE_COMPS and code == 'ccti':
            step2_extra_rows.append(normalize_record(rec))

    # Also add Ncti = 3 (Europe) for Nation 110 (China) AND swap Russia (791) -> Asia (2)
    # so Asia stays at 46 nations (AFC U20 Qualifiers!) and Europe stays at 55 nations!
    for nat_id, cont_id in ((110, 3), (791, 2)):
        ncti_rec = ET.Element('record')
        ET.SubElement(ncti_rec, 'integer', id='database_table_type', value='10')
        ET.SubElement(ncti_rec, 'large', id='db_unique_id', value=str(make_u64(nat_id)))
        ET.SubElement(ncti_rec, 'unsigned', id='property', value=str(struct.unpack('>I', b'Ncti')[0]))
        nv = ET.SubElement(ncti_rec, 'record', id='new_value')
        ET.SubElement(nv, 'large', id='contents', value=str(make_u64(cont_id)))
        ET.SubElement(nv, 'integer', id='DBID', value=str(cont_id))
        ET.SubElement(ncti_rec, 'integer', id='version', value='3754')
        ET.SubElement(ncti_rec, 'integer', id='db_random_id', value=str(rng.randint(100000000, 999999999)))
        ET.SubElement(ncti_rec, 'boolean', id='is_client_field', value='true')
        ET.SubElement(ncti_rec, 'integer', id='DBCI', value=str(rng.randint(100000, 99999999)))
        step2_extra_rows.append(ncti_rec)

    # Import FM27 China-in-Europe continental stability pack from REF_FM27:
    # 1. Move Russian competitions' continent (ccti) to Asia (2)
    # 2. Disable AFC U20 Qualifiers (5626828 cext=true + DELE=true) which breaks when China leaves Asia
    # 3. Swap China/Russia in 9 continental/international competitions' registered teams (crgt)
    # 4. EU agreement (tt=56 Anti)
    CONTINENTAL_CRGT_COMPS = {
        102414, 102412, 100102, 5627758, 23177174,
        94, 127286, 2000347776, 90,
    }
    if REF_FM27.is_file():
        r27_ref = ET.parse(str(REF_FM27)).getroot()
        seen_ru_comp = set()
        for rec in r27_ref.find('list[@id="db_changes"]'):
            tt_r = int(rec.find('integer[@id="database_table_type"]').get('value'))
            code_r = u32_to_4cc(rec.find('unsigned[@id="property"]').get('value'))
            cid = int(rec.find('large[@id="db_unique_id"]').get('value')) & 0xFFFFFFFF
            if tt_r == 25 and code_r == 'ccti':
                nv_el = rec.find('record[@id="new_value"]')
                d_el = nv_el.find('integer[@id="DBID"]') if nv_el is not None else None
                if d_el is not None and d_el.get('value') == '2':
                    if cid not in seen_ru_comp:
                        seen_ru_comp.add(cid)
                        step2_extra_rows.append(normalize_record(rec))
            elif tt_r == 25 and cid == 5626828 and code_r in ('cext', 'DELE'):
                step2_extra_rows.append(normalize_record(rec))
            elif tt_r == 25 and cid in CONTINENTAL_CRGT_COMPS and code_r == 'crgt':
                step2_extra_rows.append(normalize_record(rec))
            elif tt_r == 56 and code_r == 'Anti':
                step2_extra_rows.append(normalize_record(rec))

    # Also move our 9 newly created Chinese competitions' ccti to Europe (3)
    for new_cid in COMP_REMAP_DBID.values():
        cr = ET.Element('record')
        ET.SubElement(cr, 'integer', id='database_table_type', value='25')
        ET.SubElement(cr, 'large', id='db_unique_id', value=str(make_u64(new_cid)))
        ET.SubElement(cr, 'unsigned', id='property', value=str(struct.unpack('>I', b'ccti')[0]))
        nv = ET.SubElement(cr, 'record', id='new_value')
        ET.SubElement(nv, 'large', id='contents', value=str(make_u64(3)))
        ET.SubElement(nv, 'integer', id='DBID', value='3')
        ET.SubElement(cr, 'integer', id='version', value='3754')
        ET.SubElement(cr, 'integer', id='db_random_id', value=str(rng.randint(100000000, 999999999)))
        ET.SubElement(cr, 'integer', id='DBCI', value=str(rng.randint(100000, 99999999)))
        step2_extra_rows.append(cr)

    # Assemble both XMLs
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    outputs = [
        ('世界_FM27_Step1_纯资产.xml', '世界 FM27 Step1: 32 esports clubs + 545 staff/players + 9 clean comps (no rules)', False, step1_rows),
        ('世界_FM27_Step2_完整赛制.xml', '世界 FM27 Step2: Step1 assets + 14 advanced rules (PLgn=male) + China-in-Europe', True, step1_rows + step2_extra_rows),
    ]

    summary = {'skipped': skipped_stats, 'comp_remap': COMP_REMAP_DBID, 'outputs': []}
    for fname, desc, with_rules, rows in outputs:
        doc = build_fm27_envelope(desc, with_rules, r24, old_comp_u64_to_new)
        dbc_out = ET.SubElement(doc, 'list', id='db_changes')
        for r in rows:
            dbc_out.append(copy.deepcopy(r))
        ET.indent(doc, space='\t')
        raw = ET.tostring(doc, encoding='utf-8', xml_declaration=False)
        # Strict re-parse check
        parsed = ET.fromstring(raw)
        assert len(parsed.find('list[@id="db_changes"]')) == len(rows)
        out_path = OUT_DIR / fname
        out_path.write_bytes(raw)
        ed_path = FM27_ED / fname
        ed_path.write_bytes(raw)
        summary['outputs'].append({
            'file': fname,
            'bytes': len(raw),
            'db_changes': len(rows),
            'rules_files': len(parsed.find('list[@id="files"]')),
            'scratch_path': str(out_path),
            'editor_data_path': str(ed_path),
        })

    # Clean up the earlier crashing test1 file from FM27 editor data so user doesn't pick it by mistake
    old_test1 = FM27_ED / '世界0.3.8_fm27_test1.xml'
    if old_test1.exists():
        old_test1.unlink()

    (OUT_DIR / 'rebuild_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
