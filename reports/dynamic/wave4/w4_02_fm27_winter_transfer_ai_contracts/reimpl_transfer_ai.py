"""Offline FM27 transfer-window evidence. Run directly to rebuild the two CSVs."""
from pathlib import Path
from collections import Counter
from bisect import bisect_right
from datetime import date, timedelta
import csv
import json
import math
import struct

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAP = ROOT / 'captures/wave4_fm27'
FULL = 0x4c5dfb8
LOAN = 0x4f2a0f8


def js(path):
    return json.loads(path.read_bytes())


def num(buf, off, fmt='Q'):
    return struct.unpack_from('<' + fmt, buf, off)[0]


def dt(raw):
    if raw is None:
        return None
    year, day = raw >> 16, raw & 511
    if not (1900 <= year <= 2200 and day > 0):
        return None
    result = date(year, 1, 1) + timedelta(days=day - 1)
    return result if result.year == year else None


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


def clause_wage_threshold(wage, flag):
    if not flag & 255:
        return wage
    product = math.trunc(f32(f32(wage) * f32(1.1)))
    return product if -(2**31) <= product < 2**31 else -(2**31)


def clause_amount(wage, nonnegative_factor):
    if not 0 <= nonnegative_factor < 2**31:
        raise ValueError('factor outside the signed nonnegative branch')
    return min(wage * nonnegative_factor, 500_000_000)


RELEASE_KINDS = {0, 16, 17, 18, 27, 31, 55, 56, 57}


def asking_price_rule(asking, entries):
    """3E2A920 after prerequisites. Entries supply (signed amount, kind, helper result)."""
    amounts = [a for a, k, gate in entries if k in RELEASE_KINDS and gate == 0]
    return 2 - int(asking > min(amounts)) if amounts else 0


def squad_mask_requirement(slot_masks, mask, scale=False, extra=False):
    """0x2542094..0x25421A6, before candidate contributions are subtracted."""
    if len(slot_masks) != 11:
        raise ValueError('expected eleven 0x48-stride mask fields')
    hits = sum(bool(slot & mask) for slot in slot_masks)
    demand = 2 * hits - int(hits >= 3)
    if scale and demand >= 2:
        demand = math.trunc(demand * 0.75)
    return demand + int(extra)


def previous_enquiries_state(flags):
    return 1 + int(bool(flags & 0x1c))


class Memory:
    """Only directly recorded bytes, with agreement required for overlapping reads."""
    def __init__(self, spans):
        self.spans = sorted(spans, key=lambda row: row[0])
        self.starts = [p for p, _ in self.spans]
        self.max_len = max(len(b) for _, b in self.spans)

    def get(self, p, size):
        if not p or size <= 0:
            return None
        lo = bisect_right(self.starts, p - self.max_len)
        hi = bisect_right(self.starts, p)
        hits = {bytes(buf[p-q:p-q+size]) for q, buf in self.spans[lo:hi] if p-q+size <= len(buf)}
        return hits.pop() if len(hits) == 1 else None


