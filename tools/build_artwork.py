"""Step 5: replace pictures in image.iarc with icons, buttons and radio and Bluetooth screens drawn as pixel art on a 2-pixel grid.

Every replacement keeps the original's name, format, pixel size and bit depth. Several icons take their outline from
Pioneer's own flat icons, which are read from your copy of the archive while this runs; none are stored here.
The labels are set in Segoe UI, so this step needs Windows.
"""
import io
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

import paths
from iarc import Archive

WHITE, BLUE, AMBER, CORAL, GREEN = (226, 231, 236), (76, 146, 214), (240, 180, 84), (226, 116, 96), (92, 184, 138)
INK, MUTED = (20, 24, 30), (138, 148, 158)
GROUND, HEADER, CARD, STRIP = (25, 25, 33), (33, 41, 49), (44, 50, 61), (206, 214, 222)  # surfaces; exact in 5-5-5 colour
HI = 8  # supersampling

A = Archive(paths.IARC)
ID = {name: i for i, name in enumerate(A.name)}
new = {}      # record index -> RGBA image
kind = {}     # record index -> category, for the report
ready = {}    # record index -> finished file, for the one animation


def find(group, code):
    ext = "gif" if "gif" in group else "bmp"
    return ID.get(f"{group}/{group.split('/')[1].split('_')[0]}_{code}.{ext}")


def load(i):
    blob = A.blob(i)
    image = Image.open(io.BytesIO(blob))
    if blob[:2] == b"BM" and int.from_bytes(blob[28:30], "little") == 32:
        off, (w, h) = int.from_bytes(blob[10:14], "little"), image.size
        return Image.frombytes("RGBA", (w, h), blob[off:off + w * h * 4], "raw", "BGRA", 0, -1)
    return image.convert("RGBA")


# --- icons -----------------------------------------------------------------------------------------
def from_flat(code, hole=BLUE, comps=None, body=WHITE):
    """Pioneer's own flat silhouette from the same archive, as (colour index map, palette)."""
    alpha = load(find("mn/P32_bmp", f"MN_{code:04d}")).getchannel("A")
    alpha = alpha.crop(alpha.point(lambda v: 255 * (v > 40)).getbbox())
    mask = np.asarray(alpha.resize((alpha.width * HI, alpha.height * HI), Image.BICUBIC)) > 127
    mask = np.pad(mask, HI)
    rgb = np.zeros(mask.shape + (3,), np.uint8)
    rgb[mask] = body
    holes = ndimage.binary_fill_holes(mask) & ~mask
    rgb[holes] = hole
    if comps:  # colour separate parts, numbered left to right
        labels, count = ndimage.label(mask | holes)
        order = sorted(range(1, count + 1), key=lambda k: np.nonzero(labels == k)[1].min())
        for position, colour in comps:
            for k in order[position] if isinstance(position, slice) else [order[position]]:
                rgb[(labels == k) & mask] = colour
    return rgb, mask | holes


def drawn(paint, size=(64, 64)):
    """Hand-drawn icon on a 64-unit grid."""
    w, h = size[0] * HI, size[1] * HI
    canvas = Image.new("RGBA", (w, h))
    pen = ImageDraw.Draw(canvas)

    def shape(name, points, fill, **extra):
        scaled = [tuple(c * HI for c in p) for p in points]
        extra = {k: v * HI if k in ("radius", "width") else v for k, v in extra.items()}
        getattr(pen, name)(scaled, fill=fill, **extra)
    paint(shape)
    data = np.asarray(canvas)
    return data[..., :3].copy(), data[..., 3] > 127


def weather(s):
    for a in range(0, 360, 45):
        x, y = np.cos(np.radians(a)), np.sin(np.radians(a))
        s("line", [(24 + 16 * x, 24 + 16 * y), (24 + 22 * x, 24 + 22 * y)], AMBER, width=4)
    s("ellipse", [(12, 12), (36, 36)], AMBER)
    s("ellipse", [(18, 34), (38, 54)], WHITE); s("ellipse", [(28, 24), (52, 50)], WHITE)
    s("ellipse", [(42, 34), (62, 54)], WHITE); s("rectangle", [(28, 40), (52, 54)], WHITE)


def mail(s):
    s("rounded_rectangle", [(2, 12), (62, 52)], WHITE, radius=4)
    s("line", [(5, 16), (32, 37), (59, 16)], BLUE, width=5)


def mail_open(s):
    s("polygon", [(4, 26), (32, 4), (60, 26)], WHITE); s("rectangle", [(4, 26), (60, 60)], WHITE)
    s("line", [(7, 29), (32, 46), (57, 29)], BLUE, width=5)


def pin(s, dx=0, colour=CORAL):
    s("ellipse", [(18 + dx, 2), (46 + dx, 30)], colour); s("ellipse", [(27 + dx, 10), (37 + dx, 20)], WHITE)
    s("polygon", [(21 + dx, 24), (43 + dx, 24), (32 + dx, 60)], colour)


def pins(s):
    pin(s, -13, BLUE); pin(s, 13, CORAL)


def mic(s):
    s("rounded_rectangle", [(22, 2), (42, 38)], WHITE, radius=10)
    for y in (12, 19, 26):
        s("line", [(26, y), (38, y)], BLUE, width=3)
    s("polygon", [(13, 26), (18, 26), (18, 32), (22, 39), (32, 43), (42, 39), (46, 32), (46, 26), (51, 26),
                  (51, 33), (45, 44), (35, 48), (35, 56), (46, 56), (46, 61), (18, 61), (18, 56), (29, 56),
                  (29, 48), (19, 44), (13, 33)], WHITE)


def camera(s):
    s("rounded_rectangle", [(4, 4), (60, 60)], WHITE, radius=8)
    s("ellipse", [(13, 13), (51, 51)], INK); s("ellipse", [(18, 18), (46, 46)], BLUE)
    s("ellipse", [(26, 26), (38, 38)], INK); s("ellipse", [(24, 22), (31, 29)], WHITE)


def hdmi(s):
    s("rectangle", [(0, 11), (15, 25)], AMBER); s("rectangle", [(3, 15), (15, 18)], INK)
    s("polygon", [(15, 5), (44, 5), (56, 13), (56, 23), (44, 31), (15, 31)], WHITE)
    s("rectangle", [(56, 15), (78, 21)], WHITE)


def trash(s, fill=BLUE):
    s("rectangle", [(24, 4), (40, 9)], WHITE); s("rectangle", [(8, 9), (56, 16)], WHITE)
    s("polygon", [(12, 20), (52, 20), (48, 62), (16, 62)], WHITE)
    for x in (23, 32, 41):
        s("line", [(x, 26), (x, 56)], fill, width=4)


