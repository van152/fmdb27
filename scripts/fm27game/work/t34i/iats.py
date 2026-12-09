import sys,struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit
tk=PluginToolkit(); mm=tk.mm
data=bytes(mm)
e=struct.unpack_from("<I",data,0x3c)[0]
opt=e+24
imp_rva,imp_sz=struct.unpack_from("<II",data,opt+112+1*8)
off=tk.rva2off(imp_rva)
table={}
while True:
    name_rva,ts,fc,namerva,ft=struct.unpack_from("<IIIII",data,off)
    if name_rva==0 and namerva==0: break
    dll=data[tk.rva2off(name_rva):].split(b"\0")[0].decode('latin-1')
    thunk=tk.rva2off(ft or namerva); slot_rva=ft or namerva
    k=0
    while True:
        v=struct.unpack_from("<Q",data,thunk+k*8)[0]
        if v==0: break
        rva=slot_rva+(k+1)*8
        if v>>63:
            table[rva]=(dll,"#%d"%(v&0xffff))
        else:
            ho=tk.rva2off(v&0x7fffffff)
            nm=data[ho+2:].split(b"\0")[0].decode('latin-1')
            table[rva]=(dll,nm)
        k+=1
    off+=20
for rva in (0x52CEDD0,0x52D31E8,0x52D3200,0x52CEDE8,0x52CDD40,0x52CEC68,0x52D01DA,0x52D2FDE,0x52C3516,0x52C609A):
    print(hex(rva), table.get(rva))
tk.close()
