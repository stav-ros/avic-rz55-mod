"""Step 3: new radio preset and Bluetooth Audio screens: edits layoutCreators.dat (positions, sizes, fonts) and adds templates used only there.

Original bytes keep their place; additions go to the end of the file, so no existing offset moves.
"""
import struct

import layouts as L
import paths

F = bytearray(L.D)
TAB, P1 = L.TAB, L.P1
u = lambda o: struct.unpack_from("<I", F, o)[0]
COUNT = struct.unpack_from("<H", F, 0)[0]
assert COUNT == len(L.SCR) and 16 + 8 * COUNT == TAB and len(F) % 4 == 0
log, touched = [], set()


def word(text):
    """String number of a text already in the file."""
    at = -1
    while (at := L.D.find(text.encode() + b"\0", at + 1)) >= 0:
        if P1 <= at < L.P2 and (at - P1) % 4 == 0 and L.D[at - 1] in (0, 255):
            return (at - P1) // 4
    raise KeyError(text)


def put(at, old, new, what):
    assert struct.unpack_from("<4h", F, at) == tuple(old), (what, struct.unpack_from("<4h", F, at), old)
    struct.pack_into("<4h", F, at, *new)
    touched.update(range(at, at + 8))
    log.append(f"{at:#x} {what}: y,x,h,w {tuple(old)} -> {tuple(new)}")


def control(screen, name, new, buf_offset=0):
    hit = [c for c in L.controls(screen) if c[2] == name]
    assert len(hit) == 1, (screen, name, len(hit))
    at, old = hit[0][0], hit[0][3:7]
    put(at, old, new, f"{screen} {name}")
    return hit[0]


def font(screen, name, new):
    c = next(c for c in L.controls(screen) if c[2] == name)
    at = next(c[0] + 8 + 4 * k for k, (v, s) in enumerate(c[7]) if s and s.startswith("P_FONT_"))
    struct.pack_into("<I", F, at, word(new))
    touched.update(range(at, at + 4))
    log.append(f"{at:#x} {screen} {name}: font -> {new}")


def instance(screen, name, old, new, template=None):
    a, b = L.SCR[screen]
    want = word(name)
    hit = [q for q in range(a, b - 20, 4) if F[q + 2] == 100 and F[q + 3] == 0 and F[q + 1] & 0x80 and u(q + 8) == want]
    assert len(hit) == 1, (screen, name, hit)
    put(hit[0] + 12, old, new, f"{screen} {name}")
    if template:
        struct.pack_into("<I", F, hit[0] + 4, template)
        touched.update(range(hit[0] + 4, hit[0] + 8))


# --- additions at the end of the file ----------------------------------------------------------------
extra, added = bytearray(), []


def append(data):
    at = len(L.D) + len(extra)
    extra.extend(data + b"\0" * (-len(data) % 4))
    return at


def template(source, name, edits, dwords=()):
    """Copy a template under a new name, then change rects inside the copy. Returns its string number."""
    a, b = L.SCR[source]
    block = bytearray(L.D[a:b])
    for old, new in dwords:
        n = 0
        for q in range(0, len(block), 4):
            if struct.unpack_from("<I", block, q)[0] == old:
                struct.pack_into("<I", block, q, new)
                n += 1
        assert n, (source, hex(old))
    for control_name, rect, face in edits:
        c = next(c for c in L.controls(source) if c[2] == control_name)
        struct.pack_into("<4h", block, c[0] - a, *rect)
        if face:
            at = next(c[0] + 8 + 4 * k for k, (v, s) in enumerate(c[7]) if s and s.startswith("P_FONT_"))
            struct.pack_into("<I", block, at - a, word(face))
    data_at = append(block)
    text_at = append(name.encode() + b"\0")
    number = (text_at - P1) // 4
    added.append((number, data_at - TAB, name))
    return number


# --- the radio preset screen, rearranged -------------------------------------------------------------
#   y  98..236  now playing (x 24..528)              | seek down / seek up
#   y 244..314  P1 P2 P3                             | BND / PRESET
#   y 320..390  P4 P5 P6                             | BSM
# Two full-screen start-up logos of other models (named by no layout and no program, by name or number) become backgrounds.
BACKDROP, BT_BACKDROP = "P16_MN_0061", "P16_MN_0057"
TOP, H1, ROW1, ROW2, H2 = 98, 138, 244, 320, 70
CARD_X, CARD_W = (24, 196, 368), 160
OFF = 492                 # below the visible area (the unit's own OutLauncher screen parks an image there)
ROW = template("Prts/Btn/ListSide5_T5M1_RRRLL.lyt", "Prts/Btn/RadioCard.lyt", [
    ("Mark0", (4, 126, 28, 28), None),
    ("Text0", (7, 14, 24, 36), "P_FONT_20x24"), ("Text4", (9, 52, 20, 74), "P_FONT_14x18"), ("Text2", (33, 14, 30, 140), "P_FONT_24x28"),
    ("Text3", (9, 14, 20, 112), "P_FONT_14x18"), ("Text1", (33, 14, 30, 140), "P_FONT_24x28")],
    dwords=[(460 << 16 | 53, CARD_W << 16 | H2), (459 << 16 | 56, CARD_W << 16 | H2)])
