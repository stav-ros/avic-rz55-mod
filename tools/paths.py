"""Folder layout and the exact factory files these tools were written for.

factory/      your own copy of the unit's NAVIVUP folder (or set RZ55_FACTORY); only ever read
third_party/  the repositories listed in docs/building.md
build/        everything the tools produce (or set RZ55_BUILD)
"""
import hashlib
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
FACTORY = pathlib.Path(os.environ.get("RZ55_FACTORY", ROOT / "factory"))
BUILD = pathlib.Path(os.environ.get("RZ55_BUILD", ROOT / "build"))
THIRD_PARTY = ROOT / "third_party"
if str(THIRD_PARTY) not in sys.path:
    sys.path.append(str(THIRD_PARTY))

NAVIVUP = FACTORY / "NAVIVUP"
UNIT = NAVIVUP / "AVICRZ09"  # the RZ55 uses the RZ09 folder name
PRG, PLT_VER = UNIT / "PLATFORM/PS140PLT.PRG", UNIT / "PS140PLT.VER"
IARC, APL_VER = UNIT / "APL/Resource/Mame/image.iarc", UNIT / "PS140APL.VER"

EXTRACTED = BUILD / "extracted"
TRANSLATED = BUILD / "initDB_translated.dat"
LAYOUT = BUILD / "layoutCreators.dat"
PLATFORM = BUILD / "platform"
ARTWORK = BUILD / "image.iarc"
CARD = BUILD / "card"

# Platform 2.003000. The patches use fixed addresses, so any other version must be refused.
FACTORY_SHA256 = {
    PRG: "1946afe3b1719739e6cb8b4413130b299fb06657bdc4de030f0f5151521c680a",
}


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def check_factory():
    for path, wanted in FACTORY_SHA256.items():
        if not path.is_file():
            sys.exit(f"missing: {path}\nCopy your own NAVIVUP folder there or set RZ55_FACTORY.")
        if sha256(path) != wanted:
            sys.exit(f"{path.name} is not platform 2.003000 for the AVIC-RZ55. Stopping: the addresses would be wrong.")
