#!/usr/bin/env python3
"""Fail-closed byte audit of an extracted single-file PS4 PKG + embedded ELF.

Agent-13 (p95 helper) extension of the p93 fail-closed verifier
(`tools/ps4/p93/agent13/verify_final_pkg_agent13.py`) for the corrected v2.1
successor candidates built by agent-19 on agent-45:

  * 515bfc8f... (2,784,952,320 B) -> ELF 9f39fd06 (8,561,560 B, canonical
    p95+p87 5ad3c14a + p16 post-closure delta 7fbce423, OPENH264=OFF)
  * 961a4c82... (2,785,411,072 B) -> ELF 881542f9 (9,092,056 B, same source
    delta + OpenH264 ON decoder, WelsCreateDecoder present)

Everything is checked against the *extracted* /app0 tree and the local
out/ metadata files, independent of the build host:

  * ELF/eboot: expected sha256/bytes, zero Windows host-path tokens, exactly
    one NUL-delimited /app0/assets/shaders, every literal /app0 path used by
    the ELF exists in the extracted uroot (the optional /app0 fallback
    manifest path may be absent).
  * Optional OpenH264 decoder tokens (--require-openh264-decoder) or OFF
    tokens (--require-no-openh264-decoder).
  * 3 boot-pin files with pinned sha256/bytes (interim crash root cause).
  * 3 identical uniform720 prepared_movies_manifest.json copies (370f53cf,
    292,017 B), semantic checks, recomputed pack_digest a670e088, 85 loose +
    85 assets/video mp4 payloads matching manifest sha256/bytes.
  * 7 GNM .sb shaders with pinned sha256.
  * package-report.json: 321 extras (analysis 184, movies 86, data 43,
    assets 8), 423 staged files, 96 asset files, extras total 191,388,946 B;
    every report extra matched against the extracted bytes.
  * build-info.txt: packaging ok, split_release=0, render_ps4_gnm=ON, pins.

Usage:
  python audit_corrected_pkg_agent13.py --uroot <extracted uroot> \
      --elf <out/drunken_goddess.elf> --report <out/package-report.json> \
      --build-info <out/build-info.txt> --pkg-sha256 <hex> --pkg-bytes <int> \
      --expect-elf-sha <hex> --expect-elf-bytes <int> \
      --expect-eboot-bytes <int> [--require-openh264-decoder] [--json-out f]

Exit code 0 = PASS, 1 = FAIL.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HOST_TOKENS = (b"C:/", b"C:\\", b"D:/", b"Program Files", b"\\Users\\")
CLEAN_SHADER_TOKEN = b"/app0/assets/shaders"
OPTIONAL_APP0_PATHS = {"/app0/prepared_movies_manifest.json"}

BOOT_PINS = {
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

SHADER_PINS = {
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

MANIFEST_COPIES = (
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)
MANIFEST_SHA256 = (
    "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
)
STALE_ACTION_MANIFEST_SHA_PREFIX = "1df0c144"
MANIFEST_BYTES = 292017
PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
SOURCE_MANIFEST_SHA = "5a3c8e2b"
MOVIE_COUNT = 85
MOVIES_TOTAL_BYTES = 118386369
CHECK_FLAGS = (
    "probe",
    "faststart",
    "decode",
    "frames",
    "fps",
    "duration",
    "audio",
    "no_ctts",
)

EXTRAS_PREFIX_COUNTS = {"analysis": 184, "movies": 86, "data": 43, "assets": 8}
EXPECTED_EXTRAS = 321
EXPECTED_STAGING_FILES = 423
EXPECTED_ASSET_FILES = 96
EXPECTED_EXTRAS_BYTES = 191388946


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(4 * 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


def parse_build_info(path: Path) -> dict[str, str]:
    info: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            info[k.strip()] = v.strip()
    return info


class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, object]] = []

    def add(self, group: str, name: str, ok: bool, detail: str = "") -> None:
        self.items.append(
            {"group": group, "name": name, "ok": bool(ok), "detail": detail}
        )

    def eq(self, group: str, name: str, got: object, want: object) -> None:
        self.items.append(
            {
                "group": group,
                "name": name,
                "ok": got == want,
                "detail": f"got={got!r} want={want!r}",
            }
        )


def nul_strings(data: bytes) -> set[str]:
    out: set[str] = set()
    for part in data.split(b"\x00"):
        if 3 <= len(part) <= 200 and all(32 <= c < 127 for c in part):
            out.add(part.decode("ascii"))
    return out


def mp4_dimensions(path: Path) -> tuple[int, int] | None:
    """Read the first non-zero tkhd width/height (16.16 fixed) in moov."""
    data = path.read_bytes()
    pos = 0
    end = len(data)
    while pos + 8 <= end:
        size = int.from_bytes(data[pos : pos + 4], "big")
        kind = data[pos + 4 : pos + 8]
        hdr = 8
        if size == 1:
            size = int.from_bytes(data[pos + 8 : pos + 16], "big")
            hdr = 16
        if size < hdr:
            break
        if kind == b"moov":
            moov = data[pos + hdr : pos + size]
            p = 0
            while p + 8 <= len(moov):
                s2 = int.from_bytes(moov[p : p + 4], "big")
                k2 = moov[p + 4 : p + 8]
                if s2 < 8:
                    break
                if k2 == b"trak":
                    trak = moov[p + 8 : p + s2]
                    q = 0
                    while q + 8 <= len(trak):
                        s3 = int.from_bytes(trak[q : q + 4], "big")
                        k3 = trak[q + 4 : q + 8]
                        if s3 < 8:
                            break
                        if k3 == b"tkhd" and s3 >= 92:
                            payload = trak[q + 8 : q + s3]
                            w_off = 88 if payload and payload[0] == 1 else 76
                            if len(payload) >= w_off + 8:
                                w = int.from_bytes(payload[w_off : w_off + 4], "big") >> 16
                                h = int.from_bytes(payload[w_off + 4 : w_off + 8], "big") >> 16
                                if w and h:
                                    return (w, h)
                        q += s3
                p += s2
            return None
        pos += size
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--elf", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--build-info", required=True)
    ap.add_argument("--pkg-sha256", required=True)
    ap.add_argument("--pkg-bytes", type=int, required=True)
    ap.add_argument("--expect-elf-sha", required=True)
    ap.add_argument("--expect-elf-bytes", type=int, required=True)
    ap.add_argument("--expect-eboot-bytes", type=int, required=True)
    ap.add_argument("--require-openh264-decoder", action="store_true")
    ap.add_argument("--require-no-openh264-decoder", action="store_true")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    if args.require_openh264_decoder and args.require_no_openh264_decoder:
        ap.error("choose at most one OpenH264 requirement flag")

    uroot = Path(args.uroot)
    checks = Checks()
    ev: dict[str, object] = {
        "tool": "agent13 p95 audit_corrected_pkg_agent13",
        "uroot": str(uroot),
        "expected": {
            "pkg_sha256": args.pkg_sha256.lower(),
            "pkg_bytes": args.pkg_bytes,
            "elf_sha256": args.expect_elf_sha.lower(),
            "elf_bytes": args.expect_elf_bytes,
            "eboot_bytes": args.expect_eboot_bytes,
        },
    }

    # ----- ELF -------------------------------------------------------------
    elf = Path(args.elf)
    elf_data = elf.read_bytes()
    elf_sha = sha256_bytes(elf_data)
    checks.eq("elf", "elf.sha256", elf_sha, args.expect_elf_sha.lower())
    checks.eq("elf", "elf.bytes", len(elf_data), args.expect_elf_bytes)
    for tok in HOST_TOKENS:
        n = elf_data.count(tok)
        checks.eq("elf", f"elf.host_token.{tok.decode('latin1')}", n, 0)
    checks.eq("elf", "elf.clean_shader_token_count", elf_data.count(CLEAN_SHADER_TOKEN), 1)
    checks.eq(
        "elf",
        "elf.clean_shader_token_nul_delimited",
        elf_data.count(CLEAN_SHADER_TOKEN + b"\x00"),
        1,
    )
    checks.eq("elf", "elf.mangled_shader_token", elf_data.count(b"Git/app0/assets/shaders"), 0)
    wels = elf_data.count(b"WelsCreateDecoder")
    isvc = elf_data.count(b"ISVCDecoder")
    ps4_hook = elf_data.count(b"ps4-openh264-software-decode")
    ev["openh264_tokens"] = {
        "WelsCreateDecoder": wels,
        "ISVCDecoder": isvc,
        "ps4-openh264-software-decode": ps4_hook,
        "OpenH264": elf_data.count(b"OpenH264"),
    }
    if args.require_openh264_decoder:
        checks.add("elf", "elf.open264_decoder_present", wels >= 1 and ps4_hook >= 1,
                   f"WelsCreateDecoder={wels} ps4-openh264-software-decode={ps4_hook}")
    if args.require_no_openh264_decoder:
        checks.eq("elf", "elf.open264_decoder_absent_wels", wels, 0)
        checks.eq("elf", "elf.open264_decoder_absent_ps4_hook", ps4_hook, 0)
    elf_app0 = sorted(s for s in nul_strings(elf_data) if s.startswith("/app0"))
    ev["elf_app0_refs"] = elf_app0
    for ref in elf_app0:
        rel = ref[len("/app0") :].lstrip("/")
        if not rel:
            continue
        target = uroot / rel
        if ref in OPTIONAL_APP0_PATHS:
            checks.add(
                "elf",
                f"elf.app0_ref_optional.{ref}",
                True,
                f"fallback candidate; exists={target.exists()}",
            )
        else:
            checks.add(
                "elf",
                f"elf.app0_ref_exists.{ref}",
                target.exists(),
                f"uroot/{rel}",
            )

    # ----- eboot -----------------------------------------------------------
    bi = parse_build_info(Path(args.build_info))
    eb_path = uroot / "eboot.bin"
    if eb_path.is_file():
        eb = eb_path.read_bytes()
        checks.eq("eboot", "eboot.sha256", sha256_bytes(eb), bi.get("eboot_sha256", ""))
        checks.eq("eboot", "eboot.bytes", len(eb), args.expect_eboot_bytes)
        checks.eq("eboot", "eboot.bytes_vs_build_info", len(eb), int(bi.get("eboot_bytes", "-1")))
        checks.eq("eboot", "eboot.program_files_token", eb.count(b"Program Files"), 0)
        checks.eq("eboot", "eboot.mangled_shader_token", eb.count(b"Git/app0/assets/shaders"), 0)
        checks.eq("eboot", "eboot.clean_shader_token", eb.count(CLEAN_SHADER_TOKEN), 1)
        checks.eq(
            "eboot",
            "eboot.clean_shader_token_nul_delimited",
            eb.count(CLEAN_SHADER_TOKEN + b"\x00"),
            1,
        )
        cpos = []
        start = 0
        while True:
            i = eb.find(b"C:/", start)
            if i < 0:
                break
            cpos.append(i)
            start = i + 1
        ctx_ok = True
        for i in cpos:
            ctx = eb[max(0, i - 64) : i + 160]
            if b"drunken_goddess.elf" not in ctx:
                ctx_ok = False
        checks.eq("eboot", "eboot.c_slash_only_create_fself_metadata", ctx_ok, True)
        checks.add(
            "eboot",
            "eboot.c_slash_count",
            len(cpos) <= 1,
            f"count={len(cpos)} (create-fself -in metadata only)",
        )
    else:
        checks.add("eboot", "eboot.present", False, str(eb_path))

    # ----- boot pins -------------------------------------------------------
    for rel, (want_bytes, want_sha) in BOOT_PINS.items():
        p = uroot / rel
        if p.is_file():
            got_sha, got_bytes = sha256_file(p)
            checks.eq("bootpins", f"bootpin.{rel}.sha256", got_sha, want_sha)
            checks.eq("bootpins", f"bootpin.{rel}.bytes", got_bytes, want_bytes)
        else:
            checks.add("bootpins", f"bootpin.{rel}.present", False, str(p))

    # ----- prepared movies manifest (3 identical copies) -------------------
    man_shas: set[str] = set()
    man_bytes: set[int] = set()
    for rel in MANIFEST_COPIES:
        p = uroot / rel
        if p.is_file():
            s, n = sha256_file(p)
            man_shas.add(s)
            man_bytes.add(n)
            checks.eq("movies", f"manifest.{rel}.sha256", s, MANIFEST_SHA256)
            checks.eq("movies", f"manifest.{rel}.bytes", n, MANIFEST_BYTES)
        else:
            checks.add("movies", f"manifest.{rel}.present", False, str(p))
    checks.eq("movies", "manifest.three_copies_same_sha", len(man_shas), 1)
    checks.eq("movies", "manifest.three_copies_same_bytes", len(man_bytes), 1)
    checks.add(
        "movies",
        "manifest.not_stale_action_policy",
        bool(man_shas)
        and all(not s.startswith(STALE_ACTION_MANIFEST_SHA_PREFIX) for s in man_shas),
        f"shas={sorted(man_shas)} stale_prefix={STALE_ACTION_MANIFEST_SHA_PREFIX}",
    )
    man_path = uroot / MANIFEST_COPIES[0]
    if man_path.is_file():
        man = json.loads(man_path.read_text(encoding="utf-8"))
        checks.eq("movies", "manifest.schema", man.get("schema"), "dgps4.prepared-movies.v1")
        checks.eq("movies", "manifest.policy", man.get("policy"), "uniform720")
        summ = man.get("summary") or {}
        checks.eq("movies", "manifest.summary.inputs", summ.get("inputs"), MOVIE_COUNT)
        checks.eq("movies", "manifest.summary.outputs", summ.get("outputs"), MOVIE_COUNT)
        checks.eq("movies", "manifest.summary.passed", summ.get("passed"), MOVIE_COUNT)
        checks.eq("movies", "manifest.summary.failed", summ.get("failed"), 0)
        checks.eq("movies", "manifest.summary.escalated", summ.get("escalated"), 0)
        checks.eq("movies", "manifest.summary.actions", summ.get("actions"), {"transcode": MOVIE_COUNT})
        checks.eq(
            "movies",
            "manifest.summary.output_resolutions",
            summ.get("output_resolutions"),
            {"1280x720": MOVIE_COUNT},
        )
        checks.eq(
            "movies",
            "manifest.summary.output_video_profiles",
            summ.get("output_video_profiles"),
            {"High@L4.0": MOVIE_COUNT},
        )
        checks.eq(
            "movies",
            "manifest.summary.checks",
            summ.get("checks"),
            {f"{k}_ok": MOVIE_COUNT for k in CHECK_FLAGS},
        )
        checks.eq("movies", "manifest.summary.output_bytes", summ.get("output_bytes"), MOVIES_TOTAL_BYTES)
        checks.eq(
            "movies",
            "manifest.summary.pack_digest_sha256",
            str(summ.get("pack_digest_sha256", "")).lower(),
            PACK_DIGEST,
        )
        src = man.get("source_manifest") or {}
        checks.add(
            "movies",
            "manifest.source_manifest_sha_prefix",
            str(src.get("sha256", "")).lower().startswith(SOURCE_MANIFEST_SHA),
            str(src.get("sha256", ""))[:16],
        )
        checks.eq("movies", "manifest.source_manifest.videos", src.get("videos"), MOVIE_COUNT)
        vids = man.get("videos") or []
        checks.eq("movies", "manifest.videos_len", len(vids), MOVIE_COUNT)
        digest_lines: list[tuple[int, str]] = []
        bad_rec: list[str] = []
        bad_mov: list[str] = []
        bad_copy: list[str] = []
        bad_dim: list[str] = []
        for rec in vids:
            idx = rec.get("index")
            out = rec.get("output") or {}
            inp = rec.get("input") or {}
            vf = rec.get("verify") or {}
            if not isinstance(idx, int) or rec.get("output_relpath") != f"movies/movie_{idx:02d}.mp4":
                bad_rec.append(f"index/relpath {idx}/{rec.get('output_relpath')}")
                continue
            if (
                rec.get("action") != "transcode"
                or rec.get("ok") is not True
                or rec.get("errors") != []
                or any(vf.get(k) is not True for k in CHECK_FLAGS)
                or out.get("profile") != "High"
                or out.get("level") != 40
                or out.get("width") != 1280
                or out.get("height") != 720
            ):
                bad_rec.append(f"idx={idx}")
            digest_lines.append(
                (
                    idx,
                    f"{idx}\t{rec.get('action')}\t{inp.get('sha256')}\t{out.get('sha256')}\t{out.get('bytes')}\n",
                )
            )
            for rel in (f"movies/movie_{idx:02d}.mp4", f"assets/video/movie_{idx:02d}.mp4"):
                p = uroot / rel
                if not p.is_file():
                    (bad_mov if rel.startswith("movies/") else bad_copy).append(f"{rel} missing")
                    continue
                s, n = sha256_file(p)
                if s != str(out.get("sha256", "")).lower() or n != out.get("bytes"):
                    (bad_mov if rel.startswith("movies/") else bad_copy).append(f"{rel} {n}/{s[:12]}")
            if mp4_dimensions(uroot / f"movies/movie_{idx:02d}.mp4") != (1280, 720):
                bad_dim.append(f"movie_{idx:02d}")
        checks.eq(
            "movies",
            "manifest.indices_0_84",
            sorted(r.get("index") for r in vids if isinstance(r.get("index"), int)),
            list(range(MOVIE_COUNT)),
        )
        checks.eq("movies", "manifest.records_bad", bad_rec, [])
        recomputed = sha256_bytes("".join(line for _, line in sorted(digest_lines)).encode("utf-8"))
        checks.eq("movies", "manifest.recomputed_pack_digest", recomputed, PACK_DIGEST)
        checks.eq("movies", "movies.payload_mismatches", bad_mov, [])
        checks.eq("movies", "movies.assets_video_copy_mismatches", bad_copy, [])
        checks.eq("movies", "movies.tkhd_dims_1280x720_bad", bad_dim, [])
        checks.eq(
            "movies",
            "movies.total_bytes",
            sum(int((r.get("output") or {}).get("bytes") or 0) for r in vids),
            MOVIES_TOTAL_BYTES,
        )
        loose_count = len(list((uroot / "movies").glob("movie_*.mp4")))
        assets_count = len(list((uroot / "assets" / "video").glob("movie_*.mp4")))
        checks.eq("movies", "movies.loose_count", loose_count, MOVIE_COUNT)
        checks.eq("movies", "movies.assets_video_count", assets_count, MOVIE_COUNT)
    else:
        checks.add("movies", "manifest.parseable", False, str(man_path))

    # ----- 7 shaders -------------------------------------------------------
    for rel, (want_bytes, want_sha) in SHADER_PINS.items():
        p = uroot / rel
        if p.is_file():
            s, n = sha256_file(p)
            checks.eq("shaders", f"shader.{rel}.sha256", s, want_sha)
            checks.eq("shaders", f"shader.{rel}.bytes", n, want_bytes)
        else:
            checks.add("shaders", f"shader.{rel}.present", False, str(p))
    present_sb = sorted(
        str(p.relative_to(uroot)).replace("\\", "/")
        for p in (uroot / "assets" / "shaders").glob("*.sb")
    )
    checks.eq("shaders", "shaders.exact_sb_set", present_sb, sorted(SHADER_PINS))

    # ----- package report vs extracted bytes -------------------------------
    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    checks.eq("report", "report.schema", report.get("schema"), "dg.ps4-package-report/1")
    checks.eq("report", "report.status", report.get("status"), "ok")
    checks.eq("report", "report.mode", report.get("mode"), "full")
    checks.eq("report", "report.extra_asset_file_count", report.get("extra_asset_file_count"), EXPECTED_EXTRAS)
    checks.eq("report", "report.extra_asset_total_bytes", report.get("extra_asset_total_bytes"), EXPECTED_EXTRAS_BYTES)
    st = report.get("staging") or {}
    extras = st.get("extras") or []
    files = st.get("files") or []
    checks.eq("report", "report.staging.extras_len", len(extras), EXPECTED_EXTRAS)
    checks.eq("report", "report.staging.files_len", len(files), EXPECTED_STAGING_FILES)
    checks.eq("report", "report.staging.asset_file_count", st.get("asset_file_count"), EXPECTED_ASSET_FILES)
    pref: dict[str, int] = {}
    for e in extras:
        top = str(e.get("path", "")).split("/", 1)[0]
        pref[top] = pref.get(top, 0) + 1
    checks.eq("report", "report.extras_prefix_counts", pref, EXTRAS_PREFIX_COUNTS)
    pkg = report.get("package") or {}
    checks.eq("report", "report.package.sha256", str(pkg.get("sha256", "")).lower(), args.pkg_sha256.lower())
    checks.eq("report", "report.package.bytes", pkg.get("bytes"), args.pkg_bytes)
    app = report.get("app") or {}
    if isinstance(app, dict) and app:
        aelf = app.get("elf") or {}
        aeb = app.get("eboot") or {}
        checks.eq("report", "report.app.elf.sha256", str(aelf.get("sha256", "")).lower(), args.expect_elf_sha.lower())
        checks.eq("report", "report.app.elf.bytes", aelf.get("bytes"), args.expect_elf_bytes)
        checks.eq("report", "report.app.eboot.sha256", str(aeb.get("sha256", "")).lower(), bi.get("eboot_sha256", ""))
        checks.eq("report", "report.app.fself", app.get("fself"), "created-from-elf")
    bad_extras: list[str] = []
    for e in extras:
        rel = str(e.get("path", ""))
        p = uroot / rel
        if not p.is_file():
            bad_extras.append(f"{rel} missing")
            continue
        s, n = sha256_file(p)
        if s != str(e.get("sha256", "")).lower() or n != e.get("bytes"):
            bad_extras.append(f"{rel} {n}/{s[:12]} != {e.get('bytes')}/{str(e.get('sha256'))[:12]}")
    checks.eq("report", "report.extras_extracted_mismatches", bad_extras, [])
    pv = ((report.get("validation") or {}).get("pkg_extract") or {})
    checks.eq("report", "report.pkg_extract.checked_files", pv.get("checked_files"), 421)
    checks.eq("report", "report.pkg_extract.matched_files", pv.get("matched_files"), 421)
    checks.eq("report", "report.pkg_extract.mismatches", pv.get("mismatches"), [])
    pval = pkg.get("pkg_validate") or {}
    checks.eq("report", "report.pkg_validate.exit_code", pval.get("exit_code"), 0)
    checks.eq("report", "report.pkg_validate.ok_checks", pval.get("ok_checks"), 28)
    checks.eq("report", "report.pkg_validate.fail_checks", pval.get("fail_checks"), 0)

    # ----- build-info ------------------------------------------------------
    checks.eq("build_info", "build_info.elf_sha256", bi.get("elf_sha256", ""), args.expect_elf_sha.lower())
    checks.eq("build_info", "build_info.elf_bytes", bi.get("elf_bytes", ""), str(args.expect_elf_bytes))
    checks.eq("build_info", "build_info.packaging", bi.get("packaging"), "ok")
    checks.eq("build_info", "build_info.split_release", bi.get("split_release"), "0")
    checks.eq("build_info", "build_info.render_ps4_gnm", bi.get("render_ps4_gnm"), "ON")
    checks.eq("build_info", "build_info.extra_file_count", bi.get("extra_file_count"), str(EXPECTED_EXTRAS))
    checks.eq("build_info", "build_info.extra_asset_file_count", bi.get("extra_asset_file_count"), str(EXPECTED_EXTRAS))
    checks.eq(
        "build_info",
        "build_info.prepared_movies_manifest_sha256",
        bi.get("prepared_movies_manifest_sha256", ""),
        MANIFEST_SHA256,
    )
    checks.eq("build_info", "build_info.pkg_sha256", bi.get("pkg_sha256", ""), args.pkg_sha256.lower())
    checks.eq("build_info", "build_info.pkg_bytes", bi.get("pkg_bytes", ""), str(args.pkg_bytes))

    passed = sum(1 for c in checks.items if c["ok"])
    failed = [c for c in checks.items if not c["ok"]]
    summary = {
        "total": len(checks.items),
        "passed": passed,
        "failed": len(failed),
    }
    ev["checks"] = checks.items
    ev["summary"] = summary
    ev["verdict"] = "PASS" if not failed else "FAIL"
    ev["failures"] = failed
    ev["elf_sha256"] = elf_sha
    ev["eboot_sha256"] = bi.get("eboot_sha256")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(ev, indent=1), encoding="utf-8")
    tag = "AGENT13_FINAL_PKG_PASS" if not failed else "AGENT13_FINAL_PKG_FAIL"
    print(f"{tag}: total={summary['total']} passed={passed} failed={len(failed)}")
    for c in failed:
        print(f"  FAIL [{c['group']}] {c['name']}: {c['detail']}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
