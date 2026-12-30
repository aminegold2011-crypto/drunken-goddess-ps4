#!/usr/bin/env python3
"""Agent-58 helper (p49): independent acceptance-evidence ledger for the
original-runtime capture bundles delivered by p49 helpers and the p49 owner.

The tool does NOT trust any bundle's own verifier or reuse its code.  It reads
the committed text-only bundles straight out of git refs (or a local directory
tree), and re-derives every check with a small stdlib-only implementation:

* PNG: signature, chunk CRCs, IHDR (8-bit RGB, non-interlaced), full zlib
  inflate + scanline unfilter (filters 0-4), dimensions, byte size (<= 1 MiB),
  sha256 of the decoded PNG and of the ``.png.b64`` text, sidecar sha256.
* trace JSONL: sha256, record count, contiguous ``seq``, non-decreasing
  UTC timestamps, input records are SendInput only, every curated screenshot
  record exists at its ``trace_seq`` and agrees with the decoded PNG sha/bytes
  and dimensions (per-adapter available fields).
* owner ``dgps4.p49_bundle/1`` bundles (agent-37): additionally re-derive the
  declared 16x9 luma-grid signature (integer Rec.601 luma, step-2 grid), the
  RGB pixel sha256 and sampled stats, and check the manifest's 16x9 ``sig``
  against recomputation.
* 4x4 block-luma signature (exact p02 metric: per 4x4 block
  ``int(0.299*meanR + 0.587*meanG + 0.114*meanB)``; distance = fraction of
  blocks with ``|delta| > 12``), recomputed from decoded pixels and compared
  with the 32 p02 golden reference signatures committed by agent-33
  (``refs_p02_4x4.json``).  Declared golden scores are independently
  reproduced.
* agent-33 run1 has no committed PNG bytes: its summary is audited at the
  derived level (trace/commit hash, 112 shot hashes, anchor table, and the 14
  compressed anchor signatures are inflated and re-scored against the refs).
* brief-category coverage matrix (boot->title, language select, new-game/menu
  navigation, bar round {drink, deck, skill, fam}, search branch, result
  screen, pause/settings, cutscene/video) with pixel-level vs summary-level
  evidence separated, plus cross-VM same-golden-ref frame agreement.

Usage (from repo root)::

    python tools/rev/capture/p49_agent58_ledger.py audit --repo . \
        --out-dir analysis/rev/captures/p49_agent58
    python tools/rev/capture/p49_agent58_ledger.py audit --repo . --check
    python tools/rev/capture/p49_agent58_ledger.py selftest

All outputs are deterministic LF text (no timestamps), so ``--check`` can be
used in CI.  ``audit`` exits non-zero when any hard integrity check fails.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import struct
import subprocess
import sys
import zlib
from collections import Counter, defaultdict
from pathlib import Path

EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
MAX_PNG_BYTES = 1048576
WIDTH, HEIGHT = 960, 540
BLOCK = 4
DIFF_LUMA = 12
SIG_BLOCKS = (WIDTH // BLOCK, HEIGHT // BLOCK)
GOLDEN_BACKED_MAX_B4 = 0.15
LEDGER_SCHEMA = "dgps4.p49_agent58_ledger/1"

REFS_BRANCH = "agent-33/help-p49"
REFS_PATH = "analysis/rev/captures/p49_agent33/refs_p02_4x4.json"

# id, branch (without ref prefix), root, adapter, scope
# (helper branches plus the owner's verified agent-37/p49 bundles)
BUNDLES = [
    {"id": "agent19_fresh", "branch": "agent-19/help-p49",
     "root": "analysis/rev/captures/p49_agent19", "adapter": "a19", "scope": "fresh"},
    {"id": "agent21_fresh", "branch": "agent-21/help-p49",
     "root": "analysis/rev/captures/p49_verify_agent21", "adapter": "a21", "scope": "fresh"},
    {"id": "agent21_late", "branch": "agent-21/help-p49",
     "root": "analysis/rev/captures/p49_verify_agent21_late", "adapter": "a21", "scope": "continue"},
    {"id": "agent51_fresh", "branch": "agent-51/help-p49",
     "root": "analysis/rev/captures/agent51/fresh", "adapter": "a51", "scope": "fresh"},
    {"id": "agent51_continue", "branch": "agent-51/help-p49",
     "root": "analysis/rev/captures/agent51/continue", "adapter": "a51", "scope": "continue"},
    {"id": "agent33_run1", "branch": "agent-33/help-p49",
     "root": "analysis/rev/captures/p49_agent33", "adapter": "a33", "scope": "continue"},
    {"id": "agent26_late", "branch": "agent-26/help-p49",
     "root": "analysis/rev/captures/p49_agent26", "adapter": "a26", "scope": "continue"},
    {"id": "agent17_late", "branch": "agent-17/help-p49",
     "root": "analysis/rev/captures/p49_agent17", "adapter": "a17", "scope": "continue"},
    {"id": "agent53_fresh", "branch": "agent-53/help-p49",
     "root": "analysis/rev/captures/p49_agent53", "adapter": "a53", "scope": "fresh"},
    {"id": "owner37_boot_title", "branch": "agent-37/p49",
     "root": "analysis/rev/captures/p49/boot_title", "adapter": "owner37", "scope": "fresh"},
    {"id": "owner37_late_flow", "branch": "agent-37/p49",
     "root": "analysis/rev/captures/p49/late_flow", "adapter": "owner37", "scope": "continue"},
]

BRIEF_CATEGORIES = [
    "boot_title",
    "language_select",
    "newgame_menu_nav",
    "bar_round",
    "search_branch",
    "result_screen",
    "pause_settings",
    "cutscene_video",
]
BAR_ASPECTS = ["drink", "deck", "skill", "fam"]

RAW_BINARY_SUFFIXES = re.compile(
    r"\.(png|jpe?g|bmp|gif|webp|sav|exe|dll|pak|ucas|utoc|wav|wem|ogg|mp3|mp4|zip|7z)$",
    re.I,
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Tree access: git refs (default) or a local directory (tests / materialized)
# ---------------------------------------------------------------------------
class GitTree:
    kind = "git"

    def __init__(self, repo: Path, ref: str):
        self.repo = str(repo)
        self.ref = ref
        self._ls: dict[str, list[str]] = {}

    def commit(self) -> str | None:
        p = subprocess.run(["git", "-C", self.repo, "rev-parse", "--verify", f"{self.ref}^{{commit}}"],
                           capture_output=True)
        if p.returncode != 0:
            return None
        return p.stdout.decode("ascii", "replace").strip()

    def read(self, path: str) -> bytes:
        p = subprocess.run(["git", "-C", self.repo, "show", f"{self.ref}:{path}"], capture_output=True)
        if p.returncode != 0:
            msg = p.stderr.decode("utf-8", "replace").strip().splitlines()
            raise FileNotFoundError(f"{self.ref}:{path}: {msg[-1] if msg else 'not found'}")
        return p.stdout

    def list(self, root: str = "") -> list[str]:
        if root not in self._ls:
            args = ["git", "-C", self.repo, "ls-tree", "-r", "--name-only", self.ref]
            if root and root != ".":
                args += ["--", root]
            p = subprocess.run(args, capture_output=True)
            if p.returncode != 0:
                raise FileNotFoundError(
                    f"cannot list {self.ref}: {p.stderr.decode('utf-8', 'replace').strip()[:200]}")
            self._ls[root] = sorted(x for x in p.stdout.decode("utf-8").splitlines() if x)
        return self._ls[root]


class LocalTree:
    kind = "local"

    def __init__(self, root: Path):
        self.root = Path(root)

    def commit(self) -> str | None:
        return None

    def read(self, path: str) -> bytes:
        p = self.root / path
        if not p.is_file():
            raise FileNotFoundError(str(p))
        return p.read_bytes()

    def list(self, root: str = "") -> list[str]:
        root = "" if root == "." else root.rstrip("/")
        out = []
        for p in self.root.rglob("*"):
            if p.is_file():
                rel = p.relative_to(self.root).as_posix()
                if not root or rel == root or rel.startswith(root + "/"):
                    out.append(rel)
        return sorted(out)


# ---------------------------------------------------------------------------
# PNG decode (CRC-checked, 8-bit RGB non-interlaced, filters 0-4)
# ---------------------------------------------------------------------------
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def png_chunks(blob: bytes) -> list[tuple[bytes, bytes]]:
    if len(blob) < 8 or blob[:8] != PNG_MAGIC:
        raise ValueError("bad PNG signature")
    pos = 8
    chunks: list[tuple[bytes, bytes]] = []
    while pos < len(blob):
        if pos + 8 > len(blob):
            raise ValueError("truncated chunk header")
        ln = struct.unpack(">I", blob[pos:pos + 4])[0]
        typ = blob[pos + 4:pos + 8]
        end = pos + 8 + ln
        if end + 4 > len(blob):
            raise ValueError("truncated chunk body")
        data = blob[pos + 8:end]
        crc = struct.unpack(">I", blob[end:end + 4])[0]
        if (zlib.crc32(typ + data) & 0xFFFFFFFF) != crc:
            raise ValueError(f"CRC mismatch in chunk {typ!r}")
        chunks.append((typ, data))
        pos = end + 4
        if typ == b"IEND":
            break
    if pos != len(blob):
        raise ValueError("trailing bytes after IEND")
    if not chunks or chunks[0][0] != b"IHDR":
        raise ValueError("IHDR is not the first chunk")
    if chunks[-1][0] != b"IEND":
        raise ValueError("missing IEND")
    return chunks


def decode_png_rgb(blob: bytes) -> tuple[int, int, bytes]:
    chunks = png_chunks(blob)
    ihdr = chunks[0][1]
    if len(ihdr) != 13:
        raise ValueError("bad IHDR length")
    w, h, bd, ct, cm, fm, im = struct.unpack(">IIBBBBB", ihdr)
    if (bd, ct, cm, fm, im) != (8, 2, 0, 0, 0):
        raise ValueError(f"unsupported PNG (bit_depth={bd}, color_type={ct}, interlace={im})")
    if not (0 < w <= 8192 and 0 < h <= 8192):
        raise ValueError(f"bad dimensions {w}x{h}")
    idat = b"".join(d for t, d in chunks if t == b"IDAT")
    if not idat:
        raise ValueError("no IDAT chunk")
    raw = zlib.decompress(idat)
    bpp = 3
    stride = w * bpp
    if len(raw) != (stride + 1) * h:
        raise ValueError(f"decompressed size {len(raw)} != {(stride + 1) * h}")
    out = bytearray(stride * h)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        elif ft != 0:
            raise ValueError(f"bad scanline filter {ft}")
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return w, h, bytes(out)


def rows_to_rgb(rows: list[bytes]) -> bytes:
    return b"".join(rows)


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def encode_png_rgb(rgb: bytes, w: int, h: int, level: int = 6, filter_type: int = 0) -> bytes:
    """Encoder used by tests and selftest (supports filters 0-4 for decoder tests)."""
    stride = w * 3
    bpp = 3
    raw = bytearray()
    prev = bytes(stride)
    for y in range(h):
        line = rgb[y * stride:(y + 1) * stride]
        if filter_type == 0:
            raw.append(0)
            raw += line
        elif filter_type == 1:
            raw.append(1)
            raw += bytes((line[i] - (line[i - bpp] if i >= bpp else 0)) & 255 for i in range(stride))
        elif filter_type == 2:
            raw.append(2)
            raw += bytes((line[i] - prev[i]) & 255 for i in range(stride))
        elif filter_type == 3:
            raw.append(3)
            raw += bytes((line[i] - (((line[i - bpp] if i >= bpp else 0) + prev[i]) >> 1)) & 255
                         for i in range(stride))
        elif filter_type == 4:
            filt = bytearray(stride)
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                filt[i] = (line[i] - pr) & 255
            raw.append(4)
            raw += filt
        else:
            raise ValueError(filter_type)
        prev = line
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (PNG_MAGIC + _png_chunk(b"IHDR", ihdr) +
            _png_chunk(b"IDAT", zlib.compress(bytes(raw), level)) + _png_chunk(b"IEND", b""))


# ---------------------------------------------------------------------------
# p02 4x4 block-luma metric (independent implementation)
# ---------------------------------------------------------------------------
def block_luma_sig(rgb: bytes, w: int = WIDTH, h: int = HEIGHT, block: int = BLOCK) -> list[int]:
    if w % block or h % block:
        raise ValueError(f"{w}x{h} is not a multiple of {block}")
    stride = w * 3
    inv = 1.0 / (block * block)
    sig: list[int] = []
    for by in range(0, h, block):
        rows = [rgb[(by + dy) * stride:(by + dy + 1) * stride] for dy in range(block)]
        for bx in range(0, w, block):
            base = bx * 3
            r = g = b = 0
            for row in rows:
                r += sum(row[base:base + 12:3])
                g += sum(row[base + 1:base + 12:3])
                b += sum(row[base + 2:base + 12:3])
            sig.append(int((0.299 * r + 0.587 * g + 0.114 * b) * inv))
    return sig


def frame_stats(rgb: bytes, sig: list[int]) -> dict:
    stride = WIDTH * 3
    nonblack = 0
    for y in range(HEIGHT):
        row = rgb[y * stride:(y + 1) * stride]
        for o in range(0, stride, 3):
            if row[o] + row[o + 1] + row[o + 2] > 24:
                nonblack += 1
    return {
        "mean_block_luma": round(sum(sig) / len(sig), 3),
        "lit_ratio": round(nonblack / (WIDTH * HEIGHT), 5),
    }


def b4_diff(sig_a, sig_b) -> float:
    if not sig_a or not sig_b or len(sig_a) != len(sig_b):
        return 1.0
    n = sum(1 for a, b in zip(sig_a, sig_b) if a - b > DIFF_LUMA or b - a > DIFF_LUMA)
    return n / len(sig_a)


def grid16x9_sig(rgb: bytes) -> list[float]:
    """Owner-bundle 16x9 luma grid signature (the ``sig`` field of
    ``dgps4.p49_bundle/1``): for each 60x60 cell (960/16 x 540/9), the mean of
    the integer Rec.601 luma on a step-2 grid, rounded to 2 decimals.
    Verified to reproduce the owner manifest sigs with zero difference."""
    cols, rows = 16, 9
    cw, ch = WIDTH // cols, HEIGHT // rows
    sig: list[float] = []
    for gy in range(rows):
        for gx in range(cols):
            total = 0
            count = 0
            for y in range(gy * ch, (gy + 1) * ch, 2):
                base = y * WIDTH * 3
                for x in range(gx * cw, (gx + 1) * cw, 2):
                    o = base + x * 3
                    total += (77 * rgb[o] + 150 * rgb[o + 1] + 29 * rgb[o + 2]) >> 8
                    count += 1
            sig.append(round(total / count, 2))
    return sig


def nearest_ref(sig: list[int], refs: dict) -> tuple[str | None, float | None]:
    if not refs:
        return None, None
    best_name, best = None, 2.0
    for name in sorted(refs):
        d = b4_diff(sig, refs[name]["sig"])
        if d < best:
            best, best_name = d, name
    return best_name, round(best, 6)


def load_refs(tree, path: str = REFS_PATH) -> tuple[dict, list[str], str | None]:
    """Load and validate the 32 p02 golden reference signatures."""
    problems: list[str] = []
    try:
        blob = tree.read(path)
    except FileNotFoundError as ex:
        return {}, [f"refs file missing: {ex}"], None
    doc = json.loads(blob.decode("utf-8"))
    if doc.get("block") != BLOCK or doc.get("diff_luma") != DIFF_LUMA:
        problems.append(f"refs metric mismatch: block={doc.get('block')} diff_luma={doc.get('diff_luma')}")
    refs: dict[str, dict] = {}
    for name, r in sorted(doc.get("refs", {}).items()):
        try:
            blocks = r["sig_blocks"]
            raw = zlib.decompress(base64.b64decode(r["sig_zlib_b64"]))
        except Exception as ex:  # pragma: no cover - corrupt input
            problems.append(f"ref {name}: cannot decode sig: {ex}")
            continue
        if len(raw) != blocks[0] * blocks[1]:
            problems.append(f"ref {name}: sig bytes {len(raw)} != {blocks[0]}*{blocks[1]}")
        if tuple(blocks) != SIG_BLOCKS:
            problems.append(f"ref {name}: sig blocks {blocks} != {list(SIG_BLOCKS)}")
        if sha256_bytes(raw) != r.get("sig_sha256"):
            problems.append(f"ref {name}: sig sha256 mismatch")
        refs[name] = {"sig": list(raw), "png_sha256": r.get("sha256"), "png_bytes": r.get("bytes")}
    if len(refs) != 32:
        problems.append(f"expected 32 p02 golden refs, got {len(refs)}")
    return refs, problems, sha256_bytes(blob)


# ---------------------------------------------------------------------------
# Trace helpers
# ---------------------------------------------------------------------------
def parse_trace(blob: bytes) -> list[dict]:
    recs: list[dict] = []
    for i, line in enumerate(blob.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception as ex:
            raise ValueError(f"trace line {i}: invalid JSON: {ex}") from ex
        if not isinstance(r, dict) or "type" not in r:
            raise ValueError(f"trace line {i}: not a typed record")
        recs.append(r)
    return recs


def trace_summary(recs: list[dict]) -> dict:
    seqs = [r.get("seq") for r in recs]
    contiguous = bool(seqs) and all(isinstance(s, int) for s in seqs) and seqs == list(range(1, len(recs) + 1))
    ts = [r["ts_utc"] for r in recs if isinstance(r.get("ts_utc"), str) and r["ts_utc"]]
    sorted_ts = all(ts[i] <= ts[i + 1] for i in range(len(ts) - 1))
    types = Counter(str(r.get("type")) for r in recs)
    inputs = [r for r in recs if r.get("type") == "input"]
    modes = Counter(str(r.get("mode")) for r in inputs)
    actions = Counter(str(r.get("action")) for r in inputs)
    return {
        "record_count": len(recs),
        "type_counts": dict(sorted(types.items())),
        "seq_contiguous": contiguous,
        "first_ts_utc": ts[0] if ts else None,
        "last_ts_utc": ts[-1] if ts else None,
        "timestamps_sorted": sorted_ts,
        "input_count": len(inputs),
        "input_modes": dict(sorted(modes.items())),
        "input_actions": dict(sorted(actions.items())),
        "all_inputs_sendinput": bool(inputs) and set(modes) == {"sendinput"},
        "input_records": inputs,
    }


# ---------------------------------------------------------------------------
# Classification of captured rows into the 8 p49 brief categories
# ---------------------------------------------------------------------------
def classify_row(stage: str, state: str, tag: str, golden_ref: str | None, scope: str) -> tuple[list[str], list[str]]:
    text = " ".join(x for x in (stage, state, tag, golden_ref) if x).lower()
    cats: set[str] = set()
    aspects: set[str] = set()

    def has(*pats: str) -> bool:
        return any(re.search(p, text) for p in pats)

    # language select
    if has(r"lang[_-]?select", r"language_select", r"langprobe", r"after_lang"):
        cats |= {"language_select", "boot_title"}
    # boot video / legal / splash / health
    if has(r"boot[_-]?video", r"boot[_-]?black", r"boot[_-]?card", r"videos?", r"boot_logo"):
        cats |= {"boot_title", "cutscene_video"}
    if has(r"legal", r"health", r"splash"):
        cats |= {"boot_title"}
    # title settings vs in-game settings (scope matters); an exploration
    # frame taken after closing Settings is not a Settings screen.
    if has(r"title[_-]?settings", r"settings_from_title"):
        cats |= {"newgame_menu_nav"}
    elif has(r"settings") and not has(r"explor"):
        if has(r"in[_-]?game", r"ingame", r"pause"):
            cats |= {"pause_settings"}
        else:
            cats |= {"pause_settings"} if scope == "continue" else {"newgame_menu_nav"}
    if has(r"new[_-]?game", r"after_newgame", r"difficulty"):
        cats |= {"newgame_menu_nav"}
    # title screen itself (but not title_settings / confirmation dialogs)
    if not has(r"title[_-]?settings", r"to[_-]?title", r"title[_-]?confirm") and has(
            r"title", r"seed_title", r"continue_title"):
        cats |= {"boot_title"}
    # cutscene / video / skip dialogs / tutorial cut-ins
    if has(r"story", r"cutscene", r"opening_quote", r"opening_cutscene", r"opening_event",
           r"skip[_-]?dialog", r"event[_-]?skip", r"event[_-]?drink", r"cutin[_-]?choice",
           r"tutorial_drink_event"):
        cats |= {"cutscene_video"}
    # search branch (post-round exploration -> talk -> search bar -> result);
    # a pause/deception/settings overlay over post-round exploration is not a
    # search-branch frame, so do not match the generic post_round tag.
    is_search = has(r"search", r"talk_menu", r"talk_c\d", r"after_e_wait", r"bar_choose",
                    r"explor(?:e|ation)", r"continue_load\d")
    if is_search:
        cats |= {"search_branch"}
    # result screen
    if has(r"level[_-]?(popup|stats|result|screen|tutorial|ok)", r"after_level", r"after_fade",
           r"(?<!fam_)result", r"puke", r"autosave_complete", r"level_result"):
        cats |= {"result_screen"}
    # pause / settings / deception / to-title confirm dialog
    if has(r"pause", r"paused", r"deception", r"in[_-]?game[_-]?pause", r"to[_-]?title",
           r"title[_-]?confirm"):
        cats |= {"pause_settings"}
    # bar round and its aspects.  "Fam" is the in-round Fam skill/rule-change
    # mechanic; an intro dialogue such as fam_soule_intro_dialogue_bar is not
    # a bar-round frame (only match Fam rule/skill/suggest/change tags).
    bar_general = False
    if has(r"fam[_-]?(?:rule|skill|suggest|change|gauge|turn|win|card|ability)", r"change[_-]?rules?",
           r"(?:rule|rules?)[_-]?change", r"suggest[_-]?change"):
        aspects.add("fam")
        bar_general = True
    # View Hand / deck-in-hand screens; a Drunken Deception card overlay is a
    # pause/deception screen, not the bar-round hand/deck view.
    if has(r"view[_-]?hand", r"viewhand", r"view[_-]?status", r"viewstatus", r"deck", r"hand[_-]?area") \
            and not has(r"deception"):
        aspects.add("deck")
        bar_general = True
    # Skill-card / Pick-a-Shot screens.  A bare "skill" token is not enough:
    # e.g. owner tag skill_glass_hl is the glass-pick (drink) screen.
    if has(r"pick[_-]?a?[_-]?shot", r"pick[_-]?shot", r"pickshot", r"skill[_-]?card",
           r"skill[_-]?(?:select|choose|item|check)", r"card[_-]?(?:choose|select|pick|board)",
           r"discard[_-]?card"):
        aspects.add("skill")
        bar_general = True
    if not has(r"search", r"bar_choose"):
        if has(r"drink", r"glass", r"toast", r"lock[_-]?in", r"turn[_-]?[23]", r"turn2", r"turn3",
               r"slurp", r"gulp", r"tutorial[_-]?choose", r"choose[_-]?prompt"):
            aspects.add("drink")
            bar_general = True
    # explicit bar tags (excluding search-bar-choose); word-bounded so
    # "dialogue_bar" does not count as a bar-round frame
    if has(r"\bbar\b", r"bar[_-]?(?:round|idle|resumed|viewhand|turn|choose|drink|board|after|change)") \
            and not has(r"search", r"bar_choose"):
        bar_general = True
    if bar_general:
        cats.add("bar_round")
    # settings pages under title or pause are also menu navigation, but keep shown once
    return sorted(cats), sorted(aspects)


def make_row(bundle_id: str, scope: str, *, row_id: str, stage: str | None, state: str | None,
             tag: str | None, file: str | None, decoded: bool, evidence_level: str,
             png_sha256: str | None = None, png_bytes: int | None = None,
             width: int | None = WIDTH, height: int | None = HEIGHT,
             trace_seq: int | None = None, trace_ok: bool | None = None,
             golden_ref_declared: str | None = None, golden_b4_declared: float | None = None,
             golden_b4_measured: float | None = None,
             nearest_ref_name: str | None = None, nearest_b4: float | None = None,
             sig: list[int] | None = None, extra: dict | None = None) -> dict:
    cats, aspects = classify_row(stage or "", state or "", tag or "", golden_ref_declared, scope)
    ref_name = golden_ref_declared or nearest_ref_name
    ref_b4 = golden_b4_measured if golden_b4_measured is not None else nearest_b4
    if ref_b4 is None:
        ref_b4 = nearest_b4
    golden_backed = bool(ref_name and isinstance(ref_b4, (int, float)) and ref_b4 <= GOLDEN_BACKED_MAX_B4)
    row = {
        "bundle": bundle_id,
        "row_id": row_id,
        "stage": stage,
        "state": state,
        "tag": tag,
        "file": file,
        "decoded": decoded,
        "evidence_level": evidence_level,
        "png_sha256": png_sha256,
        "png_bytes": png_bytes,
        "width": width,
        "height": height,
        "trace_seq": trace_seq,
        "trace_ok": trace_ok,
        "golden_ref_declared": golden_ref_declared,
        "golden_b4_declared": golden_b4_declared,
        "golden_b4_measured": golden_b4_measured,
        "nearest_ref": nearest_ref_name,
        "nearest_b4": nearest_b4,
        "reference_for_backing": ref_name,
        "b4_for_backing": round(ref_b4, 6) if isinstance(ref_b4, (int, float)) else None,
        "golden_backed": golden_backed,
        "backing_basis": ("declared_golden" if golden_ref_declared else
                          ("nearest_golden" if golden_backed else None)),
        "categories": cats,
        "aspects": aspects,
    }
    if extra:
        row.update(extra)
    if sig is not None:
        row["_sig"] = sig  # stripped before JSON output
    return row


# ---------------------------------------------------------------------------
# Shared checks
# ---------------------------------------------------------------------------
def check_session(problems: list[str], warnings: list[str], session: dict, scope: str) -> None:
    exe = session.get("exe_sha256")
    if exe is None:
        problems.append("session: exe_sha256 missing")
    elif exe != EXPECTED_EXE_SHA256:
        problems.append(f"session: exe_sha256 {exe} != shipping exe {EXPECTED_EXE_SHA256}")
    args = str(session.get("game_args") or "")
    if scope == "continue" and not args and "env" in session:
        args = str(session.get("env", {}).get("game_args") or "")
    if args:
        for flag in ("-d3d11", "-AllowSoftwareRendering", "-windowed", "-ResX=960", "-ResY=540"):
            if flag.lower() not in args.lower():
                problems.append(f"session: game_args missing {flag}: {args!r}")
    else:
        warnings.append("session: game_args not declared in manifest session block")


def check_text_only(problems: list[str], tree, root: str) -> None:
    for p in tree.list(root):
        if RAW_BINARY_SUFFIXES.search(p):
            problems.append(f"raw binary file committed in bundle tree: {p}")


def reconcile_text_digest(problems: list[str], eol_events: list[dict], label: str, blob: bytes,
                          declared_sha: str | None, declared_bytes: int | None = None) -> None:
    """Compare a committed text blob against manifest sha256/bytes.

    The p49 bundles were produced on Windows and some manifests hash the
    CRLF working-tree bytes, while git stores the same logical text LF-normalized
    (``git show`` yields the LF blob).  Try the EOL variants before failing.
    Only an exact match on the logical text is accepted; any CRLF-only match is
    recorded as an EOL reconciliation warning, never as a silent pass.
    """
    variants: list[tuple[str, bytes]] = [("committed", blob)]
    if b"\r\n" not in blob and b"\n" in blob:
        variants.append(("crlf_working_tree", blob.replace(b"\n", b"\r\n")))
    if b"\r\n" in blob:
        variants.append(("lf_normalized", blob.replace(b"\r\n", b"\n")))
    sha_form = None
    if declared_sha is not None:
        actual = sha256_bytes(blob)
        if declared_sha != actual:
            for form, data in variants[1:]:
                if sha256_bytes(data) == declared_sha:
                    sha_form = form
                    break
            if sha_form is None:
                problems.append(
                    f"{label}: sha256 {actual} != declared {declared_sha} "
                    f"(also no LF/CRLF reconciliation; bytes {len(blob)} vs declared {declared_bytes})")
                return
        else:
            sha_form = "committed"
    bytes_form = None
    if declared_bytes is not None:
        if declared_bytes == len(blob):
            bytes_form = "committed"
        else:
            for form, data in variants[1:]:
                if len(data) == declared_bytes:
                    bytes_form = form
                    break
            if bytes_form is None:
                problems.append(
                    f"{label}: bytes {len(blob)} != declared {declared_bytes} "
                    f"(no LF/CRLF form matches; variants={[len(d) for _, d in variants]})")
                return
            bytes_form = bytes_form if bytes_form != "committed" else "committed"
    if sha_form not in (None, "committed") or bytes_form not in (None, "committed"):
        eol_events.append({
            "label": label, "sha_form": sha_form, "bytes_form": bytes_form,
            "committed_bytes": len(blob), "declared_bytes": declared_bytes,
        })


def eol_warning(eol_events: list[dict]) -> str | None:
    if not eol_events:
        return None
    shas = Counter(e.get("sha_form") for e in eol_events if e.get("sha_form"))
    bytes_forms = Counter(e.get("bytes_form") for e in eol_events if e.get("bytes_form"))
    return (f"EOL reconciliation: {len(eol_events)} committed text blob(s) LF-normalized by git while "
            f"manifest digests describe working-tree bytes (sha forms {dict(shas)}, bytes forms "
            f"{dict(bytes_forms)}); logical content identical after LF/CRLF normalization")


def decode_b64_shot(problems: list[str], eol_events: list[dict], tree, b64_path: str,
                    expect_sha: str | None, expect_bytes: int | None,
                    expect_b64_sha: str | None = None, expect_b64_bytes: int | None = None,
                    sidecar: str | None = None) -> tuple[bytes | None, str | None]:
    """Decode one .png.b64 and run all format/hash/size checks. Returns (png bytes, sha)."""
    try:
        text = tree.read(b64_path)
    except FileNotFoundError as ex:
        problems.append(f"missing b64 file: {ex}")
        return None, None
    if expect_b64_sha is not None or expect_b64_bytes is not None:
        reconcile_text_digest(problems, eol_events, f"{b64_path} text", text,
                              expect_b64_sha, expect_b64_bytes)
    try:
        ascii_text = text.decode("ascii")
    except UnicodeDecodeError:
        problems.append(f"{b64_path}: b64 file is not ASCII text")
        return None, None
    try:
        blob = base64.b64decode("".join(ascii_text.split()), validate=True)
    except Exception as ex:
        problems.append(f"{b64_path}: base64 decode failed: {ex}")
        return None, None
    sha = sha256_bytes(blob)
    if expect_sha is not None and sha != expect_sha:
        problems.append(f"{b64_path}: decoded PNG sha {sha} != declared {expect_sha}")
    if expect_bytes is not None and len(blob) != expect_bytes:
        problems.append(f"{b64_path}: decoded PNG bytes {len(blob)} != declared {expect_bytes}")
    if len(blob) > MAX_PNG_BYTES:
        problems.append(f"{b64_path}: decoded PNG {len(blob)} B exceeds 1 MiB ({MAX_PNG_BYTES})")
    if sidecar:
        try:
            side = tree.read(sidecar).decode("ascii", "replace").split()
        except FileNotFoundError:
            problems.append(f"{b64_path}: missing sidecar {sidecar}")
        else:
            if not side or side[0] != sha:
                problems.append(f"{b64_path}: sidecar {sidecar} sha {side[:1]} != decoded {sha}")
    return blob, sha


def decode_and_signature(problems: list[str], label: str, blob: bytes,
                         refs: dict) -> tuple[list[int] | None, dict | None]:
    try:
        w, h, rgb = decode_png_rgb(blob)
    except Exception as ex:
        problems.append(f"{label}: PNG decode failed: {ex}")
        return None, None
    if (w, h) != (WIDTH, HEIGHT):
        problems.append(f"{label}: PNG dims {w}x{h} != {WIDTH}x{HEIGHT}")
        return None, None
    sig = block_luma_sig(rgb, w, h)
    stats = frame_stats(rgb, sig)
    return sig, {"width": w, "height": h, "stats": stats, "rgb": rgb}


def sampled_frame_stats(rgb: bytes, step: int = 2) -> dict:
    """Per-pixel luma stats on a subsampled grid.

    Uses the integer Rec.601 approximation ``(77*R + 150*G + 29*B) >> 8``
    (truncated) that the capture producers use, so recomputed values match
    their declared stats exactly (verified on a26/a51).
    """
    vals: list[int] = []
    for y in range(0, HEIGHT, step):
        base = y * WIDTH * 3
        for x in range(0, WIDTH, step):
            o = base + x * 3
            vals.append((77 * rgb[o] + 150 * rgb[o + 1] + 29 * rgb[o + 2]) >> 8)
    n = len(vals)
    mean = sum(vals) / n
    var = sum((v - mean) ** 2 for v in vals) / n
    lit = sum(1 for v in vals if v > 24) / n
    return {"mean_luma": mean, "std_luma": var ** 0.5, "lit_ratio": lit,
            "sample_step": step, "samples": n}


def pillow_luma_stats(rgb: bytes) -> dict:
    """Full-frame Pillow ``Image.convert("L")`` luma stats.

    Pillow converts RGB to 8-bit L with the rounded fixed-point Rec.601
    weights ``(19595*R + 38470*G + 7471*B + 0x8000) >> 16``; the agent-53
    producer declares ``mean_luma = round(mean(L), 3)`` and
    ``nonblack_ratio = round(mean(L > 12), 4)``.  Verified to reproduce all
    declared agent-53 curated stats exactly.
    """
    n = len(rgb) // 3
    if n == 0:
        return {"mean_luma": 0.0, "nonblack_ratio": 0.0, "nonblack_threshold": 12}
    total = 0
    lit = 0
    for i in range(0, n * 3, 3):
        v = (19595 * rgb[i] + 38470 * rgb[i + 1] + 7471 * rgb[i + 2] + 0x8000) >> 16
        total += v
        if v > 12:
            lit += 1
    return {
        "mean_luma": round(total / n, 3),
        "nonblack_ratio": round(lit / n, 4),
        "nonblack_threshold": 12,
    }


def compare_stats(warnings: list[str], label: str, declared: dict | None, computed: dict,
                  rgb: bytes | None = None) -> None:
    if not isinstance(declared, dict):
        return
    step = declared.get("sample_step")
    step = int(step) if isinstance(step, int) and step > 0 else 2
    if rgb is not None and any(k in declared for k in ("mean_luma", "std_luma", "lit_ratio")):
        sampled = sampled_frame_stats(rgb, step)
        for key, tol in (("mean_luma", 0.1), ("std_luma", 0.1), ("lit_ratio", 0.01)):
            if isinstance(declared.get(key), (int, float)):
                d = abs(float(declared[key]) - sampled[key])
                if d > tol:
                    warnings.append(
                        f"{label}: declared {key} {declared[key]} vs recomputed sampled "
                        f"{sampled[key]:.5f} (delta {d:.4f}, step={step})")
        return
    for key in ("mean_luma",):
        if isinstance(declared.get(key), (int, float)):
            d = abs(float(declared[key]) - computed["mean_block_luma"])
            if d > 0.05:
                warnings.append(
                    f"{label}: declared mean_luma {declared[key]} vs recomputed block mean "
                    f"{computed['mean_block_luma']} (delta {d:.3f}; sampling method may differ)")
    for key in ("lit_ratio", "nonblack_pct"):
        if isinstance(declared.get(key), (int, float)):
            target = computed["lit_ratio"] * 100 if key == "nonblack_pct" else computed["lit_ratio"]
            if abs(float(declared[key]) - target) > 0.01:
                warnings.append(f"{label}: declared {key} {declared[key]} vs recomputed {target:.5f}")


# ---------------------------------------------------------------------------
# Adapters
# ---------------------------------------------------------------------------
def audit_a51(tree, root: str, bundle_id: str, scope: str, refs: dict) -> dict:
    problems: list[str] = []
    warnings: list[str] = []
    eol_events: list[dict] = []
    rows: list[dict] = []
    man = json.loads(tree.read(f"{root}/golden_manifest.json").decode("utf-8"))
    sess = man.get("session", {})
    check_session(problems, warnings, sess, scope)
    check_text_only(problems, tree, root)

    trace_blob = tree.read(f"{root}/trace.jsonl")
    trace_sha = sha256_bytes(trace_blob)
    mt = man.get("trace", {})
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:trace.jsonl", trace_blob,
                          mt.get("sha256"), mt.get("bytes"))
    recs = parse_trace(trace_blob)
    ts = trace_summary(recs)
    if ts["record_count"] != mt.get("record_count"):
        problems.append(f"trace record count {ts['record_count']} != manifest {mt.get('record_count')}")
    if not ts["seq_contiguous"]:
        problems.append("trace seq is not contiguous 1..N")
    if not ts["timestamps_sorted"]:
        problems.append("trace timestamps are not non-decreasing")
    if not ts["all_inputs_sendinput"]:
        problems.append(f"non-SendInput or missing inputs: modes={ts['input_modes']}")
    if mt.get("input_count") is not None and ts["input_count"] != mt.get("input_count"):
        problems.append(f"input count {ts['input_count']} != manifest {mt.get('input_count')}")
    by_seq = {r.get("seq"): r for r in recs}
    # remove bulky records from summary output
    ts_out = {k: v for k, v in ts.items() if k != "input_records"}

    entries = man.get("curated_screenshots", [])
    if len(entries) < 6:
        problems.append(f"curated screenshots {len(entries)} < 6")
    if man.get("curated_shot_count") is not None and man.get("curated_shot_count") != len(entries):
        problems.append(f"curated_shot_count {man.get('curated_shot_count')} != {len(entries)}")

    seen_sha: set[str] = set()
    max_bytes = 0
    total_bytes = 0
    for e in entries:
        rel = e.get("file", "")
        label = f"{bundle_id}:{rel}"
        sidecar = f"{root}/shots/{e.get('png_name', '')}.sha256"
        blob, sha = decode_b64_shot(problems, eol_events, tree, f"{root}/{rel}", e.get("sha256"),
                                    e.get("bytes"), e.get("b64_sha256"), e.get("b64_bytes"), sidecar)
        sig = None
        trace_ok = False
        if blob is not None:
            max_bytes = max(max_bytes, len(blob))
            total_bytes += len(blob)
            if sha in seen_sha:
                problems.append(f"{label}: duplicate PNG sha256")
            seen_sha.add(sha)
            sig, info = decode_and_signature(problems, label, blob, refs)
            if info:
                compare_stats(warnings, label, e.get("stats"), info["stats"], info["rgb"])
            rec = by_seq.get(e.get("trace_seq"))
            if not isinstance(rec, dict) or rec.get("type") != "screenshot":
                problems.append(f"{label}: no screenshot trace record at seq {e.get('trace_seq')}")
            else:
                checks = {
                    "png_sha256": rec.get("png_sha256") == sha,
                    "png_bytes": rec.get("png_bytes") == len(blob),
                    "width": rec.get("width") == e.get("width"),
                    "height": rec.get("height") == e.get("height"),
                    "frame_sha256": rec.get("frame_sha256") == e.get("frame_sha256"),
                    "file": Path(str(rec.get("file", ""))).name == e.get("png_name"),
                }
                for k, ok in checks.items():
                    if not ok:
                        problems.append(f"{label}: trace screenshot {k} mismatch at seq {e.get('trace_seq')}")
                trace_ok = all(checks.values())

        declared_ref = e.get("golden_reference_file") or None
        declared_b4 = e.get("golden_reference_score_measured")
        measured = None
        if sig is not None and refs:
            if declared_ref and declared_ref in refs:
                measured = round(b4_diff(sig, refs[declared_ref]["sig"]), 6)
                if isinstance(declared_b4, (int, float)) and abs(measured - declared_b4) > 0.002:
                    problems.append(
                        f"{label}: declared golden score {declared_b4} != recomputed {measured} "
                        f"vs {declared_ref}")
                if e.get("golden_reference_match") and measured > 0.20:
                    problems.append(f"{label}: declared golden match but recomputed b4 {measured} > 0.20")
            elif declared_ref:
                warnings.append(f"{label}: declared golden ref {declared_ref} not in refs dataset")
        near_name, near_b4 = (nearest_ref(sig, refs) if sig is not None else (None, None))
        if sig is not None and declared_ref and near_name and declared_ref != near_name:
            warnings.append(
                f"{label}: declared golden ref {declared_ref} (recomputed b4 {measured}) but "
                f"independently nearest ref is {near_name} (b4 {near_b4})")
        rows.append(make_row(
            bundle_id, scope, row_id=f"order={e.get('order')} stage={e.get('stage')}",
            stage=e.get("stage"), state=e.get("state"), tag=e.get("tag"),
            file=rel, decoded=blob is not None, evidence_level="pixel" if blob is not None else "metadata",
            png_sha256=sha, png_bytes=len(blob) if blob is not None else None,
            width=e.get("width"), height=e.get("height"), trace_seq=e.get("trace_seq"),
            trace_ok=trace_ok if blob is not None else None,
            golden_ref_declared=declared_ref,
            golden_b4_declared=declared_b4 if isinstance(declared_b4, (int, float)) else None,
            golden_b4_measured=measured, nearest_ref_name=near_name, nearest_b4=near_b4,
            sig=sig,
            extra={"segment": e.get("segment"), "categories_declared_scope": scope},
        ))

    env = None
    if tree.list(f"{root}") and f"{root}/env.json" in tree.list(f"{root}"):
        env = json.loads(tree.read(f"{root}/env.json").decode("utf-8"))

    session_out = {
        "host": sess.get("host"), "exe_sha256": sess.get("exe_sha256"),
        "game_args": sess.get("game_args"), "captured_utc": sess.get("captured_utc"),
        "raw_shot_count": sess.get("raw_shot_count"), "raw_input_count": sess.get("raw_input_count"),
        "raw_record_count": sess.get("raw_record_count"),
        "env_exe_sha256": (env or {}).get("exe_sha256"),
    }
    if env is not None and env.get("exe_sha256") and env.get("exe_sha256") != sess.get("exe_sha256"):
        problems.append("env.json exe_sha256 != manifest session exe_sha256")
    eol_msg = eol_warning(eol_events)
    if eol_msg:
        warnings.append(eol_msg)

    return {
        "id": bundle_id, "adapter": "a51", "root": root, "scope": scope,
        "pixel_level": True,
        "problems": problems, "warnings": warnings,
        "eol_reconciliation": eol_events,
        "session": session_out,
        "trace": ts_out,
        "counts": {
            "rows_total": len(rows), "rows_decoded": sum(1 for r in rows if r["decoded"]),
            "distinct_states": len({r["state"] for r in rows if r["state"]}),
            "golden_backed_rows": sum(1 for r in rows if r["golden_backed"]),
            "max_png_bytes": max_bytes, "total_png_bytes": total_bytes,
        },
        "rows": rows,
    }


def audit_a21(tree, root: str, bundle_id: str, scope: str, refs: dict) -> dict:
    problems: list[str] = []
    warnings: list[str] = []
    eol_events: list[dict] = []
    rows: list[dict] = []
    man = json.loads(tree.read(f"{root}/manifest.json").decode("utf-8"))
    sess = man.get("session", {})
    check_session(problems, warnings, sess, scope)
    check_text_only(problems, tree, root)

    trace_blob = tree.read(f"{root}/trace.jsonl")
    trace_sha = sha256_bytes(trace_blob)
    mt = man.get("trace", {})
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:trace.jsonl", trace_blob,
                          mt.get("sha256"), mt.get("bytes"))
    recs = parse_trace(trace_blob)
    ts = trace_summary(recs)
    if ts["record_count"] != mt.get("record_count"):
        problems.append(f"trace record count {ts['record_count']} != manifest {mt.get('record_count')}")
    if not ts["seq_contiguous"]:
        problems.append("trace seq is not contiguous 1..N")
    if not ts["timestamps_sorted"]:
        problems.append("trace timestamps are not non-decreasing")
    if not ts["all_inputs_sendinput"]:
        problems.append(f"non-SendInput or missing inputs: modes={ts['input_modes']}")
    if mt.get("input_count") is not None and ts["input_count"] != mt.get("input_count"):
        problems.append(f"input count {ts['input_count']} != manifest {mt.get('input_count')}")
    if mt.get("record_type_counts") and dict(sorted(mt["record_type_counts"].items())) != ts["type_counts"]:
        problems.append("trace record_type_counts != manifest")
    # manifest ``stages[].trace_seq`` is the 1-based shot ordinal (matching the
    # filename prefix), not the trace JSONL record seq; join by screenshot filename.
    shots_by_name: dict[str, dict] = {}
    for r in recs:
        if r.get("type") == "screenshot":
            name = Path(str(r.get("file", ""))).name
            if name in shots_by_name:
                problems.append(f"{bundle_id}: duplicate screenshot filename in trace: {name}")
            shots_by_name[name] = r
    ts_out = {k: v for k, v in ts.items() if k != "input_records"}

    stages = man.get("stages", [])
    b64_rows = man.get("b64_shots", [])
    decoded_by_source: dict[str, dict] = {}
    max_bytes = 0
    total_bytes = 0
    seen_sha: set[str] = set()

    for b in b64_rows:
        b64_file = b.get("b64_file", "")
        label = f"{bundle_id}:{b64_file}"
        sidecar = f"{root}/{b64_file[:-4]}.sha256" if b64_file.endswith(".b64") else None
        blob, sha = decode_b64_shot(problems, eol_events, tree, f"{root}/{b64_file}",
                                    b.get("png_sha256"), b.get("png_bytes"), None, None, sidecar)
        sig = None
        if blob is not None:
            max_bytes = max(max_bytes, len(blob))
            total_bytes += len(blob)
            if sha in seen_sha:
                problems.append(f"{label}: duplicate PNG sha256")
            seen_sha.add(sha)
            sig, info = decode_and_signature(problems, label, blob, refs)
            decoded_by_source[b.get("source_file", "")] = {"b64": b, "sha": sha, "bytes": len(blob),
                                                           "sig": sig, "info": info}

    stages_by_file = {s.get("file"): s for s in stages}
    for src, dec in decoded_by_source.items():
        st = stages_by_file.get(src)
        if st is None:
            problems.append(f"{bundle_id}: b64 shot {src} has no matching stage row")
            continue
        if st.get("sha256") != dec["sha"]:
            problems.append(f"{bundle_id}:{src}: stage sha {st.get('sha256')} != decoded {dec['sha']}")
        if st.get("bytes") != dec["bytes"]:
            problems.append(f"{bundle_id}:{src}: stage bytes {st.get('bytes')} != decoded {dec['bytes']}")
    if len(decoded_by_source) != len(b64_rows):
        problems.append(f"{bundle_id}: duplicate source_file in b64_shots ({len(b64_rows)} rows, "
                        f"{len(decoded_by_source)} distinct)")

    for st in stages:
        src = st.get("file", "")
        label = f"{bundle_id}:{src}"
        fname = Path(src).name
        rec = shots_by_name.get(fname)
        trace_ok = False
        if rec is None:
            problems.append(f"{label}: no screenshot trace record for {fname}")
        else:
            checks = {
                "png_sha256": rec.get("png_sha256") == st.get("sha256"),
                "png_bytes": rec.get("png_bytes") == st.get("bytes"),
                "width": rec.get("width") == st.get("width"),
                "height": rec.get("height") == st.get("height"),
                "frame_sha256": rec.get("frame_sha256") == st.get("frame_sha256"),
                "file": Path(str(rec.get("file", ""))).name == fname,
            }
            for k, ok in checks.items():
                if not ok:
                    problems.append(
                        f"{label}: trace screenshot {k} mismatch at trace seq {rec.get('seq')} "
                        f"(shot index {st.get('trace_seq')})")
            trace_ok = all(checks.values())
        dec = decoded_by_source.get(src)
        sig = dec["sig"] if dec else None
        if dec and dec.get("info"):
            compare_stats(warnings, label, st.get("stats"), dec["info"]["stats"], dec["info"]["rgb"])
        declared_ref = st.get("golden_ref") or None
        declared_b4 = st.get("driver_score")
        if declared_ref and not isinstance(declared_b4, (int, float)):
            declared_b4 = None
        measured = None
        if sig is not None and refs and declared_ref:
            if declared_ref in refs:
                measured = round(b4_diff(sig, refs[declared_ref]["sig"]), 6)
                if declared_b4 is not None and abs(measured - declared_b4) > 0.002:
                    problems.append(f"{label}: declared driver_score {declared_b4} != recomputed {measured}")
            else:
                warnings.append(f"{label}: declared golden ref {declared_ref} not in refs dataset")
        near_name, near_b4 = (nearest_ref(sig, refs) if sig is not None else (None, None))
        if sig is None:
            # No committed PNG bytes for this stage: keep declared metadata visible,
            # but do not count it as independently golden-backed.
            near_name, near_b4 = None, None
        elif declared_ref and near_name and declared_ref != near_name:
            warnings.append(
                f"{label}: declared golden ref {declared_ref} (recomputed b4 {measured}) but "
                f"independently nearest ref is {near_name} (b4 {near_b4})")
        extra = {
            "segment": st.get("segment"),
            "manifest_shot_index": st.get("trace_seq"),
            "screenshot_record_seq": rec.get("seq") if rec else None,
            "b64_file": dec["b64"].get("b64_file") if dec else None,
        }
        if dec is None:
            extra["declared_golden_ref"] = declared_ref
            extra["declared_driver_score"] = declared_b4 if isinstance(declared_b4, (int, float)) else None
        rows.append(make_row(
            bundle_id, scope, row_id=f"stage={st.get('stage')}",
            stage=st.get("stage"), state=st.get("state"), tag=st.get("stage"),
            file=src, decoded=dec is not None,
            evidence_level="pixel" if dec is not None else "metadata",
            png_sha256=dec["sha"] if dec else st.get("sha256"),
            png_bytes=dec["bytes"] if dec else st.get("bytes"),
            width=st.get("width"), height=st.get("height"),
            trace_seq=rec.get("seq") if rec else None, trace_ok=trace_ok,
            golden_ref_declared=declared_ref if dec is not None else None,
            golden_b4_declared=declared_b4 if (dec is not None and declared_ref) else None,
            golden_b4_measured=measured,
            nearest_ref_name=near_name, nearest_b4=near_b4, sig=sig,
            extra=extra,
        ))

    # manifest self-consistency
    cov = man.get("coverage", {})
    counts = man.get("counts", {})
    if counts.get("stages_curated") not in (None, len(stages)):
        problems.append(f"manifest counts.stages_curated {counts.get('stages_curated')} != {len(stages)}")
    if counts.get("b64_shots") not in (None, len(b64_rows)):
        problems.append(f"manifest counts.b64_shots {counts.get('b64_shots')} != {len(b64_rows)}")
    if counts.get("distinct_states") not in (None, len({s.get("state") for s in stages})):
        problems.append(f"manifest counts.distinct_states {counts.get('distinct_states')} != "
                        f"{len({s.get('state') for s in stages})}")
    if counts.get("distinct_frame_sha256") not in (None, len({s.get("frame_sha256") for s in stages})):
        problems.append(f"manifest counts.distinct_frame_sha256 "
                        f"{counts.get('distinct_frame_sha256')} != {len({s.get('frame_sha256') for s in stages})}")
    stage_bytes = sum(s.get("bytes") or 0 for s in stages)
    if counts.get("curated_total_png_bytes") not in (None, stage_bytes):
        problems.append(f"manifest counts.curated_total_png_bytes "
                        f"{counts.get('curated_total_png_bytes')} != {stage_bytes}")
    if counts.get("stages_matched") is not None:
        declared_matched = [s.get("stage") for s in stages
                            if s.get("golden_ref") and s.get("driver_match") is True]
        pixel_matched = [r["stage"] for r in rows
                         if r["evidence_level"] == "pixel" and r["golden_backed"]]
        metadata_matched = [r["stage"] for r in rows
                            if r["evidence_level"] != "pixel"
                            and r.get("declared_golden_ref")
                            and isinstance(r.get("declared_driver_score"), (int, float))]
        if len(declared_matched) != counts.get("stages_matched"):
            problems.append(f"manifest stages_matched {counts.get('stages_matched')} != stages "
                            f"with golden_ref+driver_match {len(declared_matched)}")
        if len(pixel_matched) != counts.get("stages_matched"):
            warnings.append(
                f"manifest stages_matched={counts.get('stages_matched')} counts all golden-matched "
                f"stages in metadata; only {len(pixel_matched)} of {counts.get('stages_matched')} have "
                f"committed PNG bytes decoded and independently golden-backed "
                f"({', '.join(pixel_matched)}); metadata-only golden stages without committed PNGs: "
                f"{', '.join(metadata_matched) or 'none'}")

    session_out = {
        "host": sess.get("host"), "exe_sha256": sess.get("exe_sha256"),
        "game_args": sess.get("game_args"), "captured_utc": sess.get("captured_utc"),
    }
    eol_msg = eol_warning(eol_events)
    if eol_msg:
        warnings.append(eol_msg)
    return {
        "id": bundle_id, "adapter": "a21", "root": root, "scope": scope,
        "pixel_level": True,
        "problems": problems, "warnings": warnings,
        "eol_reconciliation": eol_events,
        "session": session_out,
        "trace": ts_out,
        "counts": {
            "rows_total": len(rows), "rows_decoded": sum(1 for r in rows if r["decoded"]),
            "distinct_states": len({r["state"] for r in rows if r["state"]}),
            "golden_backed_rows": sum(1 for r in rows if r["golden_backed"]),
            "max_png_bytes": max_bytes, "total_png_bytes": total_bytes,
            "manifest_declared_coverage": cov.get("validated_categories", cov.get("covered_categories")),
        },
        "rows": rows,
    }


def audit_a19(tree, root: str, bundle_id: str, scope: str, refs: dict) -> dict:
    problems: list[str] = []
    warnings: list[str] = []
    eol_events: list[dict] = []
    rows: list[dict] = []
    man = json.loads(tree.read(f"{root}/manifest.json").decode("utf-8"))
    sess = man.get("session", {})
    check_session(problems, warnings, {
        "exe_sha256": sess.get("exe_sha256"), "game_args": sess.get("game_args"),
        "captured_utc": man.get("created_utc"),
    }, scope)
    if sess.get("fresh_userdata") is not True:
        problems.append("session: fresh_userdata is not true")
    check_text_only(problems, tree, root)

    files = man.get("files", {})
    trace_blob = tree.read(f"{root}/trace.jsonl")
    trace_sha = sha256_bytes(trace_blob)
    ft = files.get("trace", {})
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:trace.jsonl", trace_blob,
                          ft.get("sha256"), ft.get("bytes"))
    recs = parse_trace(trace_blob)
    ts = trace_summary(recs)
    if ts["record_count"] != ft.get("record_count"):
        problems.append(f"trace record count {ts['record_count']} != manifest {ft.get('record_count')}")
    if not ts["seq_contiguous"]:
        problems.append("trace seq is not contiguous 1..N")
    if not ts["timestamps_sorted"]:
        problems.append("trace timestamps are not non-decreasing")
    if not ts["all_inputs_sendinput"]:
        problems.append(f"non-SendInput or missing inputs: modes={ts['input_modes']}")
    summary = man.get("summary", {})
    if summary.get("trace_types") and dict(sorted(summary["trace_types"].items())) != ts["type_counts"]:
        problems.append("trace type counts != manifest summary.trace_types")
    if summary.get("trace_records") not in (None, ts["record_count"]):
        problems.append(f"trace records {ts['record_count']} != summary {summary.get('trace_records')}")
    if summary.get("input_records") is not None and summary.get("input_records") != ts["input_count"]:
        problems.append(f"input records {ts['input_count']} != summary {summary.get('input_records')}")
    by_seq = {r.get("seq"): r for r in recs}
    ts_out = {k: v for k, v in ts.items() if k != "input_records"}

    screens = man.get("screens", [])
    if len(screens) < 6:
        problems.append(f"screens {len(screens)} < 6")
    seen_sha: set[str] = set()
    max_bytes = 0
    total_bytes = 0
    for e in screens:
        rel = e.get("stored_as") or (e.get("file", "") + ".b64")
        label = f"{bundle_id}:{rel}"
        blob, sha = decode_b64_shot(problems, eol_events, tree, f"{root}/{rel}", e.get("sha256"),
                                    e.get("bytes"), None, None, f"{root}/{e.get('sha256_file', '')}")
        sig = None
        trace_ok = False
        if blob is not None:
            max_bytes = max(max_bytes, len(blob))
            total_bytes += len(blob)
            if sha in seen_sha:
                problems.append(f"{label}: duplicate PNG sha256")
            seen_sha.add(sha)
            sig, info = decode_and_signature(problems, label, blob, refs)
            if info:
                compare_stats(warnings, label, e.get("stats"), info["stats"], info["rgb"])
            rec = by_seq.get(e.get("seq"))
            if not isinstance(rec, dict) or rec.get("type") != "screenshot":
                problems.append(f"{label}: no screenshot trace record at seq {e.get('seq')}")
            else:
                checks = {
                    "png_sha256": rec.get("png_sha256") == sha,
                    "width": rec.get("width") == e.get("width"),
                    "height": rec.get("height") == e.get("height"),
                }
                if rec.get("png_bytes") is not None:
                    checks["png_bytes"] = rec.get("png_bytes") == len(blob)
                for k, ok in checks.items():
                    if not ok:
                        problems.append(f"{label}: trace screenshot {k} mismatch at seq {e.get('seq')}")
                trace_ok = all(checks.values())
        near_name, near_b4 = (nearest_ref(sig, refs) if sig is not None else (None, None))
        rows.append(make_row(
            bundle_id, scope, row_id=f"index={e.get('index')} state={e.get('state')}",
            stage=e.get("name"), state=e.get("state"), tag=e.get("tag"),
            file=rel, decoded=blob is not None, evidence_level="pixel" if blob is not None else "metadata",
            png_sha256=sha, png_bytes=len(blob) if blob is not None else None,
            width=e.get("width"), height=e.get("height"), trace_seq=e.get("seq"),
            trace_ok=trace_ok if blob is not None else None,
            golden_ref_declared=None, golden_b4_declared=None, golden_b4_measured=None,
            nearest_ref_name=near_name, nearest_b4=near_b4, sig=sig,
            extra={"capture_method": e.get("capture_method"), "note": e.get("note")},
        ))

    session_out = {
        "host": sess.get("host"), "exe_sha256": sess.get("exe_sha256"),
        "game_args": sess.get("game_args"), "captured_utc": man.get("created_utc"),
        "fresh_userdata": sess.get("fresh_userdata"), "screen": sess.get("screen"),
        "capture_method": sess.get("capture_method"),
    }
    eol_msg = eol_warning(eol_events)
    if eol_msg:
        warnings.append(eol_msg)
    return {
        "id": bundle_id, "adapter": "a19", "root": root, "scope": scope,
        "pixel_level": True,
        "problems": problems, "warnings": warnings,
        "eol_reconciliation": eol_events,
        "session": session_out,
        "trace": ts_out,
        "counts": {
            "rows_total": len(rows), "rows_decoded": sum(1 for r in rows if r["decoded"]),
            "distinct_states": len({r["state"] for r in rows if r["state"]}),
            "golden_backed_rows": sum(1 for r in rows if r["golden_backed"]),
            "max_png_bytes": max_bytes, "total_png_bytes": total_bytes,
        },
        "rows": rows,
    }


def audit_a33(tree, root: str, bundle_id: str, scope: str, refs: dict) -> dict:
    """Agent-33 run1 committed only derived evidence (no PNG bytes): audit the
    summary, trace, shot hash list, anchor table and the 14 inflated anchor
    signatures against the 32 reference signatures."""
    problems: list[str] = []
    warnings: list[str] = []
    rows: list[dict] = []
    pre = f"{root}/run1"
    summary = json.loads(tree.read(f"{pre}/summary.json").decode("utf-8"))
    trace_blob = tree.read(f"{pre}/trace.jsonl")
    trace_sha = sha256_bytes(trace_blob)
    if trace_sha != summary.get("source_trace_sha256"):
        problems.append(f"trace.jsonl sha {trace_sha} != summary source_trace_sha256 "
                        f"{summary.get('source_trace_sha256')}")
    recs = parse_trace(trace_blob)
    ts = trace_summary(recs)
    if ts["record_count"] != summary.get("source_trace_records"):
        problems.append(f"trace records {ts['record_count']} != summary {summary.get('source_trace_records')}")
    if not ts["seq_contiguous"]:
        problems.append("trace seq is not contiguous 1..N")
    if not ts["timestamps_sorted"]:
        problems.append("trace timestamps are not non-decreasing")
    if not ts["all_inputs_sendinput"]:
        problems.append(f"non-SendInput or missing inputs: modes={ts['input_modes']}")
    if ts["input_count"] != summary.get("input_count"):
        problems.append(f"input count {ts['input_count']} != summary {summary.get('input_count')}")
    if summary.get("all_inputs_sendinput") is not True:
        problems.append("summary all_inputs_sendinput is not true")
    actions = ts["input_actions"]
    click_count = actions.get("click", 0) + actions.get("mouse", 0)
    key_count = actions.get("key", 0)
    hold_count = actions.get("hold", 0)
    for name, actual, declared in (
        ("click_count", click_count, summary.get("click_count")),
        ("key_event_count", key_count, summary.get("key_event_count")),
        ("hold_event_count", hold_count, summary.get("hold_event_count")),
    ):
        if declared is not None and actual != declared:
            problems.append(f"trace {name} {actual} != summary {declared}")
    ts_out = {k: v for k, v in ts.items() if k != "input_records"}

    # session_start trace record must pin the shipping exe and WARP args
    starts = [r for r in recs if r.get("type") == "session_start"]
    if not starts:
        problems.append("no session_start record in trace")
    else:
        check_session(problems, warnings, {
            "exe_sha256": starts[0].get("exe_sha256"), "game_args": starts[0].get("game_args"),
        }, scope)

    # shots.sha256 must list exactly the 112 summary shots with matching hashes
    sha_blob = tree.read(f"{pre}/shots.sha256")
    sha_map: dict[str, str] = {}
    for i, line in enumerate(sha_blob.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or len(parts[0]) != 64:
            problems.append(f"shots.sha256 line {i} malformed")
            continue
        sha_map[parts[1].strip()] = parts[0]
    shots = summary.get("shots", [])
    if len(shots) != summary.get("shot_count"):
        problems.append(f"summary shots {len(shots)} != shot_count {summary.get('shot_count')}")
    if len(sha_map) != len(shots):
        problems.append(f"shots.sha256 lines {len(sha_map)} != summary shots {len(shots)}")
    for sh in shots:
        if sha_map.get(sh.get("file")) != sh.get("png_sha256"):
            problems.append(f"shots.sha256 mismatch for {sh.get('file')}")
        if len(str(sh.get("png_sha256", ""))) != 64:
            problems.append(f"bad png_sha256 for {sh.get('file')}")

    shots_by_file = {s.get("file"): s for s in shots}
    anchor_sigs = summary.get("anchor_shot_sigs", {})
    decoded_sig: dict[str, list[int]] = {}

    for fpath, ent in sorted(anchor_sigs.items()):
        label = f"{bundle_id}:{fpath}"
        sh = shots_by_file.get(fpath)
        if sh is None:
            problems.append(f"{label}: anchor sig for unknown shot")
            continue
        try:
            raw = zlib.decompress(base64.b64decode(ent["sig_zlib_b64"]))
        except Exception as ex:
            problems.append(f"{label}: cannot inflate anchor sig: {ex}")
            continue
        blocks = ent.get("sig_blocks", [])
        if len(raw) != SIG_BLOCKS[0] * SIG_BLOCKS[1] or tuple(blocks) != SIG_BLOCKS:
            problems.append(f"{label}: sig size/blocks mismatch raw={len(raw)} blocks={blocks}")
            continue
        if sha256_bytes(raw) != ent.get("sig_sha256"):
            problems.append(f"{label}: sig_sha256 mismatch")
        if sh.get("png_sha256") != ent.get("png_sha256"):
            problems.append(f"{label}: sig png_sha256 != summary shot png_sha256")
        sig = list(raw)
        decoded_sig[fpath] = sig
        if abs(round(sum(sig) / len(sig), 3) - float(sh.get("luma", -1))) > 0.01:
            warnings.append(f"{label}: shot luma {sh.get('luma')} vs sig mean {sum(sig)/len(sig):.3f}")
        if refs:
            near_name, near_b4 = nearest_ref(sig, refs)
            if sh.get("nearest") != near_name or abs(float(sh.get("nearest_score", -1)) - near_b4) > 0.002:
                problems.append(f"{label}: declared nearest {sh.get('nearest')}:{sh.get('nearest_score')} "
                                f"!= recomputed {near_name}:{near_b4}")

    anchors = summary.get("anchors", {})
    matched_refs: set[str] = set()
    for name, a in sorted(anchors.items()):
        allowed = a.get("allowed_refs") or []
        threshold = a.get("threshold")
        best_score = a.get("best_score")
        ok = a.get("ok")
        if not isinstance(best_score, (int, float)) or not isinstance(threshold, (int, float)):
            problems.append(f"anchor {name}: missing score/threshold")
            continue
        if bool(best_score <= threshold) != bool(ok):
            problems.append(f"anchor {name}: ok={ok} inconsistent with score {best_score} vs {threshold}")
        if a.get("best_ref") not in allowed:
            problems.append(f"anchor {name}: best_ref {a.get('best_ref')} not in allowed {allowed}")
        shot_file = a.get("shot_file")
        sh = shots_by_file.get(shot_file)
        if sh is None:
            problems.append(f"anchor {name}: shot_file {shot_file} missing from summary shots")
        else:
            dec = sh.get("anchor_scores", {}).get(name)
            if not (isinstance(dec, list) and len(dec) == 2):
                problems.append(f"anchor {name}: shot {shot_file} missing anchor_scores entry")
            else:
                if dec[0] != a.get("best_ref") or abs(float(dec[1]) - float(best_score)) > 1e-6:
                    problems.append(f"anchor {name}: anchor table {a.get('best_ref')}:{best_score} "
                                    f"!= shot entry {dec}")
        # recompute minimum over all shots' declared anchor scores
        candidates = [s["anchor_scores"][name][1] for s in shots
                      if isinstance(s.get("anchor_scores"), dict) and name in s["anchor_scores"]]
        if candidates and abs(min(candidates) - float(best_score)) > 1e-6:
            problems.append(f"anchor {name}: best_score {best_score} != min shot score {min(candidates)}")
        if ok:
            matched_refs.add(a.get("best_ref"))
        # if the anchor signature is committed, re-score it independently
        if shot_file in decoded_sig and refs and a.get("best_ref") in refs:
            recomputed = round(b4_diff(decoded_sig[shot_file], refs[a["best_ref"]]["sig"]), 6)
            if abs(recomputed - float(best_score)) > 0.001:
                problems.append(f"anchor {name}: recomputed sig score {recomputed} != summary {best_score}")
            if bool(recomputed <= threshold) != bool(ok):
                problems.append(f"anchor {name}: recomputed ok {recomputed <= threshold} != summary {ok}")

    distinct_refs = summary.get("distinct_anchor_refs")
    if isinstance(distinct_refs, list):
        if sorted(distinct_refs) != sorted(matched_refs):
            problems.append(f"summary distinct_anchor_refs {len(distinct_refs)} != ledger matched {len(matched_refs)}")
    declared_ok = summary.get("anchors_ok")
    if isinstance(declared_ok, list):
        actual_ok = sorted(name for name, a in anchors.items() if a.get("ok"))
        if sorted(declared_ok) != actual_ok:
            problems.append(f"summary anchors_ok {len(declared_ok)} != ledger anchor-ok {len(actual_ok)}")
    declared_failed = summary.get("anchors_failed")
    if isinstance(declared_failed, list):
        actual_failed = sorted(name for name, a in anchors.items() if not a.get("ok"))
        if sorted(declared_failed) != actual_failed:
            problems.append(f"summary anchors_failed {declared_failed} != ledger {actual_failed}")

    max_bytes = max((s.get("png_bytes", 0) for s in shots), default=0)
    if max_bytes > MAX_PNG_BYTES:
        problems.append(f"max shot bytes {max_bytes} exceeds 1 MiB")

    # rows for all 112 shots (summary-level only; anchor shots carry inflated sigs)
    for sh in shots:
        fpath = sh.get("file", "")
        sig = decoded_sig.get(fpath)
        near = sh.get("nearest")
        near_declared_b4 = sh.get("nearest_score")
        if sig is not None and refs:
            near_name, near_b4 = nearest_ref(sig, refs)
        else:
            # PNG bytes / signature are not committed for non-anchor shots; do
            # not count the summary's declared nearest score as independent evidence.
            near_name, near_b4 = None, None
        tag = sh.get("tag")
        rows.append(make_row(
            bundle_id, scope, row_id=f"index={sh.get('index')} tag={tag}",
            stage=tag, state=None, tag=tag, file=fpath, decoded=False,
            evidence_level="summary_sig" if sig is not None else "summary",
            png_sha256=sh.get("png_sha256"), png_bytes=sh.get("png_bytes"),
            width=sh.get("width"), height=sh.get("height"),
            trace_seq=None, trace_ok=None,
            nearest_ref_name=near_name, nearest_b4=near_b4, sig=sig,
            extra={"summary_nearest": near, "summary_nearest_score": near_declared_b4,
                   "summary_luma": sh.get("luma"), "summary_nonblack_pct": sh.get("nonblack_pct")},
        ))

    return {
        "id": bundle_id, "adapter": "a33", "root": root, "scope": scope,
        "pixel_level": False,
        "problems": problems, "warnings": warnings,
        "eol_reconciliation": [],
        "session": {
            "host": anchors.get("title_continue") and starts[0].get("host") if starts else None,
            "exe_sha256": starts[0].get("exe_sha256") if starts else None,
            "game_args": starts[0].get("game_args") if starts else None,
            "first_ts_utc": ts["first_ts_utc"], "last_ts_utc": ts["last_ts_utc"],
        },
        "trace": ts_out,
        "counts": {
            "rows_total": len(rows), "rows_decoded": 0,
            "rows_with_summary_sig": len(decoded_sig),
            "distinct_tags": len({r["tag"] for r in rows if r["tag"]}),
            "golden_backed_rows": sum(1 for r in rows if r["golden_backed"]),
            "max_png_bytes": max_bytes,
            "total_png_bytes": summary.get("total_raw_shot_bytes"),
            "anchor_ok": sum(1 for a in anchors.values() if a.get("ok")),
            "anchors_total": len(anchors),
            "distinct_anchor_refs": len(matched_refs),
        },
        "rows": rows,
    }


def audit_a26(tree, root: str, bundle_id: str, scope: str, refs: dict) -> dict:
    """agent-26 seeded post-round late-flow bundle (schema dgps4.agent26.p49_bundle/1)."""
    problems: list[str] = []
    warnings: list[str] = []
    eol_events: list[dict] = []
    rows: list[dict] = []
    man = json.loads(tree.read(f"{root}/manifest.json").decode("utf-8"))
    if man.get("schema") != "dgps4.agent26.p49_bundle/1":
        problems.append(f"unexpected manifest schema {man.get('schema')!r}")
    check_text_only(problems, tree, root)

    constants = man.get("constants", {})
    check_session(problems, warnings, {
        "exe_sha256": constants.get("exe_sha256"),
        "game_args": constants.get("game_args"),
        "captured_utc": man.get("created_utc"),
        "env": {"game_args": constants.get("game_args")},
    }, scope)
    env = json.loads(tree.read(f"{root}/env.json").decode("utf-8"))
    if env.get("exe_sha256") != constants.get("exe_sha256"):
        problems.append(f"env.json exe_sha256 {env.get('exe_sha256')} != manifest constants {constants.get('exe_sha256')}")
    if env.get("game_args") != constants.get("game_args"):
        problems.append("env.json game_args != manifest constants game_args")
    if env.get("exe_bytes") is not None and constants.get("exe_bytes") is not None \
            and env.get("exe_bytes") != constants.get("exe_bytes"):
        problems.append("env.json exe_bytes != manifest constants exe_bytes")

    trace_blob = tree.read(f"{root}/trace.jsonl")
    mt = man.get("trace", {})
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:trace.jsonl", trace_blob,
                          mt.get("sha256"), None)
    recs = parse_trace(trace_blob)
    ts = trace_summary(recs)
    if ts["record_count"] != mt.get("records"):
        problems.append(f"trace record count {ts['record_count']} != manifest {mt.get('records')}")
    if ts["type_counts"].get("screenshot", 0) != mt.get("screenshots"):
        problems.append(f"trace screenshot count {ts['type_counts'].get('screenshot', 0)} != manifest {mt.get('screenshots')}")
    if ts["input_count"] != mt.get("inputs"):
        problems.append(f"trace input count {ts['input_count']} != manifest {mt.get('inputs')}")
    if not ts["seq_contiguous"]:
        problems.append("trace seq is not contiguous 1..N")
    if not ts["timestamps_sorted"]:
        problems.append("trace timestamps are not non-decreasing")
    if not ts["all_inputs_sendinput"]:
        problems.append(f"non-SendInput or missing inputs: modes={ts['input_modes']}")
    starts = [r for r in recs if r.get("type") == "session_start"]
    if not starts:
        problems.append("trace has no session_start record")
    for r in starts:
        if r.get("exe_sha256") != EXPECTED_EXE_SHA256:
            problems.append(f"trace session_start exe_sha256 {r.get('exe_sha256')} != shipping exe")
        if constants.get("game_args") and r.get("game_args") != constants.get("game_args"):
            problems.append(f"trace session_start game_args {r.get('game_args')!r} != manifest constants")
    ts_out = {k: v for k, v in ts.items() if k != "input_records"}

    # Other committed text artifacts declared by the manifest
    dl = man.get("driver_log", {})
    driver_log_blob = tree.read(f"{root}/{dl.get('file', 'driver_log.jsonl')}")
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:{dl.get('file', 'driver_log.jsonl')}",
                          driver_log_blob, dl.get("sha256"), None)
    driver_events = [json.loads(x) for x in driver_log_blob.decode("utf-8").splitlines() if x.strip()]
    if dl.get("events") is not None and len(driver_events) != dl.get("events"):
        last = driver_events[-1] if driver_events else {}
        if len(driver_events) == dl.get("events") + 1 and last.get("kind") == "driver_end":
            warnings.append(
                f"{bundle_id}: manifest driver_log.events={dl.get('events')} but committed "
                f"driver_log.jsonl has {len(driver_events)} records; the extra record is the final "
                f"driver_end event (kind=driver_end, status={last.get('status')!r}), so all preceding "
                f"events match the declared count")
        else:
            problems.append(f"driver_log events {len(driver_events)} != manifest {dl.get('events')}")

    ms = man.get("driver_state", {})
    ds_blob = tree.read(f"{root}/{ms.get('file', 'driver_state.json')}")
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:{ms.get('file', 'driver_state.json')}",
                          ds_blob, ms.get("sha256"), None)
    ds = json.loads(ds_blob.decode("utf-8"))
    if ms.get("status") is not None and ds.get("status") != ms.get("status"):
        problems.append(f"driver_state status {ds.get('status')!r} != manifest {ms.get('status')!r}")
    if isinstance(ms.get("stages"), list) and isinstance(ds.get("stages"), dict):
        if sorted(ms["stages"]) != sorted(ds["stages"]):
            problems.append("driver_state stages != manifest driver_state stages")

    mg = man.get("golden_refs", {})
    refs_path = f"{root}/{mg.get('file', 'golden_refs_p02_4x4.json')}"
    refs_blob = tree.read(refs_path)
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:{mg.get('file', 'golden_refs_p02_4x4.json')}",
                          refs_blob, mg.get("sha256"), None)
    refs26, refs26_problems, _refs26_sha = load_refs(tree, refs_path)
    problems.extend(f"{bundle_id}:bundle golden refs: {p}" for p in refs26_problems)
    if mg.get("count") is not None and len(refs26) != mg.get("count"):
        problems.append(f"bundle golden refs count {len(refs26)} != manifest {mg.get('count')}")
    if refs and set(refs26) == set(refs):
        for name in refs:
            if refs26[name]["sig"] != refs[name]["sig"]:
                problems.append(f"bundle golden ref {name} signature differs from p02 refs dataset")
    elif refs and set(refs26) != set(refs):
        problems.append(f"bundle golden refs names differ from p02 refs dataset "
                        f"(missing {sorted(set(refs) - set(refs26))}, extra {sorted(set(refs26) - set(refs))})")

    shots = man.get("shots", [])
    if man.get("curated_count") is not None and man.get("curated_count") != len(shots):
        problems.append(f"curated_count {man.get('curated_count')} != {len(shots)}")
    if man.get("curated_states") is not None:
        actual_states = len({s.get("state") for s in shots if s.get("state")})
        if man.get("curated_states") != actual_states:
            problems.append(f"curated_states {man.get('curated_states')} != distinct states {actual_states}")
    if man.get("distinct_frame_sha256") is not None:
        actual_frames = len({s.get("trace_frame_sha256") for s in shots})
        if man.get("distinct_frame_sha256") != actual_frames:
            problems.append(f"distinct_frame_sha256 {man.get('distinct_frame_sha256')} != distinct trace frames {actual_frames}")
    if man.get("max_shot_bytes") is not None:
        declared_max = max((s.get("bytes", 0) for s in shots), default=0)
        if man.get("max_shot_bytes") != declared_max:
            problems.append(f"manifest max_shot_bytes {man.get('max_shot_bytes')} != shot max {declared_max}")
    if man.get("max_shot_bytes", 0) > MAX_PNG_BYTES:
        problems.append(f"manifest max_shot_bytes {man.get('max_shot_bytes')} exceeds 1 MiB")
    if man.get("total_png_bytes") is not None:
        declared_total = sum(s.get("bytes", 0) for s in shots)
        if man.get("total_png_bytes") != declared_total:
            problems.append(f"manifest total_png_bytes {man.get('total_png_bytes')} != shot sum {declared_total}")

    shots_by_file: dict[str, dict] = {}
    for r in recs:
        if r.get("type") == "screenshot":
            name = Path(str(r.get("file", ""))).name
            if name in shots_by_file:
                problems.append(f"{bundle_id}: duplicate screenshot filename in trace: {name}")
            shots_by_file[name] = r

    seen_sha: set[str] = set()
    max_bytes = 0
    total_bytes = 0
    total_b64_bytes = 0
    for s in shots:
        rel = s.get("b64_file", "")
        label = f"{bundle_id}:{s.get('name')}:{rel}"
        sidecar = f"{root}/{s.get('sha_file', '')}"
        blob, sha = decode_b64_shot(problems, eol_events, tree, f"{root}/{rel}",
                                    s.get("sha256"), s.get("bytes"), None, s.get("b64_bytes"), sidecar)
        if sidecar and s.get("png_name"):
            try:
                side = tree.read(sidecar).decode("ascii", "replace").split()
            except FileNotFoundError:
                side = []
            if len(side) >= 2 and side[1] != s.get("png_name"):
                problems.append(f"{label}: sidecar filename {side[1]!r} != {s.get('png_name')!r}")
        if s.get("b64_file"):
            total_b64_bytes += len(tree.read(f"{root}/{rel}"))
        sig = None
        trace_ok = False
        rec = None
        if blob is not None:
            max_bytes = max(max_bytes, len(blob))
            total_bytes += len(blob)
            if sha in seen_sha:
                problems.append(f"{label}: duplicate PNG sha256")
            seen_sha.add(sha)
            sig, info = decode_and_signature(problems, label, blob, refs)
            if info:
                compare_stats(warnings, label, s.get("stats"), info["stats"], info["rgb"])
            rec = shots_by_file.get(Path(str(s.get("file", ""))).name)
            if rec is None:
                problems.append(f"{label}: no screenshot trace record for {s.get('file')}")
            else:
                checks = {
                    "png_sha256": rec.get("png_sha256") == sha,
                    "png_bytes": rec.get("png_bytes") == len(blob),
                    "width": rec.get("width") == s.get("width"),
                    "height": rec.get("height") == s.get("height"),
                    "frame_sha256": rec.get("frame_sha256") == s.get("trace_frame_sha256"),
                    "file": Path(str(rec.get("file", ""))).name == Path(str(s.get("file", ""))).name,
                    "tag": rec.get("tag") == s.get("tag"),
                    "trace_png_sha256": s.get("trace_png_sha256") == sha,
                    "raw_file": s.get("raw_file") == s.get("file"),
                }
                for k, ok in checks.items():
                    if not ok:
                        problems.append(f"{label}: trace screenshot {k} mismatch")
                trace_ok = all(checks.values())

        declared_ref = s.get("golden_reference") or None
        declared_nearest = s.get("nearest") or None
        declared_score = s.get("nearest_score")
        declared_match = s.get("match")
        measured = None
        nearest_name, nearest_b4 = (None, None)
        if sig is not None and refs:
            nearest_name, nearest_b4 = nearest_ref(sig, refs)
            if declared_nearest is not None and nearest_name != declared_nearest:
                problems.append(f"{label}: declared nearest {declared_nearest} != recomputed {nearest_name}")
            if isinstance(declared_score, (int, float)) and nearest_b4 is not None \
                    and abs(nearest_b4 - declared_score) > 0.002:
                problems.append(f"{label}: declared nearest_score {declared_score} != recomputed {nearest_b4}")
            if declared_ref:
                if declared_ref != nearest_name:
                    warnings.append(
                        f"{label}: declared golden ref {declared_ref} (nearest_score {declared_score}) "
                        f"but independently nearest ref is {nearest_name} (b4 {nearest_b4})")
                if declared_ref not in refs:
                    warnings.append(f"{label}: declared golden ref {declared_ref} not in refs dataset")
                else:
                    measured = round(b4_diff(sig, refs[declared_ref]["sig"]), 6)
                    if isinstance(declared_score, (int, float)) and abs(measured - declared_score) > 0.002:
                        problems.append(f"{label}: declared score {declared_score} != recomputed {measured} vs {declared_ref}")
                    if declared_match is True and measured > GOLDEN_BACKED_MAX_B4:
                        problems.append(f"{label}: declared golden match but recomputed b4 {measured} > {GOLDEN_BACKED_MAX_B4}")
            elif declared_match is True:
                problems.append(f"{label}: declared match true without golden_reference")

        rows.append(make_row(
            bundle_id, scope, row_id=f"order={s.get('order')} name={s.get('name')}",
            stage=s.get("name"), state=s.get("state"), tag=s.get("tag"),
            file=s.get("file"), decoded=blob is not None,
            evidence_level="pixel" if blob is not None else "metadata",
            png_sha256=sha, png_bytes=len(blob) if blob is not None else None,
            width=s.get("width"), height=s.get("height"),
            trace_seq=rec.get("seq") if rec else None, trace_ok=trace_ok if blob is not None else None,
            golden_ref_declared=declared_ref if blob is not None else None,
            golden_b4_declared=declared_score if (blob is not None and declared_ref and isinstance(declared_score, (int, float))) else None,
            golden_b4_measured=measured,
            nearest_ref_name=nearest_name, nearest_b4=nearest_b4, sig=sig,
            extra={"segment": s.get("segment"), "b64_file": rel, "description": s.get("description")},
        ))

    if man.get("total_b64_bytes") is not None and total_b64_bytes != man.get("total_b64_bytes"):
        problems.append(f"manifest total_b64_bytes {man.get('total_b64_bytes')} != actual {total_b64_bytes}")

    eol_msg = eol_warning(eol_events)
    if eol_msg:
        warnings.append(eol_msg)

    return {
        "id": bundle_id, "adapter": "a26", "root": root, "scope": scope,
        "pixel_level": True,
        "problems": problems, "warnings": warnings,
        "eol_reconciliation": eol_events,
        "session": {
            "host": env.get("host"), "exe_sha256": constants.get("exe_sha256"),
            "game_args": constants.get("game_args"), "captured_utc": env.get("captured_utc"),
            "env_exe_sha256": env.get("exe_sha256"),
        },
        "trace": ts_out,
        "counts": {
            "rows_total": len(rows), "rows_decoded": sum(1 for r in rows if r["decoded"]),
            "distinct_states": len({r["state"] for r in rows if r["state"]}),
            "golden_backed_rows": sum(1 for r in rows if r["golden_backed"]),
            "max_png_bytes": max_bytes, "total_png_bytes": total_bytes,
        },
        "rows": rows,
    }


def audit_owner37(tree, root: str, bundle_id: str, scope: str, refs: dict) -> dict:
    """Owner bundle (``dgps4.p49_bundle/1``): shots carry b64 PNGs, 16x9 luma
    grid signatures, RGB pixel hashes and stats; trace/seq linkage is by the
    shot's ``trace_seq``.  Owner manifests declare no p02 golden refs, so any
    p02 golden backing is found independently by nearest 4x4 block-luma match."""
    problems: list[str] = []
    warnings: list[str] = []
    eol_events: list[dict] = []
    rows: list[dict] = []
    man = json.loads(tree.read(f"{root}/manifest.json").decode("utf-8"))
    if man.get("schema") != "dgps4.p49_bundle/1":
        problems.append(f"schema {man.get('schema')!r} != 'dgps4.p49_bundle/1'")
    check_text_only(problems, tree, root)

    env_meta = man.get("env") or {}
    env_file = env_meta.get("file", "env.json")
    env_blob = tree.read(f"{root}/{env_file}")
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:{env_file}", env_blob,
                          env_meta.get("sha256"), env_meta.get("bytes"))
    env = json.loads(env_blob.decode("utf-8"))
    if man.get("exe_sha256") != env.get("exe_sha256"):
        problems.append(f"manifest exe_sha256 {man.get('exe_sha256')} != env {env.get('exe_sha256')}")
    if man.get("game_args") != env.get("game_args"):
        problems.append(f"manifest game_args {man.get('game_args')!r} != env {env.get('game_args')!r}")
    check_session(problems, warnings, {
        "exe_sha256": man.get("exe_sha256") or env.get("exe_sha256"),
        "game_args": man.get("game_args") or env.get("game_args"),
        "captured_utc": env.get("captured_utc"),
    }, scope)
    fresh = man.get("fresh_userdata")
    if scope == "fresh" and fresh is not True:
        problems.append("fresh-scope bundle: fresh_userdata is not true")
    if scope == "continue" and fresh is True:
        problems.append("continue-scope bundle declares fresh_userdata=true")

    sc_meta = man.get("scenario") or {}
    if sc_meta.get("file"):
        blob = tree.read(f"{root}/{sc_meta['file']}")
        reconcile_text_digest(problems, eol_events, f"{bundle_id}:{sc_meta['file']}", blob,
                              sc_meta.get("sha256"), sc_meta.get("bytes"))
        try:
            json.loads(blob.decode("utf-8"))
        except Exception as ex:
            problems.append(f"scenario.json is not valid JSON: {ex}")
    prov_meta = man.get("provenance")
    prov = None
    if isinstance(prov_meta, dict) and prov_meta.get("file"):
        blob = tree.read(f"{root}/{prov_meta['file']}")
        reconcile_text_digest(problems, eol_events, f"{bundle_id}:{prov_meta['file']}", blob,
                              prov_meta.get("sha256"), prov_meta.get("bytes"))
        try:
            prov = json.loads(blob.decode("utf-8"))
        except Exception as ex:
            problems.append(f"provenance file is not valid JSON: {ex}")
    if scope == "continue":
        if not prov:
            problems.append("continue-scope bundle has no provenance record")
        elif prov.get("kind") != "seeded_userdata" or not prov.get("saves"):
            problems.append(f"continue-scope provenance kind={prov.get('kind')!r} saves={len(prov.get('saves') or [])}")

    tr_meta = man.get("trace") or {}
    tr_file = tr_meta.get("file", "trace.jsonl")
    trace_blob = tree.read(f"{root}/{tr_file}")
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:{tr_file}", trace_blob,
                          tr_meta.get("sha256"), tr_meta.get("bytes"))
    recs = parse_trace(trace_blob)
    ts = trace_summary(recs)
    if ts["record_count"] != tr_meta.get("records"):
        problems.append(f"trace records {ts['record_count']} != manifest trace.records {tr_meta.get('records')}")
    if not ts["seq_contiguous"]:
        problems.append("trace seq is not contiguous 1..N")
    if not ts["timestamps_sorted"]:
        problems.append("trace timestamps are not non-decreasing")
    if not ts["all_inputs_sendinput"]:
        problems.append(f"non-SendInput or missing inputs: modes={ts['input_modes']}")
    trace_shots = [r for r in recs if r.get("type") == "screenshot"]
    if tr_meta.get("screenshots_in_trace") not in (None, len(trace_shots)):
        problems.append(f"trace screenshots {len(trace_shots)} != manifest "
                        f"{tr_meta.get('screenshots_in_trace')}")
    sstarts = [r for r in recs if r.get("type") == "session_start"]
    if not sstarts:
        problems.append("trace has no session_start record")
    for r in sstarts:
        if r.get("exe_sha256") != EXPECTED_EXE_SHA256:
            problems.append(f"trace session_start seq {r.get('seq')} exe_sha256 {r.get('exe_sha256')} "
                            f"!= shipping exe")
        if r.get("game_args") != man.get("game_args"):
            problems.append(f"trace session_start seq {r.get('seq')} game_args != manifest")
    run_result = man.get("run_result") or {}
    if run_result.get("records") not in (None, ts["record_count"]):
        warnings.append(f"{bundle_id}: manifest run_result.records={run_result.get('records')} != "
                        f"committed trace records {ts['record_count']} "
                        f"(trace.records={tr_meta.get('records')})")
    ts_out = {k: v for k, v in ts.items() if k != "input_records"}

    shots = man.get("shots", [])
    if man.get("shot_count") not in (None, len(shots)):
        problems.append(f"manifest shot_count {man.get('shot_count')} != {len(shots)}")
    omitted = man.get("omitted_shot_count")
    if omitted is not None and len(trace_shots) - len(shots) != omitted:
        problems.append(f"trace screenshots {len(trace_shots)} - curated {len(shots)} != "
                        f"omitted_shot_count {omitted}")
    declared_total = man.get("total_png_bytes")
    declared_max = man.get("max_png_bytes")
    if declared_total is not None and declared_total != sum(s.get("png_bytes") or 0 for s in shots):
        problems.append(f"manifest total_png_bytes {declared_total} != "
                        f"{sum(s.get('png_bytes') or 0 for s in shots)}")
    if declared_max is not None and shots and declared_max != max(s.get("png_bytes") or 0 for s in shots):
        problems.append(f"manifest max_png_bytes {declared_max} != {max(s.get('png_bytes') or 0 for s in shots)}")

    by_seq = {r.get("seq"): r for r in recs}
    seen_sha: set[str] = set()
    seen_tags: set[str] = set()
    max_bytes = 0
    total_bytes = 0
    grid_checked = 0
    grid_ok = 0
    for s in shots:
        tag = str(s.get("tag") or "")
        raw = s.get("raw_name") or f"{tag}.png"
        label = f"{bundle_id}:{raw}"
        if tag in seen_tags:
            problems.append(f"{label}: duplicate shot tag {tag!r}")
        seen_tags.add(tag)
        b64_rel = s.get("b64_file") or f"shots/{raw}.b64"
        side_rel = s.get("sha256_file") or f"shots/{raw}.sha256"
        blob, sha = decode_b64_shot(problems, eol_events, tree, f"{root}/{b64_rel}",
                                    s.get("png_sha256"), s.get("png_bytes"),
                                    s.get("b64_sha256"), s.get("b64_bytes"), f"{root}/{side_rel}")
        try:
            side_tokens = tree.read(f"{root}/{side_rel}").decode("ascii", "replace").split()
            if len(side_tokens) >= 2 and side_tokens[1].lstrip("*") != raw:
                problems.append(f"{label}: sidecar filename {side_tokens[1]} != {raw}")
        except FileNotFoundError:
            pass  # already reported by decode_b64_shot
        sig = None
        info = None
        grid_shot_ok = False
        if blob is not None:
            max_bytes = max(max_bytes, len(blob))
            total_bytes += len(blob)
            if sha in seen_sha:
                problems.append(f"{label}: duplicate PNG sha256")
            seen_sha.add(sha)
            sig, info = decode_and_signature(problems, label, blob, refs)
            if info:
                rgb = info["rgb"]
                pixel_sha = sha256_bytes(rgb)
                if s.get("pixel_sha256") and pixel_sha != s.get("pixel_sha256"):
                    problems.append(f"{label}: pixel_sha256 {s.get('pixel_sha256')} != sha256(RGB) {pixel_sha}")
                compare_stats(warnings, label, s.get("stats"), info["stats"], rgb)
                grid = grid16x9_sig(rgb)
                dsig = s.get("sig")
                grid_checked += 1
                if isinstance(dsig, list) and len(dsig) == len(grid):
                    bad = [(i, float(a), b) for i, (a, b) in enumerate(zip(dsig, grid))
                           if abs(float(a) - b) > 0.011]
                    if bad:
                        problems.append(f"{label}: declared 16x9 grid sig mismatches at {len(bad)} cells "
                                        f"(first cell {bad[0]})")
                    else:
                        grid_ok += 1
                        grid_shot_ok = True
                else:
                    problems.append(f"{label}: declared 16x9 grid sig missing/wrong length "
                                    f"({len(dsig) if isinstance(dsig, list) else type(dsig).__name__} vs {len(grid)})")

        rec = by_seq.get(s.get("trace_seq"))
        trace_ok = False
        if not isinstance(rec, dict) or rec.get("type") != "screenshot":
            problems.append(f"{label}: no screenshot trace record at trace_seq {s.get('trace_seq')}")
        else:
            checks = {
                "file": Path(str(rec.get("file", ""))).name == raw,
                "png_sha256": rec.get("png_sha256") == s.get("png_sha256"),
                "png_bytes": rec.get("png_bytes") == s.get("png_bytes"),
                "width": rec.get("width") == s.get("width"),
                "height": rec.get("height") == s.get("height"),
                "frame_sha256": rec.get("frame_sha256") == s.get("frame_sha256"),
            }
            for k, ok in checks.items():
                if not ok:
                    problems.append(f"{label}: trace screenshot {k} mismatch at seq {s.get('trace_seq')}")
            for k in ("stats", "sig"):
                if k in rec and rec[k] != s.get(k):
                    problems.append(f"{label}: trace screenshot {k} differs from manifest")
            trace_ok = all(checks.values())

        declared_ref = s.get("golden_ref") or None
        if declared_ref:
            warnings.append(f"{label}: owner shot declares golden_ref {declared_ref}; not expected in "
                            f"dgps4.p49_bundle/1 (recomputed independently)")
        near_name, near_b4 = (nearest_ref(sig, refs) if sig is not None else (None, None))
        extra = {
            "segment": None,
            "kind": man.get("kind"),
            "b64_file": b64_rel if blob is not None else None,
            "manifest_trace_seq": s.get("trace_seq"),
            "pixel_sha256_verified": bool(info and s.get("pixel_sha256") == sha256_bytes(info["rgb"])),
            "grid16x9_verified": grid_shot_ok,
        }
        rows.append(make_row(
            bundle_id, scope, row_id=f"tag={tag}",
            stage=tag, state=s.get("state"), tag=tag,
            file=f"shots/{raw}", decoded=blob is not None,
            evidence_level="pixel" if blob is not None else "metadata",
            png_sha256=sha if blob is not None else s.get("png_sha256"),
            png_bytes=len(blob) if blob is not None else s.get("png_bytes"),
            width=s.get("width"), height=s.get("height"),
            trace_seq=s.get("trace_seq"), trace_ok=trace_ok,
            nearest_ref_name=near_name, nearest_b4=near_b4, sig=sig,
            extra=extra,
        ))

    session_out = {
        "host": man.get("host") or env.get("host"),
        "exe_sha256": man.get("exe_sha256") or env.get("exe_sha256"),
        "game_args": man.get("game_args") or env.get("game_args"),
        "captured_utc": env.get("captured_utc"),
        "fresh_userdata": fresh,
        "kind": man.get("kind"),
        "provenance_kind": prov.get("kind") if prov else None,
    }
    eol_msg = eol_warning(eol_events)
    if eol_msg:
        warnings.append(eol_msg)
    return {
        "id": bundle_id, "adapter": "owner37", "root": root, "scope": scope,
        "pixel_level": True,
        "problems": problems, "warnings": warnings,
        "eol_reconciliation": eol_events,
        "session": session_out,
        "trace": ts_out,
        "counts": {
            "rows_total": len(rows), "rows_decoded": sum(1 for r in rows if r["decoded"]),
            "distinct_states": len({r["state"] for r in rows if r["state"]}),
            "golden_backed_rows": sum(1 for r in rows if r["golden_backed"]),
            "max_png_bytes": max_bytes, "total_png_bytes": total_bytes,
            "grid16x9_verified": grid_ok,
            "trace_screenshots": len(trace_shots),
            "omitted_shot_count": omitted,
        },
        "rows": rows,
    }


def audit_a17(tree, root: str, bundle_id: str, scope: str, refs: dict) -> dict:
    """Audit the agent-17 dgps4.agent17.p49_bundle/1 fresh-launch continuation.

    - 82 stage rows (all checked against the trace screenshot stream by real
      trace record seq); only the 19 stages with committed ``.png.b64`` shots
      are pixel-decoded, the other 63 stay metadata-only and never count as
      golden-backed.
    - 13 extension anchors: 11 have committed shot bytes and a declared p02
      golden ref + measured 4x4 b4 score that is independently recomputed;
      2 are explicitly pending (157/162) and must stay unbacked.
    - ``verify_result.json``'s manifest sha256 describes the CRLF working-tree
      bytes and is reconciled with an explicit EOL event.
    """
    problems: list[str] = []
    warnings: list[str] = []
    eol_events: list[dict] = []
    rows: list[dict] = []
    man_blob = tree.read(f"{root}/manifest.json")
    man = json.loads(man_blob.decode("utf-8"))
    check_text_only(problems, tree, root)

    env = json.loads(tree.read(f"{root}/env.json").decode("utf-8"))
    check_session(problems, warnings, env, scope)
    exe = man.get("exe", {})
    if exe.get("sha256") != EXPECTED_EXE_SHA256:
        problems.append(f"manifest exe.sha256 {exe.get('sha256')} != shipping exe")
    if exe.get("shipping_expected_sha256") not in (None, EXPECTED_EXE_SHA256):
        problems.append("manifest exe.shipping_expected_sha256 mismatch")
    if env.get("exe_sha256") != exe.get("sha256"):
        problems.append("env.json exe_sha256 != manifest exe.sha256")

    vr = json.loads(tree.read(f"{root}/verify_result.json").decode("utf-8"))
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:manifest.json (verify_result digest)",
                          man_blob, vr.get("manifest_sha256"), None)

    trace_blob = tree.read(f"{root}/trace.jsonl")
    recs = parse_trace(trace_blob)
    ts = trace_summary(recs)
    mts = man.get("trace_summary", {})
    if ts["record_count"] != mts.get("records"):
        problems.append(f"trace record count {ts['record_count']} != manifest {mts.get('records')}")
    if ts["type_counts"] != dict(sorted((mts.get("types") or {}).items())):
        problems.append("trace type counts != manifest trace_summary.types")
    if ts["input_count"] != mts.get("inputs"):
        problems.append(f"trace input count {ts['input_count']} != manifest {mts.get('inputs')}")
    if ts["type_counts"].get("screenshot") != mts.get("screenshots"):
        problems.append(f"trace screenshot count {ts['type_counts'].get('screenshot')} != manifest {mts.get('screenshots')}")
    if ts["first_ts_utc"] != mts.get("first_ts_utc") or ts["last_ts_utc"] != mts.get("last_ts_utc"):
        problems.append("trace first/last timestamps != manifest trace_summary")
    if not ts["seq_contiguous"]:
        problems.append("trace seq is not contiguous 1..N")
    if not ts["timestamps_sorted"]:
        problems.append("trace timestamps are not non-decreasing")
    if not ts["all_inputs_sendinput"]:
        problems.append(f"non-SendInput or missing inputs: modes={ts['input_modes']}")
    by_seq = {r.get("seq"): r for r in recs}
    ts_out = {k: v for k, v in ts.items() if k != "input_records"}

    stages = man.get("stages", [])
    counts = man.get("counts", {})
    if counts.get("stages") != len(stages):
        problems.append(f"manifest counts.stages {counts.get('stages')} != {len(stages)}")
    if counts.get("distinct_states") != len({s.get("state") for s in stages}):
        problems.append("manifest counts.distinct_states mismatch")
    stage_bytes = sum(s.get("bytes") or 0 for s in stages)
    if counts.get("curated_total_bytes") != stage_bytes:
        problems.append(f"manifest counts.curated_total_bytes {counts.get('curated_total_bytes')} != {stage_bytes}")
    if counts.get("curated_max_bytes") != max((s.get("bytes") or 0) for s in stages):
        problems.append("manifest counts.curated_max_bytes mismatch")
    golden_stages = [s for s in stages if s.get("golden_ref")]
    if counts.get("golden_anchored") != len(golden_stages):
        problems.append(f"counts.golden_anchored {counts.get('golden_anchored')} != {len(golden_stages)}")
    if counts.get("golden_b4_matches") != sum(1 for s in golden_stages if s.get("match") is True):
        problems.append("counts.golden_b4_matches != stages with match=true")

    b64_rows = man.get("b64_shots", [])
    if counts.get("b64_shots") != len(b64_rows):
        problems.append(f"counts.b64_shots {counts.get('b64_shots')} != {len(b64_rows)}")

    max_bytes = 0
    total_bytes = 0
    seen_sha: set[str] = set()
    decoded_by_stage: dict[str, dict] = {}
    for b in b64_rows:
        rel = b.get("file", "")
        label = f"{bundle_id}:{rel}"
        sidecar = f"{root}/{b.get('sha256_file', '')}" if b.get("sha256_file") else None
        blob, sha = decode_b64_shot(problems, eol_events, tree, f"{root}/{rel}",
                                    b.get("png_sha256"), b.get("png_bytes"), None, None, sidecar)
        sig = None
        rec = by_seq.get(b.get("trace_seq"))
        if not isinstance(rec, dict) or rec.get("type") != "screenshot":
            problems.append(f"{label}: no screenshot trace record at seq {b.get('trace_seq')}")
        else:
            if Path(str(rec.get("file", ""))).name != Path(str(b.get("source", ""))).name:
                problems.append(f"{label}: trace file {rec.get('file')} != source {b.get('source')}")
            if rec.get("png_sha256") != b.get("png_sha256") or rec.get("png_bytes") != b.get("png_bytes"):
                problems.append(f"{label}: trace screenshot sha/bytes != b64 declared")
        if blob is not None:
            max_bytes = max(max_bytes, len(blob))
            total_bytes += len(blob)
            if sha in seen_sha:
                problems.append(f"{label}: duplicate PNG sha256")
            seen_sha.add(sha)
            sig, info = decode_and_signature(problems, label, blob, refs)
            decoded_by_stage[b.get("stage")] = {"sha": sha, "bytes": len(blob), "sig": sig, "info": info,
                                                "b64": b, "rec": rec}
        else:
            decoded_by_stage[b.get("stage")] = {"sha": None, "bytes": None, "sig": None, "info": None,
                                                "b64": b, "rec": rec}
    if len(decoded_by_stage) != len(b64_rows):
        problems.append(f"duplicate b64 stage rows ({len(b64_rows)} rows, {len(decoded_by_stage)} stages)")

    stage_names = set()
    for st in stages:
        name = st.get("stage")
        if name in stage_names:
            problems.append(f"duplicate stage row {name}")
        stage_names.add(name)
        src = st.get("file", "")
        label = f"{bundle_id}:{src}"
        rec = by_seq.get(st.get("trace_seq"))
        trace_ok = False
        if not isinstance(rec, dict) or rec.get("type") != "screenshot":
            problems.append(f"{label}: no screenshot trace record at seq {st.get('trace_seq')}")
        else:
            checks = {
                "file": Path(str(rec.get("file", ""))).name == Path(src).name,
                "png_sha256": rec.get("png_sha256") == st.get("png_sha256"),
                "png_bytes": rec.get("png_bytes") == st.get("bytes"),
                "width": rec.get("width") == WIDTH,
                "height": rec.get("height") == HEIGHT,
            }
            for k, ok in checks.items():
                if not ok:
                    problems.append(f"{label}: trace screenshot {k} mismatch at seq {st.get('trace_seq')}")
            trace_ok = all(checks.values())
        dec = decoded_by_stage.get(name)
        if dec is not None:
            if dec["sha"] != st.get("png_sha256") or dec["bytes"] != st.get("bytes"):
                problems.append(f"{label}: decoded b64 sha/bytes != stage declared")
            b64_rec = dec.get("rec")
            if isinstance(b64_rec, dict) and isinstance(rec, dict) and b64_rec.get("seq") != rec.get("seq"):
                problems.append(f"{label}: b64 trace_seq {b64_rec.get('seq')} != stage trace_seq {rec.get('seq')}")
        sig = dec["sig"] if dec else None
        declared_ref = st.get("golden_ref") or None
        declared_b4 = st.get("driver_score")
        if not isinstance(declared_b4, (int, float)):
            declared_b4 = None
        measured = None
        if sig is not None and refs and declared_ref:
            if declared_ref in refs:
                measured = round(b4_diff(sig, refs[declared_ref]["sig"]), 6)
                if declared_b4 is not None and abs(measured - declared_b4) > 0.002:
                    problems.append(
                        f"{label}: declared driver_score {declared_b4} != recomputed b4 {measured} vs {declared_ref}")
                m_meas = st.get("measured") or {}
                if isinstance(m_meas.get("score_b4"), (int, float)) and abs(measured - m_meas["score_b4"]) > 0.002:
                    problems.append(
                        f"{label}: declared measured.score_b4 {m_meas['score_b4']} != recomputed {measured}")
                if st.get("match") is True and measured > 0.20:
                    problems.append(f"{label}: declared golden match but recomputed b4 {measured} > 0.20")
            else:
                warnings.append(f"{label}: declared golden ref {declared_ref} not in refs dataset")
        near_name, near_b4 = (nearest_ref(sig, refs) if (sig is not None and refs) else (None, None))
        if sig is None:
            near_name, near_b4 = None, None
        elif declared_ref and near_name and declared_ref != near_name:
            warnings.append(
                f"{label}: declared golden ref {declared_ref} (recomputed b4 {measured}) but "
                f"independently nearest ref is {near_name} (b4 {near_b4})")
        extra = {
            "segment": st.get("segment"),
            "golden_tag": st.get("golden_tag"),
            "state_trace_seq": st.get("state_trace_seq"),
            "trace_record_seq": rec.get("seq") if rec else None,
            "b64_file": dec["b64"].get("file") if dec else None,
        }
        if dec is None:
            extra["declared_golden_ref"] = declared_ref
            extra["declared_driver_score"] = declared_b4
            extra["declared_trace_sha256"] = st.get("png_sha256")
        rows.append(make_row(
            bundle_id, scope, row_id=f"stage={name}",
            stage=name, state=st.get("state"), tag=st.get("golden_tag"),
            file=src, decoded=dec is not None,
            evidence_level="pixel" if dec is not None else "metadata",
            png_sha256=dec["sha"] if dec else st.get("png_sha256"),
            png_bytes=dec["bytes"] if dec else st.get("bytes"),
            width=rec.get("width") if rec else None, height=rec.get("height") if rec else None,
            trace_seq=rec.get("seq") if rec else None, trace_ok=trace_ok,
            golden_ref_declared=declared_ref if dec is not None else None,
            golden_b4_declared=declared_b4 if (dec is not None and declared_ref) else None,
            golden_b4_measured=measured,
            nearest_ref_name=near_name, nearest_b4=near_b4, sig=sig,
            extra=extra,
        ))

    rows_by_stage = {r["stage"]: r for r in rows}
    anchors = man.get("extension_anchors", [])
    anchors_ok = 0
    pending_anchors: list[str] = []
    for a in anchors:
        stg = a.get("stage")
        if a.get("pending") or a.get("missing"):
            pending_anchors.append(stg)
            if stg in rows_by_stage and rows_by_stage[stg]["golden_backed"]:
                problems.append(f"pending anchor {stg} unexpectedly golden-backed")
            continue
        row = rows_by_stage.get(stg)
        if row is None:
            problems.append(f"extension anchor {stg}: no stage row")
            continue
        if row.get("evidence_level") != "pixel":
            problems.append(f"extension anchor {stg}: no committed/decoded shot bytes")
            continue
        if a.get("golden_ref") != row.get("golden_ref_declared"):
            problems.append(f"extension anchor {stg}: golden_ref {a.get('golden_ref')} != stage {row.get('golden_ref_declared')}")
        if a.get("png_sha256") != row.get("png_sha256") or a.get("bytes") != row.get("png_bytes"):
            problems.append(f"extension anchor {stg}: png hash/bytes != decoded stage")
        measured = row.get("golden_b4_measured")
        if isinstance(a.get("measured_b4"), (int, float)) and isinstance(measured, (int, float)) \
                and abs(a["measured_b4"] - measured) > 0.002:
            problems.append(f"extension anchor {stg}: declared measured_b4 {a['measured_b4']} != recomputed {measured}")
        if isinstance(a.get("driver_score"), (int, float)) and isinstance(measured, (int, float)) \
                and abs(a["driver_score"] - measured) > 0.002:
            problems.append(f"extension anchor {stg}: declared driver_score {a['driver_score']} != recomputed {measured}")
        thr = a.get("threshold")
        if a.get("b4_match") is True and isinstance(measured, (int, float)) and isinstance(thr, (int, float)) \
                and measured > thr:
            problems.append(f"extension anchor {stg}: declared b4_match with b4 {measured} > threshold {thr}")
        if a.get("b4_match") is True and not row["golden_backed"] and isinstance(measured, (int, float)) \
                and measured <= GOLDEN_BACKED_MAX_B4:
            pass
        if a.get("ok") is True:
            anchors_ok += 1
    decoded_count = sum(1 for r in rows if r["decoded"])
    vr_checks = vr.get("checks", {})
    if isinstance(vr_checks, dict):
        expect_vr = {
            "trace_records": ts["record_count"],
            "stages_trace_verified": len(stages),
            "stages_total": len(stages),
            "b64_ok": decoded_count,
            "b64_total": len(b64_rows),
            "golden_remeasured": len(anchors),
            "extension_anchors_ok": anchors_ok,
            "extension_anchors_total": len(anchors),
        }
        for key, want in expect_vr.items():
            if vr_checks.get(key) not in (None, want):
                warnings.append(f"verify_result checks.{key} {vr_checks.get(key)} != {want}")
        if vr_checks.get("trace_seq_contiguous") not in (None, ts["seq_contiguous"]):
            warnings.append("verify_result trace_seq_contiguous disagrees with trace")
        if vr_checks.get("exe_sha256_ok") not in (None, exe.get("sha256") == EXPECTED_EXE_SHA256):
            warnings.append("verify_result exe_sha256_ok disagrees with manifest exe sha256")
        if "pending_anchors" in vr_checks and list(vr_checks["pending_anchors"]) != pending_anchors:
            warnings.append(f"verify_result pending_anchors {vr_checks['pending_anchors']} != {pending_anchors}")
    if vr.get("ok") is not True:
        warnings.append("verify_result.json self-report is not ok")
    if isinstance(vr.get("problems"), list) and vr["problems"]:
        warnings.append(f"verify_result.json self-report has {len(vr['problems'])} problem(s)")

    vf = json.loads(tree.read(f"{root}/verification.json").decode("utf-8"))
    expect_vf = {
        "stages": len(stages),
        "golden_anchors_ok": anchors_ok,
        "golden_anchors_total": len(anchors),
        "b64_shots": len(b64_rows),
    }
    for key, want in expect_vf.items():
        if vf.get(key) not in (None, want):
            warnings.append(f"verification.json {key} {vf.get(key)} != {want}")
    if "pending_anchors" in vf and list(vf["pending_anchors"]) != pending_anchors:
        warnings.append(f"verification.json pending_anchors {vf['pending_anchors']} != {pending_anchors}")
    if vf.get("golden_anchors_required") not in (None, len(anchors) - len(pending_anchors)):
        warnings.append(f"verification.json golden_anchors_required {vf.get('golden_anchors_required')} "
                        f"!= {len(anchors) - len(pending_anchors)}")
    if vf.get("ok") is not True:
        warnings.append("verification.json self-report is not ok")
    if isinstance(vf.get("problems"), list) and vf["problems"]:
        warnings.append(f"verification.json self-report has {len(vf['problems'])} problem(s)")

    eol_msg = eol_warning(eol_events)
    if eol_msg:
        warnings.append(eol_msg)
    return {
        "id": bundle_id, "adapter": "a17", "root": root, "scope": scope,
        "pixel_level": True,
        "problems": problems, "warnings": warnings,
        "eol_reconciliation": eol_events,
        "session": {
            "host": env.get("host"), "exe_sha256": env.get("exe_sha256"),
            "game_args": env.get("game_args"), "captured_utc": env.get("captured_utc"),
        },
        "trace": ts_out,
        "counts": {
            "rows_total": len(rows), "rows_decoded": sum(1 for r in rows if r["decoded"]),
            "distinct_states": len({r["state"] for r in rows if r["state"]}),
            "golden_backed_rows": sum(1 for r in rows if r["golden_backed"]),
            "max_png_bytes": max_bytes, "total_png_bytes": total_bytes,
            "extension_anchors": len(anchors), "extension_anchors_ok": anchors_ok,
            "pending_anchors": pending_anchors,
        },
        "rows": rows,
    }


def audit_a53(tree, root: str, bundle_id: str, scope: str, refs: dict) -> dict:
    """Audit the agent-53 p49_agent53.bundle/1 fresh-launch full-flow bundle.

    - 215-shot trace with LF/CRLF digest reconciliation against the declared
      raw trace sha256; all_shots list, shots.sha256 manifest, plan_log.jsonl
      and plans.json are checked for internal consistency.
    - 34 curated .png.b64 shots are decoded and checked (PNG CRC/zlib, dims,
      <=1 MiB, sha256 sidecar, trace screenshot record, manifest ``files``
      text digest).
    - The producer's ``golden_best`` MAD uses a 32x18 block-mean luma metric
      (MAD/255) that cannot be re-derived from the 4x4 block-luma sigs in the
      refs dataset; it is preserved as metadata only.  Golden backing is
      recomputed independently with the common p02 4x4 block-luma metric.
    """
    problems: list[str] = []
    warnings: list[str] = []
    eol_events: list[dict] = []
    rows: list[dict] = []
    man = json.loads(tree.read(f"{root}/manifest.json").decode("utf-8"))
    check_text_only(problems, tree, root)
    run = man.get("run", {})
    env = run.get("env", {})
    check_session(problems, warnings, env, scope)
    try:
        env_file = json.loads(tree.read(f"{root}/env.json").decode("utf-8"))
    except FileNotFoundError:
        problems.append("missing env.json")
    else:
        if env_file.get("exe_sha256") != env.get("exe_sha256"):
            problems.append("env.json exe_sha256 != manifest run.env.exe_sha256")

    # Manifest files digest table: every listed committed text file must match.
    files = man.get("files", {})
    if not isinstance(files, dict) or not files:
        problems.append("manifest files digest map missing/empty")
        files = {}
    for rel in sorted(files):
        meta = files[rel]
        if not isinstance(meta, dict):
            problems.append(f"files[{rel}]: malformed digest entry")
            continue
        try:
            blob = tree.read(f"{root}/{rel}")
        except FileNotFoundError:
            problems.append(f"files map lists missing file {rel}")
            continue
        reconcile_text_digest(problems, eol_events, f"{bundle_id}:{rel}", blob,
                              meta.get("sha256"), meta.get("bytes"))
    actual = {p[len(root) + 1:] for p in tree.list(root)}
    listed = set(files)
    missing = sorted(listed - actual)
    if missing:
        problems.append(f"files map lists missing files: {missing}")
    extra = sorted(actual - listed - {"manifest.json", "README.md"})
    if extra:
        warnings.append(f"committed bundle files outside manifest files map: {extra}")

    trace_blob = tree.read(f"{root}/trace.jsonl")
    st = run.get("source_trace", {})
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:trace.jsonl", trace_blob,
                          st.get("lf_sha256"), st.get("lf_bytes"))
    if b"\r\n" not in trace_blob and b"\n" in trace_blob and st.get("raw_sha256"):
        crlf = trace_blob.replace(b"\n", b"\r\n")
        if len(crlf) != st.get("raw_bytes") or sha256_bytes(crlf) != st.get("raw_sha256"):
            problems.append("trace CRLF working-tree form does not match manifest raw_sha256/raw_bytes")
    recs = parse_trace(trace_blob)
    ts = trace_summary(recs)
    if ts["record_count"] != st.get("records"):
        problems.append(f"trace record count {ts['record_count']} != manifest {st.get('records')}")
    if ts["type_counts"] != dict(sorted((st.get("record_types") or {}).items())):
        problems.append("trace type counts != manifest run.source_trace.record_types")
    if not ts["seq_contiguous"]:
        problems.append("trace seq is not contiguous 1..N")
    if not ts["timestamps_sorted"]:
        problems.append("trace timestamps are not non-decreasing")
    if not ts["all_inputs_sendinput"]:
        problems.append(f"non-SendInput or missing inputs: modes={ts['input_modes']}")
    if st.get("first_ts_utc") and ts["first_ts_utc"] != st.get("first_ts_utc"):
        problems.append("trace first_ts_utc != manifest")
    if st.get("last_ts_utc") and ts["last_ts_utc"] != st.get("last_ts_utc"):
        problems.append("trace last_ts_utc != manifest")
    ts_out = {k: v for k, v in ts.items() if k != "input_records"}
    shots = [r for r in recs if r.get("type") == "screenshot"]
    shots_by_name: dict[str, dict] = {}
    for r in shots:
        nm = Path(str(r.get("file", ""))).name
        if nm in shots_by_name:
            problems.append(f"duplicate screenshot filename in trace: {nm}")
        shots_by_name[nm] = r

    plan_log = tree.read(f"{root}/plan_log.jsonl")
    pl = run.get("plan_log", {})
    reconcile_text_digest(problems, eol_events, f"{bundle_id}:plan_log.jsonl", plan_log,
                          pl.get("lf_sha256"), pl.get("lf_bytes"))
    plan_records = [l for l in plan_log.decode("utf-8").splitlines() if l.strip()]
    if pl.get("records") is not None and len(plan_records) != pl.get("records"):
        problems.append(f"plan_log records {len(plan_records)} != manifest {pl.get('records')}")
    plans = json.loads(tree.read(f"{root}/plans.json").decode("utf-8"))
    rp = run.get("plans", {})
    plans_list = plans.get("plans") if isinstance(plans.get("plans"), list) else []
    if plans.get("count") != rp.get("count") or len(plans_list) != plans.get("count"):
        problems.append(f"plans count mismatch: plans.json {plans.get('count')} list {len(plans_list)} manifest {rp.get('count')}")
    steps_sum = sum(len(p.get("steps", [])) for p in plans_list if isinstance(p, dict))
    if plans.get("steps_total") != rp.get("steps_total") or steps_sum != plans.get("steps_total"):
        problems.append(f"plans steps_total mismatch: sum {steps_sum} plans.json {plans.get('steps_total')} manifest {rp.get('steps_total')}")

    sel = man.get("selection", {})
    try:
        sel_blob = tree.read(sel.get("file", ""))
    except FileNotFoundError:
        problems.append(f"selection curation file {sel.get('file')} missing from branch")
    else:
        if sha256_bytes(sel_blob) != sel.get("sha256"):
            problems.append(f"selection curation {sel.get('file')} sha256 != manifest")
        else:
            sel_doc = json.loads(sel_blob.decode("utf-8"))
            ents = sel_doc.get("entries")
            if isinstance(ents, list) and len(ents) != sel.get("entries"):
                problems.append(f"selection entries {len(ents)} != manifest {sel.get('entries')}")

    all_shots = man.get("all_shots", [])
    if len(all_shots) != len(shots):
        problems.append(f"all_shots {len(all_shots)} != trace screenshots {len(shots)}")
    trace_names = [Path(str(r.get("file", ""))).name for r in shots]
    if [s.get("shot") for s in all_shots] != trace_names:
        problems.append("all_shots names/order != trace screenshot names/order")
    for s in all_shots:
        rec = shots_by_name.get(s.get("shot", ""))
        if rec is None:
            problems.append(f"all_shots {s.get('shot')}: no trace screenshot record")
            continue
        if rec.get("png_sha256") != s.get("sha256") or rec.get("png_bytes") != s.get("bytes"):
            problems.append(f"all_shots {s.get('shot')}: sha/bytes != trace screenshot record")
    if run.get("shots_total") != len(all_shots):
        problems.append(f"run.shots_total {run.get('shots_total')} != {len(all_shots)}")
    if all_shots:
        if run.get("shots_total_bytes") != sum(s.get("bytes") or 0 for s in all_shots):
            problems.append("run.shots_total_bytes != sum(all_shots bytes)")
        if run.get("shots_max_bytes") != max((s.get("bytes") or 0) for s in all_shots):
            problems.append("run.shots_max_bytes != max(all_shots bytes)")

    sha_lines = tree.read(f"{root}/shots.sha256").decode("utf-8").splitlines()
    declared_shots: dict[str, str] = {}
    for line in sha_lines:
        if not line.strip():
            continue
        parts = line.strip().split(None, 1)
        if len(parts) != 2:
            problems.append(f"shots.sha256 malformed line: {line[:80]!r}")
            continue
        declared_shots[parts[1].strip()] = parts[0]
    expected_shots = {f"shots/{s.get('shot')}": s.get("sha256") for s in all_shots}
    if declared_shots != expected_shots:
        problems.append("shots.sha256 manifest does not match all_shots set/digests")

    curated = man.get("curated", [])
    if len(curated) < 6:
        problems.append(f"curated shots {len(curated)} < 6")
    if run.get("curated_count") is not None and run.get("curated_count") != len(curated):
        problems.append(f"run.curated_count {run.get('curated_count')} != {len(curated)}")
    if sel.get("entries") is not None and sel.get("entries") != len(curated):
        problems.append(f"selection.entries {sel.get('entries')} != curated {len(curated)}")

    max_bytes = 0
    total_bytes = 0
    seen_sha: set[str] = set()
    metric_over: list[str] = []
    for c in curated:
        rel = c.get("file", "")
        label = f"{bundle_id}:{rel}"
        sidecar = f"{root}/{c.get('sha256_file', '')}" if c.get("sha256_file") else None
        blob, sha = decode_b64_shot(problems, eol_events, tree, f"{root}/{rel}",
                                    c.get("sha256"), c.get("bytes"), None, None, sidecar)
        sig = None
        src = c.get("source_shot", "")
        rec = shots_by_name.get(Path(src).name)
        trace_ok = False
        if blob is not None:
            max_bytes = max(max_bytes, len(blob))
            total_bytes += len(blob)
            if sha in seen_sha:
                problems.append(f"{label}: duplicate PNG sha256")
            seen_sha.add(sha)
            sig, info = decode_and_signature(problems, label, blob, refs)
            if info:
                if (info["width"], info["height"]) != (c.get("width"), c.get("height")):
                    problems.append(f"{label}: decoded dims != curated width/height")
                full = pillow_luma_stats(info["rgb"])
                for key, tol in (("mean_luma", 0.002), ("nonblack_ratio", 0.0002)):
                    if isinstance(c.get(key), (int, float)) and abs(float(c[key]) - full[key]) > tol:
                        warnings.append(
                            f"{label}: declared {key} {c[key]} vs recomputed full-frame Pillow-L "
                            f"{full[key]} (delta {abs(float(c[key]) - full[key]):.5f})")
            if rec is None:
                problems.append(f"{label}: source_shot {src} has no trace screenshot record")
            else:
                checks = {
                    "png_sha256": rec.get("png_sha256") == sha,
                    "png_bytes": rec.get("png_bytes") == len(blob),
                    "width": rec.get("width") == c.get("width"),
                    "height": rec.get("height") == c.get("height"),
                    "file": Path(str(rec.get("file", ""))).name == Path(src).name,
                }
                for k, ok in checks.items():
                    if not ok:
                        problems.append(f"{label}: trace screenshot {k} mismatch")
                trace_ok = all(checks.values())

        gb = c.get("golden_best") or {}
        decl_ref = gb.get("ref") if isinstance(gb.get("ref"), str) else None
        if decl_ref and decl_ref not in refs:
            warnings.append(f"{label}: declared golden_best ref {decl_ref} not in refs dataset")
            decl_ref = None
        measured = None
        if sig is not None and decl_ref:
            measured = round(b4_diff(sig, refs[decl_ref]["sig"]), 6)
            if measured > GOLDEN_BACKED_MAX_B4:
                metric_over.append(str(c.get("name")))
        near_name, near_b4 = (nearest_ref(sig, refs) if sig is not None else (None, None))
        if sig is not None and decl_ref and near_name and near_name != decl_ref:
            warnings.append(f"{label}: declared golden_best {decl_ref} but independently nearest ref is "
                            f"{near_name} (b4 {near_b4})")
        rows.append(make_row(
            bundle_id, scope, row_id=f"index={c.get('index')} name={c.get('name')}",
            stage=c.get("name"), state="", tag=c.get("category"), file=rel,
            decoded=blob is not None, evidence_level="pixel" if blob is not None else "metadata",
            png_sha256=sha, png_bytes=len(blob) if blob is not None else None,
            width=c.get("width"), height=c.get("height"),
            trace_seq=rec.get("seq") if rec else None,
            trace_ok=trace_ok if blob is not None else None,
            golden_ref_declared=decl_ref, golden_b4_declared=None, golden_b4_measured=measured,
            nearest_ref_name=near_name, nearest_b4=near_b4, sig=sig,
            extra={
                "source_shot": src,
                "category": c.get("category"),
                "declared_golden_mad": gb.get("mad"),
                "declared_golden_mad_metric": "block32x18_mean_luma_mad_over_255",
                "declared_state_description": (c.get("state") or "")[:200],
            },
        ))
    if metric_over:
        warnings.append(
            f"{bundle_id}: {len(metric_over)} of {len(curated)} curated rows declare a golden_best under the "
            f"producer's 32x18 block-mean MAD metric but exceed the common p02 4x4 block-luma threshold "
            f"{GOLDEN_BACKED_MAX_B4} when recomputed from decoded pixels (not counted as golden-backed): "
            f"{', '.join(metric_over)}; producer MAD values are preserved as metadata only "
            f"(not independently re-derived; the refs dataset holds 4x4 block-luma sigs only)")

    eol_msg = eol_warning(eol_events)
    if eol_msg:
        warnings.append(eol_msg)
    return {
        "id": bundle_id, "adapter": "a53", "root": root, "scope": scope,
        "pixel_level": True,
        "problems": problems, "warnings": warnings,
        "eol_reconciliation": eol_events,
        "session": {
            "host": env.get("host"), "exe_sha256": env.get("exe_sha256"),
            "game_args": env.get("game_args"), "captured_utc": env.get("captured_utc"),
        },
        "trace": ts_out,
        "counts": {
            "rows_total": len(rows), "rows_decoded": sum(1 for r in rows if r["decoded"]),
            "distinct_states": len({r["stage"] for r in rows if r["stage"]}),
            "golden_backed_rows": sum(1 for r in rows if r["golden_backed"]),
            "max_png_bytes": max_bytes, "total_png_bytes": total_bytes,
            "all_shots": len(all_shots),
            "declared_metric_over_threshold": metric_over,
        },
        "rows": rows,
    }


ADAPTERS = {
    "a17": audit_a17,
    "a19": audit_a19,
    "a21": audit_a21,
    "a26": audit_a26,
    "a51": audit_a51,
    "a53": audit_a53,
    "a33": audit_a33,
    "owner37": audit_owner37,
}


# ---------------------------------------------------------------------------
# Coverage + cross-bundle agreement
# ---------------------------------------------------------------------------
def build_coverage(bundle_results: list[dict], refs: dict | None = None) -> dict:
    cats: dict[str, dict] = {}
    all_rows = [r for b in bundle_results for r in b["rows"]]

    def summarize(rows: list[dict]) -> dict:
        pixel = [r for r in rows if r["evidence_level"] == "pixel"]
        summary = [r for r in rows if r["evidence_level"] != "pixel"]
        pixel_golden = [r for r in pixel if r["golden_backed"]]
        summary_golden = [r for r in summary if r["golden_backed"]]
        golden_rows = pixel_golden + summary_golden
        best = None
        for r in golden_rows:
            # Prefer pixel-decoded frames, then frames whose golden reference
            # was declared by the producer (rather than nearest-neighbour only),
            # then the closest p02 block-luma match.
            key = (0 if r["evidence_level"] == "pixel" else 1,
                   0 if r.get("backing_basis") == "declared_golden" else 1,
                   r["b4_for_backing"], r["bundle"], r["row_id"])
            if best is None or key < best[0]:
                best = (key, r)
        return {
            "rows": len(rows),
            "pixel_rows": len(pixel),
            "summary_rows": len(summary),
            "pixel_golden_backed": len(pixel_golden),
            "summary_golden_backed": len(summary_golden),
            "covered": bool(rows),
            "golden_backed": bool(golden_rows),
            "bundles": sorted({r["bundle"] for r in rows}),
            "golden_bundles": sorted({r["bundle"] for r in golden_rows}),
            "best": ({
                "bundle": best[1]["bundle"], "row": best[1]["row_id"], "file": best[1]["file"],
                "ref": best[1]["reference_for_backing"], "b4": best[1]["b4_for_backing"],
                "evidence_level": best[1]["evidence_level"],
            } if best else None),
        }

    for c in BRIEF_CATEGORIES:
        cats[c] = summarize([r for r in all_rows if c in r["categories"]])
    aspects = {}
    for a in BAR_ASPECTS:
        aspects[a] = summarize([r for r in all_rows if a in r["aspects"]])

    gaps = []
    for c in BRIEF_CATEGORIES:
        if not cats[c]["covered"]:
            gaps.append({"kind": "category_not_covered", "category": c})
        elif not cats[c]["golden_backed"]:
            gaps.append({"kind": "category_not_golden_backed", "category": c})
    for a in BAR_ASPECTS:
        if not aspects[a]["covered"]:
            gaps.append({"kind": "bar_aspect_not_covered", "aspect": a})
        elif not aspects[a]["golden_backed"]:
            gaps.append({"kind": "bar_aspect_not_golden_backed", "aspect": a})

    # p02 golden reference coverage: only pixel-decoded or independently
    # re-scored summary-signature rows count; metadata-only declarations do not.
    independent = [r for r in all_rows
                   if r["golden_backed"] and r["evidence_level"] in ("pixel", "summary_sig")]
    pixel_refs = sorted({r["reference_for_backing"] for r in independent
                         if r["evidence_level"] == "pixel"})
    sig_refs = sorted({r["reference_for_backing"] for r in independent
                       if r["evidence_level"] == "summary_sig"})
    backed_refs = sorted(set(pixel_refs) | set(sig_refs))
    all_ref_names = sorted(refs) if refs is not None else backed_refs
    unbacked_refs = sorted(set(all_ref_names) - set(backed_refs))
    summary_only_refs = sorted(set(sig_refs) - set(pixel_refs))
    for ref_name in unbacked_refs:
        gaps.append({"kind": "golden_ref_not_backed", "ref": ref_name})

    covered = [c for c in BRIEF_CATEGORIES if cats[c]["covered"]]
    golden = [c for c in BRIEF_CATEGORIES if cats[c]["golden_backed"]]
    return {
        "categories": cats,
        "bar_round_aspects": aspects,
        "golden_refs": {
            "total": len(all_ref_names),
            "backed": len(backed_refs),
            "pixel_backed": pixel_refs,
            "summary_sig_backed": sig_refs,
            "summary_sig_only": summary_only_refs,
            "unbacked": unbacked_refs,
        },
        "gaps": gaps,
        "covered_categories": covered,
        "golden_backed_categories": golden,
        "covered_count": len(covered),
        "golden_backed_count": len(golden),
    }


def build_cross_bundle(bundle_results: list[dict]) -> dict:
    """Group pixel/summary-sig rows by the p02 golden reference they back and
    compute pairwise 4x4 block-luma distances between captured frames from
    different bundles/VMs."""
    by_ref: dict[str, list[tuple[str, dict, list[int]]]] = defaultdict(list)
    for b in bundle_results:
        for r in b["rows"]:
            sig = r.get("_sig")
            if not sig or not r["golden_backed"]:
                continue
            by_ref[r["reference_for_backing"]].append((b["id"], r, sig))
    groups = []
    above: list[dict] = []

    def pair_info(ref: str, a, b, d: float) -> dict:
        return {
            "golden_ref": ref, "b4": round(d, 6),
            "a": {"bundle": a[0], "row": a[1]["row_id"], "file": a[1]["file"],
                  "evidence_level": a[1]["evidence_level"]},
            "b": {"bundle": b[0], "row": b[1]["row_id"], "file": b[1]["file"],
                  "evidence_level": b[1]["evidence_level"]},
        }

    for ref in sorted(by_ref):
        members = by_ref[ref]
        if len({m[0] for m in members}) < 2:
            continue
        pair_d: list[float] = []
        worst = None
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                if members[i][0] == members[j][0]:
                    continue
                d = round(b4_diff(members[i][2], members[j][2]), 6)
                pair_d.append(d)
                if worst is None or d > worst[0]:
                    worst = (d, members[i], members[j])
                if d > GOLDEN_BACKED_MAX_B4:
                    above.append(pair_info(ref, members[i], members[j], d))
        groups.append({
            "golden_ref": ref,
            "bundles": sorted({m[0] for m in members}),
            "members": [{
                "bundle": m[0], "row": m[1]["row_id"], "file": m[1]["file"],
                "b4_to_ref": m[1]["b4_for_backing"], "evidence_level": m[1]["evidence_level"],
            } for m in members],
            "cross_bundle_pairs": len(pair_d),
            "min_pair_b4": min(pair_d) if pair_d else None,
            "max_pair_b4": max(pair_d) if pair_d else None,
            "mean_pair_b4": round(sum(pair_d) / len(pair_d), 6) if pair_d else None,
            "max_pair": pair_info(ref, worst[1], worst[2], worst[0]) if worst else None,
        })
    return {
        "shared_golden_refs": len(groups),
        "groups": groups,
        "max_cross_bundle_pair_b4": max((g["max_pair_b4"] for g in groups), default=None),
        "pairs_above_golden_threshold": sorted(above, key=lambda x: -x["b4"]),
    }


def strip_private(obj):
    if isinstance(obj, dict):
        return {k: strip_private(v) for k, v in obj.items() if not k.startswith("_")}
    if isinstance(obj, list):
        return [strip_private(x) for x in obj]
    return obj


# ---------------------------------------------------------------------------
# Ledger assembly
# ---------------------------------------------------------------------------
def resolve_ref(repo: Path, branch: str, ref_prefix: str) -> str:
    candidates = [f"{ref_prefix}{branch}", branch] if ref_prefix else [branch]
    for ref in candidates:
        p = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", f"{ref}^{{commit}}"],
                           capture_output=True)
        if p.returncode == 0:
            return ref
    raise RuntimeError(
        f"git ref not found for {branch}: tried {candidates}. Fetch it first, e.g. "
        f"git fetch origin refs/heads/{branch}:refs/remotes/origin/{branch}")


def build_ledger(repo: Path | None, ref_prefix: str = "origin/", bundles: list[dict] | None = None,
                 refs_tree=None, refs_path: str = REFS_PATH,
                 bundle_filter: set[str] | None = None) -> dict:
    repo_path = Path(repo) if repo is not None else Path(".")
    if refs_tree is None:
        refs_ref = resolve_ref(repo_path, REFS_BRANCH, ref_prefix)
        refs_tree = GitTree(repo_path, refs_ref)
    refs, refs_problems, refs_sha = load_refs(refs_tree, refs_path)

    results = []
    for spec in (bundles or BUNDLES):
        if bundle_filter and spec["id"] not in bundle_filter:
            continue
        tree = spec.get("tree")
        commit = None
        ref = None
        if tree is None:
            ref = resolve_ref(repo_path, spec["branch"], ref_prefix)
            tree = GitTree(repo_path, ref)
            commit = tree.commit()
        res = ADAPTERS[spec["adapter"]](tree, spec["root"], spec["id"], spec["scope"], refs)
        res["ref"] = ref
        res["commit"] = commit
        results.append(res)

    # cross-bundle signature grouping needs private sigs; compute before stripping
    cross = build_cross_bundle(results)
    coverage = build_coverage(results, refs)
    clean_results = strip_private(results)

    totals = {
        "bundles": len(clean_results),
        "rows_total": sum(b["counts"]["rows_total"] for b in clean_results),
        "rows_decoded_png": sum(b["counts"]["rows_decoded"] for b in clean_results),
        "rows_summary_only": sum(b["counts"]["rows_total"] - b["counts"]["rows_decoded"] for b in clean_results),
        "golden_backed_rows": sum(b["counts"]["golden_backed_rows"] for b in clean_results),
        "max_png_bytes": max((b["counts"]["max_png_bytes"] or 0) for b in clean_results) if clean_results else 0,
        "problems": sum(len(b["problems"]) for b in clean_results) + len(refs_problems),
        "warnings": sum(len(b["warnings"]) for b in clean_results),
    }
    return strip_private({
        "schema": LEDGER_SCHEMA,
        "exe_sha256_expected": EXPECTED_EXE_SHA256,
        "png_limit_bytes": MAX_PNG_BYTES,
        "resolution": [WIDTH, HEIGHT],
        "golden_backed_max_b4": GOLDEN_BACKED_MAX_B4,
        "refs": {
            "branch": REFS_BRANCH, "path": REFS_PATH, "sha256": refs_sha,
            "count": len(refs), "problems": refs_problems,
        },
        "bundles": clean_results,
        "coverage": coverage,
        "cross_bundle": cross,
        "totals": totals,
        "ok": totals["problems"] == 0 and bool(clean_results),
    })


def render_markdown(ledger: dict) -> str:
    L: list[str] = []
    L.append("# p49 independent acceptance-evidence ledger (agent-58 helper)")
    L.append("")
    L.append("Generated by `tools/rev/capture/p49_agent58_ledger.py` from committed text-only")
    L.append("bundles on the helper and owner branches. No timestamps are embedded: `--check` must be")
    L.append("byte-identical.")
    L.append("")
    t = ledger["totals"]
    L.append(f"- schema: `{ledger['schema']}`")
    L.append(f"- shipping exe sha256: `{ledger['exe_sha256_expected']}`")
    L.append(f"- p02 golden reference sigs: {ledger['refs']['count']} (sha256 `{ledger['refs']['sha256']}`)")
    L.append(f"- bundles: {t['bundles']}, rows: {t['rows_total']} "
             f"(pixel-decoded {t['rows_decoded_png']}, summary-only {t['rows_summary_only']}), "
             f"golden-backed rows: {t['golden_backed_rows']}")
    L.append(f"- max decoded PNG: {t['max_png_bytes']} B (limit {ledger['png_limit_bytes']} B)")
    L.append(f"- integrity problems: {t['problems']}, warnings: {t['warnings']}, ok: **{ledger['ok']}**")
    L.append("")
    L.append("## Bundles audited")
    L.append("")
    L.append("| bundle | adapter | rows (pixel/total) | golden-backed | trace records | inputs (SendInput) | max PNG B | problems |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for b in ledger["bundles"]:
        c, tr = b["counts"], b["trace"]
        L.append(f"| {b['id']} | {b['adapter']} | {c['rows_decoded']}/{c['rows_total']} | "
                 f"{c['golden_backed_rows']} | {tr['record_count']} | "
                 f"{tr['input_count']} ({'yes' if tr['all_inputs_sendinput'] else 'NO'}) | "
                 f"{c['max_png_bytes']} | {len(b['problems'])} |")
    L.append("")
    L.append("## Brief coverage (all 8 categories)")
    L.append("")
    L.append("| category | covered | golden-backed | pixel golden rows | summary golden rows | bundles | best evidence |")
    L.append("|---|---|---|---:|---:|---|---|")
    for cat in BRIEF_CATEGORIES:
        c = ledger["coverage"]["categories"][cat]
        best = c["best"]
        if best:
            best_s = f"{best['bundle']} `{best['row']}` -> {best['ref']} b4={best['b4']} ({best['evidence_level']})"
        else:
            best_s = "-"
        L.append(f"| {cat} | {'yes' if c['covered'] else 'NO'} | {'yes' if c['golden_backed'] else 'NO'} | "
                 f"{c['pixel_golden_backed']} | {c['summary_golden_backed']} | {', '.join(c['bundles']) or '-'} | {best_s} |")
    L.append("")
    L.append("### Bar round aspects")
    L.append("")
    L.append("| aspect | covered | golden-backed | pixel golden rows | summary golden rows | best evidence |")
    L.append("|---|---|---|---:|---:|---|")
    for a in BAR_ASPECTS:
        c = ledger["coverage"]["bar_round_aspects"][a]
        best = c["best"]
        best_s = (f"{best['bundle']} `{best['row']}` -> {best['ref']} b4={best['b4']} "
                  f"({best['evidence_level']})") if best else "-"
        L.append(f"| {a} | {'yes' if c['covered'] else 'NO'} | {'yes' if c['golden_backed'] else 'NO'} | "
                 f"{c['pixel_golden_backed']} | {c['summary_golden_backed']} | {best_s} |")
    L.append("")
    L.append("## Cross-VM same-golden-ref frame agreement")
    L.append("")
    x = ledger["cross_bundle"]
    L.append(f"Golden refs backed by >=2 bundles: {x['shared_golden_refs']}; "
             f"max cross-bundle pairwise b4: {x['max_cross_bundle_pair_b4']}")
    L.append("")
    if x["groups"]:
        L.append("| golden ref | bundles | pairs | min pair b4 | mean pair b4 | max pair b4 |")
        L.append("|---|---|---:|---:|---:|---:|")
        for g in x["groups"]:
            L.append(f"| {g['golden_ref']} | {', '.join(g['bundles'])} | {g['cross_bundle_pairs']} | "
                     f"{g['min_pair_b4']} | {g['mean_pair_b4']} | {g['max_pair_b4']} |")
    L.append("")
    above = x.get("pairs_above_golden_threshold") or []
    if above:
        L.append(f"Cross-bundle pairs with b4 > {GOLDEN_BACKED_MAX_B4}: {len(above)}")
        L.append("")
        for p in above:
            L.append(f"- `{p['golden_ref']}` b4={p['b4']}: {p['a']['bundle']} `{p['a']['row']}` "
                     f"vs {p['b']['bundle']} `{p['b']['row']}`")
        L.append("")
    gr = ledger["coverage"]["golden_refs"]
    L.append(f"p02 golden refs backed by independent evidence: {gr['backed']}/{gr['total']} "
             f"(pixel-decoded {len(gr['pixel_backed'])}, summary-sig re-scored {len(gr['summary_sig_backed'])}, "
             f"summary-sig only {len(gr['summary_sig_only'])}).")
    L.append("")
    if gr["unbacked"]:
        L.append("Unbacked p02 golden refs: " + ", ".join(f"`{r}`" for r in gr["unbacked"]))
        L.append("")
    L.append("## Gaps")
    L.append("")
    if ledger["coverage"]["gaps"]:
        for g in ledger["coverage"]["gaps"]:
            if g.get("kind") == "golden_ref_not_backed":
                L.append(f"- golden ref not backed by independent evidence: `{g['ref']}`")
            elif "category" in g:
                L.append(f"- {g['kind']}: `{g['category']}`")
            elif "aspect" in g:
                L.append(f"- {g['kind']}: `{g['aspect']}`")
            else:
                L.append(f"- {g}")
    else:
        L.append("- none: all 8 brief categories and all 4 bar-round aspects have golden-backed evidence")
    L.append("")
    L.append("## Problems / warnings")
    L.append("")
    any_issue = False
    if ledger["refs"]["problems"]:
        any_issue = True
        for p in ledger["refs"]["problems"]:
            L.append(f"- REFS PROBLEM: {p}")
    for b in ledger["bundles"]:
        for p in b["problems"]:
            any_issue = True
            L.append(f"- PROBLEM [{b['id']}]: {p}")
        for w in b["warnings"]:
            any_issue = True
            L.append(f"- warning [{b['id']}]: {w}")
    if not any_issue:
        L.append("- none")
    L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------------------
# Self-test / CLI
# ---------------------------------------------------------------------------
def selftest() -> int:
    # PNG encode/decode filter roundtrip on a non-trivial 16x12 RGB image
    w, h = 16, 12
    rgb = bytes(((x * 31 + y * 17) % 256) for y in range(h) for x in range(w) for _ in range(3))
    for ft in range(5):
        blob = encode_png_rgb(rgb, w, h, level=6, filter_type=ft)
        dw, dh, got = decode_png_rgb(blob)
        assert (dw, dh) == (w, h) and got == rgb, f"filter {ft} roundtrip failed"
        assert len(png_chunks(blob)) == 3
    # CRC tamper
    blob = bytearray(encode_png_rgb(rgb, w, h))
    blob[-5] ^= 0xFF
    try:
        decode_png_rgb(bytes(blob))
    except ValueError:
        pass
    else:
        raise AssertionError("CRC tamper not detected")
    # 8x8 block-luma signature: top-left 4x4 colored, right half white
    w = h = 8
    img = bytearray(w * h * 3)
    for y in range(4):
        for x in range(4):
            o = (y * w + x) * 3
            img[o:o + 3] = b"\x10\x20\x30"
    for y in range(h):
        for x in range(4, 8):
            o = (y * w + x) * 3
            img[o:o + 3] = b"\xff\xff\xff"
    sig = block_luma_sig(bytes(img), w, h)
    assert sig == [29, 255, 0, 255], sig
    assert b4_diff(sig, sig) == 0.0
    assert b4_diff(sig, [255, 0, 255, 0]) == 1.0
    # classification
    cases = [
        ("language_select", "language_select_first_launch", "langprobe_01", None, "fresh", {"language_select", "boot_title"}),
        ("title_settings_general", "title_settings_general", "probe_01", None, "fresh", {"newgame_menu_nav"}),
        ("settings_general", "settings_general", "x", None, "continue", {"pause_settings"}),
        ("bar_round_idle", "bar_idle", "x", "057_bar_idle_1.png", "fresh", {"bar_round"}),
        ("search_talk_menu", None, "search_talk_menu", "152_search_talk_d1.png", "continue", {"search_branch"}),
        ("level_stats_screen", None, "after_level_ok", "121_after_level_ok2.png", "continue", {"result_screen"}),
        ("ingame_pause_menu", None, "pause", "127_ingame_pause4.png", "continue", {"pause_settings"}),
        ("story_cutscene_1", None, "story_a1", "018_story_a1.png", "fresh", {"cutscene_video"}),
        ("turn2_pick_a_shot", None, "turn2_pick_shot", None, "fresh", {"bar_round"}),
        ("bar_round_idle", None, "turn3_fam_rule_suggest", "057_bar_idle_1.png", "fresh", {"bar_round"}),
        ("bar_resumed", "bar_resumed", None, "057_bar_idle_1.png", "continue", {"bar_round"}),
        ("02_lang_select_confirm_hover", "lang_select_hover", None, None, "fresh", {"language_select", "boot_title"}),
        ("to_title_confirm", None, "to_title_dlg", "137_to_title_dlg_b.png", "continue", {"pause_settings"}),
        ("05_title", "title", None, None, "fresh", {"boot_title"}),
        ("explore_w2", None, "post_round_explore", "149_explore_w3.png", "continue", {"search_branch"}),
        ("postround_pause", "post_round_pause_menu", None, "127_ingame_pause4.png", "continue", {"pause_settings"}),
        ("explore_after_settings", "explore_after_settings", None, "142_continue_load3.png", "continue", {"search_branch"}),
    ]
    for stage, state, tag, ref, scope, want in cases:
        cats, _asp = classify_row(stage, state, tag, ref, scope)
        assert want <= set(cats), (stage, cats, want)
    # negative classification guards
    cats, aspects = classify_row("02_lang_select_confirm_hover", "lang_select_hover", None, None, "fresh")
    assert "bar_round" not in cats and "drink" not in aspects, (cats, aspects)
    cats, aspects = classify_row("deception_cards", None, None, "144_deception_click_b.png", "continue")
    assert "pause_settings" in cats and "skill" not in aspects, (cats, aspects)
    cats, aspects = classify_row("skill_glass_hl", "glass_pick_turn2", None, None, "continue")
    assert "skill" not in aspects and "drink" in aspects, (cats, aspects)
    cats, aspects = classify_row("drunken_deception_1", "drunken_deception_deck", None, None, "continue")
    assert "deck" not in aspects and "bar_round" not in cats and "pause_settings" in cats, (cats, aspects)
    cats, aspects = classify_row("discard_card_sel", "drunken_deception_discard_skill_card", None, None, "continue")
    assert "skill" in aspects and "bar_round" in cats, (cats, aspects)
    cats, aspects = classify_row("after_rule_accept_b", "rule_change_cutin_water_chaser", None, None, "continue")
    assert "fam" in aspects and "bar_round" in cats, (cats, aspects)
    cats, _ = classify_row("bar_choose", None, None, None, "continue")
    assert "search_branch" in cats and "bar_round" not in cats, cats
    cats, _ = classify_row("postround_pause", "post_round_pause_menu", None, "127_ingame_pause4.png", "continue")
    assert "search_branch" not in cats, cats
    cats, _ = classify_row("explore_after_settings", "explore_after_settings", None, None, "continue")
    assert "pause_settings" not in cats, cats
    cats, aspects = classify_row("fam_intro_walk", "fam_soule_intro_dialogue_bar", None, "030_walk_03.png", "fresh")
    assert "bar_round" not in cats and "fam" not in aspects, (cats, aspects)
    cats, aspects = classify_row("turn3_fam_rule_suggest", None, None, "057_bar_idle_1.png", "fresh")
    assert "bar_round" in cats and "fam" in aspects, (cats, aspects)
    cats, aspects = classify_row("search_bar_drink_fam_result", None, None, None, "continue")
    assert "search_branch" in cats and "result_screen" not in cats, (cats, aspects)
    cats, _ = classify_row("ingame_settings_general", None, None, None, "fresh")
    assert cats == ["pause_settings"], cats
    # Pillow-compatible full-frame luma stats (agent-53 producer metric)
    st = pillow_luma_stats(bytes([100, 150, 200, 0, 0, 0, 12, 12, 12, 255, 255, 255]))
    assert st["mean_luma"] == 102.0 and st["nonblack_ratio"] == 0.5, st
    print("selftest ok: PNG filters 0-4 + CRC tamper + block-luma sig + b4 diff + pillow-luma + category/guard cases")
    return 0


def write_outputs(ledger: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "ledger.json").write_bytes(
        (json.dumps(ledger, indent=1, ensure_ascii=False) + "\n").replace("\r\n", "\n").encode("utf-8"))
    (out_dir / "ledger.md").write_bytes(render_markdown(ledger).replace("\r\n", "\n").encode("utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="p49 agent-58 independent acceptance-evidence ledger")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audit", help="audit committed p49 helper bundles")
    a.add_argument("--repo", default=".", help="git repository path")
    a.add_argument("--ref-prefix", default="origin/", help="prefix for helper branch refs (origin/)")
    a.add_argument("--out-dir", help="write ledger.json + ledger.md here")
    a.add_argument("--check", action="store_true", help="compare regenerated ledger.json/ledger.md with --out-dir")
    a.add_argument("--bundle", action="append", help="restrict to bundle id (repeatable)")
    a.add_argument("--json", action="store_true", help="print ledger JSON to stdout")
    sub.add_parser("selftest", help="run builtin self-test")
    args = ap.parse_args(argv)

    if args.cmd == "selftest":
        return selftest()
    try:
        ledger = build_ledger(Path(args.repo), args.ref_prefix, bundle_filter=set(args.bundle) if args.bundle else None)
    except Exception as ex:
        print(f"audit failed to build ledger: {ex}", file=sys.stderr)
        return 2
    if args.out_dir:
        out = Path(args.out_dir)
        if args.check:
            ok = True
            for name, render in (("ledger.json", json.dumps(ledger, indent=1, ensure_ascii=False) + "\n"),
                                 ("ledger.md", render_markdown(ledger))):
                want = render.replace("\r\n", "\n").encode("utf-8")
                p = out / name
                got = p.read_bytes() if p.is_file() else b""
                if got != want:
                    ok = False
                    print(f"CHECK FAILED: {p} differs from regenerated output "
                          f"(committed {len(got)} B sha256 {sha256_bytes(got)} vs "
                          f"regenerated {len(want)} B sha256 {sha256_bytes(want)})")
                else:
                    print(f"CHECK OK: {p} ({len(got)} B sha256 {sha256_bytes(got)})")
            if not ledger["ok"]:
                print("LEDGER NOT OK: integrity problems present")
                ok = False
            print(json.dumps(ledger["totals"], indent=1))
            return 0 if ok else 1
        write_outputs(ledger, out)
        print(f"wrote {out / 'ledger.json'} and {out / 'ledger.md'}")
    if args.json:
        print(json.dumps(ledger, indent=1, ensure_ascii=False))
    else:
        print(json.dumps({"ok": ledger["ok"], "totals": ledger["totals"],
                          "covered_categories": ledger["coverage"]["covered_categories"],
                          "golden_backed_categories": ledger["coverage"]["golden_backed_categories"],
                          "gaps": ledger["coverage"]["gaps"]}, indent=1))
        for b in ledger["bundles"]:
            for p in b["problems"]:
                print(f"PROBLEM [{b['id']}]: {p}")
    return 0 if ledger["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
