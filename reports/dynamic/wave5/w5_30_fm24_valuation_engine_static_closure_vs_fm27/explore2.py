import pefile, struct
for path in [r'bin\fm24\fm.exe', r'bin\game_plugin.dll']:
    pe=pefile.PE(path, fast_load=True)
    print(path)
    for i,d in enumerate(pe.OPTIONAL_HEADER.DATA_DIRECTORY):
        if d.VirtualAddress or d.Size:
            print(i, pefile.DIRECTORY_ENTRY.get(i,''), hex(d.VirtualAddress), hex(d.Size))
    # sections char
    for s in pe.sections:
        print(s.Name, hex(s.VirtualAddress), hex(s.SizeOfRawData), hex(s.Characteristics))
