import sys,re,bisect
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import fm27_config as cfg
import pefile
p=pefile.PE(str(cfg.EDITOR_EXE),fast_load=True)
p.parse_data_directories(directories=[3]); base=p.OPTIONAL_HEADER.ImageBase
functions={e.struct.BeginAddress:e.struct.EndAddress for e in p.DIRECTORY_ENTRY_EXCEPTION}; starts=sorted(functions)
sets=[]
for text in sys.argv[1:]:
 found=set()
 for b in (text.encode(),text.encode()[::-1]):
  for m in re.finditer(re.escape(b),p.sections[0].get_data()):
   r=p.sections[0].VirtualAddress+m.start(); idx=bisect.bisect_right(starts,r)-1
   if idx>=0 and r < functions[starts[idx]]: found.add(base+starts[idx])
 sets.append(found); print(text, len(found), ' '.join(f'{v:x}' for v in sorted(found)[:60]))
print('intersection', ' '.join(f'{v:x}' for v in sorted(set.intersection(*sets))))
