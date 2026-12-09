"""FM27 build 26797085. Recovered local branches and a separate empirical sampler."""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import random
import struct

ROOT = Path(__file__).resolve().parents[2]
W4 = ROOT / 'captures/wave4_fm27'
MASK32 = (1 << 32) - 1
MASK64 = (1 << 64) - 1
TRAITS = ('adaptability', 'ambition', 'loyalty', 'pressure', 'professionalism', 'sportsmanship', 'temperament', 'controversy')
POSITIONS = 'GK SW DL DC DR DM ML MC MR AML AMC AMR ST WBL WBR'.split()


def pcg_draw(state, increment):
    """Return the output of the old state and the advanced 64-bit state."""
    state &= MASK64
    x = ((state >> 45) ^ (state >> 27)) & MASK32
    rotation = state >> 59
    value = ((x >> rotation) | (x << ((-rotation) & 31))) & MASK32
    return value, (state * 0x5851F42D4C957F2D + increment) & MASK64


def local_tests(draw, rating, coaching, facilities):
    """Three distinct call sites. Each expects its own PCG draw in the engine."""
    if not 0 <= draw <= MASK32:
        raise ValueError('expected u32')
    return {'rating_branch': rating > 0 and 50 + ((draw * 50) >> 32) <= rating,
            'coaching_branch': 10 + ((draw * 150) >> 32) < coaching,
            'facilities_branch': ((draw * 15) >> 32) < facilities}


def recruitment_step(intermediate, recruitment, coaching, draw):
    """Reached branch at RVA 0x1166052, for ordinary nonnegative ratings."""
    return min(80, intermediate + ((draw * (recruitment + coaching)) >> 31))


def clamp_pair(ca, pa, *, parameter_stage=True):
    low = int(parameter_stage)
    def clamp(x):
        signed = ((x + 32768) % 65536) - 32768
        return max(low, min(200, signed))
    return clamp(ca), clamp(pa)


def non_player_calendar_gate(year, day):
    if day == 0:
        return False
    mask = 15 if ((year * 0x5c29) & 65535) < 0xa3e else 3
    leap = int((year & mask) == 0)
    adj = (leap ^ -59) if day - 1 >= 59 + leap else 306
    product = (day - 1 + adj) * 2141
    numerator = product + 0x30519
    month = ((numerator >> 16) + (244 if numerator >= 0xd0000 else 0)) & 255
    return ((product + 0x234a) & 65535) <= 0x85c and month == 7


def load_json(path):
    return json.loads(path.read_bytes())


def game_date(raw):
    year, day = raw >> 16, raw & 511
    if not 1 <= year < 9999 or not day:
        raise ValueError(f'invalid packed date {raw:#x}')
    result = date(year, 1, 1) + timedelta(days=day - 1)
    if result.year != year:
        raise ValueError(f'invalid day {day} for {year}')
    return result


def snapshots():
    return sorted((m.parent for m in W4.glob('snap_*/meta.json')), key=lambda p: load_json(p/'meta.json')['timestamp'])


def players(folder):
    meta = load_json(folder/'meta.json')
    today = game_date(meta['current_date_raw'])
    base = int(meta['module_base'], 16)
    data = (folder/'players_sample.bin').read_bytes()
    records = load_json(folder/'players_sample.json')
    result = {}
    for r in records:
        off, size = r['bin_offset'], r['bin_size']
        raw = memoryview(data)[off:off + size]
        ptr = r['ptr']
        assert len(raw) == size and ptr not in result
        vt = struct.unpack_from('<Q', raw)[0] - base
        # Virtual base displacements in the DLL tables referenced by player+8.
        table, delta = {0x4e893d8: (0x4e893bc, 0), 0x50eaaf8: (0x50eaad4, 0xf8)}[vt]
        assert struct.unpack_from('<Q', raw, 8)[0] == base + table
        dob = game_date(struct.unpack_from('<I', raw, 0x310 + delta)[0])
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        ca, pa = struct.unpack_from('<hh', raw, 0x264)
        pos = list(raw[0x150:0x15f]); attrs = list(raw[0x15f:0x195])
        best = max((i for i in range(15) if i != 1), key=pos.__getitem__)
        result[ptr] = dict(id=struct.unpack_from('<I', raw, 0x294+delta)[0], age=age, dob=dob.isoformat(), ca=ca, pa=pa,
                           marker=bool(raw[0x2a0+delta] & 8), pos=POSITIONS[best], pos15=pos, attrs=attrs,
                           traits=list(raw[0x2f8+delta:0x300+delta]), height=struct.unpack_from('<H', raw, 0x22e)[0],
                           ppm=struct.unpack_from('<Q', raw, 0x348+delta)[0], adjacent_230=struct.unpack_from('<H', raw, 0x230)[0], team=r['team_ptr'],
                           club_candidate=hex(struct.unpack_from('<Q', raw, 0x390+delta)[0]))
    return meta, result


def empirical_sample(training, n, seed):
    """Bootstrap entire observed profiles. Never infer staff or nation inputs."""
    if not training or n < 0:
        raise ValueError('nonempty training cohort and n >= 0 required')
    rng = random.Random(seed)
    return [dict(rng.choice(training)) for _ in range(n)]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=403)
    parser.add_argument('--n', type=int, default=3)
    args = parser.parse_args()
    folder = snapshots()[-1]
    _, pool = players(folder)
    youth = [r for r in pool.values() if 15 <= r['age'] <= 18]
    fields = ('age','ca','pa','pos','traits','attrs','height','ppm')
    print(json.dumps({'model':'empirical_row_bootstrap','snapshot':folder.name,'samples':[{k:r[k] for k in fields} for r in empirical_sample(youth,args.n,args.seed)]}))
