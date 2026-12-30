#!/usr/bin/env python3
"""p45 agent-11 helper: independent GVAS core serializer/parser probe.

Helper deliverable for task p45 (owner agent-54).  Scope: exe-verified GVAS
*core* serialization evidence plus an independent GVAS parser/serializer with
its own vectors and differential cross-checks.  All artifacts live under
helper-owned ``p45_agent11_*`` paths.

What is recovered from the shipping executable (static evidence, see
``docs/rev/p45_agent11_gvas_core.md``):

* Writer ``0x14289ad60`` (SaveGameToMemory path): FMemoryWriter ctor
  ``0x1412ec0f0``, header serializer ``0x1428a2480`` (call at
  ``0x14289aea1``), proxy archive ctor ``0x1413bb4c0`` (call at
  ``0x14289aeb1``), ``[UObject_vtable+0xc8]`` serialize call at
  ``0x14289aec0``.  The writer itself writes nothing after the class FString;
  the object/property stream is emitted through the proxy archive.
* Header serializer ``0x1428a2480`` order: magic dword 0x53415647,
  FileVersion i32, FPackageFileVersion (UE4 i32, UE5 i32), FEngineVersion
  (u16 x3 + u32 CL + branch FString), CustomVersionFormat i32, custom version
  table via ``0x1412fb1f0``, class FString via FString serializer
  ``0x14115fda0`` (tail jump at ``0x1428a25b4``).  No byte follows the class
  FString inside the header serializer.
* ``UObject::Serialize(FArchive&)`` ``0x14145f1a0`` / ``0x14145f210`` calls
  the tagged-properties routine through ``[UClass_vtable+0x2d0]`` at
  ``0x14145f4cc`` (saving branch of ``0x14145f400``).  The single leading byte
  observed directly after the class FString is emitted inside that tagged
  property stream; exact UClass/vtable target is RTTI-stripped and remains an
  explicit static-analysis bound (runtime breakpoint probe listed in docs).
* ``0x1414472c0`` (called at ``0x14145f34e``): saving branch
  (``0x141447498``, selected by archive flags at ``0x1414472e7``/``0x1414472ef``)
  computes the 16-byte object GUID (``0x141443c70``), ORs its four dwords,
  ``setne r8b`` at ``0x1414474bf`` (1 iff GUID nonzero), calls ``0x1412fd440``
  at ``0x1414474c6``.  Loading branch calls the same ``0x1412fd440`` at
  ``0x14144730f`` and, when it returns true, reads a 16-byte GUID via FGuid
  serializer ``0x1412a1700`` (call at ``0x141447333``).  ``0x1412fd440`` has a
  direct-buffer read fast path (``0x1412fd452..0x1412fd476``) that reads a
  4-byte dword and returns ``dword != 0``; otherwise it serializes the 4-byte
  dword through archive vtable+0x178 (``0x141212150``), initializes it to 0 on
  load (``[archive+0x28] & 1``), writes the supplied flag on save, then checks
  ``dword <= 1`` and calls error helper ``0x1412eeca0`` otherwise.  On save it
  returns the input flag; if 1, the ``0x1414474cf`` path writes the 16-byte
  GUID via ``0x1412a1700`` (call at ``0x1414474ff``).  Thus the 4 bytes after
  ``None`` are a GUID presence flag (0 = no GUID, 1 = 16-byte GUID follows),
  written only as 0/1; the serializing path rejects values > 1.  Whether a
  crafted flag > 1 can be read through the direct-buffer fast path as "GUID
  present" is not settled statically and is recorded as a bounded nuance.
* Leading byte: observed 0x00 in real captures; p45 vector leading1 has 0x01.
  Our parser treats it as an opaque single byte, preserved byte-exactly.

The tool is self-contained (Python standard library only; optionally invokes
external probe commands during ``crosscheck``).  It never writes or commits
original game binaries.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Pinned format constants (observed in shipping saves / p12+p45 investigations)
# ---------------------------------------------------------------------------

GVAS_MAGIC = b"GVAS"
GVAS_MAGIC_DWORD = 0x53415647
SAVE_FILE_VERSION = 3
DEFAULT_UE4_VERSION = 522
DEFAULT_UE5_VERSION = 1018
DEFAULT_ENGINE_MAJOR = 5
DEFAULT_ENGINE_MINOR = 8
DEFAULT_ENGINE_PATCH = 4
DEFAULT_ENGINE_CHANGELIST = 58902052
DEFAULT_ENGINE_BRANCH = "++UE5+Release-5.8"
DEFAULT_CUSTOM_FORMAT = 3
DEFAULT_CLASS_SAVEGAME = "/Script/Bacchus.BCS_SaveGame"
DEFAULT_CLASS_SETTINGS = "/Script/Bacchus.BCS_GameUserSettings"

#: 83 (GUID, version) entries in the shipping header, in wire order.
#: Derived manifest (hex GUIDs + i32 versions); used only to build default
#: headers and verify the pinned 1763/1771-byte default container bytes.
DEFAULT_CUSTOM_VERSIONS: list[tuple[str, int]] = [
    ("22d5549cbe4f26a846072194d082b461", 44), ("a35c9162f74b8e1cc7120ea3f79d21c8", 44), ("240d40cc7b4ee9e083a2f99b27c0c0dc", 0), ("e432d8b00d4f891fb77ecfaca24afd36", 10),
    ("2843c6e1534d2ca2868e6ca38cbd1764", 0), ("3cc15e37fb48e406f08400b57e712a26", 4), ("ed68b0e4e94294f40bda31a241bb462e", 40), ("3f74fccf8044b043df14919373201d17", 37),
    ("b5492bb0e94420bbb73204a36003e452", 3), ("5c10e4a4b549a159c440c5a7eedf7e54", 0), ("c931c839dc47e65a179c449a7c8e1c3e", 0), ("331bf078984feaebea84b4b9a25ab9cc", 20),
    ("0f383166e0434d2d27cf09805aa95669", 0), ("9f8bf812fc4a75880cd97ca629bd3a38", 49), ("4ce75a7b104c70d2985758a95a2a210b", 13), ("186929d7dd4bd61da864e29d8438c13c", 3),
    ("7852a1c2fe4ae7bfff90176c55f71d53", 1), ("d4a3ac6ec14cec40ed8b86b7c58f4209", 3), ("dd75e5292746a3e076d2109deadc2c23", 17), ("5da643af4749d37f8e3e739805bbc1d9", 15),
    ("ec6c266b8f4bc71ed9e40ba307fc4209", 1), ("613df70dea473fa2e98927b79a49410c", 1), ("86181d60844f64acded316aad6c7ea0d", 268), ("5b2cbc8de043a754bbfc68a76090a27d", 8),
    ("b7064c5bf84a632470bf5b80ddd0f5cd", 15), ("686308e7584c236b701b3984915e2616", 20), ("d6bcff9d58014f49821221e288a8923c", 11), ("acd0aef26f41fe9a7faa6486fcd626fa", 1),
    ("0b1f4f17a545c6b4e82e3fb17d91fbd0", 10), ("834af9356c4058e2f50918a37c241096", 41), ("6ec18fb6e2421b8b5c2153b4fe448805", 1), ("0685e1b2c2cf7342bbf44ea507ba8b75", 1),
    ("3689f564ba421bfd897296ba4efad0d5", 1), ("81d57d69ab414fe6ec514aaa28b6b7be", 123), ("425e9bd8464dbd24a8ac1284791764df", 68), ("525dda5948493212785978b88be9b870", 9),
    ("27d80e6f954809a68d99919ca40e1890", 2), ("e38bd5308242ea9559b1e3a66ab0ebd8", 1), ("e79e7f713a49b0e93291b3880781381b", 24), ("aa1c1ee25e4247afd46abf89bba8444c", 0),
    ("7e154a13a349e2d53c844e8d319efe98", 5), ("fc09c46886499570d2ac6389835186c4", 3), ("2e20139579b2a1ebbae57ff1f2c390ab", 5), ("1c1be3b6ec119fd2859f7e85e270996f", 1),
    ("40eb564adc11f5107e34d392e76ac9b2", 3), ("f215c2dcd04cb46ca0a29396236d6abe", 2), ("8a991784ec43c0bb19d1b38122272d07", 19), ("004a8ad7974658e8b519a8bab4467d48", 18),
    ("86f879551f4c3a937b08ba832fb96163", 2), ("52be2f610b4053da914f0d917c85b19f", 1), ("0153d279f841af47e710cfad165c4197", 2), ("753f4e80494b8870068cd6a4dcb67e3c", 5),
    ("f448d01e684c2e2fa453d0892d108ff1", 1), ("eab762a43a4e99f41fecc199b2e12482", 4), ("4f359d502f49e6f6b28549a71c633c07", 0), ("bdfdb52e104dac018ff33681daa59333", 5),
    ("78563412785634127856341278563412", 5), ("8ee1af23584ee14c52c2618db7be53b9", 11), ("3ef0a495e4490b7e56d343bad987ff94", 7), ("194d0c4370495471699b6987e5b090df", 15),
    ("bd32feaa144c9553255e6ab6ddd13210", 1), ("f20a68fba34bef59b519a8ba3d44c873", 2), ("0eb75099174e1ab40dfaccbbd67f8157", 1), ("fa7af5fc8342765058e6a9b9322da0ff", 93),
    ("3113e22823471f5064fa10811eda10ea", 19), ("def0c460344c268b017293aacc09ff5d", 1), ("a98ccb8b7c492b64549875abe15c8744", 1), ("27c22654b245314b1fed9b9b26b17f32", 2),
    ("ed0a3111614d552ea39a67af2c08a1c5", 17), ("ed0a3111614d552ea39a67af2a08a1c5", 7), ("4e7ce782a5432333c5136bb4f30d3197", 0), ("7b47250901403d7673d6919d11b4750b", 1),
    ("1b218842c6164845b267761a002a7a50", 1), ("e7a30463594f5900bd21fc8c4efd2177", 0), ("9b9549dce74dc05388ea5691395d7c5e", 25), ("fb0c82a75943a720142c548c50cf2396", 43),
    ("1a5c8ae60dcac342b24114b0ddf2c128", 33), ("85d2f3b7085e1c4a719f6b2d148a0ec5", 6), ("aae1ed937573ca10288af94da057b149", 14), ("78bbdff6e4a050bb4db8184023afcb60", 14),
    ("9b3549dce74dc05388ea2691395d1c5e", 0), ("965196abfc08d8458d22d7b79e56ad78", 1), ("cdb08acbde4b8ce7931362a862efe914", 0),
]

MAX_STRING_BYTES = 1 << 20
MAX_CUSTOM_VERSIONS = 4096
MAX_TYPE_DEPTH = 32
MAX_TYPE_CHILDREN = 256
MAX_PROPERTIES = 100000
MAX_CONTAINER_COUNT = 1000000
TRAILER_FLAG_NO_GUID = 0
TRAILER_FLAG_GUID = 1


class GvasError(Exception):
    """Structured parse/serialize error (never a bare exception for bad input)."""

    def __init__(self, code: str, message: str, offset: int | None = None):
        super().__init__(f"{code}: {message}" + (f" (offset {offset})" if offset is not None else ""))
        self.code = code
        self.message = message
        self.offset = offset


class _Unsupported(Exception):
    """Internal: known type-name family not modeled by this helper -> preserve raw."""


@dataclass(frozen=True)
class FStringVal:
    """Exact UE FString wire payload after the i32 length (includes NUL)."""

    raw: bytes
    utf16: bool = False

    def __post_init__(self) -> None:
        if not self.raw and self.utf16:
            raise GvasError("invalid_fstring", "empty FString cannot be marked utf16")
        if self.utf16 and len(self.raw) % 2:
            raise GvasError("invalid_fstring", "utf16 FString payload has odd byte length")
        if len(self.raw) > MAX_STRING_BYTES:
            raise GvasError("fstring_too_long", f"FString payload {len(self.raw)} bytes")

    @property
    def text(self) -> str:
        if not self.raw:
            return ""
        if self.utf16:
            return self.raw.decode("utf-16-le", errors="surrogatepass").rstrip("\x00")
        return self.raw.decode("latin-1").rstrip("\x00")

    @classmethod
    def from_text(cls, text: str) -> "FStringVal":
        if not isinstance(text, str):
            raise TypeError("FString text must be str")
        if text == "":
            return cls(b"", False)
        try:
            raw = text.encode("latin-1") + b"\x00"
        except UnicodeEncodeError as exc:
            raise GvasError("non_ansi_text", "use from_utf16 for non latin-1 text") from exc
        return cls(raw, False)

    @classmethod
    def from_utf16(cls, text: str) -> "FStringVal":
        if text == "":
            return cls(b"", False)
        return cls((text + "\x00").encode("utf-16-le"), True)

    def encode(self) -> bytes:
        if not self.raw:
            return struct.pack("<i", 0)
        if self.utf16:
            return struct.pack("<i", -(len(self.raw) // 2)) + self.raw
        return struct.pack("<i", len(self.raw)) + self.raw

    def to_json(self) -> str:
        return self.text


class Reader:
    __slots__ = ("data", "pos", "what")

    def __init__(self, data: bytes, what: str = "stream"):
        self.data = data
        self.pos = 0
        self.what = what

    def remaining(self) -> int:
        return len(self.data) - self.pos

    def need(self, n: int, label: str) -> None:
        if n < 0 or n > len(self.data) - self.pos:
            raise GvasError(
                "truncated",
                f"{self.what}: truncated {label} need {n} have {self.remaining()}",
                self.pos,
            )

    def read(self, n: int, label: str) -> bytes:
        self.need(n, label)
        out = self.data[self.pos : self.pos + n]
        self.pos += n
        return out

    def u8(self, label: str) -> int:
        return self.read(1, label)[0]

    def u16(self, label: str) -> int:
        return struct.unpack("<H", self.read(2, label))[0]

    def i32(self, label: str) -> int:
        return struct.unpack("<i", self.read(4, label))[0]

    def u32(self, label: str) -> int:
        return struct.unpack("<I", self.read(4, label))[0]

    def fstring(self, label: str) -> FStringVal:
        length = self.i32(f"{label} length")
        if length == 0:
            return FStringVal(b"", False)
        if length > 0:
            if length > MAX_STRING_BYTES:
                raise GvasError("fstring_too_long", f"{self.what}: {label} length {length}", self.pos)
            raw = self.read(length, label)
            return FStringVal(raw, False)
        units = -length
        if units > MAX_STRING_BYTES // 2:
            raise GvasError("fstring_too_long", f"{self.what}: {label} utf16 units {units}", self.pos)
        raw = self.read(units * 2, label)
        return FStringVal(raw, True)


@dataclass
class TypeNode:
    name: FStringVal
    children: list["TypeNode"] = field(default_factory=list)

    def sig(self) -> tuple:
        return (self.name.text, tuple(c.sig() for c in self.children))

    @classmethod
    def from_sig(cls, sig: tuple) -> "TypeNode":
        return cls(FStringVal.from_text(sig[0]), [cls.from_sig(c) for c in sig[1]])


def parse_type_node(r: Reader, depth: int = 0) -> TypeNode:
    if depth > MAX_TYPE_DEPTH:
        raise GvasError("type_tree_too_deep", f"type tree depth > {MAX_TYPE_DEPTH}", r.pos)
    name = r.fstring("type_name")
    count = r.i32("type_child_count")
    if count < 0 or count > MAX_TYPE_CHILDREN:
        raise GvasError("invalid_type_children", f"type tree child count {count}", r.pos)
    if count > r.remaining() // 4:
        raise GvasError("truncated", f"type tree child count {count} exceeds remaining bytes", r.pos)
    children = [parse_type_node(r, depth + 1) for _ in range(count)]
    return TypeNode(name, children)


def encode_type_node(node: TypeNode, out: bytearray) -> None:
    out += node.name.encode()
    if len(node.children) > MAX_TYPE_CHILDREN:
        raise GvasError("invalid_type_children", "too many type children")
    out += struct.pack("<i", len(node.children))
    for child in node.children:
        encode_type_node(child, out)


@dataclass
class Property:
    name: FStringVal
    type_tree: TypeNode
    size: int
    tag: int
    payload: bytes
    typed: bool = False
    value: Any = None
    raw_reason: str | None = None


@dataclass
class Header:
    magic: bytes = GVAS_MAGIC
    file_version: int = SAVE_FILE_VERSION
    ue4_version: int = DEFAULT_UE4_VERSION
    ue5_version: int = DEFAULT_UE5_VERSION
    engine_major: int = DEFAULT_ENGINE_MAJOR
    engine_minor: int = DEFAULT_ENGINE_MINOR
    engine_patch: int = DEFAULT_ENGINE_PATCH
    engine_changelist: int = DEFAULT_ENGINE_CHANGELIST
    engine_branch: FStringVal = field(default_factory=lambda: FStringVal.from_text(DEFAULT_ENGINE_BRANCH))
    custom_version_format: int = DEFAULT_CUSTOM_FORMAT
    custom_versions: list[tuple[str, int]] = field(default_factory=lambda: list(DEFAULT_CUSTOM_VERSIONS))
    class_name: FStringVal = field(default_factory=lambda: FStringVal.from_text(DEFAULT_CLASS_SAVEGAME))


@dataclass
class Document:
    header: Header
    leading_byte: int = 0
    properties: list[Property] = field(default_factory=list)
    guid_flag: int = TRAILER_FLAG_NO_GUID
    guid: bytes | None = None
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ParseOptions:
    #: strict host policy: FileVersion == 3, UE4>=522, UE5>=1018, format == 3.
    strict: bool = False

    def prop(self, name: str) -> bool:
        return self.strict


def parse_header(r: Reader, opts: ParseOptions) -> tuple[Header, list[str]]:
    warnings: list[str] = []
    if r.remaining() < 4:
        raise GvasError("truncated", "file shorter than 4-byte magic", 0)
    magic = r.read(4, "magic")
    if magic != GVAS_MAGIC:
        raise GvasError("bad_magic", f"magic {magic!r} != {GVAS_MAGIC!r} (dword 0x53415647)", 0)
    file_version = r.i32("FileVersion")
    if file_version < 3:
        raise GvasError(
            "legacy_file_version",
            f"FileVersion {file_version}: loader takes legacy branch (<3); layout not modeled",
            4,
        )
    if file_version != SAVE_FILE_VERSION:
        if opts.strict:
            raise GvasError("unsupported_file_version", f"strict policy requires FileVersion 3, got {file_version}", 4)
        warnings.append("file_version_not_3")
    ue4 = r.i32("UE4Version")
    ue5 = r.i32("UE5Version")
    if opts.strict and (ue4 < DEFAULT_UE4_VERSION or ue5 < DEFAULT_UE5_VERSION):
        raise GvasError("unsupported_file_version", f"strict policy floor UE4>=522/UE5>=1018, got {ue4}/{ue5}", 8)
    major = r.u16("EngineMajor")
    minor = r.u16("EngineMinor")
    patch = r.u16("EnginePatch")
    changelist = r.u32("EngineChangelist")
    branch = r.fstring("EngineBranch")
    fmt = r.i32("CustomVersionFormat")
    if fmt != DEFAULT_CUSTOM_FORMAT:
        if opts.strict:
            raise GvasError("unsupported_custom_version_format", f"strict policy requires format 3, got {fmt}", r.pos - 4)
        warnings.append("custom_version_format_not_3")
    count = r.i32("CustomVersionCount")
    if count < 0 or count > MAX_CUSTOM_VERSIONS:
        raise GvasError("invalid_custom_version_count", f"custom version count {count}", r.pos - 4)
    if count * 20 > r.remaining():
        raise GvasError("truncated", f"custom version table needs {count * 20} bytes have {r.remaining()}", r.pos)
    versions: list[tuple[str, int]] = []
    for _ in range(count):
        guid = r.read(16, "custom_version_guid").hex()
        ver = r.i32("custom_version_version")
        versions.append((guid, ver))
    class_name = r.fstring("SaveGameClassName")
    header = Header(
        magic=magic, file_version=file_version, ue4_version=ue4, ue5_version=ue5,
        engine_major=major, engine_minor=minor, engine_patch=patch,
        engine_changelist=changelist, engine_branch=branch,
        custom_version_format=fmt, custom_versions=versions, class_name=class_name,
    )
    return header, warnings


def serialize_header(header: Header) -> bytes:
    if header.magic != GVAS_MAGIC:
        raise GvasError("bad_magic", "header magic must be GVAS")
    if header.file_version < 3:
        raise GvasError("legacy_file_version", "serializer writes FileVersion >= 3 only")
    if not (0 <= header.engine_major <= 0xFFFF and 0 <= header.engine_minor <= 0xFFFF and 0 <= header.engine_patch <= 0xFFFF):
        raise GvasError("invalid_engine_version", "u16 engine version out of range")
    if not (0 <= header.engine_changelist <= 0xFFFFFFFF):
        raise GvasError("invalid_engine_version", "engine changelist out of u32 range")
    out = bytearray(header.magic)
    out += struct.pack("<iii", header.file_version, header.ue4_version, header.ue5_version)
    out += struct.pack("<HHHI", header.engine_major, header.engine_minor, header.engine_patch, header.engine_changelist)
    out += header.engine_branch.encode()
    out += struct.pack("<i", header.custom_version_format)
    if len(header.custom_versions) > MAX_CUSTOM_VERSIONS:
        raise GvasError("invalid_custom_version_count", "custom version table too large")
    out += struct.pack("<i", len(header.custom_versions))
    for guid_hex, ver in header.custom_versions:
        try:
            guid = bytes.fromhex(guid_hex)
        except ValueError as exc:
            raise GvasError("invalid_custom_version_guid", f"bad guid {guid_hex!r}") from exc
        if len(guid) != 16:
            raise GvasError("invalid_custom_version_guid", f"guid must be 16 bytes: {guid_hex!r}")
        out += guid + struct.pack("<i", ver)
    out += header.class_name.encode()
    return bytes(out)

# ---------------------------------------------------------------------------
# Typed payload codec (from the property type tree, tag and size grammar)
# ---------------------------------------------------------------------------

SCALAR_SIZES = {
    "IntProperty": 4,
    "UInt32Property": 4,
    "Int64Property": 8,
    "UInt64Property": 8,
    "FloatProperty": 4,
    "DoubleProperty": 8,
}
STRING_TYPES = {"StrProperty", "NameProperty"}
TAGGED_STRUCT_TYPES = {"DateTime", "IntPoint"}
NATIVE_STRUCT_SIZES = {
    "DateTime": 8,
    "IntPoint": 8,
    "Guid": 16,
    "Vector": 12,
    "Vector2D": 8,
    "Vector4": 16,
    "Rotator": 12,
    "Quat": 16,
    "Color": 4,
    "LinearColor": 16,
}


def _decode_scalar(name: str, r: Reader, where: str) -> Any:
    if name == "IntProperty":
        return r.i32(f"{where}.Int")
    if name == "UInt32Property":
        return r.u32(f"{where}.UInt32")
    if name == "Int64Property":
        return struct.unpack("<q", r.read(8, f"{where}.Int64"))[0]
    if name == "UInt64Property":
        return struct.unpack("<Q", r.read(8, f"{where}.UInt64"))[0]
    if name == "FloatProperty":
        val = struct.unpack("<f", r.read(4, f"{where}.Float"))[0]
        if val != val or val in (float("inf"), float("-inf")):
            raise GvasError("non_finite_float", f"{where}: non-finite float", r.pos - 4)
        return val
    if name == "DoubleProperty":
        val = struct.unpack("<d", r.read(8, f"{where}.Double"))[0]
        if val != val or val in (float("inf"), float("-inf")):
            raise GvasError("non_finite_double", f"{where}: non-finite double", r.pos - 8)
        return val
    if name in STRING_TYPES:
        return r.fstring(f"{where}.{name}")
    raise _Unsupported(f"scalar {name}")


def _encode_scalar(name: str, value: Any, out: bytearray) -> None:
    try:
        if name == "IntProperty":
            out += struct.pack("<i", value)
        elif name == "UInt32Property":
            out += struct.pack("<I", value)
        elif name == "Int64Property":
            out += struct.pack("<q", value)
        elif name == "UInt64Property":
            out += struct.pack("<Q", value)
        elif name == "FloatProperty":
            out += struct.pack("<f", value)
        elif name == "DoubleProperty":
            out += struct.pack("<d", value)
        elif name in STRING_TYPES:
            if not isinstance(value, FStringVal):
                raise GvasError("invalid_value", f"{name} expects FStringVal")
            out += value.encode()
        else:
            raise _Unsupported(f"scalar {name}")
    except (struct.error, OverflowError) as exc:
        raise GvasError("invalid_value", f"{name}: {exc}") from exc


def _enum_type_name(node: TypeNode, where: str) -> str:
    """EnumProperty tree: [<EnumName node>[package...], ByteProperty]."""
    if node.name.text != "EnumProperty":
        raise GvasError("invalid_type_tree", f"{where}: expected EnumProperty at element")
    if node.children:
        return node.children[0].name.text
    return ""


def _decode_element(node: TypeNode, r: Reader, where: str) -> Any:
    """Decode one untagged array/map element according to its type node."""
    name = node.name.text
    if name == "BoolProperty":
        raise _Unsupported("bool array/map element")
    if name in SCALAR_SIZES or name in STRING_TYPES:
        if node.children:
            raise GvasError("invalid_type_tree", f"{where}: {name} must have no children")
        return _decode_scalar(name, r, where)
    if name == "ByteProperty":
        if not node.children:
            return r.u8(f"{where}.Byte")
        return r.fstring(f"{where}.EnumByte")
    if name == "EnumProperty":
        enum_name = _enum_type_name(node, where)
        val = r.fstring(f"{where}.Enum")
        prefix = f"{enum_name}::" if enum_name else ""
        if prefix and not val.text.startswith(prefix):
            raise GvasError("invalid_enum_value", f"{where}: {val.text!r} lacks {prefix!r}", r.pos)
        return val
    if name == "StructProperty":
        if not node.children:
            raise GvasError("invalid_type_tree", f"{where}: StructProperty lacks struct name child")
        struct_name = node.children[0].name.text
        if struct_name in NATIVE_STRUCT_SIZES:
            raw = r.read(NATIVE_STRUCT_SIZES[struct_name], f"{where}.{struct_name}")
            return _decode_native_struct(struct_name, raw, where)
        return parse_property_list(r, ParseOptions(), [], f"{where}.struct")
    raise _Unsupported(f"element type {name}")


def _encode_element(node: TypeNode, value: Any, out: bytearray, where: str) -> None:
    name = node.name.text
    if name in SCALAR_SIZES or name in STRING_TYPES:
        _encode_scalar(name, value, out)
        return
    if name == "ByteProperty":
        if not node.children:
            if not (0 <= value <= 255):
                raise GvasError("invalid_value", f"{where}: byte out of range")
            out.append(value)
        else:
            out += value.encode()
        return
    if name == "EnumProperty":
        if not isinstance(value, FStringVal):
            raise GvasError("invalid_value", f"{where}: enum expects FStringVal")
        out += value.encode()
        return
    if name == "StructProperty":
        if not node.children:
            raise GvasError("invalid_type_tree", f"{where}: StructProperty lacks struct name")
        struct_name = node.children[0].name.text
        if struct_name in NATIVE_STRUCT_SIZES:
            out += _encode_native_struct(struct_name, value, where)
            return
        if not isinstance(value, list):
            raise GvasError("invalid_value", f"{where}: struct element expects property list")
        for prop in value:
            out += encode_property(prop)
        out += FStringVal.from_text("None").encode()
        return
    raise GvasError("invalid_value", f"{where}: cannot encode element type {name}")


def _decode_native_struct(name: str, raw: bytes, where: str) -> Any:
    if name == "DateTime":
        return struct.unpack("<Q", raw)[0]
    if name == "IntPoint":
        return struct.unpack("<ii", raw)
    return raw


def _encode_native_struct(name: str, value: Any, where: str) -> bytes:
    try:
        if name == "DateTime":
            return struct.pack("<Q", value)
        if name == "IntPoint":
            x, y = value
            return struct.pack("<ii", x, y)
        if not isinstance(value, (bytes, bytearray)) or len(value) != NATIVE_STRUCT_SIZES[name]:
            raise GvasError("invalid_value", f"{where}: {name} expects {NATIVE_STRUCT_SIZES[name]} bytes")
        return bytes(value)
    except (struct.error, TypeError, ValueError) as exc:
        raise GvasError("invalid_value", f"{where}: {name}: {exc}") from exc


def _decode_tagged(node: TypeNode, tag: int, payload: bytes, where: str) -> tuple[bool, Any]:
    """Return (typed, value); unknown/unmodeled families return (False, None)."""
    name = node.name.text
    r = Reader(payload, where)
    if name == "BoolProperty":
        if node.children:
            raise GvasError("invalid_type_tree", f"{where}: BoolProperty must have no children")
        if payload:
            raise GvasError("invalid_bool_payload", f"{where}: BoolProperty size {len(payload)} != 0")
        if tag not in (0x00, 0x10):
            raise GvasError("unexpected_property_tag", f"{where}: BoolProperty tag 0x{tag:02x} not 0x00/0x10")
        return True, tag == 0x10
    if name in SCALAR_SIZES or name in STRING_TYPES:
        if node.children:
            raise GvasError("invalid_type_tree", f"{where}: {name} must have no children")
        if tag != 0x00:
            raise GvasError("unexpected_property_tag", f"{where}: {name} tag 0x{tag:02x} != 0x00")
        val = _decode_scalar(name, r, where)
        if r.remaining():
            raise GvasError("invalid_payload_size", f"{where}: {r.remaining()} trailing bytes in {name} payload")
        return True, val
    if name == "ByteProperty":
        if tag != 0x00:
            raise GvasError("unexpected_property_tag", f"{where}: ByteProperty tag 0x{tag:02x} != 0x00")
        if not node.children:
            if len(payload) != 1:
                raise GvasError("invalid_payload_size", f"{where}: ByteProperty size {len(payload)} != 1")
            return True, payload[0]
        val = r.fstring(f"{where}.EnumByte")
        if r.remaining():
            raise GvasError("invalid_payload_size", f"{where}: trailing bytes after ByteProperty enum string")
        return True, val
    if name == "EnumProperty":
        if len(node.children) != 2 or node.children[1].name.text != "ByteProperty":
            raise GvasError("invalid_type_tree", f"{where}: EnumProperty tree must be [EnumType, ByteProperty]")
        if tag != 0x00:
            raise GvasError("unexpected_property_tag", f"{where}: EnumProperty tag 0x{tag:02x} != 0x00")
        enum_name = node.children[0].name.text
        val = r.fstring(f"{where}.Enum")
        prefix = f"{enum_name}::" if enum_name else ""
        if prefix and not val.text.startswith(prefix):
            raise GvasError("invalid_enum_value", f"{where}: {val.text!r} lacks expected prefix {prefix!r}")
        if r.remaining():
            raise GvasError("invalid_payload_size", f"{where}: trailing bytes after EnumProperty string")
        return True, val
    if name == "StructProperty":
        if not node.children:
            raise GvasError("invalid_type_tree", f"{where}: StructProperty tree lacks struct name")
        struct_name = node.children[0].name.text
        if tag == 0x08:
            # Native-layout struct payload flag. Only the fixed layouts listed in
            # NATIVE_STRUCT_SIZES are decoded; other tag-0x08 structs stay raw.
            if struct_name not in NATIVE_STRUCT_SIZES:
                return False, None
            raw = r.read(NATIVE_STRUCT_SIZES[struct_name], f"{where}.{struct_name}")
            if r.remaining():
                raise GvasError("invalid_payload_size", f"{where}: {struct_name} payload has trailing bytes")
            return True, _decode_native_struct(struct_name, raw, where)
        if tag != 0x00:
            raise GvasError("unexpected_property_tag", f"{where}: StructProperty tag 0x{tag:02x} not 0x00/0x08")
        # Tag 0x00: tag-delimited nested property list + None.  Opaque/native
        # binary payloads (e.g. Guid bytes in a forward-compat property) fail
        # while reading the first nested field and are preserved raw so the
        # document still round-trips byte-exactly.
        try:
            nested = parse_property_list(r, ParseOptions(), [], f"{where}.{struct_name}")
        except GvasError as exc:
            first_field_fail = (
                (exc.code in ("truncated", "fstring_too_long") and exc.offset in (0, 4))
                or (exc.offset == 0 and exc.code in ("duplicate_property", "invalid_type_children", "type_tree_too_deep"))
            )
            if first_field_fail:
                raise _Unsupported(f"unmodeled struct payload {struct_name}") from exc
            raise
        if r.remaining():
            raise GvasError("invalid_payload_size", f"{where}: {r.remaining()} bytes after struct 'None'")
        return True, nested
    if name == "ArrayProperty":
        if len(node.children) != 1:
            raise GvasError("invalid_type_tree", f"{where}: ArrayProperty needs exactly one element type child")
        if tag != 0x00:
            raise GvasError("unexpected_property_tag", f"{where}: ArrayProperty tag 0x{tag:02x} != 0x00")
        elem = node.children[0]
        try:
            if r.remaining() < 4:
                raise GvasError("truncated", f"{where}: array count truncated", 0)
            count = r.i32(f"{where}.count")
            if count < 0 or count > MAX_CONTAINER_COUNT:
                raise GvasError("invalid_array_count", f"{where}: array count {count}", r.pos - 4)
            fixed = SCALAR_SIZES.get(elem.name.text) or NATIVE_STRUCT_SIZES.get(
                elem.children[0].name.text if elem.name.text == "StructProperty" and elem.children else "", 0
            )
            if fixed and count * fixed > r.remaining():
                raise GvasError("truncated", f"{where}: {count} x {fixed} bytes exceeds remaining {r.remaining()}", r.pos)
            if not fixed and count > r.remaining():
                raise GvasError("truncated", f"{where}: count {count} exceeds remaining {r.remaining()}", r.pos)
            items = [_decode_element(elem, r, f"{where}[{i}]") for i in range(count)]
        except _Unsupported:
            return False, None
        if r.remaining():
            raise GvasError("invalid_payload_size", f"{where}: {r.remaining()} trailing bytes in ArrayProperty payload")
        return True, items
    if name == "MapProperty":
        if len(node.children) != 2:
            raise GvasError("invalid_type_tree", f"{where}: MapProperty needs key and value type children")
        if tag != 0x00:
            raise GvasError("unexpected_property_tag", f"{where}: MapProperty tag 0x{tag:02x} != 0x00")
        key_node, val_node = node.children
        try:
            removed = r.i32(f"{where}.removed_count")
            count = r.i32(f"{where}.count")
            if removed != 0:
                raise GvasError("non_zero_map_removed_count", f"{where}: map removed count {removed} (expected 0)")
            if count < 0 or count > MAX_CONTAINER_COUNT:
                raise GvasError("invalid_map_count", f"{where}: map count {count}", r.pos - 4)
            if count > r.remaining():
                raise GvasError("truncated", f"{where}: map count {count} exceeds remaining {r.remaining()}", r.pos)
            entries: list[tuple[Any, Any]] = []
            seen: set[Any] = set()
            for i in range(count):
                k = _decode_element(key_node, r, f"{where}[{i}].key")
                v = _decode_element(val_node, r, f"{where}[{i}].value")
                if k in seen:
                    raise GvasError("duplicate_map_key", f"{where}: duplicate map key {k!r}")
                seen.add(k)
                entries.append((k, v))
        except _Unsupported:
            return False, None
        if r.remaining():
            raise GvasError("invalid_payload_size", f"{where}: {r.remaining()} trailing bytes in MapProperty payload")
        return True, entries
    return False, None


def _encode_tagged(node: TypeNode, value: Any, where: str) -> tuple[int, bytes]:
    name = node.name.text
    out = bytearray()
    if name == "BoolProperty":
        if not isinstance(value, bool):
            raise GvasError("invalid_value", f"{where}: BoolProperty expects bool")
        return (0x10 if value else 0x00), b""
    if name in SCALAR_SIZES or name in STRING_TYPES:
        _encode_scalar(name, value, out)
        return 0x00, bytes(out)
    if name == "ByteProperty":
        if not node.children:
            if not isinstance(value, int) or isinstance(value, bool) or not (0 <= value <= 255):
                raise GvasError("invalid_value", f"{where}: ByteProperty expects u8")
            return 0x00, bytes([value])
        if not isinstance(value, FStringVal):
            raise GvasError("invalid_value", f"{where}: ByteProperty enum expects FStringVal")
        return 0x00, value.encode()
    if name == "EnumProperty":
        if not isinstance(value, FStringVal):
            raise GvasError("invalid_value", f"{where}: EnumProperty expects FStringVal")
        return 0x00, value.encode()
    if name == "StructProperty":
        if not node.children:
            raise GvasError("invalid_type_tree", f"{where}: StructProperty lacks struct name")
        struct_name = node.children[0].name.text
        if struct_name in NATIVE_STRUCT_SIZES:
            return 0x08, _encode_native_struct(struct_name, value, where)
        if not isinstance(value, list):
            raise GvasError("invalid_value", f"{where}: struct expects nested Property list")
        for prop in value:
            out += encode_property(prop)
        out += FStringVal.from_text("None").encode()
        return 0x00, bytes(out)
    if name == "ArrayProperty":
        if len(node.children) != 1 or not isinstance(value, list):
            raise GvasError("invalid_value", f"{where}: ArrayProperty tree/value mismatch")
        elem = node.children[0]
        out += struct.pack("<i", len(value))
        for i, item in enumerate(value):
            _encode_element(elem, item, out, f"{where}[{i}]")
        return 0x00, bytes(out)
    if name == "MapProperty":
        if len(node.children) != 2 or not isinstance(value, list):
            raise GvasError("invalid_value", f"{where}: MapProperty tree/value mismatch")
        key_node, val_node = node.children
        out += struct.pack("<ii", 0, len(value))
        for i, (k, v) in enumerate(value):
            _encode_element(key_node, k, out, f"{where}[{i}].key")
            _encode_element(val_node, v, out, f"{where}[{i}].value")
        return 0x00, bytes(out)
    raise GvasError("invalid_value", f"{where}: unsupported type {name}")

# ---------------------------------------------------------------------------
# Property list + whole-document framing
# ---------------------------------------------------------------------------


def parse_property_list(
    r: Reader,
    opts: ParseOptions | None = None,
    warnings: list[str] | None = None,
    where: str = "property_list",
) -> list[Property]:
    opts = opts or ParseOptions()
    warnings = warnings if warnings is not None else []
    props: list[Property] = []
    seen: set[str] = set()
    while True:
        if len(props) >= MAX_PROPERTIES:
            raise GvasError("too_many_properties", f"{where}: > {MAX_PROPERTIES} properties", r.pos)
        name = r.fstring(f"{where}.name")
        if name.text == "None":
            return props
        if name.text in seen:
            raise GvasError("duplicate_property", f"{where}: duplicate property {name.text!r}", r.pos)
        seen.add(name.text)
        tree = parse_type_node(r)
        size_off = r.pos
        size = r.i32(f"{where}.{name.text}.size")
        if size < 0 or size > r.remaining() - 1:
            raise GvasError(
                "invalid_property_size",
                f"{where}.{name.text}: size {size} does not fit remaining {r.remaining()} bytes (tag+payload)",
                size_off,
            )
        tag = r.u8(f"{where}.{name.text}.tag")
        payload = r.read(size, f"{where}.{name.text}.payload")
        prop = Property(name=name, type_tree=tree, size=size, tag=tag, payload=payload)
        try:
            typed, value = _decode_tagged(tree, tag, payload, f"{where}.{name.text}")
        except _Unsupported as exc:
            typed, value = False, None
            prop.raw_reason = str(exc)
        prop.typed, prop.value = typed, value
        if not typed and prop.raw_reason is None:
            prop.raw_reason = f"unmodeled_type:{tree.name.text}"
        props.append(prop)


def encode_property(prop: Property) -> bytes:
    out = bytearray()
    out += prop.name.encode()
    encode_type_node(prop.type_tree, out)
    if prop.typed:
        tag, payload = _encode_tagged(prop.type_tree, prop.value, prop.name.text)
    else:
        tag, payload = prop.tag, prop.payload
    if not (0 <= tag <= 0xFF):
        raise GvasError("invalid_property_tag", f"{prop.name.text}: tag {tag} out of u8 range")
    out += struct.pack("<i", len(payload))
    out.append(tag)
    out += payload
    return bytes(out)


def parse_document(data: bytes, opts: ParseOptions | None = None) -> Document:
    opts = opts or ParseOptions()
    r = Reader(data, "gvas")
    header, warnings = parse_header(r, opts)
    leading = r.u8("post_class_leading_byte")
    props = parse_property_list(r, opts, warnings, "props")
    if r.remaining() < 4:
        raise GvasError("truncated_trailer", f"need 4-byte GUID presence flag, have {r.remaining()}", r.pos)
    flag_off = r.pos
    flag = r.i32("guid_presence_flag")
    if flag not in (TRAILER_FLAG_NO_GUID, TRAILER_FLAG_GUID):
        raise GvasError(
            "invalid_guid_flag",
            f"GUID presence flag {flag} not in {{0,1}} (serializing path rejects >1 at 0x1412fd4a4..0x1412fd4ac via 0x1412eeca0; direct-buffer read path 0x1412fd463 returns dword != 0)",
            flag_off,
        )
    guid = None
    if flag == TRAILER_FLAG_GUID:
        if r.remaining() < 16:
            raise GvasError("truncated_guid", f"flag=1 requires 16-byte GUID, have {r.remaining()}", r.pos)
        guid = r.read(16, "object_guid")
    if r.remaining():
        raise GvasError("trailing_bytes", f"{r.remaining()} bytes after GUID/trailer", r.pos)
    return Document(
        header=header, leading_byte=leading, properties=props,
        guid_flag=flag, guid=guid, warnings=warnings,
    )


def serialize_document(doc: Document) -> bytes:
    if not (0 <= doc.leading_byte <= 0xFF):
        raise GvasError("invalid_leading_byte", f"leading byte {doc.leading_byte} out of u8 range")
    if doc.guid_flag not in (TRAILER_FLAG_NO_GUID, TRAILER_FLAG_GUID):
        raise GvasError("invalid_guid_flag", f"GUID flag {doc.guid_flag} not in {{0,1}}")
    if doc.guid_flag == TRAILER_FLAG_GUID:
        if doc.guid is None or len(doc.guid) != 16:
            raise GvasError("invalid_guid", "flag=1 requires exactly 16 GUID bytes")
    elif doc.guid is not None:
        raise GvasError("invalid_guid", "flag=0 cannot carry GUID bytes")
    out = bytearray(serialize_header(doc.header))
    out.append(doc.leading_byte)
    for prop in doc.properties:
        out += encode_property(prop)
    out += FStringVal.from_text("None").encode()
    out += struct.pack("<i", doc.guid_flag)
    if doc.guid is not None:
        out += doc.guid
    return bytes(out)


def default_header(class_name: str = DEFAULT_CLASS_SAVEGAME, **overrides: Any) -> Header:
    hdr = Header(class_name=FStringVal.from_text(class_name))
    for key, val in overrides.items():
        if not hasattr(hdr, key):
            raise GvasError("invalid_header_field", f"unknown header field {key}")
        setattr(hdr, key, val)
    return hdr


def default_document(class_name: str = DEFAULT_CLASS_SAVEGAME, **overrides: Any) -> Document:
    lead = overrides.pop("leading_byte", 0)
    doc = Document(header=default_header(class_name, **overrides), leading_byte=lead)
    return doc


def trailer_bytes(doc: Document) -> bytes:
    out = struct.pack("<i", doc.guid_flag)
    if doc.guid is not None:
        out += doc.guid
    return out


def value_to_json(value: Any) -> Any:
    if isinstance(value, FStringVal):
        return {"text": value.text, "utf16": value.utf16, "raw_hex": value.raw.hex()}
    if isinstance(value, (bytes, bytearray)):
        return {"raw_hex": bytes(value).hex()}
    if isinstance(value, list):
        if value and all(isinstance(x, Property) for x in value):
            return [prop_to_json(x) for x in value]
        if value and all(isinstance(x, tuple) and len(x) == 2 for x in value):
            return [{"key": value_to_json(k), "value": value_to_json(v)} for k, v in value]
        return [value_to_json(x) for x in value]
    if isinstance(value, tuple):
        return [value_to_json(x) for x in value]
    return value


def prop_to_json(prop: Property) -> dict[str, Any]:
    return {
        "name": prop.name.text,
        "type": prop.type_tree.name.text,
        "type_sig": sig_to_json(prop.type_tree.sig()),
        "size": prop.size,
        "tag": prop.tag,
        "typed": prop.typed,
        "raw_reason": prop.raw_reason,
        "value": value_to_json(prop.value) if prop.typed else {"payload_hex": prop.payload.hex()},
    }


def sig_to_json(sig: tuple) -> str:
    name, children = sig
    if not children:
        return name
    return f"{name}(" + ",".join(sig_to_json(c) for c in children) + ")"


def document_summary(doc: Document) -> dict[str, Any]:
    h = doc.header
    return {
        "file_version": h.file_version,
        "ue4_version": h.ue4_version,
        "ue5_version": h.ue5_version,
        "engine_major": h.engine_major,
        "engine_minor": h.engine_minor,
        "engine_patch": h.engine_patch,
        "engine_changelist": h.engine_changelist,
        "engine_branch_text": h.engine_branch.text,
        "custom_version_format": h.custom_version_format,
        "custom_version_count": len(h.custom_versions),
        "class_name_text": h.class_name.text,
        "post_class_leading_byte": doc.leading_byte,
        "property_count": len(doc.properties),
        "property_names": [p.name.text for p in doc.properties],
        "raw_property_count": sum(1 for p in doc.properties if not p.typed),
        "trailer_flag": doc.guid_flag,
        "trailer_hex": trailer_bytes(doc).hex(),
        "guid_hex": doc.guid.hex() if doc.guid is not None else None,
        "warnings": list(doc.warnings),
    }


def document_to_json(doc: Document) -> dict[str, Any]:
    return {
        "summary": document_summary(doc),
        "header": {
            "magic_hex": doc.header.magic.hex(),
            "file_version": doc.header.file_version,
            "ue4_version": doc.header.ue4_version,
            "ue5_version": doc.header.ue5_version,
            "engine": [
                doc.header.engine_major, doc.header.engine_minor,
                doc.header.engine_patch, doc.header.engine_changelist,
            ],
            "engine_branch": doc.header.engine_branch.text,
            "custom_version_format": doc.header.custom_version_format,
            "custom_versions": [{"guid": g, "version": v} for g, v in doc.header.custom_versions],
            "class_name": doc.header.class_name.text,
        },
        "leading_byte": doc.leading_byte,
        "properties": [prop_to_json(p) for p in doc.properties],
        "trailer": {
            "guid_flag": doc.guid_flag,
            "guid_hex": doc.guid.hex() if doc.guid is not None else None,
            "raw_hex": trailer_bytes(doc).hex(),
        },
        "warnings": list(doc.warnings),
    }

# ---------------------------------------------------------------------------
# Pinned exe anchors (verified against the original shipping PE32+ image)
# ---------------------------------------------------------------------------

PINNED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
PINNED_DEFAULT_SAVEGAME_SHA256 = "f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2"
PINNED_DEFAULT_SETTINGS_SHA256 = "026bf8f71a170a94a8fb48dc2d9371b2cf7e6c1a560210c8255a725c36ac6e52"

CODE_ANCHORS: list[tuple[str, int, str]] = [
    ("loader", 0x142890130, "48897c242055488dac24f0feffff4881"),
    ("loader_magic_cmp", 0x142890283, "817c245047564153"),
    ("loader_filever_cmp", 0x1428902f1, "837c2454037c1048"),
    ("header_serializer", 0x1428a2480, "48895c240848896c2410488974241857"),
    ("header_call_pkgver", 0x1428a2534, "e887f09ffe"),
    ("header_call_engver", 0x1428a2540, "e84bf19ffe"),
    ("header_call_customver", 0x1428a2594, "e8578ca5fe"),
    ("header_call_classfstr", 0x1428a25b4, "e9e7d78bfe"),
    ("writer", 0x14289ad60, "48895c241048897c241855"),
    ("writer_call_archive_flag", 0x14289adec, "e8df3fa5fe"),
    ("writer_call_header", 0x14289aea1, "e8da750000"),
    ("writer_call_proxyctor", 0x14289aeb1, "e80a06b2fe"),
    ("writer_call_objserialize", 0x14289aec0, "ff90c8000000"),
    ("uobject_serialize", 0x14145f1a0, "40534881ecc0010000488b0550fc3807"),
    ("uobject_serialize_record", 0x14145f210, "488954241053574883ec28488bf9488d"),
    ("uobject_call_f400", 0x14145f341, "e8ba000000"),
    ("uobject_call_f472c0", 0x14145f34e, "e86d7ffeff"),
    ("uobject_call_taggedprops", 0x14145f4cc, "ff90d0020000"),
    ("postserialize_guid", 0x1414472c0, "48895c24204889542410555657488bec"),
    ("guid_saving_test", 0x1414472e7, "a8040f85"),
    ("guid_saving_branch", 0x141447498, "4c8bc6488d55e0488d0d1a"),
    ("guid_setne", 0x1414474bf, "410f95c0"),
    ("guid_call_fd440", 0x1414474c6, "e8755febff"),
    ("guid_call_fguid", 0x1414474ff, "e8fca1e5ff"),
    ("guid_flag_writer", 0x1412fd440, "48895c2408574883ec20488b5908410f"),
    ("guid_flag_saving", 0x1412fd477, "f6432801c7442440000000007504897c2440488b03488d54244041b80400"),
    ("guid_flag_vtablecall", 0x1412fd489, "488b03488d54244041b804000000488bcbff"),
    ("guid_flag_range_check", 0x1412fd4a0, "8b44244083f801760c488bcb"),
    ("guid_flag_call_error", 0x1412fd4ac, "e8ef17ffff"),
    ("guid_flag_vtable178", 0x1412fd49a, "ff9078010000"),
    ("fguid_serializer", 0x1412a1700, "48895c241048894c2408574883ec2048"),
    ("fguid_write_call", 0x1412a175d, "ff9078010000"),
    ("fstring_serializer", 0x14115fda0, "48895c24185556574154415541564157"),
    ("fname_fstring", 0x1412ec880, "48895c2410574883ec30f6412801488b"),
    ("raw_write_4", 0x141212150, "48895c240848896c2410488974241857"),
]

CALL_ANCHORS: list[tuple[str, int, int]] = [
    ("header_call_pkgver", 0x1428a2534, 0x1412a15c0),
    ("header_call_engver", 0x1428a2540, 0x1412a1690),
    ("header_call_customver", 0x1428a2594, 0x1412fb1f0),
    ("header_call_classfstr", 0x1428a25b4, 0x14115fda0),
    ("writer_call_header", 0x14289aea1, 0x1428a2480),
    ("writer_call_proxyctor", 0x14289aeb1, 0x1413bb4c0),
    ("uobject_call_f400", 0x14145f341, 0x14145f400),
    ("uobject_call_f472c0", 0x14145f34e, 0x1414472c0),
    ("guid_call_fd440", 0x1414474c6, 0x1412fd440),
    ("guid_call_fguid", 0x1414474ff, 0x1412a1700),
    ("guid_flag_call_error", 0x1412fd4ac, 0x1412eeca0),
]

QWORD_ANCHORS: list[tuple[str, int, int]] = [
    ("writer_vt_0x178", 0x1469449f0 + 0x178, 0x141212150),
    ("writer_vt_0x208", 0x1469449f0 + 0x208, 0x141148e30),
    ("proxy_vt_0x40", 0x1469817e0 + 0x40, 0x1412ab8a0),
    ("proxy_vt_0x168", 0x1469817e0 + 0x168, 0x1412ec880),
]


class PEImage:
    """Minimal PE32+ reader for VA -> raw offset mapping and anchor checks."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        if self.data[:2] != b"MZ":
            raise GvasError("invalid_pe", "missing MZ header")
        pe_off = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe_off : pe_off + 4] != b"PE\x00\x00":
            raise GvasError("invalid_pe", "missing PE signature")
        coff = pe_off + 4
        machine, nsec, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", self.data, coff)
        if machine != 0x8664:
            raise GvasError("invalid_pe", f"machine 0x{machine:x} != AMD64")
        opt = coff + 20
        magic = struct.unpack_from("<H", self.data, opt)[0]
        if magic != 0x20B:
            raise GvasError("invalid_pe", f"optional header magic 0x{magic:x} != PE32+")
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.data, opt + 56)[0]
        self.sections: list[dict[str, Any]] = []
        sec_off = opt + opt_size
        for i in range(nsec):
            raw = self.data[sec_off + i * 40 : sec_off + (i + 1) * 40]
            name = raw[:8].rstrip(b"\x00").decode("ascii", "replace")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", raw, 8)
            self.sections.append({
                "name": name, "va": self.image_base + vaddr, "vsize": vsize,
                "raw_ptr": rptr, "raw_size": rsize,
            })

    def va_to_offset(self, va: int) -> int:
        for sec in self.sections:
            span = max(sec["vsize"], sec["raw_size"])
            if sec["va"] <= va < sec["va"] + span:
                delta = va - sec["va"]
                if delta >= sec["raw_size"]:
                    raise GvasError("va_unmapped", f"VA 0x{va:x} beyond raw data of {sec['name']}")
                return sec["raw_ptr"] + delta
        raise GvasError("va_unmapped", f"VA 0x{va:x} not in any section")

    def read_va(self, va: int, n: int) -> bytes:
        off = self.va_to_offset(va)
        return self.data[off : off + n]


