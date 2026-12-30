"""Pure-Python CityHash64 (Google CityHash 1.1.1, 64-bit variant).

This is the hash used by Unreal Engine's IoStore ``FPackageId`` derivation:
the lower-cased UTF-16LE code units of the package path (without extension)
are hashed with CityHash64.  Reference: google/cityhash ``src/city.cc``.

Only the standard library is used so the extractor runs on any Python 3.8+.
"""

from __future__ import annotations

import struct

MASK64 = (1 << 64) - 1

K0 = 0xC3A5C85C97CB3127
K1 = 0xB492B66FBE98F273
K2 = 0x9AE16A3B2F90404F
K_MUL = 0x9DDFEA08EB382D69


def _fetch64(data: bytes, offset: int) -> int:
    return struct.unpack_from("<Q", data, offset)[0]


def _fetch32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def _rotate(value: int, shift: int) -> int:
    value &= MASK64
    if shift == 0:
        return value
    return ((value >> shift) | (value << (64 - shift))) & MASK64


def _shift_mix(value: int) -> int:
    value &= MASK64
    return (value ^ (value >> 47)) & MASK64


def _bswap64(value: int) -> int:
    return int.from_bytes((value & MASK64).to_bytes(8, "little"), "big")


def _hash_len_16(u: int, v: int, mul: int | None = None) -> int:
    if mul is None:
        mul = K_MUL
    a = ((u ^ v) * mul) & MASK64
    a ^= a >> 47
    b = ((v ^ a) * mul) & MASK64
    b ^= b >> 47
    return (b * mul) & MASK64


def _hash_len_0_to_16(s: bytes) -> int:
    length = len(s)
    if length >= 8:
        mul = (K2 + length * 2) & MASK64
        a = (_fetch64(s, 0) + K2) & MASK64
        b = _fetch64(s, length - 8)
        c = (_rotate(b, 37) * mul + a) & MASK64
        d = ((_rotate(a, 25) + b) * mul) & MASK64
        return _hash_len_16(c, d, mul)
    if length >= 4:
        mul = (K2 + length * 2) & MASK64
        a = _fetch32(s, 0)
        return _hash_len_16((length + (a << 3)) & MASK64, _fetch32(s, length - 4), mul)
    if length > 0:
        a = s[0]
        b = s[length >> 1]
        c = s[length - 1]
        y = a + (b << 8)
        z = length + (c << 2)
        return (_shift_mix(((y * K2) & MASK64) ^ ((z * K0) & MASK64)) * K2) & MASK64
    return K2


def _hash_len_17_to_32(s: bytes) -> int:
    length = len(s)
    mul = (K2 + length * 2) & MASK64
    a = (_fetch64(s, 0) * K1) & MASK64
    b = _fetch64(s, 8)
    c = (_fetch64(s, length - 8) * mul) & MASK64
    d = (_fetch64(s, length - 16) * K2) & MASK64
    return _hash_len_16(
        (_rotate((a + b) & MASK64, 43) + _rotate(c, 30) + d) & MASK64,
        (a + _rotate((b + K2) & MASK64, 18) + c) & MASK64,
        mul,
    )


def _hash_len_33_to_64(s: bytes) -> int:
    length = len(s)
    mul = (K2 + length * 2) & MASK64
    a = (_fetch64(s, 0) * K2) & MASK64
    b = _fetch64(s, 8)
    c = _fetch64(s, length - 24)
    d = _fetch64(s, length - 32)
    e = (_fetch64(s, 16) * K2) & MASK64
    f = (_fetch64(s, 24) * 9) & MASK64
    g = _fetch64(s, length - 8)
    h = (_fetch64(s, length - 16) * mul) & MASK64
    u = (_rotate((a + g) & MASK64, 43) + ((_rotate(b, 30) + c) * 9)) & MASK64
    v = ((((a + g) & MASK64) ^ d) + f + 1) & MASK64
    w = (_bswap64(((u + v) & MASK64) * mul) + h) & MASK64
    x = (_rotate((e + f) & MASK64, 42) + c) & MASK64
    y = ((_bswap64(((v + w) & MASK64) * mul) + g) * mul) & MASK64
    z = (e + f + c) & MASK64
    a = (_bswap64(((((x + z) & MASK64) * mul) + y) & MASK64) + b) & MASK64
    b = (_shift_mix((((z + a) & MASK64) * mul + d + h) & MASK64) * mul) & MASK64
    return (b + x) & MASK64


