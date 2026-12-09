"""Position-aware JSB walker for training_sessions.jsb.

The stock jsb_codec.decode_jsb() is lossless at byte level but its
to_plain_json()/to_nested_json() flatteners collapse the arrays that carry the
attribute-name lists, so the existing runtime/fmf_out JSON is lossy.  This
walker keeps the array counts and rebuilds the object graph.
"""
import sys, struct, json
sys.path.insert(0, '<fm27game>/lib')
import afe_codec as A
import jsb_codec as J

FMF = '<game-root>/Football Manager 27 v27.0.1/data/game_simulation/training.fmf'

OBJ_KEYS = ('attributes', 'condition', 'fatigue', 'happiness',
            'ignores_category_limits', 'injuries', 'max_sessions_per_week',
            'name', 'sharpness')
UNIT_KEYS = ('attacking', 'defensive', 'goalkeeping', 'midfield', 'category')


def _ascii(d, a, b):
    return all(32 <= x < 127 for x in d[a:b])


class W:
    def __init__(self, d, i=0):
        self.d = d; self.i = i; self.n = len(d)

    def key(self):
        d, i = self.d, self.i
        if d[i] & 15 == 10 and d[i] >> 4 >= 2:
            L = d[i + 1]
            if L and i + 2 + L <= self.n and _ascii(d, i + 2, i + 2 + L):
                v = d[i + 2:i + 2 + L].decode('latin1'); self.i += 2 + L; return v
        b = d[i]
        if 1 <= b <= 0x7f and i + 1 + b <= self.n and _ascii(d, i + 1, i + 1 + b):
            v = d[i + 1:i + 1 + b].decode('latin1'); self.i += 1 + b; return v
        raise ValueError('bad key %02x at %d' % (d[i], i))

    def scalar(self):
        d, i = self.d, self.i
        b = d[i]; hi = b >> 4; lo = b & 15
        if b == 0x02:
            self.i += 5; return struct.unpack_from('<i', d, i + 1)[0]
        if b == 0x04:
            self.i += 5; return struct.unpack_from('<f', d, i + 1)[0]
        if b in (0x00, 0x01, 0x10, 0x11):
            self.i += 1; return bool(b & 1)
        if b == 0x08:
            L = struct.unpack_from('<I', d, i + 1)[0]
            self.i += 5 + L; return d[i + 5:i + 5 + L].decode('latin1')
        if lo == 8 and hi >= 2:
            L = hi - 1; self.i += 1 + L; return d[i + 1:i + 1 + L].decode('latin1')
        if lo == 2 and hi >= 1:
            self.i += 1; return hi - 8
        raise ValueError('bad value %02x at %d' % (b, i))

    def array_of_str(self):
        """Current byte is an array header in value position; return list[str]."""
        d, i = self.d, self.i
        b = d[i]; hi = b >> 4
        assert b & 15 == 9, hex(b)
        cnt = hi - 1
        self.i += 1
        return [self.scalar() for _ in range(cnt)]

    def strlist_or_obj(self):
        """Value of attributes.<unit>: list[str] (attributes) or str (category)."""
        d = self.d
        b = d[self.i]
        if b & 15 == 9:
            return self.array_of_str()
        return self.scalar()

    def object(self, end_key='sharpness'):
        obj = {}
        while self.i < self.n:
            k = self.key()
            if k == 'attributes':
                sub = {}
                while self.i < self.n:
                    uk = self.key()
                    if uk not in UNIT_KEYS:
                        # 'attributes' block done, this key belongs to parent
                        self.i -= 0
                        raise ValueError('unexpected unit key %r at %d' % (uk, self.i))
                    sub[uk] = self.strlist_or_obj()
                    if uk == 'category':
                        break
                obj['attributes'] = sub
            else:
                obj[k] = self.scalar()
            if k == end_key:
                return obj
        return obj

    def array32_objects(self, end_key='sharpness'):
        d, i = self.d, self.i
        b = d[i]
        if b & 15 == 9 and (b >> 4) == 0:
            cnt = struct.unpack_from('<I', d, i + 1)[0]; self.i += 5
        else:
            cnt = (b >> 4) - 1; self.i += 1
        return [self.object(end_key) for _ in range(cnt)]


def load_sessions():
    ar = A.Archive(open(FMF, 'rb').read())
    raw = ar.content[3]
    w = W(raw)
    k = w.key()
    assert k == 'data_array', k
    return w.array32_objects()


if __name__ == '__main__':
    s = load_sessions()
    print('sessions', len(s))
    for r in s:
        a = r.get('attributes', {})
        print('%-38s %-24s atk=%-2d def=%-2d gk=%-2d mid=%-2d' % (
            r.get('name'), a.get('category',''),
            len(a.get('attacking', []) or []), len(a.get('defensive', []) or []),
            len(a.get('goalkeeping', []) or []), len(a.get('midfield', []) or [])))
