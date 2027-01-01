#!/usr/bin/env python3
"""Independent p93 helper verifier (agent-44): runtime entry, p20 evidence, final v2.1 artifact.

Scope (agent-44 p93 helper slice):
  * p20 host full-playthrough evidence pins (``--repo``): canonical trace JSONL,
    golden summary JSON and derived AV cue table (byte size + SHA-256).
  * Final PKG v2.1 extracted ``uroot`` staging (``--uroot``):
      - exact extracted file count (422 = 421 PFS payload files + keystone);
      - the three boot-blocker pins that were missing from the interim TEST PKG
        (blueprint_probe.json, title.json, video_inventory.json);
      - three identical uniform720 ``prepared_movies_manifest.json`` copies
        (assets/, analysis/video/, movies/) pinned to the canonical agent-12
        manifest 370f53cf... (292,017 B); stale action-policy 1df0c144... fails;
      - semantic manifest audit: 85/85 uniform720 outputs, 1280x720, 118,386,369
        total output bytes, recomputed pack_digest a670e088...;
      - every extracted ``movies/movie_XX.mp4`` and ``assets/video/movie_XX.mp4``
        matches the manifest bytes + SHA-256;
      - 7 GNM ``.sb`` shaders pinned individually (set manifest 8cfd506e...) and
        47 font atlas pages;
      - ``eboot.bin`` fSELF magic, clean ``/app0/assets/shaders`` token (exactly
        once), no ``C:/Program Files`` host token, embedded ELF path token;
      - when ``--elf`` is given: the embedded ELF PT_LOAD code/rodata bytes are
        proven byte-identical inside the SELF (``create-fself`` copies the ELF
        segments verbatim) and the ELF itself must be the expected identity with
        zero Windows host-path tokens and exactly one console shader-dir token.
  * Optional build outputs: ``--stage`` (param.sfo / pkg.gp4 metadata, no TEST
    label or launch args), ``--report package-report.json``, ``--build-info``,
    ``--pkg`` (single file magic/size/SHA-256, forbidden identities).
  * Optional p20 tool invocation is done separately by the caller (this script
    only pins the committed evidence bytes); see the report for the exact
    ``p20_trace_tool.py validate/check-golden`` + ``p20_build_av_cue_table.py
    --check`` commands and outputs.

The default expected final ELF is the p95+p87 canonical build
(origin/agent-1/help-p95@5ad3c14a, p95 a900566a + p87) with the clean default
shader directory:
  a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7 (8,561,560 B)
Use ``--expect-elf-sha256`` / ``--expect-elf-bytes`` for another declared
canonical ELF (for example the earlier crash-only fix f5f288ed, 8,424,520 B).
Pre-fix host-path ELFs (be81fbd2, d6942f9a, ...) are always rejected.

Exit codes: 0 = all checks passed, 1 = check failure (fail closed),
2 = usage/setup error. Standard library only.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93.agent44.runtime-entry-verification.v1"
AGENT = "agent-44"

# --- canonical p95+p87 ELF (origin/agent-1/help-p95@5ad3c14a) ----------------
DEFAULT_EXPECT_ELF_SHA256 = (
    "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
)
DEFAULT_EXPECT_ELF_BYTES = 8561560

# Known crash-fixed / candidate ELFs (sha256 -> (bytes, label)).
KNOWN_CANDIDATE_ELFS = {
    "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7": (
        8561560,
        "p95+p87 merged tip (origin/agent-1/help-p95@5ad3c14a) clean shader default",
    ),
    "950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8": (
        8539832,
        "p95 tip (agent-2/p95 a900566a, no p87) clean shader default",
    ),
    "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208": (
        8424520,
        "ef7b95f4 fixed shader path (crash-fixed but fidelity-stale per a6 P93-07)",
    ),
}
FORBIDDEN_ELF_PREFIXES = {
    "be81fbd2": "pre-fix ELF with host shader dir C:/Program Files/Git/app0/assets/shaders",
    "d6942f9a": "interim TEST-ONLY ELF",
    "796913c1": "v2.0 p21 ELF",
    "931aa31a": "rejected auto-flow ELF",
    "277b75e1": "unreviewed pre-fix ELF",
}
FORBIDDEN_EBOOT_PREFIXES = {
    "b4efa12f": "v2.0 eboot",
    "7922a2a2": "interim TEST-ONLY eboot",
    "d79edd0e": "rejected auto-flow eboot",
    "ccda518a": "be81fbd2 pre-fix eboot",
    "2f68c5f5": "be81fbd2 pre-fix eboot (a13)",
    "c1780dc1": "be81fbd2 pre-fix eboot (a14)",
}
FORBIDDEN_PKG_PREFIXES = {
    "9fa31ab5": "v2.0 p30 PKG",
    "6c411665": "interim TEST-ONLY PKG (user PS4 crash report)",
    "625189d9": "pre-fix 318-extra candidate PKG",
    "50899a05": "draft PKG",
    "e68992e0": "draft PKG",
}

HOST_PATH_TOKENS = (b"C:/", b"C:\\", b"D:/", b"Program Files", b"\\Users\\")
CLEAN_SHADER_TOKEN = b"/app0/assets/shaders"

ELF_MAGIC = b"\x7fELF"
FSELF_MAGIC = b"\x4f\x15\x3d\x1d"
PKG_MAGIC = b"\x7f\x43\x4e\x54"
EM_X86_64 = 62
ET_DYN = 3

# --- p20 host full-playthrough evidence -------------------------------------
P20_PINS = {
    "analysis/parity/p20_full_playthrough.trace.jsonl": (
        99102,
        "8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8",
    ),
    "analysis/parity/p20_trace_golden.json": (
        2595,
        "48d7869389cc875c0ee6634ab586535c903063040b4636927e3c3acf165bee76",
    ),
    "analysis/parity/p20_av_cue_table.json": (
        25213,
        "5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052",
    ),
}
P20_GOLDEN_REQUIRED_SCREENS = (
    "boot",
    "title",
    "menu",
    "bar_round",
    "search",
    "result",
    "pause",
    "settings",
    "save",
    "load",
)
P20_GOLDEN_HEADER_SCREENS = (
    "boot",
    "title",
    "menu",
    "bar_round",
    "gameplay",
    "search",
    "result",
    "save",
    "load",
    "settings",
    "pause",
    "video",
)
P20_GOLDEN_RECORD_COUNTS = {
    "audio": 14,
    "event": 557,
    "header": 1,
    "input": 39,
    "save": 8,
    "score": 4,
    "state": 74,
    "summary": 1,
    "ui": 32,
    "video": 2,
}
P20_SAVE_LOAD_SLOTS = (
    ("GameData", 5752, "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7"),
    ("SystemData", 1869, "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071"),
    ("settings", 464, "e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83"),
)

# --- final v2.1 staging ------------------------------------------------------
EXPECTED_UROOT_FILES = 422
EXPECTED_PREFIX_COUNTS = {
    "analysis": 184,
    "data": 43,
    "movies": 86,  # 85 movie_XX.mp4 + prepared_movies_manifest.json
    "assets": 104,  # 10 dgpacks + 7 shaders + 85 video + manifest.json + prepared manifest
    "eboot.bin": 1,
    "sce_module": 2,  # libc.prx + libSceFios2.prx
    "sce_sys": 2,  # keystone + about/right.sprx (param.sfo/icon0.png are header-only)
}
BOOT_FILES = {
    "analysis/gameplay/blueprint_probe.json": (
        119926,
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    ),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        8457,
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    ),
    "analysis/video/video_inventory.json": (
        491557,
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    ),
}
MANIFEST_COPIES = (
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)
CANONICAL_MANIFEST_SHA256 = (
    "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
)
CANONICAL_MANIFEST_BYTES = 292017
STALE_MANIFEST_SHA256 = (
    "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
)
MANIFEST_PACK_DIGEST = (
    "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
)
MANIFEST_OUTPUT_BYTES = 118386369
MANIFEST_INPUT_BYTES = 484012981
MANIFEST_VIDEOS = 85

SHADERS = {
    "assets/shaders/clear.frag.sb": (
        240,
        "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630",
    ),
    "assets/shaders/dg_2d.frag.sb": (
        340,
        "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192",
    ),
    "assets/shaders/dg_2d.vert.sb": (
        228,
        "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d",
    ),
    "assets/shaders/dg_scene3d.frag.sb": (
        384,
        "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb",
    ),
    "assets/shaders/dg_scene3d.vert.sb": (
        308,
        "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3",
    ),
    "assets/shaders/tri_static.frag.sb": (
        248,
        "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f",
    ),
    "assets/shaders/tri_static.vert.sb": (
        304,
        "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c",
    ),
}
SHADER_SET_MANIFEST_SHA256 = (
    "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
)
FONT_ATLAS_PAGES = 47
DGPACKS = (
    "audio.dgpack",
    "audio_bgm.dgpack",
    "audio_se.dgpack",
    "audio_voice.dgpack",
    "core.dgpack",
    "data.dgpack",
    "fonts.dgpack",
    "misc.dgpack",
    "textures.dgpack",
    "ui.dgpack",
)
CONTENT_ID = "IV0000-DGOD00001_00-DRUNKENGODDESS00"
CANONICAL_PKG_BYTES = 2784952320  # canonical a1b86d9f p95+p87 build (2027-01-01T00:30:25Z)
CANONICAL_PKG_SHA256 = (
    "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
)
TITLE_ID = "DGOD00001"
TITLE = "Drunken Goddess Reflux"
VERSION = "1.00"


class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, group: str, cid: str, ok: bool, detail: Any = "") -> bool:
        self.items.append(
            {
                "group": group,
                "id": cid,
                "ok": bool(ok),
                "detail": str(detail)[:1500],
            }
        )
        return bool(ok)

    def eq(self, group: str, cid: str, got: Any, want: Any, detail: str = "") -> bool:
        ok = got == want
        msg = detail or f"got={got!r} want={want!r}"
        if not ok and detail:
            msg = f"{detail}; got={got!r} want={want!r}"
        return self.add(group, cid, ok, msg)

    @property
    def failed(self) -> list[dict[str, Any]]:
        return [c for c in self.items if not c["ok"]]

    @property
    def passed(self) -> bool:
        return not self.failed


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            blk = fh.read(chunk)
            if not blk:
                break
            h.update(blk)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# ELF / eboot byte scans
# ---------------------------------------------------------------------------
def scan_elf_bytes(data: bytes) -> dict[str, Any]:
    host = {}
    for tok in HOST_PATH_TOKENS:
        host[tok.decode("latin1")] = data.count(tok)
    info: dict[str, Any] = {
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "magic": data[:4].hex(),
        "host_path_tokens": host,
        "clean_shader_token_count": data.count(CLEAN_SHADER_TOKEN),
        "dg_ps4_shader_dir_env_count": data.count(b"DG_PS4_SHADER_DIR"),
    }
    if len(data) >= 64 and data[:4] == ELF_MAGIC:
        e_type, e_machine = struct.unpack_from("<HH", data, 16)
        info["e_type"] = e_type
        info["e_machine"] = e_machine
    return info


def parse_elf_pt_load(data: bytes) -> list[dict[str, int]]:
    """Return PT_LOAD program headers (64-bit ELF)."""
    if len(data) < 64 or data[:4] != ELF_MAGIC or data[4] != 2:
        return []
    e_phoff = struct.unpack_from("<Q", data, 32)[0]
    e_phentsize = struct.unpack_from("<H", data, 54)[0]
    e_phnum = struct.unpack_from("<H", data, 56)[0]
    segs: list[dict[str, int]] = []
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        if off + 56 > len(data):
            break
        p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = (
            struct.unpack_from("<IIQQQQQQ", data, off)
        )
        if p_type == 1 and p_filesz > 0:
            segs.append(
                {
                    "offset": p_offset,
                    "filesz": p_filesz,
                    "vaddr": p_vaddr,
                    "flags": p_flags,
                }
            )
    return segs


def embedded_elf_proof(
    eboot: bytes, elf: bytes, block: int = 4096, min_probe: int = 1024
) -> dict[str, Any]:
    """Prove ELF PT_LOAD segments are embedded verbatim inside the fSELF.

    create-fself copies the ELF PT_LOAD segments (code/rodata) verbatim into the
    SELF body. Locate large segments by a probe at their file offset and compare
    every block. Returns matched bytes / total ELF bytes / per-segment details.
    """
    segs = parse_elf_pt_load(elf)
    details: list[dict[str, Any]] = []
    matched_bytes = 0
    for seg in sorted(segs, key=lambda s: -s["filesz"]):
        off, size = seg["offset"], seg["filesz"]
        if size < min_probe:
            continue
        probe = elf[off : off + min_probe]
        if not any(probe):
            continue
        idx = eboot.find(probe)
        if idx < 0:
            details.append(
                {"offset": off, "filesize": size, "found": False, "matched_blocks": 0,
                 "total_blocks": 0, "delta": None}
            )
            continue
        total = 0
        ok = 0
        for rel in range(0, size, block):
            chunk = elf[off + rel : off + rel + block]
            if len(chunk) < 64:
                continue
            total += 1
            if eboot[idx + rel : idx + rel + len(chunk)] == chunk:
                ok += 1
        full = ok == total and total > 0
        if full:
            matched_bytes += size
        details.append(
            {
                "offset": off,
                "filesize": size,
                "found": True,
                "matched_blocks": ok,
                "total_blocks": total,
                "delta": idx - off,
                "full": full,
            }
        )
    return {
        "matched_bytes": matched_bytes,
        "elf_bytes": len(elf),
        "ratio": round(matched_bytes / max(1, len(elf)), 4),
        "segments": details,
    }


def scan_eboot_bytes(eboot: bytes, elf: bytes | None) -> dict[str, Any]:
    info: dict[str, Any] = {
        "bytes": len(eboot),
        "sha256": sha256_bytes(eboot),
        "magic": eboot[:4].hex(),
        "program_files_token_count": eboot.count(b"C:/Program Files"),
        "clean_shader_token_count": eboot.count(CLEAN_SHADER_TOKEN),
        "embedded_elf_paths": sorted(
            {
                m.group(0).decode("latin1")
                for m in re.finditer(rb"[A-Za-z]:/[ -~]{3,160}\.elf", eboot)
            }
        ),
    }
    if elf is not None:
        info["embedded_elf_proof"] = embedded_elf_proof(eboot, elf)
    return info


# ---------------------------------------------------------------------------
# p20 evidence
# ---------------------------------------------------------------------------
def verify_p20_repo(repo: Path, checks: Checks, evidence: dict[str, Any]) -> None:
    group = "p20"
    rec: dict[str, Any] = {}
    for rel, (want_bytes, want_sha) in P20_PINS.items():
        path = repo / rel
        if not path.is_file():
            checks.add(group, f"p20.{Path(rel).name}.exists", False, str(path))
            continue
        data = path.read_bytes()
        rec[rel] = {"bytes": len(data), "sha256": sha256_bytes(data)}
        checks.eq(group, f"p20.{Path(rel).name}.bytes", len(data), want_bytes)
        checks.eq(group, f"p20.{Path(rel).name}.sha256", sha256_bytes(data), want_sha)
    evidence["p20"] = rec

    golden_path = repo / "analysis/parity/p20_trace_golden.json"
    if golden_path.is_file():
        g = load_json(golden_path)
        checks.eq(group, "p20.golden.schema", g.get("schema"), "dg-p20-trace-golden-v1")
        checks.eq(group, "p20.golden.trace_sha256", g.get("trace_sha256"),
                  P20_PINS["analysis/parity/p20_full_playthrough.trace.jsonl"][1])
        checks.eq(group, "p20.golden.trace_bytes", g.get("trace_bytes"), 99102)
        checks.eq(group, "p20.golden.records", g.get("records"), 732)
        checks.eq(group, "p20.golden.label", g.get("label"), "p20.full_playthrough")
        checks.eq(group, "p20.golden.source", g.get("source"), "port")
        screens = list(g.get("required_screens") or [])
        checks.eq(group, "p20.golden.required_screens", screens,
                  list(P20_GOLDEN_REQUIRED_SCREENS))
        covered = set(g.get("covered_screens") or [])
        checks.eq(group, "p20.golden.covered_screens", covered,
                  set(P20_GOLDEN_REQUIRED_SCREENS))
        header = set(g.get("header_screens") or [])
        checks.eq(group, "p20.golden.header_screens", header,
                  set(P20_GOLDEN_HEADER_SCREENS))
        checks.eq(group, "p20.golden.record_counts", g.get("record_counts"),
                  P20_GOLDEN_RECORD_COUNTS)
        checks.eq(group, "p20.golden.tick_rate", g.get("tick_rate"), 60)
        checks.eq(group, "p20.golden.schema", g.get("schema"),
                  "dg-p20-trace-golden-v1")
        checks.eq(group, "p20.golden.scenario", g.get("scenario"),
                  "p20.full_playthrough")
        sl = g.get("save_load") or {}
        slots = []
        for slot in ("saves", "loads", "matches"):
            entries = sl.get(slot) or []
            slots.append(
                (slot, sorted((e.get("slot"), e.get("size"), e.get("sha256"))
                              for e in entries if isinstance(e, dict)))
            )
        want_slots = sorted(P20_SAVE_LOAD_SLOTS)
        checks.add(group, "p20.golden.save_load_slots",
                   all(slots[i][1] == want_slots for i in range(len(slots)))
                   and len(slots) == 3,
                   f"saves/loads/matches slots={[len(s[1]) for s in slots]}")
        checks.eq(group, "p20.golden.cue_categories",
                  sorted((g.get("cues") or {}).keys()),
                  ["audio", "event", "input", "save", "ui", "video"])


# ---------------------------------------------------------------------------
# manifest semantic audit
# ---------------------------------------------------------------------------
def verify_manifest_semantics(manifest_bytes: bytes, uroot: Path, checks: Checks,
                              evidence: dict[str, Any]) -> None:
    group = "manifest"
    try:
        m = json.loads(manifest_bytes.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        checks.add(group, "manifest.json_parse", False, repr(exc))
        return
    checks.eq(group, "manifest.schema", m.get("schema"), "dgps4.prepared-movies.v1")
    checks.eq(group, "manifest.policy", m.get("policy"), "uniform720")
    s = m.get("summary") or {}
    checks.eq(group, "manifest.inputs", s.get("inputs"), MANIFEST_VIDEOS)
    checks.eq(group, "manifest.outputs", s.get("outputs"), MANIFEST_VIDEOS)
    checks.eq(group, "manifest.passed", s.get("passed"), MANIFEST_VIDEOS)
    checks.eq(group, "manifest.failed", s.get("failed"), 0)
    checks.eq(group, "manifest.escalated", s.get("escalated"), 0)
    checks.eq(group, "manifest.input_bytes", s.get("input_bytes"), MANIFEST_INPUT_BYTES)
    checks.eq(group, "manifest.output_bytes", s.get("output_bytes"), MANIFEST_OUTPUT_BYTES)
    checks.eq(group, "manifest.output_resolutions", s.get("output_resolutions"),
              {"1280x720": MANIFEST_VIDEOS})
    checks.eq(group, "manifest.output_video_profiles", s.get("output_video_profiles"),
              {"High@L4.0": MANIFEST_VIDEOS})
    checks.eq(group, "manifest.pack_digest_pinned", s.get("pack_digest_sha256"),
              MANIFEST_PACK_DIGEST)

    videos = m.get("videos") or []
    checks.eq(group, "manifest.videos_len", len(videos), MANIFEST_VIDEOS)
    indices_ok = sorted(v.get("index") for v in videos if isinstance(v, dict)) == list(
        range(MANIFEST_VIDEOS)
    )
    checks.add(group, "manifest.videos_indices_0_84", indices_ok)
    all_ok = all(bool(v.get("ok")) and v.get("action") == "transcode"
                 and v["output"].get("width") == 1280 and v["output"].get("height") == 720
                 and not v.get("errors") for v in videos)
    checks.add(group, "manifest.videos_all_transcoded_720p_ok", all_ok)

    # recompute pack digest from the documented recipe
    lines = []
    digest_inputs_ok = True
    for v in sorted(videos, key=lambda x: x.get("index", -1)):
        idx = v.get("index")
        action = v.get("action")
        inp = (v.get("input") or {}).get("sha256")
        out = v.get("output") or {}
        osha, obytes = out.get("sha256"), out.get("bytes")
        if not all(isinstance(x, (str, int)) for x in (idx, action, inp, osha, obytes)):
            digest_inputs_ok = False
            break
        lines.append(f"{idx}\t{action}\t{inp}\t{osha}\t{obytes}\n")
    recomputed = sha256_bytes("".join(lines).encode("ascii")) if digest_inputs_ok else ""
    checks.eq(group, "manifest.pack_digest_recomputed", recomputed, MANIFEST_PACK_DIGEST)

    # per-movie extracted payload verification (movies/ + assets/video/)
    movies_ok = 0
    loose_ok = 0
    mismatches: list[str] = []
    for v in videos:
        idx = v.get("index")
        out = v.get("output") or {}
        want_bytes, want_sha = out.get("bytes"), out.get("sha256")
        rel = v.get("output_relpath") or f"movies/movie_{idx:02d}.mp4"
        p = uroot / rel
        if p.is_file() and p.stat().st_size == want_bytes and sha256_file(p) == want_sha:
            movies_ok += 1
        else:
            mismatches.append(rel)
        lp = uroot / "assets" / "video" / f"movie_{idx:02d}.mp4"
        if lp.is_file() and lp.stat().st_size == want_bytes and sha256_file(lp) == want_sha:
            loose_ok += 1
        else:
            mismatches.append(str(lp.relative_to(uroot)))
    checks.eq(group, "manifest.movies_payload_match", movies_ok, MANIFEST_VIDEOS)
    checks.eq(group, "manifest.assets_video_payload_match", loose_ok, MANIFEST_VIDEOS)
    evidence["manifest"] = {
        "sha256": sha256_bytes(manifest_bytes),
        "bytes": len(manifest_bytes),
        "pack_digest_recomputed": recomputed,
        "movies_payload_ok": movies_ok,
        "assets_video_payload_ok": loose_ok,
        "mismatches": mismatches[:10],
    }


# ---------------------------------------------------------------------------
# uroot staging
# ---------------------------------------------------------------------------
def verify_uroot(uroot: Path, elf_path: Path | None, expect_elf_sha: str,
                 expect_elf_bytes: int, checks: Checks, evidence: dict[str, Any]) -> None:
    group = "uroot"
    files = sorted(p for p in uroot.rglob("*") if p.is_file())
    rels = [p.relative_to(uroot).as_posix() for p in files]
    checks.eq(group, "uroot.exists", uroot.is_dir(), True, str(uroot))
    checks.eq(group, "uroot.file_count", len(files), EXPECTED_UROOT_FILES)

    prefix_counts: dict[str, int] = {}
    for rel in rels:
        prefix_counts[rel.split("/", 1)[0]] = prefix_counts.get(rel.split("/", 1)[0], 0) + 1
    checks.eq(group, "uroot.prefix_counts", prefix_counts, EXPECTED_PREFIX_COUNTS)
    evidence["uroot"] = {"path": str(uroot), "file_count": len(files),
                         "prefix_counts": prefix_counts}

    # boot pins
    boot_missing = []
    for rel, (want_bytes, want_sha) in BOOT_FILES.items():
        p = uroot / rel
        if not p.is_file():
            boot_missing.append(rel)
            checks.add(group, f"boot.{Path(rel).name}.exists", False, rel)
            continue
        data = p.read_bytes()
        checks.add(group, f"boot.{p.name}.bytes", len(data) == want_bytes,
                   f"bytes={len(data)} want={want_bytes}")
        checks.add(group, f"boot.{p.name}.sha256", sha256_bytes(data) == want_sha,
                   f"sha256={sha256_bytes(data)} want={want_sha}")
    checks.eq(group, "boot.all_three_present", boot_missing, [])
    evidence["boot_pins"] = {rel: {"bytes": (uroot / rel).stat().st_size,
                                   "sha256": sha256_file(uroot / rel)}
                             for rel in BOOT_FILES if (uroot / rel).is_file()}

    # 3 identical manifest copies
    copy_recs = {}
    for rel in MANIFEST_COPIES:
        p = uroot / rel
        if not p.is_file():
            checks.add(group, f"manifest_copy.{Path(rel).parent.name}.exists", False, rel)
            continue
        data = p.read_bytes()
        sha = sha256_bytes(data)
        copy_recs[rel] = {"bytes": len(data), "sha256": sha}
        checks.add(group, f"manifest_copy.{rel.replace('/', '_')}.not_stale",
                   sha != STALE_MANIFEST_SHA256, f"sha256={sha}")
        checks.eq(group, f"manifest_copy.{rel.replace('/', '_')}.bytes",
                  len(data), CANONICAL_MANIFEST_BYTES)
        checks.eq(group, f"manifest_copy.{rel.replace('/', '_')}.sha256",
                  sha, CANONICAL_MANIFEST_SHA256)
    checks.eq(group, "manifest_copies.present_count", len(copy_recs), 3)
    checks.add(group, "manifest_copies.all_identical",
               len({r["sha256"] for r in copy_recs.values()}) == 1 and len(copy_recs) == 3)
    evidence["manifest_copies"] = copy_recs

    if (uroot / MANIFEST_COPIES[0]).is_file():
        verify_manifest_semantics(
            (uroot / MANIFEST_COPIES[0]).read_bytes(), uroot, checks, evidence
        )

    # shaders
    shader_recs = {}
    for rel, (want_bytes, want_sha) in SHADERS.items():
        p = uroot / rel
        if not p.is_file():
            checks.add(group, f"shader.{p.name}.exists", False, rel)
            continue
        data = p.read_bytes()
        shader_recs[p.name] = {"bytes": len(data), "sha256": sha256_bytes(data)}
        checks.eq(group, f"shader.{p.name}.bytes", len(data), want_bytes)
        checks.eq(group, f"shader.{p.name}.sha256", sha256_bytes(data), want_sha)
    sb_files = sorted(p.name for p in (uroot / "assets/shaders").glob("*.sb")) \
        if (uroot / "assets/shaders").is_dir() else []
    checks.eq(group, "shaders.sb_count", len(sb_files), len(SHADERS))
    evidence["shaders"] = {"set_manifest_sha256": SHADER_SET_MANIFEST_SHA256,
                           "files": shader_recs}

    # fonts / packs
    atlas = sorted((uroot / "analysis/fonts/atlas").glob("*.r8")) \
        if (uroot / "analysis/fonts/atlas").is_dir() else []
    checks.eq(group, "fonts.atlas_page_count", len(atlas), FONT_ATLAS_PAGES)
    packs = sorted(p.name for p in (uroot / "assets/packs").glob("*.dgpack")) \
        if (uroot / "assets/packs").is_dir() else []
    checks.eq(group, "assets.packs", packs, sorted(DGPACKS))
    checks.add(group, "assets.manifest_json_present",
               (uroot / "assets/manifest.json").is_file())
    # header-only entries must not leak into the extracted tree
    for rel in ("sce_sys/param.sfo", "sce_sys/icon0.png", "pkg.gp4"):
        checks.add(group, f"uroot.no_{rel.replace('/', '_')}",
                   not (uroot / rel).exists(), rel)

    # eboot
    egroup = "eboot"
    eboot_path = uroot / "eboot.bin"
    if not eboot_path.is_file():
        checks.add(egroup, "eboot.exists", False, str(eboot_path))
        return
    eboot = eboot_path.read_bytes()
    elf_bytes = elf_path.read_bytes() if elf_path and elf_path.is_file() else None
    eb = scan_eboot_bytes(eboot, elf_bytes)
    evidence["eboot"] = eb
    checks.eq(egroup, "eboot.magic_fself", eb["magic"], FSELF_MAGIC.hex())
    checks.eq(egroup, "eboot.program_files_token_absent", eb["program_files_token_count"], 0)
    checks.eq(egroup, "eboot.clean_shader_token_once", eb["clean_shader_token_count"], 1)
    paths = eb["embedded_elf_paths"]
    checks.eq(egroup, "eboot.embedded_elf_path_count", len(paths), 1)
    if paths:
        checks.eq(egroup, "eboot.embedded_elf_basename",
                  paths[0].replace("\\", "/").rsplit("/", 1)[-1], "drunken_goddess.elf")
    forb = [p for p in FORBIDDEN_EBOOT_PREFIXES if eb["sha256"].startswith(p)]
    checks.add(egroup, "eboot.not_forbidden", not forb,
               f"forbidden={forb}" if forb else eb["sha256"])
    if elf_bytes is not None:
        proof = eb["embedded_elf_proof"]
        checks.add(egroup, "eboot.embedded_elf_bytes_ratio_ge_0.5",
                   proof["ratio"] >= 0.5,
                   f"matched={proof['matched_bytes']}/{proof['elf_bytes']} ratio={proof['ratio']}")
        full_segs = [s for s in proof["segments"] if s.get("full")]
        checks.add(egroup, "eboot.embedded_elf_code_rodata_full_match",
                   len(full_segs) >= 1 and proof["matched_bytes"] >= 4000000,
                   f"full_segments={len(full_segs)} matched_bytes={proof['matched_bytes']}")


def verify_elf(elf_path: Path, expect_sha: str, expect_bytes: int, checks: Checks,
               evidence: dict[str, Any]) -> None:
    group = "elf"
    if not elf_path.is_file():
        checks.add(group, "elf.exists", False, str(elf_path))
        return
    data = elf_path.read_bytes()
    info = scan_elf_bytes(data)
    evidence["elf"] = {k: v for k, v in info.items() if k != "host_path_tokens"}
    evidence["elf"]["host_path_tokens"] = info["host_path_tokens"]
    checks.eq(group, "elf.bytes", info["bytes"], expect_bytes)
    checks.eq(group, "elf.sha256", info["sha256"], expect_sha)
    forb = [p for p in FORBIDDEN_ELF_PREFIXES if info["sha256"].startswith(p)]
    checks.add(group, "elf.not_forbidden", not forb,
               f"forbidden={forb}" if forb else info["sha256"])
    checks.add(group, "elf.known_candidate", info["sha256"] in KNOWN_CANDIDATE_ELFS,
               KNOWN_CANDIDATE_ELFS.get(info["sha256"], ["unknown"])[1])
    checks.eq(group, "elf.magic", info["magic"], ELF_MAGIC.hex())
    checks.eq(group, "elf.e_type_et_dyn", info.get("e_type"), ET_DYN)
    checks.eq(group, "elf.e_machine_x86_64", info.get("e_machine"), EM_X86_64)
    host_found = {k: v for k, v in info["host_path_tokens"].items() if v}
    checks.eq(group, "elf.host_path_tokens_absent", host_found, {})
    checks.eq(group, "elf.clean_shader_token_once", info["clean_shader_token_count"], 1)
    checks.eq(group, "elf.dg_ps4_shader_dir_env_once",
              info["dg_ps4_shader_dir_env_count"], 1)


# ---------------------------------------------------------------------------
# optional build outputs
# ---------------------------------------------------------------------------
def verify_stage(stage: Path, checks: Checks, evidence: dict[str, Any]) -> None:
    group = "stage"
    if not stage.is_dir():
        checks.add(group, "stage.exists", False, str(stage))
        return
    files = [p for p in stage.rglob("*") if p.is_file()]
    checks.eq(group, "stage.file_count", len(files), 424)  # 423 staged + pkg.gp4
    sfo = stage / "sce_sys/param.sfo"
    if not sfo.is_file():
        checks.add(group, "stage.param_sfo_exists", False, str(sfo))
    else:
        text = sfo.read_bytes().decode("latin1")
        for token in (CONTENT_ID, TITLE_ID, TITLE, "APP_VER", "VERSION", VERSION):
            checks.add(group, f"stage.param_sfo_has_{token[:24]}", token in text, token)
        upper = text.upper()
        for bad in ("TEST-INCOMPLETE", "NOT-RELEASE", "INTERIM"):
            checks.add(group, f"stage.param_sfo_no_{bad}", bad not in upper, bad)
        evidence["param_sfo"] = {"bytes": sfo.stat().st_size,
                                 "sha256": sha256_file(sfo)}
    gp4 = stage / "pkg.gp4"
    if not gp4.is_file():
        checks.add(group, "stage.pkg_gp4_exists", False, str(gp4))
    else:
        text = gp4.read_bytes().decode("latin1")
        checks.add(group, "stage.pkg_gp4_content_id", CONTENT_ID in text)
        checks.add(group, "stage.pkg_gp4_no_test_label",
                   "TEST-INCOMPLETE" not in text.upper()
                   and "NOT-RELEASE" not in text.upper())
        checks.add(group, "stage.pkg_gp4_no_launch_args",
                   "launch-args" not in text.lower()
                   and "launch_args" not in text.lower())
        evidence["pkg_gp4"] = {"bytes": gp4.stat().st_size,
                               "sha256": sha256_file(gp4)}


def verify_report(report_path: Path, expect_elf_sha: str, expect_elf_bytes: int,
                  pkg_path: Path | None, checks: Checks, evidence: dict[str, Any]) -> None:
    group = "report"
    if not report_path.is_file():
        checks.add(group, "report.exists", False, str(report_path))
        return
    r = load_json(report_path)
    evidence["report"] = {
        "path": str(report_path),
        "sha256": sha256_file(report_path),
        "status": r.get("status"),
        "pkg": {k: (r.get("package") or {}).get(k) for k in ("name", "bytes", "sha256", "magic")},
    }
    checks.eq(group, "report.schema", r.get("schema"), "dg.ps4-package-report/1")
    checks.eq(group, "report.status", r.get("status"), "ok")
    checks.eq(group, "report.mode", r.get("mode"), "full")
    checks.eq(group, "report.dry_run", r.get("dry_run"), False)
    checks.eq(group, "report.extra_asset_file_count", r.get("extra_asset_file_count"), 321)
    checks.eq(group, "report.extra_asset_total_bytes", r.get("extra_asset_total_bytes"), 191388946)
    st = r.get("staging") or {}
    checks.eq(group, "report.staging.file_count", st.get("file_count"), 423)
    checks.eq(group, "report.staging.asset_file_count", st.get("asset_file_count"), 96)
    checks.eq(group, "report.staging.extra_asset_file_count",
              st.get("extra_asset_file_count"), 321)
    checks.eq(group, "report.staging.extras_len", len(st.get("extras") or []), 321)
    checks.eq(group, "report.staging.files_len", len(st.get("files") or []), 423)
    checks.eq(group, "report.staging.assets_len", len(st.get("assets") or []), 96)
    val = r.get("validation") or {}
    pv = val.get("pkg_validate") or {}
    checks.eq(group, "report.pkg_validate.exit_code", pv.get("exit_code"), 0)
    checks.eq(group, "report.pkg_validate.ok_checks", pv.get("ok_checks"), 28)
    checks.eq(group, "report.pkg_validate.fail_checks", pv.get("fail_checks"), 0)
    checks.eq(group, "report.pkg_validate.ok_types", pv.get("ok_types"),
              {"Hash": 25, "Limit": 1, "Signature": 2})
    pe = val.get("pkg_extract") or {}
    checks.eq(group, "report.pkg_extract.exit_code", pe.get("exit_code"), 0)
    checks.eq(group, "report.pkg_extract.checked_files", pe.get("checked_files"), 421)
    checks.eq(group, "report.pkg_extract.matched_files", pe.get("matched_files"), 421)
    checks.eq(group, "report.pkg_extract.mismatches", pe.get("mismatches"), [])
    pl = val.get("pkg_listentries") or {}
    checks.eq(group, "report.pkg_listentries.entries", pl.get("entries"), 14)
    checks.add(group, "report.pkg_listentries.has_param_sfo", pl.get("has_param_sfo") is True)
    checks.add(group, "report.pkg_listentries.has_icon0_png", pl.get("has_icon0_png") is True)
    app = r.get("app") or {}
    elf = app.get("elf") or {}
    checks.eq(group, "report.app.elf.sha256", elf.get("sha256"), expect_elf_sha)
    checks.eq(group, "report.app.elf.bytes", elf.get("bytes"), expect_elf_bytes)
    checks.eq(group, "report.app.elf.magic", elf.get("magic"), ELF_MAGIC.hex())
    checks.eq(group, "report.app.fself", app.get("fself"), "created-from-elf")
    eboot = app.get("eboot") or {}
    checks.eq(group, "report.app.eboot.magic", eboot.get("magic"), FSELF_MAGIC.hex())
    pkg = r.get("package") or {}
    checks.eq(group, "report.package.magic", pkg.get("magic"), PKG_MAGIC.hex())
    checks.eq(group, "report.package.bytes", pkg.get("bytes"), CANONICAL_PKG_BYTES)
    if pkg_path and pkg_path.is_file():
        checks.eq(group, "report.package.bytes_vs_file", pkg_path.stat().st_size,
                  pkg.get("bytes"))
        checks.eq(group, "report.package.sha256_vs_file", sha256_file(pkg_path),
                  pkg.get("sha256"))


def parse_build_info(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def verify_build_info(path: Path, expect_elf_sha: str, expect_elf_bytes: int,
                      uroot: Path | None, checks: Checks, evidence: dict[str, Any]) -> None:
    group = "build_info"
    if not path.is_file():
        checks.add(group, "build_info.exists", False, str(path))
        return
    bi = parse_build_info(path)
    evidence["build_info"] = bi
    checks.eq(group, "build_info.packaging", bi.get("packaging"), "ok")
    checks.eq(group, "build_info.split_release", bi.get("split_release"), "0")
    checks.eq(group, "build_info.render_ps4_gnm", bi.get("render_ps4_gnm"), "ON")
    checks.eq(group, "build_info.package_mode", bi.get("package_mode"), "full")
    checks.eq(group, "build_info.elf_sha256", bi.get("elf_sha256"), expect_elf_sha)
    checks.eq(group, "build_info.elf_bytes", bi.get("elf_bytes"), str(expect_elf_bytes))
    checks.eq(group, "build_info.extra_file_count", bi.get("extra_file_count"), "321")
    checks.eq(group, "build_info.extra_file_list_count",
              bi.get("extra_file_list_count"), "313")
    checks.eq(group, "build_info.prepared_movies_manifest_sha256",
              bi.get("prepared_movies_manifest_sha256"), CANONICAL_MANIFEST_SHA256)
    if uroot:
        eb = uroot / "eboot.bin"
        if eb.is_file():
            checks.eq(group, "build_info.eboot_sha256_vs_uroot", bi.get("eboot_sha256"),
                      sha256_file(eb))
            checks.eq(group, "build_info.eboot_bytes_vs_uroot", bi.get("eboot_bytes"),
                      str(eb.stat().st_size))
        else:
            checks.add(group, "build_info.uroot_eboot_exists", False, str(eb))


def verify_pkg(pkg_path: Path, expect_sha: str | None, expect_bytes: int | None,
               checks: Checks, evidence: dict[str, Any]) -> None:
    group = "pkg"
    if not pkg_path.is_file():
        checks.add(group, "pkg.exists", False, str(pkg_path))
        return
    size = pkg_path.stat().st_size
    with pkg_path.open("rb") as fh:
        magic = fh.read(4)
    sha = sha256_file(pkg_path)
    evidence["pkg"] = {"path": str(pkg_path), "bytes": size, "sha256": sha,
                       "magic": magic.hex()}
    checks.eq(group, "pkg.magic", magic.hex(), PKG_MAGIC.hex())
    if expect_sha:
        checks.eq(group, "pkg.sha256_declared", sha, expect_sha)
    if expect_bytes is not None:
        checks.eq(group, "pkg.bytes_declared", size, expect_bytes)
    forb = [p for p in FORBIDDEN_PKG_PREFIXES if sha.startswith(p)]
    checks.add(group, "pkg.not_forbidden", not forb,
               f"forbidden={forb}" if forb else sha)
    checks.add(group, "pkg.single_file_name",
               pkg_path.name.endswith(".pkg") and ".part" not in pkg_path.name.lower()
               and "TEST-INCOMPLETE" not in pkg_path.name and "NOT-RELEASE" not in pkg_path.name,
               pkg_path.name)


# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="agent-44 p93 runtime-entry / staging / final v2.1 verifier",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--uroot", type=Path, help="extracted PKG uroot directory")
    p.add_argument("--stage", type=Path, help="package staging dir (param.sfo/pkg.gp4)")
    p.add_argument("--elf", type=Path, help="final ELF file (byte scan + eboot embed proof)")
    p.add_argument("--repo", type=Path, help="repo root for p20 evidence pins")
    p.add_argument("--report", type=Path, help="out/package-report.json")
    p.add_argument("--build-info", type=Path, help="out/build-info.txt")
    p.add_argument("--pkg", type=Path, help="final single-file .pkg")
    p.add_argument("--expect-elf-sha256", default=DEFAULT_EXPECT_ELF_SHA256)
    p.add_argument("--expect-elf-bytes", type=int, default=DEFAULT_EXPECT_ELF_BYTES)
    p.add_argument("--expect-pkg-sha256", default=None)
    p.add_argument("--expect-pkg-bytes", type=int, default=None)
    p.add_argument("--out", type=Path, help="write JSON evidence report here")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not any((args.uroot, args.stage, args.repo, args.report, args.build_info, args.pkg)):
        print("error: at least one of --uroot/--stage/--repo/--report/--build-info/--pkg required",
              file=sys.stderr)
        return 2
    expect_sha = str(args.expect_elf_sha256).lower().strip()
    if len(expect_sha) != 64 or any(c not in "0123456789abcdef" for c in expect_sha):
        print(f"error: invalid --expect-elf-sha256 {expect_sha!r}", file=sys.stderr)
        return 2

    checks = Checks()
    evidence: dict[str, Any] = {
        "schema": SCHEMA,
        "agent": AGENT,
        "task": "p93",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "inputs": {
            "uroot": str(args.uroot) if args.uroot else None,
            "stage": str(args.stage) if args.stage else None,
            "elf": str(args.elf) if args.elf else None,
            "repo": str(args.repo) if args.repo else None,
            "report": str(args.report) if args.report else None,
            "build_info": str(args.build_info) if args.build_info else None,
            "pkg": str(args.pkg) if args.pkg else None,
            "expect_elf_sha256": expect_sha,
            "expect_elf_bytes": args.expect_elf_bytes,
        },
    }

    if args.repo:
        if not args.repo.is_dir():
            checks.add("p20", "repo.exists", False, str(args.repo))
        else:
            verify_p20_repo(args.repo, checks, evidence)
    if args.elf:
        verify_elf(args.elf, expect_sha, args.expect_elf_bytes, checks, evidence)
    if args.uroot:
        if not args.uroot.is_dir():
            checks.add("uroot", "uroot.exists", False, str(args.uroot))
        else:
            verify_uroot(args.uroot, args.elf, expect_sha, args.expect_elf_bytes,
                         checks, evidence)
    if args.stage:
        verify_stage(args.stage, checks, evidence)
    if args.report:
        verify_report(args.report, expect_sha, args.expect_elf_bytes, args.pkg,
                      checks, evidence)
    if args.build_info:
        verify_build_info(args.build_info, expect_sha, args.expect_elf_bytes,
                          args.uroot, checks, evidence)
    if args.pkg:
        verify_pkg(args.pkg, args.expect_pkg_sha256, args.expect_pkg_bytes,
                   checks, evidence)

    summary = {
        "total": len(checks.items),
        "passed": len(checks.items) - len(checks.failed),
        "failed": len(checks.failed),
    }
    evidence["checks"] = checks.items
    evidence["summary"] = summary
    evidence["failed_checks"] = [f"{c['group']}.{c['id']}: {c['detail']}" for c in checks.failed]
    evidence["passed"] = checks.passed

    for c in checks.items:
        mark = "PASS" if c["ok"] else "FAIL"
        if not c["ok"]:
            print(f"[{mark}] {c['group']}.{c['id']}: {c['detail']}")
    print(f"AGENT44_P93_{'PASS' if checks.passed else 'FAIL'} "
          f"total={summary['total']} passed={summary['passed']} failed={summary['failed']}")

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(evidence, indent=2, sort_keys=False) + "\n",
                            encoding="utf-8")
    return 0 if checks.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
