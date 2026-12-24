"""PS140PLT.PRG = 0x200-byte header + Windows CE ROM image. File table, unpacking and checksums."""
import array
import struct
import zlib

import lzx_ce
import mscab
import paths  # noqa: F401  (puts third_party on the import path)

HEADER = 0x200


def rom_base(rom):
    """Virtual address of the first byte of the ROM image."""
    return struct.unpack_from("<I", rom, 0x44)[0] - struct.unpack_from("<I", rom, 0x48)[0]


def files(rom):
    """name -> (offset of the FILESentry, real size, stored size, offset of the data)"""
    base, toc = rom_base(rom), struct.unpack_from("<I", rom, 0x48)[0]
    modules, count = struct.unpack_from("<I", rom, toc + 16)[0], struct.unpack_from("<I", rom, toc + 48)[0]
    table = {}
    for i in range(count):
        entry = toc + 84 + modules * 32 + i * 28
        real, stored, name, load = struct.unpack_from("<4I", rom, entry + 12)
        name -= base
        table[bytes(rom[name:rom.find(b"\0", name)]).decode("latin1")] = (entry, real, stored, load - base)
    return table


def unpack(raw, real):
    """Decode a compressed ROM file with Microsoft's own LZX decoder (expand.exe, Windows only)."""
    total, blocks = lzx_ce.split_blocks(bytes(raw))
    assert total == real
    return b"".join(mscab.decode([(b[16:], struct.unpack_from("<I", b, 4)[0]) for b in blocks]))


def unpack_python(raw, real):
    """The same with the wincedecompr project; used for the first extraction."""
    from wincedecompr.wincedecompr import CEDecompressROM
    if len(raw) == real:
        return bytes(raw)
    buffer = bytearray(real + 4096)
    assert CEDecompressROM(bytes(raw), len(raw), buffer, real, 0, 1, 4096) == real
    return bytes(buffer[:real])


def checksum(data):
    """Sum of little-endian 32-bit words, modulo 2^32."""
    words = array.array("I")
    words.frombytes(bytes(data))
    return sum(words) & 0xFFFFFFFF


def seal(rom, header, ver):
    """Return (PRG, VER) with every length, sum and CRC rebuilt for this ROM image."""
    total = checksum(rom)
    header, ver = bytearray(header), bytearray(ver)
    struct.pack_into("<II", header, 4, len(rom), total)
    struct.pack_into("<II", header, 136, len(rom), total)
    struct.pack_into("<I", header, 0x1FC, checksum(header[:0x1FC]))
    prg = bytes(header) + bytes(rom)
    struct.pack_into("<II", ver, 0x18, len(rom), total)
    struct.pack_into("<II", ver, 0xB0, len(prg), zlib.crc32(prg))
    struct.pack_into("<I", ver, len(ver) - 4, zlib.crc32(bytes(ver[:-4])))
    return prg, bytes(ver)