def verify_exe_anchors(exe_path: str | Path) -> dict[str, Any]:
    digest = hashlib.sha256(Path(exe_path).read_bytes()).hexdigest()
    pe = PEImage(exe_path)
    failures: list[dict[str, Any]] = []
    code_ok = 0
    for name, va, expected_hex in CODE_ANCHORS:
        got = pe.read_va(va, len(bytes.fromhex(expected_hex))).hex()
        if got == expected_hex:
            code_ok += 1
        else:
            failures.append({"kind": "code", "name": name, "va": f"0x{va:x}", "expected": expected_hex, "got": got})
    call_ok = 0
    for name, va, expected_target in CALL_ANCHORS:
        raw = pe.read_va(va, 5)
        op = raw[0]
        if op not in (0xE8, 0xE9):
            failures.append({"kind": "call", "name": name, "va": f"0x{va:x}", "reason": f"opcode 0x{op:02x}"})
            continue
        rel = struct.unpack_from("<i", raw, 1)[0]
        target = va + 5 + rel
        if target == expected_target:
            call_ok += 1
        else:
            failures.append({
                "kind": "call", "name": name, "va": f"0x{va:x}",
                "expected": f"0x{expected_target:x}", "got": f"0x{target:x}",
            })
    qword_ok = 0
    for name, va, expected in QWORD_ANCHORS:
        got = struct.unpack("<Q", pe.read_va(va, 8))[0]
        if got == expected:
            qword_ok += 1
        else:
            failures.append({
                "kind": "qword", "name": name, "va": f"0x{va:x}",
                "expected": f"0x{expected:x}", "got": f"0x{got:x}",
            })
    return {
        "exe_sha256": digest,
        "exe_sha256_matches_pinned": digest == PINNED_EXE_SHA256,
        "image_base": f"0x{pe.image_base:x}",
        "sections": [{"name": s["name"], "va": f"0x{s['va']:x}", "vsize": s["vsize"]} for s in pe.sections],
        "code_anchors": {"checked": len(CODE_ANCHORS), "passed": code_ok},
        "call_anchors": {"checked": len(CALL_ANCHORS), "passed": call_ok},
        "qword_anchors": {"checked": len(QWORD_ANCHORS), "passed": qword_ok},
        "failures": failures,
        "status": "pass" if not failures else "fail",
    }

