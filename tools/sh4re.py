"""Static SH-4 disassembly of modules inside PS140PLT.PRG. Nothing from the ROM is executed.

  python tools/sh4re.py exports <module> [substring]
  python tools/sh4re.py func <module> <export substring | 0xaddress> [...]
  python tools/sh4re.py refs <module> <substring>      functions whose literals or calls mention it
"""
import pathlib
import struct
import sys

import capstone

import paths
from wincedecompr.wincedecompr import CEDecompressROM

ROM = paths.PRG.read_bytes()[0x200:]
TOC = struct.unpack_from("<I", ROM, 0x48)[0]
BASE = struct.unpack_from("<I", ROM, 0x44)[0] - TOC
NUMMODS = struct.unpack_from("<I", ROM, TOC + 16)[0]
MD = capstone.Cs(capstone.CS_ARCH_SH, capstone.CS_MODE_SH4A | capstone.CS_MODE_SHFPU | capstone.CS_MODE_LITTLE_ENDIAN)


def rom_entries():
    for index in range(NUMMODS):
        name_va, e32_va, o32_va = struct.unpack_from("<3I", ROM, TOC + 84 + index * 32 + 16)
        start = name_va - BASE
        name = ROM[start: ROM.find(b"\0", start)].decode("latin-1")
        yield pathlib.PureWindowsPath(name).name, e32_va - BASE, o32_va - BASE


ENTRIES = {name.lower(): (name, e32, o32) for name, e32, o32 in rom_entries()}
CACHE = {}


