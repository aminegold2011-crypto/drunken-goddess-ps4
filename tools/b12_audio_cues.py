#!/usr/bin/env python3
"""b12 - Build the audio cue table for Drunken Goddess Reflux (clean-room).

Reads the original Windows UE5.5 IoStore container (UTOC/UCAS) from the local
original-game cache, enumerates every cooked asset under /Game/Bacchus/Audio/,
extracts readable asset references (SoundClass links, SoundCue graphs, package
references) and writes a small deterministic JSON manifest:
    analysis/audio/audio_cues.json

The container is never committed.  Oodle-compressed blocks are decoded through
an external open-source `ooz.dll` (zao/ooz) loaded with ctypes.  Build notes
for a MinGW-w64 x64 DLL (not committed because it is a binary):
    git clone --depth 1 https://github.com/zao/ooz.git
    git clone --depth 1 https://github.com/simd-everywhere/simde.git ooz/simde
    cd ooz
    g++ -O2 -std=c++17 -shared -DOOZ_DYNAMIC -DOOZ_BUILD_DLL -Isimde \
        -o ooz.dll bitknit.cpp compr_entropy.cpp compr_kraken.cpp \
        compr_leviathan.cpp compr_match_finder.cpp compr_mermaid.cpp \
        compr_multiarray.cpp compr_tans.cpp compress.cpp kraken.cpp lzna.cpp
The DLL needs libstdc++/libgcc from MinGW (add its bin directory to
OOZ_DLL_DIRS or PATH).  Uncompressed blocks need no DLL.

Usage:
    python tools/b12_audio_cues.py --ooz-dll <path-to-ooz.dll> \
        [--original-root C:\\dgps4-cache\\original] \
        [--out analysis/audio/audio_cues.json]
"""
from __future__ import annotations

import argparse
import collections
import ctypes
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

GAME = "PUKEY_GODDESS_SHOT_TRICK"
UTOC_REL = f"{GAME}/Content/Paks/{GAME}-Windows.utoc"
UCAS_REL = f"{GAME}/Content/Paks/{GAME}-Windows.ucas"
AUDIO_PREFIX = "Bacchus/Audio/"
AUDIO_MARKER = b"/Game/Bacchus/Audio/"
MAGIC_UTOC = b"-==--==--==--==-"
MAGIC_ZEN = 0x9E2A83C1

NAME_TOKEN_RE = re.compile(rb"[A-Za-z0-9_\-]{4,}")
PRINTABLE_PATH_RE = re.compile(r"[A-Za-z0-9_/\-]*")

# Structured voice/dialogue IDs: prefixes and numeric suffixes used in the cook.
VOICE_ID_RE = re.compile(
    r"^(BATTLE_|BAR_F_|BAR_TALK_|EVE_|END_|PAST_|SYS_|EPILOGUE_)"
)
STRUCTURED_NAME_RE = re.compile(r"^(SC_|SMix_|bgm\d|me\d{3})|[_\-]\d|\d{3}")
NUMBERED_SUFFIX_RE = re.compile(r"^(?P<base>.+)_(?P<num>\d+)$")

KNOWN_SOUND_NODES = (
    "SoundNodeWavePlayer",
    "SoundNodeSwitch",
    "SoundNodeRandom",
    "SoundNodeMixer",
    "SoundNodeModulator",
    "SoundNodeAttenuation",
    "SoundNodeDelay",
    "SoundNodeConcatenator",
    "SoundNodeLooping",
)
SWITCH_PARAM_TOKENS = ("IsRightType", "Index", "SwitchValue", "CurrentIndex")


# --------------------------------------------------------------------------
# UTOC / IoStore container parsing
# --------------------------------------------------------------------------
def _u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def _read_fstring(buf, off):
    n = struct.unpack_from("<i", buf, off)[0]
    off += 4
    if n == 0:
        return "", off
    if n < 0:
        size = -n * 2
        s = buf[off:off + size].decode("utf-16-le", errors="replace").rstrip("\0")
        return s, off + size
    s = buf[off:off + n].decode("utf-8", errors="replace").rstrip("\0")
    return s, off + n


def parse_utoc(path):
    """Parse a UE5 IoStore .utoc (version 8) into its sections."""
    buf = Path(path).read_bytes()
    if buf[:16] != MAGIC_UTOC:
        raise ValueError("not an IoStore TOC (bad magic)")
    version = _u32(buf, 0x10)
    header_size = _u32(buf, 0x14)
    entry_count = _u32(buf, 0x18)
    block_count = _u32(buf, 0x1C)
    block_entry_size = _u32(buf, 0x20)
    method_count = _u32(buf, 0x24)
    method_len = _u32(buf, 0x28)
    block_size = _u32(buf, 0x2C)
    dir_size = _u32(buf, 0x30)
    partition_count = _u32(buf, 0x34)
    container_id = struct.unpack_from("<Q", buf, 0x38)[0]
    flags = _u32(buf, 0x50)
    seed_count = _u32(buf, 0x54)
    if version != 8:
        raise ValueError(f"unsupported IoStore TOC version {version}")
    if block_entry_size != 12:
        raise ValueError(f"unexpected block entry size {block_entry_size}")
    pos = header_size
    chunk_ids = []
    for i in range(entry_count):
        rec = buf[pos + i * 12:pos + (i + 1) * 12]
        chunk_ids.append((rec[:8].hex(), _u32(rec, 8)))
    pos += entry_count * 12
    chunk_ol = []
    for i in range(entry_count):
        rec = buf[pos + i * 10:pos + (i + 1) * 10]
        chunk_ol.append((int.from_bytes(rec[0:5], "big"),
                         int.from_bytes(rec[5:10], "big")))
    pos += entry_count * 10
    pos += seed_count * 4
    blocks = []
    for i in range(block_count):
        rec = buf[pos + i * 12:pos + (i + 1) * 12]
        blocks.append((
            int.from_bytes(rec[0:5], "little"),
            int.from_bytes(rec[5:8], "little"),
            int.from_bytes(rec[8:11], "little"),
            rec[11],
        ))
    pos += block_count * block_entry_size
    method_names = []
    for i in range(method_count):
        rec = buf[pos + i * method_len:pos + (i + 1) * method_len]
        method_names.append(rec.split(b"\0", 1)[0].decode("latin1"))
    pos += method_count * method_len
    dir_index = buf[pos:pos + dir_size]
    pos += dir_size
    meta = [buf[pos + i * 24:pos + (i + 1) * 24] for i in range(entry_count)]
    pos += entry_count * 24
    if pos != len(buf):
        raise ValueError(f"UTOC layout mismatch: consumed {pos}, file {len(buf)}")
    return {
        "version": version,
        "header_size": header_size,
        "entry_count": entry_count,
        "block_count": block_count,
        "block_size": block_size,
        "dir_size": dir_size,
        "partition_count": partition_count,
        "container_id": f"0x{container_id:016x}",
        "flags": flags,
        "seed_count": seed_count,
        "chunk_ids": chunk_ids,
        "chunk_ol": chunk_ol,
        "blocks": blocks,
        "method_names": method_names,
        "dir_index": dir_index,
        "meta": meta,
    }


