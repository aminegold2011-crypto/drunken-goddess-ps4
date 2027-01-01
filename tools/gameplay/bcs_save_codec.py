#!/usr/bin/env python3
"""Reference Python codec for the recovered Drunken Goddess Reflux save format.

Task p12 (agent-52).  Independent implementation of the UE 5.8 ``GVAS``
save stream emitted by ``SaveGameToMemory``/``SaveGameToSlot`` in the shipping
executable (image base 0x140000000):

  * GVAS header: magic ``GVAS``, FileVersion 3, UE4/UE5 versions, FEngineVersion,
    custom-version format 3 + custom version table, save class name FString.
  * One leading byte after the class name, tagged property list, ``None``
    terminator, four-byte trailer (all observed verbatim; semantics of the
    leading byte / trailer are not decoded and are preserved by this codec).
  * Tagged property grammar: FString name, type tree (FString type name, i32
    child count, recursive children), i32 payload size, u8 tag, payload.
  * Typed BCS schemas recovered from reflected property names/types and
    original-build captures: BCS_SaveGame (46 properties, nested
    BCS_SearchSaveState 12 properties + array-of-struct element schemas),
    BCS_SystemSaveGame (2 properties), BCS_GameUserSettings (18 properties).
  * Lossless ``GameUserSettings.ini`` document model + typed BCS section.
  * Save path / slot helpers for the Windows layout recovered from the exe.

Confidence labels used in the companion docs: this module implements what is
confirmed by original-build bytes and exe disassembly, plus explicitly labelled
host policy where the port is stricter than the original loader.

Only the Python standard library is used.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import posixpath
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------

ERROR_CODES = (
    "INVALID_ENVELOPE",
    "UNSUPPORTED_VERSION",
    "PARSE_ERROR",
    "KIND_MISMATCH",
    "VALIDATION_FAILED",
)


class CodecError(Exception):
    """Structured codec error with a stable error code."""

    def __init__(self, code: str, message: str):
        assert code in ERROR_CODES, code
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


def _parse_error(msg: str) -> CodecError:
    return CodecError("PARSE_ERROR", msg)


def _validation(msg: str) -> CodecError:
    return CodecError("VALIDATION_FAILED", msg)


def _mismatch(msg: str) -> CodecError:
    return CodecError("KIND_MISMATCH", msg)


# ---------------------------------------------------------------------------
# Recovered constants (shipping UE 5.8 build)
# ---------------------------------------------------------------------------

IMAGE_BASE = 0x140000000
GVAS_MAGIC = b"GVAS"
SAVE_FILE_VERSION = 3
UE4_VERSION = 522
UE5_VERSION = 1018
ENGINE_MAJOR = 5
ENGINE_MINOR = 8
ENGINE_PATCH = 4
ENGINE_CHANGELIST = 58902052  # 0x0382c624
ENGINE_BRANCH = "++UE5+Release-5.8"
CUSTOM_VERSION_FORMAT = 3

# SaveDataVersion values written by the live original game (captured from the
# shipping exe on Windows, agent-39 par06 evidence, re-verified byte-exact by
# fix10 agents 33/43): GameData -> 19; SystemData -> 1 with CultureName "en".
# The class/CDO default stays 0 (the pinned zero-property default fixtures omit
# the property); these are the values a fresh save carries when written.
FRESH_SAVE_DATA_VERSION_GAME = 19
FRESH_SAVE_DATA_VERSION_SYSTEM = 1
FRESH_SYSTEM_CULTURE = "en"

# Exact 83-entry custom version table captured from the writer output
# (header bytes 0x038..0x6b3 of the default capture; header serializer
# 0x1428a2480 -> FCustomVersionContainer serializer 0x1412fb1f0).
CUSTOM_VERSIONS: tuple[tuple[str, int], ...] = (
    ("22d5549cbe4f26a846072194d082b461", 44),
    ("a35c9162f74b8e1cc7120ea3f79d21c8", 44),
    ("240d40cc7b4ee9e083a2f99b27c0c0dc", 0),
    ("e432d8b00d4f891fb77ecfaca24afd36", 10),
    ("2843c6e1534d2ca2868e6ca38cbd1764", 0),
    ("3cc15e37fb48e406f08400b57e712a26", 4),
    ("ed68b0e4e94294f40bda31a241bb462e", 40),
    ("3f74fccf8044b043df14919373201d17", 37),
    ("b5492bb0e94420bbb73204a36003e452", 3),
    ("5c10e4a4b549a159c440c5a7eedf7e54", 0),
    ("c931c839dc47e65a179c449a7c8e1c3e", 0),
    ("331bf078984feaebea84b4b9a25ab9cc", 20),
    ("0f383166e0434d2d27cf09805aa95669", 0),
    ("9f8bf812fc4a75880cd97ca629bd3a38", 49),
    ("4ce75a7b104c70d2985758a95a2a210b", 13),
    ("186929d7dd4bd61da864e29d8438c13c", 3),
    ("7852a1c2fe4ae7bfff90176c55f71d53", 1),
    ("d4a3ac6ec14cec40ed8b86b7c58f4209", 3),
    ("dd75e5292746a3e076d2109deadc2c23", 17),
    ("5da643af4749d37f8e3e739805bbc1d9", 15),
    ("ec6c266b8f4bc71ed9e40ba307fc4209", 1),
    ("613df70dea473fa2e98927b79a49410c", 1),
    ("86181d60844f64acded316aad6c7ea0d", 268),
    ("5b2cbc8de043a754bbfc68a76090a27d", 8),
    ("b7064c5bf84a632470bf5b80ddd0f5cd", 15),
    ("686308e7584c236b701b3984915e2616", 20),
    ("d6bcff9d58014f49821221e288a8923c", 11),
    ("acd0aef26f41fe9a7faa6486fcd626fa", 1),
    ("0b1f4f17a545c6b4e82e3fb17d91fbd0", 10),
    ("834af9356c4058e2f50918a37c241096", 41),
    ("6ec18fb6e2421b8b5c2153b4fe448805", 1),
    ("0685e1b2c2cf7342bbf44ea507ba8b75", 1),
    ("3689f564ba421bfd897296ba4efad0d5", 1),
    ("81d57d69ab414fe6ec514aaa28b6b7be", 123),
    ("425e9bd8464dbd24a8ac1284791764df", 68),
    ("525dda5948493212785978b88be9b870", 9),
    ("27d80e6f954809a68d99919ca40e1890", 2),
    ("e38bd5308242ea9559b1e3a66ab0ebd8", 1),
    ("e79e7f713a49b0e93291b3880781381b", 24),
    ("aa1c1ee25e4247afd46abf89bba8444c", 0),
    ("7e154a13a349e2d53c844e8d319efe98", 5),
    ("fc09c46886499570d2ac6389835186c4", 3),
    ("2e20139579b2a1ebbae57ff1f2c390ab", 5),
    ("1c1be3b6ec119fd2859f7e85e270996f", 1),
    ("40eb564adc11f5107e34d392e76ac9b2", 3),
    ("f215c2dcd04cb46ca0a29396236d6abe", 2),
    ("8a991784ec43c0bb19d1b38122272d07", 19),
    ("004a8ad7974658e8b519a8bab4467d48", 18),
    ("86f879551f4c3a937b08ba832fb96163", 2),
    ("52be2f610b4053da914f0d917c85b19f", 1),
    ("0153d279f841af47e710cfad165c4197", 2),
    ("753f4e80494b8870068cd6a4dcb67e3c", 5),
    ("f448d01e684c2e2fa453d0892d108ff1", 1),
    ("eab762a43a4e99f41fecc199b2e12482", 4),
    ("4f359d502f49e6f6b28549a71c633c07", 0),
    ("bdfdb52e104dac018ff33681daa59333", 5),
    ("78563412785634127856341278563412", 5),
    ("8ee1af23584ee14c52c2618db7be53b9", 11),
    ("3ef0a495e4490b7e56d343bad987ff94", 7),
    ("194d0c4370495471699b6987e5b090df", 15),
    ("bd32feaa144c9553255e6ab6ddd13210", 1),
    ("f20a68fba34bef59b519a8ba3d44c873", 2),
    ("0eb75099174e1ab40dfaccbbd67f8157", 1),
    ("fa7af5fc8342765058e6a9b9322da0ff", 93),
    ("3113e22823471f5064fa10811eda10ea", 19),
    ("def0c460344c268b017293aacc09ff5d", 1),
    ("a98ccb8b7c492b64549875abe15c8744", 1),
    ("27c22654b245314b1fed9b9b26b17f32", 2),
    ("ed0a3111614d552ea39a67af2c08a1c5", 17),
    ("ed0a3111614d552ea39a67af2a08a1c5", 7),
    ("4e7ce782a5432333c5136bb4f30d3197", 0),
    ("7b47250901403d7673d6919d11b4750b", 1),
    ("1b218842c6164845b267761a002a7a50", 1),
    ("e7a30463594f5900bd21fc8c4efd2177", 0),
    ("9b9549dce74dc05388ea5691395d7c5e", 25),
    ("fb0c82a75943a720142c548c50cf2396", 43),
    ("1a5c8ae60dcac342b24114b0ddf2c128", 33),
    ("85d2f3b7085e1c4a719f6b2d148a0ec5", 6),
    ("aae1ed937573ca10288af94da057b149", 14),
    ("78bbdff6e4a050bb4db8184023afcb60", 14),
    ("9b3549dce74dc05388ea2691395d1c5e", 0),
    ("965196abfc08d8458d22d7b79e56ad78", 1),
    ("cdb08acbde4b8ce7931362a862efe914", 0),
)

BCS_PACKAGE = "/Script/Bacchus"
COREUOBJECT_PACKAGE = "/Script/CoreUObject"
CLASS_SAVEGAME = "/Script/Bacchus.BCS_SaveGame"
CLASS_SYSTEM_SAVEGAME = "/Script/Bacchus.BCS_SystemSaveGame"
CLASS_GAME_USER_SETTINGS = "/Script/Bacchus.BCS_GameUserSettings"

# Recovered slot constants.
SLOT_GAME_DATA = "GameData"          # BCS_SaveGame, subsystem +0x3f8
SLOT_CHALLENGE_DATA = "ChallengeData"  # challenge save, subsystem +0x408
SLOT_SYSTEM_DATA = "SystemData"      # BCS_SystemSaveGame
SLOT_NAMES = (SLOT_GAME_DATA, SLOT_CHALLENGE_DATA, SLOT_SYSTEM_DATA)

# Host/port policy limits (explicitly not original-loader behaviour).
MAX_CUSTOM_VERSIONS = 4096
MAX_TYPE_TREE_DEPTH = 32
MAX_TYPE_TREE_CHILDREN = 256
MAX_CONTAINER_COUNT = 1_000_000

# ---------------------------------------------------------------------------
# UE FString wire encoding
# ---------------------------------------------------------------------------


class FString:
    """UE FString wire value.

    ``raw`` is the exact payload after the i32 length (includes the trailing
    NUL for non-empty strings, in ANSI bytes or UTF-16LE).  Parsed strings keep
    their exact raw bytes so parse -> serialize is byte-exact for arbitrary
    ANSI payloads as well as UTF-16 strings.
    """

    __slots__ = ("raw", "utf16", "text")

    def __init__(self, raw: bytes, utf16: bool, text: str):
        self.raw = raw
        self.utf16 = utf16
        self.text = text

    @classmethod
    def empty(cls) -> "FString":
        return cls(b"", False, "")

    @classmethod
    def from_text(cls, text: str) -> "FString":
        if not isinstance(text, str):
            raise _validation(f"FString value must be str, got {type(text).__name__}")
        if text == "":
            return cls.empty()
        try:
            raw = text.encode("ascii") + b"\x00"
            return cls(raw, False, text)
        except UnicodeEncodeError:
            raw = (text + "\x00").encode("utf-16-le")
            return cls(raw, True, text)

    @classmethod
    def decode(cls, raw: bytes, utf16: bool) -> "FString":
        if utf16:
            if len(raw) % 2:
                raise _parse_error("UTF-16 FString payload has odd byte length")
            text = raw.decode("utf-16-le", errors="surrogatepass").rstrip("\x00")
        else:
            text = raw.decode("latin-1").rstrip("\x00")
        return cls(raw, utf16, text)

    def encode(self) -> bytes:
        if not self.raw:
            return struct.pack("<i", 0)
        if self.utf16:
            if len(self.raw) % 2:
                raise _validation("UTF-16 FString payload has odd byte length")
            return struct.pack("<i", -(len(self.raw) // 2)) + self.raw
        return struct.pack("<i", len(self.raw)) + self.raw

    def __eq__(self, other: object) -> bool:
        return isinstance(other, FString) and self.raw == other.raw and self.utf16 == other.utf16

    def __repr__(self) -> str:
        return f"FString({self.text!r}, utf16={self.utf16})"


def encode_fstring(text: str) -> bytes:
    """Canonical encode for a newly written string."""
    return FString.from_text(text).encode()


def parse_fstring_at(data: bytes, pos: int, what: str = "FString") -> tuple[FString, int]:
    if pos + 4 > len(data):
        raise _parse_error(f"truncated {what} length at offset {pos}")
    (n,) = struct.unpack_from("<i", data, pos)
    pos += 4
    if n == 0:
        return FString.empty(), pos
    if n > 0:
        if n > len(data) - pos:
            raise _parse_error(f"truncated {what} data at offset {pos} (need {n}, have {len(data) - pos})")
        raw = data[pos:pos + n]
        pos += n
        return FString.decode(raw, False), pos
    units = -n
    if units > (len(data) - pos) // 2:
        raise _parse_error(f"truncated UTF-16 {what} data at offset {pos}")
    nbytes = units * 2
    raw = data[pos:pos + nbytes]
    pos += nbytes
    return FString.decode(raw, True), pos


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LoadPolicy:
    """Container acceptance policy.

    strict=True is the port's default policy (documented host policy, stricter
    than the original loader): FileVersion must be 3, UE4Version >= 522 and
    UE5Version >= 1018.  strict=False mirrors the original loader's observed
    tolerance: FileVersion >= 3 is parsed with the same layout and package
    versions are not rejected (probe31 observed v4, UE4 523 and UE5 1019
    accepted; no upper bound exists in 0x142890130).  ``SaveDataVersion`` is
    typed game data, not a header field: neither policy caps it (see
    ``_validate_save_data_version``).
    """

    strict: bool = True
    #: Optional host sanity bound; None mirrors the original loader, which has
    #: no upper bound on FileVersion (0x1428902f1 compares only ``< 3``).
    max_file_version: int | None = 64


DEFAULT_POLICY = LoadPolicy(strict=True)
# Observed original-loader tolerance: FileVersion >= 3 all take the same v3
# parse path with no upper bound (probe31 accepted 4); package versions are
# not floor-checked.  See docs/gameplay/save_format_recovered.md section 4.
ORIGINAL_TOLERANT_POLICY = LoadPolicy(strict=False, max_file_version=None)


@dataclass
class GvasHeader:
    magic: bytes = GVAS_MAGIC
    file_version: int = SAVE_FILE_VERSION
    ue4_version: int = UE4_VERSION
    ue5_version: int = UE5_VERSION
    engine_major: int = ENGINE_MAJOR
    engine_minor: int = ENGINE_MINOR
    engine_patch: int = ENGINE_PATCH
    engine_changelist: int = ENGINE_CHANGELIST
    engine_branch: FString = field(default_factory=lambda: FString.from_text(ENGINE_BRANCH))
    custom_version_format: int = CUSTOM_VERSION_FORMAT
    custom_versions: list[tuple[str, int]] = field(
        default_factory=lambda: list(CUSTOM_VERSIONS)
    )
    class_name: FString = field(default_factory=lambda: FString.from_text(CLASS_SAVEGAME))


# ---------------------------------------------------------------------------
# Generic GVAS AST
# ---------------------------------------------------------------------------


@dataclass
class TypeNode:
    name: FString
    children: list["TypeNode"] = field(default_factory=list)

    def sig(self) -> tuple:
        return (self.name.text, tuple(c.sig() for c in self.children))

    @staticmethod
    def from_sig(sig: tuple) -> "TypeNode":
        name, children = sig
        return TypeNode(FString.from_text(name), [TypeNode.from_sig(c) for c in children])


@dataclass
class GvasProperty:
    name: FString
    type_tree: TypeNode
    size: int
    tag: int
    payload: bytes

    @staticmethod
    def make(name: str, desc: tuple, tag: int, payload: bytes) -> "GvasProperty":
        tree_sig = desc_tree_sig(desc)
        return GvasProperty(
            name=FString.from_text(name),
            type_tree=TypeNode.from_sig(tree_sig),
            size=len(payload),
            tag=tag,
            payload=payload,
        )


@dataclass
class GvasDocument:
    header: GvasHeader
    class_leading_byte: int
    properties: list[GvasProperty]
    trailer: bytes


class _Reader:
    __slots__ = ("data", "pos", "what")

    def __init__(self, data: bytes, what: str = "stream"):
        self.data = data
        self.pos = 0
        self.what = what

    def remaining(self) -> int:
        return len(self.data) - self.pos

    def need(self, n: int, label: str) -> None:
        if n < 0:
            raise _parse_error(f"negative length {n} for {label} at offset {self.pos}")
        if n > len(self.data) - self.pos:
            raise _parse_error(
                f"truncated {label} at offset {self.pos} "
                f"(need {n}, have {len(self.data) - self.pos})"
            )

    def read(self, n: int, label: str) -> bytes:
        self.need(n, label)
        out = self.data[self.pos:self.pos + n]
        self.pos += n
        return out

    def u8(self, label: str) -> int:
        self.need(1, label)
        v = self.data[self.pos]
        self.pos += 1
        return v

    def u16(self, label: str) -> int:
        self.need(2, label)
        (v,) = struct.unpack_from("<H", self.data, self.pos)
        self.pos += 2
        return v

    def i32(self, label: str) -> int:
        self.need(4, label)
        (v,) = struct.unpack_from("<i", self.data, self.pos)
        self.pos += 4
        return v

    def u32(self, label: str) -> int:
        self.need(4, label)
        (v,) = struct.unpack_from("<I", self.data, self.pos)
        self.pos += 4
        return v

    def u64(self, label: str) -> int:
        self.need(8, label)
        (v,) = struct.unpack_from("<Q", self.data, self.pos)
        self.pos += 8
        return v

    def fstring(self, label: str) -> FString:
        value, new_pos = parse_fstring_at(self.data, self.pos, label)
        self.pos = new_pos
        return value

    def subreader(self, n: int, label: str) -> "_Reader":
        return _Reader(self.read(n, label), label)


def parse_header(r: _Reader, policy: LoadPolicy) -> GvasHeader:
    if r.remaining() < 4:
        raise CodecError("INVALID_ENVELOPE", "file shorter than 4-byte magic")
    magic = r.read(4, "magic")
    if magic != GVAS_MAGIC:
        raise CodecError(
            "INVALID_ENVELOPE",
            f"bad magic {magic!r} (expected {GVAS_MAGIC!r}, dword 0x53415647)",
        )
    file_version = r.i32("FileVersion")
    if file_version < 3:
        # 0x142890130 takes a legacy branch (CreateUE4Version + single i32
        # package version) for FileVersion < 3; that legacy layout is not
        # used by the shipping writer and probe31 observed v2 rejected.
        raise CodecError(
            "UNSUPPORTED_VERSION",
            f"FileVersion {file_version} is older than the recovered v3 layout",
        )
    if policy.strict and file_version != SAVE_FILE_VERSION:
        raise CodecError(
            "UNSUPPORTED_VERSION",
            f"FileVersion {file_version} refused by strict policy (expected 3)",
        )
    if policy.max_file_version is not None and file_version > policy.max_file_version:
        raise CodecError(
            "UNSUPPORTED_VERSION",
            f"FileVersion {file_version} exceeds sanity bound {policy.max_file_version}",
        )
    # FileVersion >= 3: FPackageFileVersion is two i32s (0x1412a15c0).
    ue4_version = r.i32("UE4Version")
    ue5_version = r.i32("UE5Version")
    if policy.strict:
        if ue4_version < UE4_VERSION:
            raise CodecError(
                "UNSUPPORTED_VERSION",
                f"UE4Version {ue4_version} below strict minimum {UE4_VERSION}",
            )
        if ue5_version < UE5_VERSION:
            raise CodecError(
                "UNSUPPORTED_VERSION",
                f"UE5Version {ue5_version} below strict minimum {UE5_VERSION}",
            )
    # FEngineVersion serializer 0x1412a1690.
    engine_major = r.u16("EngineMajor")
    engine_minor = r.u16("EngineMinor")
    engine_patch = r.u16("EnginePatch")
    engine_changelist = r.u32("EngineChangelist")
    engine_branch = r.fstring("EngineBranch")
    # FileVersion >= 2: 4-byte custom-version format value; the loader
    # (0x1428903ad..0x142890412) reads an i32 and passes its low byte as r8b
    # to the FCustomVersionContainer serializer 0x1412fb1f0, followed by the
    # container itself.
    custom_version_format = r.i32("CustomVersionFormat")
    if custom_version_format != CUSTOM_VERSION_FORMAT:
        raise CodecError(
            "UNSUPPORTED_VERSION",
            f"CustomVersionFormat {custom_version_format} not supported (only 3)",
        )
    count = r.i32("CustomVersionCount")
    if count < 0 or count > MAX_CUSTOM_VERSIONS:
        raise _parse_error(f"invalid CustomVersionCount {count}")
    if count * 20 > r.remaining():
        raise _parse_error(
            f"custom version table truncated: count {count} needs {count * 20} bytes, "
            f"have {r.remaining()}"
        )
    custom_versions: list[tuple[str, int]] = []
    for _ in range(count):
        guid = r.read(16, "custom version GUID")
        version = r.i32("custom version number")
        custom_versions.append((guid.hex(), version))
    class_name = r.fstring("SaveGameClassName")
    return GvasHeader(
        magic=magic,
        file_version=file_version,
        ue4_version=ue4_version,
        ue5_version=ue5_version,
        engine_major=engine_major,
        engine_minor=engine_minor,
        engine_patch=engine_patch,
        engine_changelist=engine_changelist,
        engine_branch=engine_branch,
        custom_version_format=custom_version_format,
        custom_versions=custom_versions,
        class_name=class_name,
    )


def serialize_header(header: GvasHeader) -> bytes:
    if header.magic != GVAS_MAGIC:
        raise _validation(f"header magic must be {GVAS_MAGIC!r}")
    if header.file_version < 3:
        raise CodecError(
            "UNSUPPORTED_VERSION",
            f"writer emits FileVersion 3, refusing {header.file_version}",
        )
    if header.custom_version_format != CUSTOM_VERSION_FORMAT:
        raise CodecError(
            "UNSUPPORTED_VERSION",
            f"writer supports CustomVersionFormat 3, got {header.custom_version_format}",
        )
    if not (0 <= header.engine_changelist <= 0xFFFFFFFF):
        raise _validation("EngineChangelist out of u32 range")
    for label, val in (
        ("EngineMajor", header.engine_major),
        ("EngineMinor", header.engine_minor),
        ("EnginePatch", header.engine_patch),
    ):
        if not (0 <= val <= 0xFFFF):
            raise _validation(f"{label} out of u16 range")
    out = bytearray(header.magic)
    out += struct.pack("<i", header.file_version)
    out += struct.pack("<ii", header.ue4_version, header.ue5_version)
    out += struct.pack(
        "<HHHI",
        header.engine_major,
        header.engine_minor,
        header.engine_patch,
        header.engine_changelist,
    )
    out += header.engine_branch.encode()
    out += struct.pack("<i", header.custom_version_format)
    if len(header.custom_versions) > MAX_CUSTOM_VERSIONS:
        raise _validation("custom version table too large")
    out += struct.pack("<i", len(header.custom_versions))
    for guid_hex, version in header.custom_versions:
        try:
            guid = bytes.fromhex(guid_hex)
        except ValueError as exc:
            raise _validation(f"invalid custom version GUID {guid_hex!r}") from exc
        if len(guid) != 16:
            raise _validation(f"custom version GUID must be 16 bytes: {guid_hex!r}")
        if not (-0x80000000 <= version <= 0x7FFFFFFF):
            raise _validation(f"custom version number out of i32 range: {version}")
        out += guid
        out += struct.pack("<i", version)
    out += header.class_name.encode()
    return bytes(out)


# ---------------------------------------------------------------------------
# Property lists
# ---------------------------------------------------------------------------


def parse_type_node(r: _Reader, depth: int = 0) -> TypeNode:
    if depth > MAX_TYPE_TREE_DEPTH:
        raise _parse_error("type tree nesting exceeds limit")
    name = r.fstring("type name")
    count = r.i32("type child count")
    if count < 0 or count > MAX_TYPE_TREE_CHILDREN:
        raise _parse_error(f"invalid type tree child count {count}")
    if count > r.remaining() // 8:
        raise _parse_error(
            f"type tree child count {count} exceeds remaining input ({r.remaining()} bytes)"
        )
    children = [parse_type_node(r, depth + 1) for _ in range(count)]
    return TypeNode(name, children)


def encode_type_node(node: TypeNode) -> bytes:
    if len(node.children) > MAX_TYPE_TREE_CHILDREN:
        raise _validation("type tree has too many children")
    out = bytearray(node.name.encode())
    out += struct.pack("<i", len(node.children))
    for child in node.children:
        out += encode_type_node(child)
    return bytes(out)


def parse_property_list(r: _Reader) -> list[GvasProperty]:
    props: list[GvasProperty] = []
    seen: set[str] = set()
    while True:
        name = r.fstring("property name")
        if name.text == "None":
            return props
        if name.text in seen:
            raise _parse_error(f"duplicate property name {name.text!r} in property list")
        seen.add(name.text)
        tree = parse_type_node(r)
        size = r.i32("property payload size")
        if size < 0 or size > r.remaining() - 1:
            raise _parse_error(
                f"property {name.text!r} declares invalid payload size {size} "
                f"(remaining {r.remaining()})"
            )
        tag = r.u8("property tag")
        payload = r.read(size, f"property {name.text!r} payload")
        props.append(GvasProperty(name, tree, size, tag, payload))


def encode_property(prop: GvasProperty) -> bytes:
    if not (0 <= prop.tag <= 0xFF):
        raise _validation(f"property {prop.name.text!r} tag out of u8 range")
    if len(prop.payload) != prop.size:
        # Parsed properties always have size == len(payload); if a caller
        # built one by hand the wire size is authoritative as len(payload).
        prop.size = len(prop.payload)
    out = bytearray(prop.name.encode())
    out += encode_type_node(prop.type_tree)
    out += struct.pack("<i", prop.size)
    out += bytes([prop.tag])
    out += prop.payload
    return bytes(out)


# ---------------------------------------------------------------------------
# Generic document parse / serialize
# ---------------------------------------------------------------------------


def parse_gvas(data: bytes, policy: LoadPolicy = DEFAULT_POLICY) -> GvasDocument:
    """Parse a complete GVAS save stream (header + object payload)."""
    r = _Reader(data, "GVAS stream")
    header = parse_header(r, policy)
    leading = r.u8("post-class leading byte")
    props = parse_property_list(r)
    if r.remaining() < 4:
        raise _parse_error(
            f"truncated 4-byte trailer after 'None' terminator ({r.remaining()} bytes left)"
        )
    if r.remaining() > 4:
        raise _parse_error(
            f"{r.remaining() - 4} unexpected trailing bytes after 4-byte trailer"
        )
    trailer = r.read(4, "trailer")
    return GvasDocument(header=header, class_leading_byte=leading, properties=props, trailer=trailer)


def serialize_gvas(doc: GvasDocument) -> bytes:
    if not (0 <= doc.class_leading_byte <= 0xFF):
        raise _validation("class_leading_byte out of u8 range")
    if len(doc.trailer) != 4:
        raise _validation(f"trailer must be exactly 4 bytes, got {len(doc.trailer)}")
    out = bytearray(serialize_header(doc.header))
    out.append(doc.class_leading_byte)
    for prop in doc.properties:
        out += encode_property(prop)
    out += FString.from_text("None").encode()
    out += doc.trailer
    return bytes(out)


def default_header(class_name: str = CLASS_SAVEGAME) -> GvasHeader:
    return GvasHeader(class_name=FString.from_text(class_name))


# ---------------------------------------------------------------------------
# Typed schema descriptors
# ---------------------------------------------------------------------------

# Descriptor tuples:
#   ("int",) ("uint32",) ("int64",) ("uint64",) ("float",) ("double",)
#   ("bool",) ("str",) ("name",) ("datetime",) ("intpoint",)
#   ("enum", enum_name) ("struct", struct_schema_name)
#   ("array", element_desc) ("map", key_desc, value_desc)

DESC_INT = ("int",)
DESC_UINT32 = ("uint32",)
DESC_INT64 = ("int64",)
DESC_UINT64 = ("uint64",)
DESC_FLOAT = ("float",)
DESC_DOUBLE = ("double",)
DESC_BOOL = ("bool",)
DESC_STR = ("str",)
DESC_NAME = ("name",)
DESC_DATETIME = ("datetime",)
DESC_INTPOINT = ("intpoint",)
DESC_ARRAY_INT = ("array", DESC_INT)
DESC_ARRAY_NAME = ("array", DESC_NAME)
DESC_MAP_INT_INT = ("map", DESC_INT, DESC_INT)
DESC_MAP_NAME_INT = ("map", DESC_NAME, DESC_INT)


def desc_enum(name: str) -> tuple:
    return ("enum", name)


def desc_struct(name: str) -> tuple:
    return ("struct", name)


def desc_array(elem: tuple) -> tuple:
    return ("array", elem)


ENUMS: dict[str, dict[str, Any]] = {
    "EBCS_Difficulty": {
        "values": {"Normal": 0, "Hard": 1, "EBCS_MAX": 2},
        "members": ("Normal", "Hard"),
        "sentinel": "EBCS_MAX",
    },
    "EBCS_TextSpeedType": {
        "values": {"Slow": 0, "Normal": 1, "Fast": 2, "Maximum": 3, "EBCS_MAX": 4},
        "members": ("Slow", "Normal", "Fast", "Maximum"),
        "sentinel": "EBCS_MAX",
    },
}


def desc_sig(desc: tuple) -> tuple:
    """Expected TypeNode.sig() for a descriptor."""
    kind = desc[0]
    leaf = {
        "int": "IntProperty",
        "uint32": "UInt32Property",
        "int64": "Int64Property",
        "uint64": "UInt64Property",
        "float": "FloatProperty",
        "double": "DoubleProperty",
        "bool": "BoolProperty",
        "str": "StrProperty",
        "name": "NameProperty",
    }
    if kind in leaf:
        return (leaf[kind], ())
    if kind == "enum":
        enum_name = desc[1]
        return (
            "EnumProperty",
            (
                (enum_name, ((BCS_PACKAGE, ()),)),
                ("ByteProperty", ()),
            ),
        )
    if kind == "datetime":
        return ("StructProperty", (("DateTime", ((COREUOBJECT_PACKAGE, ()),)),))
    if kind == "intpoint":
        return ("StructProperty", (("IntPoint", ((COREUOBJECT_PACKAGE, ()),)),))
    if kind == "struct":
        return ("StructProperty", ((desc[1], ((BCS_PACKAGE, ()),)),))
    if kind == "array":
        return ("ArrayProperty", (desc_sig(desc[1]),))
    if kind == "map":
        return ("MapProperty", (desc_sig(desc[1]), desc_sig(desc[2])))
    raise _validation(f"unknown descriptor {desc!r}")


def desc_tree_sig(desc: tuple) -> tuple:
    return desc_sig(desc)


def _fixed_elem_size(desc: tuple) -> int | None:
    kind = desc[0]
    return {
        "int": 4,
        "uint32": 4,
        "int64": 8,
        "uint64": 8,
        "float": 4,
        "double": 8,
        "datetime": 8,
        "intpoint": 8,
    }.get(kind)


# ---------------------------------------------------------------------------
# Struct schemas
# ---------------------------------------------------------------------------


@dataclass
class StructValue:
    values: dict[str, Any]
    unknown: list[GvasProperty] = field(default_factory=list)

    def clone(self) -> "StructValue":
        return StructValue(copy.deepcopy(self.values), list(self.unknown))


@dataclass(frozen=True)
class StructSchema:
    name: str
    fields: tuple[tuple[str, tuple, Any], ...]
    class_name: str | None = None

    def __post_init__(self) -> None:
        names = [f[0] for f in self.fields]
        if len(set(names)) != len(names):
            raise ValueError(f"duplicate field in schema {self.name}")
        object.__setattr__(self, "_field_map", {f[0]: f for f in self.fields})

    @property
    def field_map(self) -> dict[str, tuple[str, tuple, Any]]:
        return getattr(self, "_field_map")


STRUCT_SCHEMAS: dict[str, StructSchema] = {}


def _schema(name: str, fields: list[tuple[str, tuple, Any]], class_name: str | None = None) -> StructSchema:
    schema = StructSchema(name, tuple(fields), class_name)
    STRUCT_SCHEMAS[name] = schema
    return schema


# Nested element schemas (BCS_SearchSavedSoulAssignment / RabbitAssignment).
_schema(
    "BCS_SearchSavedSoulAssignment",
    [
        ("SpotName", DESC_NAME, "None"),
        ("SoulID", DESC_NAME, "None"),
    ],
)
_schema(
    "BCS_SearchSavedRabbitAssignment",
    [
        ("SpotName", DESC_NAME, "None"),
        ("MemoID", DESC_NAME, "None"),
        ("bFound", DESC_BOOL, False),
    ],
)
SCHEMA_SEARCH_STATE = _schema(
    "BCS_SearchSaveState",
    [
        ("bInProgress", DESC_BOOL, False),
        ("bWin", DESC_BOOL, True),  # CDO probe: SearchState+0 = 00 01
        ("PlayerAlcohol", DESC_INT, 0),
        ("FamAlcohol", DESC_INT, 0),
        ("RemainingSearchCount", DESC_INT, 0),
        ("MaxSearchCount", DESC_INT, 0),
        ("SoulAssignments", desc_array(desc_struct("BCS_SearchSavedSoulAssignment")), []),
        ("RabbitSpotName", DESC_NAME, "None"),
        ("bRabbitFound", DESC_BOOL, False),
        ("RabbitAssignments", desc_array(desc_struct("BCS_SearchSavedRabbitAssignment")), []),
        ("bFamRoomDocumentsRead", DESC_BOOL, False),
        ("bBarDrinkUsed", DESC_BOOL, False),
    ],
)
SCHEMA_SAVEGAME = _schema(
    "BCS_SaveGame",
    [
        ("SaveDataVersion", DESC_INT, 0),
        ("ClearRoundIndex", DESC_INT, 0),
        ("GameLevel", DESC_INT, 1),
        ("LevelWinCount", DESC_INT, 0),
        ("ChallengeMaxStartedInternalLevel", DESC_INT, 1),
        ("ChallengeBattleRound", DESC_INT, 0),
        ("bChallengeBattleUsesLevel4", DESC_BOOL, False),
        ("ChallengeBGMGameLevel", DESC_INT, 0),
        ("EachRoundWinCounts", DESC_MAP_INT_INT, {}),
        ("UnlockedDrinkIDs", DESC_ARRAY_INT, []),
        ("CurrentSkillItemIDs", DESC_ARRAY_INT, []),
        ("SkillItemRanks", DESC_MAP_INT_INT, {}),
        ("SeenSkillRanks", DESC_MAP_INT_INT, {}),
        ("AchievedEndingIDs", DESC_ARRAY_INT, []),
        ("EndingIDsReachedThisRun", DESC_ARRAY_INT, []),
        ("bHasSeenFamRuleSuggest", DESC_BOOL, False),
        ("bHasSeenDrinkDeckHelp", DESC_BOOL, False),
        ("bHasSeenFirstPlayHelp", DESC_BOOL, False),
        ("bHasSeenLevelHelp", DESC_BOOL, False),
        ("bHasSeenFamTrickHelp", DESC_BOOL, False),
        ("bHasAcquiredRabbitMemo", DESC_BOOL, False),
        ("AcquiredTipIDs", DESC_ARRAY_NAME, []),
        ("ReadTipIDs", DESC_ARRAY_NAME, []),
        ("SeenPaintingIDs", DESC_ARRAY_NAME, []),
        ("bHasPressedChallengeButton", DESC_BOOL, False),
        ("bFamInRoom", DESC_BOOL, False),
        ("bFamRoomMorningTalkPending", DESC_BOOL, False),
        ("OneNightCount", DESC_INT, 0),
        ("bHasWonAgainstFam", DESC_BOOL, False),
        ("AlcoholMax", DESC_INT, 0),
        ("PersistentAlcoholMaxBonus", DESC_INT, 0),
        ("Coins", DESC_INT, 0),
        ("LP", DESC_INT, 0),
        ("InitialActiveTrickCount", DESC_INT, 0),
        ("PlayerLevel", DESC_INT, 1),
        ("TotalXP", DESC_INT, 0),
        ("Difficulty", desc_enum("EBCS_Difficulty"), "Normal"),
        ("RunAlcoholConsumed", DESC_INT, 0),
        ("bBarDrinkBonusPending", DESC_BOOL, False),
        ("LastSavedTime", DESC_DATETIME, 0),
        ("AcquiredSoulCounts", DESC_MAP_NAME_INT, {}),
        ("OwnedKeyItemIDs", DESC_ARRAY_NAME, []),
        ("EverAcquiredKeyItemIDs", DESC_ARRAY_NAME, []),
        ("PendingNextRoundSoulIDs", DESC_ARRAY_NAME, []),
        ("RecentAcquiredSoulIDs", DESC_ARRAY_NAME, []),
        ("SearchState", desc_struct("BCS_SearchSaveState"), None),
    ],
    class_name=CLASS_SAVEGAME,
)
SCHEMA_SYSTEM = _schema(
    "BCS_SystemSaveGame",
    [
        ("SaveDataVersion", DESC_INT, 0),
        ("CultureName", DESC_STR, ""),
    ],
    class_name=CLASS_SYSTEM_SAVEGAME,
)
SCHEMA_SETTINGS = _schema(
    "BCS_GameUserSettings",
    [
        ("TextSpeedType", desc_enum("EBCS_TextSpeedType"), "Normal"),
        ("SoundVolumeMaster", DESC_INT, 100),
        ("SoundVolumeBGM", DESC_INT, 100),
        ("SoundVolumeSE", DESC_INT, 100),
        ("SoundVolumeVoice", DESC_INT, 100),
        ("LookSensitivityMouse", DESC_INT, 3),
        ("LookSensitivityGamepad", DESC_INT, 3),
        ("bSpecialScreenEffect", DESC_BOOL, True),
        ("SearchFieldOfView", DESC_INT, 80),
        ("SearchMoveSpeedPercent", DESC_INT, 100),
        ("bInvertLookYMouse", DESC_BOOL, False),
        ("bInvertLookYGamepad", DESC_BOOL, False),
        ("MoveKeyPreset", DESC_NAME, "WASD"),
        ("BorderlessRenderResolution", DESC_INTPOINT, (0, 0)),
        ("DialogueTextSpeedScale", DESC_FLOAT, 1.0),
        ("bDialogueIgnoreUserTextSpeed", DESC_BOOL, False),
        ("bBacchusDefaultsApplied", DESC_BOOL, True),
        ("bMoveKeyPresetInitialized", DESC_BOOL, True),
    ],
    class_name=CLASS_GAME_USER_SETTINGS,
)

SCHEMAS_BY_CLASS: dict[str, StructSchema] = {
    CLASS_SAVEGAME: SCHEMA_SAVEGAME,
    CLASS_SYSTEM_SAVEGAME: SCHEMA_SYSTEM,
    CLASS_GAME_USER_SETTINGS: SCHEMA_SETTINGS,
}

# Resolve the mutable StructValue default for SearchState now that nested
# schemas exist.
def default_for_desc(desc: tuple) -> Any:
    kind = desc[0]
    if kind in ("int", "uint32", "int64", "uint64"):
        return 0
    if kind in ("float", "double"):
        return 0.0
    if kind == "bool":
        return False
    if kind == "str":
        return ""
    if kind == "name":
        return "None"
    if kind == "enum":
        return ENUMS[desc[1]]["members"][0]
    if kind == "datetime":
        return 0
    if kind == "intpoint":
        return (0, 0)
    if kind == "struct":
        return default_struct_value(desc[1])
    if kind == "array":
        return []
    if kind == "map":
        return {}
    raise _validation(f"unknown descriptor {desc!r}")


def default_struct_value(schema_name: str) -> StructValue:
    schema = STRUCT_SCHEMAS[schema_name]
    values: dict[str, Any] = {}
    for name, desc, default in schema.fields:
        if default is None:  # nested struct sentinel
            values[name] = default_for_desc(desc)
        else:
            values[name] = copy.deepcopy(default)
    return StructValue(values, [])


def _patch_struct_defaults() -> None:
    # Replace the None sentinel default for BCS_SaveGame.SearchState.
    fields = []
    for name, desc, default in SCHEMA_SAVEGAME.fields:
        if name == "SearchState" and default is None:
            default = default_struct_value("BCS_SearchSaveState")
        fields.append((name, desc, default))
    new_schema = StructSchema(SCHEMA_SAVEGAME.name, tuple(fields), SCHEMA_SAVEGAME.class_name)
    STRUCT_SCHEMAS[SCHEMA_SAVEGAME.name] = new_schema
    SCHEMAS_BY_CLASS[CLASS_SAVEGAME] = new_schema
    globals()["SCHEMA_SAVEGAME"] = new_schema


_patch_struct_defaults()


def clone_default(value: Any) -> Any:
    if isinstance(value, StructValue):
        return value.clone()
    return copy.deepcopy(value)


# ---------------------------------------------------------------------------
# Typed value validation / encode / decode
# ---------------------------------------------------------------------------


def _check_int(value: Any, lo: int, hi: int, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _validation(f"{what}: expected int, got {type(value).__name__}")
    if not (lo <= value <= hi):
        raise _validation(f"{what}: value {value} out of range [{lo}, {hi}]")
    return value


def _check_enum(enum_name: str, member: Any, what: str) -> str:
    spec = ENUMS[enum_name]
    if not isinstance(member, str):
        raise _validation(f"{what}: enum value must be str, got {type(member).__name__}")
    if member == spec["sentinel"]:
        raise _validation(f"{what}: sentinel {spec['sentinel']} is not a valid value")
    if member not in spec["members"]:
        raise _validation(
            f"{what}: unknown {enum_name} member {member!r} (allowed: {', '.join(spec['members'])})"
        )
    return member


def encode_value(desc: tuple, value: Any, where: str) -> tuple[int, bytes]:
    """Encode a typed value; returns (tag byte, payload bytes)."""
    kind = desc[0]
    if kind == "int":
        return 0x00, struct.pack("<i", _check_int(value, -0x80000000, 0x7FFFFFFF, where))
    if kind == "uint32":
        return 0x00, struct.pack("<I", _check_int(value, 0, 0xFFFFFFFF, where))
    if kind == "int64":
        return 0x00, struct.pack("<q", _check_int(value, -(1 << 63), (1 << 63) - 1, where))
    if kind == "uint64":
        return 0x00, struct.pack("<Q", _check_int(value, 0, (1 << 64) - 1, where))
    if kind == "float":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise _validation(f"{where}: expected float, got {type(value).__name__}")
        f = float(value)
        if not math.isfinite(f):
            raise _validation(f"{where}: non-finite float refused")
        try:
            return 0x00, struct.pack("<f", f)
        except OverflowError as exc:
            raise _validation(f"{where}: float {f} overflows f32") from exc
    if kind == "double":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise _validation(f"{where}: expected double, got {type(value).__name__}")
        f = float(value)
        if not math.isfinite(f):
            raise _validation(f"{where}: non-finite double refused")
        return 0x00, struct.pack("<d", f)
    if kind == "bool":
        if not isinstance(value, bool):
            raise _validation(f"{where}: expected bool, got {type(value).__name__}")
        return (0x10 if value else 0x00), b""
    if kind == "str":
        if not isinstance(value, str):
            raise _validation(f"{where}: expected str, got {type(value).__name__}")
        return 0x00, FString.from_text(value).encode()
    if kind == "name":
        if not isinstance(value, str):
            raise _validation(f"{where}: expected name str, got {type(value).__name__}")
        return 0x00, FString.from_text(value).encode()
    if kind == "enum":
        enum_name = desc[1]
        member = _check_enum(enum_name, value, where)
        return 0x00, FString.from_text(f"{enum_name}::{member}").encode()
    if kind == "datetime":
        ticks = _check_int(value, 0, (1 << 64) - 1, where)
        return 0x08, struct.pack("<Q", ticks)
    if kind == "intpoint":
        if not isinstance(value, (tuple, list)) or len(value) != 2:
            raise _validation(f"{where}: IntPoint must be a pair (X, Y)")
        x = _check_int(value[0], -0x80000000, 0x7FFFFFFF, f"{where}.X")
        y = _check_int(value[1], -0x80000000, 0x7FFFFFFF, f"{where}.Y")
        return 0x08, struct.pack("<ii", x, y)
    if kind == "struct":
        schema_name = desc[1]
        if not isinstance(value, StructValue):
            raise _validation(f"{where}: expected StructValue({schema_name})")
        body = encode_struct_body(schema_name, value, f"{where}")
        payload = body + FString.from_text("None").encode()
        return 0x00, payload
    if kind == "array":
        if not isinstance(value, list):
            raise _validation(f"{where}: expected list, got {type(value).__name__}")
        if len(value) > MAX_CONTAINER_COUNT:
            raise _validation(f"{where}: array too large ({len(value)})")
        out = bytearray(struct.pack("<i", len(value)))
        for i, item in enumerate(value):
            out += encode_array_element(desc[1], item, f"{where}[{i}]")
        return 0x00, bytes(out)
    if kind == "map":
        if not isinstance(value, dict):
            raise _validation(f"{where}: expected dict, got {type(value).__name__}")
        if len(value) > MAX_CONTAINER_COUNT:
            raise _validation(f"{where}: map too large ({len(value)})")
        key_desc, val_desc = desc[1], desc[2]
        out = bytearray(struct.pack("<ii", 0, len(value)))
        for k, v in value.items():
            out += encode_map_component(key_desc, k, where)
            out += encode_map_component(val_desc, v, where)
        return 0x00, bytes(out)
    raise _validation(f"unknown descriptor {desc!r}")


def _encode_untagged_scalar(desc: tuple, value: Any, where: str) -> bytes:
    """Encode an array/map element or map component without property tag bytes."""
    kind = desc[0]
    if kind == "struct":
        if not isinstance(value, StructValue):
            raise _validation(f"{where}: expected StructValue({desc[1]})")
        return encode_struct_element(desc[1], value, where) + FString.from_text("None").encode()
    tag, payload = encode_value(desc, value, where)
    # Array/map components are untagged; bool/datetime/intpoint tags are only
    # meaningful on property tags.  Bool arrays are unsupported.
    if kind == "bool":
        raise _validation(f"{where}: bool arrays/maps are not part of the recovered schema")
    return payload


def encode_array_element(elem_desc: tuple, value: Any, where: str) -> bytes:
    return _encode_untagged_scalar(elem_desc, value, where)


def encode_map_component(desc: tuple, value: Any, where: str) -> bytes:
    if desc[0] == "struct":
        raise _validation(f"{where}: struct map keys/values are not part of the recovered schema")
    return _encode_untagged_scalar(desc, value, where)


def encode_struct_element(schema_name: str, value: StructValue, where: str) -> bytes:
    """Array-of-struct element: EVERY schema field is emitted (capture rule)."""
    schema = STRUCT_SCHEMAS[schema_name]
    out = bytearray()
    for name, desc, default in schema.fields:
        if name in value.values:
            v = value.values[name]
        else:
            v = clone_default(default)
        tag, payload = encode_value(desc, v, f"{where}.{name}")
        prop = GvasProperty.make(name, desc, tag, payload)
        out += encode_property(prop)
    for prop in value.unknown:
        out += encode_property(prop)
    return bytes(out)


def _should_emit(desc: tuple, value: Any, default: Any) -> bool:
    kind = desc[0]
    if kind == "struct":
        return not struct_equals_default(desc[1], value, default)
    if kind in ("array", "map"):
        return len(value) > 0
    return value != default


def struct_equals_default(schema_name: str, value: StructValue, default: StructValue) -> bool:
    if not isinstance(value, StructValue):
        raise _validation(f"expected StructValue({schema_name})")
    if value.unknown:
        return False
    schema = STRUCT_SCHEMAS[schema_name]
    for name, desc, _ in schema.fields:
        v = value.values.get(name, default_for_desc(desc))
        d = default.values.get(name, default_for_desc(desc))
        if desc[0] == "struct":
            if not struct_equals_default(desc[1], v, d):
                return False
        elif v != d:
            return False
    return True


def encode_struct_body(schema_name: str, value: StructValue, where: str) -> bytes:
    """Encode a nested struct body: non-default fields + unknowns (no None)."""
    schema = STRUCT_SCHEMAS[schema_name]
    out = bytearray()
    for name, desc, default in schema.fields:
        if name in value.values:
            v = value.values[name]
        else:
            v = clone_default(default)
        if _should_emit(desc, v, default):
            tag, payload = encode_value(desc, v, f"{where}.{name}")
            out += encode_property(GvasProperty.make(name, desc, tag, payload))
    for prop in value.unknown:
        out += encode_property(prop)
    return bytes(out)


def _decode_struct_body(schema_name: str, props: list[GvasProperty], where: str) -> StructValue:
    schema = STRUCT_SCHEMAS[schema_name]
    values: dict[str, Any] = {}
    unknown: list[GvasProperty] = []
    for prop in props:
        name = prop.name.text
        if name in schema.field_map:
            _, desc, _ = schema.field_map[name]
            if name in values:
                raise _parse_error(f"{where}: duplicate property {name!r}")
            values[name] = decode_value(desc, prop, f"{where}.{name}")
        else:
            unknown.append(prop)
    for name, desc, default in schema.fields:
        if name not in values:
            values[name] = clone_default(default)
    return StructValue(values, unknown)


def _decode_untagged_scalar(desc: tuple, r: _Reader, where: str) -> Any:
    kind = desc[0]
    if kind == "int":
        return r.i32(f"{where} Int")
    if kind == "uint32":
        return r.u32(f"{where} UInt32")
    if kind == "int64":
        r.need(8, f"{where} Int64")
        (v,) = struct.unpack_from("<q", r.data, r.pos)
        r.pos += 8
        return v
    if kind == "uint64":
        return r.u64(f"{where} UInt64")
    if kind == "float":
        r.need(4, f"{where} Float")
        (v,) = struct.unpack_from("<f", r.data, r.pos)
        r.pos += 4
        if not math.isfinite(v):
            raise _validation(f"{where}: non-finite float in file")
        return v
    if kind == "double":
        r.need(8, f"{where} Double")
        (v,) = struct.unpack_from("<d", r.data, r.pos)
        r.pos += 8
        if not math.isfinite(v):
            raise _validation(f"{where}: non-finite double in file")
        return v
    if kind == "str":
        return r.fstring(f"{where} Str").text
    if kind == "name":
        return r.fstring(f"{where} Name").text
    if kind == "enum":
        enum_name = desc[1]
        text = r.fstring(f"{where} Enum").text
        prefix = f"{enum_name}::"
        if not text.startswith(prefix):
            raise _validation(
                f"{where}: enum value {text!r} lacks expected prefix {prefix!r}"
            )
        return _check_enum(enum_name, text[len(prefix):], where)
    if kind == "datetime":
        return r.u64(f"{where} DateTime")
    if kind == "intpoint":
        x = r.i32(f"{where}.X")
        y = r.i32(f"{where}.Y")
        return (x, y)
    raise _validation(f"{where}: unsupported element type {desc!r}")


def decode_value(desc: tuple, prop: GvasProperty, where: str) -> Any:
    kind = desc[0]
    expected_sig = desc_sig(desc)
    actual_sig = prop.type_tree.sig()
    if actual_sig != expected_sig:
        raise _mismatch(
            f"{where}: property {prop.name.text!r} has type tree "
            f"{actual_sig[0]!r}{_describe_children(actual_sig)}, expected "
            f"{expected_sig[0]!r}{_describe_children(expected_sig)}"
        )
    if prop.size != len(prop.payload):
        raise _parse_error(f"{where}: property size mismatch")
    payload = prop.payload
    r = _Reader(payload, where)
    if kind == "bool":
        if payload:
            raise _parse_error(f"{where}: BoolProperty declares size {len(payload)}, expected 0")
        if prop.tag not in (0x00, 0x10):
            raise _parse_error(f"{where}: BoolProperty tag 0x{prop.tag:02x} is not 0x00/0x10")
        return prop.tag == 0x10
    if kind in ("datetime", "intpoint"):
        if prop.tag != 0x08:
            raise _parse_error(f"{where}: {kind} tag 0x{prop.tag:02x}, expected 0x08")
    else:
        if prop.tag != 0x00:
            raise _parse_error(f"{where}: unexpected property tag 0x{prop.tag:02x} (expected 0x00)")
    if kind in ("int", "uint32", "int64", "uint64", "float", "double", "str", "name", "enum", "datetime", "intpoint"):
        value = _decode_untagged_scalar(desc, r, where)
        if r.remaining() != 0:
            raise _parse_error(
                f"{where}: {r.remaining()} trailing bytes in payload for {kind}"
            )
        return value
    if kind == "struct":
        schema_name = desc[1]
        props = parse_property_list(r)
        if r.remaining() != 0:
            raise _parse_error(
                f"{where}: {r.remaining()} trailing bytes after struct 'None' terminator"
            )
        return _decode_struct_body(schema_name, props, where)
    if kind == "array":
        elem = desc[1]
        count = r.i32(f"{where} array count")
        if count < 0 or count > MAX_CONTAINER_COUNT:
            raise _parse_error(f"{where}: invalid array count {count}")
        elem_kind = elem[0]
        fixed = _fixed_elem_size(elem)
        if fixed is not None:
            if count * fixed > r.remaining():
                raise _parse_error(
                    f"{where}: array count {count} needs {count * fixed} bytes, "
                    f"have {r.remaining()}"
                )
        elif count > r.remaining():
            # Every variable element (name, struct) consumes at least one byte.
            raise _parse_error(
                f"{where}: array count {count} exceeds remaining payload ({r.remaining()})"
            )
        items: list[Any] = []
        for i in range(count):
            w = f"{where}[{i}]"
            if elem_kind == "struct":
                props = parse_property_list(r)
                items.append(_decode_struct_body(elem[1], props, w))
            else:
                items.append(_decode_untagged_scalar(elem, r, w))
        if r.remaining() != 0:
            raise _parse_error(f"{where}: {r.remaining()} trailing bytes in array payload")
        return items
    if kind == "map":
        removed = r.i32(f"{where} removed count")
        count = r.i32(f"{where} map count")
        if removed != 0:
            raise _parse_error(
                f"{where}: map payload has first i32 {removed} (expected 0; "
                "non-zero removed-key layout is not recovered)"
            )
        if count < 0 or count > MAX_CONTAINER_COUNT:
            raise _parse_error(f"{where}: invalid map count {count}")
        if count > r.remaining():
            raise _parse_error(
                f"{where}: map count {count} exceeds remaining payload ({r.remaining()})"
            )
        key_desc, val_desc = desc[1], desc[2]
        out: dict[Any, Any] = {}
        for i in range(count):
            w = f"{where}[{i}]"
            key = _decode_untagged_scalar(key_desc, r, w + ".key")
            val = _decode_untagged_scalar(val_desc, r, w + ".value")
            if key in out:
                raise _parse_error(f"{where}: duplicate map key {key!r}")
            out[key] = val
        if r.remaining() != 0:
            raise _parse_error(f"{where}: {r.remaining()} trailing bytes in map payload")
        return out
    raise _validation(f"unknown descriptor {desc!r}")


def _describe_children(sig: tuple) -> str:
    name, children = sig
    if not children:
        return ""
    inner = ", ".join(c[0] + _describe_children(c) for c in children)
    return f"[{inner}]"


# ---------------------------------------------------------------------------
# Typed files
# ---------------------------------------------------------------------------


@dataclass
class TypedFile:
    schema_name: str
    class_name: str
    header: GvasHeader
    class_leading_byte: int
    trailer: bytes
    values: dict[str, Any]
    unknown_properties: list[GvasProperty] = field(default_factory=list)

    @property
    def schema(self) -> StructSchema:
        return STRUCT_SCHEMAS[self.schema_name]

    def unknown_paths(self) -> list[str]:
        paths = [f"{self.schema_name}.{p.name.text} ({p.type_tree.name.text})" for p in self.unknown_properties]
        for name, desc, _ in self.schema.fields:
            v = self.values.get(name)
            if desc[0] == "struct" and isinstance(v, StructValue):
                for u in v.unknown:
                    paths.append(f"{self.schema_name}.{name}.{u.name.text} ({u.type_tree.name.text})")
            elif desc[0] == "array" and desc[1][0] == "struct" and isinstance(v, list):
                for element in v:
                    if isinstance(element, StructValue):
                        for u in element.unknown:
                            paths.append(f"{self.schema_name}.{name}[].{u.name.text} ({u.type_tree.name.text})")
        return paths


def _validate_save_data_version(schema: StructSchema, values: dict[str, Any]) -> None:
    """Validate the typed ``SaveDataVersion`` property (no upper cap).

    The former host cap of 3 contradicted original evidence: the original GVAS
    loader (0x142890130) only compares ``FileVersion`` against lower bounds
    (``< 3`` / ``< 2``), and the live original writer emits ``SaveDataVersion``
    19 for GameData and 1 for SystemData (agent-39 captures, re-verified by
    fix10 agents 33/43).  Any int32 >= 0 is accepted on load and save and is
    preserved verbatim on re-save.  Negative or non-int values stay
    ``VALIDATION_FAILED`` as host sanity validation (not originally probed).
    """
    if schema.name not in ("BCS_SaveGame", "BCS_SystemSaveGame"):
        return
    v = values["SaveDataVersion"]
    if isinstance(v, bool) or not isinstance(v, int):
        raise _validation(f"{schema.name}.SaveDataVersion must be int")
    if v < 0:
        raise _validation(f"{schema.name}.SaveDataVersion {v} is negative")


def _validate_typed_values(schema: StructSchema, values: dict[str, Any]) -> None:
    for name, desc, _ in schema.fields:
        v = values[name]
        # Encode validation pass (discard bytes).  Struct/containers recurse.
        encode_value(desc, v, f"{schema.name}.{name}")
    _validate_save_data_version(schema, values)


def load_typed(data: bytes, policy: LoadPolicy = DEFAULT_POLICY) -> TypedFile:
    """Parse and validate a typed BCS save (BCS_SaveGame / System / Settings)."""
    doc = parse_gvas(data, policy)
    class_name = doc.header.class_name.text
    schema = SCHEMAS_BY_CLASS.get(class_name)
    if schema is None:
        raise _mismatch(
            f"unrecognized save class {class_name!r}; expected one of "
            f"{', '.join(sorted(SCHEMAS_BY_CLASS))}"
        )
    values: dict[str, Any] = {}
    unknown: list[GvasProperty] = []
    for prop in doc.properties:
        name = prop.name.text
        if name in schema.field_map:
            _, desc, _ = schema.field_map[name]
            values[name] = decode_value(desc, prop, f"{schema.name}.{name}")
        else:
            unknown.append(prop)
    for name, desc, default in schema.fields:
        if name not in values:
            values[name] = clone_default(default)
    _validate_save_data_version(schema, values)
    return TypedFile(
        schema_name=schema.name,
        class_name=class_name,
        header=doc.header,
        class_leading_byte=doc.class_leading_byte,
        trailer=doc.trailer,
        values=values,
        unknown_properties=unknown,
    )


def new_typed_file(class_name: str = CLASS_SAVEGAME) -> TypedFile:
    schema = SCHEMAS_BY_CLASS[class_name]
    values = {name: clone_default(default) for name, _, default in schema.fields}
    return TypedFile(
        schema_name=schema.name,
        class_name=class_name,
        header=default_header(class_name),
        class_leading_byte=0,
        trailer=b"\x00\x00\x00\x00",
        values=values,
        unknown_properties=[],
    )


def new_fresh_save_file(class_name: str = CLASS_SAVEGAME) -> TypedFile:
    """Create a fresh save carrying the live original writer values.

    GameData is saved with ``SaveDataVersion=19``; SystemData with
    ``SaveDataVersion=1`` and ``CultureName="en"`` (agent-39 live original
    captures, re-verified by fix10 agents 33/43).  All other fields stay at
    their recovered class (CDO) defaults.  The SystemData result serializes
    byte-identically to the live original ``SystemData.sav`` capture
    (1866 bytes, sha256 7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0).
    """
    if class_name not in (CLASS_SAVEGAME, CLASS_SYSTEM_SAVEGAME):
        raise _validation(
            "fresh save class must be "
            f"{CLASS_SAVEGAME} or {CLASS_SYSTEM_SAVEGAME}, got {class_name!r}"
        )
    tf = new_typed_file(class_name)
    if class_name == CLASS_SAVEGAME:
        tf.values["SaveDataVersion"] = FRESH_SAVE_DATA_VERSION_GAME
    else:
        tf.values["SaveDataVersion"] = FRESH_SAVE_DATA_VERSION_SYSTEM
        tf.values["CultureName"] = FRESH_SYSTEM_CULTURE
    return tf


def save_typed(tf: TypedFile) -> bytes:
    """Serialize a typed save; validates all values and preserves SaveDataVersion."""
    if tf.class_name not in SCHEMAS_BY_CLASS:
        raise _mismatch(f"unrecognized save class {tf.class_name!r}")
    schema = SCHEMAS_BY_CLASS[tf.class_name]
    if tf.schema_name != schema.name:
        raise _validation("TypedFile.schema_name does not match class_name")
    if tf.header.class_name.text != tf.class_name:
        raise _validation("header.class_name does not match TypedFile.class_name")
    # Validate every field, including omitted defaults.
    _validate_typed_values(schema, tf.values)
    props: list[GvasProperty] = []
    for name, desc, default in schema.fields:
        value = tf.values[name]
        if _should_emit(desc, value, default):
            tag, payload = encode_value(desc, value, f"{schema.name}.{name}")
            props.append(GvasProperty.make(name, desc, tag, payload))
    for prop in tf.unknown_properties:
        if not isinstance(prop, GvasProperty):
            raise _validation("unknown_properties entries must be GvasProperty")
    props.extend(tf.unknown_properties)
    doc = GvasDocument(
        header=tf.header,
        class_leading_byte=tf.class_leading_byte,
        properties=props,
        trailer=tf.trailer,
    )
    out = serialize_gvas(doc)
    # Internal consistency: writer output must parse back under the tolerant
    # container policy (strict policy additionally refuses v4 headers, which
    # this codec preserves byte-exactly when loaded with ORIGINAL_TOLERANT_POLICY).
    parse_gvas(out, ORIGINAL_TOLERANT_POLICY)
    return out


# ---------------------------------------------------------------------------
# JSON-friendly typed summary
# ---------------------------------------------------------------------------


def _json_value(value: Any) -> Any:
    if isinstance(value, StructValue):
        return {
            "fields": {k: _json_value(v) for k, v in value.values.items()},
            "unknown": [
                {"name": p.name.text, "type": p.type_tree.name.text} for p in value.unknown
            ],
        }
    if isinstance(value, dict):
        return {str(k): _json_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_value(v) for v in value]
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, float):
        return value
    return value


def typed_to_dict(tf: TypedFile) -> dict[str, Any]:
    return {
        "class_name": tf.class_name,
        "schema": tf.schema_name,
        "header": {
            "file_version": tf.header.file_version,
            "ue4_version": tf.header.ue4_version,
            "ue5_version": tf.header.ue5_version,
            "engine_major": tf.header.engine_major,
            "engine_minor": tf.header.engine_minor,
            "engine_patch": tf.header.engine_patch,
            "engine_changelist": tf.header.engine_changelist,
            "engine_branch": tf.header.engine_branch.text,
            "custom_version_format": tf.header.custom_version_format,
            "custom_version_count": len(tf.header.custom_versions),
            "class_name": tf.header.class_name.text,
        },
        "class_leading_byte": tf.class_leading_byte,
        "trailer_hex": tf.trailer.hex(),
        "values": {k: _json_value(v) for k, v in tf.values.items()},
        "unknown_fields": tf.unknown_paths(),
    }


# ---------------------------------------------------------------------------
# GameUserSettings.ini (lossless document + typed BCS section)
# ---------------------------------------------------------------------------

INI_SETTINGS_SECTION = "[/Script/Bacchus.BCS_GameUserSettings]"
INI_SETTINGS_SECTION_NAME = "/Script/Bacchus.BCS_GameUserSettings"

# 16 keys observed in the original Windows INI (p73 captures), in file order.
INI_OBSERVED_KEYS = (
    "TextSpeedType",
    "SoundVolumeMaster",
    "SoundVolumeBGM",
    "SoundVolumeSE",
    "SoundVolumeVoice",
    "LookSensitivityMouse",
    "LookSensitivityGamepad",
    "bSpecialScreenEffect",
    "SearchFieldOfView",
    "SearchMoveSpeedPercent",
    "bInvertLookYMouse",
    "bInvertLookYGamepad",
    "MoveKeyPreset",
    "BorderlessRenderResolution",
    "bBacchusDefaultsApplied",
    "bMoveKeyPresetInitialized",
)
# Two properties present in the BCS_GameUserSettings schema / GVAS that are not
# observed in the original INI.  The writer updates them only if the INI
# already contains them.
INI_GVAS_ONLY_KEYS = ("DialogueTextSpeedScale", "bDialogueIgnoreUserTextSpeed")

# Exact line text (without EOL) of the live original Windows first-run
# GameUserSettings.ini capture (agent-39 help-par06 / agent-33 probe):
# 2,232 B with CRLF, 81 lines, 4 sections, 72 key-value lines, ";METADATA"
# prelude; sha256 270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d.
# Lines are joined with CRLF at runtime so git LF normalization cannot alter
# the bytes.  Matches C++ kFreshBcsGameUserSettingsIniLines[] in
# src/save/src/bcs_settings_ini.cpp.
INI_FRESH_TEMPLATE_LINES = (
    ";METADATA=(Diff=true, UseCommands=true)",
    "[ScalabilityGroups]",
    "sg.ResolutionQuality=93.75",
    "sg.ViewDistanceQuality=0",
    "sg.AntiAliasingQuality=0",
    "sg.ShadowQuality=0",
    "sg.GlobalIlluminationQuality=0",
    "sg.ReflectionQuality=0",
    "sg.PostProcessQuality=0",
    "sg.TextureQuality=0",
    "sg.EffectsQuality=3",
    "sg.FoliageQuality=0",
    "sg.ShadingQuality=0",
    "sg.LandscapeQuality=0",
    "",
    "[/Script/Bacchus.BCS_GameUserSettings]",
    "TextSpeedType=EBCS_TextSpeedType_Normal",
    "SoundVolumeMaster=100",
    "SoundVolumeBGM=100",
    "SoundVolumeSE=100",
    "SoundVolumeVoice=100",
    "LookSensitivityMouse=3",
    "LookSensitivityGamepad=3",
    "bSpecialScreenEffect=True",
    "SearchFieldOfView=80",
    "SearchMoveSpeedPercent=100",
    "bInvertLookYMouse=False",
    "bInvertLookYGamepad=False",
    "MoveKeyPreset=WASD",
    "BorderlessRenderResolution=(X=960,Y=720)",
    "bBacchusDefaultsApplied=True",
    "bMoveKeyPresetInitialized=True",
    "bUseVSync=False",
    "bUseDynamicResolution=False",
    "ResolutionSizeX=960",
    "ResolutionSizeY=540",
    "LastUserConfirmedResolutionSizeX=960",
    "LastUserConfirmedResolutionSizeY=540",
    "FullscreenMode=1",
    "LastConfirmedFullscreenMode=1",
    "PreferredFullscreenMode=1",
    "DisplayID=",
    "DisplayIndex=-1",
    "LastUserConfirmedDisplayID=",
    "LastUserConfirmedDisplayIndex=-1",
    "Version=5",
    "AudioQualityLevel=0",
    "LastConfirmedAudioQualityLevel=0",
    "FrameRateLimit=30.000000",
    "DynamicResolutionFrameTarget=0.000000",
    "DesiredScreenWidth=1280",
    "DesiredScreenHeight=720",
    "LastUserConfirmedDesiredScreenWidth=1280",
    "LastUserConfirmedDesiredScreenHeight=720",
    "LastRecommendedScreenWidth=-1.000000",
    "LastRecommendedScreenHeight=-1.000000",
    "LastCPUBenchmarkResult=163.497223",
    "LastGPUBenchmarkResult=3.637414",
    "LastCPUBenchmarkSteps=166.659622",
    "LastCPUBenchmarkSteps=161.388962",
    "LastGPUBenchmarkSteps=1.632271",
    "LastGPUBenchmarkSteps=1.485639",
    "LastGPUBenchmarkSteps=1.126598",
    "LastGPUBenchmarkSteps=2.019072",
    "LastGPUBenchmarkSteps=10.963841",
    "LastGPUBenchmarkSteps=6.744454",
    "LastGPUBenchmarkSteps=10.038966",
    "LastGPUBenchmarkMultiplier=1.000000",
    "bUseHDRDisplayOutput=False",
    "bUseHDRDisplayCalibration=False",
    "HDRDisplayOutputNits=1000",
    "HDRPaperWhiteNits=203.000000",
    "HDRUILuminanceNits=203.000000",
    "bIsHDRUILuminanceSeparate=False",
    "",
    "[/Script/Engine.GameUserSettings]",
    "bUseDesiredScreenHeight=False",
    "",
    "[/Script/Bacchus.BCS_UserSettingsSubsystem]",
    "LastWindowTitle=Drunken Goddess Reflux",
    "",
)

_RESOLUTION_RE = re.compile(r"^\(X=(-?\d+),Y=(-?\d+)\)$")


@dataclass
class IniLine:
    kind: str          # "blank", "comment", "section", "key", "other"
    text: str
    eol: str
    section: str | None = None
    key: str | None = None
    value: str | None = None


class IniDocument:
    """Line-preserving UE config document model."""

    def __init__(self, lines: list[IniLine] | None = None):
        self.lines: list[IniLine] = lines or []

    @staticmethod
    def parse(data: bytes) -> "IniDocument":
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise _parse_error(f"INI is not valid UTF-8: {exc}") from exc
        if text.startswith("\ufeff"):
            # Preserve a BOM-less model only; BOM is non-standard in observed INI.
            raise _parse_error("INI starts with a UTF-8 BOM (not observed in original)")
        lines: list[IniLine] = []
        raw_lines = text.splitlines(keepends=True)
        # Preserve an empty file as zero lines.
        for lineno, raw in enumerate(raw_lines, start=1):
            if raw.endswith("\r\n"):
                body, eol = raw[:-2], "\r\n"
            elif raw.endswith("\n"):
                body, eol = raw[:-1], "\n"
            elif raw.endswith("\r"):
                body, eol = raw[:-1], "\r"
            else:
                body, eol = raw, ""
            stripped = body.strip()
            if stripped == "":
                lines.append(IniLine("blank", body, eol))
            elif stripped.startswith(";") or stripped.startswith("#"):
                lines.append(IniLine("comment", body, eol))
            elif body.startswith("[") and body.endswith("]"):
                name = body[1:-1]
                if not name:
                    raise _parse_error(f"INI line {lineno}: empty section name")
                lines.append(IniLine("section", body, eol, section=name))
            elif "=" in body:
                key, value = body.split("=", 1)
                key = key.strip()
                if not key:
                    raise _parse_error(f"INI line {lineno}: empty key")
                lines.append(IniLine("key", body, eol, key=key, value=value))
            else:
                raise _parse_error(
                    f"INI line {lineno}: malformed line {body!r} (expected section, key=value, comment or blank)"
                )
        return IniDocument(lines)

    def serialize(self) -> bytes:
        return "".join(line.text + line.eol for line in self.lines).encode("utf-8")

    def newline(self) -> str:
        for line in self.lines:
            if line.eol:
                return line.eol
        return "\r\n"

    # -- queries -----------------------------------------------------------

    def _section_ranges(self) -> list[tuple[str, int, int]]:
        """Return (section, header_index, end_index_exclusive)."""
        out: list[tuple[str, int, int]] = []
        i = 0
        n = len(self.lines)
        while i < n:
            if self.lines[i].kind == "section":
                name = self.lines[i].section or ""
                j = i + 1
                while j < n and self.lines[j].kind != "section":
                    j += 1
                out.append((name, i, j))
                i = j
            else:
                i += 1
        return out

    def section_names(self) -> list[str]:
        return [name for name, _, _ in self._section_ranges()]

    def _find_key_index(self, section: str, key: str) -> int | None:
        for name, start, end in self._section_ranges():
            if name != section:
                continue
            for i in range(start + 1, end):
                line = self.lines[i]
                if line.kind == "key" and line.key == key:
                    return i
        return None

    def keys(self, section: str) -> list[str]:
        out: list[str] = []
        for name, start, end in self._section_ranges():
            if name != section:
                continue
            for i in range(start + 1, end):
                line = self.lines[i]
                if line.kind == "key" and line.key not in out:
                    out.append(line.key)
        return out

    def get(self, section: str, key: str) -> str | None:
        idx = self._find_key_index(section, key)
        return None if idx is None else self.lines[idx].value

    def set(self, section: str, key: str, value: str) -> bool:
        if "\n" in value or "\r" in value:
            raise _validation("INI value must not contain newlines")
        idx = self._find_key_index(section, key)
        if idx is None:
            return False
        line = self.lines[idx]
        line.value = value
        line.text = f"{key}={value}"
        return True

    def _insert_key_after(self, index: int, key: str, value: str) -> int:
        eol = self.newline()
        line = IniLine("key", f"{key}={value}", eol, key=key, value=value)
        self.lines.insert(index + 1, line)
        return index + 1

    def add_key(self, section: str, key: str, value: str) -> bool:
        """Insert key after the last key line of an existing section."""
        if "\n" in value or "\r" in value:
            raise _validation("INI value must not contain newlines")
        if self._find_key_index(section, key) is not None:
            return self.set(section, key, value)
        for name, start, end in self._section_ranges():
            if name != section:
                continue
            insert_at = start
            for i in range(start + 1, end):
                if self.lines[i].kind == "key":
                    insert_at = i
            self._insert_key_after(insert_at, key, value)
            return True
        return False

    def ensure_section(self, section: str, values: list[tuple[str, str]] | None = None) -> None:
        """Append section (with optional keys) if it does not exist."""
        if section in self.section_names():
            return
        eol = self.newline()
        if self.lines and self.lines[-1].eol == "":
            # Terminate a final line that lacked an EOL before appending.
            self.lines[-1].eol = eol
        if self.lines and self.lines[-1].kind != "blank":
            self.lines.append(IniLine("blank", "", eol))
        self.lines.append(IniLine("section", f"[{section}]", eol, section=section))
        for key, value in values or []:
            self.lines.append(IniLine("key", f"{key}={value}", eol, key=key, value=value))


def _settings_ini_parse_value(desc: tuple, raw: str, key: str) -> Any:
    kind = desc[0]
    s = raw.strip()
    where = f"BCS_GameUserSettings.{key}"
    if kind == "int":
        if not re.fullmatch(r"[+-]?\d+", s):
            raise _validation(f"{where}: invalid int value {raw!r}")
        return _check_int(int(s, 10), -0x80000000, 0x7FFFFFFF, where)
    if kind == "bool":
        low = s.lower()
        if low == "true":
            return True
        if low == "false":
            return False
        raise _validation(f"{where}: invalid bool value {raw!r} (expected True/False)")
    if kind == "float":
        try:
            f = float(s)
        except ValueError as exc:
            raise _validation(f"{where}: invalid float value {raw!r}") from exc
        if not math.isfinite(f):
            raise _validation(f"{where}: non-finite float {raw!r}")
        return f
    if kind == "enum":
        enum_name = desc[1]
        spec = ENUMS[enum_name]
        for prefix in (f"{enum_name}_", f"{enum_name}::"):
            if s.startswith(prefix):
                member = s[len(prefix):]
                break
        else:
            member = s
        return _check_enum(enum_name, member, where)
    if kind == "name":
        if s == "":
            raise _validation(f"{where}: empty Name value")
        return s
    if kind == "intpoint":
        m = _RESOLUTION_RE.fullmatch(s)
        if not m:
            raise _validation(
                f"{where}: invalid IntPoint value {raw!r} (expected (X=<int>,Y=<int>))"
            )
        x = _check_int(int(m.group(1), 10), -0x80000000, 0x7FFFFFFF, where + ".X")
        y = _check_int(int(m.group(2), 10), -0x80000000, 0x7FFFFFFF, where + ".Y")
        return (x, y)
    raise _validation(f"{where}: unsupported INI field type {kind}")


def _settings_ini_format_value(desc: tuple, value: Any, key: str) -> str:
    kind = desc[0]
    where = f"BCS_GameUserSettings.{key}"
    if kind == "int":
        return str(_check_int(value, -0x80000000, 0x7FFFFFFF, where))
    if kind == "bool":
        if not isinstance(value, bool):
            raise _validation(f"{where}: expected bool")
        return "True" if value else "False"
    if kind == "float":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise _validation(f"{where}: expected float")
        f = float(value)
        if not math.isfinite(f):
            raise _validation(f"{where}: non-finite float refused")
        # UE config floats are written with %f (six decimals) by default; this
        # exact formatting was not observed in an original INI.
        return f"{f:.6f}"
    if kind == "enum":
        member = _check_enum(desc[1], value, where)
        # Observed spelling in captured INI: EBCS_TextSpeedType_Fast.
        return f"{desc[1]}_{member}"
    if kind == "name":
        if not isinstance(value, str) or value == "":
            raise _validation(f"{where}: Name must be a non-empty str")
        if "\n" in value or "\r" in value:
            raise _validation(f"{where}: Name must not contain newlines")
        return value
    if kind == "intpoint":
        enc_tag, _ = encode_value(desc, value, where)  # validation only
        assert enc_tag == 0x08
        x, y = value
        return f"(X={x},Y={y})"
    raise _validation(f"{where}: unsupported INI field type {kind}")


def settings_from_ini(doc: IniDocument) -> tuple[dict[str, Any], list[str]]:
    """Read BCS settings from an INI document.

    Returns (values, unknown_keys).  Missing section -> class defaults;
    missing keys -> defaults; malformed values -> ValidationFailed naming the
    key.  Keys in the section outside the 18 BCS properties are reported but
    not modified.
    """
    schema = SCHEMA_SETTINGS
    values = {name: clone_default(default) for name, _, default in schema.fields}
    unknown_keys: list[str] = []
    if INI_SETTINGS_SECTION_NAME not in doc.section_names():
        return values, unknown_keys
    for key in doc.keys(INI_SETTINGS_SECTION_NAME):
        if key in schema.field_map:
            _, desc, _ = schema.field_map[key]
            raw = doc.get(INI_SETTINGS_SECTION_NAME, key)
            assert raw is not None
            values[key] = _settings_ini_parse_value(desc, raw, key)
        else:
            unknown_keys.append(key)
    return values, unknown_keys


def fresh_game_user_settings_ini_bytes() -> bytes:
    """Exact bytes of the live original Windows GameUserSettings.ini capture.

    2,232 B, 81 CRLF lines, 4 sections, 72 key-value lines (including the
    duplicate benchmark-step keys), ";METADATA" prelude; sha256
    270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d.
    """
    return "".join(line + "\r\n" for line in INI_FRESH_TEMPLATE_LINES).encode("utf-8")


def default_game_user_settings_ini() -> IniDocument:
    """Parse fresh_game_user_settings_ini_bytes(); serialize() is byte-exact."""
    return IniDocument.parse(fresh_game_user_settings_ini_bytes())


def apply_settings_to_ini(
    doc: IniDocument,
    values: dict[str, Any],
    *,
    create_if_missing: bool = True,
    fresh_template: bool = True,
) -> None:
    """Apply typed BCS settings to an INI document in place.

    Updates/adds the 16 observed keys in canonical order.  The two GVAS-only
    keys are updated only when already present (they are absent from the
    observed original INI).  All other sections/lines/keys stay untouched.

    Missing section:
      * Empty document + create_if_missing=True + fresh_template=True: the
        document is materialized from default_game_user_settings_ini() (the
        captured original first-run file) and the typed keys are applied in
        place.  If the caller supplies the uninitialized class default
        BorderlessRenderResolution=(0,0), the template's captured (960,720) is
        kept; an explicit non-zero value overwrites it.  With class-default
        settings the result is byte-identical to the capture.
      * Non-empty document without the BCS section: a new BCS section is
        appended with the 16 observed keys (unchanged behavior).
      * create_if_missing=False: document untouched.
      fresh_template=False keeps the legacy-minimal append behavior for empty
      documents too (used by the legacy DGRS migrator, whose contract is an
      explicit minimal document plus a defaulted-key warning).
    """
    schema = SCHEMA_SETTINGS
    formatted: dict[str, str] = {}
    for name, desc, _ in schema.fields:
        if name in values:
            formatted[name] = _settings_ini_format_value(desc, values[name], name)
    section_present = INI_SETTINGS_SECTION_NAME in doc.section_names()
    materialized = False
    if not section_present:
        if not create_if_missing:
            return
        if fresh_template and not doc.lines:
            doc.lines = default_game_user_settings_ini().lines
            materialized = True
        else:
            ordered = [(k, formatted[k]) for k in INI_OBSERVED_KEYS if k in formatted]
            doc.ensure_section(INI_SETTINGS_SECTION_NAME, ordered)
            return
    # Update/add the canonical observed keys in order.
    last_idx: int | None = None
    for key in INI_OBSERVED_KEYS:
        if key not in formatted:
            continue
        # Uninitialized class default (0,0) sentinel on a freshly materialized
        # document: keep the captured first-run borderless resolution.
        if (
            materialized
            and key == "BorderlessRenderResolution"
            and formatted[key] == "(X=0,Y=0)"
        ):
            continue
        idx = doc._find_key_index(INI_SETTINGS_SECTION_NAME, key)
        if idx is not None:
            doc.set(INI_SETTINGS_SECTION_NAME, key, formatted[key])
            last_idx = idx
        else:
            # Insert after the last canonical key (or header if none yet).
            if last_idx is None:
                for name, start, _ in doc._section_ranges():
                    if name == INI_SETTINGS_SECTION_NAME:
                        last_idx = start
                        break
            assert last_idx is not None
            last_idx = doc._insert_key_after(last_idx, key, formatted[key])
    # GVAS-only keys: update only if already present.
    for key in INI_GVAS_ONLY_KEYS:
        if key in formatted and doc._find_key_index(INI_SETTINGS_SECTION_NAME, key) is not None:
            doc.set(INI_SETTINGS_SECTION_NAME, key, formatted[key])


# ---------------------------------------------------------------------------
# Paths and slots (recovered from exe 0x1461b1090 / 0x1461b0cf0)
# ---------------------------------------------------------------------------

PS4_SAVE_ROOT = "/data/DrunkenGoddessReflux"  # agreed interface p27/p65; console-PENDING


def _norm(path: str) -> str:
    return posixpath.normpath(path.replace("\\", "/"))


def windows_save_root(local_appdata: str) -> str:
    """Active save directory built by 0x1461b1090.

    Joins LOCALAPPDATA + ".." + "LocalLow" + "AllianceArts" +
    "PUKEY_GODDESS_SHOT_TRICK" (normalised: <AppData>/LocalLow/...).
    """
    if not isinstance(local_appdata, str) or not local_appdata:
        raise _validation("local_appdata must be a non-empty path string")
    return _norm(f"{local_appdata}/../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK")


def windows_legacy_save_root(local_appdata: str) -> str:
    """Legacy directory scanned by 0x1461b0cf0 (<root>/<name>.sav)."""
    if not isinstance(local_appdata, str) or not local_appdata:
        raise _validation("local_appdata must be a non-empty path string")
    return _norm(f"{local_appdata}/../LocalLow/AllianceArts/DrunkenGoddessReflux")


def windows_settings_path(local_appdata: str) -> str:
    """Observed Windows GameUserSettings.ini path."""
    if not isinstance(local_appdata, str) or not local_appdata:
        raise _validation("local_appdata must be a non-empty path string")
    return _norm(
        f"{local_appdata}/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini"
    )


def ps4_settings_path(root: str = PS4_SAVE_ROOT) -> str:
    """Host policy for PS4 settings file (console-PENDING)."""
    return posixpath.join(root, "GameUserSettings.ini")


def slot_path(root: str, slot: str) -> str:
    """Return <root>/<slot>.sav or "" for an unsafe/invalid slot name."""
    if not isinstance(root, str) or not root:
        return ""
    if not isinstance(slot, str) or slot in ("", ".", ".."):
        return ""
    if any(ch in slot for ch in ("/", "\\", ":", "\x00")):
        return ""
    # Windows also rejects trailing dots/spaces in path components.
    if slot.endswith(".") or slot.endswith(" "):
        return ""
    return posixpath.join(_norm(root), f"{slot}.sav")


def legacy_save_candidates(local_appdata: str, slot: str) -> list[str]:
    """Files the legacy scan can migrate for a slot: legacy .sav then active .sav."""
    root = windows_legacy_save_root(local_appdata)
    legacy = slot_path(root, slot)
    active = slot_path(windows_save_root(local_appdata), slot)
    if not legacy:
        return []
    if legacy == active:
        return [active]
    return [legacy, active]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _print_info(path: Path, tolerant: bool) -> int:
    data = path.read_bytes()
    policy = ORIGINAL_TOLERANT_POLICY if tolerant else DEFAULT_POLICY
    summary: dict[str, Any] = {
        "path": str(path),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    try:
        doc = parse_gvas(data, policy)
        summary["generic"] = {
            "magic": doc.header.magic.decode("ascii"),
            "file_version": doc.header.file_version,
            "ue4_version": doc.header.ue4_version,
            "ue5_version": doc.header.ue5_version,
            "engine": f"{doc.header.engine_major}.{doc.header.engine_minor}.{doc.header.engine_patch} CL {doc.header.engine_changelist}",
            "engine_branch": doc.header.engine_branch.text,
            "custom_version_format": doc.header.custom_version_format,
            "custom_version_count": len(doc.header.custom_versions),
            "class_name": doc.header.class_name.text,
            "class_leading_byte": doc.class_leading_byte,
            "properties": [
                {"name": p.name.text, "type": p.type_tree.name.text, "size": p.size, "tag": p.tag}
                for p in doc.properties
            ],
            "trailer_hex": doc.trailer.hex(),
            "all_properties_size": len(data),
        }
    except CodecError as exc:
        summary["generic_error"] = {"code": exc.code, "message": exc.message}
    try:
        tf = load_typed(data, policy)
        summary["typed"] = typed_to_dict(tf)
    except CodecError as exc:
        summary["typed_error"] = {"code": exc.code, "message": exc.message}
    print(json.dumps(summary, indent=2, sort_keys=False))
    return 0


def _print_roundtrip(path: Path) -> int:
    data = path.read_bytes()
    policy = ORIGINAL_TOLERANT_POLICY
    try:
        doc = parse_gvas(data, policy)
        out = serialize_gvas(doc)
        if out != data:
            print(f"ROUNDTRIP_FAIL {path} generic serialize differs ({len(out)} vs {len(data)})")
            return 1
        print(f"ROUNDTRIP_OK {path} generic size={len(data)} sha256={hashlib.sha256(out).hexdigest()}")
        try:
            tf = load_typed(data, policy)
            out2 = save_typed(tf)
            if out2 != data:
                print(
                    f"TYPED_ROUNDTRIP_FAIL {path} typed serialize differs "
                    f"({len(out2)} vs {len(data)})"
                )
                return 1
            print(
                f"TYPED_ROUNDTRIP_OK {path} class={tf.class_name} "
                f"unknown={len(tf.unknown_properties)}"
            )
        except CodecError as exc:
            print(f"TYPED_SKIP {path} {exc.code}: {exc.message}")
        return 0
    except CodecError as exc:
        print(f"ROUNDTRIP_ERROR {path} {exc.code}: {exc.message}")
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_info = sub.add_parser("info", help="print generic/typed summary as JSON")
    p_info.add_argument("file")
    p_info.add_argument("--tolerant", action="store_true", help="use original tolerant header policy")
    p_rt = sub.add_parser("roundtrip", help="verify byte-exact parse/serialize round-trip")
    p_rt.add_argument("file")
    p_val = sub.add_parser("validate", help="typed-load a save and print JSON")
    p_val.add_argument("file")
    p_paths = sub.add_parser("paths", help="print recovered paths for a sample LOCALAPPDATA")
    p_paths.add_argument("--local-appdata", default=r"C:\Users\Example\AppData\Local")
    args = parser.parse_args(argv)
    if args.cmd == "info":
        return _print_info(Path(args.file), args.tolerant)
    if args.cmd == "roundtrip":
        return _print_roundtrip(Path(args.file))
    if args.cmd == "validate":
        data = Path(args.file).read_bytes()
        tf = load_typed(data, ORIGINAL_TOLERANT_POLICY)
        print(json.dumps(typed_to_dict(tf), indent=2))
        return 0
    if args.cmd == "paths":
        local = args.local_appdata
        print(
            json.dumps(
                {
                    "save_root": windows_save_root(local),
                    "legacy_save_root": windows_legacy_save_root(local),
                    "settings_path": windows_settings_path(local),
                    "slots": {slot: slot_path(windows_save_root(local), slot) for slot in SLOT_NAMES},
                    "ps4_save_root": PS4_SAVE_ROOT,
                    "ps4_settings_path": ps4_settings_path(),
                },
                indent=2,
            )
        )
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
