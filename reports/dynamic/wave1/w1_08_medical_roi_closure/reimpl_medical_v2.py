"""FM27 build 26797085: instruction-limited medical helpers; not a full simulator."""
from __future__ import annotations

def s8(x):
    x=int(x)&255
    return x-256 if x&128 else x

def s16(x):
    x=int(x)&65535
    return x-65536 if x&32768 else x

def trunc_div(n,d):
    if not d: raise ZeroDivisionError
    return (abs(int(n))//abs(int(d)))*(-1 if (n<0)^(d<0) else 1)

def raw_to_stars(raw):
    p=s8(raw)*0x6667+0xCCCE
    return max(2,min(20,(p>>17)+(p<0)))

def ca_half(raw):
    v=int(raw)&65535
    return s16((v+(v>>15))>>1)

def physio_score(ca,physio,people):
    return max(2,min(70,trunc_div((4*raw_to_stars(physio)+raw_to_stars(people))*ca_half(ca),100)))

def sports_science_score(ca,science):
    return trunc_div(raw_to_stars(science)*5*ca_half(ca),100)

def local_recovery_multiplier(ca_scaled):
    return ((100-int(ca_scaled))/100)*.15+.9

def shortest_days(context_byte,longest):
    return trunc_div(s8(context_byte)*int(longest),100)&65535

def duration_split(days):
    days=int(days)&65535
    if days<14:return None
    ratio=(((days>>1)*0x4925)>>17)&65535
    part=7*ratio&65535
    return part,part,ratio&255

def full_injury_probability(*args,**kwargs): raise NotImplementedError('RNG/context chain not recovered')
def full_daily_tick(*args,**kwargs): raise NotImplementedError('daily state machine not recovered')
def recurrence_risk(*args,**kwargs): raise NotImplementedError('recurrence not recovered')
