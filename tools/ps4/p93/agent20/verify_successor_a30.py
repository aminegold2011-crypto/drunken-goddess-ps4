#!/usr/bin/env python3
"""agent-30 p95 helper: independent successor single-file v2.1 audit (host only).

Verifies a clean-worktree rebuilt successor PKG artefact end to end against
pinned expectations and original-game evidence available to the fleet:

  * release staging dir: release-manifest.json (dg.ps4-release-single/1) sums
    and package identity cross-checked against the actual .pkg bytes
  * extracted uroot: file count/dirs, 3 boot pins, 3x uniform720 prepared
    movie manifest 370f53cf (292,017 B), 7 GNM shaders, 313 TSV extras
    (hash-compared to host sources) => 321 extras total
  * uniform720 manifest internal consistency: 85/85 output payloads present in
    uroot `movies/movie_XX.mp4` with exact sha256/bytes, pack digest recomputed,
    input summaries tallied, video_inventory 85 movie names matched
  * ELF scan: ELF64 LE EM_X86_64, zero Windows host tokens, exactly one clean
    NUL-wrapped /app0/assets/shaders, OpenH264 decoder symbols compiled in
  * source tree delta: U10 wrap fix + p16 search_native_rules present
  * boot slice via host CLI: successor extract reaches title
    (ticks=2482 trace=f476557f2ade1144 12/12), negative control (extract minus
    only the 3 boot pins) reproduces interim crash signature
    (AssetMissing Boot.umap, ticks=1, trace=8aa089cfd8f274bd), and the interim
    6c411665 extract shows the same failure + stale manifest 1df0c144
  * original-game evidence: original Shipping exe sha256 + U10 anchor bytes
    captured by agent-19 (original files are not provisioned on a30); local
    verification is skipped and reported as such, never faked.

Host-only proof. No physical PS4 console run is implied or claimed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "dgps4.p95.agent30.successor_audit/1"
ORIGINAL_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ORIGINAL_EXE_LOCAL = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
# Captured from the original shipping exe by agent-19 (origin/agent-19/help-p93
# reports/evidence/p93/agent19/u10_exe_probe.json); VA 0x144e08212..0x144e08246.
U10_EXE_ANCHORS = [
    (81819519, "4863da", "0x144e0817f movsxd rbx, edx"),
    (81819666, "8b8774020000", "0x144e08212 mov eax, [rdi+0x274] ; win_count"),
    (81819672, "ffc0", "0x144e08218 inc eax ; 32-bit wrap of win+1"),
    (81819674, "83f801", "0x144e0821a cmp eax, 1"),
    (81819677, "7cd1", "0x144e0821d jl fail"),
    (81819691, "486396a8000000", "0x144e0822b movsxd rdx, [rsi+0xa8] ; required_wins"),
    (81819702, "4863c8", "0x144e08236 movsxd rcx, eax"),
    (81819705, "4803cb", "0x144e08239 add rcx, rbx"),
    (81819708, "483bca", "0x144e0823c cmp rcx, rdx"),
    (81819711, "7faf", "0x144e0823f jg fail"),
]
BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": (
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}
MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_BYTES = 292017
MANIFEST_RELPATHS = (
    "assets/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
)
PACK_DIGEST_EXPECT = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
EXPECT_PACKED_FILES = 422
EXPECT_EXTRA_TOTAL = 321
EXPECT_TSV_LINES = 313
SHADERS = {
    "clear.frag.sb": ("be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630", 240),
    "dg_2d.frag.sb": ("411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192", 340),
    "dg_2d.vert.sb": ("7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d", 228),
    "dg_scene3d.frag.sb": ("3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb", 384),
    "dg_scene3d.vert.sb": ("7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3", 308),
    "tri_static.frag.sb": ("a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f", 248),
    "tri_static.vert.sb": ("dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c", 304),
}
TITLE_EXPECT = {
    "ok": "true", "reached_title": "true", "ticks": "2482",
    "trace_hash": "f476557f2ade1144", "assets_loaded": "12/12", "final_phase": "title",
}
INTERIM_SIGNATURE = {
    "error_code": "AssetMissing", "error_contains": "Boot.umap",
    "reached_title": "false", "ticks": "1", "trace_hash": "8aa089cfd8f274bd",
}
INTERIM_MANIFEST = ("1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab", 165744)
HOST_TOKENS = [b"C:/", b"C:\\", b"D:/", b"Program Files", b"/Git/", b"\\Users/",
               b"/Users/", b"/c/", b"AppData", b"OneDrive", b"dgps4-a"]
SHADER_TOKEN = b"/app0/assets/shaders"


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_summary(stdout: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in stdout.splitlines():
        line = raw.strip()
        if "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        if key and all(c.isalnum() or c == "_" for c in key):
            out[key] = val.strip()
    return out


def run_boot_cli(cli: Path, root: Path, expect: str, timeout: int = 420) -> dict:
    cmd = [str(cli), "--repo-root", str(root), "--no-write-outputs", "--replay-boot-flow"]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, check=False)
    summary = parse_summary(proc.stdout)
    failures: list[str] = []
    if expect == "title_ok":
        if proc.returncode != 0:
            failures.append(f"exit_code={proc.returncode} expected 0")
        for k, want in TITLE_EXPECT.items():
            if summary.get(k) != want:
                failures.append(f"{k}={summary.get(k)!r} expected {want!r}")
    elif expect == "interim_fail":
        if proc.returncode == 0:
            failures.append("expected non-zero exit")
        if summary.get("error_code") != INTERIM_SIGNATURE["error_code"]:
            failures.append(f"error_code={summary.get('error_code')!r}")
        if INTERIM_SIGNATURE["error_contains"] not in summary.get("error", ""):
            failures.append(f"error={summary.get('error')!r} missing Boot.umap")
        for k in ("reached_title", "ticks", "trace_hash"):
            if summary.get(k) != INTERIM_SIGNATURE[k]:
                failures.append(f"{k}={summary.get(k)!r} expected {INTERIM_SIGNATURE[k]!r}")
    else:
        failures.append(f"unknown expect {expect!r}")
    return {
        "root": str(root), "expect": expect, "command": cmd,
        "exit_code": proc.returncode, "summary": summary,
        "stdout_sha256": hashlib.sha256(proc.stdout.encode("utf-8", "replace")).hexdigest(),
        "stdout_lines": len(proc.stdout.splitlines()),
        "stderr_tail": (proc.stderr or "")[-800:],
        "failures": failures, "ok": not failures,
    }


def audit_release(release_dir: Path) -> dict:
    res: dict = {"dir": str(release_dir), "exists": release_dir.is_dir()}
    if not release_dir.is_dir():
        return res
    entries = sorted(p.name for p in release_dir.iterdir())
    res["entries"] = entries
    man_path = release_dir / "release-manifest.json"
    if man_path.is_file():
        man = json.loads(man_path.read_text(encoding="utf-8"))
        pkg = man.get("package") or {}
        pkg_path = release_dir / str(pkg.get("name"))
        res["manifest_schema"] = man.get("schema")
        res["manifest_sha256"] = sha256_file(man_path)
        res["manifest_package"] = pkg
        res["files"] = man.get("files")
        res["pkg_exists"] = pkg_path.is_file()
        if pkg_path.is_file():
            res["pkg_bytes_actual"] = pkg_path.stat().st_size
            res["pkg_magic_actual"] = pkg_path.open("rb").read(4).hex()
            res["pkg_sha256_actual"] = sha256_file(pkg_path)
            res["pkg_matches_manifest"] = (
                res["pkg_bytes_actual"] == pkg.get("bytes")
                and res["pkg_sha256_actual"] == pkg.get("sha256")
                and res["pkg_magic_actual"] == pkg.get("magic")
            )
    else:
        res["manifest_missing"] = True
    sums = release_dir / "SHA256SUMS.txt"
    if sums.is_file():
        lines = sums.read_text(encoding="utf-8").splitlines()
        res["sums_full_package_comment"] = next(
            (ln for ln in lines if "full_package=" in ln), None)
        res["sums_entries"] = len([ln for ln in lines if ln.strip() and not ln.startswith("#")])
    return res


def audit_uroot(root: Path, tsv: Path, shader_host_dir: Path | None) -> dict:
    files = sorted(p for p in root.rglob("*") if p.is_file())
    rels = [p.relative_to(root).as_posix() for p in files]
    top = Counter(rel.split("/", 1)[0] if "/" in rel else "<root>" for rel in rels)
    out: dict = {
        "uroot": str(root),
        "total_files": len(files),
        "top_dirs": {k: top[k] for k in sorted(top) if k != "<root>"},
        "root_files": sorted(rel for rel in rels if "/" not in rel),
    }
    pins = {}
    for rel, (want_sha, want_sz) in BOOT_PINS.items():
        p = root / rel
        if p.is_file():
            h, sz = sha256_file(p), p.stat().st_size
            pins[rel] = {"present": True, "sha256": h, "bytes": sz,
                         "matches_pin": h == want_sha and sz == want_sz}
        else:
            pins[rel] = {"present": False, "matches_pin": False}
    out["boot_pins"] = pins
    manifests = []
    for p in files:
        if p.name == "prepared_movies_manifest.json":
            h, sz = sha256_file(p), p.stat().st_size
            manifests.append({"path": p.relative_to(root).as_posix(), "sha256": h,
                              "bytes": sz, "uniform720": h == MANIFEST_SHA and sz == MANIFEST_BYTES})
    out["manifests"] = manifests
    shaders = []
    for name, (want_sha, want_sz) in SHADERS.items():
        p = root / "assets" / "shaders" / name
        if p.is_file():
            h, sz = sha256_file(p), p.stat().st_size
            shaders.append({"name": name, "sha256": h, "bytes": sz,
                            "matches_pin": h == want_sha and sz == want_sz})
        else:
            shaders.append({"name": name, "present": False, "matches_pin": False})
    out["shaders"] = shaders
    if shader_host_dir and shader_host_dir.is_dir():
        host_shaders = sorted(p.name for p in shader_host_dir.glob("*.sb"))
        out["shader_host_names_equal"] = host_shaders == sorted(SHADERS)
    # TSV extras: every destination staged with exact host bytes.
    tsv_lines = [ln for ln in tsv.read_text(encoding="utf-8").splitlines() if ln.strip()]
    mismatches = []
    matched = 0
    extra_bytes = 0
    tsv_stages: set[str] = set()
    for lineno, raw in enumerate(tsv_lines, 1):
        if raw.lstrip().startswith("#"):
            continue
        parts = raw.split("\t")
        if len(parts) != 2:
            mismatches.append({"line": lineno, "reason": "bad line"})
            continue
        host, stage_rel = Path(parts[0]), parts[1]
        tsv_stages.add(stage_rel)
        target = root / stage_rel
        if not target.is_file():
            mismatches.append({"line": lineno, "stage": stage_rel, "reason": "missing"})
            continue
        want_sha = sha256_file(host)
        got_sha = sha256_file(target)
        if got_sha != want_sha or target.stat().st_size != host.stat().st_size:
            mismatches.append({"line": lineno, "stage": stage_rel, "reason": "hash_mismatch"})
            continue
        matched += 1
        extra_bytes += target.stat().st_size
    out["tsv"] = {
        "path": str(tsv), "lines": len(tsv_lines), "matched": matched,
        "mismatches": mismatches,
    }
    # Extras = TSV destinations (313, includes the movies/ + analysis/video/
    # manifest copies) + 7 GNM shaders + the assets/ manifest staged from env.
    env_manifests = [m for m in manifests if m["uniform720"] and m["path"] not in tsv_stages]
    out["env_staged_manifests"] = [m["path"] for m in env_manifests]
    out["extra_total"] = (
        matched
        + sum(1 for s in shaders if s.get("matches_pin"))
        + len(env_manifests)
    )
    out["extra_total_bytes"] = (
        extra_bytes
        + sum(s["bytes"] for s in shaders if "bytes" in s)
        + sum(m["bytes"] for m in env_manifests)
    )
    return out


def audit_videos(root: Path) -> dict:
    man = json.loads((root / "analysis/video/prepared_movies_manifest.json").read_text(encoding="utf-8"))
    videos = man["videos"]
    res: dict = {
        "videos": len(videos),
        "summary": man.get("summary"),
        "policy": man.get("policy"),
    }
    digest = hashlib.sha256()
    missing, bad = [], []
    input_res, input_prof, out_res, out_prof = Counter(), Counter(), Counter(), Counter()
    total_in = total_out = 0
    inv_lines = []
    for v in videos:
        inp, outp = v["input"], v["output"]
        total_in += inp["bytes"]
        total_out += outp["bytes"]
        input_res[f'{inp["width"]}x{inp["height"]}'] += 1
        input_prof[f'{inp["profile"]}@L{inp["level"]}'] += 1
        out_res[f'{outp["width"]}x{outp["height"]}'] += 1
        out_prof[f'{outp["profile"]}@L{outp["level"]}'] += 1
        digest.update(
            f'{v["index"]}\t{v["action"]}\t{inp["sha256"]}\t{outp["sha256"]}\t{outp["bytes"]}\n'.encode()
        )
        inv_lines.append((v["filename"], inp["sha256"]))
        target = root / v["output_relpath"]
        if not target.is_file():
            missing.append(v["output_relpath"])
            continue
        if target.stat().st_size != outp["bytes"] or sha256_file(target) != outp["sha256"]:
            bad.append(v["output_relpath"])
    res["pack_digest_recomputed"] = digest.hexdigest()
    res["pack_digest_matches_summary"] = digest.hexdigest() == man["summary"].get("pack_digest_sha256")
    res["pack_digest_matches_pin"] = digest.hexdigest() == PACK_DIGEST_EXPECT
    res["outputs_missing"] = missing
    res["outputs_mismatched"] = bad
    res["outputs_verified"] = len(videos) - len(missing) - len(bad)
    res["input_bytes_sum"] = total_in
    res["output_bytes_sum"] = total_out
    res["input_resolution_counts"] = dict(sorted(input_res.items()))
    res["input_profile_level_counts"] = dict(sorted(input_prof.items()))
    res["output_resolution_counts"] = dict(sorted(out_res.items()))
    res["output_profile_level_counts"] = dict(sorted(out_prof.items()))
    inv_path = root / "analysis/video/video_inventory.json"
    if inv_path.is_file():
        inv = json.loads(inv_path.read_text(encoding="utf-8"))
        inv_movies = {m["name"]: m.get("sha256") for m in inv.get("movies", [])}
        # video_inventory names are file stems without ".mp4"; manifest keeps ".mp4".
        matched = [
            n for n, sha in inv_lines
            if inv_movies.get(n) == sha
            or inv_movies.get(n[:-4] if n.endswith(".mp4") else n) == sha
        ]
        res["video_inventory_movies"] = len(inv_movies)
        res["video_inventory_input_sha_matched"] = len(matched)
    return res


def audit_elf(elf: Path) -> dict:
    data = elf.read_bytes()
    host_hits = {}
    for tok in HOST_TOKENS:
        start, pos = 0, []
        while len(pos) < 10:
            i = data.find(tok, start)
            if i < 0:
                break
            pos.append(i)
            start = i + 1
        if pos:
            host_hits[tok.decode("latin1")] = pos
    occ = []
    start = 0
    while True:
        i = data.find(SHADER_TOKEN, start)
        if i < 0:
            break
        before = data[i - 1] if i > 0 else 0
        after = data[i + len(SHADER_TOKEN)] if i + len(SHADER_TOKEN) < len(data) else 0
        occ.append({"offset": i, "nul_wrapped": before == 0 and after == 0})
        start = i + 1
    clean = [o for o in occ if o["nul_wrapped"]]
    elf_ok = len(data) >= 64 and data[:4] == b"\x7fELF" and data[4] == 2 and data[5] == 1
    e_machine = struct.unpack_from("<H", data, 18)[0] if elf_ok else None
    markers = {
        "WelsCreateDecoder": data.count(b"WelsCreateDecoder"),
        "ps4-openh264-software-decode": data.count(b"ps4-openh264-software-decode"),
        "OpenH264 v2.6.0": data.count(b"OpenH264 v2.6.0"),
    }
    checks = {
        "elf64_le": elf_ok,
        "em_x86_64": e_machine == 62,
        "zero_host_tokens": len(host_hits) == 0,
        "no_mangled_shader_path": b"C:/Program Files/Git/app0/assets/shaders" not in data,
        "exactly_one_clean_shader_token": len(clean) == 1 and len(occ) == 1,
        "openh264_decoder_compiled_in": markers["WelsCreateDecoder"] > 0,
    }
    return {
        "path": str(elf), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
        "e_machine": e_machine, "host_token_hits": host_hits,
        "shader_occurrences_total": len(occ),
        "clean_shader_offsets": [o["offset"] for o in clean],
        "openh264_markers": markers, "checks": checks,
        "ok": all(checks.values()),
    }


def audit_eboot(eboot: Path, elf_sha: str) -> dict:
    """Scan the create-fself eboot.  The SELF header records the host path of
    the input ELF as provenance metadata; that single string is reported
    separately from runtime-path token checks (it is not in the embedded ELF,
    whose own audit requires zero host tokens)."""
    data = eboot.read_bytes()
    tok = SHADER_TOKEN
    occ, start = [], 0
    while True:
        i = data.find(tok, start)
        if i < 0:
            break
        before = data[i - 1] if i > 0 else 0
        after = data[i + len(tok)] if i + len(tok) < len(data) else 0
        occ.append({"offset": i, "nul_wrapped": before == 0 and after == 0})
        start = i + 1
    clean = [o for o in occ if o["nul_wrapped"]]
    embed_off = data.find(b"\x7fELF")
    embed_machine = None
    if embed_off >= 0 and embed_off + 20 <= len(data):
        embed_machine = struct.unpack_from("<H", data, embed_off + 18)[0]
    host_hits = {}
    for t in HOST_TOKENS:
        n = data.count(t)
        if n:
            host_hits[t.decode("latin1")] = n
    checks = {
        "self_magic_4f153d1d": data[:4] == b"\x4f\x15\x3d\x1d",
        "embedded_elf_at_0x120": embed_off == 0x120,
        "embedded_elf_em_x86_64": embed_machine == 62,
        "one_clean_shader_token": len(clean) == 1 and len(occ) == 1,
    }
    return {
        "path": str(eboot), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
        "first4_hex": data[:4].hex(), "embedded_elf_offset": embed_off,
        "embedded_elf_e_machine": embed_machine,
        "elf_sha256_expected": elf_sha,
        "shader_occurrences_total": len(occ),
        "clean_shader_offsets": [o["offset"] for o in clean],
        "host_token_counts": host_hits,
        "checks": checks, "ok": all(checks.values()),
    }


def audit_source(tree: Path) -> dict:
    res: dict = {"tree": str(tree)}
    sc = tree / "src/gameplay/search_collection.cpp"
    nr = tree / "src/gameplay/search_native_rules.cpp"
    if sc.is_file():
        text = sc.read_text(encoding="utf-8", errors="replace")
        res["search_collection_sha256"] = sha256_file(sc)
        res["u10_wrap_fix_present"] = "win_plus_one_bits" in text and "win_sum" in text
        res["u10_exe_comment"] = "0x144e08212" in text
    if nr.is_file():
        res["search_native_rules_present"] = True
        res["search_native_rules_sha256"] = sha256_file(nr)
    git_head = tree / ".git"
    res["has_git_metadata"] = git_head.exists()
    return res


def audit_original(root: Path) -> dict:
    res: dict = {
        "original_exe_expected_sha256": ORIGINAL_EXE_SHA,
        "original_exe_local_path": str(ORIGINAL_EXE_LOCAL),
        "original_exe_local_present": ORIGINAL_EXE_LOCAL.is_file(),
        "u10_anchors_source": "peer evidence origin/agent-19/help-p93 "
                              "reports/evidence/p93/agent19/u10_exe_probe.json (captured from original exe)",
    }
    if ORIGINAL_EXE_LOCAL.is_file():
        data = ORIGINAL_EXE_LOCAL.read_bytes()
        res["original_exe_local_sha256"] = hashlib.sha256(data).hexdigest()
        anchors = []
        for off, want_hex, desc in U10_EXE_ANCHORS:
            got = data[off:off + len(bytes.fromhex(want_hex))].hex()
            anchors.append({"offset": off, "va_desc": desc, "expected": want_hex,
                            "actual": got, "ok": got == want_hex})
        res["u10_anchors"] = anchors
        res["u10_anchors_ok"] = all(a["ok"] for a in anchors)
    else:
        res["u10_anchors_local_checked"] = False
        res["u10_anchors_peer"] = [
            {"offset": off, "va_desc": desc, "hex": hx} for off, hx, desc in U10_EXE_ANCHORS
        ]
    return res


def make_negctl(src: Path, dst: Path, exclude: set[str]) -> dict:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    linked = 0
    for p in src.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(src).as_posix()
        if rel in exclude:
            continue
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        os.link(p, target)
        linked += 1
    return {"dir": str(dst), "hardlinked_files": linked, "excluded": sorted(exclude)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--release-dir", type=Path, required=True)
    ap.add_argument("--uroot", type=Path, required=True)
    ap.add_argument("--tsv", type=Path, required=True)
    ap.add_argument("--shaders-host", type=Path, default=None)
    ap.add_argument("--elf", type=Path, required=True)
    ap.add_argument("--eboot", type=Path, default=None)
    ap.add_argument("--tree", type=Path, default=None)
    ap.add_argument("--boot-cli", type=Path, default=None)
    ap.add_argument("--negctl-dir", type=Path, default=None)
    ap.add_argument("--interim-uroot", type=Path, default=None)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)

    doc: dict = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "scope": "host-only artifact and boot-slice audit; NO physical PS4 console run is implied",
        "console_boot_verified": False,
        "checks": {},
    }
    doc["release"] = audit_release(args.release_dir)
    doc["uroot_audit"] = audit_uroot(args.uroot, args.tsv, args.shaders_host)
    doc["videos"] = audit_videos(args.uroot)
    doc["elf"] = audit_elf(args.elf)
    if args.eboot:
        doc["eboot"] = audit_eboot(args.eboot, doc["elf"]["sha256"])
    if args.tree:
        doc["source"] = audit_source(args.tree)
    doc["original"] = audit_original(args.uroot)

    uc = doc["uroot_audit"]
    vc = doc["videos"]
    rel = doc["release"]
    doc["checks"].update({
        "release_pkg_matches_manifest": rel.get("pkg_matches_manifest") is True,
        "uroot_422_files": uc["total_files"] == EXPECT_PACKED_FILES,
        "three_boot_pins_exact": all(p["matches_pin"] for p in uc["boot_pins"].values()),
        "three_manifests_370f53cf_292017": (
            len(uc["manifests"]) == 3 and all(m["uniform720"] for m in uc["manifests"])
            and sorted(m["path"] for m in uc["manifests"]) == sorted(MANIFEST_RELPATHS)
        ),
        "seven_shaders_exact": (
            len(uc["shaders"]) == 7 and all(s.get("matches_pin") for s in uc["shaders"])
        ),
        "tsv_313_extras_hash_exact": (
            uc["tsv"]["lines"] == EXPECT_TSV_LINES and uc["tsv"]["matched"] == EXPECT_TSV_LINES
            and not uc["tsv"]["mismatches"]
        ),
        "extra_total_321": uc["extra_total"] == EXPECT_EXTRA_TOTAL,
        "movies_85_outputs_verified": vc["videos"] == 85 and vc["outputs_verified"] == 85,
        "movies_pack_digest_a670e088": vc["pack_digest_matches_pin"],
        "video_inventory_85_matched": vc.get("video_inventory_input_sha_matched") == 85,
        "elf_scan_pass": doc["elf"]["ok"],
    })
    if "eboot" in doc:
        doc["checks"]["eboot_scan_pass"] = doc["eboot"]["ok"]
    if "source" in doc:
        doc["checks"]["source_u10_wrap_fix_present"] = doc["source"].get("u10_wrap_fix_present") is True
        doc["checks"]["source_search_native_rules_present"] = (
            doc["source"].get("search_native_rules_present") is True)
        doc["checks"]["source_has_git_metadata"] = doc["source"].get("has_git_metadata") is True

    if args.boot_cli and args.boot_cli.is_file():
        cli = args.boot_cli.resolve()
        doc["boot_cli"] = {"path": str(cli), "bytes": cli.stat().st_size,
                           "sha256": sha256_file(cli)}
        samples: dict = {}
        samples["successor_uroot"] = run_boot_cli(cli, args.uroot, "title_ok")
        if args.negctl_dir:
            neg = make_negctl(args.uroot, args.negctl_dir, set(BOOT_PINS))
            doc["negctl"] = neg
            samples["negctl_minus_3_boot_pins"] = run_boot_cli(cli, args.negctl_dir, "interim_fail")
        if args.interim_uroot and args.interim_uroot.is_dir():
            iu = args.interim_uroot
            interim_missing = [r for r in BOOT_PINS if not (iu / r).is_file()]
            im_path = iu / "analysis/video/prepared_movies_manifest.json"
            im_info = None
            if im_path.is_file():
                im_info = {"sha256": sha256_file(im_path), "bytes": im_path.stat().st_size}
            samples["interim_6c411665_uroot"] = run_boot_cli(cli, iu, "interim_fail")
            samples["interim_6c411665_uroot"]["missing_boot_pins"] = interim_missing
            samples["interim_6c411665_uroot"]["movie_manifest"] = im_info
            samples["interim_6c411665_uroot"]["movie_manifest_is_stale_1df0c144"] = (
                im_info is not None and im_info["sha256"] == INTERIM_MANIFEST[0]
                and im_info["bytes"] == INTERIM_MANIFEST[1]
            )
        doc["boot_slice"] = samples
        doc["checks"]["boot_successor_reaches_title"] = samples["successor_uroot"]["ok"]
        if "negctl_minus_3_boot_pins" in samples:
            doc["checks"]["boot_negctl_matches_interim_signature"] = (
                samples["negctl_minus_3_boot_pins"]["ok"])
        if "interim_6c411665_uroot" in samples:
            doc["checks"]["boot_interim_6c411665_matches_signature"] = (
                samples["interim_6c411665_uroot"]["ok"])
            doc["checks"]["interim_missing_3_boot_pins"] = (
                len(samples["interim_6c411665_uroot"].get("missing_boot_pins", [])) == 3)
            doc["checks"]["interim_manifest_stale_1df0c144"] = (
                samples["interim_6c411665_uroot"].get("movie_manifest_is_stale_1df0c144") is True)

    failed = sorted(k for k, v in doc["checks"].items() if not v)
    doc["failed_checks"] = failed
    doc["result"] = "PASS" if not failed else "FAIL"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"result": doc["result"], "failed_checks": failed,
                      "checks": doc["checks"]}, indent=2, sort_keys=True))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