def parse_directory_index(dirbuf):
    """Return list of (package_path, chunk_index) from the UTOC directory index."""
    o = 0
    mount, o = _read_fstring(dirbuf, o)
    ndir = _u32(dirbuf, o)
    o += 4
    dirs = [struct.unpack_from("<iiii", dirbuf, o + i * 16) for i in range(ndir)]
    o += ndir * 16
    nfile = _u32(dirbuf, o)
    o += 4
    files = [struct.unpack_from("<iii", dirbuf, o + i * 12) for i in range(nfile)]
    o += nfile * 12
    nstr = _u32(dirbuf, o)
    o += 4
    strings = []
    for _ in range(nstr):
        s, o = _read_fstring(dirbuf, o)
        strings.append(s)
    out = [None] * nfile
    stack = [(0, "")]
    while stack:
        di, parent_path = stack.pop()
        name_idx, first_child, next_sibling, first_file = dirs[di]
        path = parent_path
        if name_idx >= 0:
            path = f"{parent_path}/{strings[name_idx]}" if parent_path else strings[name_idx]
        fi = first_file
        while fi != -1:
            fname_idx, next_file, user_data = files[fi]
            out[fi] = (f"{path}/{strings[fname_idx]}", user_data)
            fi = next_file
        if first_child != -1:
            stack.append((first_child, path))
        if next_sibling != -1:
            stack.append((next_sibling, parent_path))
    if any(v is None for v in out):
        raise ValueError("directory index walk missed file entries")
    return mount, out


class IoStore:
    """Chunk reader for the v8 IoStore container (block-index addressed)."""

    def __init__(self, original_root, ooz_dll=None):
        self.root = Path(original_root)
        utoc_path = self.root / UTOC_REL
        ucas_path = self.root / UCAS_REL
        if not utoc_path.is_file() or not ucas_path.is_file():
            raise FileNotFoundError(f"missing original IoStore container under {self.root}")
        self.utoc_path = utoc_path
        self.ucas_path = ucas_path
        self.toc = parse_utoc(utoc_path)
        self.ucas = open(ucas_path, "rb")
        self.ucas_size = ucas_path.stat().st_size
        self.block_size = self.toc["block_size"]
        self._blocks = self.toc["blocks"]
        self._ol = self.toc["chunk_ol"]
        self._cache = collections.OrderedDict()
        self._cache_cap = 4096
        self.method_names = self.toc["method_names"]
        self._ooz = self._load_ooz(ooz_dll)
        mount, entries = parse_directory_index(self.toc["dir_index"])
        self.mount = mount
        self.files = entries  # [(relative package path, chunk index)]
        # sanity: block layout matches the chunk table
        for ci, (off, ln) in enumerate(self._ol):
            if ln == 0:
                continue
            if off % self.block_size:
                raise ValueError(f"chunk {ci} offset {off} not block-aligned")
            first = off // self.block_size
            last = (off + ln - 1) // self.block_size
            if last >= len(self._blocks):
                raise ValueError(f"chunk {ci} references block {last} out of range")
            if sum(self._blocks[b][2] for b in range(first, last + 1)) < ln:
                raise ValueError(f"chunk {ci} blocks smaller than chunk length")

    @staticmethod
    def _load_ooz(ooz_dll):
        if not ooz_dll:
            return None
        p = Path(ooz_dll).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"ooz dll not found: {p}")
        dirs = [str(p.parent)]
        extra = os.environ.get("OOZ_DLL_DIRS", "")
        for d in extra.split(os.pathsep):
            if d:
                dirs.append(d)
        if os.path.isdir(r"C:\mingw64\bin"):
            dirs.append(r"C:\mingw64\bin")
        for d in dirs:
            try:
                if hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(d)
            except OSError:
                pass
        lib = ctypes.CDLL(str(p))
        lib.Ooz_Decompress.restype = ctypes.c_int
        lib.Ooz_Decompress.argtypes = [ctypes.c_char_p, ctypes.c_int,
                                       ctypes.c_char_p, ctypes.c_size_t] + [ctypes.c_int] * 10
        return lib

    def _decompress(self, raw, usize, bi):
        if self._ooz is None:
            raise RuntimeError(
                f"block {bi} is Oodle-compressed; pass --ooz-dll or set OOZ_DLL")
        buf = ctypes.create_string_buffer(usize + 256)
        n = self._ooz.Ooz_Decompress(raw, len(raw), buf, usize, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
        if n != usize:
            raise RuntimeError(
                f"Oodle decompression failed for block {bi}: got {n}, expected {usize}")
        return buf.raw[:usize]

    def block(self, bi):
        if bi in self._cache:
            self._cache.move_to_end(bi)
            return self._cache[bi]
        boff, bcs, bus, bm = self._blocks[bi]
        self.ucas.seek(boff)
        raw = self.ucas.read(bcs)
        if len(raw) != bcs:
            raise IOError(f"short read for block {bi}")
        out = raw if bm == 0 else self._decompress(raw, bus, bi)
        self._cache[bi] = out
        if len(self._cache) > self._cache_cap:
            self._cache.popitem(last=False)
        return out

    def chunk_block_range(self, ci):
        off, ln = self._ol[ci]
        if ln == 0:
            return 0, -1
        return off // self.block_size, (off + ln - 1) // self.block_size

    def read_chunk(self, ci):
        off, ln = self._ol[ci]
        if ln == 0:
            return b""
        first = off // self.block_size
        last = (off + ln - 1) // self.block_size
        parts = []
        for bi in range(first, last + 1):
            parts.append(self.block(bi))
        data = b"".join(parts)
        intra = off - first * self.block_size
        chunk = data[intra:intra + ln]
        if len(chunk) != ln:
            raise IOError(f"chunk {ci}: expected {ln} bytes, got {len(chunk)}")
        return chunk

    def chunk_info(self, ci):
        off, ln = self._ol[ci]
        first, last = self.chunk_block_range(ci)
        blocks = self._blocks[first:last + 1] if last >= first else []
        methods = sorted({b[3] for b in blocks})
        comp = []
        for m in methods:
            if m == 0:
                comp.append("none")
            else:
                name = self.method_names[m - 1] if m - 1 < len(self.method_names) else f"method{m}"
                comp.append(name.lower() if name.lower() == "oodle" else name)
        cid, ctype = self.toc["chunk_ids"][ci]
        return {
            "chunk": ci,
            "chunk_id": cid,
            "chunk_type": f"0x{ctype:08x}",
            "offset": off,
            "length": ln,
            "stored_bytes": sum(b[1] for b in blocks),
            "blocks": [first, last] if last >= first else [],
            "block_count": len(blocks),
            "compression": comp,
        }


# --------------------------------------------------------------------------
# Reference scanning helpers
# --------------------------------------------------------------------------
def resolve_audio_paths(data, gamepaths, gset, min_len, max_len):
    """Find /Game/Bacchus/Audio/ asset path occurrences.

    Returns (exact, unresolved) where exact is a list of (pos, gamepath) and
    unresolved is a list of (pos, prefix) for markers that do not match a
    known asset package (e.g. SoundCue package-group import prefixes).
    """
    exact = []
    unresolved = []
    pos = 0
    while True:
        pos = data.find(AUDIO_MARKER, pos)
        if pos < 0:
            break
        cand = data[pos:pos + max_len].decode("latin1")
        best = None
        hi = min(len(cand), max_len)
        for L in range(hi, min_len - 1, -1):
            if cand[:L] in gset:
                best = cand[:L]
                break
        if best:
            exact.append((pos, best))
            pos += max(1, len(best))
        else:
            prefix = PRINTABLE_PATH_RE.match(cand).group(0)
            unresolved.append((pos, prefix))
            # Advance one byte only: concatenated path runs can contain further
            # /Game/Bacchus/Audio/ markers inside the same printable run.
            pos += 1
    return exact, unresolved


def rel_content(pkg_path):
    """'PUKEY_.../Content/Bacchus/Audio/SE/X.uasset' -> 'Bacchus/Audio/SE/X.uasset'."""
    marker = "/Content/"
    if marker in pkg_path:
        return pkg_path.split(marker, 1)[1]
    return pkg_path


def rel_bacchus(pkg_path):
    """'PUKEY_.../Content/Bacchus/...' -> 'Bacchus/...'."""
    return rel_content(pkg_path)


def game_path_of(rel_uasset):
    assert rel_uasset.endswith(".uasset")
    return "/Game/" + rel_uasset[:-len(".uasset")]


def stem_of(rel):
    return rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]


