"""Unpack a file of the finished image with the unit's own decompression routine, run in the interpreter.

  python tools/check_unit_decoder.py initDB.dat
  python tools/check_unit_decoder.py layoutCreators.dat

expand.exe accepting our compressed blocks does not prove that Windows CE will. This does: it interprets the routine at
0x884b183c of kernel.dll on the new data and compares every byte.
"""
import sys
import time

import paths
import romimage
import sh4emu
import sh4re

DECOMPRESS = 0x884B183C
ALLOCATE, FREE = 0x884B7CF0, 0x884B7CFC
SOURCE, OUTPUT, HEAP = sh4emu.RAM, sh4emu.RAM + (8 << 20), sh4emu.RAM + (16 << 20)
GUARD = b"\xa5" * 4096


def machine():
    m = sh4emu.Machine()
    for index, (_, address, _, data) in enumerate(sh4re.module("kernel.dll").sections):
        m.map(address, data, writable=index > 0)
    state = {"next": HEAP, "live": {}}

    def allocate(cpu):
        size, pointer = cpu.r[4], state["next"]
        state["next"] = (pointer + size + 31) & ~15
        if state["next"] > HEAP + (8 << 20):
            raise sh4emu.EmuError("emulated heap exhausted")
        cpu.ram[pointer - sh4emu.RAM:pointer - sh4emu.RAM + size] = b"\xcd" * size
        state["live"][pointer] = size
        return pointer

    def free(cpu):
        if state["live"].pop(cpu.r[4], None) is None:
            raise sh4emu.EmuError(f"free of unknown pointer {cpu.r[4]:#x}")
        if not state["live"]:
            state["next"] = HEAP
        return 0

    m.hooks.update({ALLOCATE: allocate, FREE: free})
    return m, state


def main():
    name = sys.argv[1]
    expected = {"initDB.dat": paths.TRANSLATED, "layoutCreators.dat": paths.LAYOUT}[name].read_bytes()
    rom = (paths.PLATFORM / "PS140PLT.PRG").read_bytes()[romimage.HEADER:]
    _, real, stored, at = romimage.files(rom)[name]
    m, state = machine()
    out = OUTPUT - sh4emu.RAM
    m.ram[:stored] = rom[at:at + stored]
    m.ram[out + real:out + real + len(GUARD)] = GUARD
    started = time.time()
    # (source, source length, destination, destination length, skip, step, page size)
    result = m.call(DECOMPRESS, [SOURCE, stored, OUTPUT, real], stack=[0, 1, 4096])
    assert result == real, "wrong length"
    assert bytes(m.ram[out:out + real]) == expected, "wrong content"
    assert bytes(m.ram[out + real:out + real + len(GUARD)]) == GUARD, "wrote past the end"
    assert not state["live"], "memory not freed"
    print(f"OK: {name}, {stored} -> {real} bytes, {m.executed:,} instructions, {time.time() - started:.0f} s")


if __name__ == "__main__":
    main()
