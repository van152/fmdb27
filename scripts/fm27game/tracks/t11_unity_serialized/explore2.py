import json, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import t04_verify as t4
d=json.load(open(Path(__file__).resolve().parents[2] / 'tracks/t04_assets_sianim/out/bundles_catalog.json'))
for b in d['bundles']:
    if b['path'].endswith('ui-styles_assets_.bundle'):
        print(json.dumps(b,indent=2)); break
root=Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\StreamingAssets\aa\StandaloneWindows64')
p=root/'ui-styles_assets_.bundle'
raw=p.read_bytes()
print('header',raw[:70].hex(' '))
info=t4.decompress_block_info(raw[t4.align16(57):129],91,3)
print('info',info.hex(' '))
blk=raw[129:]
dec=t4.lz4_block_decompress(blk,4588)
print('CAB len',len(dec),'head',dec[:160].hex(' '))
print('head strings',repr(dec[:160]))
Path('tracks/t11_unity_serialized/cab_sample.bin').write_bytes(dec)