def family_of_voice(name):
    for p in ("BATTLE_", "BAR_TALK_", "BAR_F_", "EVE_", "END_", "PAST_", "EPILOGUE_", "SYS_", "T_PRERENDER_"):
        if name.startswith(p):
            return p.rstrip("_")
    return "OTHER"


def bgm_family(name):
    m = re.match(r"^(SC_)?(bgm\d+)", name)
    return m.group(2) if m else name


def pkg_label(rel):
    stem = stem_of(rel)
    d = rel.rsplit("/", 1)[0]
    if "/Art/UI" in rel:
        return f"UI widget {stem}"
    if "/EventScript/Title/" in rel:
        return f"Title event script {stem}"
    if "/EventScript/" in rel:
        return f"Event script {stem}"
    if "/Gameplay/" in rel:
        return f"Gameplay {stem}"
    if "/Maps/" in rel:
        return f"Map {stem}"
    if "/Movie/" in rel:
        return f"Movie {stem}"
    if "/Text/" in rel:
        return f"Text table {stem}"
    if "/LevelSequence/" in rel:
        return f"LevelSequence {stem}"
    if "/Art/" in "//" + rel:
        return f"Art asset {stem}"
    return stem


def strong_name_match(name, pkg_rel, audio_context):
    """Decide whether an FName token match is meaningful evidence."""
    if name.startswith(("SC_", "SMix_")) or name.startswith("bgm") or re.match(r"^me\d{3}$", name):
        return True
    structured = bool(STRUCTURED_NAME_RE.search(name)) or bool(VOICE_ID_RE.match(name))
    if "/EventScript/" in pkg_rel or "/Text/" in pkg_rel or "/Maps/" in pkg_rel or "/Movie/" in pkg_rel:
        return structured
    if audio_context:
        # A package that already has a direct audio path reference is audio
        # aware; a name token there is normally a second audio reference.
        return True
    return structured and "/Gameplay/" in pkg_rel


def naming_guess(asset):
    name = asset["name"]
    cat = asset["category"]
    kind = asset["kind"]
    if kind == "sound_class":
        if name == "SC_Master":
            return "root SoundClass (master bus); default parent of SC_BGM/SC_SE/SC_Voice"
        return f"SoundClass child of SC_Master ({name[3:].lower()} bus)"
    if kind == "sound_mix":
        return "user volume settings SoundMix; references SC_Master/SC_SE/SC_Voice/SC_BGM"
    if kind == "sound_cue":
        return "SoundCue asset; see cue graph"
    if cat == "bgm":
        return f"BGM wave {name} (raw track; no cooked package reference found)"
    if cat == "me":
        return f"ME stinger/event music {name} (no cooked package reference found)"
    if cat == "se":
        n = name.lower()
        if "trick" in n:
            return f"trick effect SE ({name}; naming only)"
        if "footstep" in n:
            return f"footstep SE ({name}; naming only)"
        if "number" in n:
            return f"board count SE ({name}; naming only)"
        return f"SE {name} (naming only)"
    if cat == "voice":
        return f"{family_of_voice(name)} voice line {name} (no cooked package reference found)"
    if cat in ("voice_effect", "voiceeffect"):
        return f"voice effect preset {name} (VoiceAbyss reverb/reflection mix; no direct package reference found)"
    if cat == "attenuation":
        return f"attenuation preset {name} (search/soul naming hint only; no package reference found)"
    return "unknown"


