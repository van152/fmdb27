"""Positions: find the 8-14 byte run of 0..20 values in the row; compare across players with known positions."""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
by={}
for r in rows:
    if r[4]: by.setdefault(r[4],r)
# Messi head had 8 bytes at +? : from b34 '11 12 11 13 11 0f 0e 05' right after DOB
for nm in ['Lionel Andrés Messi Cuccittini','Kylian Mbappé Lottin','Erling Braut Haaland','Manuel Peter Neuer','Thibaut Nicolas Marc Courtois']:
    s,e=by[nm][0],by[nm][1]; body=d[s:e]
    # find dob
    import struct
    ln=struct.unpack_from('<I',body, 0)[0] if False else None
    print(f'{nm[:30]:32s} len={e-s}')
    # print around DOB: locate ffffffff 00 <len> name
    a=body.find(b'\xff\xff\xff\xff\x00')
    while a>=0:
        L=int.from_bytes(body[a+5:a+9],'little')
        if 2<=L<=60:
            nm2=body[a+9:a+9+L]
            try: txt=nm2.decode('utf-8')
            except: txt=None
            if txt and len(txt)>4:
                print(f'   anchor@{a} name={txt!r} dob@{a+9+L} next24:', ' '.join(f'{b:02x}' for b in body[a+9+L:a+9+L+24]))
                break
        a=body.find(b'\xff\xff\xff\xff\x00', a+1)
