# File formats

Hardware: Renesas R-Car M1A (SH-4A), Windows Embedded Compact 7. All numbers are little-endian. Offsets are for platform 2.003000.

## PS140PLT.PRG: platform image

A 0x200-byte header followed by a Windows CE ROM image (`ECEC` at 0x40 of the image).

| Offset | Content |
|---|---|
| 0x00 | magic `0xA55A5AA5` |
| 0x04, 0x08 | image length, sum of all its 32-bit words |
| 0x88, 0x8C | the same two values again |
| 0x1FC | sum of the header words before it |

There are 71 data files in the ROM image. Large ones are compressed with LZX in independent 4 KB blocks, so only
changed blocks have to be compressed again. A new file must fit into its old place. `layoutCreators.dat` became 1,559 bytes too
large, but the text database in front of it had shrunk, so it now starts a little earlier.

## PS140PLT.VER and PS140APL.VER: manifests

Same magic. 0x08 is the version, 0x0C the volume number (2). The last four bytes are the CRC-32 of everything before them.

| File | Offset | Content |
|---|---|---|
| PLT | 0x18 | image length and word sum, as in the PRG header |
| PLT | 0xB0 | length and CRC-32 of the whole PRG |
| APL | 0x7C8 | length and CRC-32 of `image.iarc` |

These are checksums against damage. There is no signature on this path.

## initDB.dat: texts

UTF-16 texts, each ending in 0, unused space filled with `FF FF`. The number at offset 8 says where the texts start. Other tables
point to them, so texts are overwritten where they are and padded with zeros.

## image.iarc: pictures

Eleven 32-bit header fields, counted from 0; field 5 is the offset of the index, field 6 its size, field 7 the offset of the names, field 9 the
offset of the data and field 10 its size. Each index record is `type, name offset, data offset, size`. The names are UTF-16.
There are 5,669 records: BMP with 8, 16, 24 or 32 bits, and GIF.

- The second field is the **name**, not a number. Reading it otherwise shifts the names, and you replace the wrong pictures.
- 32-bit BMP files use the fourth byte as transparency, which most programs ignore.
- Data is aligned to 4 bytes. There is no checksum inside the archive.
- New pictures keep the size, format and bit depth of the old ones. GIFs are written without interlacing.
- One exception works on the unit: an animated GIF was replaced by a smaller one (285 x 92 to 100 x 34).

Layouts and programs name a picture either by its **name** or by a **number**. The table for the numbers is in `initDB.dat` at
`0x7378 + 12 * number`: three offsets of names, for three display variants. To find out whether a picture is free, search for both.

## layoutCreators.dat: screen layouts

| Offset | Content |
|---|---|
| 0 | number of layouts (1,283), then `0x4003` |
| 4, 8, 12 | offsets of the layout data, the text pool, and the end of the pool |
| 16 | per layout: number of its name, offset of its data |

- A name number is a position in the text pool, counted in steps of 4 bytes.
- A control starts with its property count, class and name number, followed by four signed 16-bit numbers: **y, x, height, width**.
  They are relative to the parent.
- Classes: 0x64 template used here, 0x68 container, 0x69 stretchable panel, 0x6A touch area, 0x3F2 picture, 0x3FC text, 0x424 animated GIF.
- The top bit of the property count means "visible at the start". The program can show such hidden controls later.
- Controls listed first are drawn on top.
- Layouts are found by name and nothing is checksummed, so new ones can be appended to the end of the file.

## Code changes

| Module | Address | Change |
|---|---|---|
| `HMIManager.exe` | 14 places, listed in `build_platform.py` | `add r3,rN` becomes `add #16,rN` just before the MHz number is printed |
| `NPCommonLib.dll` | 0x417F9C12 (16 bytes), 0x417F9C30 (48 bytes) | time zone and summer-time rule in `GetUserTime` |

Both code sections are stored uncompressed, so they can be changed in place.