# ---------------------------------------------------------------------------
# Independent synthetic vector builders
# ---------------------------------------------------------------------------

SIG_BOOL = ("BoolProperty", ())
SIG_INT = ("IntProperty", ())
SIG_UINT32 = ("UInt32Property", ())
SIG_INT64 = ("Int64Property", ())
SIG_UINT64 = ("UInt64Property", ())
SIG_FLOAT = ("FloatProperty", ())
SIG_DOUBLE = ("DoubleProperty", ())
SIG_STR = ("StrProperty", ())
SIG_NAME = ("NameProperty", ())
SIG_BYTE = ("ByteProperty", ())


def sig_enum(enum_name: str) -> tuple:
    return ("EnumProperty", ((enum_name, (("/Script/Bacchus", ()),)), ("ByteProperty", ())))


def sig_struct(struct_name: str, package: str = "/Script/CoreUObject") -> tuple:
    return ("StructProperty", ((struct_name, ((package, ()),)),))


SIG_ENUM = sig_enum("E_TestType")
SIG_DATETIME = sig_struct("DateTime")
SIG_INTPOINT = sig_struct("IntPoint")
SIG_VECTOR = sig_struct("Vector")
SIG_GUID = sig_struct("Guid")
SIG_MYSTRUCT = sig_struct("MyStruct", "/Script/Bacchus")
SIG_ARRAY_INT = ("ArrayProperty", (SIG_INT,))
SIG_ARRAY_STR = ("ArrayProperty", (SIG_STR,))
SIG_ARRAY_STRUCT = ("ArrayProperty", (SIG_MYSTRUCT,))
SIG_MAP_INT_INT = ("MapProperty", (SIG_INT, SIG_INT))
SIG_MAP_NAME_INT = ("MapProperty", (SIG_NAME, SIG_INT))


