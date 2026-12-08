"""Run MH3U (USA 3DS) code.bin functions in Unicorn."""
import struct,sys
from unicorn import *
from unicorn.arm_const import *
import os
from .region import REGION
CODE=os.environ.get('MH3U_CODE') or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),'rom3g' if REGION=='jp' else 'rom3u','code.bin')   # path of the MH3U USA code.bin (CLI); the GUI hands the bytes over with set_code()
_DATA=None
def set_code(data):
    """Game code (decompressed code.bin of MH3U USA, already verified by tri2u3.rom)."""
    global _DATA
    _DATA=data
def code_bytes():
    global _DATA
    if _DATA is None:
        if not CODE:
            raise RuntimeError('MH3 Ultimate code.bin not set (MH3U_CODE)')
        _DATA=open(CODE,'rb').read()
    return _DATA
HEAP=0x20000000; STACK=0x30000000; STUBRET=0x3F000000
class Emu:
    def __init__(s,stubs=None,trace=False):
        c=code_bytes()
        s.u=u=Uc(UC_ARCH_ARM,UC_MODE_ARM)
        u.mem_map(0x100000,0xD00000)            # text..bss
        u.mem_write(0x100000,c)                 # text, rodata and data are contiguous (file offset + 0x100000)
        u.mem_map(HEAP,0x1000000); u.mem_map(STACK-0x100000,0x100000); u.mem_map(STUBRET,0x10000)
        s.heap=HEAP; s.stubs=stubs or {}; s.calls=[]
        u.hook_add(UC_HOOK_CODE,s._code)
        s.trace=trace
        # enable VFP
        u.reg_write(UC_ARM_REG_C1_C0_2, u.reg_read(UC_ARM_REG_C1_C0_2)|(0xf<<20))
        u.reg_write(UC_ARM_REG_FPEXC,0x40000000)
        u.hook_add(UC_HOOK_MEM_UNMAPPED,s._bad)
    def _bad(s,u,acc,addr,size,val,ud):
        print('UNMAPPED acc=%d addr=%x pc=%x lr=%x'%(acc,addr,u.reg_read(UC_ARM_REG_PC),u.reg_read(UC_ARM_REG_LR))); return False
    def _code(s,u,addr,size,ud):
        if addr in s.stubs:
            r=[u.reg_read(x) for x in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)]
            s.calls.append((addr,r))
            f=s.stubs[addr]; rv=f(s,*r) if callable(f) else f
            if rv is not None: u.reg_write(UC_ARM_REG_R0,rv&0xFFFFFFFF)
            u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    def fake_obj(s,methods):
        '''object whose vtable slots (byte offsets) call python stubs/constants; unknown slots -> return 0'''
        vt=s.alloc(0x400); ob=s.alloc(0x400); s.w32(ob,vt)
        for i in range(0x100):
            fa=STUBRET+0x10+len(s.stubs)*4 if False else None
        s._nf=getattr(s,'_nf',0)
        for off in range(0,0x400,4):
            fa=STUBRET+0x100+s._nf*4; s._nf+=1
            s.stubs[fa]=methods.get(off,0); s.w32(vt+off,fa)
        return ob
    def alloc(s,n,align=0x10):
        s.heap=(s.heap+align-1)&~(align-1); a=s.heap; s.heap+=n; return a
    def w32(s,a,v): s.u.mem_write(a,struct.pack('<I',v&0xFFFFFFFF))
    def r32(s,a): return struct.unpack('<I',s.u.mem_read(a,4))[0]
    def call(s,fn,*args,count=50_000_000):
        u=s.u
        regs=[UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3]
        sp=STACK-0x100
        extra=list(args[4:])
        if extra:
            sp-=4*len(extra)
            for i,v in enumerate(extra): s.w32(sp+4*i,v)
        for r,v in zip(regs,args): u.reg_write(r,v&0xFFFFFFFF)
        u.reg_write(UC_ARM_REG_SP,sp); u.reg_write(UC_ARM_REG_LR,STUBRET)
        u.emu_start(fn,STUBRET,count=count)
        return u.reg_read(UC_ARM_REG_R0)
