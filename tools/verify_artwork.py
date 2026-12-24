"""Check build/image.iarc against the factory archive: same records, names, formats and picture sizes."""
import io

from PIL import Image

import paths
from iarc import Archive

REELS = "om/P08_Agif/P08_A_OM_0006.gif"  # the only animation, and the only picture with another size
F, N = Archive(paths.IARC), Archive(paths.ARTWORK)
assert F.name == N.name and F.h[:10] == N.h[:10], "header or names differ"
assert F.raw[44:F.h[5]] == N.raw[44:N.h[5]], "index differs"
assert N.data + N.h[10] == len(N.raw), "data size field wrong"
end = changed = 0
for i, (a, b) in enumerate(zip(F.rec, N.rec)):
    assert a[:2] == b[:2] and b[2] >= end and b[2] % 4 == a[2] % 4 and b[2] + b[3] <= N.h[10], ("record", i)
    end = b[2] + b[3]
    x, y = F.blob(i), N.blob(i)
    if x == y:
        continue
    changed += 1
    p, q = Image.open(io.BytesIO(x)), Image.open(io.BytesIO(y))
    if F.name[i] == REELS:
        assert q.size == (100, 34) and q.n_frames == 4 and q.info["duration"] == 200 and q.info["loop"] == 0
        for k in range(4):
            q.seek(k)
            q.load()
        continue
    q.load()
    assert p.size == q.size and p.format == q.format, F.name[i]
    if x[:2] == b"BM":
        assert len(x) == len(y) and x[:54] == y[:54], F.name[i]
    else:
        assert y[:6] == b"GIF89a" and y[-1:] == b";" and getattr(q, "n_frames", 1) == 1 and getattr(p, "n_frames", 1) == 1, F.name[i]
        assert ("transparency" in p.info) == ("transparency" in q.info), F.name[i]
print("OK:", len(N.rec), "records,", changed, "changed,", len(N.rec) - changed, "byte-identical; size", len(N.raw), "vs factory", len(F.raw))