def load_snap(path):
    meta = js(path/'meta.json')
    base = int(meta['module_base'],16)
    spans, club_ptrs, club_vectors = [], set(), []
    manifest = js(path/'players_sample.json')
    for kind in ('clubs','players'):
        data = memoryview((path/f'{kind}_sample.bin').read_bytes())
        records = manifest if kind == 'players' else js(path/'clubs_sample.json')
        cursor = 0
        for r in records:
            o, n, p = r['bin_offset'], r['bin_size'], int(r['ptr'],16)
            b = data[o:o+n]
            if o != cursor or len(b) != n or num(b,0) != base + int(r['vt_rva'],16):
                raise ValueError(f'{path.name} damaged {kind} manifest at {o}')
            cursor += n
            spans.append((p,b))
            if kind == 'clubs':
                # Read complete, independently vtable-validated CLUB slots, even inside oversized dumps.
                for k in range(0,n-0x16f,0x170):
                    if num(b,k) == base + 0x4e3c1c8:
                        club_ptrs.add(p+k)
                        club_vectors.append((p+k,num(b,k+0x18),num(b,k+0x20)))
            if 'contract_bin_offset' in r:
                size = r['contract_bin_size']
                if cursor != r['contract_bin_offset'] or cursor+size > len(data):
                    raise ValueError('bad contract capture')
                spans.append((int(r['contract_ptr'],16),data[cursor:cursor+size]))
                cursor += size
        if cursor != len(data) or len(records) != meta[kind+'_sampled']:
            raise ValueError('incomplete sample')
        if kind == 'players':
            player_bin = data
    for name, record in meta['singletons'].items():
        spans.append((int(record['ptr'],16),(path/f'singleton_{name}.bin').read_bytes()))
    memory = Memory(spans)
    team_clubs = {}
    for club,start,end in club_vectors:
        if 0 < end-start <= 8*1024 and (end-start)%8 == 0:
            buf = memory.get(start,end-start)
            if buf:
                for team, in struct.iter_unpack('<Q',buf):
                    team_clubs.setdefault(team,set()).add(club)
    players, stats = {}, Counter()
    for r in manifest:
        p, o = int(r['ptr'],16), r['bin_offset']
        vt = int(r['vt_rva'],16)
        if vt not in (0x4e893d8,0x50eaaf8):
            raise ValueError('unknown player class')
        s = 0xf8 if vt == 0x50eaaf8 else 0
        b = player_bin[o:o+r['bin_size']]
        uid, mirror = struct.unpack_from('<II',b,0x294+s)
        if uid in players or not uid or not dt(num(b,0x310+s,'I')):
            raise ValueError('ambiguous identity or invalid date of birth')
        team, cp, loan = num(b,0x130), num(b,0x330+s), num(b,0x338+s)
        candidates = team_clubs.get(team,set())
        club = next(iter(candidates)) if len(candidates)==1 else None
        x = dict(ptr=p,vt=vt,mirror=mirror,dob=num(b,0x310+s,'I'),team=team,club=club,contract=cp,loan=loan,value=num(b,0x234,'i'),ask=num(b,0x238,'i'),wage=None,expiry=None,start=None,ref10=None,ref18=None,vector=None,clause_bytes=None,release_entries=None)
        cb = memory.get(cp,200)
        if cb and num(cb,0)==base+FULL and num(cb,8)==p+0x288+s:
            x.update(wage=num(cb,0x20,'i'),expiry=num(cb,0x48,'I'),start=num(cb,0x44,'I'),ref10=num(cb,0x10),ref18=num(cb,0x18))
            beg,end,cap = struct.unpack_from('<QQQ',cb,0x68)
            if beg<=end<=cap and (end-beg)%8==0 and (beg or not cap):
                x['vector']=(beg,end,cap)
                payload = b'' if beg==end else memory.get(beg,end-beg)
                if payload is not None:
                    x['clause_bytes']=payload.hex()
                    x['release_entries']=tuple(row for row in struct.iter_unpack('<iHBB',payload) if row[2] in RELEASE_KINDS)
                if end>beg:
                    stats['nonempty_vectors']+=1
                    stats['nonempty_payload_readable']+=int(payload is not None)
            stats['full_contracts']+=1
        stats['loan_ptr_nonzero']+=bool(loan)
        hdr=memory.get(loan,8)
        stats['loan_vtable_confirmed']+=int(hdr is not None and num(hdr,0)==base+LOAN)
        stats['contract_ptr_nonzero']+=bool(cp)
        stats['resolved_club']+=club is not None
        stats['team_nonzero']+=bool(team)
        stats['ask_set']+=x['ask']!=-1
        stats['coach']+=bool(s)
        stats['coach_contract_candidate']+=bool(s and cp)
        stats['uid_mirror_equal']+=uid==mirror
        players[uid]=x
    stats.update(players=len(players),clubs=meta['clubs_sampled'],manifest_uid_values=len({r['uid'] for r in manifest}))
    return meta, players, dict(stats)


FIELDS = ('team','club','contract','loan','wage','expiry','start','value','ask','ref10','ref18','vector','clause_bytes','release_entries')
PTR_FIELDS = {'ptr','team','club','contract','loan','ref10','ref18'}