class Module:
    def __init__(self, name):
        self.name, e32, o32 = ENTRIES[name.lower()]
        count = struct.unpack_from("<H", ROM, e32)[0]
        # In this ROM a timestamp sits at +32, so the directory table starts at +36.
        self.units = [struct.unpack_from("<2I", ROM, e32 + 36 + 8 * i) for i in range(9)]
        self.sections = []
        for j in range(count):
            vsize, rva, psize, dataptr, address, flags = struct.unpack_from("<6I", ROM, o32 + j * 24)
            stored = min(vsize, psize)
            data = ROM[dataptr - BASE: dataptr - BASE + stored] if stored else b""
            if flags & 0x2000 and stored and stored != vsize:
                buffer = bytearray(vsize + 4096)
                length = CEDecompressROM(data, stored, buffer, vsize, 0, 1, 4096)
                data = bytes(buffer[:length])
            self.sections.append((rva, address, vsize, data.ljust(vsize, b"\0")))
        self.exports, self.by_ordinal = {}, {}
        self._read_exports()
        self.imports = None

    def rva_bytes(self, rva, size):
        for start, _, vsize, data in self.sections:
            if start <= rva < start + vsize:
                return data[rva - start: rva - start + size]
        return b""

    def rva_address(self, rva):
        for start, address, vsize, _ in self.sections:
            if start <= rva < start + vsize:
                return address + rva - start
        return None

    def read(self, address, size):
        for _, start, vsize, data in self.sections:
            if start <= address < start + vsize:
                return data[address - start: address - start + size]
        return b""

    def u32(self, address):
        raw = self.read(address, 4)
        return struct.unpack("<I", raw)[0] if len(raw) == 4 else None

    def cstr(self, rva):
        raw = self.rva_bytes(rva, 600)
        return raw.split(b"\0")[0].decode("latin-1")

    def _read_exports(self):
        rva, size = self.units[0]
        if not size:
            return
        head = struct.unpack("<IIHHIIIIIII", self.rva_bytes(rva, 40))
        base, nfunc, nnames, funcs, names, ordinals = head[5], head[6], head[7], head[8], head[9], head[10]
        labels = {}
        for i in range(nnames):
            index = struct.unpack("<H", self.rva_bytes(ordinals + 2 * i, 2))[0]
            labels[index] = self.cstr(struct.unpack("<I", self.rva_bytes(names + 4 * i, 4))[0])
        for index in range(nfunc):
            target = struct.unpack("<I", self.rva_bytes(funcs + 4 * index, 4))[0]
            label = labels.get(index, f"ord{index + base}")
            address = self.rva_address(target)
            if address:
                self.exports[address] = label
                self.by_ordinal[index + base] = label

    def import_slots(self):
        if self.imports is None:
            self.imports = {}
            rva, size = self.units[1]
            for at in range(rva, rva + size, 20):
                lookup, _, _, name_rva, iat = struct.unpack("<5I", self.rva_bytes(at, 20).ljust(20, b"\0"))
                if not name_rva:
                    break
                dll = self.cstr(name_rva)
                other = module(dll) if dll.lower() in ENTRIES else None
                i = 0
                while True:
                    raw = self.rva_bytes((lookup or iat) + 4 * i, 4)
                    value = struct.unpack("<I", raw)[0] if len(raw) == 4 else 0
                    if not value:
                        break
                    if value & 0x80000000:
                        ordinal = value & 0xFFFF
                        label = other.by_ordinal.get(ordinal, f"ord{ordinal}") if other else f"ord{ordinal}"
                    else:
                        label = self.cstr(value + 2)
                    self.imports[self.rva_address(iat + 4 * i)] = f"{dll}!{label}"
                    i += 1
        return self.imports

    def functions(self):
        rva, size = self.units[3]
        table = self.rva_bytes(rva, size)
        found = {}
        for at in range(0, len(table) - 7, 8):
            start, packed = struct.unpack_from("<2I", table, at)
            if start:
                found[start] = ((packed >> 8) & 0x3FFFFF) * (4 if packed & 0x40000000 else 2)
        return found

    def thunk_target(self, address):
        """Import stub: mov.l @(disp,pc),r0 ; mov.l @r0,r0 ; jmp @r0."""
        raw = self.read(address, 6)
        if len(raw) == 6:
            a, b, c = struct.unpack("<3H", raw)
            if a & 0xFF00 == 0xD000 and b == 0x6002 and c == 0x402B:
                slot = self.u32(((address + 4) & ~3) + (a & 0xFF) * 4)
                return self.import_slots().get(slot)
        return None

    def text(self, address):
        raw = self.read(address, 160)
        if len(raw) < 8:
            return None
        wide = []
        for i in range(0, len(raw) - 1, 2):
            code = raw[i] | raw[i + 1] << 8
            if not (32 <= code < 127 or code in (9, 10, 13) or 0x3000 <= code < 0x9FFF or 0xFF00 <= code < 0xFFEF):
                break
            wide.append(chr(code))
        if len(wide) >= 3 and (all(ord(c) < 128 for c in wide) or any(0x3040 <= ord(c) < 0x30FF for c in wide)):
            return 'L"' + "".join(wide).replace("\n", "\\n") + '"'
        narrow = raw.split(b"\0")[0]
        if len(narrow) >= 3 and all(32 <= c < 127 or c in (9, 10, 13) for c in narrow):
            return '"' + narrow.decode().replace("\n", "\\n") + '"'
        return None

    def describe(self, value):
        if value in self.exports:
            return self.exports[value]
        slots = self.import_slots()
        if value in slots:
            return "[iat] " + slots[value]
        return self.thunk_target(value) or self.text(value) or f"{value:#x}"

    def listing(self, start, length):
        registers, lines = {}, []
        raw = self.read(start, length)
        pools = set()
        for offset in range(0, len(raw) - 1, 2):
            address = start + offset
            if address in pools:
                continue
            word = raw[offset] | raw[offset + 1] << 8
            decoded = next(MD.disasm(raw[offset: offset + 2], address), None)
            text = f"{decoded.mnemonic} {decoded.op_str}" if decoded else f".word {word:#06x}"
            note, top, n, m = "", word >> 12, (word >> 8) & 15, (word >> 4) & 15
            if top == 0xD:
                pool = ((address + 4) & ~3) + (word & 0xFF) * 4
                pools.update((pool, pool + 2))
                value = self.u32(pool)
                if value is not None:
                    registers[n] = value
                    note = self.describe(value)
                    text = f"mov.l ={value:#x}, r{n}"
            elif top == 0x9:
                pool = address + 4 + (word & 0xFF) * 2
                pools.add(pool)
                value = struct.unpack("<h", self.read(pool, 2))[0]
                registers.pop(n, None)
                text = f"mov.w ={value:#x}, r{n}"
            elif top == 0xB:
                disp = (word & 0xFFF) - (0x1000 if word & 0x800 else 0)
                note = self.describe(address + 4 + disp * 2)
            elif word & 0xF0FF in (0x400B, 0x402B):
                note = self.describe(registers[n]) if n in registers else "indirect"
            elif word & 0xF00F == 0x6003:
                if m in registers:
                    registers[n] = registers[m]
                else:
                    registers.pop(n, None)
            elif word & 0xF00F == 0x6002 and m in registers and registers[m] in self.import_slots():
                registers[n] = registers[m]
            elif top in (0x5, 0x6, 0x7, 0xE):
                registers.pop(n, None)
            lines.append(f"{address:08x}  {text:<30}{'; ' + note if note else ''}")
        return lines


def module(name):
    key = name.lower()
    if key not in CACHE:
        CACHE[key] = Module(key)
    return CACHE[key]


def main():
    command, target, rest = sys.argv[1], module(sys.argv[2]), sys.argv[3:]
    sizes = target.functions()
    if command == "exports":
        for address, name in sorted(target.exports.items()):
            if not rest or rest[0].lower() in name.lower():
                print(f"{address:08x} {sizes.get(address, 0):6d}  {name}")
    elif command == "func":
        for wanted in rest:
            if wanted.startswith("0x"):
                starts = [int(wanted, 16)]
            else:
                starts = [a for a, n in sorted(target.exports.items()) if wanted in n]
            for start in starts[:6]:
                # Leaf functions have no .pdata entry: run to the next known start.
                later = [a for a in set(sizes) | set(target.exports) if a > start]
                length = sizes.get(start) or min(min(later, default=start + 64) - start, 512)
                print(f"\n== {target.exports.get(start, hex(start))} @ {start:#x}, {length} bytes")
                print("\n".join(target.listing(start, length)))
    elif command == "refs":
        needle = rest[0].lower()
        for start, length in sorted(sizes.items()):
            hits = [line for line in target.listing(start, length) if ";" in line and needle in line.split(";", 1)[1].lower()]
            if hits:
                print(f"\n== {target.exports.get(start, 'sub')} @ {start:#x} ({length} bytes)")
                print("\n".join(hits[:8]))


if __name__ == "__main__":
    main()
