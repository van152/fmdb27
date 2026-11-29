"""Independent cross-archive checks of summary field interpretations (L2)."""
from collections import Counter
import fm27_config as cfg
from w3_01_fk_graph import people_domain


def crosscheck(doc, select):
    """select(tid, all_rows=True, paths=...) yields independently parsed numbered rows."""
    def domain(table):
        return {r['uid'] for r in select(table, all_rows=True)}

    def summary_uids(key, field):
        return [r[field] for r in doc[key]]

    def overlap(values, target):
        return dict(present=sum(x in target for x in values), total=len(values), distinct=len(set(values)))

    lists = {key:dict(target=f'server/{tid}', **overlap(summary_uids(key,'uid_at_8'),domain(tid)))
             for key,tid in (('records_at_56',47),('records_at_80',8),('records_at_128',25))}
    ntc = {r['uid']:r for r in select(9,all_rows=True,paths=('0/61',))}
    nations = {r['ordinal']:r for r in select(10,all_rows=True,paths=('0/39',))}
    nation_links, ntc_pair_links, population_like = 0,0,0
    for r in doc['nations']:
        ord_ = r['nation_ordinal']
        official = nations[ord_]
        nation_links += official['uid']==r['nation_uid']
        first, second = ntc.get(r['nation_uid']), ntc.get(r['second_ntc_uid'])
        ntc_pair_links += (first is not None and second is not None and
                           first['cells']['0/61']==second['cells']['0/61']==ord_)
        population_like += official['cells']['0/39']==r['field_at_156']
    all_people, people_sha = people_domain()
    people = set(map(int,all_people))
    player_rows = [p for n in doc['nations'] for t in n['clubs']
                   for p in t.get('club_data',{}).get('entries_at_0',[])]
    player_rows += [p for n in doc['nations'] for key in ('nation_gender_0','nation_gender_1')
                    for p in n.get(key,{}).get('records_at_0',[])]
    clubs = [r['extended_uid'] for n in doc['nations'] for r in n['clubs']]
    cities = [r['extended_uid'] for n in doc['nations'] for r in n['cities']]
    return dict(level='L2 cross-archive membership; not a substitute for static semantics',
                nation_links=nation_links, ntc_pair_links=ntc_pair_links, nation_total=len(doc['nations']),
                nation_field_156_agrees_with_server_10_0_39=population_like,
                nation_field_156_semantics='population-like; exact accessor/meaning held',
                record_uid_lists=lists,
                club_uid=overlap(clubs,domain(3)),city_uid=overlap(cities,domain(2)),
                player_summary_uid=overlap([p['field_at_0'] for p in player_rows],people),
                basic_people_payload_sha256=people_sha)
