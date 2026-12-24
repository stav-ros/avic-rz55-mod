"""Draw the radio and Bluetooth screens on the PC from the built artwork, with the unit's own font.

  python tools/preview.py      writes radio.png, bluetooth.png and bluetooth_moving.gif to build/preview

A drawing to judge the look, not an emulator: texts are samples. The Bluetooth positions are read from the built layout file,
which also checks them for overlaps; the radio positions are copied from it. The small
traffic and favourites icons at the bottom are left out, because the unit takes them from a source we have not found.
"""
import io
import struct

from PIL import Image, ImageDraw, ImageFont

import paths
from iarc import Archive

FONT = str(paths.EXTRACTED / "HiraUDSansPIZhJaKo-W4.ttc")
ART = Archive(paths.ARTWORK)
WHITE, DARK = (238, 240, 244), (40, 34, 24)
PRESETS = ["92.4MHz", "93.2MHz", "93.5MHz", "102.3MHz", "102.9MHz", "115.0MHz"]


def picture(name):
    index = next(k for k, n in enumerate(ART.name) if n.rsplit("/", 1)[1].rsplit(".", 1)[0] == name)
    blob = ART.blob(index)
    image = Image.open(io.BytesIO(blob))
    if blob[:2] == b"BM" and struct.unpack_from("<H", blob, 28)[0] == 32:  # Pillow ignores alpha in these
        offset, (w, h) = struct.unpack_from("<I", blob, 10)[0], image.size
        return Image.frombytes("RGBA", (w, h), blob[offset:offset + w * h * 4], "raw", "BGRA", 0, -1)
    return image.convert("RGBA")


def stretch(image, w, h, side=8):
    """Pictures named __8x1: fixed 8-pixel sides, the middle is stretched."""
    image = image.resize((image.width, h), Image.NEAREST) if image.height != h else image
    out = Image.new("RGBA", (w, h))
    out.paste(image.crop((0, 0, side, h)), (0, 0))
    out.paste(image.crop((side, 0, image.width - side, h)).resize((w - 2 * side, h), Image.NEAREST), (side, 0))
    out.paste(image.crop((image.width - side, 0, image.width, h)), (w - side, 0))
    return out


class Screen:
    """The unit draws on 832 x 483; columns 16 to 815 and rows 0 to 479 are visible."""

    def __init__(self):
        self.image = Image.new("RGBA", (832, 483), (12, 14, 18, 255))
        self.pen = ImageDraw.Draw(self.image)

    def put(self, name, x, y, w=None, h=None):
        self.image.alpha_composite(stretch(picture(name), w, h) if w else picture(name), (x, y))

    def text(self, text, x, y, w, h, size, fill, align="l"):
        font = ImageFont.truetype(FONT, size)
        if font.getlength(text) > w:
            print("does not fit:", text)
        at = {"l": x, "m": x + w / 2, "r": x + w}[align]
        self.pen.text((at, y + h / 2), text, font=font, fill=fill, anchor=align + "m")

    def button(self, x, y, w, h, text=None, arrow=0):
        self.put("P08_MN_0319__8x1", x, y, w, h)
        if text:
            self.text(text, x, y, w, h, 22, WHITE, "m")
        for k in (0, 1) if arrow else ():
            cx, cy = x + w / 2 + arrow * (15 * k - 15), y + h / 2
            self.pen.polygon([(cx, cy - 9), (cx, cy + 9), (cx + 15 * arrow, cy)], fill=WHITE)

    def frame(self, source, label):
        self.put(source, 124, 7)
        self.put(label, 176, 7)
        self.pen.rectangle((16, 12, 118, 46), fill=(16, 19, 24))
        self.text("12:07", 16, 10, 104, 38, 30, WHITE, "m")
        self.button(16, 414, 104, 40)
        self.text("TJ", 66, 414, 50, 40, 20, WHITE, "m")
        self.button(712, 414, 104, 62)
        self.text("FAV", 712, 446, 104, 26, 18, WHITE, "m")

    def save(self, name):
        folder = paths.BUILD / "preview"
        folder.mkdir(parents=True, exist_ok=True)
        self.image.crop((16, 0, 816, 480)).convert("RGB").save(folder / name)
        print("wrote", folder / name)


