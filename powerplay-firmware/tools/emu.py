#!/usr/bin/env python3
"""Minimal Unicorn harness for running individual firmware functions.

Maps the application image at 0x20008000 plus its BSS/stack region, lets callers
stub out functions by address, and runs a function until it returns.
"""
import struct
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UcError
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                               UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_CPSR,
                               UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC)

BASE = 0x20008000
RAM_END = 0x20800000          # covers image, BSS, stacks, TTB (8 MiB window)
RIU = 0x1F000000              # MStar register space, mapped as plain RAM for logging
RET_MAGIC = 0x20700000        # return sentinel inside the RAM window
STACK_TOP = 0x206F0000

class Emu:
    def __init__(self, app, extra_code=None, extra_base=None):
        """app: path to an application image, or its bytes."""
        self.app = app if isinstance(app, (bytes, bytearray)) else open(app, 'rb').read()
        uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        uc.mem_map(BASE & ~0xFFFFF, RAM_END - (BASE & ~0xFFFFF))
        uc.mem_map(RIU, 0x400000)
        uc.mem_write(BASE, self.app)
        if extra_code:
            uc.mem_write(extra_base, extra_code)
        # enable VFP/NEON
        uc.reg_write(UC_ARM_REG_C1_C0_2, uc.reg_read(UC_ARM_REG_C1_C0_2) | (0xF << 20))
        uc.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
        self.uc = uc
        self.stubs = {}
        self.calls = []
        self.min_sp = STACK_TOP
        uc.hook_add(UC_HOOK_CODE, self._hook)

    def stub(self, addr, fn):
        """fn(emu) -> return value (int) placed in r0; runs instead of the function.

        The function's first instruction is overwritten with `bx lr`, so the return
        is executed natively. Changing PC from inside a code hook is not reliable in
        Unicorn once translation blocks are chained."""
        self.stubs[addr] = fn
        self.uc.mem_write(addr, struct.pack('<I', 0xE12FFF1E))

    def _hook(self, uc, addr, size, _):
        sp = uc.reg_read(UC_ARM_REG_SP)
        if sp < self.min_sp:
            self.min_sp = sp
        if addr in self.stubs:
            r = self.stubs[addr](self)
            self.calls.append(addr)
            if r is not None:
                uc.reg_write(UC_ARM_REG_R0, r & 0xFFFFFFFF)

    def arg(self, i):
        regs = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]
        if i < 4:
            return self.uc.reg_read(regs[i])
        sp = self.uc.reg_read(UC_ARM_REG_SP)
        return struct.unpack('<I', self.uc.mem_read(sp + 4 * (i - 4), 4))[0]

    def call(self, addr, *args, thumb=False, max_insns=50_000_000, until=None):
        """Run from addr until it returns (or until the address `until` is reached)."""
        uc = self.uc
        regs = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]
        sp = STACK_TOP
        extra = list(args[4:])
        sp -= 4 * len(extra)
        for i, v in enumerate(extra):
            uc.mem_write(sp + 4 * i, struct.pack('<I', v & 0xFFFFFFFF))
        for r, v in zip(regs, args[:4]):
            uc.reg_write(r, v & 0xFFFFFFFF)
        uc.reg_write(UC_ARM_REG_SP, sp)
        uc.reg_write(UC_ARM_REG_LR, RET_MAGIC)
        self.min_sp = sp
        start = addr | (1 if thumb else 0)
        uc.emu_start(start, until or RET_MAGIC, count=max_insns)
        return uc.reg_read(UC_ARM_REG_R0)

    def cstr(self, a, n=256):
        b = self.read(a, n)
        return b.split(b'\0', 1)[0]

    def r32(self, a):
        return struct.unpack('<I', self.uc.mem_read(a, 4))[0]

    def read(self, a, n):
        return bytes(self.uc.mem_read(a, n))

    def write(self, a, b):
        self.uc.mem_write(a, b)
