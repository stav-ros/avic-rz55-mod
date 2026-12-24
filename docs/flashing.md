# Flashing and recovery

Your own risk. Park the car, keep the power steady, and never remove the card or switch off during a write.

## Before you start

- [ ] You have two copies of your factory `NAVIVUP` folder, and all 65 files are there.
- [ ] A second SD card with the **factory** files is ready, or you have the PC next to you.
- [ ] `build_card.py` finished without an error, and you copied the **whole** contents of `build/card` to a FAT32 card.
- [ ] Your `TESTMODE.KEY` is in the root of the card. With it, the unit starts in its service menu, TestMode. The file is
      not part of this project.
- [ ] No other test files are on the card.

**Leave "Volume Change" alone** unless you are repairing the volume number (see below). It always starts at 1, and confirming
that makes the unit refuse its program.

## Part A: platform

1. TestMode > Program forced write > **Platform Write** > SD.
2. Wait for 100 %. Take the card out and switch the power off completely, then on.
3. Check: the menus are English, the clock is right, FM shows the real frequencies, and every radio button reacts.
   On the Bluetooth music screen, try every button too. The backgrounds of both screens, the cassette reels and the colour of the
   progress bar still look wrong, because the new pictures are missing.

If something is wrong, stop here. Put the factory files on the card and run Platform Write again.

## Part B: pictures

![Internal SD and Plat Write has three rows](../images/testmode-forced-write.jpg)

1. TestMode > File Maintenance > `NAND\NX293`. If `PRG.FLG` is there, delete it, switch the power off completely and start TestMode
   again. The write then goes to PRG0 and the factory copy in PRG1 is kept.
2. TestMode > Program forced write > **Internal SD & Plat Write** > SD.
3. Wait until **all three rows** are finished. Take the card out and switch the power off completely, then on.

## When it fails

| You see | Do this |
|---|---|
| 「プログラムがありません」 ("no program") | File Maintenance: copy `PRG.FLG` from the card to `NAND\NX293`, switch the power off completely. The factory program in PRG1 should then start. This only helps if the volume number is right. |
| The same message with PRG1 | The volume number is probably 1. What worked for us: TestMode > Program forced write > Volume Change, **set it to 2**, execute, wait for "Success", card out, power off completely. Untested alternative: delete `NAND\VOLUME.DAT` and paste `VOLUME.DAT` from the card (it holds 2). |
| "System not found" | Start with the `TESTMODE.KEY` card and run Platform Write. |
| A write stops half way | Assume the program folder is now incomplete. Leave the power on, note the row, and compare the card with the full file list. |
| Pasting a file fails | The file already exists. Delete it first, then paste. |
| Back to the original | Factory `NAVIVUP` on the card, then both writes. |

TestMode can also copy its error history to the card. `DRVCLS.LG2` in there names the file a write stopped at.

We could not rule out one risk: the program that runs before Windows CE is not part of the dump, so there is no tested way back from
a unit that does not start at all. That never happened to us.
