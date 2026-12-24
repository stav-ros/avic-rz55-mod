# What worked, what didn't, and our mistakes

22 to 24 December 2026, one AVIC-RZ55, one PC, one 1 GB SD card.

## Short version

1. The English translation worked on the first flash.
2. The first attempt to flash new pictures broke the unit: it started, but showed 「プログラムがありません」 ("there is no program").
3. We spent most of a day on wrong explanations. Two small causes were behind it: **missing files on our card** and a
   **wrong volume number**.
4. After that, the pictures, the radio frequencies, the clock and the new layout all worked on their first complete flash. So did
   the Bluetooth screen, which came later.

## What worked

| Change | How | Proof |
|---|---|---|
| English texts | overwrite the texts inside `initDB.dat` in the platform image | on the unit |
| FM frequencies +16 MHz | change 14 instructions in `HMIManager.exe`, display only | on the unit |
| Local time | rewrite part of one function in `NPCommonLib.dll` | simulated for several years, winter time seen on the unit |
| New pictures | replace records in `image.iarc`, same sizes and formats | on the unit |
| Moved buttons, new radio and Bluetooth screens | edit `layoutCreators.dat` and append eight new templates | on the unit |
| Turning cassette reels, coloured progress bar | an animated GIF as an extra control; a new picture for the filling | on the unit |
| Recovery | TestMode, the untouched second program copy, factory files on the SD card | needed and used |

Habits that paid off:

- **Reproduce the factory file first.** Each build starts by rebuilding the original from its parts. If that is not
  identical byte for byte, it stops.
- **List the bytes that may change** and fail if anything else differs.
- **Run the unit's own code on the PC.** A small SH-4 interpreter ran the unit's decompressor on our files, and the patched
  clock function on thousands of dates, before anything was flashed.
- **Flash the platform first, look, then flash the pictures.** Two smaller steps are easier to undo.
- **Read the unit's own logs.** They named the missing file. Guessing never did.

## What did not work

- **Running our own programs from the SD card.** The unit tries to start `\SDCARD\Debug.exe` at every start, but before
  the card is mounted, so it always fails with "file not found". The other hooks look for marker files in internal memory.
- **Adding a map of Cyprus.** Map updates can only change areas the built-in map already knows. New coverage would
  need a new database in an undocumented format. A phone or a separate screen is the practical answer.
- **Phone mirroring.** The firmware mentions "MirrorLink", but means its own screen mode, not the phone standard.
- **Changing the hour in a menu.** The firmware contains the code for a time setting, but we found no menu that leads to it.

## Mistakes along the way

### 1. A card with only the changed files

Our first card for the pictures had 25 files, the factory set has 65. "Internal SD & Plat Write" **empties the program folder
first** and then copies. It stopped at about 2 % because `PLATFORM/Fonts/` was not on the card, and left an
incomplete program behind.

*Lesson: always start from the complete factory folder and replace files in it. A failed write does not mean that nothing was
written.*

### 2. Calling the failure safe

Early notes said that the failed write had not touched the unit. That was wrong, and repeating the write made things worse.

*Lesson: "it crashed early" is not evidence. Look at the memory of the unit before trying again.*

### 3. "Volume Change" is not what it sounds like

![The Volume Change screen always opens at 1](../images/testmode-volume-change.jpg)

After a complete and correct write the unit still said "no program". The reason was the 4-byte file `NAND\VOLUME.DAT`.
It held 1, while all firmware files carry volume number 2. The unit compares them at start and refuses the program without
logging a reason. The Volume Change screen **always opens at [1]**, whatever is stored, so confirming it unchanged writes 1.

Setting it to **2** on the same screen, followed by a complete power-off, brought the unit back.

We do not know which key press had set it to 1. Our own notes had at one point recommended this menu item, because we took it for the
switch between the two program copies.

*Lesson: do not confirm a service menu item until you know what it writes.*

### 4. Confident theories without proof

Before finding the volume number we blamed, in turn, the version numbers, worn-out memory, a missing installation record,
encryption, missing TV files, and the choice of program copy. Each sounded reasonable. None was the cause, and several cost a
trip to the car.

*Lesson: write down which observation would prove a theory wrong, and check that first.*

![The error that took most of a day](../images/no-program.jpg)

### 5. Leftover test files on the card

`TestHostMain.exe` and `UNITTEST.FLG` from an earlier experiment were still on the card during the failing writes. We cannot prove that they
caused anything, but they made the failure harder to understand.

*Lesson: a card for flashing holds the firmware and nothing else.*

### 6. An "unused" picture that was used

The first version in this repository put the radio background into `P24_MN_0003`, because no screen layout names that picture. But the
program chooses it by itself: it is the forest behind the **Eco drive status** screen. The factory picture is
restored now. The two backgrounds use start-up logos of other car models (`P16_MN_0061` and `P16_MN_0057`) instead.

Two replacements we considered first were not free either: they were variants of other pictures, reachable only by number.

*Lesson: "no layout names it" is not "nobody uses it". Search the programs too, and for the picture's number as well as its name.*

### 7. Smaller ones

- Pasting over an existing file in the unit's File Maintenance fails. Delete the old file, then paste.
- We first said that buttons cannot be moved. They can: positions are plain numbers in `layoutCreators.dat`.
- We first looked for the radio text in `Av.exe`. That code only writes log lines; the screen text is made in `HMIManager.exe`.
- After adding 16 MHz, frequencies above 100 lost their "Hz", because the text boxes were made for two digits. Adding a digit
  means checking every box it appears in.
- The PC preview showed the preset frequencies on the left of their cards. The unit aligns them right.
- A check in the clock script compared nothing: the expected bytes were typed wrong and never used. It was found while
  preparing this repository. The patch itself was right, and the script now checks the bytes from the ROM.
