from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import t04_verify as t4
p=Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\StreamingAssets\aa\StandaloneWindows64\ui-styles_assets_.bundle')
raw=p.read_bytes()
print('data first 32:',raw[129:161].hex(' '))
print('around 125:',raw[125:150].hex(' '))
d=raw[129:129+1764]
print('d len',len(d),'first',d[:40].hex(' '))
# try skipping 4
for skip in [0,4,8]:
 try:
  o=t4.lz4_block_decompress(d[skip:],4588)
  print('skip',skip,'OK',len(o),o[:80].hex(' ')); break
 except Exception as e: print('skip',skip,e)