def mk_prop(name: str, sig: tuple, value: Any) -> Property:
    node = TypeNode.from_sig(sig)
    tag, payload = _encode_tagged(node, value, name)
    return Property(FStringVal.from_text(name), node, len(payload), tag, payload, typed=True, value=value)


def raw_prop(name: str, sig: tuple, tag: int, payload: bytes) -> Property:
    node = TypeNode.from_sig(sig)
    return Property(FStringVal.from_text(name), node, len(payload), tag, payload, typed=False)


def _doc_bytes(doc: Document) -> bytes:
    return serialize_document(doc)


def _with_props(props: list[Property], **overrides: Any) -> Document:
    doc = default_document(**overrides)
    doc.properties = props
    return doc


def _type_tree_bytes(sig: tuple) -> bytes:
    out = bytearray()
    encode_type_node(TypeNode.from_sig(sig), out)
    return bytes(out)


def build_vectors() -> list[dict[str, Any]]:
    """Build deterministic helper vectors with expected parse outcomes."""
    vectors: list[dict[str, Any]] = []

    def add_ok(name: str, data: bytes, description: str, fields: dict[str, Any] | None = None,
               strict_error: str | None = None) -> None:
        # Validate builder output by parsing and byte round-tripping now.
        doc = parse_document(data, ParseOptions())
        rebuilt = serialize_document(doc)
        if rebuilt != data:
            raise AssertionError(f"builder bug: vector {name} does not round-trip byte-exactly")
        summary = document_summary(doc)
        expected_fields = {k: summary[k] for k in (
            "file_version", "ue4_version", "ue5_version", "engine_major", "engine_minor",
            "engine_patch", "engine_changelist", "engine_branch_text", "custom_version_format",
            "custom_version_count", "class_name_text", "post_class_leading_byte",
            "property_count", "property_names", "trailer_flag", "trailer_hex", "guid_hex", "warnings",
        )}
        if fields:
            expected_fields.update(fields)
        expect: dict[str, Any] = {"parse": "ok", "roundtrip": True, "fields": expected_fields}
        if strict_error:
            try:
                parse_document(data, ParseOptions(strict=True))
                raise AssertionError(f"builder bug: vector {name} unexpectedly parses under strict policy")
            except GvasError as exc:
                if exc.code != strict_error:
                    raise AssertionError(f"builder bug: vector {name} strict error {exc.code} != {strict_error}")
            expect["strict_error"] = strict_error
        vectors.append({
            "name": name, "bytes": data, "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data), "description": description, "expect": expect,
        })

    def add_err(name: str, data: bytes, error_code: str, description: str) -> None:
        try:
            parse_document(data, ParseOptions())
        except GvasError as exc:
            if exc.code != error_code:
                raise AssertionError(f"builder bug: vector {name} error {exc.code} != {error_code}: {exc}")
        else:
            raise AssertionError(f"builder bug: error vector {name} parsed successfully")
        vectors.append({
            "name": name, "bytes": data, "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data), "description": description,
            "expect": {"parse": "error", "error": error_code},
        })

    # 1-2: full pinned default containers.
    default_sg = _doc_bytes(default_document())
    if hashlib.sha256(default_sg).hexdigest() != PINNED_DEFAULT_SAVEGAME_SHA256:
        raise AssertionError(
            f"default BCS_SaveGame container hash {hashlib.sha256(default_sg).hexdigest()} "
            f"!= pinned {PINNED_DEFAULT_SAVEGAME_SHA256}"
        )
    add_ok("default_BCS_SaveGame_83.sav", default_sg,
           "83 custom versions, BCS_SaveGame, leading 0x00, empty props, GUID flag 0; matches pinned 1763-byte hash")
    default_st = _doc_bytes(default_document(DEFAULT_CLASS_SETTINGS, leading_byte=0))
    if hashlib.sha256(default_st).hexdigest() != PINNED_DEFAULT_SETTINGS_SHA256:
        raise AssertionError(
            f"default BCS_GameUserSettings container hash {hashlib.sha256(default_st).hexdigest()} "
            f"!= pinned {PINNED_DEFAULT_SETTINGS_SHA256}"
        )
    add_ok("default_BCS_GameUserSettings_83.sav", default_st,
           "BCS_GameUserSettings with the same 83-entry header; matches pinned 1771-byte hash")

    # 3: all typed scalar/native/tagged/unknown properties.
    scalars_props = [
        mk_prop("Score", SIG_INT, -123456),
        mk_prop("HighScore", SIG_UINT32, 4000000000),
        mk_prop("BigSigned", SIG_INT64, -9007199254740993),
        mk_prop("BigUnsigned", SIG_UINT64, 12345678901234567890),
        mk_prop("Speed", SIG_FLOAT, 1.5),
        mk_prop("Ratio", SIG_DOUBLE, 2.25),
        mk_prop("bFlagOn", SIG_BOOL, True),
        mk_prop("bFlagOff", SIG_BOOL, False),
        mk_prop("PlayerName", SIG_STR, FStringVal.from_text("hello GVAS")),
        mk_prop("MapName", SIG_NAME, FStringVal.from_text("Player_01")),
        mk_prop("Mode", SIG_ENUM, FStringVal.from_text("E_TestType::Alpha")),
        mk_prop("SavedAt", SIG_DATETIME, 638000000000000000),
        mk_prop("Cursor", SIG_INTPOINT, (-7, 42)),
        mk_prop("Location", SIG_VECTOR, bytes.fromhex("0000803f00000040c000803f")),
        mk_prop("Nested", SIG_MYSTRUCT, [
            mk_prop("Value", SIG_INT, 77),
            mk_prop("Label", SIG_STR, FStringVal.from_text("nested")),
        ]),
        raw_prop("Blob", ("CustomBlobProperty", ()), 0x00, bytes.fromhex("cafebabe0102")),
    ]
    add_ok("props_all_scalars.sav", _doc_bytes(_with_props(scalars_props)),
           "Int/UInt32/Int64/UInt64/Float/Double/Bool/Str/Name/Enum/DateTime/IntPoint/Vector/tagged Struct/unknown raw")

    # 4: arrays and maps.
    coll_props = [
        mk_prop("Ints", SIG_ARRAY_INT, [1, -2, 3]),
        mk_prop("Names", SIG_ARRAY_STR, [FStringVal.from_text("alpha"), FStringVal(b""), FStringVal.from_text("gamma")]),
        mk_prop("Entries", SIG_ARRAY_STRUCT, [
            [mk_prop("Id", SIG_INT, 1), mk_prop("Tag", SIG_STR, FStringVal.from_text("one"))],
            [mk_prop("Id", SIG_INT, 2), mk_prop("Tag", SIG_STR, FStringVal.from_text("two"))],
        ]),
        mk_prop("Counters", SIG_MAP_INT_INT, [(1, 10), (2, 20)]),
        mk_prop("NamedCounts", SIG_MAP_NAME_INT, [(FStringVal.from_text("Name_01"), 5), (FStringVal.from_text("Name_02"), 9)]),
    ]
    add_ok("props_collections.sav", _doc_bytes(_with_props(coll_props)),
           "Array[Int], Array[Str], Array[Struct], Map[Int,Int], Map[Name,Int]")

    # 5: UTF-16 and empty strings.
    uni_props = [
        mk_prop("Greeting", SIG_STR, FStringVal.from_utf16("Grüße 世界")),
        mk_prop("Empty", SIG_STR, FStringVal(b"")),
        mk_prop("ZeroLenName", SIG_NAME, FStringVal.from_text("")),
    ]
    add_ok("props_unicode_strings.sav", _doc_bytes(_with_props(uni_props)),
           "negative-length UTF-16 FString payload plus zero-length Str/Name strings")

    # 6: unmodeled native-like struct payload falls back to raw bytes.
    add_ok("props_unknown_struct_raw.sav",
           _doc_bytes(_with_props([raw_prop("Opaque", sig_struct("CustomOpaque", "/Script/Bacchus"), 0x00, bytes.fromhex("010203040506"))])),
           "StructProperty with unmodeled struct name: nested tagged parse fails at offset 0 -> payload preserved raw")

    # 7: leading byte 0x01, flag 0.
    add_ok("leading_byte_1_flag_0.sav", _doc_bytes(_with_props([], leading_byte=1)),
           "post-class leading byte 0x01 (owner vector equivalent), empty property list, GUID flag 0")

    # 8: non-zero GUID flag + 16-byte GUID, leading 0xff.
    guid = bytes.fromhex("00112233445566778899aabbccddeeff")
    gdoc = _with_props([], leading_byte=0xFF)
    gdoc.guid_flag = 1
    gdoc.guid = guid
    add_ok("leading_ff_trailer_flag_1_guid.sav", _doc_bytes(gdoc),
           "leading byte 0xff, GUID flag 1 followed by 16-byte object GUID (trailer 20 bytes)")

    # 9-12: version tolerance / strict divergence.
    add_ok("fileversion_4_83.sav", _doc_bytes(default_document(file_version=4)),
           "FileVersion 4: original loader uses the same v3 path; strict policy rejects",
           strict_error="unsupported_file_version")
    add_ok("fileversion_65_83.sav", _doc_bytes(default_document(file_version=65)),
           "FileVersion 65: no upper bound in loader 0x1428902f1 (only <3 rejected); strict rejects",
           strict_error="unsupported_file_version")
    add_ok("custom_format_4.sav", _doc_bytes(default_document(custom_version_format=4)),
           "CustomVersionFormat 4: preserved with warning in tolerant mode (table layout presumed v3); strict rejects",
           strict_error="unsupported_custom_version_format")
    add_ok("unknown_class.sav", _doc_bytes(default_document("/Script/Bacchus.BCS_NoSuchClass")),
           "unrecognized class FString is opaque to the container parser (class resolution is outside core framing)")

    # Error vectors (16).
    default_bytes = default_sg
    add_err("bad_magic.sav", b"XGVS" + default_bytes[4:], "bad_magic", "magic XGVS instead of GVAS")
    add_err("fileversion_2_legacy.sav", b"GVAS" + struct.pack("<i", 2) + b"\x00" * 36,
            "legacy_file_version", "FileVersion 2 takes legacy branch (<3) not modeled by v3 layout")
    add_err("truncated_header_1600.sav", default_bytes[:1600], "truncated",
            "header truncated inside the 1660-byte custom version table")
    add_err("invalid_guid_flag.sav", default_bytes[:-4] + struct.pack("<i", 2),
            "invalid_guid_flag", "GUID presence flag 2 rejected on the serializing path at 0x1412fd4a4..0x1412fd4ac (0x1412eeca0)")
    add_err("truncated_guid.sav", default_bytes[:-4] + struct.pack("<i", 1) + b"\xaa" * 8,
            "truncated_guid", "GUID flag 1 with only 8 of the required 16 GUID bytes")
    add_err("trailing_byte.sav", default_bytes + b"\x00", "trailing_bytes",
            "one byte after the 4-byte GUID flag")
    add_err("truncated_trailer.sav", default_bytes[:-2], "truncated_trailer",
            "only 2 of the 4 GUID flag bytes after None")
    add_err("duplicate_property.sav",
            _doc_bytes(_with_props([mk_prop("Score", SIG_INT, 1), mk_prop("Score", SIG_INT, 2)])),
            "duplicate_property", "two properties named Score")
    add_err("bad_tag_int.sav",
            _doc_bytes(_with_props([Property(FStringVal.from_text("BadTag"), TypeNode.from_sig(SIG_INT), 4, 0x05, struct.pack("<i", -5))])),
            "unexpected_property_tag", "IntProperty with tag byte 0x05 instead of 0x00")
    add_err("bool_payload_nonempty.sav",
            _doc_bytes(_with_props([raw_prop("BadBool", SIG_BOOL, 0x10, b"\x01")])),
            "invalid_bool_payload", "BoolProperty declares size 1 (must be 0; value lives in tag bit 0x10)")
    add_err("enum_missing_prefix.sav",
            _doc_bytes(_with_props([raw_prop("Mode", SIG_ENUM, 0, FStringVal.from_text("Alpha").encode())])),
            "invalid_enum_value", "EnumProperty payload 'Alpha' lacks 'E_TestType::' prefix")
    add_err("array_negative_count.sav",
            _doc_bytes(_with_props([raw_prop("BadArr", SIG_ARRAY_INT, 0, struct.pack("<i", -1))])),
            "invalid_array_count", "ArrayProperty count -1")
    add_err("array_truncated_int.sav",
            _doc_bytes(_with_props([raw_prop("ShortArr", SIG_ARRAY_INT, 0, struct.pack("<ii", 2, 1))])),
            "truncated", "Array[Int] count 2 with only one 4-byte element present")
    add_err("map_removed_nonzero.sav",
            _doc_bytes(_with_props([raw_prop("BadMap", SIG_MAP_INT_INT, 0, struct.pack("<ii", 1, 0))])),
            "non_zero_map_removed_count", "MapProperty removed-key count 1 (only 0 recovered)")
    add_err("map_duplicate_key.sav",
            _doc_bytes(_with_props([raw_prop("DupMap", SIG_MAP_INT_INT, 0, struct.pack("<iiiiii", 0, 2, 1, 10, 1, 20))])),
            "duplicate_map_key", "Map[Int,Int] with key 1 appearing twice")
    add_err("non_finite_float.sav",
            _doc_bytes(_with_props([raw_prop("BadFloat", SIG_FLOAT, 0, struct.pack("<f", float("inf")))])),
            "non_finite_float", "FloatProperty payload +Infinity")

    # Property size overflow and payload truncation built from explicit fragments.
    header_bytes = serialize_header(default_header())
    add_err("property_size_overflow.sav",
            header_bytes + b"\x00" + FStringVal.from_text("Score").encode() + _type_tree_bytes(SIG_INT)
            + struct.pack("<i", 99999) + b"\x00" + struct.pack("<i", 1) + FStringVal.from_text("None").encode() + b"\x00" * 4,
            "invalid_property_size", "property declares size 99999 with only 4 payload bytes left in stream")
    add_err("truncated_property_payload.sav",
            header_bytes + b"\x00" + FStringVal.from_text("Text").encode() + _type_tree_bytes(SIG_STR)
            + struct.pack("<i", 12) + b"\x00" + struct.pack("<i", 100) + b"ABCDEFGH",
            "truncated", "StrProperty payload declares FString length 100 but has only 8 bytes after the length")

    return vectors

