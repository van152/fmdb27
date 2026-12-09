import struct,csv
d=open('runtime/db/people_db.plain','rb').read()
def rec_for(name_addr):
    # pattern: uid u32 | namekey u32 | 05 00 00 00 | 00 | len u32 | name
    ln=struct.unpack_from('<I',d,name_addr-4)[0]
    o=name_addr-4-1-4-4-4  # len,sep,marker,namekey,uid
    uid,nk,mk=struct.unpack_from('<III',d,o)
    return o,uid,nk,mk,ln
for nm in (b'Erling Braut Haaland',b'Kylian Mbapp',b'Jakub B'):
    a=d.find(nm)
    if a<0: print(nm,'not found'); continue
    o,uid,nk,mk,ln=rec_for(a)
    print(nm.decode('latin-1'),'rec@',hex(o),'uid',uid,'namekey',nk,'marker',mk,'len',ln,'name=',d[a:a+ln])
