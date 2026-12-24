"""Minimal SH-4 (little-endian) interpreter for running one firmware routine in isolation.

Firmware code is only interpreted: it can read and write the emulator's own byte arrays and
nothing else. Anything unexpected (unknown opcode, unmapped or misaligned access, trap)
raises EmuError.
"""
import struct

M32 = 0xFFFFFFFF
SENTINEL = 0xFFFFFFF0
RAM = 0x10000000
RAM_SIZE = 32 << 20


class EmuError(Exception):
    pass


def s8(v):
    return v - 0x100 if v & 0x80 else v


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def s32(v):
    return v - 0x100000000 if v & 0x80000000 else v


class Machine:
    def __init__(self):
        self.ram = bytearray(RAM_SIZE)
        self.regions = [(RAM, RAM + RAM_SIZE, self.ram, True)]
        self.r = [0] * 16
        self.t = self.q = self.m = 0
        self.pr = self.mach = self.macl = self.gbr = 0
        self.cache = {}
        self.hooks = {}
        self.executed = 0

    def map(self, address, data, writable):
        self.regions.append((address, address + len(data), bytearray(data), writable))

    # memory -------------------------------------------------------------
    def find(self, address, size, write):
        if address & (size - 1):
            raise EmuError(f"misaligned {size}-byte access at {address:#010x}")
        for low, high, data, writable in self.regions:
            if low <= address and address + size <= high:
                if write and not writable:
                    raise EmuError(f"write to read-only memory at {address:#010x}")
                return data, address - low
        raise EmuError(f"unmapped access at {address:#010x}")

    def rb(self, a):
        d, o = self.find(a, 1, False)
        return d[o]

    def rw(self, a):
        d, o = self.find(a, 2, False)
        return d[o] | d[o + 1] << 8

    def rl(self, a):
        d, o = self.find(a, 4, False)
        return struct.unpack_from("<I", d, o)[0]

    def wb(self, a, v):
        d, o = self.find(a, 1, True)
        d[o] = v & 0xFF

    def ww(self, a, v):
        d, o = self.find(a, 2, True)
        struct.pack_into("<H", d, o, v & 0xFFFF)

    def wl(self, a, v):
        d, o = self.find(a, 4, True)
        struct.pack_into("<I", d, o, v & M32)

    # execution ----------------------------------------------------------
    def call(self, address, args, stack=(), limit=2_000_000_000):
        r = self.r
        r[:] = [0] * 16
        r[4:4 + len(args)] = [a & M32 for a in args]
        r[15] = RAM + RAM_SIZE - 0x1000
        for i, value in enumerate(stack):
            self.wl(r[15] + 16 + 4 * i, value)
        self.pr = SENTINEL
        cache, hooks, pc, count = self.cache, self.hooks, address, 0
        try:
            while pc != SENTINEL:
                entry = cache.get(pc)
                if entry is None:
                    if pc in hooks:
                        r[0] = hooks[pc](self) & M32
                        pc = self.pr
                        continue
                    entry = cache[pc] = self.decode(pc)
                kind, fn = entry
                count += 1
                if kind == 0:
                    fn()
                    pc += 2
                    continue
                target = fn()
                if kind == 1:  # delayed branch: run the slot, then go
                    slot = cache.get(pc + 2) or cache.setdefault(pc + 2, self.decode(pc + 2))
                    if slot[0]:
                        raise EmuError("branch in delay slot")
                    slot[1]()
                    count += 1
                    pc = pc + 4 if target is None else target
                else:
                    pc = pc + 2 if target is None else target
                if count > limit:
                    raise EmuError("instruction limit reached")
        except EmuError as error:
            raise EmuError(f"{error} (pc {pc:#010x}, pr {self.pr:#010x})") from None
        finally:
            self.executed += count
        return r[0]

    # decoding -----------------------------------------------------------
    def decode(self, pc):
        op = self.rw(pc)
        top, n, m, low = op >> 12, (op >> 8) & 15, (op >> 4) & 15, op & 15
        imm, r, s = op & 0xFF, self.r, self
        rb, rw, rl, wb, ww, wl = self.rb, self.rw, self.rl, self.wb, self.ww, self.wl

        def seq(f):
            return (0, f)

        def setr(value_fn):
            def f():
                r[n] = value_fn() & M32
            return (0, f)

        def sett(cond_fn):
            def f():
                s.t = 1 if cond_fn() else 0
            return (0, f)

        def bad():
            raise EmuError(f"unimplemented opcode {op:#06x} at {pc:#010x}")

        if top == 0x0:
            if low == 4:
                return seq(lambda: wb((r[n] + r[0]) & M32, r[m]))
            if low == 5:
                return seq(lambda: ww((r[n] + r[0]) & M32, r[m]))
            if low == 6:
                return seq(lambda: wl((r[n] + r[0]) & M32, r[m]))
            if low == 7:
                def f():
                    s.macl = (r[n] * r[m]) & M32
                return seq(f)
            if low == 0xC:
                return setr(lambda: s8(rb((r[m] + r[0]) & M32)))
            if low == 0xD:
                return setr(lambda: s16(rw((r[m] + r[0]) & M32)))
            if low == 0xE:
                return setr(lambda: rl((r[m] + r[0]) & M32))
            code = op & 0xFF
            if op == 0x0009 or code in (0x83, 0x93, 0xA3, 0xB3):
                return seq(lambda: None)
            if op == 0x0008:
                return sett(lambda: 0)
            if op == 0x0018:
                return sett(lambda: 1)
            if op == 0x0019:
                def f():
                    s.m = s.q = s.t = 0
                return seq(f)
            if op == 0x0028:
                def f():
                    s.mach = s.macl = 0
                return seq(f)
            if op == 0x000B:
                return (1, lambda: s.pr)
            if code == 0x29:
                return setr(lambda: s.t)
            if code == 0x0A:
                return setr(lambda: s.mach)
            if code == 0x1A:
                return setr(lambda: s.macl)
            if code == 0x2A:
                return setr(lambda: s.pr)
            if code == 0x12:
                return setr(lambda: s.gbr)
            if code == 0x23:
                return (1, lambda: (pc + 4 + r[n]) & M32)
            if code == 0x03:
                def f():
                    target = (pc + 4 + r[n]) & M32
                    s.pr = pc + 4
                    return target
                return (1, f)
            if code == 0xC3:
                return seq(lambda: wl(r[n], r[0]))
        elif top == 0x1:
            return seq(lambda: wl((r[n] + low * 4) & M32, r[m]))
        elif top == 0x2:
            if low == 0:
                return seq(lambda: wb(r[n], r[m]))
            if low == 1:
                return seq(lambda: ww(r[n], r[m]))
            if low == 2:
                return seq(lambda: wl(r[n], r[m]))
            if low in (4, 5, 6):
                size, store = {4: (1, wb), 5: (2, ww), 6: (4, wl)}[low]
                def f():
                    value = r[m]
                    address = (r[n] - size) & M32
                    store(address, value)
                    r[n] = address
                return seq(f)
            if low == 7:
                def f():
                    s.q, s.m = r[n] >> 31, r[m] >> 31
                    s.t = s.q ^ s.m
                return seq(f)
            if low == 8:
                return sett(lambda: not r[n] & r[m])
            if low == 9:
                return setr(lambda: r[n] & r[m])
            if low == 0xA:
                return setr(lambda: r[n] ^ r[m])
            if low == 0xB:
                return setr(lambda: r[n] | r[m])
            if low == 0xC:
                return sett(lambda: 0 in (r[n] ^ r[m]).to_bytes(4, "little"))
            if low == 0xD:
                return setr(lambda: (r[n] >> 16) | (r[m] << 16))
            if low in (0xE, 0xF):
                ext = (lambda v: v & 0xFFFF) if low == 0xE else (lambda v: s16(v & 0xFFFF))
                def f():
                    s.macl = (ext(r[n]) * ext(r[m])) & M32
                return seq(f)
        elif top == 0x3:
            if low == 0:
                return sett(lambda: r[n] == r[m])
            if low == 2:
                return sett(lambda: r[n] >= r[m])
            if low == 3:
                return sett(lambda: s32(r[n]) >= s32(r[m]))
            if low == 6:
                return sett(lambda: r[n] > r[m])
            if low == 7:
                return sett(lambda: s32(r[n]) > s32(r[m]))
            if low == 4:
                def f():
                    old_q = s.q
                    q = r[n] >> 31
                    value = ((r[n] << 1) | s.t) & M32
                    if old_q == s.m:
                        result = (value - r[m]) & M32
                        carry = result > value
                    else:
                        result = (value + r[m]) & M32
                        carry = result < value
                    r[n] = result
                    s.q = q ^ s.m ^ int(carry)
                    s.t = int(s.q == s.m)
                return seq(f)
            if low in (5, 0xD):
                conv = (lambda v: v) if low == 5 else s32
                def f():
                    product = (conv(r[n]) * conv(r[m])) & 0xFFFFFFFFFFFFFFFF
                    s.mach, s.macl = product >> 32, product & M32
                return seq(f)
            if low == 8:
                return setr(lambda: r[n] - r[m])
            if low == 0xC:
                return setr(lambda: r[n] + r[m])
            if low == 0xA:
                def f():
                    result = r[n] - r[m] - s.t
                    r[n], s.t = result & M32, int(result < 0)
                return seq(f)
            if low == 0xE:
                def f():
                    result = r[n] + r[m] + s.t
                    r[n], s.t = result & M32, int(result > M32)
                return seq(f)
        elif top == 0x4:
            if low == 0xC or low == 0xD:
                arithmetic = low == 0xC
                def f():
                    count, value = r[m], r[n]
                    if not count & 0x80000000:
                        r[n] = (value << (count & 31)) & M32
                        return
                    shift = ((~count) & 31) + 1
                    r[n] = (s32(value) >> shift) & M32 if arithmetic else value >> shift
                return seq(f)
            code = op & 0xFF
            if code in (0x00, 0x20):
                def f():
                    s.t, r[n] = r[n] >> 31, (r[n] << 1) & M32
                return seq(f)
            if code == 0x01:
                def f():
                    s.t, r[n] = r[n] & 1, r[n] >> 1
                return seq(f)
            if code == 0x21:
                def f():
                    s.t, r[n] = r[n] & 1, (s32(r[n]) >> 1) & M32
                return seq(f)
            if code in (0x04, 0x24):
                def f():
                    out = r[n] >> 31
                    r[n] = ((r[n] << 1) | (out if code == 0x04 else s.t)) & M32
                    s.t = out
                return seq(f)
            if code in (0x05, 0x25):
                def f():
                    out = r[n] & 1
                    r[n] = (r[n] >> 1) | ((out if code == 0x05 else s.t) << 31)
                    s.t = out
                return seq(f)
            shifts = {0x08: 2, 0x18: 8, 0x28: 16, 0x09: -2, 0x19: -8, 0x29: -16}
            if code in shifts:
                by = shifts[code]
                return setr((lambda: r[n] << by) if by > 0 else (lambda: r[n] >> -by))
            if code == 0x10:
                def f():
                    r[n] = (r[n] - 1) & M32
                    s.t = int(r[n] == 0)
                return seq(f)
            if code == 0x11:
                return sett(lambda: s32(r[n]) >= 0)
            if code == 0x15:
                return sett(lambda: s32(r[n]) > 0)
            if code == 0x2B:
                return (1, lambda: r[n])
            if code == 0x0B:
                def f():
                    target = r[n]
                    s.pr = pc + 4
                    return target
                return (1, f)
            names = {0x0: "mach", 0x1: "macl", 0x2: "pr", 0x1E: "gbr"}
            if code in (0x02, 0x12, 0x22):
                name = names[code >> 4]
                def f():
                    r[n] = (r[n] - 4) & M32
                    wl(r[n], getattr(s, name))
                return seq(f)
            if code in (0x06, 0x16, 0x26):
                name = names[code >> 4]
                def f():
                    setattr(s, name, rl(r[n]))
                    r[n] = (r[n] + 4) & M32
                return seq(f)
            if code in (0x0A, 0x1A, 0x2A):
                name = names[code >> 4]
                return seq(lambda: setattr(s, name, r[n]))
            if code == 0x1E:
                return seq(lambda: setattr(s, "gbr", r[n]))
        elif top == 0x5:
            return setr(lambda: rl((r[m] + low * 4) & M32))
        elif top == 0x6:
            if low == 0:
                return setr(lambda: s8(rb(r[m])))
            if low == 1:
                return setr(lambda: s16(rw(r[m])))
            if low == 2:
                return setr(lambda: rl(r[m]))
            if low == 3:
                return setr(lambda: r[m])
            if low in (4, 5, 6):
                size, load = {4: (1, lambda a: s8(rb(a))), 5: (2, lambda a: s16(rw(a))), 6: (4, rl)}[low]
                def f():
                    value = load(r[m]) & M32
                    if n != m:
                        r[m] = (r[m] + size) & M32
                    r[n] = value
                return seq(f)
            unary = {
                7: lambda: ~r[m],
                8: lambda: (r[m] & 0xFFFF0000) | (r[m] & 0xFF) << 8 | (r[m] >> 8) & 0xFF,
                9: lambda: (r[m] >> 16) | (r[m] << 16),
                0xB: lambda: -r[m],
                0xC: lambda: r[m] & 0xFF,
                0xD: lambda: r[m] & 0xFFFF,
                0xE: lambda: s8(r[m] & 0xFF),
                0xF: lambda: s16(r[m] & 0xFFFF),
            }
            if low == 0xA:
                def f():
                    result = -r[m] - s.t
                    r[n], s.t = result & M32, int(result < 0)
                return seq(f)
            return setr(unary[low])
        elif top == 0x7:
            return setr(lambda: r[n] + s8(imm))
        elif top == 0x8:
            d4 = op & 15
            if n == 0:
                return seq(lambda: wb((r[m] + d4) & M32, r[0]))
            if n == 1:
                return seq(lambda: ww((r[m] + d4 * 2) & M32, r[0]))
            if n in (4, 5):
                load, scale, sign = (rb, 1, s8) if n == 4 else (rw, 2, s16)
                def f():
                    r[0] = sign(load((r[m] + d4 * scale) & M32)) & M32
                return seq(f)
            if n == 8:
                return sett(lambda: r[0] == s8(imm) & M32)
            if n in (9, 0xB, 0xD, 0xF):
                target = (pc + 4 + s8(imm) * 2) & M32
                wanted = 1 if n in (9, 0xD) else 0
                return (1 if n >= 0xD else 2, lambda: target if s.t == wanted else None)
        elif top == 0x9:
            address = pc + 4 + imm * 2
            return setr(lambda: s16(rw(address)))
        elif top in (0xA, 0xB):
            disp = op & 0xFFF
            target = (pc + 4 + (disp - 0x1000 if disp & 0x800 else disp) * 2) & M32
            if top == 0xA:
                return (1, lambda: target)

            def f():
                s.pr = pc + 4
                return target
            return (1, f)
        elif top == 0xC:
            if n == 0:
                return seq(lambda: wb((s.gbr + imm) & M32, r[0]))
            if n == 1:
                return seq(lambda: ww((s.gbr + imm * 2) & M32, r[0]))
            if n == 2:
                return seq(lambda: wl((s.gbr + imm * 4) & M32, r[0]))
            if n in (4, 5, 6):
                load, scale = {4: (lambda a: s8(rb(a)), 1), 5: (lambda a: s16(rw(a)), 2), 6: (rl, 4)}[n]
                def f():
                    r[0] = load((s.gbr + imm * scale) & M32) & M32
                return seq(f)
            if n == 7:
                value = ((pc + 4) & ~3) + imm * 4
                def f():
                    r[0] = value
                return seq(f)
            if n == 8:
                return sett(lambda: not r[0] & imm)
            if n in (9, 0xA, 0xB):
                combine = {9: int.__and__, 0xA: int.__xor__, 0xB: int.__or__}[n]
                def f():
                    r[0] = combine(r[0], imm)
                return seq(f)
        elif top == 0xD:
            address = ((pc + 4) & ~3) + imm * 4
            return setr(lambda: rl(address))
        elif top == 0xE:
            return setr(lambda: s8(imm))
        return (0, bad)
