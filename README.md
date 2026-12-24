# English, European-friendly firmware mod for the Pioneer Carrozzeria AVIC-RZ55

The AVIC-RZ55 is a 2015 car navigation unit made for Japan only. This project makes one usable in Cyprus:

- **English menus**: 3,203 of 3,459 Japanese texts replaced (92.6 %)
- **Real European FM frequencies on screen**, for a car with a Japanese band converter (+16 MHz)
- **Local time** instead of Japan time, with automatic summer time
- **New look**: 580 of 5,669 pictures redrawn as flat pixel art
- **Rearranged radio screen**: large station card and six preset cards instead of a list
- **Rearranged Bluetooth music screen**: cassette with turning reels, a progress bar like in old role-playing games, large player buttons

It ran on a real unit on 24 December 2026. The original Japanese system stays recoverable.

| Earlier version | Later version |
|---|---|
| ![Radio before: list of presets, clock seven hours ahead, frequencies above 100 cut off](images/radio-before.jpg) | ![Radio after: station card and preset grid, correct time and complete frequencies](images/radio-after.jpg) |
| Factory layout, Japan time (seven hours ahead), and "102.3MHz" cut to "102.3M" by our first radio patch | Current look: Cyprus time, complete frequencies, new layout |
| ![AV menu with the factory icons](images/av-menu-before.jpg) | ![AV menu with the first new icon set](images/av-menu-reskin1.jpg) |
| English texts, factory pictures, title still Japanese | First new icon set (the current one is more pixelated, see below) |

**We have no photo of the untouched Japanese screens.** The radio picture on the left already has the English texts, the first
icon set and the +16 MHz patch; the factory screen would show 86.3MHz there.

Of the current look, only the radio screen was photographed. The picture below was **drawn on a PC** from the finished
artwork to show the style of the other screens. Some details differ on the unit: some of its labels are shorter (VIE, PHON), and
the traffic (TJ) and favourites (FAV) buttons have icons that are missing here. The [NAVI menu photo](images/navi-menu-reskin1.jpg) is from the first icon set.

![PC preview of the radio, Bluetooth, AV menu and NAVI menu screens](images/preview-current-style.png)

The Bluetooth music screen, also drawn on a PC, from the files that run on the unit (the song is made up):

![Bluetooth music screen with a cassette, a filling sunset-coloured bar and large player buttons](images/bluetooth-preview.gif)

## Read this first

- **This can break your unit.** We lost the navigation program for most of a day. Read [what went wrong](docs/story.md) first.
- **No Pioneer files are included**, only scripts that change your own copy. You need a complete dump of your own unit.
- **Only the AVIC-RZ55 with platform 2.003000 is supported.** The scripts refuse any other `PS140PLT.PRG`.
- It does not touch map data, map licences, update keys or device authentication, and does not help with those.
- Tested on **one** unit. Nothing here comes from or is approved by Pioneer.

## Documents

| | |
|---|---|
| [What worked, what didn't, and our mistakes](docs/story.md) | the honest history |
| [Quirks of this unit](docs/quirks.md) | Japan time, the FM converter, the two program copies, the volume number |
| [Building](docs/building.md) | from your own dump to a finished SD card folder |
| [Flashing and recovery](docs/flashing.md) | order of steps, checks, what to do when it fails |
| [File formats](docs/formats.md) | firmware image, manifests, texts, pictures, screen layouts |

## Known leftovers

- 256 texts are still Japanese, and some labels are odd because English had to fit the Japanese length:
  BND (band), LST (list), DSCN (disconnect), PHON (phone), VIE (view), TRAF (traffic).
- Preset frequencies sit at the right edge of their cards. The unit aligns them right.
- The small traffic (TJ) and favourites (FAV) icons at the bottom of the radio and Bluetooth screens still have the old look.
- The cassette reels also turn while the music is paused. An animated picture cannot know the player's state.
- No album art over Bluetooth: the unit's Bluetooth profile (AVRCP 1.4) does not carry pictures.
- Map graphics are unchanged.
- Only the visible clock was corrected. Arrival times in the navigation may still be Japan time; this is unchecked.
- No Cyprus map. See [what didn't work](docs/story.md#what-did-not-work).

## Credits

The English texts are mostly the work of the AVIC-RZ09 community:
[EKibort/RZ09](https://github.com/EKibort/RZ09), [alexk838/RZ09](https://github.com/alexk838/RZ09),
[Maccony/AVIC-RZ09](https://github.com/Maccony/AVIC-RZ09) and
[DJAGER47/Pioneer-radio-translator](https://github.com/DJAGER47/Pioneer-radio-translator).
They have no licence file, so their tables are not copied here; the build reads them from your own clones.
ROM decompression uses [KodaSec/wince-decompr](https://github.com/KodaSec/wince-decompr) (MIT), disassembly uses
[Capstone](https://www.capstone-engine.org/). The analysis, scripts and artwork were made with
[Claude Code](https://claude.com/claude-code).

The scripts and documents in this repository are under the [MIT licence](LICENSE). It does not cover Pioneer's firmware,
fonts, pictures or trademarks. The photos show Pioneer's interface for documentation only.
