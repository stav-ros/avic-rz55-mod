"""Step 6: assemble the complete SD card: every factory file, with four of them replaced.

The card must hold the whole NAVIVUP tree, fonts included. A card with only the changed files makes TestMode stop
half way, after it has already emptied the program folder on the unit.
TESTMODE.KEY is not included in this project; see docs/flashing.md.
"""
import shutil
import struct
import zlib

import paths

RECORD = 0x7C8  # size and CRC-32 of image.iarc in PS140APL.VER


def main():
    paths.check_factory()
    out = paths.CARD / "NAVIVUP"
    shutil.copytree(paths.NAVIVUP, out, dirs_exist_ok=True)
    unit = out / paths.UNIT.name
    factory, artwork, ver = paths.IARC.read_bytes(), paths.ARTWORK.read_bytes(), bytearray(paths.APL_VER.read_bytes())
    assert struct.unpack_from("<II", ver, RECORD) == (len(factory), zlib.crc32(factory)), "unexpected PS140APL.VER"
    assert struct.unpack_from("<I", ver, len(ver) - 4)[0] == zlib.crc32(ver[:-4])
    struct.pack_into("<II", ver, RECORD, len(artwork), zlib.crc32(artwork))
    struct.pack_into("<I", ver, len(ver) - 4, zlib.crc32(ver[:-4]))
    (unit / paths.IARC.relative_to(paths.UNIT)).write_bytes(artwork)
    (unit / "PS140APL.VER").write_bytes(ver)
    shutil.copyfile(paths.PLATFORM / "PS140PLT.PRG", unit / "PLATFORM/PS140PLT.PRG")
    shutil.copyfile(paths.PLATFORM / "PS140PLT.VER", unit / "PS140PLT.VER")
    (paths.CARD / "PRG.FLG").write_bytes(b"")                      # rescue file: selects the second program copy
    (paths.CARD / "VOLUME.DAT").write_bytes(struct.pack("<I", 2))  # rescue file: the right volume number

    # Every file must be listed in a manifest with its real size and CRC.
    manifests = {v.name: v.read_bytes() for v in unit.glob("*.VER")}
    for name, data in manifests.items():
        assert struct.unpack_from("<I", data, len(data) - 4)[0] == zlib.crc32(data[:-4]), name
    changed, count, unlisted = [], 0, []
    for path in sorted(p for p in out.rglob("*") if p.is_file()):
        count += 1
        data, relative = path.read_bytes(), path.relative_to(out)
        if data != (paths.NAVIVUP / relative).read_bytes():
            changed.append(path.name)
        if path.suffix != ".VER" and not any(struct.pack("<II", len(data), zlib.crc32(data)) in m for m in manifests.values()):
            unlisted.append(path.name)
    assert sorted(changed) == ["PS140APL.VER", "PS140PLT.PRG", "PS140PLT.VER", "image.iarc"], changed
    assert unlisted in ([], ["PS140APL.HTM"]), unlisted  # the factory manifests do not list that one either
    assert (unit / "PLATFORM/Fonts").is_dir(), "the Fonts folder is missing from your factory copy"
    print(f"{count} files in {out}; replaced: {', '.join(sorted(changed))}")


if __name__ == "__main__":
    main()
