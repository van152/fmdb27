import sys,struct; sys.path.insert(0,'scripts')
import fm27_config as cfg, w2_02_containers as C
arch=C.FmfArchive((cfg.DB_DIR/'lang_db.dat').read_bytes(),'lang')
for path in ('lang_db/1000002_2.dat','lang_db/1000002_3.dat','lang_db/1000002_21.dat'):
    m=next(x for x in arch.members if x['path']==path); pl=arch.member_payload(m)
    nb='梅西'.encode()
    hits=[i for i in range(len(pl)) if pl[i:i+len(nb)]==nb]
    print(f'== {path} size={len(pl)} hits={len(hits)}')
    for off in hits[:6]:
        print('   off',off,'pre-8',pl[off-8:off].hex(' '),'post',pl[off+len(nb):off+len(nb)+6].hex(' '))

print("=== searching for key-prefixed 梅西 (len==6) ===")
for path in ('lang_db/1000002_2.dat','lang_db/1000002_3.dat','lang_db/1000002_21.dat'):
    m=next(x for x in arch.members if x['path']==path); pl=arch.member_payload(m)
    nb='梅西'.encode()
    for off in [i for i in range(len(pl)) if pl[i:i+6]==nb]:
        if off>=8 and struct.unpack_from('<I',pl,off-4)[0]==6:
            key=struct.unpack_from('<I',pl,off-8)[0]
            after=pl[off+6:off+10]
            print(f'   {path} off={off} key={key} after={after.hex(" ")}')