def _weak_hash_len_32_with_seeds(w: int, x: int, y: int, z: int, a: int, b: int) -> tuple[int, int]:
    a = (a + w) & MASK64
    b = _rotate((b + a + z) & MASK64, 21)
    c = a
    a = (a + x + y) & MASK64
    b = (b + _rotate(a, 44)) & MASK64
    return (a + z) & MASK64, (b + c) & MASK64


def _weak_hash_len_32(s: bytes, offset: int, a: int, b: int) -> tuple[int, int]:
    return _weak_hash_len_32_with_seeds(
        _fetch64(s, offset),
        _fetch64(s, offset + 8),
        _fetch64(s, offset + 16),
        _fetch64(s, offset + 24),
        a,
        b,
    )


def cityhash64(data: bytes) -> int:
    """Return the CityHash64 of ``data`` (Google CityHash 1.1.1)."""
    s = bytes(data)
    length = len(s)
    if length <= 32:
        if length <= 16:
            return _hash_len_0_to_16(s)
        return _hash_len_17_to_32(s)
    if length <= 64:
        return _hash_len_33_to_64(s)

    x = _fetch64(s, length - 40)
    y = (_fetch64(s, length - 16) + _fetch64(s, length - 56)) & MASK64
    z = _hash_len_16((_fetch64(s, length - 48) + length) & MASK64, _fetch64(s, length - 24))
    v = _weak_hash_len_32(s, length - 64, length, z)
    w = _weak_hash_len_32(s, length - 32, (y + K1) & MASK64, x)
    x = (x * K1 + _fetch64(s, 0)) & MASK64

    remaining = (length - 1) & ~63
    offset = 0
    while remaining != 0:
        x = (_rotate((x + y + v[0] + _fetch64(s, offset + 8)) & MASK64, 37) * K1) & MASK64
        y = (_rotate((y + v[1] + _fetch64(s, offset + 48)) & MASK64, 42) * K1) & MASK64
        x ^= w[1]
        y = (y + v[0] + _fetch64(s, offset + 40)) & MASK64
        z = (_rotate((z + w[0]) & MASK64, 33) * K1) & MASK64
        v = _weak_hash_len_32_with_seeds(
            _fetch64(s, offset),
            _fetch64(s, offset + 8),
            _fetch64(s, offset + 16),
            _fetch64(s, offset + 24),
            (v[1] * K1) & MASK64,
            (x + w[0]) & MASK64,
        )
        w = _weak_hash_len_32_with_seeds(
            _fetch64(s, offset + 32),
            _fetch64(s, offset + 40),
            _fetch64(s, offset + 48),
            _fetch64(s, offset + 56),
            (z + w[1]) & MASK64,
            (y + _fetch64(s, offset + 16)) & MASK64,
        )
        z, x = x, z
        offset += 64
        remaining -= 64
    return _hash_len_16(
        (_hash_len_16(v[0], w[0]) + _shift_mix(y) * K1 + z) & MASK64,
        (_hash_len_16(v[1], w[1]) + x) & MASK64,
    )


def cityhash64_lower_utf16(text: str) -> int:
    """UE IoStore hash: CityHash64 over lower-cased UTF-16LE code units."""
    return cityhash64(text.lower().encode("utf-16-le"))


def package_id_from_path(package_path: str) -> int:
    """Return the u64 IoStore package id for a /Mount/... package path."""
    return cityhash64_lower_utf16(package_path)
