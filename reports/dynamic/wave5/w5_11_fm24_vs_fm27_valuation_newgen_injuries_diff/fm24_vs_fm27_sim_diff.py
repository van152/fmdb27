"""Re-read simulation code, attribute tables and scalar constants from both builds."""
import json
import struct
from datetime import date, timedelta
from evidence_reader import HERE, Image


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


def fatigue(j):
    if j < 251:
        return 1.0
    return f32(1 + f32(f32((min(j, 500)-250)/-250) * f32(0.4)))


def month_gate(year, doy):
    mask = 15 if (year*0x5c29 & 65535) < 0xa3e else 3
    leap = int(year & mask == 0)
    i = doy-1
    j = i + (306 if i < 59+leap else -59-leap)
    return (2141*j+1305 & 65535) <= 2140


def youth_gates(u, rating, coaching, recruitment, facilities, v):
    if not 0 <= u < 2**32:
        raise ValueError('expected uint32')
    return (50+(u*50 >> 32) <= rating, 10+(u*150 >> 32) < coaching,
            min(80, v+(u*(recruitment+coaching) >> 31)), (u*15 >> 32) < facilities)


def calendar_check():
    d = date(1800, 1, 1)
    counts = dict(tp=0, tn=0, fp=0, fn=0)
    while d.year < 2200:
        gate = month_gate(d.year, (d-date(d.year,1,1)).days+1)
        key = ('tp' if d.day==1 else 'fp') if gate else ('fn' if d.day==1 else 'tn')
        counts[key] += 1
        d += timedelta(days=1)
    return counts


def tables(old, new):
    raw24 = old.get(0x5a79300, 11*11)
    lengths = list(old.get(0x5a79300+121, 11))
    rows24 = [list(raw24[11*i:11*i+n]) for i,n in enumerate(lengths)]
    raw27 = new.get(0x50321b8,9*19)
    rows27 = [list(raw27[i+1:i+1+raw27[i]]) for i in range(0,171,19)]
    return dict(old_lengths=lengths, old_rows=rows24, new_rows=rows27,
                old_padding_valid=all(raw24[11*i+n:11*i+11] == b'\xff'*(11-n) for i,n in enumerate(lengths)),
                old_to_new=[[0,1],[2,3]]+[[i] for i in range(4,11)])


WINDOWS = {
 '24': {'valuation_entry':(0x21953e0,64),'quote':(0x21aa640,0x299),'constructor':(0x362376b,18),
        'fatigue':(0x38f1d5d,0x47),'loop':(0x38f1dfe,28),'category_ref':(0x290360a,64),
        'board_ids':(0x2e12d9e,40),'rating_field':(0x2613ed4,57)},
 '27': {'valuation_entry':(0x166e970,80),'quote':(0x1685fb0,0x2df),'constructor':(0x316b7da,20),
        'fatigue':(0x16db78b,96),'loop':(0x16db89c,12),'category_ref':(0x2ecde66,40),
        'board_ids':(0x21cbfc1,48),'board_weights':(0x21cc5bb,56),'rating_gate':(0x1166c6e,92),
        'coaching_gate':(0x36986fe,25),'recruitment_gate':(0x1166052,48),'facility_gate':(0x3699bf4,46),
        'pa_call':(0x3174774,72),'willingness':(0x30f3a26,50),'calendar':(0x22a3898,40),
        'medical_rng':(0x2f3712a,75),'annual_score':(0x1586acb,40)}}


def run():
    old,new = Image('24'), Image('27')
    result = {'binary':{},'code':{},'valuation':{},'board_ids':{},'categories':tables(old,new),'calendar':calendar_check()}
    import hashlib
    for version,img,rep,board in [('24',old,0x5a4f614,0x5ab8a30),('27',new,0x4e8a06c,0x4f44034)]:
        result['binary'][version]={'imagebase':hex(img.base),'bytes':img.path.stat().st_size,'section_sha256':{name:hashlib.sha256(block).hexdigest() for name,(_,block) in img.sections.items()}}
        result['valuation'][version]=list(struct.unpack('<21i',img.get(rep,84)))
        result['board_ids'][version]=list(img.get(board,7))
        result['code'][version]={key:[img.row(i) for i in img.ins(addr,size)] for key,(addr,size) in WINDOWS[version].items()}
    return result


if __name__=='__main__':
    path=HERE/'out'/'evidence.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(run(),ensure_ascii=False,indent=2),encoding='utf-8')
    print(path,path.stat().st_size)