# ---------------------------------------------------------------------------
# Self-check / vector persistence / CLI helpers
# ---------------------------------------------------------------------------


def selfcheck(exe_path: str | None = None) -> dict[str, Any]:
    vectors = build_vectors()
    failures: list[dict[str, Any]] = []
    ok_count = err_count = strict_count = roundtrip_count = 0
    for vec in vectors:
        name = vec["name"]
        exp = vec["expect"]
        try:
            doc = parse_document(vec["bytes"], ParseOptions())
        except GvasError as exc:
            if exp["parse"] == "error" and exc.code == exp["error"]:
                err_count += 1
            else:
                failures.append({"name": name, "expected": exp, "error": f"{exc.code}: {exc.message}"})
            continue
        if exp["parse"] != "ok":
            failures.append({"name": name, "expected": exp, "error": "parsed but expected error"})
            continue
        ok_count += 1
        rebuilt = serialize_document(doc)
        if rebuilt == vec["bytes"]:
            roundtrip_count += 1
        else:
            failures.append({"name": name, "error": "byte round-trip mismatch"})
        summary = document_summary(doc)
        for k, v in exp.get("fields", {}).items():
            if k in summary and summary[k] != v:
                failures.append({"name": name, "field": k, "expected": v, "got": summary[k]})
        if "strict_error" in exp:
            try:
                parse_document(vec["bytes"], ParseOptions(strict=True))
                failures.append({"name": name, "error": "strict parse unexpectedly succeeded"})
            except GvasError as exc:
                if exc.code == exp["strict_error"]:
                    strict_count += 1
                else:
                    failures.append({"name": name, "strict_expected": exp["strict_error"], "got": exc.code})
    result: dict[str, Any] = {
        "schema": "p45_agent11_gvas_selfcheck_v1",
        "status": "pass" if not failures else "fail",
        "vectors_total": len(vectors),
        "ok_vectors": ok_count,
        "error_vectors": err_count,
        "byte_roundtrip_ok": roundtrip_count,
        "strict_divergence_ok": strict_count,
        "pinned_default_hashes": {
            "BCS_SaveGame": PINNED_DEFAULT_SAVEGAME_SHA256,
            "BCS_GameUserSettings": PINNED_DEFAULT_SETTINGS_SHA256,
        },
        "failures": failures,
    }
    if exe_path:
        result["anchors"] = verify_exe_anchors(exe_path)
        if result["anchors"]["status"] != "pass":
            result["status"] = "fail"
    return result