def classify(a,b):
    if a['loan'] != b['loan']:
        if not a['loan']: return 'loan_start_candidate'
        if not b['loan']: return 'loan_end_candidate'
        return 'loan_replacement_candidate'
    if a['contract'] and not b['contract']: return 'contract_end_candidate'
    if b['contract'] and not a['contract']:
        if not a['team'] and b['team'] and not a['loan'] and not b['loan']:
            return 'free_agent_signing_candidate'
        return 'new_contract_candidate'
    if (a['team'] and b['team'] and a['team'] != b['team'] and a['contract'] and b['contract']
            and a['contract'] != b['contract'] and not a['loan'] and not b['loan']
            and a['ref10'] and b['ref10'] and a['ref10'] != b['ref10']):
        return 'permanent_transfer_candidate'
    if a['team']!=b['team'] or a['ref10']!=b['ref10'] and None not in (a['ref10'],b['ref10']):
        return 'team_or_contract_affiliation_change'
    if a['expiry'] is not None and b['expiry'] is not None and dt(a['expiry']) and dt(b['expiry']) and dt(b['expiry'])>dt(a['expiry']):
        return 'same_team_extension_candidate'
    if a['contract']!=b['contract']: return 'contract_replacement'
    if a['wage']!=b['wage'] and None not in (a['wage'],b['wage']): return 'wage_change'
    return 'other_field_change'


def display(k,v):
    if v is None: return None
    if k in PTR_FIELDS: return hex(v)
    if k in ('expiry','start'): return hex(v)
    if isinstance(v,tuple): return json.dumps(v,separators=(',',':'))
    return v


def compare(name1,name2,snaps,writer,identity):
    m,left,_ = snaps[name1]; _,right,_ = snaps[name2]
    keys=left.keys() & right.keys()
    stats,fields,kinds = Counter(),Counter(),Counter()
    ext=[]
    for uid in sorted(left.keys() | right.keys()):
        a,b=left.get(uid),right.get(uid)
        if a is None or b is None or any(a[k]!=b[k] for k in ('vt','dob','mirror')):
            identity.writerow([name1,name2,uid,'left_only' if b is None else 'right_only' if a is None else 'identity_conflict',hex(a['ptr']) if a else '',hex(b['ptr']) if b else ''])
            continue
        stats['matched']+=1
        stats['relocated']+=a['ptr']!=b['ptr']
        # Unknown payloads provide no evidence of a change in a clause or its amount.
        changed=[k for k in FIELDS if a[k]!=b[k] and (k not in ('clause_bytes','release_entries','club') or None not in (a[k],b[k]))]
        if not changed: continue
        typ=classify(a,b)
        delta=pct=remaining=None
        if a['wage'] is not None and b['wage'] is not None:
            delta=b['wage']-a['wage']
            if a['wage']>0: pct=100*delta/a['wage']
        if dt(a['expiry']): remaining=(dt(a['expiry'])-dt(m['current_date_raw'])).days
        if typ=='same_team_extension_candidate': ext.append((uid,remaining,pct,a['wage'],b['wage']))
        stats['rows']+=1; fields.update(changed); kinds[typ]+=1
        writer.writerow([name1,name2,uid,hex(a['ptr']),hex(b['ptr']),typ,'|'.join(changed),delta,pct,remaining]+[display(k,r[k]) for k in FIELDS for r in (a,b)])
    return dict(**stats,left_only=len(left.keys()-keys),right_only=len(right.keys()-keys),identity_conflicts=len(keys)-stats['matched'],field_differences=dict(fields),classes=dict(kinds),extensions=ext)


def run():
    paths=[p for p in CAP.glob('snap_*') if (p/'meta.json').is_file()]
    snaps={p.name:load_snap(p) for p in paths}
    names=sorted(snaps,key=lambda n:dt(snaps[n][0]['current_date_raw']))
    if names[0]!='snap_t0' or len(names)<2 or len({(s[0]['pid'],s[0]['module_base'],s[0]['profile']) for s in snaps.values()})!=1:
        raise ValueError('incompatible capture series')
    pairs=list(dict.fromkeys(list(zip(names,names[1:]))+[(names[0],n) for n in names[1:]]))
    with (OUT/'player_changes.csv').open('w',newline='',encoding='utf-8') as f,(OUT/'unmatched_players.csv').open('w',newline='',encoding='utf-8') as g:
        w,ident=csv.writer(f),csv.writer(g)
        w.writerow(['from','to','uid','ptr_before','ptr_after','candidate','changed','wage_delta','wage_delta_pct','old_days_left_at_interval_start']+[k+'_'+suffix for k in FIELDS for suffix in ('before','after')]);ident.writerow(['from','to','uid','reason','ptr_before','ptr_after'])
        intervals={a+' -> '+b:compare(a,b,snaps,w,ident) for a,b in pairs}
    return {n:dict(date=dt(snaps[n][0]['current_date_raw']).isoformat(),**snaps[n][2]) for n in names},intervals


if __name__=='__main__':
    ss,ii=run();print(json.dumps(ss,indent=2));print({k:v['rows'] for k,v in ii.items()})