def clock(s):
    s("ellipse", [(3, 3), (61, 61)], WHITE); s("line", [(32, 14), (32, 33), (45, 42)], BLUE, width=6)


def food(s):
    for x in (10, 17, 24):
        s("rectangle", [(x, 2), (x + 3, 20)], WHITE)
    s("rounded_rectangle", [(10, 17), (27, 27)], WHITE, radius=4); s("rectangle", [(16, 24), (21, 62)], WHITE)
    s("ellipse", [(36, 2), (54, 34)], BLUE); s("rectangle", [(42, 30), (48, 62)], BLUE)


def globe(s):
    s("ellipse", [(3, 3), (61, 61)], BLUE)
    for box in ([(18, 3), (46, 61)],):
        s("ellipse", box, WHITE); s("ellipse", [(22, 5), (42, 59)], BLUE)
    s("rectangle", [(30, 3), (34, 61)], WHITE); s("rectangle", [(3, 30), (61, 34)], WHITE)
    s("rectangle", [(9, 16), (55, 19)], WHITE); s("rectangle", [(9, 45), (55, 48)], WHITE)


def bubble(s):
    s("rounded_rectangle", [(2, 6), (62, 46)], WHITE, radius=6); s("polygon", [(14, 44), (30, 44), (16, 60)], WHITE)
    for x in (16, 32, 48):
        s("ellipse", [(x - 4, 22), (x + 4, 30)], BLUE)


def keyboard(s):
    s("rounded_rectangle", [(0, 10), (80, 54)], WHITE, radius=5)
    for y in (17, 27):
        for x in range(7, 70, 10):
            s("rectangle", [(x, y), (x + 6, y + 6)], BLUE)
    s("rectangle", [(17, 38), (62, 46)], BLUE)


def note_card(s):
    s("rounded_rectangle", [(2, 10), (62, 54)], WHITE, radius=5); s("rectangle", [(9, 18), (25, 38)], BLUE)
    for y in (19, 28, 37):
        s("rectangle", [(31, y), (55, y + 4)], BLUE)


def store(s):
    s("rectangle", [(8, 26), (72, 60)], WHITE); s("polygon", [(10, 6), (70, 6), (78, 26), (2, 26)], BLUE)
    for x in (18, 40, 62):
        s("polygon", [(x - 4, 6), (x + 4, 6), (x + 5, 26), (x - 5, 26)], WHITE)
    s("rectangle", [(15, 34), (43, 52)], INK); s("rectangle", [(50, 34), (64, 60)], BLUE)


def home(s):
    s("polygon", [(32, 3), (62, 32), (55, 38), (32, 16), (9, 38), (2, 32)], WHITE)
    s("polygon", [(32, 20), (52, 39), (52, 61), (12, 61), (12, 39)], WHITE); s("rectangle", [(26, 41), (38, 61)], BLUE)


def dots(s):
    for x in (8, 32, 56):
        s("ellipse", [(x - 7, 25), (x + 7, 39)], WHITE)


PALETTE = np.array([WHITE, BLUE, AMBER, CORAL, GREEN, INK], float)


