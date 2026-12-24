"""Read-only parser for layoutCreators.dat (screen layouts: control names, y/x/h/w, properties).

  python tools/layouts.py <part of a screen name> [-p]      e.g. UserPresetList -p
"""
import struct
import sys

import paths

D = (paths.EXTRACTED / "layoutCreators.dat").read_bytes()
u = lambda o: struct.unpack_from('<I', D, o)[0]
P1, P2, TAB = u(8), u(12), u(4)
def cstr(k):
    o = P1 + 4 * k
    if not (P1 <= o < P2) or (o > P1 and D[o-1] not in (0, 255)): return None
    s = D[o:o+120].split(b'\0')[0]
    return s.decode('latin1') if all(32 <= c < 127 for c in s) else None
SCR = {}
_e = [(u(o), u(o+4)) for o in range(16, TAB, 8)]
for i, (a, b) in enumerate(_e):
    SCR[cstr(a)] = (TAB + b, TAB + (_e[i+1][1] if i + 1 < len(_e) else P1 - TAB))
def controls(name):
    """(file offset of rect, class, name, y, x, h, w, trailing props) for every named control"""
    a, b = SCR[name]; out = []; o = a
    while o + 16 <= b:
        n, cls, sid, y, x, h, w = struct.unpack_from('<HHIhhhh', D, o)
        s = cstr(sid) if (n & 0x8000 and n & 0x7fff < 64 and cls < 0x2000) else None
        if s and 0 <= h <= 483 and 0 <= w <= 832 and -900 < x < 900 and -500 < y < 500 and (h or w):
            out.append([o + 8, cls, s, y, x, h, w]); o += 16
        else: o += 4
    for i, c in enumerate(out):
        s = c[0] + 8; e = out[i+1][0] - 8 if i + 1 < len(out) else b
        c.append([(u(q), cstr(u(q))) for q in range(s, e, 4)])
    return out
if __name__ == '__main__':
    for n in SCR:
        if sys.argv[1] in n:
            a, b = SCR[n]; print('##', n, hex(a), b - a, 'canvas', struct.unpack_from('<hh', D, a)[::-1])
            for c in controls(n): print('  %#x cls%#x %-26s y%4d x%4d h%4d w%4d' % tuple(c[:7]), [s for v, s in c[7] if s and v > 0x40 and len(s) > 2][:9] if '-p' in sys.argv else '')