def vector_manifest(vectors: list[dict[str, Any]]) -> dict[str, Any]:
    files = []
    for vec in vectors:
        files.append({
            "name": vec["name"],
            "kind": "gvas",
            "bytes": vec["size"],
            "sha256": vec["sha256"],
            "provenance": "synthetic-independent-p45-agent11",
            "description": vec["description"],
            "expect": vec["expect"],
        })
    return {
        "schema": "p45_agent11_gvas_vectors_v1",
        "generator": "tools/rev/p45_agent11_gvas_probe.py",
        "task": "p45",
        "agent": 11,
        "role": "helper",
        "pinned": {
            "BCS_SaveGame_default_sha256": PINNED_DEFAULT_SAVEGAME_SHA256,
            "BCS_GameUserSettings_default_sha256": PINNED_DEFAULT_SETTINGS_SHA256,
            "exe_sha256": PINNED_EXE_SHA256,
        },
        "note": "Independent synthetic GVAS core vectors; no original game binary or capture bytes are committed. "
                "Generated deterministically by the helper probe; byte content is exact.",
        "files": files,
    }


def write_vectors(vectors_dir: str | Path) -> dict[str, Any]:
    target = Path(vectors_dir)
    target.mkdir(parents=True, exist_ok=True)
    vectors = build_vectors()
    (target / ".gitattributes").write_text("* -text -eol\n", encoding="ascii", newline="\n")
    for vec in vectors:
        (target / vec["name"]).write_bytes(vec["bytes"])
    manifest = vector_manifest(vectors)
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    return manifest


def check_vectors(vectors_dir: str | Path) -> dict[str, Any]:
    target = Path(vectors_dir)
    manifest_path = target / "manifest.json"
    if not manifest_path.exists():
        return {"status": "fail", "error": f"manifest not found: {manifest_path}"}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    failures: list[dict[str, Any]] = []
    ok = err = rt = 0
    for entry in manifest.get("files", []):
        path = target / entry["name"]
        if not path.exists():
            failures.append({"name": entry["name"], "error": "missing file"})
            continue
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != entry["sha256"] or len(data) != entry["bytes"]:
            failures.append({"name": entry["name"], "error": "sha256/size mismatch", "got": digest, "bytes": len(data)})
            continue
        exp = entry["expect"]
        try:
            doc = parse_document(data, ParseOptions())
        except GvasError as exc:
            if exp["parse"] == "error" and exc.code == exp["error"]:
                err += 1
            else:
                failures.append({"name": entry["name"], "expected": exp, "got": exc.code})
            continue
        if exp["parse"] != "ok":
            failures.append({"name": entry["name"], "error": "parsed but expected error"})
            continue
        ok += 1
        if serialize_document(doc) == data:
            rt += 1
        else:
            failures.append({"name": entry["name"], "error": "round-trip mismatch"})
        summary = document_summary(doc)
        for k, v in exp.get("fields", {}).items():
            if k in summary and summary[k] != v:
                failures.append({"name": entry["name"], "field": k, "expected": v, "got": summary[k]})
        if "strict_error" in exp:
            try:
                parse_document(data, ParseOptions(strict=True))
                failures.append({"name": entry["name"], "error": "strict unexpectedly accepted"})
            except GvasError as exc:
                if exc.code != exp["strict_error"]:
                    failures.append({"name": entry["name"], "strict_expected": exp["strict_error"], "got": exc.code})
    return {
        "schema": "p45_agent11_gvas_vector_check_v1",
        "status": "pass" if not failures else "fail",
        "files": len(manifest.get("files", [])),
        "ok_vectors": ok,
        "error_vectors": err,
        "byte_roundtrip_ok": rt,
        "failures": failures,
    }


def _run(cmd: list[str], cwd: str | Path | None = None, timeout: int = 240) -> dict[str, Any]:
    try:
        proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, timeout=timeout)
        return {
            "command": [str(c) for c in cmd],
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "stdout_tail": proc.stdout[-4000:],
            "stderr_tail": proc.stderr[-2000:],
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "command": [str(c) for c in cmd],
            "returncode": None,
            "timeout": True,
            "stdout": exc.stdout if isinstance(exc.stdout, str) else "",
            "stderr": exc.stderr if isinstance(exc.stderr, str) else "",
            "stdout_tail": (exc.stdout or "")[-2000:] if isinstance(exc.stdout, str) else "",
            "stderr_tail": (exc.stderr or "")[-2000:] if isinstance(exc.stderr, str) else "",
        }

def _extract_ref(repo: str | Path, ref: str, paths: list[str], dest: str | Path) -> int:
    dest_path = Path(dest)
    dest_path.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["git", "-C", str(repo), "archive", "--format=zip", ref, "--", *paths],
        capture_output=True, timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"git archive {ref} failed: {proc.stderr.decode('utf-8', 'replace')[-500:]}"
        )
    with zipfile.ZipFile(io.BytesIO(proc.stdout)) as zf:
        names = zf.namelist()
        zf.extractall(dest_path)
    return len(names)


def _git_rev(repo: str | Path, ref: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), "rev-parse", ref], capture_output=True, text=True, timeout=30)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _our_outcome(data: bytes) -> dict[str, Any]:
    out: dict[str, Any] = {"lenient": _our_single(data, False), "strict": _our_single(data, True)}
    return out


def _our_single(data: bytes, strict: bool) -> dict[str, Any]:
    try:
        doc = parse_document(data, ParseOptions(strict=strict))
        rebuilt = serialize_document(doc)
        summary = document_summary(doc)
        return {
            "ok": True,
            "roundtrip": rebuilt == data,
            "warnings": summary["warnings"],
            "leading_byte": summary["post_class_leading_byte"],
            "trailer_hex": summary["trailer_hex"],
            "property_count": summary["property_count"],
        }
    except GvasError as exc:
        return {"ok": False, "error": exc.code, "message": exc.message[:240]}


def _extract_json_object(text: str) -> Any:
    text = text.strip()
    try:
        return json.loads(text)
    except Exception:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise


def _crosscheck_owner(repo: Path, temp: Path, ref: str) -> dict[str, Any]:
    result: dict[str, Any] = {"ref": ref, "commit": _git_rev(repo, ref)}
    try:
        _extract_ref(repo, ref, ["tools/rev/p45_save_probe.py", "tests/rev/p45_vectors"], temp / "owner")
    except Exception as exc:
        result["status"] = "error"
        result["error"] = str(exc)
        return result
    tool = temp / "owner" / "tools" / "rev" / "p45_save_probe.py"
    vectors = temp / "owner" / "tests" / "rev" / "p45_vectors"
    run = _run([sys.executable, str(tool), "check", "--vectors", str(vectors), "--json"], cwd=temp / "owner", timeout=180)
    result["probe_check"] = {
        "returncode": run["returncode"],
        "stdout_tail": run["stdout_tail"][-1500:],
        "stderr_tail": run["stderr_tail"][-500:],
    }
    try:
        probe_json = _extract_json_object(run["stdout"])
        result["probe_check"]["summary"] = {
            k: v for k, v in probe_json.items()
            if k in ("status", "ok", "checks", "passed", "failed", "checks_total", "checks_passed", "failures", "vector_count", "vectors_checked", "roundtrips")
        }
        if not result["probe_check"]["summary"]:
            result["probe_check"]["keys"] = sorted(probe_json.keys()) if isinstance(probe_json, dict) else None
    except Exception as exc:
        result["probe_check"]["json_parse_error"] = str(exc)
    # Compare our parser with every owner GVAS vector and its manifest expectation.
    owner_manifest = json.loads((vectors / "manifest.json").read_text(encoding="utf-8"))
    entries = [e for e in owner_manifest.get("files", []) if e.get("kind") == "gvas"]
    rows = []
    divergences = []
    agree = 0
    for entry in entries:
        path = vectors / entry["name"]
        data = path.read_bytes()
        ours = _our_outcome(data)
        exp = entry["expect"]
        owner_ok = exp.get("parse") == "ok"
        our_ok = ours["lenient"]["ok"]
        error_agree = None
        if not owner_ok and not our_ok:
            error_agree = exp.get("error") == ours["lenient"].get("error")
        same_accept = owner_ok == our_ok
        if same_accept and (error_agree is not False):
            agree += 1
        else:
            divergences.append({
                "name": entry["name"],
                "owner_expect": exp,
                "ours_lenient": ours["lenient"],
                "ours_strict": ours["strict"],
            })
        rows.append({
            "name": entry["name"],
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "owner_expect": exp,
            "ours_lenient": ours["lenient"],
            "ours_strict": ours["strict"],
        })
    result["vectors"] = {
        "checked": len(entries),
        "accept_agreement": agree,
        "divergences": divergences,
        "rows": rows,
        "warning_only_differences": [
            r["name"] for r in rows
            if r["ours_lenient"].get("ok") and r["owner_expect"].get("parse") == "ok"
            and r["ours_lenient"].get("warnings") != r["owner_expect"].get("warnings", [])
        ],
    }
    return result


def _p12_outcome(codec: Any, data: bytes, policy_name: str) -> dict[str, Any]:
    policy = codec.DEFAULT_POLICY if policy_name == "strict" else codec.ORIGINAL_TOLERANT_POLICY
    try:
        doc = codec.parse_gvas(data, policy)
        rebuilt = codec.serialize_gvas(doc)
        return {
            "ok": True,
            "roundtrip": rebuilt == data,
            "leading_byte": doc.class_leading_byte,
            "trailer_hex": doc.trailer.hex(),
        }
    except codec.CodecError as exc:
        return {"ok": False, "error": exc.code, "message": exc.message[:200]}
    except Exception as exc:  # keep crosscheck resilient to third-party codec bugs
        return {"ok": False, "error": type(exc).__name__, "message": str(exc)[:200]}


