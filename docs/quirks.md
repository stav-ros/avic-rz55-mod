# Quirks of this unit

## The clock only knows Japan

The unit always shows Japan time (UTC+9). In Cyprus that is 7 hours ahead in winter and 6 in summer.
Code for a time setting exists, but we found no menu that opens it on this model.

`NPSystemTime::GetUserTime` in `NPCommonLib.dll` turns the base clock into the time on screen: base time + a user
offset + one hour if a summer-time flag is set. On a Japanese unit both extras are zero. The patch replaces that part with
"minus 7 hours, or minus 6 between the last Sunday of March and the last Sunday of October, changing at 01:00 UTC".

- It fits in the space of the code it replaces, so nothing moves.
- The base clock, GPS and the Japan area setting stay as they are, so other code sees what it expects.
- Many functions in the navigation program read the base clock directly. Arrival times may therefore still be Japan time.
- Portugal (UTC+0) and Germany (UTC+1) can be built with `--utc-offset`. Those two were only simulated.
- If the EU drops summer time, the rule has to be changed.

## The FM converter

Japanese FM starts at 76 MHz and ends below most European stations. Imported cars therefore often get a **band converter**
(also sold as an FM modulator or band expander) between antenna and radio, which moves European stations down into the
Japanese band. The radio then plays the station but shows the wrong number:

| Real station | Converter | Radio tunes to | Factory screen | Patched screen |
|---|---|---|---|---|
| 102.3 MHz | -16 MHz | 86.3 MHz | 86.3MHz | 102.3MHz |

The patch adds 16 to the text only. The tuner, the presets and the seek function still work with the Japanese number.

- **Converters differ.** Compare one known station with the screen and use that difference: `--fm-offset 14`, for example.
- Without a converter, use `--no-fm`. The radio still only tunes the Japanese band; the patch cannot change that.
- We never tried to switch the area setting instead. The unit stayed on Japan throughout, and everything here assumes that.
- Presets nobody has set can now show numbers that do not exist in Europe, such as 115.0 MHz. That is 99.0 + 16.
- AM is not changed.

## Two copies of the program, and a file that selects one

`NAND\NX293\PRG0` and `PRG1` each hold a complete navigation program.

- If the empty file `NAND\NX293\PRG.FLG` **exists**, PRG1 is used. If it is **missing**, PRG0 is used.
- The choice is made when the unit starts, so switch the power off completely after changing it.
- "Internal SD & Plat Write" overwrites **the copy in use**. Delete `PRG.FLG` and restart before writing. PRG0 is then
  overwritten and the factory copy in PRG1 survives as a rescue.

![PRG1 with its original files from 2015](../images/file-maintenance-prg1.jpg)

## The volume number

`NAND\VOLUME.DAT` holds one number and must be **2**, like the firmware files. With 1, both program copies are refused and
the unit says "no program", without a reason in the log. See [mistake 3](story.md#3-volume-change-is-not-what-it-sounds-like).

## Two places to flash

| TestMode item | Writes | Needed for |
|---|---|---|
| Platform Write | operating system, texts, layouts, programs | translation, radio, clock, layout |
| Internal SD & Plat Write | all of the above plus the program folder | pictures (`image.iarc`) |

## Texts must not grow

An English text can use at most as many bytes as the Japanese one it replaces. Japanese is compact, so a two-character word
leaves room for two letters. This is why "Band" became "BND".

## The screen is larger than it looks

Layouts use a canvas of 832 x 483, but only columns 16 to 815 and rows 0 to 479 are visible. Anything placed outside
is a simple way to hide an element.

## Stretched pictures

Pictures whose name ends in `__8x1` are stretched sideways: 8 columns stay fixed on each side and the middle is
repeated. Any detail in the middle becomes a smear, so shading there must be horizontal.

The progress bar follows another rule. The program sets its width, from 0 to 403 pixels. A filling picture **wider** than that is
scaled as a whole, so its colours always span the played part. A narrower one is cut into three pieces instead.

## Animated pictures

The unit plays looping GIFs, for example its "busy" sign. An extra one can be added to a layout. It runs all the time, so our cassette
reels also turn while the music is paused.

## Texts use the unit's fonts

Fonts exist in fixed sizes (`P_FONT_22x26`, `P_FONT_28x32` ...). `P_FONT_32x40` is in the unit's font table although no factory
screen uses it. It works, and is now the large radio frequency.

## Buttons take their touch area with them

The touch area is part of each button's template, so it moves and grows with the button.
The owner reported the rearranged screens working; the edges of each button were not tested one by one.

## Misleading names

- "MirrorLink" is the unit's own screen mode, not the phone standard.
- "Orbis" is the speed camera warning, not a map engine.
- The folder for the RZ55 is called `AVICRZ09`, like the sister model.
- `Data poling error` and `Flash write error` in the logs were present all along. They concern a small backup memory
  and had nothing to do with our failures.
