"""image.iarc reader/writer with the correct naming: record = (type, name offset, data offset, size)."""
import struct


class Archive:
    def __init__(self, path):
        with open(path, "rb") as handle:
            self.raw = handle.read()
        self.h = struct.unpack_from("<11I", self.raw, 0)
        a, n, names, self.data = self.h[5], self.h[6] // 16, self.h[7], self.h[9]
        self.rec = [struct.unpack_from("<4I", self.raw, a + 16 * i) for i in range(n)]
        self.name = []
        for _, off, _, _ in self.rec:
            end = names + off
            while self.raw[end:end + 2] != b"\0\0":
                end += 2
            self.name.append(self.raw[names + off:end].decode("utf-16le").replace("\\", "/"))

    def blob(self, i):
        _, _, off, size = self.rec[i]
        return self.raw[self.data + off:self.data + off + size]

    def rebuild(self, replacements):
        """Return archive bytes; header, index, names and order stay as they are."""
        head, out = bytearray(self.raw[:self.data]), bytearray()
        for i, (kind, name, _, size) in enumerate(self.rec):
            blob = replacements.get(i, None)
            if blob is None:
                blob = self.blob(i)
            out += b"\0" * (-len(out) % 4)
            struct.pack_into("<4I", head, self.h[5] + 16 * i, kind, name, len(out), len(blob))
            out += blob
        struct.pack_into("<I", head, 40, len(out))
        return bytes(head + out)
