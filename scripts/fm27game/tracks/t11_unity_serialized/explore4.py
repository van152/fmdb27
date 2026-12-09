from pathlib import Path
p=Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\StreamingAssets\aa\StandaloneWindows64\ui-styles_assets_.bundle')
d=p.read_bytes()
for off in [64,129,1908-1764,1908-1764+16,1908-16]:
 print('---',off)
 for i in range(off,min(off+96,len(d)),16):
  print(f'{i:04x}:',d[i:i+16].hex(' '))