tall = [(131 << 16 | 70, 131 << 16 | H1)]
SEEK_UP = template("Prts/Btn/Cmd230.lyt", "Prts/Btn/RadioSeekUp.lyt", [("Image0", ((H1 - 60) // 2, 36, 60, 60), None)], tall)
SEEK_DOWN = template("Prts/Btn/Cmd176.lyt", "Prts/Btn/RadioSeekDown.lyt", [("Image0", ((H1 - 60) // 2, 35, 60, 60), None)], tall)
new_strings = {n: (append(n.encode() + b"\0") - P1) // 4 for n in (BACKDROP, BT_BACKDROP, "P_FONT_32x40")}


def image(screen, name, old, new):
    c = next(c for c in L.controls(screen) if c[2] == name)
    at = next(c[0] + 8 + 4 * k for k, (v, s) in enumerate(c[7]) if s == old)
    struct.pack_into("<I", F, at, new_strings[new])
    touched.update(range(at, at + 4))
    log.append(f"{at:#x} {screen} {name}: image {old} -> {new}")


USER, AREA = "AV/Tuner/UserPresetList.lyt", "AV/Tuner/AreaPresetList.lyt"
for k in range(6):
    instance(USER, f"VList0Btn{k}", (86 + 53 * k, 68, 53, 460), ((ROW1, ROW2)[k // 3], CARD_X[k % 3], H2, CARD_W), ROW)
for screen in (USER, AREA):  # same right-hand column on both lists, so PRESET never jumps
    instance(screen, "SeekUp", (148, 135, 70, 131), (0, 135, H1, 131), SEEK_UP)
    instance(screen, "SeekDown", (148, 0, 70, 131), (0, 0, H1, 131), SEEK_DOWN)
    instance(screen, "Band", (0, 0, 70, 131), (ROW1 - TOP, 0, 70, 131))
    instance(screen, "PresetChange", (0, 135, 70, 131), (ROW1 - TOP, 135, 70, 131))
    instance(screen, "BSM", (74, 0, 70, 266), (ROW2 - TOP, 0, 70, 266))
    control(screen, "ControlPanel", (TOP, 540, ROW2 + 70 - TOP, 266))
control(USER, "Info", (7, 21, TOP + H1 - 7, 507))          # the text area now also covers the card; it stops before the buttons
control(USER, "UserPresetNo", (TOP + 49 - 7, 50 - 21, 40, 46)); font(USER, "UserPresetNo", "P_FONT_28x32")
control(USER, "UserFreq", (TOP + 44 - 7, 118 - 21, 50, 236))
c = next(c for c in L.controls(USER) if c[2] == "UserFreq")
at = next(c[0] + 8 + 4 * k for k, (v, t) in enumerate(c[7]) if t == "P_FONT_22x26")
struct.pack_into("<I", F, at, new_strings["P_FONT_32x40"]); touched.update(range(at, at + 4))
control(USER, "UserStation", (TOP + 10 - 7, 118 - 21, 32, 236))
control(USER, "SingleMark", (TOP + 12 - 7, 488 - 21, 28, 28))
control(USER, "InfoBack", (OFF, 290, 47, 516))
control(USER, "BackImage", (OFF, 0, 320, 832))
control(USER, "BackUp", (0, 0, 483, 832)); image(USER, "BackUp", "P16_AV_0001", BACKDROP)
# Area list: still a scrolling list of six rows, with the wider frequency in its header.
control(AREA, "ListBase", (0, 68, 318, 460))
put(0x2D50C, (1, 0, 318, 528), (1, 68, 318, 460), "AV/TI/BaseOpe.lyt ListBG")
control(AREA, "AreaFreq", (4, 307, 38, 164)); font(AREA, "AreaFreq", "P_FONT_28x32")
control(AREA, "AreaStation", (4, 480, 38, 223))

# Everywhere else a frequency is shown: 99 -> 122 wide so that 102.3MHz fits.
S = "AV/Tuner/SrcPlate.lyt"
control(S, "AreaFreq", (0, 0, 38, 122)); control(S, "AreaStation", (0, 133, 38, 263))
control(S, "UserFreq", (0, 44, 38, 122)); control(S, "UserStation", (0, 177, 38, 186))
S = "AV/Tuner/PsideMap.lyt"
control(S, "AreaFreq", (0, 146, 38, 122)); control(S, "AreaStation", (0, 279, 38, 67))
control(S, "UserFreq", (0, 190, 38, 122)); control(S, "UserStation", (0, 323, 38, 23))
S = "Prts/Btn/ListSide5_T5M1_RRRLL.lyt"
control(S, "Text1", (13, 37, 26, 122)); control(S, "Text3", (13, 170, 26, 263))
control(S, "Text2", (13, 81, 26, 122)); control(S, "Text4", (13, 214, 26, 219))

# --- the Bluetooth Audio screen, rearranged ------------------------------------------------------------
#   y  98..306  cassette (x 24..232) | title, artist, album, progress bar, times (x 240..664) | LST RPT RNDM DSCN
#   y 314..390  back, play, pause, next (x 24..664)                                             | (x 675..806)
BT = "AV/BTAudio/BaseOpe.lyt"
FILL, REELS = 3854, 3783  # numbers of two unused pictures: the bar's filling and the turning reels
LINE = 416


def text_line(source, name, h, face_h):
    """The page's text button without the empty space around it."""
    old = 504 << 16 | 70
    return template(source, name, [("Mark0", ((h - 28) // 2, 6, 28, 28), None), ("Mark1", ((h - 28) // 2, 6, 28, 28), None),
                                   ("Text0", ((h - face_h) // 2, 40, face_h, 370), None)], [(old, LINE << 16 | h)])


def time_bar(name):
    """Copy of the shared time bar with its parts moved, another filling and one more part: the turning reels."""
    a, b = L.SCR["Prts/TimeBar/TimeBar0.lyt"]
    block = bytearray(L.D[a:b])
    places = {  # y, x, h, w; the program sets the width of the filling (0 to 403) and finds every part by name
        "TimePlayed": (266, 272, 28, 76), "TimeLeft": (266, 572, 28, 82), "Marks": (266, 246, 31, 326),
        "MarkPlay": (0, 0, 28, 28), "MarkRepeat": (0, 216, 30, 30), "MarkSong": (0, 242, 30, 30),
        "MarkRandom": (0, 268, 30, 30), "MarkRandom2": (0, 294, 30, 30), "MarkTotal": (OFF - 266, 300, 18, 14),
        "TimeBar": (238, 251, 8, 24), "ScaleBack": (OFF, 32, 12, 405)}
    parts = {c[2]: c[0] - a for c in L.controls("Prts/TimeBar/TimeBar0.lyt")}
    hidden = 0x1F4  # the filling is stored as invisible (no 0x8000 flag), which the parser skips; the program shows it
    assert struct.unpack_from("<2I4h", block, hidden) == (0x03F20004, word("TimeBar"), 349, 33, 8, 24)
    parts["TimeBar"] = hidden + 8
    assert set(parts) == set(places), set(parts) ^ set(places)
    for part, rect in places.items():
        struct.pack_into("<4h", block, parts[part], *rect)
    at = parts["TimeBar"] + 8
    values = struct.unpack_from("<7I", block, at)
    assert values[4:] == (0x00750800, 71, 0x03F28004), values  # picture given by number
    struct.pack_into("<I", block, at + 20, FILL)
    # An animated picture, written like the unit's own BusyMark: class 0x424, one property (0x69) with the number as text.
    sample = L.SCR["Prts/Menu/BusyMark.lyt"][0]
    mark = next(q for q in range(sample, sample + 0x60, 4) if u(q) == 0x04248001)
    assert struct.unpack_from("<2I", L.D, mark + 16) == (0x00698200, 0x800003EA) and block[9] == 5
    text = lambda t: (append(t.encode() + b"\0") - P1) // 4
    block += struct.pack("<2I4h3I", 0x04248001, text("CassetteReels"), 182, 78, 34, 100, 0x00698200, 0x800003EA, text(str(REELS)))
    block[9] = 6  # number of parts
    data_at = append(block)
    number = text(name)
    added.append((number, data_at - TAB, name))
    return number


wide = [(131 << 16 | 70, 154 << 16 | 76)]
PLAYER_L = template("Prts/Btn/Cmd176.lyt", "Prts/Btn/BtPlayerL.lyt", [("Image0", (8, 47, 60, 60), None)], wide)
PLAYER_R = template("Prts/Btn/Cmd230.lyt", "Prts/Btn/BtPlayerR.lyt", [("Image0", (8, 47, 60, 60), None)], wide)
TITLE = text_line("Prts/Btn/Cmd38_T1M1_L.lyt", "Prts/Btn/BtTitle.lyt", 42, 32)
DETAIL = text_line("Prts/Btn/Cmd64_T1M1_L.lyt", "Prts/Btn/BtDetail.lyt", 34, 26)
instance(BT, "TrackBtn", (98, 24, 70, 504), (104, 244, 42, LINE), TITLE)
instance(BT, "ArtistBtn", (168, 24, 70, 504), (148, 244, 34, LINE), DETAIL)
instance(BT, "AlbumBtn", (238, 24, 70, 504), (184, 244, 34, LINE), DETAIL)
instance(BT, "TimeBar", (0, 0, 483, 832), (0, 0, 483, 832), time_bar("Prts/TimeBar/BtTimeBar.lyt"))
control(BT, "TrackText", (266, 350, 28, 54))
control(BT, "TrackNum", (266, 408, 28, 52)); font(BT, "TrackNum", "P_FONT_20x24")
control(BT, "ControlPan", (98, 24, 292, 782))  # its buttons are placed relative to it
for k, (name, old, design) in enumerate((("REVBtn", (161, 11), PLAYER_L), ("PlayBtn", (235, 11), PLAYER_L),
                                         ("PauseBtn", (235, 146), PLAYER_R), ("FFBtn", (161, 146), PLAYER_R))):
    instance(BT, name, (*old, 70, 131), (216, 162 * k, 76, 154), design)
for k, (name, old) in enumerate((("ListBtn", (13, 11)), ("RepeatBtn", (87, 11)), ("RandomBtn", (87, 146)), ("ConnectBtn", (13, 146)))):
    instance(BT, name, (*old, 70, 131), (74 * k, 651, 70, 131))
control(BT, "ButtonBackground", (OFF - 98, 0, 320, 303))
control(BT, "ListBackground", (OFF, 24, 210, 504))
control(BT, "PlateBackground", (0, 0, 483, 832)); image(BT, "PlateBackground", "P16_AV_0001", BT_BACKDROP)

# --- table: the first screen's data moves to the end, which frees room for the new table rows ----------
first_at, first_end = L.SCR["AV/AVAUX/BaseOpe.lyt"]
assert first_at == TAB and u(20) == 0 and 8 * len(added) <= first_end - first_at
moved = append(bytes(F[first_at:first_end]))
struct.pack_into("<I", F, 20, moved - TAB)
F[first_at:first_end] = b"\0" * (first_end - first_at)
for k, (number, offset, name) in enumerate(added):
    struct.pack_into("<2I", F, TAB + 8 * k, number, offset)
struct.pack_into("<H", F, 0, COUNT + len(added))
touched.update(range(first_at, first_end)); touched.update(range(0, 2)); touched.update(range(20, 24))
out = bytes(F) + bytes(extra)

# --- checks, reading the result the way the unit's loader does -----------------------------------------
v = lambda o: struct.unpack_from("<I", out, o)[0]
count, tab, p1 = struct.unpack_from("<H", out, 0)[0], v(4), v(8)
table = {}
for k in range(count):
    number, offset = v(16 + 8 * k) & 0x7FFFFFFF, v(20 + 8 * k)
    at = p1 + 4 * number
    table[out[at:out.index(b"\0", at)].decode()] = tab + offset
assert len(table) == count == len(L.SCR) + len(added)
edited = {s for s in L.SCR if any(q in touched for q in range(*L.SCR[s]))}
for s, (a, b) in L.SCR.items():
    if s not in edited or s == "AV/AVAUX/BaseOpe.lyt":
        assert out[table[s]:table[s] + b - a] == L.D[a:b], s
diff = {i for i in range(len(L.D)) if out[i] != L.D[i]}
assert diff <= touched and out[tab + 0x218:tab + 0x218 + 16] == L.D[TAB + 0x218:TAB + 0x218 + 16]
assert v(8) == L.P1 and v(12) == L.P2
paths.LAYOUT.write_bytes(out)
print("\n".join(log))
print("edited screens/templates:", sorted(edited))
print("added:", [n for _, _, n in added], "| size", len(L.D), "->", len(out), "| changed bytes in place", len(diff))
