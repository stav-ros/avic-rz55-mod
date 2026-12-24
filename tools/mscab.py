"""Decode raw LZX streams with Microsoft's own decoder by wrapping them in a CAB for expand.exe."""
import pathlib
import struct
import subprocess
import tempfile

LZX_WINDOW_BITS = 16


def decode(streams):
    """streams: list of (lzx_bytes, output_size). Returns the decoded bytes of each stream."""
    count = len(streams)
    names = [f"{i:05d}\0".encode() for i in range(count)]
    folders_at = 36
    files_at = folders_at + 8 * count
    data_at = files_at + sum(16 + len(n) for n in names)
    folders, files, blocks, position = bytearray(), bytearray(), bytearray(), data_at
    for index, ((stream, size), name) in enumerate(zip(streams, names)):
        folders += struct.pack("<IHH", position, 1, 3 | (LZX_WINDOW_BITS << 8))
        files += struct.pack("<IIHHHH", size, 0, index, 0x5A21, 0, 0x20) + name
        block = struct.pack("<IHH", 0, len(stream), size) + stream
        blocks += block
        position += len(block)
    header = struct.pack("<4sIIIIIBBHHHHH", b"MSCF", 0, position, 0, files_at, 0, 3, 1, count, count, 0, 0, 0)
    with tempfile.TemporaryDirectory() as folder:
        cab = pathlib.Path(folder) / "blocks.cab"
        out = pathlib.Path(folder) / "out"
        out.mkdir()
        cab.write_bytes(header + folders + files + blocks)
        run = subprocess.run([r"C:\Windows\System32\expand.exe", str(cab), "-F:*", str(out)],
                             capture_output=True, text=True)
        if run.returncode:
            raise RuntimeError(f"expand.exe failed: {run.stdout[-500:]}")
        return [(out / f"{i:05d}").read_bytes() for i in range(count)]
