"""Draw the radio and Bluetooth screens on the PC from the built artwork, with the unit's own font.

  python tools/preview.py      writes build/preview/radio.png and bluetooth.png

A drawing to judge the look, not an emulator: positions are copied from the layouts and texts are samples. The small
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
    s.put("P24_MN_0003", 0, 0)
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


def bluetooth():
    s = Screen()
    s.put("P24_MN_0001", 0, 0)
    s.put("P16_AV_0001", 0, 0)
    s.frame("P32_AV_0011", "P32_AV_0038")
    s.text("Phone", 60, 57, 300, 28, 16, DARK)
    s.text("CON", 397, 57, 80, 28, 16, DARK)
    s.put("P16_AV_0260__8x1", 24, 98, 504, 210)
    for text, y, size in (("Track title", 98, 28), ("Artist", 168, 22), ("Album", 238, 22)):
        s.text(text, 60, y, 440, 68, size, WHITE)
    s.text("Track 01", 34, 311, 200, 34, 20, (255, 222, 170))
    s.pen.rectangle((32, 350, 436, 356), fill=(76, 146, 214))
    for k, (text, arrow) in enumerate((("LST", 0), ("DSCN", 0), ("RPT", 0), ("RNDM", 0), (None, -1), (None, 1), (None, 0), (None, 0))):
        s.button(540 + k % 2 * 135, 98 + k // 2 * 74, 131, 70, text, arrow)
    s.pen.polygon([(597, 344), (597, 366), (615, 355)], fill=WHITE)
    s.pen.rectangle((732, 344, 737, 366), fill=WHITE)
    s.pen.rectangle((744, 344, 749, 366), fill=WHITE)
    s.save("bluetooth.png")


if __name__ == "__main__":
    radio()
    bluetooth()
