"""Step 1: take the three files we need out of your own PS140PLT.PRG. Nothing in it is executed."""
import paths
import romimage

WANTED = ("initDB.dat",                    # every on-screen text, UTF-16
          "layoutCreators.dat",            # every screen layout
          "HiraUDSansPIZhJaKo-W4.ttc")     # the unit's font, only for the PC previews


def main():
    paths.check_factory()
    rom = paths.PRG.read_bytes()[romimage.HEADER:]
    table = romimage.files(rom)
    paths.EXTRACTED.mkdir(parents=True, exist_ok=True)
    for name in WANTED:
        _, real, stored, at = table[name]
        (paths.EXTRACTED / name).write_bytes(romimage.unpack_python(rom[at:at + stored], real))
        print(f"{name}: {stored} -> {real} bytes")


if __name__ == "__main__":
    main()
