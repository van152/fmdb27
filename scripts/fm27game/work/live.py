import json, subprocess, sys, struct
BASE = 0x7ff9bede0000
PID = '29412'
BROKER = 'scripts/t25_live_broker.py'


def _call(args):
    out = subprocess.run([sys.executable, BROKER, '--pid', PID] + args,
                         capture_output=True, text=True)
    j = json.loads(out.stdout)
    return j


def rd(rva, n):
    if n > 0x1000000:
        raise ValueError('too big')
    j = _call(['read-rva', hex(rva), str(n)])
    return bytes.fromhex(j['hex'])


def rdabs(va, n):
    if n > 0x1000000:
        raise ValueError('too big')
    j = _call(['read-va', hex(va), str(n)])
    return bytes.fromhex(j['hex'])


def q(b, o):
    return struct.unpack_from('<Q', b, o)[0]


def d(b, o):
    return struct.unpack_from('<i', b, o)[0]


def u8(b, o):
    return b[o]


def u16(b, o):
    return struct.unpack_from('<H', b, o)[0]


def f32(b, o):
    return struct.unpack_from('<f', b, o)[0]
