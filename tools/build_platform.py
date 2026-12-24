"""Step 4: put texts, radio frequencies, clock and layouts into PS140PLT.PRG and rebuild its checksums.

  python tools/build_platform.py [--fm-offset 16] [--utc-offset 2] [--no-fm] [--no-clock] [--no-layout]

--fm-offset   MHz added to every FM frequency on screen. Use the number of YOUR band converter, or --no-fm without one.
--utc-offset  winter offset of an EU summer-time country: 0 Portugal, 1 Germany, 2 Cyprus. Only 2 has run on a real unit.
"""
import argparse
import struct
import zlib

import numpy as np

import eu_clock
import lzx_ce
import paths
import romimage
import sh4re

# `add r3,rN` (a rounding correction that adds 0 for positive numbers) becomes `add #offset,rN`. rN holds the
# whole-MHz part just before HMIManager.exe formats the text. The tuner value, the presets, the limits and the
# digit after the point are not touched. The AM code paths are separate.
FM_SITES = {  # address: (register, where it is shown)
    0x39F46C: (7, "InfoBar"),
    0x3D738A: (7, "PsideMap buttons, user"), 0x3D7924: (7, "PsideMap buttons, area"),
    0x3D8534: (7, "PsideMap, area"), 0x3D940E: (7, "PsideMap, user"),
    0x510C8A: (7, "UserPresetList buttons"), 0x51313A: (7, "UserPresetList"),
    0x513E0C: (7, "AreaPresetList buttons"), 0x5160C4: (7, "AreaPresetList"),
    0x5F66CA: (7, "SrcPlate, area"), 0x5F7400: (7, "SrcPlate, user"),
    0x60AD00: (7, "InterScrnInfo buttons, user"), 0x60B4C4: (7, "InterScrnInfo buttons, area"),
    0x60C0B2: (9, "InterScrnInfo small preset"),
}


def code_section(rom, module):
    """(offset in the ROM image, size, address) of a module's code; it must be stored uncompressed."""
    _, _, o32 = sh4re.ENTRIES[module]
    vsize, _, _, dataptr, address, flags = struct.unpack_from("<6I", rom, o32)
    assert not flags & 0x2000, "code section is compressed"
    return dataptr - romimage.rom_base(rom), vsize, address


def recompress(packed, old, new):
    """Compress only the 4 KB blocks that changed; the others keep the factory bytes."""
    _, blocks = lzx_ce.split_blocks(bytes(packed))
    block = lambda data, k: data[4096 * k:4096 * (k + 1)]
    result, changed = [], 0
    for k in range(-(-len(new) // 4096)):
        if k < len(blocks) and block(new, k) == block(old, k):
            result.append(blocks[k])
        else:
            result.append(lzx_ce.make_block(block(new, k)))
            changed += 1
    print(f"  {changed} of {len(result)} blocks recompressed")
    return lzx_ce.join_blocks(len(new), result)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fm-offset", type=int, default=16)
    parser.add_argument("--utc-offset", type=int, default=2, choices=(0, 1, 2))
    for part in ("fm", "clock", "layout"):
        parser.add_argument(f"--no-{part}", action="store_true")
    options = parser.parse_args()
    if not 0 <= options.fm_offset <= 127:
        parser.error("--fm-offset must be 0 to 127")

    paths.check_factory()
    factory, factory_ver = paths.PRG.read_bytes(), paths.PLT_VER.read_bytes()
    head = factory[:romimage.HEADER]
    assert romimage.seal(factory[romimage.HEADER:], head, factory_ver) == (factory, factory_ver), "checksum recipe is wrong"
    print("checksum recipe reproduces the factory files byte for byte")
    rom = bytearray(factory[romimage.HEADER:])
    allowed = []  # byte ranges of the ROM image that may differ from the factory
    table, base = romimage.files(rom), romimage.rom_base(rom)

    print("texts")
    entry, real, stored, text_at = table["initDB.dat"]
    old, new_texts = (paths.EXTRACTED / "initDB.dat").read_bytes(), paths.TRANSLATED.read_bytes()
    packed = recompress(rom[text_at:text_at + stored], old, new_texts)
    assert len(new_texts) == real and len(packed) <= stored, "texts do not fit"
    rom[text_at:text_at + stored] = packed + b"\0" * (stored - len(packed))
    struct.pack_into("<I", rom, entry + 16, len(packed))
    text_end = text_at + len(packed)
    allowed += [(text_at, text_at + stored), (entry + 16, entry + 20)]

    if not options.no_fm:
        at, _, address = code_section(rom, "hmimanager.exe")
        for va, (register, _) in FM_SITES.items():
            spot = at + va - address
            assert struct.unpack_from("<H", rom, spot)[0] == 0x303C | register << 8 | 3 << 4, hex(va)
            struct.pack_into("<H", rom, spot, 0x7000 | register << 8 | options.fm_offset)
            allowed.append((spot, spot + 2))
        print(f"radio: +{options.fm_offset} MHz at {len(FM_SITES)} places")

    if not options.no_clock:
        at, size, address = code_section(rom, "npcommonlib.dll")
        rom[at:at + size] = eu_clock.patch(rom[at:at + size], address, options.utc_offset)
        allowed += [(at + a, at + b) for a, b in eu_clock.sites(address)]
        print(f"clock: UTC+{options.utc_offset} with EU summer time")

    if not options.no_layout:
        print("layouts")
        entry, real, stored, at = table["layoutCreators.dat"]
        old, new_layout = (paths.EXTRACTED / "layoutCreators.dat").read_bytes(), paths.LAYOUT.read_bytes()
        packed, end = recompress(rom[at:at + stored], old, new_layout), at + stored
        # The text database in front of it became smaller, so the layout file may start earlier than before.
        start = at if len(packed) <= stored else (end - len(packed)) // 4 * 4
        assert start >= -(-text_end // 4) * 4, "layouts do not fit"
        assert start == at or not any(rom[text_end:at]), "space in front is not empty"
        rom[start:end] = packed + b"\0" * (end - start - len(packed))
        struct.pack_into("<2I", rom, entry + 12, len(new_layout), len(packed))
        struct.pack_into("<I", rom, entry + 24, start + base)
        allowed += [(start, end), (entry + 12, entry + 28)]
        print(f"  {len(packed)} bytes, slot was {stored}, starts {at - start} bytes earlier")

    prg, ver = romimage.seal(rom, head, factory_ver)

    # Read the finished file back and make sure that nothing else changed.
    again = prg[romimage.HEADER:]
    check = {"initDB.dat": new_texts}
    if not options.no_layout:
        check["layoutCreators.dat"] = new_layout
    for name, wanted in check.items():
        _, real, stored, at = romimage.files(again)[name]
        assert romimage.unpack(again[at:at + stored], real) == wanted, name
    different = np.frombuffer(again, np.uint8) != np.frombuffer(factory[romimage.HEADER:], np.uint8)
    for a, b in allowed:
        different[a:b] = False
    assert len(prg) == len(factory) and not different.any(), "changed bytes outside the intended places"
    print("read back OK; no byte differs from the factory outside the intended places")

    paths.PLATFORM.mkdir(parents=True, exist_ok=True)
    for name, data in (("PS140PLT.PRG", prg), ("PS140PLT.VER", ver)):
        (paths.PLATFORM / name).write_bytes(data)
        print(name, len(data), "crc32", f"{zlib.crc32(data):08x}", "sha256", paths.sha256(paths.PLATFORM / name))


if __name__ == "__main__":
    main()