def radio():
    s = Screen()
    s.put("P16_MN_0061", 0, 0)
    s.frame("P32_AV_0002", "P32_AV_0023")
    s.put("P08_AV_0005", 21, 59)
    s.put("P08_AV_0030", 182, 56)
    s.text("STEREO", 211, 56, 160, 28, 16, DARK)
    s.put("P08_AV_0028", 488, 110)
    s.text("P4", 50, 147, 46, 40, 28, WHITE)
    s.text("102.3MHz", 118, 142, 236, 50, 32, WHITE, "r")
    for k, frequency in enumerate(PRESETS):
        x, y, colour = (24, 196, 368)[k % 3], (244, 320)[k // 3], WHITE
        if k == 3:
            s.put("P08_MN_0250D__8x1", x, y, 160, 70)
            s.put("P08_AV_0020", x + 126, y + 4)
            colour = DARK
        s.text(f"P{k + 1}", x + 14, y + 7, 36, 24, 20, colour)
        s.text(frequency, x + 14, y + 33, 140, 30, 24, colour, "r")
    s.button(540, 98, 131, 138, arrow=-1)
    s.button(675, 98, 131, 138, arrow=1)
    s.button(540, 244, 131, 70, "BND")
    s.button(675, 244, 131, 70, "PRESET")
    s.button(540, 320, 266, 70, "BSM")
    s.save("radio.png")


class Built:
    """Reads build/layoutCreators.dat the way the unit does: through its own table, nothing taken from the build script."""

    def __init__(self):
        self.d = paths.LAYOUT.read_bytes()
        self.tab, self.strings = struct.unpack_from("<2I", self.d, 4)
        self.starts = {}
        for k in range(struct.unpack_from("<H", self.d, 0)[0]):
            number, offset = struct.unpack_from("<2I", self.d, 16 + 8 * k)
            self.starts[self.name(number & 0x7FFFFFFF)] = self.tab + offset

    def name(self, number):
        at = self.strings + 4 * number
        if not self.strings <= at < len(self.d):
            return None
        text = self.d[at:at + 80].split(b"\0")[0]
        return text.decode("latin1") if text and all(32 <= c < 127 for c in text) else None

    def parts(self, screen, wanted, size=0x640):
        """{part: (y, x, h, w, template)} of the named parts, searched from the start of the screen."""
        found, at = {}, self.starts[screen]
        for q in range(at, min(at + size, len(self.d) - 20), 4):
            count, kind, number = struct.unpack_from("<HHI", self.d, q)
            count &= 0x7FFF
            if kind == 100 and 0 < count < 16:
                template, number = self.name(number), struct.unpack_from("<I", self.d, q + 8)[0]
                part, rect = self.name(number), struct.unpack_from("<4h", self.d, q + 12)
            elif kind in (104, 0x3F2, 0x3FC, 0x424) and 0 < count < 16:
                template, part, rect = None, self.name(number), struct.unpack_from("<4h", self.d, q + 8)
            else:
                continue
            if part in wanted and part not in found:
                found[part] = (*rect, template)
        assert set(found) == set(wanted), (screen, set(wanted) - set(found))
        return found


def bluetooth(played=0.62, seconds=227, name="bluetooth.png", turn=0, save=True):
    built, boxes = Built(), {}
    player, side = ("REVBtn", "PlayBtn", "PauseBtn", "FFBtn"), ("ListBtn", "RepeatBtn", "RandomBtn", "ConnectBtn")
    page = built.parts("AV/BTAudio/BaseOpe.lyt", ("ControlPan", "TimeBar", "TrackNum", "TrackText", "AlbumBtn", "ArtistBtn", "TrackBtn", "PlateBackground", *player, *side))
    bar = built.parts(page["TimeBar"][4], ("TimePlayed", "TimeLeft", "Marks", "MarkPlay", "MarkRepeat", "MarkSong", "MarkRandom", "MarkRandom2", "TimeBar", "CassetteReels"), 0x268)
    s = Screen()
    y, x, h, w, _ = page["PlateBackground"]
    assert (y, x, h, w) == (0, 0, 483, 832)
    s.put("P16_MN_0057", 0, 0)
    s.frame("P32_AV_0011", "P32_AV_0038")
    s.text("Phone", 60, 57, 300, 28, 16, DARK)
    s.text("CON", 397, 57, 80, 28, 16, DARK)
    for part, text, mark, size in (("TrackBtn", "Midnight Harbour", "P08_AV_0025", 28), ("ArtistBtn", "The Paper Boats", "P08_AV_0026", 22), ("AlbumBtn", "Coastline", "P08_AV_0027", 22)):
        y, x, h, w, template = page[part]
        inner = built.parts(template, ("Mark0", "Text0"), 0x230)
        s.put(mark, x + inner["Mark0"][1], y + inner["Mark0"][0])
        ty, tx, th, tw, _ = inner["Text0"]
        assert ty + th <= h and tx + tw <= w and inner["Mark0"][0] + 28 <= h
        s.text(text, x + tx, y + ty, tw, th, size, WHITE)
        boxes[part] = (y, x, h, w)
    clock = lambda t: f"{int(t) // 60:02d}'{int(t) % 60:02d}\""
    sand = (255, 222, 170)
    for part, text, size, side_, colour in (("TrackText", "Track", 18, "r", sand), ("TrackNum", "01", 20, "l", sand), ("TimePlayed", clock(seconds * played), 20, "l", WHITE), ("TimeLeft", clock(seconds), 20, "r", WHITE)):
        y, x, h, w, _ = (page if part in ("TrackText", "TrackNum") else bar)[part]
        s.text(text, x, y, w, h, size, colour, side_)
        boxes[part] = (y, x, h, w)
    for part, mark in (("MarkPlay", "P08_AV_0020"), ("MarkRepeat", "P08_AV_0080"), ("MarkSong", None), ("MarkRandom", "P08_AV_0082"), ("MarkRandom2", None)):
        y, x, h, w = (bar["Marks"][0] + bar[part][0], bar["Marks"][1] + bar[part][1], *bar[part][2:4])
        assert bar[part][0] + h <= bar["Marks"][2] and bar[part][1] + w <= bar["Marks"][3], part
        boxes[part] = (y, x + 3, h, w - 6)  # the marks have empty edges
        if mark:
            s.put(mark, x, y)
    y, x, h, _, _ = bar["TimeBar"]
    width = round(403 * played)
    assert picture("P08_MN_0914").width > 403  # wider than the bar can get: the unit scales the whole picture
    if width:
        s.image.alpha_composite(picture("P08_MN_0914").resize((width, h), Image.NEAREST), (x, y))
    boxes["TimeBar"] = (y, x, h, 403)
    y, x, h, w, _ = bar["CassetteReels"]
    reels = Image.open(io.BytesIO(ART.blob(ART.name.index("om/P08_Agif/P08_A_OM_0006.gif"))))
    reels.seek(turn % reels.n_frames)
    assert reels.size == (w, h)
    before = s.image.crop((x, y, x + w, y + h)).convert("RGB")
    if turn == 0:
        assert max(abs(a - b) for a, b in zip(before.tobytes(), reels.convert("RGB").tobytes())) <= 8, "reels do not match the cassette"
    s.image.paste(reels.convert("RGBA"), (x, y))
    boxes["CassetteReels"] = (y, x, h, w)
    oy, ox, oh, ow, _ = page["ControlPan"]
    for part, text, arrow in (("REVBtn", None, -1), ("PlayBtn", None, 0), ("PauseBtn", None, 0), ("FFBtn", None, 1), ("ListBtn", "LST", 0), ("RepeatBtn", "RPT", 0), ("RandomBtn", "RNDM", 0), ("ConnectBtn", "DSCN", 0)):
        y, x, h, w, _ = page[part]
        assert y + h <= oh and x + w <= ow, part  # inside its container
        y, x = y + oy, x + ox
        s.button(x, y, w, h, text, arrow)
        cx, cy = x + w // 2, y + h // 2
        if part == "PlayBtn":
            s.pen.polygon([(cx - 9, cy - 12), (cx - 9, cy + 12), (cx + 12, cy)], fill=WHITE)
        if part == "PauseBtn":
            s.pen.rectangle((cx - 9, cy - 11, cx - 3, cy + 11), fill=WHITE)
            s.pen.rectangle((cx + 4, cy - 11, cx + 10, cy + 11), fill=WHITE)
        boxes[part] = (y, x, h, w)
    names = list(boxes)
    for i, a in enumerate(names):
        y, x, h, w = boxes[a]
        assert x >= 16 and x + w <= 816 and y >= 86 and y + h <= 404, ("outside", a, boxes[a])
        for b in names[i + 1:]:
            y2, x2, h2, w2 = boxes[b]
            assert not (x < x2 + w2 and x2 < x + w and y < y2 + h2 and y2 < y + h), ("overlap", a, boxes[a], b, boxes[b])
    if save:
        s.save(name)
    return s.image.crop((16, 0, 816, 480)).convert("RGB")


def bluetooth_moving():
    pictures = [bluetooth(0.02 + 0.96 * k / 23, turn=k, save=False) for k in range(24)]
    base = pictures[12].quantize(250, dither=Image.Dither.NONE)
    pictures = [p.quantize(palette=base, dither=Image.Dither.NONE) for p in pictures]
    target = paths.BUILD / "preview" / "bluetooth_moving.gif"
    pictures[0].save(target, save_all=True, append_images=pictures[1:], duration=200, loop=0)
    print("wrote", target)


if __name__ == "__main__":
    radio()
    bluetooth()
    bluetooth_moving()
