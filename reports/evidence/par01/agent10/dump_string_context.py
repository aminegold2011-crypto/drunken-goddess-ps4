#!/usr/bin/env python3
"""Dump null-terminated ASCII / UTF-16LE string context around selected file offsets
in the original shipping exe (agent-10 par01 P01-A)."""
import sys

PATH = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"

OFFSETS_ASCII = [0x6c149f8, 0x6c14a10, 0x6c14a20, 0x6c14a38, 0x78a5288, 0x807b52e, 0x807b5cf,
                 0x7552b00, 0x7552b70, 0x7552c98, 0x7552cac, 0x7552cc8, 0x7552f07, 0x75534b0,
                 0x7553fe8, 0x755448c]
OFFSETS_U16 = [0x7554ad0, 0x7554ae2, 0x69e8698, 0x705ecb8, 0x705ece4, 0x705ecf8, 0x7e4c410,
               0x7e4c468, 0x78d37d2, 0x784b7da, 0x78a5288]


def cstr(data, off, maxlen=300):
    end = data.find(b"\0", off, off + maxlen)
    if end < 0:
        end = min(len(data), off + maxlen)
    raw = data[off:end]
    return raw.decode("latin-1", "replace")


def u16str(data, off, maxlen=600):
    # find aligned start: off may point inside the string; walk back while previous u16 is printable
    start = off
    while start >= 2:
        c = data[start - 2:start]
        if len(c) == 2 and c[1] == 0 and 32 <= c[0] < 127:
            start -= 2
        else:
            break
    end = start
    while end + 2 <= len(data) and end - start < maxlen:
        c = data[end:end + 2]
        if c[1] == 0 and 32 <= c[0] < 127:
            end += 2
        else:
            break
    return start, data[start:end].decode("utf-16le", "replace")


def main():
    data = open(PATH, "rb").read()
    print("== ASCII contexts")
    for off in OFFSETS_ASCII:
        print(f"0x{off:x}: {cstr(data, off)!r}")
    print("== UTF-16LE contexts")
    for off in OFFSETS_U16:
        start, s = u16str(data, off)
        print(f"0x{off:x} (str@0x{start:x}): {s!r}")


if __name__ == "__main__":
    main()
