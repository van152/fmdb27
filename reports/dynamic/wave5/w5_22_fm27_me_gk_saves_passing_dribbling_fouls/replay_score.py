"""Replay the decoded candidate-score routine with synthetic registers and memory."""
import math
import struct
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_OP_REG


def float32(value):
    return struct.unpack('<f',struct.pack('<f',value))[0]


def compile_score(im):
    start,end = im.function(0x4874650)
    im.cs.detail = True
    code = {}
    for ins in im.cs.disasm(im.bytes(start,end-start),start):
        args = []
        for op in ins.operands:
            if op.type == X86_OP_REG:
                reg = ins.reg_name(op.reg)
                args.append(('reg',reg,op.size))
            elif op.type == X86_OP_IMM:
                args.append(('imm',op.imm,op.size))
            elif op.type == X86_OP_MEM:
                mem=op.mem
                args.append(('mem',(ins.reg_name(mem.base),ins.reg_name(mem.index),mem.scale,mem.disp),op.size))
        code[ins.address]=(ins.address+ins.size,ins.mnemonic,args)
    im.cs.detail = False
    return code


def replay(im, code, pos, ref, state, tag, flags, selected, helper, x, width, side, active, aux):
    actor,candidate,ball,team,context,match,world,out,stack=range(0x20000000,0x20090000,0x10000)
    regs={'rcx':actor,'rdx':out,'r8':ball,'r9':candidate,'rsp':stack}
    mem={candidate+0x280:match,actor+0x280:match,match+0x153f8:world,
         candidate+0x2cd:side,candidate+0x140:(*pos,0,0),world+0x1a0+96*side:(*ref,0,0),
         candidate+0x1300:state,candidate+0x298:context,context+0x1925:tag,candidate+0x288:team,
         team+0x718:active,candidate+0x1350:flags if active else ~flags,
         candidate+0x1278:~flags if active else flags,context+0x3430:candidate if selected else actor,
         ball+0x170:x,world+0x278:width,candidate+0x23e0:aux}
    aliases={'eax':'rax','edx':'rdx','esi':'rsi','ecx':'rcx','edi':'rdi','dl':'rdx','cl':'rcx','bl':'rbx'}
    def full(reg):
        if reg.startswith('r') and reg[-1] in 'bd' and reg[1:-1].isdigit():return reg[:-1]
        return aliases.get(reg,reg)
    def regval(reg):
        return regs.get(full(reg),0) if reg else 0
    def address(desc):
        base,index,scale,disp=desc
        return (regval(base)+regval(index)*scale+disp)&((1<<64)-1)
    def get(op):
        kind,key,size=op
        if kind=='imm':return key
        if kind=='reg':
            value=regval(key)
            return value if key.startswith('xmm') else value&((1<<(size*8))-1)
        a=address(key)
        if key[0]=='rip':return struct.unpack('<f',im.bytes(a,4))[0]
        value=mem[a]
        if isinstance(value,tuple) and size==4:return value[0]
        return value
    def put(op,value):
        kind,key,size=op
        if kind=='mem':mem[address(key)]=value;return
        if key.startswith('xmm'):regs[key]=value;return
        mask=(1<<(size*8))-1
        high=regval(key)&~mask if size<4 else 0
        regs[full(key)]=high|(int(value)&mask)
    def scalar(v):return v[0] if isinstance(v,tuple) else v
    def as_signed(v,size):
        top=1<<(8*size-1)
        return ((v+top)%(2*top))-top
    pc=0x4874650; cf=zf=sf=False
    for _ in range(400):
        nxt,op,args=code[pc];regs['rip']=nxt
        if op=='ret':return mem[out]
        if op in ('push','pop') or (op in ('sub','add') and args[0][1]=='rsp'):
            pass  # Callee-save stack traffic has no path to the returned float.
        elif op in ('mov','movaps','movss','movzx','movsx'):
            v=get(args[1]);put(args[0],as_signed(v,args[1][2]) if op=='movsx' else v)
        elif op=='lea':put(args[0],address(args[1][1]))
        elif op in ('subps','mulps'):
            a=get(args[0]);b=get(args[1]);put(args[0],tuple(float32(x-y if op=='subps' else x*y) for x,y in zip(a,b,strict=True)))
        elif op=='movshdup':
            v=get(args[1]);put(args[0],(v[1],v[1],v[3],v[3]))
        elif op in ('sqrtss','cvtsi2ss','xorps','andps','addss','subss','mulss'):
            a=scalar(get(args[0]));b=scalar(get(args[1]))
            if op=='sqrtss':v=math.sqrt(b)
            elif op=='cvtsi2ss':v=as_signed(b,args[1][2])
            elif op=='xorps':v=0.0
            elif op=='andps':v=abs(a)
            elif op=='addss':v=a+b
            elif op=='subss':v=a-b
            else:v=a*b
            put(args[0],float32(v))
        elif op=='call':
            if get(args[0])!=0x475c9b0:raise ValueError('unexpected call')
            regs['rax']=helper&0xffffffff
        elif op=='cmove':
            if zf:put(args[0],get(args[1]))
        elif op in ('sete','setne'):put(args[0],int(zf if op=='sete' else not zf))
        elif op.startswith('j'):
            take={'jmp':True,'jne':not zf,'je':zf,'ja':not zf and not cf,'jbe':zf or cf,'jae':not cf,'js':sf}[op]
            if take:nxt=get(args[0])
        elif op=='bt':cf=bool(get(args[0])&(1<<get(args[1])))
        elif op=='ucomiss':
            a=scalar(get(args[0]));b=scalar(get(args[1]));zf=a==b;cf=a<b
        elif op=='shl':put(args[0],get(args[0])<<get(args[1]))
        elif op in ('test','and','or','xor','cmp','dec'):
            a=get(args[0]);b=1 if op=='dec' else get(args[1]);mask=(1<<(8*args[0][2]))-1
            if op in ('test','and'):v=a&b
            elif op=='or':v=a|b
            elif op=='xor':v=a^b
            else:v=a-b
            zf=(v&mask)==0;sf=bool(v&((mask+1)>>1));cf=op=='cmp' and (a&mask)<(b&mask)
            if op not in ('cmp','test'):put(args[0],v)
        else:raise ValueError((hex(pc),op))
        pc=nxt
    raise ValueError('unexpected loop')
