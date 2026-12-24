# Building

You need Windows (the scripts use `expand.exe` and the Segoe UI font), Python 3.10 or newer, Git, and about 1 GB of space.

## 1. Your own firmware files

Copy the complete `NAVIVUP` folder of your unit to `factory/NAVIVUP`. It must have 65 files, including
`AVICRZ09/PLATFORM/Fonts`. The projects linked in the [credits](../README.md#credits) explain how owners get this dump.

Keep a second copy somewhere safe. It is your only way back. The scripts only read from `factory/`, and that folder is excluded
from Git. **Do not publish these files; they belong to Pioneer.**

## 2. The other projects

```powershell
git clone https://github.com/EKibort/RZ09 third_party/EKibort-RZ09
git clone https://github.com/alexk838/RZ09 third_party/alexk838-RZ09
git clone https://github.com/Maccony/AVIC-RZ09 third_party/Maccony-AVIC-RZ09
git clone https://github.com/DJAGER47/Pioneer-radio-translator third_party/DJAGER47-Pioneer-radio-translator
git clone https://github.com/KodaSec/wince-decompr third_party/wincedecompr
pip install -r requirements.txt
```

These versions were used. Later ones may give a different result. To get exactly these, run
`git -C third_party/<folder> checkout <commit>`:

| Project | Commit |
|---|---|
| EKibort/RZ09 | `98f1fcb1e52ce6e46c437db7d33c5f8b13d3f534` |
| alexk838/RZ09 | `c99204334dd0ec814e513433322782b31adcce43` |
| Maccony/AVIC-RZ09 | `d9bd21702d91f2c9e5038d4574fa01b85b70c0da` |
| DJAGER47/Pioneer-radio-translator | `a38ecfb68b5b6f1326d3a50da64f64854c89dd56` |
| KodaSec/wince-decompr | `d08163aeda0dec22dbcc363dabf80606413d119c` |

One of these projects contains Windows programs. They are not needed and nothing here runs them.

## 3. Build

```powershell
python tools/build_all.py
```

It takes about a minute. With the default options and the versions above, the result is **identical to the files that ran on the
real unit**, and the last lines say so. Options for other countries and converters:

| Option | Meaning |
|---|---|
| `--fm-offset 14` | add another number to FM frequencies (default 16) |
| `--no-fm` | leave the frequencies alone |
| `--utc-offset 1` | winter time zone: 0, 1 or 2 (default 2, Cyprus) |
| `--no-clock` | keep Japan time |
| `--no-layout` | keep the factory screen layouts; build your own artwork then, because the radio background expects the new layout |

The finished card is in `build/card`.

## 4. Optional checks

```powershell
python tools/check_unit_decoder.py initDB.dat
python tools/check_unit_decoder.py layoutCreators.dat
python tools/eu_clock.py 2026 2028
python tools/preview.py
```

The first two unpack the new files with the unit's own routine in an interpreter (up to a minute each). The third
compares the patched clock with Python's calendar. The last one draws the radio and Bluetooth screens to `build/preview` and
stops if parts of the Bluetooth screen overlap.

## The steps

| Script | Does |
|---|---|
| `extract.py` | takes the text database, the layouts and a font out of your platform image |
| `build_translation.py` | fills in the English texts; lists all of them in `build/replacements.tsv` |
| `build_layout.py` | moves the radio and Bluetooth elements and adds eight templates |
| `build_platform.py` | puts texts, layouts, radio and clock changes into the image and rebuilds the checksums |
| `build_artwork.py` | draws the new pictures into `image.iarc` |
| `verify_artwork.py` | checks that names, sizes and formats are unchanged (one animation is allowed another size) |
| `build_card.py` | assembles the complete card and checks it against the manifests |

To look around in the firmware: `sh4re.py` (disassembler) and `layouts.py` (screen positions).
