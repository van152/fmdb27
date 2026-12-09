import pefile
p=pefile.PE('input/editor.exe')
for target in (0x1419486c8,):
    matches=[]
    for descriptor in p.DIRECTORY_ENTRY_IMPORT:
        for entry in descriptor.imports:
            if entry.address==target:
                matches.append((descriptor.dll.decode('ascii','replace'),entry.name.decode('ascii','replace') if entry.name else None,entry.ordinal,hex(entry.address)))
    print(hex(target),matches)