def build_manifest(store, original_root):
    # ------------------------------------------------------------------
    # 1. Catalog all files and audio assets
    # ------------------------------------------------------------------
    files_by_rel = {}
    for path, ci in store.files:
        files_by_rel[rel_content(path)] = ci
    audio_uasset_rels = sorted(r for r in files_by_rel
                               if r.startswith(AUDIO_PREFIX) and r.endswith(".uasset"))
    audio_asset_set = set(audio_uasset_rels)
    gamepaths = sorted((game_path_of(r) for r in audio_uasset_rels), key=len, reverse=True)
    gset = set(gamepaths)
    path_to_rel = {game_path_of(r): r for r in audio_uasset_rels}
    min_len = min(len(g) for g in gamepaths)
    max_len = max(len(g) for g in gamepaths)
    namelist = {stem_of(r) for r in audio_uasset_rels}
    name_set = set(namelist)

    # numbered groups (e.g. Baccuhs_NumberDown_1.._9) used for cue imports
    numbered_groups = collections.defaultdict(list)
    for r in audio_uasset_rels:
        m = NUMBERED_SUFFIX_RE.match(stem_of(r))
        if m and "/Voice/" not in r:
            numbered_groups[(r.rsplit("/", 1)[0], m.group("base"))].append(r)
    numbered_groups = {k: sorted(v) for k, v in numbered_groups.items() if len(v) >= 2}

    # ------------------------------------------------------------------
    # 2. Read every audio uasset (+ paired ubulk) and parse internals
    # ------------------------------------------------------------------
    assets = {}
    for rel in audio_uasset_rels:
        ci = files_by_rel[rel]
        data = store.read_chunk(ci)
        info = store.chunk_info(ci)
        ubulk_rel = rel[:-len(".uasset")] + ".ubulk"
        ubulk_ci = files_by_rel.get(ubulk_rel)
        ubulk_info = None
        if ubulk_ci is not None:
            ubulk_data = store.read_chunk(ubulk_ci)
            ubulk_info = store.chunk_info(ubulk_ci)
            ubulk_info["magic"] = ubulk_data[:4].decode("ascii", errors="replace")
            ubulk_info["length"] = len(ubulk_data)
        exact, unresolved = resolve_audio_paths(data, gamepaths, gset, min_len, max_len)
        self_game = game_path_of(rel)
        ref_counts = collections.Counter(p for _, p in exact)
        internal_deps = sorted(p for p in ref_counts if p != self_game)

        cat = rel.split("/")[1] if rel.startswith(AUDIO_PREFIX) else "?"
        # map directory to category
        parts = rel.split("/")
        # Bacchus/Audio/<sub>/...
        sub = parts[2] if len(parts) > 3 else None
        if sub in (None,):
            category = "master"
        elif sub in ("BGM", "ME", "SE", "Voice", "VoiceEffect", "Attenuation"):
            category = sub.lower() if sub not in ("BGM", "ME", "SE") else sub.lower()
        else:
            category = sub.lower()

        name = stem_of(rel)
        has_bink = b"BINK" in data
        has_wave_player = b"SoundNodeWavePlayer" in data
        if has_wave_player and not has_bink:
            kind = "sound_cue"
        elif has_bink:
            kind = "sound_wave"
        elif name in ("SC_Master", "SC_BGM", "SC_SE", "SC_Voice"):
            kind = "sound_class"
        elif name.startswith("SMix_"):
            kind = "sound_mix"
        elif category == "voiceeffect":
            kind = "voice_effect_preset"
        elif category == "attenuation":
            kind = "attenuation"
        else:
            kind = "unknown"

        # detect build quirks: unresolved prefix that is a prefix of own path
        self_aliases = sorted({p for _, p in unresolved if self_game.startswith(p)})

        a = {
            "name": name,
            "path": self_game,
            "rel": rel,
            "category": category,
            "kind": kind,
            "uasset": info,
            "ubulk": ubulk_info,
            "internal_refs_exact": dict(sorted(ref_counts.items())),
            "internal_self_alias": self_aliases,
        }

        if kind == "sound_wave":
            sc = [p for p in internal_deps if p.rsplit("/", 1)[-1].startswith("SC_")]
            a["sound_class"] = sc[0] if len(sc) == 1 else sc
            a["codec_marker"] = "BINK" if has_bink else None
        elif kind == "sound_cue":
            nodes = [n for n in KNOWN_SOUND_NODES if n.encode() in data]
            switch_params = [t for t in SWITCH_PARAM_TOKENS if t.encode() in data]
            waves = [p for p in internal_deps if not p.rsplit("/", 1)[-1].startswith("SC_")]
            # numbered wave groups imported by base package path
            inferred_groups = []
            for (gdir, base), members in sorted(numbered_groups.items()):
                gpath = "/Game/" + gdir + "/" + base
                if gpath in gset:
                    continue  # exact asset exists; handled above
                cnt = data.count(gpath.encode())
                if cnt and ((gpath + "/").encode() in data or cnt >= 2):
                    inferred_groups.append({
                        "base_package_path": gpath,
                        "occurrences": cnt,
                        "members": [game_path_of(r) for r in members],
                    })
                    waves.extend(game_path_of(r) for r in members)
            sc = [p for p in internal_deps if p.rsplit("/", 1)[-1].startswith("SC_")]
            a["sound_class"] = sc[0] if sc else None
            a["cue"] = {
                "nodes": nodes,
                "switch_params": switch_params,
                "exact_wave_refs": sorted({p for p in waves if gpath_exists(p, gset)} & set(p for p in internal_deps if not p.rsplit("/", 1)[-1].startswith("SC_"))),
                "inferred_numbered_groups": inferred_groups,
                "all_waves": sorted(set(waves)),
            }
        elif kind == "sound_class":
            alias = name[3:] if name.startswith("SC_") else name
            if name != "SC_Master" and "/Game/Bacchus/Audio/SC_Master" in internal_deps:
                a["parent"] = "/Game/Bacchus/Audio/SC_Master"
                a["bus"] = alias
            elif name == "SC_Master":
                a["parent"] = None
                a["children"] = sorted(p for p in internal_deps if p.startswith("/Game/Bacchus/Audio/SC_"))
        elif kind == "sound_mix":
            a["classes"] = sorted(p for p in internal_deps if p.startswith("/Game/Bacchus/Audio/SC_"))
        elif kind == "voice_effect_preset":
            a["preset_refs"] = sorted(p for p in internal_deps)

        assets[self_game] = a

    # ------------------------------------------------------------------
    # 3. Scan external (non-audio) packages for audio references
    # ------------------------------------------------------------------
    ext_path_refs = collections.defaultdict(list)   # asset_path -> [pkg_rel]
    ext_name_refs = collections.defaultdict(list)   # asset name -> [pkg_rel]
    ext_alias_path_refs = collections.defaultdict(list)  # alias path -> [pkg_rel]
    ext_alias_name_refs = collections.defaultdict(list)  # alias base -> [pkg_rel]
    scan_stats = {"packages_scanned": 0, "packages_with_any_ref": 0,
                  "packages_with_path_ref": 0, "packages_with_name_ref": 0,
                  "packages_with_alias_path_ref": 0, "packages_with_alias_name_ref": 0}
    ext_pkgs = {}

    # Cooked packages sometimes reference the shortened internal package path
    # serialized inside a wave (e.g. /Game/Bacchus/Audio/BGM/bgm150 when the TOC
    # package is bgm150_2).  Map those shortened paths back to their assets.
    alias_to_assets = collections.defaultdict(list)
    alias_base_to_aliases = collections.defaultdict(list)
    for ap, a in assets.items():
        for al in a.get("internal_self_alias", []):
            alias_to_assets[al].append(ap)
            alias_base_to_aliases[al.rsplit("/", 1)[-1]].append(al)

    # walk in chunk order so block decompression is sequential
    ext_files = sorted(store.files, key=lambda x: x[1])
    for full_path, ci in ext_files:
        rel = rel_content(full_path)
        if rel.startswith(AUDIO_PREFIX) or not rel.endswith((".uasset", ".umap")):
            continue
        try:
            data = store.read_chunk(ci)
        except Exception as e:  # pragma: no cover - diagnostics
            scan_stats.setdefault("read_errors", []).append(f"{rel}: {e}")
            continue
        scan_stats["packages_scanned"] += 1
        exact, unresolved = resolve_audio_paths(data, gamepaths, gset, min_len, max_len)
        path_refs = collections.Counter(p for _, p in exact)
        alias_path_hits = set()
        if alias_to_assets:
            for _, prefix in unresolved:
                for al in alias_to_assets:
                    if prefix.startswith(al) and (
                            len(prefix) == len(al) or not (prefix[len(al)].isalnum() or prefix[len(al)] == "_")):
                        alias_path_hits.add(al)
        tokens = {t.decode("latin1") for t in NAME_TOKEN_RE.findall(data)}
        name_refs = sorted(t for t in tokens if t in name_set)
        alias_name_hits = set()
        if alias_base_to_aliases:
            for t in tokens:
                if t in alias_base_to_aliases:
                    for al in alias_base_to_aliases[t]:
                        if al not in alias_path_hits:
                            alias_name_hits.add(al)
        if not path_refs and not name_refs and not alias_path_hits and not alias_name_hits:
            continue
        pkg = rel_bacchus(rel)
        if path_refs:
            scan_stats["packages_with_path_ref"] += 1
        if name_refs:
            scan_stats["packages_with_name_ref"] += 1
        if alias_path_hits:
            scan_stats["packages_with_alias_path_ref"] += 1
        if alias_name_hits:
            scan_stats["packages_with_alias_name_ref"] += 1
        ext_pkgs[pkg] = {"path": sorted(path_refs), "names": name_refs,
                         "alias_path": sorted(alias_path_hits),
                         "alias_names": sorted(alias_name_hits)}
        for p in path_refs:
            ext_path_refs[p].append(pkg)
        for n in name_refs:
            ext_name_refs[n].append(pkg)
        for al in alias_path_hits:
            ext_alias_path_refs[al].append(pkg)
        for al in alias_name_hits:
            ext_alias_name_refs[al].append(pkg)
    scan_stats["packages_with_any_ref"] = len(ext_pkgs)

    # ------------------------------------------------------------------
    # 4. Build used_by / trigger evidence per asset
    # ------------------------------------------------------------------
    # incoming internal audio references (waves <- SoundCue, presets etc.)
    incoming_internal = collections.defaultdict(list)
    for p, a in assets.items():
        for dep in a.get("internal_refs_exact", {}):
            if dep != p and dep in assets:
                incoming_internal[dep].append((p, "audio_asset_ref", "high"))
        if a["kind"] == "sound_cue":
            for w in a["cue"]["all_waves"]:
                if w in assets and w != p:
                    inferred = any(w in g["members"] for g in a["cue"]["inferred_numbered_groups"])
                    kind = "cue_graph_ref" if not inferred else "cue_graph_ref_inferred"
                    incoming_internal[w].append((p, kind, "high" if not inferred else "high"))

    # Pre-compute per-external-package audio context
    pkg_audio_context = set(ext_pkgs.keys())

    for p, a in assets.items():
        used = []
        # external direct path refs
        for pkg in sorted(set(ext_path_refs.get(p, []))):
            used.append({"package": pkg, "kind": "path_ref", "strength": "high"})
        # external name-token refs (if the same package already has a path ref to
        # this asset, the path entry covers it)
        path_pkgs = set(ext_path_refs.get(p, []))
        for pkg in sorted(set(ext_name_refs.get(a["name"], []))):
            if pkg in path_pkgs:
                continue
            ctx = pkg in pkg_audio_context
            strength = "medium" if strong_name_match(a["name"], pkg, ctx) else "weak"
            used.append({"package": pkg, "kind": "name_ref", "strength": strength})
        # external references to the shortened internal package path / stem
        alias_path_pkgs = set()
        for al in a.get("internal_self_alias", []):
            for pkg in sorted(set(ext_alias_path_refs.get(al, []))):
                alias_path_pkgs.add(pkg)
                used.append({"package": pkg, "kind": "alias_path_ref", "strength": "high",
                             "alias": al})
        for al in a.get("internal_self_alias", []):
            for pkg in sorted(set(ext_alias_name_refs.get(al, []))):
                if pkg in alias_path_pkgs:
                    continue
                used.append({"package": pkg, "kind": "alias_name_ref", "strength": "medium",
                             "alias": al})
        # incoming internal refs
        for src, kind, strength in sorted(set(incoming_internal.get(p, []))):
            used.append({"package": assets[src]["rel"], "kind": kind, "strength": strength})
        # audio self alias evidence is not a usage
        a["used_by"] = used

        # derive trigger / confidence
        path_pkgs_here = sorted({u["package"] for u in used if u["kind"] == "path_ref"})
        alias_path_pkgs = sorted({u["package"] for u in used if u["kind"] == "alias_path_ref"})
        strong_names = sorted({u["package"] for u in used if u["kind"] == "name_ref" and u["strength"] == "medium"})
        alias_names = sorted({u["package"] for u in used if u["kind"] == "alias_name_ref"})
        weak_names = sorted({u["package"] for u in used if u["kind"] == "name_ref" and u["strength"] == "weak"})
        cue_parents = sorted({u["package"] for u in used if u["kind"].startswith("cue_graph_ref")})
        audio_parents = sorted({u["package"] for u in used if u["kind"] == "audio_asset_ref"})

        def summarize(pkgs, limit=4):
            labels = []
            for pkg in pkgs:
                lbl = pkg_label(pkg)
                if lbl not in labels:
                    labels.append(lbl)
            if len(labels) > limit:
                return "; ".join(labels[:limit]) + f" (+{len(labels) - limit} more)"
            return "; ".join(labels)

        if a["kind"] == "sound_class":
            a["trigger_confidence"] = "high"
            if a["name"] == "SC_Master":
                a["guessed_trigger"] = ("root SoundClass: parent of SC_BGM, SC_SE, SC_Voice; "
                                        "SMix_UserSettings references all four classes")
                a["evidence"] = ["internal_refs: SC_SE, SC_Voice, SC_BGM",
                                 "SMix_UserSettings -> SC_Master/SC_SE/SC_Voice/SC_BGM",
                                 "BP_TitleMediaSound -> SC_Master (path_ref)"]
            else:
                a["guessed_trigger"] = (f"{a['name']} SoundClass child of SC_Master; "
                                        f"bus for {a.get('bus', a['name'][3:]).lower()} assets")
                a["evidence"] = [f"internal ref {a['parent']}",
                                 "SMix_UserSettings references this class"]
        elif a["kind"] == "sound_mix":
            a["trigger_confidence"] = "high"
            a["guessed_trigger"] = "user volume settings SoundMix binding SC_Master, SC_SE, SC_Voice, SC_BGM"
            a["evidence"] = ["internal refs: " + ", ".join(a["classes"])]
        elif a["kind"] == "sound_cue":
            conf = "high"
            bits = []
            if cue_parents:
                bits.append("used by " + summarize(cue_parents, 3))
            if path_pkgs_here:
                bits.append("direct ref in " + summarize(path_pkgs_here, 3))
            if strong_names:
                bits.append("name match in " + summarize(strong_names, 3))
            a["guessed_trigger"] = "SoundCue " + " ".join(a["cue"]["nodes"]) + (": " + "; ".join(bits) if bits else "")
            a["trigger_confidence"] = conf
            a["evidence"] = ([f"cue nodes: {', '.join(a['cue']['nodes'])}"] +
                             ([f"switch params: {', '.join(a['cue']['switch_params'])}"] if a["cue"]["switch_params"] else []) +
                             ([f"waves: {', '.join(x.rsplit('/', 1)[-1] for x in a['cue']['all_waves'])}"] if a["cue"]["all_waves"] else []))
        elif cue_parents:
            a["trigger_confidence"] = "high"
            a["guessed_trigger"] = "cue graph: selected/played by " + summarize(cue_parents, 3)
            a["evidence"] = ["cue_graph_ref from " + ", ".join(cue_parents[:4])]
        elif audio_parents:
            a["trigger_confidence"] = "medium"
            a["guessed_trigger"] = "referenced by audio asset " + summarize(audio_parents, 3)
            a["evidence"] = ["audio_asset_ref from " + ", ".join(audio_parents[:4])]
        elif path_pkgs_here:
            a["trigger_confidence"] = "high"
            a["guessed_trigger"] = "direct asset reference in " + summarize(path_pkgs_here)
            a["evidence"] = ["path_ref in " + ", ".join(path_pkgs_here[:6])]
        elif alias_path_pkgs:
            a["trigger_confidence"] = "high"
            a["guessed_trigger"] = "reference via shortened internal path alias in " + summarize(alias_path_pkgs)
            a["evidence"] = ["alias_path_ref in " + ", ".join(alias_path_pkgs[:6]) +
                             " (asset serializes the same shortened package path)"]
        elif strong_names:
            a["trigger_confidence"] = "medium"
            a["guessed_trigger"] = "name match in " + summarize(strong_names)
            a["evidence"] = ["name_ref in " + ", ".join(strong_names[:6])]
        elif alias_names:
            a["trigger_confidence"] = "medium"
            a["guessed_trigger"] = "alias-stem name match in " + summarize(alias_names)
            a["evidence"] = ["alias_name_ref in " + ", ".join(alias_names[:6]) +
                             " (shortened internal package stem)"]
        elif weak_names:
            a["trigger_confidence"] = "low"
            a["guessed_trigger"] = "weak name-only match in " + summarize(weak_names)
            a["evidence"] = ["weak name_ref in " + ", ".join(weak_names[:6])]
        else:
            a["trigger_confidence"] = "none"
            a["guessed_trigger"] = naming_guess(a)
            a["evidence"] = [a["guessed_trigger"]]

        if a["kind"] == "sound_wave" and isinstance(a.get("sound_class"), str):
            ev = a.setdefault("evidence", [])
            ev.append("internal sound_class: " + a["sound_class"])
        if a.get("internal_self_alias"):
            a.setdefault("evidence", []).append(
                "internal stream/package name shortened to " + ", ".join(a["internal_self_alias"]))

        # family / grouping
        if a["kind"] == "sound_cue":
            a["family"] = "sound_cue"
        elif a["category"] == "bgm":
            a["family"] = bgm_family(a["name"])
        elif a["category"] == "me":
            a["family"] = "me"
        elif a["category"] == "voice":
            a["family"] = family_of_voice(a["name"])
        elif a["category"] == "se":
            if a["name"].startswith("Baccuhs_Number"):
                a["family"] = "board_count"
            elif "Footstep" in a["name"] or "/Footstep/" in a["rel"]:
                a["family"] = "footstep"
            elif a["name"].startswith(("EVE_", "LEVEL4_", "T_PRERENDER")):
                a["family"] = "event_se"
            elif any("/Art/UI/" in u["package"] and
                     (u["kind"] in ("path_ref", "alias_path_ref") or
                      (u["kind"] in ("name_ref", "alias_name_ref") and u["strength"] == "medium"))
                     for u in used):
                a["family"] = "ui"
            elif "Trick" in a["name"] or a["name"].startswith("T_PLAYER_PUKEYKISS"):
                a["family"] = "trick"
            else:
                a["family"] = "gameplay_se"
        elif a["category"] == "master":
            a["family"] = "master"
        else:
            a["family"] = a["category"]

    # ------------------------------------------------------------------
    # 5. Extraction priority
    # ------------------------------------------------------------------
    def assigned_priority(a):
        rel = a["rel"]
        used = a["used_by"]
        path_pkgs = {u["package"] for u in used if u["kind"] in ("path_ref", "alias_path_ref")}
        medium_pkgs = {u["package"] for u in used
                       if u["kind"] in ("name_ref", "alias_name_ref") and u["strength"] == "medium"}
        # P0: master classes/mix + UI/title/first-event + gameplay + cues & their waves
        if a["category"] == "master":
            return "P0", "master bus / SoundClass / SoundMix"
        if a["kind"] == "sound_cue":
            return "P0", "SoundCue graph used by UI/gameplay"
        if any(u["kind"].startswith("cue_graph_ref") for u in used):
            return "P0", "SoundWave played by a SoundCue"
        if any("/Art/UI/" in p for p in path_pkgs) or any("/Art/UI/" in p for p in medium_pkgs):
            return "P0", "referenced by UI widget"
        if any("/EventScript/Title/" in p or "/EventScript/Event/EVENT_000/" in p for p in path_pkgs):
            return "P0", "title / first event script (first boot)"
        if "/Gameplay/" in rel or any("/Gameplay/" in p for p in path_pkgs):
            return "P0", "referenced by gameplay blueprint/ability/state"
        if a["name"] in ("bgm010",) and any("/Art/UI/Title/" in p for p in medium_pkgs):
            return "P0", "title screen BGM (WB_Title name ref)"
        if a["kind"] in ("voice_effect_preset", "attenuation"):
            return "P1", "voice effect / attenuation preset"
        if a["category"] == "bgm":
            return "P1", "BGM wave / layer"
        if a["category"] == "me":
            return "P1", "ME event stinger"
        if a["category"] == "se":
            return "P1", "gameplay/event SE wave"
        if a["category"] == "voice":
            if any(u["kind"] in ("path_ref", "name_ref", "alias_path_ref", "alias_name_ref") and
                   u["strength"] != "weak" for u in used):
                return "P2", "voice line referenced by event/localization data"
            return "P3", "voice line with no cooked reference found"
        return "P3", "other"

    for p, a in assets.items():
        prio, why = assigned_priority(a)
        a["extraction_priority"] = prio
        a["priority_reason"] = why

    # ------------------------------------------------------------------
    # 5b. Name collisions (same asset name in two audio folders)
    # ------------------------------------------------------------------
    name_to_paths = collections.defaultdict(list)
    for p, a in assets.items():
        name_to_paths[a["name"]].append(p)
    name_collisions = {n: sorted(ps) for n, ps in sorted(name_to_paths.items()) if len(ps) > 1}
    for p, a in assets.items():
        if a["name"] in name_collisions:
            a.setdefault("evidence", []).append(
                "NOTE: asset name shared with " + ", ".join(x for x in name_collisions[a["name"]] if x != p) +
                "; name-token references to this name are ambiguous between the colliding assets")

    # ------------------------------------------------------------------
    # 6. Cue table summary (the 5 SoundCues)
    # ------------------------------------------------------------------
    cues = []
    for p, a in sorted(assets.items()):
        if a["kind"] != "sound_cue":
            continue
        cues.append({
            "cue": a["name"],
            "path": a["path"],
            "category": a["category"],
            "family": a["family"],
            "nodes": a["cue"]["nodes"],
            "switch_params": a["cue"]["switch_params"],
            "sound_class": a.get("sound_class"),
            "exact_wave_refs": a["cue"]["exact_wave_refs"],
            "inferred_numbered_groups": [
                {"base_package_path": g["base_package_path"],
                 "occurrences": g["occurrences"],
                 "members": g["members"]}
                for g in a["cue"]["inferred_numbered_groups"]
            ],
            "waves": a["cue"]["all_waves"],
            "used_by": a["used_by"],
            "guessed_trigger": a["guessed_trigger"],
        })

    # ------------------------------------------------------------------
    # 7. Master class hierarchy summary
    # ------------------------------------------------------------------
    sound_classes = {}
    for p, a in sorted(assets.items()):
        if a["kind"] != "sound_class":
            continue
        sound_classes[a["name"]] = {
            "path": a["path"],
            "parent": a.get("parent"),
            "children": a.get("children", []),
            "bus": a.get("bus"),
            "referenced_classes": sorted(x for x in a["internal_refs_exact"] if x != p),
            "chunk": {"chunk": a["uasset"]["chunk"], "length": a["uasset"]["length"],
                      "stored_bytes": a["uasset"]["stored_bytes"],
                      "compression": a["uasset"]["compression"]},
        }
    sound_mix = {}
    for p, a in sorted(assets.items()):
        if a["kind"] == "sound_mix":
            sound_mix[a["name"]] = {
                "path": a["path"], "classes": a.get("classes", []),
                "chunk": {"chunk": a["uasset"]["chunk"], "length": a["uasset"]["length"],
                          "compression": a["uasset"]["compression"]},
            }
    voice_effects = {}
    for p, a in sorted(assets.items()):
        if a["kind"] == "voice_effect_preset":
            voice_effects[a["name"]] = {
                "path": a["path"], "preset_refs": a.get("preset_refs", []),
                "chunk": {"chunk": a["uasset"]["chunk"], "length": a["uasset"]["length"],
                          "compression": a["uasset"]["compression"]},
                "guessed_trigger": a["guessed_trigger"],
            }

    # ------------------------------------------------------------------
    # 8. Aggregate statistics
    # ------------------------------------------------------------------
    def count_by(items, keyfunc):
        c = collections.Counter(keyfunc(a) for a in items)
        return dict(sorted(c.items(), key=lambda kv: (-kv[1], str(kv[0]))))

    all_assets = list(assets.values())
    cat_counts = count_by(all_assets, lambda a: a["category"])
    kind_counts = count_by(all_assets, lambda a: a["kind"])
    family_counts = count_by(all_assets, lambda a: f"{a['category']}/{a['family']}")
    conf_counts = count_by(all_assets, lambda a: a["trigger_confidence"])
    prio_counts = count_by(all_assets, lambda a: a["extraction_priority"])
    bus_counts = count_by([a for a in all_assets if a["kind"] == "sound_wave"],
                          lambda a: a["sound_class"] if isinstance(a.get("sound_class"), str) else "unresolved")

    def bytes_by(items, keyfunc, use_ubulk=True):
        c = collections.Counter()
        for a in items:
            k = keyfunc(a)
            c[k] += (a["ubulk"]["length"] if use_ubulk and a["ubulk"] else 0)
        return dict(sorted(c.items()))

    ubulk_bytes_by_category = bytes_by(all_assets, lambda a: a["category"])
    ubulk_bytes_by_priority = bytes_by(all_assets, lambda a: a["extraction_priority"])
    asset_counts_by_priority = count_by(all_assets, lambda a: a["extraction_priority"])
    ubulk_total = sum(a["ubulk"]["length"] for a in all_assets if a["ubulk"])

    summary = {
        "audio_files_total": sum(1 for r in files_by_rel if r.startswith(AUDIO_PREFIX)),
        "audio_assets_total": len(all_assets),
        "audio_ubulk_total": sum(1 for a in all_assets if a["ubulk"]),
        "ubulk_uncompressed_bytes_total": ubulk_total,
        "counts_by_category": cat_counts,
        "counts_by_kind": kind_counts,
        "counts_by_family": family_counts,
        "counts_by_sound_class": bus_counts,
        "assets_with_shortened_internal_name": sum(1 for a in all_assets if a.get("internal_self_alias")),
        "assets_with_shared_name": sum(1 for a in all_assets if a["name"] in name_collisions),
        "trigger_confidence_counts": conf_counts,
        "unreferenced_asset_count": sum(1 for a in all_assets if a["trigger_confidence"] == "none"),
        "unreferenced_assets": sorted(a["path"] for a in all_assets if a["trigger_confidence"] == "none"),
        "extraction_priority_asset_counts": asset_counts_by_priority,
        "ubulk_bytes_by_category": ubulk_bytes_by_category,
        "ubulk_bytes_by_priority": ubulk_bytes_by_priority,
        "external_package_scan": scan_stats,
        "external_packages_with_refs": len(ext_pkgs),
        "external_packages_with_path_refs": sum(1 for v in ext_pkgs.values() if v["path"]),
        "external_packages_with_alias_refs": sum(1 for v in ext_pkgs.values()
                                                 if v["alias_path"] or v["alias_names"]),
        "external_packages_with_name_refs_only": sum(
            1 for v in ext_pkgs.values()
            if not v["path"] and not v["alias_path"] and (v["names"] or v["alias_names"])),
    }

    # ------------------------------------------------------------------
    # 9. Essential first-boot / gameplay list
    # ------------------------------------------------------------------
    essential_groups = {
        "first_boot_title_and_master": set(),
        "ui_common": set(),
        "board_and_search_cues": set(),
        "core_gameplay_se": set(),
        "bgm_flow": set(),
        "first_story_event_and_sys_voice": set(),
    }
    for p, a in sorted(assets.items()):
        name = a["name"]
        cat = a["category"]
        kind = a["kind"]
        used = a["used_by"]
        pp = {u["package"] for u in used if u["kind"] in ("path_ref", "alias_path_ref")}
        mn = {u["package"] for u in used
              if u["kind"] in ("name_ref", "alias_name_ref") and u["strength"] == "medium"}
        strong = pp | mn
        up = any(u["kind"].startswith("cue_graph_ref") for u in used)
        title = any(x.startswith(("Bacchus/EventScript/Title/", "Bacchus/Art/UI/Title/",
                                  "Bacchus/Movie/Logo/")) for x in strong)
        ui = any("/Art/UI/" in x for x in strong)
        gameplay = any("/Gameplay/" in x for x in strong)
        event000 = any("/EventScript/Event/EVENT_000/" in x for x in strong)
        if cat == "master" or title or name == "bgm010":
            essential_groups["first_boot_title_and_master"].add(p)
        if cat == "se" and ui and not title and kind != "sound_cue":
            essential_groups["ui_common"].add(p)
        if kind == "sound_cue" and a["rel"].startswith("Bacchus/Audio/SE/SoundCue/"):
            essential_groups["board_and_search_cues"].add(p)
        if cat == "se" and up:
            essential_groups["board_and_search_cues"].add(p)
        if cat == "se" and gameplay and kind != "sound_cue" and not up:
            essential_groups["core_gameplay_se"].add(p)
        if cat == "bgm" or (kind == "sound_cue" and cat == "bgm"):
            essential_groups["bgm_flow"].add(p)
        if cat == "me" and not title:
            essential_groups["first_story_event_and_sys_voice"].add(p)
        if cat == "voice" and (name.startswith(("SYS_", "EVE_000_")) or event000):
            essential_groups["first_story_event_and_sys_voice"].add(p)
        if cat in ("se", "bgm") and event000:
            essential_groups["first_story_event_and_sys_voice"].add(p)

    essential_summary = {}
    for k in sorted(essential_groups):
        paths = sorted(essential_groups[k])
        essential_summary[k] = {
            "count": len(paths),
            "assets": paths,
        }

    # ------------------------------------------------------------------
    # 9b. Naming convention summary (computed, no hard-coded counts)
    # ------------------------------------------------------------------
    bgm_groups = collections.defaultdict(list)
    for a in all_assets:
        if a["category"] == "bgm" and a["kind"] == "sound_wave":
            bgm_groups[bgm_family(a["name"])].append(a["name"])
    se_numbered = collections.defaultdict(list)
    for a in all_assets:
        if a["category"] == "se":
            m = NUMBERED_SUFFIX_RE.match(a["name"])
            if m and m.group("base").startswith("Baccuhs_Number"):
                se_numbered[m.group("base")].append(a["name"])
    naming = {
        "sound_class_prefix": "SC_<Bus> (SoundClass: SC_Master, SC_BGM, SC_SE, SC_Voice; root SC_Master)",
        "sound_mix_prefix": "SMix_<Name> (SoundMix: SMix_UserSettings)",
        "bgm_pattern": "bgmNNN (three-digit track id 010..210; layered variants use -1/-2/-4 or _1/_2/_4 suffixes; SC_bgmNNN_Once is a SoundCue wrapper)",
        "me_pattern": "meNNN (me001..me008, sparse ids)",
        "se_pattern": "PascalCase action/object names; numbered board count SE use <Name>_<1..9>; numbered voice-like trick SE keep _NNN stepped suffixes",
        "voice_pattern": "<FAMILY>_<TOPIC>_<PHASE|number>[_<index>] (e.g. BATTLE_BOTTLE_PHASE000_450, EVE_000_000, BAR_TALK_PHASE000_000_000, END_070_VOICE, SYS_NEWGAME_000)",
        "voice_effect_pattern": "SMX_<Name> effect preset with SEP_<Name> referenced parameters",
        "attenuation_pattern": "SA_<Name>",
        "sound_cue_nodes": "SoundNodeWavePlayer and SoundNodeSwitch (switch parameters Index / IsRightType)",
        "bgm_families": {k: sorted(v) for k, v in sorted(bgm_groups.items())},
        "se_numbered_groups": {k: sorted(v, key=lambda s: int(s.rsplit("_", 1)[1]))
                               for k, v in sorted(se_numbered.items())},
        "shortened_internal_alias_groups": {k: sorted(v) for k, v in sorted(alias_to_assets.items())},
    }

    # ------------------------------------------------------------------
    # 10. Compact external reference detail (for traceability)
    # ------------------------------------------------------------------
    external_refs_detail = {}
    for pkg, v in sorted(ext_pkgs.items()):
        external_refs_detail[pkg] = {
            "path_refs": v["path"],
            "name_refs": v["names"],
            "alias_path_refs": v["alias_path"],
            "alias_name_refs": v["alias_names"],
        }

    # ------------------------------------------------------------------
    # 11. Source fingerprint
    # ------------------------------------------------------------------
    def sha256_file(path, limit=None):
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()

    source = {
        "container": UTOC_REL,
        "container_size_bytes": store.utoc_path.stat().st_size,
        "container_sha256": sha256_file(store.utoc_path),
        "ucas": UCAS_REL,
        "ucas_size_bytes": store.ucas_size,
        "ucas_sha256": sha256_file(store.ucas_path),
        "utoc_version": store.toc["version"],
        "container_id": store.toc["container_id"],
        "mount": store.mount,
        "toc_entry_count": store.toc["entry_count"],
        "block_count": store.toc["block_count"],
        "block_size": store.block_size,
        "compression_methods": store.method_names,
        "directory_index_entries": len(store.files),
    }

    # ------------------------------------------------------------------
    # 12. Assemble output
    # ------------------------------------------------------------------
    assets_out = []
    for p in sorted(assets, key=lambda x: (assets[x]["category"], assets[x]["kind"], assets[x]["name"])):
        a = assets[p]
        entry = {
            "name": a["name"],
            "path": a["path"],
            "rel": a["rel"],
            "category": a["category"],
            "kind": a["kind"],
            "family": a["family"],
        }
        if a.get("sound_class") is not None:
            entry["sound_class"] = a["sound_class"]
        if a["kind"] == "sound_class":
            entry["parent"] = a.get("parent")
            if "children" in a:
                entry["children"] = a["children"]
            if "bus" in a:
                entry["bus"] = a["bus"]
        if a["kind"] == "sound_cue":
            entry["cue"] = a["cue"]
        if a["kind"] == "sound_mix":
            entry["classes"] = a.get("classes", [])
        if a["kind"] == "voice_effect_preset":
            entry["preset_refs"] = a.get("preset_refs", [])
        entry["uasset"] = a["uasset"]
        entry["ubulk"] = a["ubulk"]
        entry["internal_refs_exact"] = a["internal_refs_exact"]
        if a.get("internal_self_alias"):
            entry["internal_self_alias"] = a["internal_self_alias"]
        entry["used_by"] = a["used_by"]
        entry["guessed_trigger"] = a["guessed_trigger"]
        entry["trigger_confidence"] = a["trigger_confidence"]
        entry["extraction_priority"] = a["extraction_priority"]
        entry["priority_reason"] = a["priority_reason"]
        entry["evidence"] = a.get("evidence", [])
        if a["name"] in name_collisions:
            entry["name_collision"] = name_collisions[a["name"]]
        assets_out.append(entry)

    out = {
        "schema": "dgps4.audio_cues/v1",
        "task": "b12",
        "game": GAME,
        "description": "Clean-room audio cue/SoundClass/SoundWave/SoundCue manifest derived from the original Windows UE5.5 IoStore cook. No original media is embedded; sizes/sha256/chunk offsets only.",
        "generator": "tools/b12_audio_cues.py",
        "source": source,
        "summary": summary,
        "sound_classes": sound_classes,
        "sound_mixes": sound_mix,
        "voice_effects": voice_effects,
        "sound_cues": cues,
        "name_collisions": name_collisions,
        "naming": naming,
        "essential_first_boot_gameplay": essential_summary,
        "external_reference_packages": external_refs_detail,
        "assets": assets_out,
    }
    return out, {"store": store, "assets": assets, "ext_pkgs": ext_pkgs}


def gpath_exists(p, gset):
    return p in gset


def main(argv=None):
    here = Path(__file__).resolve()
    repo_root = here.parents[1]
    ap = argparse.ArgumentParser(description="Build analysis/audio/audio_cues.json from original IoStore")
    ap.add_argument("--original-root", default=os.environ.get("DG_ORIGINAL_CACHE", r"C:\dgps4-cache\original"))
    ap.add_argument("--ooz-dll", default=os.environ.get("OOZ_DLL"))
    ap.add_argument("--out", default=str(repo_root / "analysis" / "audio" / "audio_cues.json"))
    ap.add_argument("--print-summary", action="store_true")
    args = ap.parse_args(argv)

    store = IoStore(args.original_root, args.ooz_dll)
    manifest, ctx = build_manifest(store, args.original_root)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(manifest, indent=1, ensure_ascii=True) + "\n"
    out_path.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {out_path} ({out_path.stat().st_size} bytes, sha256={hashlib.sha256(text.encode()).hexdigest()})")
    if args.print_summary:
        s = manifest["summary"]
        print(json.dumps({k: v for k, v in s.items() if k not in ("ubulk_bytes_by_priority",)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
