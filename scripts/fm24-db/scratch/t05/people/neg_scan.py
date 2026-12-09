"""Decisive negative test: can the 69B class1/2/3 payload hold the position
vector (14 fields, 0..20) or the 54-byte player_attribute block (0..100)?

For every candidate window we compute, over ALL rows of the class:
  - fraction of bytes in the legal range
  - number of distinct values
  - whether some rows are all-zero (a real vector is never all-zero for an
    active player: a striker still has ST>0)
"""
import numpy as np, json
P = {'cls2': np.load('cls2.npy'), 'cls1': np.load('cls1.npy'), 'cls3': np.load('cls3.npy')}

def window_report(a, start, length, lo, hi, label):
    w = a[:, start:start+length].astype(np.int64)
    inr = ((w >= lo) & (w <= hi))
    frac = inr.mean()
    nz = (w.sum(axis=1) > 0).mean()
    uniq = len(np.unique(w))
    print(f'  {label:<10} ro={start:>2} len={length:>2} in[{lo},{hi}]={frac*100:6.2f}%  '
          f'rows_all_zero={100-nz*100:6.2f}%  uniq_tuples={uniq:>7}')
    return frac, nz

print('### POSITION VECTOR test  (want 14-15B window, values 0..20, ~0% all-zero)')
for name, a in P.items():
    print(f'-- {name} n={len(a)}')
    for start in range(1, 70-15):
        window_report(a, start, 15, 0, 20, name)

print('\n### ATTRIBUTE BLOCK test (want 54B window, values 0..100)')
a = P['cls2']
for start in (1,2,6,10,14):
    if start+54 <= 69:
        window_report(a, start, 54, 0, 100, 'cls2')
        window_report(a, start, 54, 1, 20, 'cls2')
