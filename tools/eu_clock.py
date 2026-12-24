"""Local time for the displayed clock: Japan time turned into UTC+n with EU summer time.

Changes only NPSystemTime::GetUserTime in NPCommonLib.dll, which turns the base clock into the time on screen.
The base clock, the GPS time setting, the time zone and the area setting stay Japanese.

  python tools/eu_clock.py 2026 2028 [winter UTC offset]

runs the patched routine in the interpreter (sh4emu.py) and compares it with Python's calendar.
"""
import datetime
import struct
import sys

START, FUNC = 0x417F9C12, 0x417F9B7C
CODE_A = [0x85B1, 0x6303, 0x85B2, 0x6203, 0x85B3, 0x6103, 0xA007, 0x85B4]  # month, weekday, day, hour; bra B
KEEP = 0x417F9C22, 0x417F9C30                                              # the CalcTimeSec call stays as it is
CODE_B = [0x3128,                          # r1 = day - weekday (this week's Sunday)
          0x2228, 0x8B03,                  # Sunday?
          0xE40A, 0x3043, 0x8900, 0x71F9,  # before 10:00 Japan time (01:00 UTC): count it as last week
          0xE419, 0x3143, 0x0429,          # r4 = last Sunday of the month has passed
          0x4300, 0x334C, 0x73F9, 0xE40D, 0x3346, 0x0429,  # r4 = 1 in winter, 0 from late March to late October
          0xE0FA, 0x3048, 0x933B, 0x0037, 0x071A,          # r7 = (-6 - r4) * 3600; -6 is for UTC+2
          0xAFE2, 0x37CC, 0x0009]          # back to the call; r7 += user offset
OLD_A = bytes.fromhex("d3600188028fc36758933c3778270689")
OLD_B = bytes.fromhex("b36336608362366101222940218113602941228113603661238113602941248113603263258133602943268133602781")


def patch(text, address, utc_offset=2):
    """Return a copy of the module's code section with the clock change. utc_offset: winter offset, 0 to 2."""
    data, a, b = bytearray(text), START - address, KEEP[1] - address
    assert data[a:a + 16] == OLD_A and data[b:b + 48] == OLD_B and len(CODE_A) == 8 and len(CODE_B) == 24
    assert struct.unpack_from("<H", data, 0x417F9CCE - address)[0] == 3600
    code = list(CODE_B)
    code[CODE_B.index(0xE0FA)] = 0xE000 | (utc_offset - 8) & 0xFF
    struct.pack_into("<8H", data, a, *CODE_A)
    struct.pack_into("<24H", data, b, *code)
    return bytes(data)


def sites(address):
    return [(START - address, START - address + 16), (KEEP[1] - address, KEEP[1] - address + 48)]


def test(first, last, utc_offset=2):
    import sh4emu
    import sh4re
    module = sh4re.module("npcommonlib.dll")
    machine = sh4emu.Machine()
    for k, (_, address, _, data) in enumerate(module.sections):
        machine.map(address, patch(data, address, utc_offset) if k == 0 else data, k != 0)
    for _, address, _, data in sh4re.module("coredll.dll").sections:  # date conversion helpers used by CalcTimeSec
        machine.map(address, data, True)
    now = [None]

    def backup(m):
        for i in range(8):
            m.wb(m.r[5] + i, 0)
        return 0

    def system(m):
        t = now[0]
        for i, v in enumerate((t.year, t.month, t.isoweekday() % 7, t.day, t.hour, t.minute, t.second, 0)):
            m.ww(m.r[5] + 2 * i, v)
        m.wb(m.r[5] + 16, 1)
        return 0
    machine.hooks.update({0x417F8854: backup, 0x417F80DC: system})
    out, hour, count = sh4emu.RAM + 0x1000, datetime.timedelta(hours=1), 0
    sunday = lambda y, m: next(datetime.datetime(y, m, d, 1) for d in range(31, 24, -1) if datetime.date(y, m, d).weekday() == 6)
    for year in range(first, last):
        t, end = datetime.datetime(year, 1, 1, 0, 59, 58), datetime.datetime(year + 1, 1, 1)
        while t < end:
            now[0] = t
            utc = t - 9 * hour
            summer = sunday(utc.year, 3) <= utc < sunday(utc.year, 10)
            want = utc + (utc_offset + summer) * hour
            assert machine.call(FUNC, [sh4emu.RAM + 0x100, out]) == 0
            got = [machine.rw(out + 2 * i) for i in range(7)]
            h12 = want.hour % 12 or 12
            assert got[:2] + got[3:4] + got[5:7] == [want.year, want.month, want.day, want.minute, want.second], (t, got, want)
            assert got[2] == want.isoweekday() % 7 and got[4] in (want.hour, h12), (t, got, want)
            count += 1
            t += hour if t.day >= 24 and t.month in (3, 10) or t.day in (1, 28, 29, 31) else 7 * hour
    return count


if __name__ == "__main__":
    years, offset = [int(v) for v in sys.argv[1:3]], int(sys.argv[3]) if len(sys.argv) > 3 else 2
    print("OK", test(*years, offset), f"times checked, {years[0]} to {years[1] - 1}, UTC+{offset}")