def _crosscheck_p12(repo: Path, temp: Path, ref: str, our_vectors: list[dict[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {"ref": ref, "commit": _git_rev(repo, ref)}
    try:
        _extract_ref(repo, ref, ["tools/gameplay", "tests/gameplay"], temp / "p12")
    except Exception as exc:
        result["status"] = "error"
        result["error"] = str(exc)
        return result
    codec_path = temp / "p12" / "tools" / "gameplay" / "bcs_save_codec.py"
    try:
        spec = importlib.util.spec_from_file_location("p45_agent11_p12_codec", codec_path)
        codec = importlib.util.module_from_spec(spec)
        sys.modules["p45_agent11_p12_codec"] = codec
        spec.loader.exec_module(codec)
    except Exception as exc:
        result["status"] = "error"
        result["error"] = f"import bcs_save_codec failed: {exc}"
        return result
    # Run p12 unit tests.
    test_run = _run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests/gameplay", "-p", "test_bcs_save_codec.py", "-v"],
        cwd=temp / "p12", timeout=240,
    )
    tail = (test_run["stdout_tail"] + "\n" + test_run["stderr_tail"])
    ran = None
    okline = None
    for line in tail.splitlines():
        if line.startswith("Ran ") and " test" in line:
            ran = line.strip()
        if line.strip() == "OK" or line.startswith("FAILED") or line.startswith("OK ("):
            okline = line.strip()
    result["tests"] = {
        "returncode": test_run["returncode"],
        "ran_line": ran,
        "status_line": okline,
        "stderr_tail": test_run["stderr_tail"][-800:],
    }
    # p12's own vectors (.sav only).
    p12_vec_dir = temp / "p12" / "tests" / "gameplay" / "save_vectors"
    rows = []
    divergences = []
    for path in sorted(p12_vec_dir.glob("*.sav")):
        data = path.read_bytes()
        ours = _our_outcome(data)
        p12 = {
            "strict": _p12_outcome(codec, data, "strict"),
            "tolerant": _p12_outcome(codec, data, "tolerant"),
        }
        rows.append({
            "name": path.name,
            "sha256": hashlib.sha256(data).hexdigest(),
            "ours_lenient": ours["lenient"],
            "ours_strict": ours["strict"],
            "p12_strict": p12["strict"],
            "p12_tolerant": p12["tolerant"],
        })
        if ours["lenient"]["ok"] != p12["tolerant"]["ok"]:
            divergences.append({"name": path.name, "ours_lenient_ok": ours["lenient"]["ok"], "p12_tolerant_ok": p12["tolerant"]["ok"]})
    result["vectors"] = {
        "checked": len(rows),
        "divergences": divergences,
        "rows": rows,
    }
    # Run p12 on our independent vectors.
    our_rows = []
    our_div = []
    for vec in our_vectors:
        data = vec["bytes"]
        p12 = {
            "strict": _p12_outcome(codec, data, "strict"),
            "tolerant": _p12_outcome(codec, data, "tolerant"),
        }
        our_ok = vec["expect"]["parse"] == "ok"
        our_rows.append({
            "name": vec["name"],
            "ours_ok": our_ok,
            "our_error": vec["expect"].get("error"),
            "p12_strict": p12["strict"],
            "p12_tolerant": p12["tolerant"],
        })
        if our_ok != p12["tolerant"]["ok"]:
            our_div.append({
                "name": vec["name"],
                "ours_ok": our_ok,
                "our_error": vec["expect"].get("error"),
                "p12_tolerant": p12["tolerant"],
                "p12_strict": p12["strict"],
            })
    result["on_agent11_vectors"] = {
        "checked": len(our_rows),
        "divergences": our_div,
        "rows": our_rows,
    }
    return result

P73_RUNNER_CPP = r'''
#include "dg/save/gvas.hpp"
#include "dg/save/error.hpp"
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

int main(int argc, char** argv) {
    for (int i = 1; i < argc; ++i) {
        std::ifstream in(argv[i], std::ios::binary);
        if (!in) {
            std::cout << argv[i] << "\tERR\tIoError\tcannot_open\n";
            continue;
        }
        std::ostringstream ss;
        ss << in.rdbuf();
        const std::string bytes = ss.str();
        auto parsed = dg::save::parse_gvas(bytes);
        if (!parsed.ok()) {
            std::cout << argv[i] << "\tERR\t" << dg::save::error_code_name(parsed.error().code)
                      << "\t" << parsed.error().message << "\n";
            continue;
        }
        auto written = dg::save::serialize_gvas(parsed.value());
        if (!written.ok()) {
            std::cout << argv[i] << "\tOK\tSER_ERR\t"
                      << dg::save::error_code_name(written.error().code)
                      << "\t" << written.error().message << "\n";
            continue;
        }
        std::cout << argv[i] << "\tOK\t" << (written.value() == bytes ? "RT=1" : "RT=0") << "\n";
    }
    return 0;
}
'''


def _find_exe(candidates: list[str], which: list[str] | None = None) -> str | None:
    for cand in candidates:
        if Path(cand).exists():
            return cand
    for name in (which or []):
        found = shutil.which(name)
        if found:
            return found
    return None


def _crosscheck_p73(repo: Path, temp: Path, ref: str, our_vectors: list[dict[str, Any]],
                    owner_rows: list[dict[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {"ref": ref, "commit": _git_rev(repo, ref)}
    src_root = temp / "p73"
    build_dir = temp / "p73_build"
    try:
        _extract_ref(repo, ref, ["src/save", "tools/save"], src_root)
    except Exception as exc:
        result["status"] = "error"
        result["error"] = str(exc)
        return result
    cmake = _find_exe([r"C:\Program Files\CMake\bin\cmake.exe", "/usr/bin/cmake"], ["cmake"])
    ninja = _find_exe([r"C:\ProgramData\chocolatey\bin\ninja.exe", "/usr/bin/ninja"], ["ninja"])
    gxx = _find_exe([r"C:\mingw64\bin\g++.exe", "/usr/bin/g++"], ["g++"])
    result["toolchain"] = {"cmake": cmake, "ninja": ninja, "gxx": gxx}
    if not (cmake and ninja and gxx):
        result["status"] = "skipped_no_toolchain"
        return result
    # Generate the p73 fixture set (11 .sav) and evaluate our parser on it.
    gen_script = src_root / "tools" / "save" / "gen_bcs_fixtures.py"
    fixture_dir = temp / "p73_fixtures"
    fixture_rows: list[dict[str, Any]] = []
    if gen_script.exists():
        gen_run = _run([sys.executable, str(gen_script), "--write", "--dir", str(fixture_dir)], cwd=src_root, timeout=120)
        result["generated_fixtures"] = {
            "returncode": gen_run["returncode"],
            "stderr_tail": gen_run["stderr_tail"][-600:],
            "stdout_tail": gen_run["stdout_tail"][-600:],
        }
        if gen_run["returncode"] == 0 and fixture_dir.exists():
            for fpath in sorted(fixture_dir.glob("*.sav")):
                fdata = fpath.read_bytes()
                fout = _our_outcome(fdata)
                fixture_rows.append({
                    "name": fpath.name,
                    "sha256": hashlib.sha256(fdata).hexdigest(),
                    "bytes": len(fdata),
                    "ours_lenient": fout["lenient"],
                    "ours_strict": fout["strict"],
                })
        result["generated_fixtures"]["count"] = len(fixture_rows)
        result["generated_fixtures"]["rows"] = fixture_rows
    save_src = src_root / "src" / "save"
    configure = _run([
        cmake, "-S", str(save_src), "-B", str(build_dir), "-G", "Ninja",
        f"-DCMAKE_CXX_COMPILER={gxx.replace(chr(92), '/')}",
        f"-DCMAKE_MAKE_PROGRAM={ninja.replace(chr(92), '/')}",
        "-DCMAKE_BUILD_TYPE=Release", "-DDG_SAVE_BUILD_TESTS=ON",
    ], timeout=240)
    result["configure"] = {"returncode": configure["returncode"], "stdout_tail": configure["stdout_tail"][-1000:], "stderr_tail": configure["stderr_tail"][-800:]}
    if configure["returncode"] != 0:
        result["status"] = "error_configure"
        return result
    build = _run([cmake, "--build", str(build_dir)], timeout=420)
    result["build"] = {"returncode": build["returncode"], "stdout_tail": build["stdout_tail"][-1200:], "stderr_tail": build["stderr_tail"][-800:]}
    if build["returncode"] != 0:
        result["status"] = "error_build"
        return result
    tests = []
    for exe_name in ("dg_save_bcs_tests.exe", "dg_save_tests.exe"):
        exe_path = build_dir / exe_name
        if not exe_path.exists():
            tests.append({"exe": exe_name, "missing": True})
            continue
        run = _run([str(exe_path)], timeout=180)
        tail_lines = [ln for ln in run["stdout"].splitlines() if ln.strip()]
        tests.append({
            "exe": exe_name,
            "returncode": run["returncode"],
            "last_lines": tail_lines[-3:],
            "stderr_tail": run["stderr_tail"][-500:],
        })
    result["tests"] = tests
    # Build a tiny runner against the p73 library to observe exact per-vector outcomes.
    libs = sorted(build_dir.glob("libdg_save*.a"))
    lib = next((p for p in libs if "ps4sim" in p.name), libs[0] if libs else None)
    if lib is None:
        result["runner"] = {"error": "no static library found in build dir"}
        result["status"] = "complete"
        return result
    runner_cpp = temp / "p73_runner.cpp"
    runner_cpp.write_text(P73_RUNNER_CPP, encoding="ascii", newline="\n")
    runner_exe = temp / "p73_runner.exe"
    compile_run = _run([
        gxx, "-std=c++17", "-O1", "-I", str(src_root / "src" / "save" / "include"),
        str(runner_cpp), str(lib), "-o", str(runner_exe),
    ], timeout=180)
    if compile_run["returncode"] != 0 or not runner_exe.exists():
        result["runner"] = {
            "compile_returncode": compile_run["returncode"],
            "stderr_tail": compile_run["stderr_tail"][-1200:],
            "stdout_tail": compile_run["stdout_tail"][-500:],
        }
        result["status"] = "complete"
        return result
    vec_dir = temp / "agent11_vectors_for_p73"
    write_vectors(vec_dir)
    our_paths = [vec_dir / v["name"] for v in our_vectors]
    owner_gvas = sorted((temp / "owner" / "tests" / "rev" / "p45_vectors" / "gvas").glob("*.sav"))
    paths = our_paths + owner_gvas
    run = _run([str(runner_exe), *[str(p) for p in paths]], timeout=120)
    parsed: dict[str, dict[str, Any]] = {}
    for line in run["stdout"].splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        fname = Path(parts[0]).name
        if parts[1] == "OK":
            parsed[fname] = {"ok": True, "roundtrip": parts[2] == "RT=1", "extra": parts[3:]}
        else:
            parsed[fname] = {"ok": False, "error": parts[2], "message": (parts[3] if len(parts) > 3 else "")[:200]}
    owner_by_name = {r["name"].split("/")[-1]: r for r in owner_rows}
    rows = []
    divergences = []
    for vec in our_vectors:
        fname = vec["name"]
        p73 = parsed.get(fname, {"missing": True})
        ours_ok = vec["expect"]["parse"] == "ok"
        if p73.get("ok") != ours_ok:
            divergences.append({"name": fname, "ours_ok": ours_ok, "our_error": vec["expect"].get("error"), "p73": p73})
        rows.append({"name": fname, "source": "agent11", "ours_ok": ours_ok, "our_error": vec["expect"].get("error"), "p73": p73})
    for oname, orow in owner_by_name.items():
        p73 = parsed.get(oname, {"missing": True})
        ours_ok = orow["ours_lenient"]["ok"]
        if p73.get("ok") != ours_ok:
            divergences.append({
                "name": oname, "source": "owner", "ours_ok": ours_ok,
                "our_error": orow["ours_lenient"].get("error"), "p73": p73,
            })
        rows.append({"name": oname, "source": "owner", "ours_ok": ours_ok, "our_error": orow["ours_lenient"].get("error"), "p73": p73})
    result["runner"] = {
        "compile_returncode": compile_run["returncode"],
        "returncode": run["returncode"],
        "files_run": len(paths),
        "parsed": len(parsed),
        "rows": rows,
        "divergences": divergences,
    }
    result["status"] = "complete"
    return result

def _crosscheck_agent53(repo: Path, temp: Path, ref: str, our_vectors: list[dict[str, Any]],
                        owner_rows: list[dict[str, Any]], p12_rows: list[dict[str, Any]],
                        p73_fixture_rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"ref": ref, "commit": _git_rev(repo, ref)}
    try:
        _extract_ref(repo, ref, ["analysis/rev/p45_agent53_verification.json"], temp / "agent53")
    except Exception as exc:
        result["status"] = "error"
        result["error"] = str(exc)
        return result
    matrix = json.loads((temp / "agent53" / "analysis" / "rev" / "p45_agent53_verification.json").read_text(encoding="utf-8"))
    g = matrix.get("gvas_matrix", {})
    result["recorded_summary"] = {
        k: g.get(k) for k in (
            "cases", "p12_strict_and_p73_accept_agree", "accepted_count_p12_strict",
            "accepted_count_p73", "error_code_divergences", "typed_roundtrip_divergences",
            "p12_tolerant_only_accepts",
        )
    }
    ev: dict[str, dict[str, Any]] = {}
    for vec in our_vectors:
        digest = vec["sha256"]
        ok = vec["expect"]["parse"] == "ok"
        ev.setdefault(digest, {
            "label": f"agent11:{vec['name']}", "ok": ok,
            "error": vec["expect"].get("error"), "roundtrip": ok,
        })
    for row in owner_rows:
        ev.setdefault(row["sha256"], {
            "label": f"owner:{row['name'].split('/')[-1]}",
            "ok": row["ours_lenient"]["ok"],
            "error": row["ours_lenient"].get("error"),
            "roundtrip": row["ours_lenient"].get("roundtrip"),
        })
    for row in p12_rows:
        ev.setdefault(row["sha256"], {
            "label": f"p12:{row['name']}",
            "ok": row["ours_lenient"]["ok"],
            "error": row["ours_lenient"].get("error"),
            "roundtrip": row["ours_lenient"].get("roundtrip"),
        })
    for row in (p73_fixture_rows or []):
        ev.setdefault(row["sha256"], {
            "label": f"p73gen:{row['name']}",
            "ok": row["ours_lenient"]["ok"],
            "error": row["ours_lenient"].get("error"),
            "roundtrip": row["ours_lenient"].get("roundtrip"),
        })
    matched = []
    unmatched_cases = []
    for row in g.get("rows", []):
        digest = row.get("sha256")
        ours = ev.get(digest)
        if not ours:
            unmatched_cases.append(row.get("case"))
            continue
        p12_ok = bool((row.get("p12_strict") or {}).get("ok"))
        p73_ok = bool((row.get("p73") or {}).get("ok"))
        matched.append({
            "case": row.get("case"),
            "sha256": digest,
            "matched_source": ours["label"],
            "ours_ok": ours["ok"],
            "our_error": ours.get("error"),
            "agent53_p12_strict_ok": p12_ok,
            "agent53_p73_ok": p73_ok,
            "agree_with_p12_strict": ours["ok"] == p12_ok,
            "agree_with_p73": ours["ok"] == p73_ok,
        })
    result.update({
        "status": "complete",
        "rows_in_matrix": len(g.get("rows", [])),
        "matched_by_sha256": len(matched),
        "unmatched_cases": unmatched_cases,
        "matched": matched,
        "disagreements_with_p12_strict": [m for m in matched if not m["agree_with_p12_strict"]],
        "disagreements_with_p73": [m for m in matched if not m["agree_with_p73"]],
    })
    return result


def run_crosscheck(repo: str | Path, exe: str | Path | None = None,
                   p45_ref: str = "origin/agent-54/p45",
                   p12_ref: str = "origin/agent-52/p12",
                   p73_ref: str = "origin/agent-51/p73",
                   agent53_ref: str = "origin/agent-53/help-p45",
                   keep_temp: bool = False) -> dict[str, Any]:
    started = time.time()
    repo_path = Path(repo).resolve()
    temp = Path(tempfile.mkdtemp(prefix="p45_agent11_crosscheck_"))
    our_vectors = build_vectors()
    result: dict[str, Any] = {
        "schema": "p45_agent11_gvas_crosscheck_v1",
        "task": "p45",
        "agent": 11,
        "role": "helper",
        "tool": "tools/rev/p45_agent11_gvas_probe.py",
        "repo": str(repo_path),
        "refs": {
            "owner_p45": {"ref": p45_ref, "commit": _git_rev(repo_path, p45_ref)},
            "p12": {"ref": p12_ref, "commit": _git_rev(repo_path, p12_ref)},
            "p73": {"ref": p73_ref, "commit": _git_rev(repo_path, p73_ref)},
            "agent53_help_p45": {"ref": agent53_ref, "commit": _git_rev(repo_path, agent53_ref)},
        },
        "agent11_vectors": {
            "total": len(our_vectors),
            "ok": sum(1 for v in our_vectors if v["expect"]["parse"] == "ok"),
            "error": sum(1 for v in our_vectors if v["expect"]["parse"] == "error"),
        },
    }
    if exe:
        result["exe_anchors"] = verify_exe_anchors(exe)
    result["owner"] = _crosscheck_owner(repo_path, temp, p45_ref)
    result["p12"] = _crosscheck_p12(repo_path, temp, p12_ref, our_vectors)
    owner_rows = result["owner"].get("vectors", {}).get("rows", [])
    p12_rows = result["p12"].get("vectors", {}).get("rows", [])
    result["p73"] = _crosscheck_p73(repo_path, temp, p73_ref, our_vectors, owner_rows)
    p73_fixture_rows = result["p73"].get("generated_fixtures", {}).get("rows", [])
    result["agent53"] = _crosscheck_agent53(repo_path, temp, agent53_ref, our_vectors, owner_rows, p12_rows, p73_fixture_rows)
    result["summary"] = {
        "owner_vectors_checked": result["owner"].get("vectors", {}).get("checked"),
        "owner_accept_agreement": result["owner"].get("vectors", {}).get("accept_agreement"),
        "owner_divergences": [d["name"] for d in result["owner"].get("vectors", {}).get("divergences", [])],
        "p12_tests_returncode": result["p12"].get("tests", {}).get("returncode"),
        "p12_vectors_checked": result["p12"].get("vectors", {}).get("checked"),
        "p12_divergences": [d["name"] for d in result["p12"].get("vectors", {}).get("divergences", [])],
        "p12_on_agent11_divergences": [d["name"] for d in result["p12"].get("on_agent11_vectors", {}).get("divergences", [])],
        "p73_status": result["p73"].get("status"),
        "p73_test_exits": [t.get("returncode") for t in result["p73"].get("tests", [])],
        "p73_generated_fixtures": result["p73"].get("generated_fixtures", {}).get("count"),
        "p73_runner_checked": result["p73"].get("runner", {}).get("files_run"),
        "p73_runner_divergences": [d["name"] for d in result["p73"].get("runner", {}).get("divergences", [])],
        "agent53_rows_matched": result["agent53"].get("matched_by_sha256"),
        "agent53_disagreements_with_p12_strict": len(result["agent53"].get("disagreements_with_p12_strict", [])),
        "agent53_disagreements_with_p73": len(result["agent53"].get("disagreements_with_p73", [])),
    }
    if keep_temp:
        result["temp_workspace"] = str(temp)
    else:
        shutil.rmtree(temp, ignore_errors=True)
    result["elapsed_seconds"] = round(time.time() - started, 2)
    return result


def build_evidence(exe_path: str | None) -> dict[str, Any]:
    sc = selfcheck(exe_path)
    vectors = build_vectors()
    manifest = vector_manifest(vectors)
    return {
        "schema": "p45_agent11_gvas_evidence_v1",
        "task": "p45",
        "agent": 11,
        "role": "helper",
        "tool": "tools/rev/p45_agent11_gvas_probe.py",
        "exe": str(exe_path) if exe_path else None,
        "exe_anchors": sc.get("anchors"),
        "selfcheck": {k: v for k, v in sc.items() if k != "anchors"},
        "vectors": {
            "total": len(vectors),
            "ok": sum(1 for v in vectors if v["expect"]["parse"] == "ok"),
            "error": sum(1 for v in vectors if v["expect"]["parse"] == "error"),
            "manifest": manifest,
        },
        "findings": {
            "writer_chain": {
                "writer_va": "0x14289ad60",
                "steps": [
                    "FMemoryWriter setup (archive flag helper call at 0x14289adec -> 0x1412eedd0)",
                    "call header serializer 0x1428a2480 at 0x14289aea1",
                    "construct proxy archive 0x1413bb4c0 at 0x14289aeb1 (vtable 0x1469817e0)",
                    "call [obj_vtable+0xc8] at 0x14289aec0 to serialize the object through the proxy",
                    "destroy proxy; writer emits no post-class byte or trailer itself",
                ],
                "confidence": "confirmed-static",
            },
            "header_chain": {
                "header_va": "0x1428a2480",
                "steps": [
                    "magic dword 0x53415647 (load compare at 0x142890283)",
                    "FileVersion i32; loader requires >=3 at 0x1428902f1, no upper bound",
                    "FPackageFileVersion (UE4 i32, UE5 i32) via 0x1412a15c0 (call 0x1428a2534)",
                    "FEngineVersion (u16x3+u32+branch FString) via 0x1412a1690 (call 0x1428a2540)",
                    "CustomVersionFormat i32 + table via 0x1412fb1f0 (call 0x1428a2594)",
                    "class FString via FString serializer 0x14115fda0 (tail jump 0x1428a25b4); nothing follows in header",
                ],
                "confidence": "confirmed-static",
            },
            "property_stream": {
                "uobject_serialize_va": "0x14145f1a0",
                "uobject_serialize_record_va": "0x14145f210",
                "tagged_properties_call": "0x14145f4cc [UClass_vtable+0x2d0] from 0x14145f400 saving branch",
                "post_serialize_call": "0x14145f34e -> 0x1414472c0",
                "confidence": "confirmed-static",
            },
            "p45_o3_trailer": {
                "status": "resolved_writer_and_serializing_path",
                "semantics": "4-byte little-endian GUID presence flag after the 'None' terminator. "
                             "Writer computes flag = (16-byte GUID nonzero) and emits 0 or 1; 0 = no GUID "
                             "(file ends); 1 = 16-byte FGuid follows (written/read by 0x1412a1700). "
                             "The serializing path of 0x1412fd440 range-checks dword <= 1 and calls error "
                             "helper 0x1412eeca0 otherwise; on load it returns (dword != 0).",
                "evidence": [
                    "0x1414472c0 saving branch at 0x141447498 calls 0x141443c70 to get 16-byte GUID",
                    "0x1414474ab..0x1414474bf ORs four GUID dwords then setne r8b (1 iff GUID nonzero)",
                    "call 0x1412fd440 at 0x1414474c6 (save) and at 0x14144730f (load, r8d=0, loads flag from archive)",
                    "saving/serializing branch 0x1412fd477..0x1412fd49a writes 4-byte dword via archive vtable+0x178 (0x141212150)",
                    "0x1412fd4a0..0x1412fd4ac compares dword <=1 else calls error helper 0x1412eeca0",
                    "load return 0x1412fd4bb..0x1412fd4c0 returns (flag != 0); save return 0x1412fd4d0 returns r8b (0/1)",
                    "when true, 0x1414474cf falls through to 0x1414474ff call 0x1412a1700 which writes 16-byte FGuid; load reads it at 0x141447333",
                ],
                "load_fast_path_nuance": "0x1412fd452..0x1412fd476 direct-buffer read path reads the dword and returns "
                                          "(dword != 0) without the <=1 range check; whether GVAS load can reach that path "
                                          "with a crafted flag > 1 is not settled statically. Helper parser rejects >1 as "
                                          "writer-invalid; p45 owner vector leading1_trailer_nonzero.sav (trailer 0xdeadbeef, "
                                          "no following GUID) cannot load in the original either way (range error or truncated GUID).",
                "confidence": "confirmed-static",
            },
            "p45_o3_leading_byte": {
                "status": "bounded_static_unresolved_exact_target",
                "semantics": "single opaque byte emitted once after the class FString, before the tagged property list "
                             "(inside the [UClass_vtable+0x2d0] call at 0x14145f4cc). Observed 0x00 in real captures, "
                             "0x01 accepted/preserved by owner vector. Proxy archive cannot emit it (no-op/direct forwarding).",
                "blocker": "RTTI is stripped; exact UClass vtable pointer / target function for vtable+0x2d0 not identified statically.",
                "next_probe": "Runtime breakpoint on 0x14145f4cc in original exe during SaveGameToMemory, read rcx (UClass), "
                              "then inspect [rcx]->vtable+0x2d0 and single-step into the writing instruction; or find a "
                              "relocated UClass vtable reference in .rdata.",
                "confidence": "bounded-static",
            },
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="p45 agent-11 independent GVAS core probe")
    sub = parser.add_subparsers(dest="command", required=True)
    p_self = sub.add_parser("selfcheck", help="validate in-memory vectors and pinned anchors")
    p_self.add_argument("--exe", help="original shipping exe path for anchor checks")
    p_self.add_argument("--json", action="store_true")
    p_write = sub.add_parser("write-vectors", help="write deterministic helper vectors + manifest")
    p_write.add_argument("--vectors", default="tests/rev/p45_agent11_vectors")
    p_check = sub.add_parser("check", help="verify vectors + manifest on disk")
    p_check.add_argument("--vectors", default="tests/rev/p45_agent11_vectors")
    p_anchors = sub.add_parser("anchors", help="verify pinned exe anchors")
    p_anchors.add_argument("--exe", required=True)
    p_parse = sub.add_parser("parse", help="parse a single GVAS file and print JSON")
    p_parse.add_argument("file")
    p_parse.add_argument("--strict", action="store_true")
    p_ev = sub.add_parser("evidence", help="write evidence JSON")
    p_ev.add_argument("--exe", required=True)
    p_ev.add_argument("--out", default="analysis/rev/p45_agent11_gvas.json")
    p_cc = sub.add_parser("crosscheck", help="differential cross-check against owner, p12, p73 and agent-53")
    p_cc.add_argument("--repo", default=".")
    p_cc.add_argument("--exe")
    p_cc.add_argument("--p45-ref", default="origin/agent-54/p45")
    p_cc.add_argument("--p12-ref", default="origin/agent-52/p12")
    p_cc.add_argument("--p73-ref", default="origin/agent-51/p73")
    p_cc.add_argument("--agent53-ref", default="origin/agent-53/help-p45")
    p_cc.add_argument("--json-out", default="analysis/rev/p45_agent11_crosscheck.json")
    p_cc.add_argument("--keep-temp", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "selfcheck":
        result = selfcheck(args.exe)
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "pass" else 1
    if args.command == "write-vectors":
        manifest = write_vectors(args.vectors)
        print(json.dumps({"status": "ok", "files": len(manifest["files"]), "vectors_dir": args.vectors}, indent=2))
        return 0
    if args.command == "check":
        result = check_vectors(args.vectors)
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "pass" else 1
    if args.command == "anchors":
        result = verify_exe_anchors(args.exe)
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "pass" else 1
    if args.command == "parse":
        data = Path(args.file).read_bytes()
        try:
            doc = parse_document(data, ParseOptions(strict=args.strict))
            out = document_to_json(doc)
            out["ok"] = True
            out["sha256"] = hashlib.sha256(data).hexdigest()
            out["bytes"] = len(data)
            out["roundtrip"] = serialize_document(doc) == data
            print(json.dumps(out, indent=2))
            return 0
        except GvasError as exc:
            print(json.dumps({"ok": False, "error": exc.code, "message": exc.message, "offset": exc.offset}, indent=2))
            return 1
    if args.command == "evidence":
        result = build_evidence(args.exe)
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps({"status": result["selfcheck"]["status"], "out": str(out_path), "vectors": result["vectors"]["total"]}, indent=2))
        return 0 if result["selfcheck"]["status"] == "pass" else 1
    if args.command == "crosscheck":
        result = run_crosscheck(
            args.repo, args.exe, args.p45_ref, args.p12_ref, args.p73_ref, args.agent53_ref,
            keep_temp=args.keep_temp,
        )
        if args.json_out:
            out_path = Path(args.json_out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(result.get("summary", {}), indent=2))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())