def moved(m, dy, dx):
    out = np.zeros_like(m)
    h, w = m.shape
    out[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = m[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
    return out


def style(rgb, mask, box, target):
    """Pixel art: each art pixel takes the palette colour that covers most of it, then gets outline, light and shade."""
    ys, xs = np.nonzero(mask)
    rgb, mask = rgb[ys.min():ys.max() + 1, xs.min():xs.max() + 1], mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    bw, bh = box[2] - box[0], box[3] - box[1]
    step = 2 if min(bw, bh) >= 40 else 1
    h, w = mask.shape
    scale = min((bw - 2 * step) / w, (bh - 2 * step) / h) / step
    tw, th = max(1, round(w * scale)), max(1, round(h * scale))
    label = np.abs(rgb[..., None, :].astype(float) - PALETTE).sum(-1).argmin(-1)
    small = lambda m: np.asarray(Image.fromarray(m.astype(np.float32), "F").resize((tw, th), Image.BOX))
    share = np.stack([small(mask & (label == k)) * (1.25 if k == 5 else 1) for k in range(len(PALETTE))])
    solid, best = small(mask) > 0.5, share.argmax(0)
    gh, gw = target[1] // step + 2, target[0] // step + 2
    y0 = min(max(1, round((box[1] + box[3]) / 2 / step - th / 2)), max(1, target[1] // step - th - 1))
    x0 = min(max(1, round((box[0] + box[2]) / 2 / step - tw / 2)), max(1, target[0] // step - tw - 1))
    body, tone = np.zeros((gh, gw), bool), np.full((gh, gw), 5)
    body[y0:y0 + th, x0:x0 + tw], tone[y0:y0 + th, x0:x0 + tw] = solid[:gh - y0, :gw - x0], best[:gh - y0, :gw - x0]
    paint = body & (tone != 5)
    colour = PALETTE[tone]
    thick = ndimage.binary_opening(paint, np.ones((4, 4)))  # shade only where there is room for it
    lower = paint & ~(moved(paint, -1, 0) & moved(paint, 0, -1))
    second = paint & thick & ~lower & ~moved(paint, -2, 0)
    upper = paint & thick & ~lower & ~(moved(paint, 1, 0) & moved(paint, 0, 1))
    colour = np.where((lower & ndimage.binary_dilation(thick, iterations=2))[..., None], colour * 0.66, colour)
    colour = np.where(second[..., None], colour * 0.83, colour)
    colour = np.where(upper[..., None], colour * 0.55 + 255 * 0.45, colour)
    ring = ndimage.binary_dilation(body)  # one art pixel of dark outline
    out = np.zeros((gh, gw, 4))
    out[ring] = (*INK, 255)
    out[body, :3] = colour[body]
    out = out.repeat(step, 0).repeat(step, 1)[:target[1], :target[0]]
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGBA")


def content_box(image):
    return image.getchannel("A").point(lambda v: 255 * (v > 40)).getbbox()


def put_icon(i, art, box=None):
    if i is None:
        return
    old = load(i)
    new[i] = style(*art, box or content_box(old), old.size)
    kind[i] = "icon"


D = {
    "disc": from_flat(831), "rom": from_flat(831, AMBER), "sd": from_flat(833), "fm": from_flat(835),
    "am": from_flat(837, CORAL), "tv": from_flat(839), "bt": from_flat(841, WHITE, body=BLUE), "note": from_flat(935, body=AMBER),
    "usb": from_flat(845), "hdmi": drawn(hdmi, (80, 40)), "cam": drawn(camera), "aux": from_flat(847, comps=[(0, AMBER)]),
    "traf": from_flat(849, comps=[(slice(1, None), GREEN)]), "route": from_flat(871), "cars": from_flat(873),
    "eco": from_flat(875, INK, comps=[(slice(0, 2), GREEN)]), "info": from_flat(877), "ver": from_flat(879),
    "qr": from_flat(881, INK), "etc": from_flat(883), "memo": from_flat(931), "speaker": from_flat(933),
    "gearnav": from_flat(937), "keypad": from_flat(951), "contacts": from_flat(953), "flag": from_flat(903, INK),
    "calendar": from_flat(905), "trashflag": from_flat(907), "trashclock": from_flat(909), "trashabc": from_flat(911),
    "star": from_flat(921, body=AMBER), "guide": from_flat(925, AMBER), "wifi": from_flat(927), "waves": from_flat(939, comps=[(slice(0, -1), BLUE)]),
    "navarrows": from_flat(941), "lanes": from_flat(943), "search": from_flat(815), "phone": from_flat(817, comps=[(slice(1, None), BLUE)]),
    "japan": from_flat(813), "mappin": from_flat(901), "flagcrown": from_flat(821, INK), "home": drawn(home), "gears": from_flat(929),
    "weather": drawn(weather), "mail": drawn(mail), "mailopen": drawn(mail_open), "pin": drawn(pin), "pins": drawn(pins),
    "mic": drawn(mic), "trash": drawn(trash), "clock": drawn(clock), "food": drawn(food), "globe": drawn(globe),
    "bubble": drawn(bubble), "keyboard": drawn(keyboard, (80, 64)), "card": drawn(note_card), "store": drawn(store, (80, 64)), "dots": drawn(dots),
}

SOURCES = ["disc", "rom", "sd", "fm", "am", "tv", "bt", "note", "usb", "hdmi", "cam", "aux", "traf"]
MN = {
    10: "route", 11: "cars", 12: "weather", 13: "eco", 14: "info", 15: "ver", 16: "qr", 17: "etc", 20: "memo", 21: "speaker",
    22: "note", 30: "keypad", 31: "contacts", 32: "phone", 33: "mail", 40: "pin", 41: "flag", 43: "trash", 44: "trash", 47: "calendar",
    48: "trashflag", 49: "trashabc", 50: "bt", 51: "star", 52: "mic", 54: "guide", 55: "wifi", 56: "card", 57: "mic", 60: "waves",
    61: "navarrows", 62: "lanes", 63: "clock", 64: "waves", 92: "sd", 110: "disc", 111: "tv", 112: "note", 114: "sd", 115: "aux",
    116: "hdmi", 521: "keyboard", 522: "japan", 523: "mappin", 524: "phone", 525: "pins", 526: "flagcrown", 527: "food", 528: "home",
    529: "bubble", 541: "disc", 542: "rom", 543: "sd", 544: "fm", 545: "am", 546: "tv", 547: "bt", 548: "note", 549: "usb",
    550: "hdmi", 551: "aux", 552: "traf", 561: "search", 562: "store", 563: "phone", 571: "dots", 572: "clock", 573: "mail",
    574: "card", 575: "sd", 577: "pin", 578: "globe", 581: "mailopen", 601: "trashflag", 603: "flag", 604: "flag",
    605: "home", 606: "flagcrown", 607: "mappin", 608: "cars", 611: "trashflag", 613: "flag", 614: "flag",
    615: "home", 616: "flagcrown", 617: "mappin", 618: "cars", 602: "route", 612: "route", 631: "tv", 633: "cam", 634: "cam",
}
for code, art in MN.items():
    i = find("mn/P32_bmp", f"MN_{code:04d}")
    if i is not None:
        box = content_box(load(i))
        if 600 < code < 620:  # large route-menu icons: keep them clear of the round frame
            box = (24, 24, 126, 126)
        put_icon(i, D[art], box)
for k, art in enumerate(SOURCES):
    for base in (701, 714, 763):
        put_icon(find("mn/P32_bmp", f"MN_{base + k:04d}"), D[art])
    # Half images are slices of the 112-pixel icon; find where the original was cut and cut the new one there.
    whole = find("mn/P32_bmp", f"MN_{714 + k:04d}")
    for base in (727, 740):
        half = find("mn/P32_bmp", f"MN_{base + k:04d}")
        old_whole, old_half = np.asarray(load(whole)), np.asarray(load(half))
        w = old_half.shape[1]
        cost = [np.abs(old_whole[:, x:x + w, 3].astype(int) - old_half[..., 3]).sum() for x in range(112 - w + 1)]
        x = int(np.argmin(cost))
        new[half], kind[half] = new[whole].crop((x, 0, x + w, 112)), "icon"
AV32 = {1: "aux", 2: "fm", 3: "am", 4: "traf", 5: "disc", 6: "sd", 7: "rom", 8: "sd", 9: "note", 10: "tv", 11: "bt", 12: "sd", 13: "usb"}
for code, art in AV32.items():
    put_icon(find("av/P32_bmp", f"AV_{code:04d}"), D[art])
AV08 = {430: "aux", 431: "fm", 432: "am", 433: "traf", 434: "disc", 435: "disc", 436: "rom", 437: "sd", 438: "note", 439: "tv", 440: "bt",
        442: "usb", 2201: "hdmi", 2276: "cam"}


# --- text labels -----------------------------------------------------------------------------------
FONTS = {"light": "segoeuisl.ttf", "bold": "seguisb.ttf"}


def text_image(size, text, colour, box, weight="bold", outline=None, align="left", back=None):
    """Text fitted into box; back is the RGBA image to draw on (default transparent)."""
    w, h = size
    canvas = Image.new("L", (w * 4, h * 4))
    bw, bh = (box[2] - box[0]) * 4, (box[3] - box[1]) * 4
    for points in range(200, 8, -1):
        font = ImageFont.truetype("C:/Windows/Fonts/" + FONTS[weight], points)
        cap = font.getbbox("H")
        l, t, r, b = ImageDraw.Draw(canvas).multiline_textbbox((0, 0), text, font=font, spacing=0)
        if r - l <= bw and (cap[3] - cap[1] if "\n" not in text else b - t) <= bh:
            break
    x = box[0] * 4 - l if align == "left" else (box[0] + box[2]) * 2 - (l + r) / 2
    y = (box[1] + box[3]) * 2 - ((cap[1] + cap[3]) / 2 if "\n" not in text else (t + b) / 2)
    ImageDraw.Draw(canvas).multiline_text((x, y), text, font=font, fill=255, spacing=0, align="left" if align == "left" else "center")
    alpha = np.asarray(canvas.resize(size, Image.BOX), np.float32) / 255
    if back is not None:
        base = np.asarray(back, np.float32)
        rgb = base[..., :3] * (1 - alpha[..., None]) + np.array(colour) * alpha[..., None]
        return Image.fromarray(np.dstack([rgb, base[..., 3]]).astype(np.uint8), "RGBA")
    ring = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)), np.float32) / 255 if outline else alpha
    rgb = np.array(colour) * alpha[..., None] + (1 - alpha[..., None]) * np.array(outline or colour)
    return Image.fromarray(np.dstack([rgb, ring * 255]).astype(np.uint8), "RGBA")


def put_label(i, text, colour=AMBER, **extra):
    if i is None:
        return
    old = load(i)
    box = extra.pop("box", None) or content_box(old)
    new[i], kind[i] = text_image(old.size, text, colour, box, **extra), "label"


NAMES = ["AUX", "FM", "FM1", "FM2", "AM", "AM1", "AM2", "TRAFFIC", "CD", "CD→MSV", "ROM", "DVD", "DISC", "MSV/SD", "iPod", "DTV", "DTV1", "DTV2",
         "Bluetooth Audio", "SD", "USB", "OFF"]


# --- flat panels -----------------------------------------------------------------------------------
def tone(rgb):
    """Map a gradient panel's typical colour to the flat palette, keeping its lightness."""
    r, g, b = (float(v) for v in rgb)
    high, low, light = max(r, g, b), min(r, g, b), 0.299 * r + 0.587 * g + 0.114 * b
    if high - low < 30 or high < 40:  # neutral
        if light > 150:
            return (232, 236, 240) if light > 215 else (min(255, light * 0.98), light, min(255, light * 1.02))
        return (light * 0.86 + 2, light * 0.95 + 3, light * 1.06 + 5) if light < 90 else (light * 0.95, light * 0.99, light * 1.04)
    if r > 170 and g > 140 and b < 130:  # yellow, orange-yellow
        return AMBER
    if b >= g >= r and light < 110:  # deep blue
        return light * 0.30, light * 0.95, min(255, light * 2.0)
    return None


def flatten(i):
    old = load(i)
    if min(old.size) < 14:
        return False
    data = np.asarray(old).astype(float)
    solid = data[..., 3] > 127
    if solid.mean() < 0.8:
        return False
    inner = ndimage.binary_erosion(solid, iterations=4, border_value=0)
    if inner.sum() < 60:
        return False
    core = ndimage.binary_erosion(solid, iterations=min(7, min(old.size) // 4), border_value=0)
    rows = [data[y][core[y]][:, :3] for y in range(data.shape[0]) if core[y].sum() > 3]
    if not rows:
        return False
    means = np.array([np.median(r, axis=0) for r in rows])
    odd = sum((np.abs(r - m).max(1) > 22).sum() for r, m in zip(rows, means)) / sum(len(r) for r in rows)
    if odd > 0.002 or len(means) > 2 and np.abs(np.diff(means, axis=0)).max() > 30:  # has a symbol, lines or parts
        return False
    if (means.max(0) - means.min(0)).max() < 3:  # already flat
        return False
    h, w = solid.shape
    middle = data[h // 4:h - h // 4, w // 5:w - w // 5, :3]
    if np.abs(middle - np.median(middle, axis=1, keepdims=True)).max() > 9:  # faint arrow or symbol
        return False
    fill = tone(np.median(means, axis=0))
    rim = data[solid & ~ndimage.binary_erosion(solid, iterations=5, border_value=0)][:, :3]
    typical = np.median(means, axis=0)
    if typical.max() - typical.min() < 30 and ((rim.max(1) - rim.min(1)) > 70).mean() > 0.1:  # coloured frame carries meaning
        return False
    if fill is None:
        return False
    pressed = typical.max() < 90 and typical.max() - typical.min() < 30 and means[-1].max() - means[0].max() > 10
    if pressed:  # sunken black buttons: darker fill, brighter edge
        fill = (11, 14, 18)
    fill = np.array(fill)
    out = data.copy()
    # The 1-pixel frame and its corner pixels keep their shape; everything inside becomes flat.
    body = ndimage.binary_erosion(solid, iterations=1, border_value=0)
    dark_corner = body & (data[..., :3].max(-1) < 14) & ~ndimage.binary_erosion(solid, iterations=5, border_value=0) & (fill.max() > 60)
    out[body & ~dark_corner, :3] = fill
    light = fill @ (0.299, 0.587, 0.114)
    edge = fill * 0.72 if light > 120 else fill + (72 if pressed else 34)
    ring = solid & ~body & (data[..., :3].max(-1) >= 14)
    out[ring, :3] = edge
    new[i], kind[i] = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA"), "panel"
    return True


for i, name in enumerate(A.name):
    if re.match(r"(mn|av)/P08_gif/P08_(MN|AV)_", name) and not re.search(r"(AV_(09|1210)|MN_(05[67]\d\.|0384|30[67]|3223|0315|0508))", name):
        flatten(i)

for code, art in AV08.items():
    put_icon(find("av/P08_gif", f"AV_{code:04d}"), D[art])

for k, text in enumerate(NAMES):
    two = text.replace(" ", "\n")
    put_label(find("av/P32_bmp", f"AV_{20 + [0,1,2,3,4,5,6,7,8,9,10,11,12,19,14,15,16,17,18,13,20,21][k]:04d}"), two if k == 18 else text)
    put_label(find("av/P08_gif", f"AV_{450 + k:04d}"), text, outline=INK)
    put_label(find("av/P08_gif", f"AV_{2212 + k:04d}"), two if k == 18 else text, outline=INK, align="center")
put_icon(find("av/P32_bmp", "AV_0131"), D["hdmi"]); put_icon(find("av/P32_bmp", "AV_0151"), D["cam"])
put_label(find("av/P32_bmp", "AV_0132"), "HDMI"); put_label(find("av/P32_bmp", "AV_0152"), "DRIVE REC")
put_label(find("av/P08_gif", "AV_2234"), "HDMI", outline=INK, align="center")
put_label(find("av/P08_gif", "AV_2202"), "HDMI", outline=INK, align="center")
for code, text, align in ((511, "NAVI MENU", "center"), (512, "AV MENU", "center")):
    put_label(find("mn/P32_bmp", f"MN_{code:04d}"), text, WHITE, weight="light", align=align, box=(20, 5, 196, 27))
for code, text in ((600, "NAVI MENU"), (601, "AV MENU")):
    put_label(find("mn/P08_gif", f"MN_{code:04d}"), text, WHITE, align="center", outline=INK, box=(10, 5, 180, 25))



def button(i, text, fill, colour, edge=None, pad=6):
    """Whole-image button: flat fill, 1-pixel edge, centred text; transparent pixels stay transparent."""
    if i is None:
        return
    old = np.asarray(load(i))
    solid = old[..., 3] > 127
    base = np.zeros(old.shape, np.uint8)
    base[solid] = (*fill, 255)
    base[solid & ~ndimage.binary_erosion(solid, border_value=0)] = (*(edge or fill), 255)
    h, w = solid.shape
    new[i] = text_image((w, h), text, colour, (pad, h * (0.31 if h > 24 else 0.23), w - pad, h * (0.69 if h > 24 else 0.77)) if "\n" not in text else (pad, 3, w - pad, h - 3),
                        align="center", back=Image.fromarray(base, "RGBA"))
    kind[i] = "label"


LIGHT, GREY, DIM, NAVY = (232, 236, 240), (96, 104, 112), (150, 158, 166), (24, 36, 52)
for code, text in ((460, "Back to search"), (462, "Back to\nlist"), (464, "Search\nagain"), (466, "Close"), (468, "Back")):
    old = find("mn/P08_gif", f"MN_{code:04d}")
    button(old, text, LIGHT, INK, DIM, 4)
    button(find("mn/P08_gif", f"MN_{code + 1:04d}"), text, BLUE, WHITE, None, 4)
for code, text in ((466, "Close"), (468, "Back")):
    for suffix, look in (("A", (LIGHT, INK, DIM)), ("B", (BLUE, WHITE, None)), ("C", (GREY, DIM, None))):
        button(find("mn/P08_gif", f"MN_{code:04d}{suffix}"), text, *look, 4)
for k, text in enumerate(NAMES):
    two = text.replace(" ", "\n")
    put_label(find("av/P08_gif", f"AV_{400 + k:04d}A"), two, outline=INK)
    button(find("av/P08_gif", f"AV_{400 + k:04d}B"), two, BLUE, WHITE)
    button(find("av/P08_gif", f"AV_{400 + k:04d}C"), two, (52, 60, 69), DIM)
for code, text in ((1, "USER PRESET"), (2, "AREA PRESET"), (3, "NORMAL PLAY"), (5, "USER PRESET"), (6, "AREA PRESET"), (7, "NORMAL PLAY")):
    button(find("av/P08_gif", f"AV_{code:04d}"), text, AMBER, INK)
for code in (4, 8):
    button(find("av/P08_gif", f"AV_{code:04d}"), "LINK GATE PLAY", NAVY, AMBER)
for k, text in enumerate(("USER PRESET", "AREA PRESET", "NORMAL PLAY", "LINK GATE PLAY")):
    button(find("av/P08_gif", f"AV_{480 + k:04d}"), text, NAVY, AMBER)
    button(find("av/P08_gif", f"AV_{1100 + k:04d}"), text, BLUE, WHITE)
    button(find("av/P08_gif", f"AV_{1104 + k:04d}"), text, NAVY, GREY)
for code in (2275, 2277, 2278):
    put_label(find("av/P08_gif", f"AV_{code}"), "DRIVE REC" if code != 2278 else "DRIVE\nREC", outline=INK)

for group in ("mn/P32_bmp",):  # round close buttons, 閉じる
    for code, fill, colour in ((300, LIGHT, INK), (301, NAVY, WHITE), (302, GREY, DIM), (305, LIGHT, INK), (306, NAVY, WHITE), (307, GREY, DIM)):
        i = find(group, f"MN_{code:04d}")
        if i is None:
            continue
        old = np.asarray(load(i)).copy()
        old[old[..., 3] > 0, :3] = fill
        h, w = old.shape[:2]
        image = text_image((w, h), "Close", colour, (14, h * 0.55, w - 18, h * 0.55 + 14), align="center", back=Image.fromarray(old, "RGBA"))
        pen = ImageDraw.Draw(image)
        cx, cy = w // 2 - 2, int(h * 0.31)
        pen.line([(cx - 8, cy - 8), (cx + 8, cy + 8)], fill=(*colour, 255), width=3)
        pen.line([(cx + 8, cy - 8), (cx - 8, cy + 8)], fill=(*colour, 255), width=3)
        new[i], kind[i] = image, "label"


# --- surfaces and pixel shading ---------------------------------------------------------------------
CHECK = lambda h, w: (np.add.outer(np.arange(h), np.arange(w)) % 2) == 0


def bevel(image):
    """Flat button: one light line on top, two darker steps at the bottom. Rows only, so it survives stretching."""
    a = np.asarray(image).astype(float)
    solid = a[..., 3] > 127
    h, w = solid.shape
    if solid.mean() < 0.8 or h < 20 or w < 14:
        return image
    core = ndimage.binary_erosion(solid, iterations=1, border_value=0)
    fill = np.median(a[ndimage.binary_erosion(solid, iterations=min(7, min(h, w) // 4), border_value=0)][:, :3], axis=0)
    body = core & (np.abs(a[..., :3] - fill).max(-1) < 14)
    bright = fill @ (0.299, 0.587, 0.114) > 120
    light = fill * 0.6 + 255 * 0.4 if bright else fill + 30
    if solid[0].mean() < 0.999 and not solid[0, 0] and not solid[0, -1] and not solid[-1, 0] and h >= 36 and solid[h // 2].all():
        inset = [6, 6, 2, 2, 2, 2]  # corner steps, two pixels each
        a[..., :3], a[..., 3] = fill, 255
        for y in range(h):
            e = min(y, h - 1 - y)
            n = inset[e] if e < 6 else 0
            if n:
                a[y, :n, 3] = a[y, w - n:, 3] = 0
        shape = a[..., 3] > 127
        edge = shape & ~ndimage.binary_erosion(shape, np.ones((3, 3)), iterations=2, border_value=0)
        inner = shape & ~edge
        rows = np.nonzero(inner.any(1))[0]
        lip = inner & (np.arange(h)[:, None] > rows[-1] - 4)
        a[lip, :3] = fill * 0.72
        a[inner & ~moved(inner, 2, 0), :3] = light
        a[inner & ~moved(inner, 0, 2) & ~lip, :3] = fill * 0.8 + light * 0.2
        a[edge, :3] = INK
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    top, bottom = np.nonzero(core.any(1))[0][[0, -1]]
    for y, colour in ((top, light), (top + 1, light), (bottom - 3, fill * 0.8), (bottom - 2, fill * 0.8), (bottom - 1, fill * 0.62), (bottom, fill * 0.62)):
        a[y][body[y], :3] = colour
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def lime(i):
    """Remaining glossy yellow-green 'selected' images: same shapes, amber, flat."""
    old = load(i)
    a = np.asarray(old).astype(float)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    hit = (a[..., 3] > 127) & (r > 90) & (g > 75) & (b < 0.72 * np.minimum(r, g))
    if hit.sum() < 0.5 * (a[..., 3] > 127).sum():
        return
    level = (r * 0.299 + g * 0.587 + b * 0.114)
    typical = np.median(level[hit])
    factor = np.where(level < typical * 0.55, 0.45, np.where(level < typical * 0.72, 0.72, 1.0))
    a[hit, :3] = np.array(AMBER) * factor[hit][:, None]
    new[i], kind[i] = Image.fromarray(a.astype(np.uint8), "RGBA"), "panel"


for i, name in enumerate(A.name):
    if i not in new and re.match(r"(mn|av)/P08_gif/P08_(MN|AV)_\w+__\d+x\d+", name):
        lime(i)
for i in new:
    new[i] = new[i] if kind[i] == "icon" else bevel(new[i])


def canvas(i, colour):
    image = np.zeros((load(i).height, load(i).width, 4), np.uint8)
    image[...] = (*colour, 255)
    return image


def cards(i, pitch, fill=CARD):
    """List background: one card per row with a dark gap, a light top line and stepped bottom edge."""
    a = canvas(i, GROUND)
    h = a.shape[0]
    for y in range(0, h - pitch + 1, pitch):
        a[y + 1:y + pitch - 2, :, :3] = fill
        a[y + 1, :, :3] = [v + 30 for v in fill]
        a[y + 2, :, :3] = [v + 11 for v in fill]
        a[y + pitch - 7:y + pitch - 5, :, :3] = [int(v * 0.92) for v in fill]
        a[y + pitch - 5:y + pitch - 3, :, :3] = [int(v * 0.79) for v in fill]
        a[y + pitch - 3, :, :3] = [int(v * 0.60) for v in fill]
    new[i], kind[i] = Image.fromarray(a, "RGBA"), "surface"


def top_bar(a, split, end):
    """Dark header, light information strip, checkered pixel edge between them."""
    a[:split, :, :3] = HEADER
    a[0, :, :3] = [v + 12 for v in HEADER]
    grid = CHECK(2, a.shape[1])
    a[split - 3][grid[0], :3] = GROUND
    a[split - 2:split, :, :3] = GROUND
    if end > split:
        a[split:end, :, :3] = STRIP
        a[split, :, :3] = [v + 20 for v in STRIP]
        a[end - 3][grid[1], :3] = [int(v * 0.84) for v in STRIP]
        a[end - 2:end, :, :3] = [int(v * 0.72) for v in STRIP]


def ground(i):
    """Page background: flat, stepping darker towards the bottom edge through checkered 2-pixel dots."""
    a = canvas(i, GROUND)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[:h, :w]
    level = np.clip((yy - 412) / (h - 412), 0, 1) * 2  # two darker tones, below the lists and buttons
    order = np.array([[0, 2], [3, 1]])[(yy // 2) % 2, (xx // 2) % 2] / 4 + 0.125
    tone_index = np.floor(level + order).clip(0, 2)
    for k in (1, 2):
        a[tone_index == k, :3] = [v - 6 * k for v in GROUND]
    return a


for name in ("P24_MN_0001", "P24_MN_0002"):
    i = ID[f"mn/P24_bmp/{name}.bmp"]
    new[i], kind[i] = Image.fromarray(ground(i), "RGBA"), "surface"
i = ID["av/P24_bmp/P24_AV_0001.bmp"]
a = ground(i); top_bar(a, 55, 86); new[i], kind[i] = Image.fromarray(a, "RGBA"), "surface"
i = ID["av/P16_bmp/P16_AV_0001.bmp"]
a = canvas(i, HEADER); top_bar(a, 55, 86); new[i], kind[i] = Image.fromarray(a, "RGBA"), "surface"
i = ID["av/P16_bmp/P16_AV_0250.bmp"]
new[i], kind[i] = Image.fromarray(canvas(i, GROUND), "RGBA"), "surface"
cards(ID["av/P16_bmp/P16_AV_0262__8x1.bmp"], 53)
for name in ("0258", "0260", "0261"):
    cards(ID[f"av/P16_bmp/P16_AV_{name}__8x1.bmp"], 70)
i = find("av/P08_gif", "AV_1205")  # box behind the station in the header
old = np.asarray(load(i)); a = canvas(i, INK); a[..., 3] = np.where(old[..., 3] > 127, 255, 0)
a[1, 2:-2, :3] = [int(v * 0.6) for v in INK]; a[-2, 2:-2, :3] = [v + 26 for v in HEADER]
new[i], kind[i] = Image.fromarray(a, "RGBA"), "surface"


def tone(v, k=1.0, add=0):
    return tuple(int(min(255, x * k + add)) for x in v) + (255,)


def panel(d, x0, y0, x1, y1, fill, lip=2):
    """Card with stepped corners, light upper and dark lower edge. Coordinates are screen pixels / 2, ends included."""
    c = tone
    d.rectangle((x0 + 2, y0, x1 - 2, y1), fill=c(INK)); d.rectangle((x0, y0 + 2, x1, y1 - 2), fill=c(INK)); d.rectangle((x0 + 1, y0 + 1, x1 - 1, y1 - 1), fill=c(INK))
    d.rectangle((x0 + 1, y0 + 2, x1 - 1, y1 - 2), fill=c(fill)); d.rectangle((x0 + 2, y0 + 1, x1 - 2, y1 - 1), fill=c(fill))
    d.rectangle((x0 + 2, y1 - lip, x1 - 2, y1 - 1), fill=c(fill, 0.70)); d.point(((x0 + 1, y1 - 2), (x1 - 1, y1 - 2)), fill=c(fill, 0.70))
    d.line((x0 + 2, y0 + 1, x1 - 2, y0 + 1), fill=c(fill, 1, 30)); d.line((x0 + 1, y0 + 2, x0 + 1, y1 - 3), fill=c(fill, 1, 14))


def backdrop(name, paint):
    """A whole screen: page background, header bars, then paint(draw) on a 416 x 242 grid of 2-pixel dots."""
    i = ID[name]
    page = Image.fromarray(ground(i), "RGBA")
    page.paste(new[ID["av/P16_bmp/P16_AV_0001.bmp"]], (0, 0))
    art = Image.new("RGBA", (416, 242))
    paint(ImageDraw.Draw(art))
    page.alpha_composite(art.resize((832, 484), Image.NEAREST).crop((0, 0, 832, 483)))
    new[i], kind[i] = page, "surface"


def radio_screen(d):
    c, card = tone, lambda *place: panel(d, *place)
    card(12, 49, 263, 117, CARD, 3)
    card(20, 66, 51, 99, HEADER, 1)                                        # tile behind the preset number
    d.rectangle((21, 98, 50, 98), fill=c(AMBER)); d.rectangle((21, 97, 50, 97), fill=c(AMBER, 0.72))
    bars = [2, 4, 3, 6, 9, 5, 8, 12, 15, 11, 7, 10, 14, 17, 12, 8, 11, 6, 9, 5, 3, 4, 2]
    stops = [BLUE, GREEN, AMBER, CORAL]
    for k, n in enumerate(bars):                                           # still ornament, not a level meter
        t = k / (len(bars) - 1) * 3
        q = min(int(t), 2)
        tint = [stops[q][z] * (1 - t + q) + stops[q + 1][z] * (t - q) for z in range(3)]
        tint = [0.62 * tint[z] + 0.38 * CARD[z] for z in range(3)]
        x = 185 + 3 * k
        n = n * 3 // 4 + 1
        d.rectangle((x, 90 - n, x + 1, 90 + n), fill=c(tint)); d.rectangle((x, 90 + n - 1, x + 1, 90 + n), fill=c(tint, 0.7))
    for y in (122, 160):
        for x in (12, 98, 184):
            card(x, y, x + 79, y + 34, CARD)


SHELL, PAPER, VIOLET, PLUM, PINK = (222, 226, 232), (250, 240, 218), (112, 84, 176), (176, 84, 166), (214, 92, 140)
SUNSET = [VIOLET, PLUM, PINK, CORAL, (234, 146, 90), AMBER, (248, 212, 116), (252, 232, 160)]
GAUGE, TRACK = (118, 190, 226), (24, 26, 48)


def cassette(d, x, y, turn=0):
    """Cassette, 84 x 56 dots; turn moves the reels on by 30 degrees per step (after four steps they look the same)."""
    c = tone
    d.rectangle((x + 2, y, x + 81, y + 55), fill=c(INK)); d.rectangle((x, y + 2, x + 83, y + 53), fill=c(INK))
    d.rectangle((x + 2, y + 2, x + 81, y + 53), fill=c(SHELL)); d.rectangle((x + 2, y + 50, x + 81, y + 53), fill=c(SHELL, 0.72)); d.rectangle((x + 2, y + 2, x + 81, y + 3), fill=c((255, 255, 255)))
    d.rectangle((x + 7, y + 6, x + 76, y + 40), fill=c(INK)); d.rectangle((x + 8, y + 7, x + 75, y + 39), fill=c(PAPER))
    d.rectangle((x + 12, y + 11, x + 56, y + 12), fill=c((120, 124, 132))); d.rectangle((x + 64, y + 10, x + 71, y + 13), fill=c(CORAL))
    for k, stripe in enumerate((CORAL, AMBER, GREEN, BLUE)):
        d.rectangle((x + 8, y + 17 + 5 * k, x + 75, y + 21 + 5 * k), fill=c(stripe))
    d.rectangle((x + 17, y + 18, x + 66, y + 34), fill=c(INK)); d.rectangle((x + 18, y + 19, x + 65, y + 33), fill=c(CARD))
    d.rectangle((x + 33, y + 21, x + 50, y + 31), fill=c(INK)); d.rectangle((x + 34, y + 22, x + 41, y + 30), fill=c((92, 66, 48)))
    for cx in (x + 25, x + 58):
        cy = y + 26
        d.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=c(SHELL)); d.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=c(INK))
        for k in range(3):
            angle = np.radians(120 * k + 30 * turn)
            dx, dy = round(4.6 * np.cos(angle)), round(4.6 * np.sin(angle))
            d.point([(cx + dx, cy + dy), (cx + dx + (dx < 0) - (dx > 0), cy + dy)], fill=c(INK))
    d.polygon([(x + 18, y + 53), (x + 23, y + 43), (x + 60, y + 43), (x + 65, y + 53)], fill=c(SHELL, 0.84)); d.line((x + 23, y + 43, x + 60, y + 43), fill=c(INK))
    for hole in (28, 38, 46, 56):
        d.rectangle((x + hole - 1, y + 47, x + hole, y + 48), fill=c(INK))


def gauge(d):
    """Frame of the progress bar, as in old role-playing games: screen pixels x 244..661, y 228..257."""
    c, (x0, y0, x1, y1) = tone, (122, 114, 330, 128)
    for k, colour in enumerate((INK, GAUGE, GAUGE, INK)):
        for y in range(y0 + k, y1 - k + 1):
            n = max(0, 3 - min(y - y0 - k, y1 - k - y))
            d.line((x0 + k + n, y, x1 - k - n, y), fill=c(colour))
    d.rectangle((x0 + 3, y0 + 4, x1 - 3, y1 - 4), fill=c(TRACK))
    d.line((x0 + 5, y0 + 1, x1 - 5, y0 + 1), fill=c(GAUGE, 1, 50)); d.line((x0 + 5, y1 - 1, x1 - 5, y1 - 1), fill=c(GAUGE, 0.62)); d.line((x0 + 6, y1 - 2, x1 - 6, y1 - 2), fill=c(GAUGE, 0.8))
    for k in range(1, 10):
        x = 125 + round(k * 20.15)
        d.line((x, y0 + 6, x, y1 - 6), fill=c(TRACK, 1, 22))
    for x in (x0 + 26, x0 + 104, x1 - 26):
        d.rectangle((x - 3, y0, x + 3, y0 + 3), fill=c(INK)); d.rectangle((x - 2, y0 + 1, x + 2, y0 + 2), fill=c(GAUGE, 1, 30))
        d.rectangle((x - 3, y1 - 3, x + 3, y1), fill=c(INK)); d.rectangle((x - 2, y1 - 2, x + 2, y1 - 1), fill=c(GAUGE, 0.75))


def bluetooth_screen(d):
    panel(d, 12, 49, 115, 152, HEADER, 3)
    cassette(d, 22, 73)
    panel(d, 120, 49, 331, 152, CARD, 3)
    gauge(d)


def bar_filling(i):
    """The unit scales this picture to the played part (0 to 403 x 8 pixels), so its five-row bands become one row each."""
    w, h = load(i).size
    assert w > 403 and h == 40, "the unit would cut a narrower picture into three pieces"
    image = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(image)
    tip = w - 10
    for k, colour in enumerate(SUNSET):
        x0, x1 = tip * k // len(SUNSET), tip * (k + 1) // len(SUNSET) - 1
        for y0, y1, shade in ((0, 9, tone(colour, 1, 46)), (10, 29, tone(colour)), (30, 39, tone(colour, 0.70))):
            d.rectangle((x0, y0, x1, y1), fill=shade)
    d.rectangle((tip, 0, w, h), fill=(255, 255, 255, 255))
    new[i], kind[i] = image, "surface"


def turning_reels(i):
    """Looping GIF for the cassette window (screen pixels x 78..177, y 182..215), built like the unit's own animations."""
    frames = []
    for turn in range(4):
        dots = Image.new("RGB", (84, 56))
        cassette(ImageDraw.Draw(dots), 0, 0, turn)
        frames.append(dots.crop((17, 18, 67, 35)).resize((100, 34), Image.NEAREST))
    sheet = Image.new("RGB", (100, 34 * 4))
    for k, frame in enumerate(frames):
        sheet.paste(frame, (0, 34 * k))
    colours = sheet.quantize(255, dither=Image.Dither.NONE)
    palette = bytes((colours.getpalette() + [0] * 768)[:768])
    out = b"GIF89a" + (100).to_bytes(2, "little") + (34).to_bytes(2, "little") + b"\xf7\x00\x00" + palette
    out += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"
    for k in range(4):
        single = Image.fromarray(np.asarray(colours)[34 * k:34 * (k + 1)], "P")
        single.putpalette(list(palette))
        stream = io.BytesIO()
        single.save(stream, "GIF", optimize=False, interlace=0)
        data = stream.getvalue()
        at = 13 + 3 * 2 ** ((data[10] & 7) + 1)  # behind the palette
        while data[at] == 0x21:
            at += 2
            while data[at]:
                at += data[at] + 1
            at += 1
        assert data[at] == 0x2C and not data[at + 9] & 0xC0 and data[at + 10] == 8, "unexpected GIF"
        out += b"\x21\xf9\x04\x04\x14\x00\x00\x00" + data[at:-1]  # 0.2 seconds per picture
    ready[i], kind[i] = out + b";", "animation"


backdrop("mn/P16_bmp/P16_MN_0061.bmp", radio_screen)
backdrop("mn/P16_bmp/P16_MN_0057.bmp", bluetooth_screen)
bar_filling(ID["mn/P08_gif/P08_MN_0914.gif"])
turning_reels(ID["om/P08_Agif/P08_A_OM_0006.gif"])


def small(code, paint):
    """28-pixel mark drawn on its own pixel grid, shaded like the icons."""
    i = find("av/P08_gif", f"AV_{code:04d}")
    image = Image.new("RGBA", load(i).size)
    paint(ImageDraw.Draw(image))
    new[i], kind[i] = image, "icon"


def play(d):
    for k in range(9):
        d.rectangle((8 + k, 5 + k, 9 + k, 23 - k), fill=(*INK, 255))
    d.rectangle((6, 4, 8, 24), fill=(*INK, 255))


def antenna(d):
    c = (*AMBER, 255)
    d.rectangle((13, 9, 15, 12), fill=c)
    for k in range(6):
        d.rectangle((13 - k, 12 + 2 * k, 15 + k, 13 + 2 * k), fill=c)
    for r in (6, 10):
        d.arc((14 - r, 10 - r, 14 + r, 10 + r), 140, 220, fill=c, width=2); d.arc((14 - r, 10 - r, 14 + r, 10 + r), -40, 40, fill=c, width=2)
    d.rectangle((13, 18, 15, 23), fill=(0, 0, 0, 0))


def speaker(d):
    c = (*INK, 255)
    d.rectangle((4, 11, 8, 17), fill=c)
    for k in range(6):
        d.rectangle((8 + k, 11 - k, 9 + k, 17 + k), fill=c)
    for r in (4, 8):
        d.arc((14 - r, 14 - r, 14 + r, 14 + r), -50, 50, fill=c, width=2)


small(28, antenna)
small(30, speaker)
arrow = find("av/P08_gif", "AV_0020")
img = Image.new("RGBA", load(arrow).size); d = ImageDraw.Draw(img)
for k in range(10):
    d.rectangle((7 + k, 3 + k, 8 + k, 25 - k), fill=(*INK, 255))
for k in range(8):
    d.rectangle((8 + k, 6 + k, 8 + k, 22 - k), fill=(*WHITE, 255))
new[arrow], kind[arrow] = img, "icon"


# --- encoding --------------------------------------------------------------------------------------
def encode(i, image):
    old, (w, h) = A.blob(i), image.size
    if old[:2] == b"BM":
        off = int.from_bytes(old[10:14], "little")
        depth = int.from_bytes(old[28:30], "little")
        if depth in (16, 24):  # rows bottom-up, padded to 4 bytes; 16-bit is 5-5-5
            rgb = np.asarray(image.convert("RGB"))[::-1].astype(np.uint16)
            assert int.from_bytes(old[22:26], "little", signed=True) == h and int.from_bytes(old[30:34], "little") == 0
            if depth == 24:
                body = rgb[..., ::-1].astype(np.uint8).reshape(h, -1)
            else:
                five = np.minimum(31, (rgb + 4) >> 3)
                body = (five[..., 0] << 10 | five[..., 1] << 5 | five[..., 2]).astype("<u2").view(np.uint8).reshape(h, -1)
            body = np.pad(body, ((0, 0), (0, -body.shape[1] % 4))).tobytes()
            return old[:off] + body + old[off + len(body):]
        assert depth == 32
        pixels = np.asarray(image).copy()
        pixels[pixels[..., 3] == 0, :3] = INK
        return old[:off] + Image.fromarray(pixels, "RGBA").tobytes("raw", "BGRA", 0, -1) + old[off + w * h * 4:]
    source = Image.open(io.BytesIO(old))
    solid = np.asarray(image.getchannel("A")) > 127
    flat = image.convert("RGB").quantize(255, dither=Image.Dither.NONE)
    index = np.asarray(flat).copy()
    palette = (flat.getpalette() + [0] * 768)[:765] + [0, 0, 0]
    index[~solid] = 255
    out = Image.fromarray(index, "P")
    out.putpalette(palette)
    stream = io.BytesIO()
    extra = {"transparency": 255} if "transparency" in source.info else {}
    assert extra or solid.all(), A.name[i]
    out.save(stream, "GIF", optimize=False, interlace=0, **extra)
    return b"GIF89a" + stream.getvalue()[6:]


paths.BUILD.mkdir(parents=True, exist_ok=True)
result = A.rebuild({**{i: encode(i, image) for i, image in new.items()}, **ready})
paths.ARTWORK.write_bytes(result)
print("image.iarc", len(result), "bytes, sha256", paths.sha256(paths.ARTWORK))
print("replaced:", {k: list(kind.values()).count(k) for k in sorted(set(kind.values()))})
