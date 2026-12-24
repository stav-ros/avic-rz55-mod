"""LZX compressor for Windows CE ROM blocks: one verbatim block per 4 KB chunk, 64 KB window.

Follows the layout seen in the original initDB.dat: a 16-byte block header
(window bits, output size, stream length, output size), then an LZX stream with the
E8 translation flag set and a translation size of 12,000,000.
"""
import heapq
import struct

E8_SIZE = 12_000_000
MAX_MATCH = 257
MAIN_SYMBOLS = 256 + 32 * 8  # 64 KB window: 32 position slots
LENGTH_SYMBOLS = 249
FOOTER = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13, 14, 14]
BASE = [0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048, 3072,
        4096, 6144, 8192, 12288, 16384, 24576, 32768, 49152]


def e8_forward(data):
    """Inverse of the decoder's x86 CALL translation."""
    out = bytearray(data)
    i = 0
    while i < len(out) - 10:
        if out[i] == 0xE8:
            relative = struct.unpack_from("<i", out, i + 1)[0]
            if -i <= relative < E8_SIZE:
                target = relative + i if relative < E8_SIZE - i else relative - E8_SIZE
                struct.pack_into("<i", out, i + 1, target)
            i += 4
        i += 1
    return bytes(out)


def huffman_lengths(freq, limit):
    """Code lengths of a complete Huffman code with no code longer than limit."""
    freq = list(freq)
    used = [s for s, f in enumerate(freq) if f]
    for s in range(len(freq)):
        if len(used) >= 2:
            break
        if not freq[s]:
            freq[s] = 1
            used.append(s)
    while True:
        heap = [(f, s, (s,)) for s, f in enumerate(freq) if f]
        heapq.heapify(heap)
        lengths = [0] * len(freq)
        order = len(freq)
        while len(heap) > 1:
            f1, _, a = heapq.heappop(heap)
            f2, _, b = heapq.heappop(heap)
            for s in a + b:
                lengths[s] += 1
            heapq.heappush(heap, (f1 + f2, order, a + b))
            order += 1
        if max(lengths) <= limit:
            return lengths
        freq = [(f + 1) // 2 if f else 0 for f in freq]


def canonical(lengths):
    code, previous, codes = 0, 0, [0] * len(lengths)
    for length, symbol in sorted((n, s) for s, n in enumerate(lengths) if n):
        code <<= length - previous
        codes[symbol] = code
        code += 1
        previous = length
    return codes


class BitWriter:
    def __init__(self):
        self.out = bytearray()
        self.value = 0
        self.count = 0

    def put(self, value, bits):
        self.value = (self.value << bits) | (value & ((1 << bits) - 1))
        self.count += bits
        while self.count >= 16:
            self.count -= 16
            self.out += struct.pack("<H", (self.value >> self.count) & 0xFFFF)
        self.value &= (1 << self.count) - 1

    def finish(self):
        if self.count:
            self.put(0, 16 - self.count)
        return bytes(self.out)


def write_lengths(writer, lengths):
    """Send one tree section through its pretree. All previous lengths are zero in a fresh chunk."""
    symbols, i = [], 0
    while i < len(lengths):
        run = 0
        while i + run < len(lengths) and lengths[i + run] == 0:
            run += 1
        if run >= 20:
            take = min(run, 51)
            symbols.append((18, take - 20, 5))
            i += take
        elif run >= 4:
            symbols.append((17, run - 4, 4))
            i += run
        else:
            symbols.append(((17 - lengths[i]) % 17, 0, 0))
            i += 1
    freq = [0] * 20
    for symbol, _, _ in symbols:
        freq[symbol] += 1
    pre = huffman_lengths(freq, 15)
    codes = canonical(pre)
    for length in pre:
        writer.put(length, 4)
    for symbol, extra, bits in symbols:
        writer.put(codes[symbol], pre[symbol])
        if bits:
            writer.put(extra, bits)


def slot_of(formatted):
    slot = len(BASE) - 1
    while BASE[slot] > formatted:
        slot -= 1
    return slot


SLOTS = [slot_of(n) for n in range(4096 + 3)]


def common(data, a, b, limit):
    n = 0
    while n < limit and data[a + n] == data[b + n]:
        n += 1
    return n


def find_matches(data, depth=96):
    """For each position, (length, offset) pairs with increasing length, nearest offset first."""
    heads, found = {}, []
    for i in range(len(data)):
        best, pairs = 2, []
        chain = heads.setdefault(data[i: i + 3], [])
        limit = min(MAX_MATCH, len(data) - i)
        if limit >= 3:
            for j in chain[:-depth - 1:-1]:
                length = common(data, i, j, limit)
                if length > best:
                    pairs.append((length, i - j))
                    best = length
                    if length == limit:
                        break
        chain.append(i)
        found.append(pairs)
    return found


def parse(data, matches, main_cost, length_cost):
    """Cheapest token sequence under the given bit costs. A token is (length, offset) or (1, None)."""
    size = len(data)
    cost = [float("inf")] * (size + 1)
    back = [None] * (size + 1)
    repeats = [None] * (size + 1)
    cost[0], repeats[0] = 0.0, (1, 1, 1)
    i = 0

    def match_cost(length, slot):
        header = length - 2
        bits = main_cost[256 + slot * 8 + min(header, 7)] + FOOTER[slot]
        return bits + (length_cost[header - 7] if header >= 7 else 0)

    def relax(end, value, token, state):
        if value < cost[end]:
            cost[end], back[end], repeats[end] = value, token, state

    while i < size:
        r0, r1, r2 = repeats[i]
        relax(i + 1, cost[i] + main_cost[data[i]], (1, None, i), (r0, r1, r2))
        limit = min(MAX_MATCH, size - i)
        for slot, offset, state in ((0, r0, (r0, r1, r2)), (1, r1, (r1, r0, r2)), (2, r2, (r2, r1, r0))):
            if offset <= i and limit >= 2:
                longest = common(data, i, i - offset, limit)
                for length in range(2, longest + 1):
                    relax(i + length, cost[i] + match_cost(length, slot), (length, offset, i), state)
        previous = 2
        for longest, offset in matches[i]:
            slot = SLOTS[offset + 2]
            if offset in (r0, r1, r2):
                previous = longest
                continue
            for length in range(previous + 1, longest + 1):
                relax(i + length, cost[i] + match_cost(length, slot), (length, offset, i), (offset, r0, r1))
            previous = longest
        i += 1
    tokens, position = [], size
    while position:
        length, offset, start = back[position]
        tokens.append((length, offset, start))
        position = start
    return tokens[::-1]


def symbolise(data, tokens):
    """Turn tokens into (main symbol, length symbol, extra value, extra bits), tracking repeated offsets."""
    r = [1, 1, 1]
    for length, offset, start in tokens:
        if offset is None:
            yield data[start], None, 0, 0
            continue
        extra = 0
        if offset == r[0]:
            slot = 0
        elif offset == r[1]:
            slot, r[0], r[1] = 1, r[1], r[0]
        elif offset == r[2]:
            slot, r[0], r[2] = 2, r[2], r[0]
        else:
            slot = SLOTS[offset + 2]
            extra = offset + 2 - BASE[slot]
            r = [offset, r[0], r[1]]
        header = length - 2
        yield 256 + slot * 8 + min(header, 7), (header - 7 if header >= 7 else None), extra, FOOTER[slot]


def compress_stream(chunk, passes=3):
    data = e8_forward(chunk)
    matches = find_matches(data)
    main_cost = [8] * 256 + [10] * (MAIN_SYMBOLS - 256)
    length_cost = [8] * LENGTH_SYMBOLS
    best = None
    for _ in range(passes):
        symbols = list(symbolise(data, parse(data, matches, main_cost, length_cost)))
        main_freq, length_freq = [0] * MAIN_SYMBOLS, [0] * LENGTH_SYMBOLS
        for main, length, _, _ in symbols:
            main_freq[main] += 1
            if length is not None:
                length_freq[length] += 1
        main_len = huffman_lengths(main_freq, 16)
        length_len = huffman_lengths(length_freq, 16)
        main_code, length_code = canonical(main_len), canonical(length_len)
        writer = BitWriter()
        writer.put(1, 1)
        writer.put(E8_SIZE >> 16, 16)
        writer.put(E8_SIZE & 0xFFFF, 16)
        writer.put(1, 3)  # verbatim block
        writer.put(len(data) >> 8, 16)
        writer.put(len(data) & 0xFF, 8)
        write_lengths(writer, main_len[:256])
        write_lengths(writer, main_len[256:])
        write_lengths(writer, length_len)
        for main, length, extra, bits in symbols:
            writer.put(main_code[main], main_len[main])
            if length is not None:
                writer.put(length_code[length], length_len[length])
            if bits:
                writer.put(extra, bits)
        stream = writer.finish()
        if best is None or len(stream) < len(best):
            best = stream
        main_cost = [n or 14 for n in main_len]
        length_cost = [n or 12 for n in length_len]
    return best


def make_block(chunk):
    stream = compress_stream(chunk)
    return struct.pack("<4I", 16, len(chunk), len(stream), len(chunk)) + stream


def split_blocks(packed):
    """Return (total size, list of stored blocks) of a CE compressed ROM file."""
    total = int.from_bytes(packed[:3], "little")
    count = (total + 4095) // 4096
    ends = [int.from_bytes(packed[3 + 3 * i: 6 + 3 * i], "little") for i in range(count)]
    return total, [packed[s:e] for s, e in zip([3 + 3 * count] + ends[:-1], ends)]


def join_blocks(total, blocks):
    position = 3 + 3 * len(blocks)
    table = bytearray(total.to_bytes(3, "little"))
    for block in blocks:
        position += len(block)
        table += position.to_bytes(3, "little")
    return bytes(table) + b"".join(blocks)
