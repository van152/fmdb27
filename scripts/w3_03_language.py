"""English localized names, using the W1-05 byte-closed grammars."""
import fm27_config as cfg
from w1_02_special_members import FmfArchive, dec_name_extra

LAYOUTS = {0:'SBSBV', 2:'SBV', 3:'SBSBSSSBSVBHS', 9:'SBSBSSV', 21:'SSBBV', 25:'SBSBSV'}


def english(archive, tid):
    data = archive.member_payload(f'8_{tid}')
    if data[:6] != cfg.DAT_MAGIC:
        raise ValueError(f'invalid language member {tid}')
    p = 8

    def number(n):
        nonlocal p
        start = p
        p += n
        if p > len(data):
            raise ValueError(f'truncated language member {tid} at {start}')
        return int.from_bytes(data[start:p], 'little')

    def string():
        nonlocal p
        size = number(4)
        if size == 0xffffffff:
            return None
        start = p
        p += size
        if p > len(data):
            raise ValueError(f'truncated language string {tid} at {start}')
        return data[start:p].decode('utf-8')

    readers = {'S':string, 'B':lambda:number(1), 'H':lambda:number(2),
               'V':lambda:[(string(),number(2),number(1)) for _ in range(number(1))]}
    result = {}
    for _ in range(number(4)):
        uid = number(4)
        if uid in result:
            raise ValueError(f'duplicate language UID {tid}/{uid}')
        result[uid] = [readers[c]() for c in LAYOUTS[tid]]
    if p != len(data):
        raise ValueError(f'language member {tid}: {len(data)-p} unread bytes')
    return result


def name_pool_audit(archive):
    result = []
    for i in range(3):
        doc = dec_name_extra(archive.member_payload(f'name_table_extra_{i}'))
        result.append(dict(pool=i, closure=doc['closure'], samples=doc['samples'][:2]))
    return result
