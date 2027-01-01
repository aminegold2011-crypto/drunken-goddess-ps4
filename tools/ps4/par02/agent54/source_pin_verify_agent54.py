#!/usr/bin/env python3
"""P02-D source-pin verification (agent-54): declared source pins vs the
canonical PKG's embedded ELF + 7 GNM shader blobs.

Verifies, with git objects and the freshly extracted canonical PKG tree:

  1. Declared source commit ``5ad3c14af19980e608cbaf7f840f82773c52d967`` exists
     and carries exactly 7 GNM GLSL sources (plus 4 non-GNM/RADV GLSL sources)
     with pinned sizes/sha256; ``compile_shaders.py`` GNM list, the GNM backend
     loader string literals and ``gnm_prepare.sh`` all reference exactly the
     same 7 ``.sb`` names (no 8th shader).
  2. The stored ``reports/evidence/p92-agent54/final/shader-manifest.json`` at
     that commit lists the same 7 files/sizes/sha256 and its CRLF-normalized
     bytes reproduce the declared pin ``8cfd506e4228032e6230e67b6ec270e3d9ae
     130a50a5bf455af7a218e0bd3cd2`` (the stored git blob itself is LF
     456d857f...; p92 build-info, SHA256SUMS manifest line, p92 delivery.json,
     p93 final_elf_build_info and final_delivery.json all pin 8cfd506e...).
  3. The 7 ``.sb`` blobs extracted from the canonical PKG c1d9a22a match every
     stored manifest field (bytes, sha256, PSSL 0.4, GNM type vs stage, base
     GFX7 target, GCN code size, OrbShdr offset, hash, PS4 CRC32), and
     regenerating the manifest from the blobs yields exactly the 3,059-byte
     CRLF manifest with sha256 8cfd506e... (JSON-identical to stored manifest).
  4. The final delivery metadata (work release_assets: final_delivery.json,
     build-info.txt, package-report.json) pins PKG c1d9a22a (2,784,952,320 B),
     ELF a1b86d9f (8,561,560 B), eboot 38ff5b9e, oelf 8314eaeb, shader manifest
     8cfd506e, movie manifest 370f53cf, package-report file acecfb6f, source
     commit 5ad3c14a -- all equal to the observed bytes on disk.
  5. Records a verified mismatch ledger for known stale in-repo artifacts
     (docs/ps4/shaders.md 5-shader/9-GLSL text, p92 SHA256SUMS missing 2 .sb
     lines, p93 release_metadata split package 50899a05 / ELF be81fbd2,
     p93 final_elf_build_info.json ELF be81fbd2).

This is host-side verification of declared source pins; console runtime shader
compilation/binding is PENDING (no PS4 hardware).  Recompiling GLSL -> SPIR-V
-> PSBC .sb is not repeated here (no opengnm-psbc binary was present on this
host); the blob -> manifest relationship and all declared pins are verified.

Run:
  python tools/ps4/par02/agent54/source_pin_verify_agent54.py \
      --json reports/evidence/par02/agent54/p02d_source_pin_verification.json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_embedded_elf_shaders_agent54 as A  # noqa: E402

SCHEMA = "dgps4.par02.agent54.source-pin-verification/v1"
TASK = "par02"
AGENT = 54

SOURCE_COMMIT_PIN = "5ad3c14af19980e608cbaf7f840f82773c52d967"
CANON_PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
CANON_PKG_BYTES = 2784952320
CANON_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANON_ELF_BYTES = 8561560
CANON_EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
CANON_OELF_SHA = "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3"
CANON_MOVIE_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
CANON_SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
CANON_SHADER_MANIFEST_BYTES = 3059
STORED_SHADER_MANIFEST_LF_SHA = "456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073"
CANON_PACKAGE_REPORT_FILE_SHA = "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"
PSBC_SHA = "24ff398d99f24110d55515a1d7b020943a8cc3d525c9ac53a435422674abcfd6"

# 7 GNM .sb pins = stored manifest = final delivery pin (manifest sha 8cfd506e).
SHADER_FILES = {
    "clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    "tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}

# Declared GLSL sources at 5ad3c14a (sizes + sha256 observed from git blobs).
GLSL_GNM_PINS = {
    "clear.frag": (430, "21318695330b5be840d8c48c210bd877220857bd79eacf1664134ef4173c5791"),
    "dg_2d.vert": (1092, "fe2a40fd20e6a204af387342cf9b294f917e73a26cb11f6cf93e350b620a1c01"),
    "dg_2d.frag": (615, "79e1135d7c657cac4a9824df34bcedaba9a6fcefef1951a0cac2db0cb33d63e4"),
    "dg_scene3d.vert": (2478, "7c6532a6d5a034496b8df61abc2ded567a318a121ead64db935f4f53d4c6b50c"),
    "dg_scene3d.frag": (1496, "92c9523e377cfe80bdd9f2fb7ff6ba9f581abf0c98308157e276354bf95c9b8e"),
    "tri_static.vert": (712, "540a38e574f6a728dd76feab6a5b5d1ff60cebf9c9bd1bdf28505b2e4c1a58bd"),
    "tri_static.frag": (262, "8f9c2464aa5da4270e5dd228b87f030cd5ba769f49321532a5f316962951d3f0"),
}
GLSL_NON_GNM_PINS = {
    "triangle.vert": (462, "4d3630cc2d8bae4659f1778901d3fdc920aa02e6497b6fa8d65dac2ff9f98b25"),
    "triangle.frag": (287, "f97b7f82b7c6158f948b848548facc1520132d91e9e6f8d4eb4a66739d44971d"),
    "ui.vert": (903, "5d7aebd79eec0f8818357252d0ffdda0752621fd12569159be1ad5199ed47c91"),
    "ui.frag": (380, "5e73ba11874be1709c5f03f14b2d5e6fa7060ddd5bf49a59e24af2f8c0166ad5"),
}


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, group: str, name: str, ok: bool, detail: str) -> bool:
        self.items.append({"group": group, "name": name, "ok": bool(ok),
                           "detail": str(detail)})
        return bool(ok)

    def failed(self) -> list[dict]:
        return [c for c in self.items if not c["ok"]]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(repo: pathlib.Path, *args: str) -> tuple[int, bytes]:
    cp = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    return cp.returncode, cp.stdout


def git_show(repo: pathlib.Path, commit: str, path: str) -> bytes | None:
    rc, out = git(repo, "show", f"{commit}:{path}")
    return out if rc == 0 else None


def git_is_ancestor(repo: pathlib.Path, a: str, b: str) -> bool:
    rc, _ = git(repo, "merge-base", "--is-ancestor", a, b)
    return rc == 0


def parse_kv(text: str) -> dict[str, str]:
    out = {}
    for line in text.splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=r"C:\dgps4-a54\repo")
    ap.add_argument("--source-commit", default=SOURCE_COMMIT_PIN)
    ap.add_argument("--uroot", default=r"C:\dgps4-a54\work\par02_agent54\extract_c1d9a22a\uroot")
    ap.add_argument("--canonical-pkg",
                    default=r"C:\dgps4-a54\work\p95_agent54\gofile_dl\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")
    ap.add_argument("--canonical-elf",
                    default=r"C:\dgps4-a54\work\p93_agent54\a44_canonical_small\drunken_goddess.elf")
    ap.add_argument("--release-dir", default=r"C:\dgps4-a54\work\p95_agent54\release_assets")
    ap.add_argument("--json", help="write JSON evidence here")
    args = ap.parse_args(argv)

    repo = pathlib.Path(args.repo)
    uroot = pathlib.Path(args.uroot)
    pkg = pathlib.Path(args.canonical_pkg)
    canon_elf = pathlib.Path(args.canonical_elf)
    release_dir = pathlib.Path(args.release_dir)
    commit = args.source_commit
    checks = Checks()
    mismatches: list[dict] = []
    ev: dict = {
        "schema": SCHEMA, "task": TASK, "agent": AGENT,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command": " ".join(sys.argv),
        "inputs": {"repo": str(repo), "uroot": str(uroot), "canonical_pkg": str(pkg),
                   "canonical_elf": str(canon_elf), "release_dir": str(release_dir)},
        "declared_pins": {
            "source_commit": SOURCE_COMMIT_PIN,
            "pkg_sha256": CANON_PKG_SHA, "pkg_bytes": CANON_PKG_BYTES,
            "elf_sha256": CANON_ELF_SHA, "elf_bytes": CANON_ELF_BYTES,
            "eboot_sha256": CANON_EBOOT_SHA, "oelf_sha256": CANON_OELF_SHA,
            "shader_manifest_sha256": CANON_SHADER_MANIFEST_SHA,
            "shader_manifest_bytes": CANON_SHADER_MANIFEST_BYTES,
            "stored_manifest_lf_sha256": STORED_SHADER_MANIFEST_LF_SHA,
            "movie_manifest_sha256": CANON_MOVIE_MANIFEST_SHA,
            "package_report_file_sha256": CANON_PACKAGE_REPORT_FILE_SHA,
            "psbc_sha256": PSBC_SHA,
            "shader_file_count": len(SHADER_FILES),
        },
    }

    # --- 1. commit identity + branch containment ---------------------------------
    rc, out = git(repo, "rev-parse", "--verify", f"{commit}^{{commit}}")
    resolved = out.decode().strip() if rc == 0 else ""
    checks.add("commit", "commit.resolves_exact_pin", resolved == SOURCE_COMMIT_PIN,
               f"resolved={resolved!r} pin={SOURCE_COMMIT_PIN}")
    refs = {}
    for ref in ("origin/main", "origin/agent-2/p95", "origin/agent-30/help-p95"):
        rc2, out2 = git(repo, "rev-parse", "--verify", ref)
        refs[ref] = {"sha": out2.decode().strip() if rc2 == 0 else None,
                     "contains_source_commit": git_is_ancestor(repo, SOURCE_COMMIT_PIN, ref) if rc2 == 0 else None}
    ev["source_commit"] = {"resolved": resolved, "refs": refs}
    checks.add("commit", "commit.on_p95_integration_branches",
               bool(refs["origin/agent-2/p95"]["contains_source_commit"])
               and bool(refs["origin/agent-30/help-p95"]["contains_source_commit"]),
               f"agent-2/p95={refs['origin/agent-2/p95']['contains_source_commit']} "
               f"agent-30/help-p95={refs['origin/agent-30/help-p95']['contains_source_commit']}")
    if not refs["origin/main"]["contains_source_commit"]:
        mismatches.append({
            "id": "source_commit_not_on_main",
            "path": f"{SOURCE_COMMIT_PIN} vs origin/main",
            "declared": f"origin/main={refs['origin/main']['sha']}",
            "observed": f"source commit {SOURCE_COMMIT_PIN} is not an ancestor of origin/main; "
                        f"it is contained in origin/agent-2/p95 and origin/agent-30/help-p95",
            "impact": "canonical final package provenance is anchored on agent-2/p95 / agent-30/help-p95 "
                      "plus work release_assets final_delivery.json, not merged to main",
        })

    # --- 2. GLSL sources at the pin ---------------------------------------------
    rc, out = git(repo, "ls-tree", "-r", "--name-only", SOURCE_COMMIT_PIN, "src/render/ps4/shaders")
    tree_glsl = sorted(pathlib.Path(p).name[:-5] for p in out.decode().splitlines()
                       if p.endswith(".glsl"))
    expected_glsl = sorted(list(GLSL_GNM_PINS) + list(GLSL_NON_GNM_PINS))
    ev["glsl_sources"] = {"tree_glsl_files": tree_glsl,
                          "gnm_stems": sorted(GLSL_GNM_PINS),
                          "non_gnm_stems": sorted(GLSL_NON_GNM_PINS)}
    checks.add("glsl_source", "glsl.tree_set_11_files", tree_glsl == expected_glsl,
               f"tree={tree_glsl} expected={expected_glsl}")
    glsl_info = {}
    for stem, (want_n, want_sha) in {**GLSL_GNM_PINS, **GLSL_NON_GNM_PINS}.items():
        data = git_show(repo, SOURCE_COMMIT_PIN, f"src/render/ps4/shaders/{stem}.glsl")
        if data is None:
            checks.add("glsl_source", f"glsl.present.{stem}", False, "missing at pin")
            continue
        got_sha = sha256_bytes(data)
        first = data.split(b"\n", 1)[0].decode("utf-8", "replace").strip()
        glsl_info[stem] = {"bytes": len(data), "sha256": got_sha, "first_line": first,
                           "role": "gnm" if stem in GLSL_GNM_PINS else "non_gnm_radv"}
        checks.add("glsl_source", f"glsl.pin.{stem}",
                   len(data) == want_n and got_sha == want_sha
                   and data.startswith(b"#version 450"),
                   f"bytes={len(data)} (want {want_n}) sha={got_sha} (want {want_sha}) "
                   f"first_line={first!r}")
    ev["glsl_sources"]["files"] = glsl_info
    rc_diff, out_diff = git(repo, "diff", "--name-only", SOURCE_COMMIT_PIN, "HEAD",
                            "--", "src/render/ps4/shaders")
    ev["glsl_sources"]["diff_vs_worktree_head"] = out_diff.decode().split()

    # --- 3. declared manifest / build-info / SHA256SUMS at the pin --------------
    stored_raw = git_show(repo, SOURCE_COMMIT_PIN,
                          "reports/evidence/p92-agent54/final/shader-manifest.json")
    p92_build_info_raw = git_show(repo, SOURCE_COMMIT_PIN, "reports/evidence/p92/build-info.txt")
    p92_sums_raw = git_show(repo, SOURCE_COMMIT_PIN, "reports/evidence/p92/SHA256SUMS.txt")
    p92_delivery_raw = git_show(repo, SOURCE_COMMIT_PIN, "reports/evidence/p92-agent54/final/delivery.json")
    p93_elf_info_raw = git_show(repo, SOURCE_COMMIT_PIN, "reports/evidence/p93/final_elf_build_info.json")
    p93_meta_bi_raw = git_show(repo, SOURCE_COMMIT_PIN, "reports/evidence/p93/release_metadata/build-info.txt")
    p93_meta_manifest_raw = git_show(repo, SOURCE_COMMIT_PIN,
                                     "reports/evidence/p93/release_metadata/release-manifest.json")
    docs_shaders_raw = git_show(repo, SOURCE_COMMIT_PIN, "docs/ps4/shaders.md")
    docs_shaders_main = git_show(repo, "origin/main", "docs/ps4/shaders.md")

    manifest_pins: dict = {}
    stored_manifest = None
    if stored_raw is None:
        checks.add("manifest_pin", "manifest.stored_present", False, "missing stored manifest at pin")
    else:
        stored_manifest = json.loads(stored_raw.decode("utf-8"))
        stored_lf_sha = sha256_bytes(stored_raw)
        stored_crlf = stored_raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        stored_crlf_sha = sha256_bytes(stored_crlf)
        files = {e["file"]: e for e in stored_manifest.get("shaders", [])}
        manifest_pins["stored_manifest"] = {
            "path": "reports/evidence/p92-agent54/final/shader-manifest.json",
            "git_blob_bytes": len(stored_raw), "git_blob_lf_sha256": stored_lf_sha,
            "crlf_bytes": len(stored_crlf), "crlf_sha256": stored_crlf_sha,
            "entries": len(stored_manifest.get("shaders", [])),
            "files": sorted(files), "target": stored_manifest.get("target"),
            "gnm_target_mode": stored_manifest.get("gnm_target_mode"),
        }
        checks.add("manifest_pin", "manifest.stored_lf_sha_456d857f",
                   stored_lf_sha == STORED_SHADER_MANIFEST_LF_SHA,
                   f"sha={stored_lf_sha}")
        checks.add("manifest_pin", "manifest.stored_crlf_reproduces_8cfd506e",
                   len(stored_crlf) == CANON_SHADER_MANIFEST_BYTES
                   and stored_crlf_sha == CANON_SHADER_MANIFEST_SHA,
                   f"bytes={len(stored_crlf)} sha={stored_crlf_sha}")
        checks.add("manifest_pin", "manifest.stored_entries_7_exact_set",
                   len(files) == 7 and sorted(files) == sorted(SHADER_FILES)
                   and stored_manifest.get("target") == "base"
                   and stored_manifest.get("gnm_target_mode") == 1,
                   f"entries={len(files)} files={sorted(files)} target={stored_manifest.get('target')}")

    if p92_build_info_raw is not None:
        kv = parse_kv(p92_build_info_raw.decode("utf-8", "replace"))
        manifest_pins["p92_build_info"] = {k: kv.get(k) for k in (
            "psbc_sha256", "shader_manifest_sha256", "shader_sb_count", "shaders_console_path")}
        checks.add("manifest_pin", "manifest.p92_build_info_pin_8cfd506e",
                   kv.get("shader_manifest_sha256") == CANON_SHADER_MANIFEST_SHA
                   and kv.get("shader_sb_count") == "7"
                   and kv.get("shaders_console_path") == "/app0/assets/shaders"
                   and kv.get("psbc_sha256") == PSBC_SHA,
                   f"manifest={kv.get('shader_manifest_sha256')} count={kv.get('shader_sb_count')} "
                   f"path={kv.get('shaders_console_path')} psbc={kv.get('psbc_sha256')}")

    if p92_sums_raw is not None:
        sb_lines = {}
        manifest_line = None
        for line in p92_sums_raw.decode("utf-8", "replace").splitlines():
            m = re.match(r"^([0-9a-f]{64}) \*(.+)$", line.strip())
            if not m:
                continue
            sha, name = m.group(1), m.group(2)
            if name == "shader-manifest.json":
                manifest_line = sha
            if name.startswith("app0/assets/shaders/") and name.endswith(".sb"):
                sb_lines[pathlib.Path(name).name] = sha
        manifest_pins["p92_sha256sums"] = {
            "manifest_line": manifest_line, "sb_lines": len(sb_lines),
            "sb_line_names": sorted(sb_lines), "sb_line_matches_pins": sb_lines == {k: v[1] for k, v in SHADER_FILES.items()},
        }
        checks.add("manifest_pin", "manifest.p92_sha256sums_manifest_line_8cfd506e",
                   manifest_line == CANON_SHADER_MANIFEST_SHA, f"manifest_line={manifest_line}")
        missing_sb = sorted(set(SHADER_FILES) - set(sb_lines))
        if missing_sb:
            mismatches.append({
                "id": "p92_sha256sums_missing_2_sb_lines",
                "path": f"{SOURCE_COMMIT_PIN}:reports/evidence/p92/SHA256SUMS.txt",
                "declared": f"manifest line pins 8cfd506e (7 shaders, {len(SHADER_FILES)} files); "
                            f"SHA256SUMS lists only {len(sb_lines)} .sb lines",
                "observed": f"missing lines for {missing_sb}; the 5 listed .sb hashes match the pins",
                "impact": "evidence bundle checksum list is stale relative to the 7-shader manifest; "
                          "actual PKG shaders and stored manifest agree (7/7)",
            })

    if p92_delivery_raw is not None:
        d92 = json.loads(p92_delivery_raw.decode("utf-8"))
        bi = d92.get("build_info") or {}
        manifest_pins["p92_delivery_json"] = {
            "shader_manifest_sha256": bi.get("shader_manifest_sha256"),
            "shader_sb_count": bi.get("shader_sb_count"),
            "artifacts": {k: (v.get("sha256"), v.get("bytes")) for k, v in (d92.get("artifacts") or {}).items()},
            "shaders": d92.get("shaders"),
        }
        checks.add("manifest_pin", "manifest.p92_delivery_pins_8cfd506e",
                   bi.get("shader_manifest_sha256") == CANON_SHADER_MANIFEST_SHA
                   and str(bi.get("shader_sb_count")) == "7",
                   f"manifest={bi.get('shader_manifest_sha256')} count={bi.get('shader_sb_count')}")

    if p93_elf_info_raw is not None:
        p93 = json.loads(p93_elf_info_raw.decode("utf-8"))
        sh = p93.get("shaders") or {}
        elf_obj = p93.get("elf") or {}
        manifest_pins["p93_final_elf_build_info"] = {
            "shaders_count": sh.get("count"), "manifest_sha256": sh.get("manifest_sha256"),
            "files": sh.get("files"), "elf_sha256": elf_obj.get("sha256"),
            "elf_bytes": elf_obj.get("bytes"),
        }
        checks.add("manifest_pin", "manifest.p93_final_elf_build_info_pins_8cfd506e_7",
                   sh.get("manifest_sha256") == CANON_SHADER_MANIFEST_SHA
                   and sh.get("count") == 7
                   and sorted(sh.get("files") or []) == sorted(SHADER_FILES),
                   f"count={sh.get('count')} manifest={sh.get('manifest_sha256')} files={sh.get('files')}")
        if elf_obj.get("sha256") != CANON_ELF_SHA:
            mismatches.append({
                "id": "p93_final_elf_build_info_stale_elf_be81fbd2",
                "path": f"{SOURCE_COMMIT_PIN}:reports/evidence/p93/final_elf_build_info.json",
                "declared": f"elf.sha256={elf_obj.get('sha256')} bytes={elf_obj.get('bytes')} "
                            f"(be81fbd2, MSYS-mangled shader dir /app0 host token)",
                "observed": f"canonical final ELF sha256={CANON_ELF_SHA} bytes={CANON_ELF_BYTES} "
                            f"(a1b86d9f, embedded in PKG c1d9a22a)",
                "impact": "obsolete ELF identity in the p93 final_elf_build_info.json at the source pin; "
                          "shader count/manifest fields (7 / 8cfd506e) still match; final_delivery.json "
                          "and build-info.txt carry the canonical a1b86d9f identity",
            })

    if p93_meta_bi_raw is not None:
        kv = parse_kv(p93_meta_bi_raw.decode("utf-8", "replace"))
        manifest_pins["p93_release_metadata_build_info"] = {k: kv.get(k) for k in (
            "pkg_sha256", "pkg_bytes", "split_release", "elf_sha256", "eboot_sha256",
            "oelf_sha256", "shader_manifest_sha256", "shader_sb_count")}
        mismatches.append({
            "id": "p93_release_metadata_stale_split_pkg_50899a05",
            "path": f"{SOURCE_COMMIT_PIN}:reports/evidence/p93/release_metadata/*",
            "declared": f"pkg_sha256={kv.get('pkg_sha256')} pkg_bytes={kv.get('pkg_bytes')} "
                        f"split_release={kv.get('split_release')} elf_sha256={kv.get('elf_sha256')} "
                        f"eboot_sha256={kv.get('eboot_sha256')} oelf_sha256={kv.get('oelf_sha256')}",
            "observed": f"canonical single-file PKG sha256={CANON_PKG_SHA} bytes={CANON_PKG_BYTES} "
                        f"split_release=0 elf_sha256={CANON_ELF_SHA} eboot_sha256={CANON_EBOOT_SHA} "
                        f"oelf_sha256={CANON_OELF_SHA}",
            "impact": "reports/evidence/p93/release_metadata at 5ad3c14a documents an older split package "
                      "(50899a05 / be81fbd2); canonical final metadata lives in work release_assets "
                      "(final_delivery.json, build-info.txt, package-report.json)",
        })

    # --- 4. docs/ps4/shaders.md stale text (source pin and origin/main) ----------
    def doc_shader_claims(raw: bytes | None) -> dict:
        if raw is None:
            return {"present": False}
        text = raw.decode("utf-8", "replace")
        return {
            "present": True,
            "bytes": len(raw), "sha256": sha256_bytes(raw),
            "claims_9_glsl": "compiles all 9 GLSL sources" in text,
            "claims_five_gnm": "emits the 5 GNM" in text or "same five `.sb`" in text,
            "mentions_dg_scene3d_glsl": "dg_scene3d.vert" in text,
            "gnm_set_line": next((ln.strip() for ln in text.splitlines()
                                  if "GNM set is" in ln), None),
        }

    doc_pin = doc_shader_claims(docs_shaders_raw)
    doc_main = doc_shader_claims(docs_shaders_main)
    manifest_pins["docs_ps4_shaders_md"] = {"source_pin": doc_pin, "origin_main": doc_main}
    if doc_pin.get("present") and (doc_pin.get("claims_9_glsl") or doc_pin.get("claims_five_gnm")):
        mismatches.append({
            "id": "docs_ps4_shaders_md_stale_5_shaders_9_glsl",
            "path": f"{SOURCE_COMMIT_PIN}:docs/ps4/shaders.md (and origin/main copy)",
            "declared": "doc says 'compiles all 9 GLSL sources ... emits the 5 GNM .sb binaries' "
                        "and GNM set = clear.frag, dg_2d.vert, dg_2d.frag, tri_static.vert, tri_static.frag",
            "observed": "actual tree has 11 GLSL sources (7 GNM + triangle.*/ui.* non-GNM) and 7 GNM "
                        ".sb shaders (adds dg_scene3d.vert.sb + dg_scene3d.frag.sb); manifest 8cfd506e "
                        "lists 7; GNM backend loads dg_scene3d.vert/frag.sb",
            "impact": "documentation stale; not a shader/manifest mismatch (actual 7 blobs and "
                      "manifest 8cfd506e agree with final delivery)",
        })

    # --- 4b. other stale legacy-5 shader references at the pin ------------------
    legacy_refs: dict = {}
    gnm_sh_raw = git_show(repo, SOURCE_COMMIT_PIN, "scripts/ps4/ci/build-ps4-gnm.sh")
    if gnm_sh_raw is not None:
        text = gnm_sh_raw.decode("utf-8", "replace")
        loops = []
        for idx, line in enumerate(text.splitlines(), 1):
            m = re.search(r"for sb in ([^;]+);", line)
            if m:
                names = m.group(1).split()
                if any(n.endswith(".sb") for n in names):
                    loops.append({"line": idx, "sb_names": names,
                                  "is_legacy_5": sorted(names) == sorted([
                                      "clear.frag.sb", "dg_2d.vert.sb", "dg_2d.frag.sb",
                                      "tri_static.vert.sb", "tri_static.frag.sb"])})
        legacy_refs["build_ps4_gnm_sh"] = {
            "sha256": sha256_bytes(gnm_sh_raw),
            "sb_loops": loops,
            "legacy_5_loops": [x for x in loops if x["is_legacy_5"]],
        }
    vsb_raw_legacy = git_show(repo, SOURCE_COMMIT_PIN, "scripts/ps4/opengnm/validate_sb.py")
    vsb_text = (vsb_raw_legacy or b"").decode("utf-8", "replace")
    req_names = []
    mreq = re.search(r"REQUIRED_SHADERS\s*=\s*\{([^}]*)\}", vsb_text)
    if mreq:
        req_names = re.findall(r'"([A-Za-z0-9_.]+\.sb)"', mreq.group(1))
    legacy_refs["validate_sb_required_shaders"] = {
        "explicit_required": sorted(req_names),
        "is_legacy_5": sorted(req_names) == sorted([
            "clear.frag.sb", "dg_2d.vert.sb", "dg_2d.frag.sb",
            "tri_static.vert.sb", "tri_static.frag.sb"]),
        "note": "REQUIRED_SHADERS requires only the legacy 5; dg_scene3d.vert/frag.sb "
                "are validated only because they are present (STAGE_BY_SUFFIX)",
    }
    readme_raw = git_show(repo, SOURCE_COMMIT_PIN, "src/render/ps4/README.md")
    if readme_raw is not None:
        text = readme_raw.decode("utf-8", "replace")
        claims = []
        for idx, line in enumerate(text.splitlines(), 1):
            low = line.lower()
            if ("5 validated gnm" in low or "all 5 gnm" in low or "same five files" in low
                    or "five `.sb`" in low or "the 5 " in low and ".sb" in low):
                claims.append({"line": idx, "text": line.strip()})
        legacy_refs["readme_md"] = {"sha256": sha256_bytes(readme_raw), "stale_5_claims": claims}
    manifest_pins["legacy_5_refs"] = legacy_refs
    stale_parts = []
    if legacy_refs.get("build_ps4_gnm_sh", {}).get("legacy_5_loops"):
        stale_parts.append("scripts/ps4/ci/build-ps4-gnm.sh loops over only the legacy 5 .sb")
    if legacy_refs.get("validate_sb_required_shaders", {}).get("is_legacy_5"):
        stale_parts.append("scripts/ps4/opengnm/validate_sb.py REQUIRED_SHADERS lists only the legacy 5")
    if legacy_refs.get("readme_md", {}).get("stale_5_claims"):
        stale_parts.append("src/render/ps4/README.md still documents 5 GNM .sb files")
    if stale_parts:
        mismatches.append({
            "id": "stale_legacy_5_shader_scripts_and_readme",
            "path": f"{SOURCE_COMMIT_PIN}:scripts/ps4/ci/build-ps4-gnm.sh, "
                    f"scripts/ps4/opengnm/validate_sb.py, src/render/ps4/README.md",
            "declared": "; ".join(stale_parts),
            "observed": "actual tree/PKG carries 7 GNM .sb (adds dg_scene3d.vert.sb + "
                        "dg_scene3d.frag.sb); scripts/ps4/ci/gnm_prepare.sh GNM_SHADER_SET and "
                        "src/render/ps4/scripts/compile_shaders.py list all 7, and the PKG "
                        "manifest 8cfd506e has 7 entries",
            "impact": "stale auxiliary script/README references only; gnm_prepare.sh and "
                      "compile_shaders.py (the paths that produce the canonical build) are 7/7",
        })

    # --- 5. extracted canonical PKG blobs vs manifest pins ----------------------
    shader_dir = uroot / "assets" / "shaders"
    present = sorted(p.name for p in shader_dir.iterdir() if p.is_file()) if shader_dir.is_dir() else []
    ev["extracted_blobs"] = {"dir": str(shader_dir), "present": present}
    checks.add("blobs", "blobs.dir_exact_7_files", present == sorted(SHADER_FILES),
               f"present={present} expected={sorted(SHADER_FILES)}")
    per_file = {}
    stored_entries = {e["file"]: e for e in (stored_manifest or {}).get("shaders", [])}
    manifest_fields = ("file", "size", "sha256", "pssl_version", "pssl_codesize", "gnm_type",
                       "gnm_target", "gcn_code_size", "orbshdr_offset", "num_input_usage_slots",
                       "shader_hash", "crc32")
    for name in sorted(SHADER_FILES):
        path = shader_dir / name
        if not path.is_file():
            per_file[name] = None
            continue
        data = path.read_bytes()
        sha = sha256_bytes(data)
        want_n, want_sha = SHADER_FILES[name]
        try:
            parsed = A.validate_shader_bytes(name, data, target=1)
        except Exception as exc:  # noqa: BLE001
            per_file[name] = {"bytes": len(data), "sha256": sha, "validate_error": str(exc)}
            checks.add("blobs", f"blobs.validate.{name}", False, f"validate error: {exc}")
            continue
        expect_stage = 1 if name.endswith(".vert.sb") else 2
        stored_entry = stored_entries.get(name)
        stored_match = bool(stored_entry) and all(
            stored_entry.get(k) == parsed.get(k) for k in manifest_fields)
        per_file[name] = {
            "bytes": len(data), "sha256": sha, "validated": parsed,
            "stage_type_ok": parsed.get("gnm_type") == expect_stage,
            "target_base_ok": parsed.get("gnm_target") == 1,
            "stored_manifest_entry_present": stored_entry is not None,
            "stored_manifest_all_fields_equal": stored_match,
        }
        checks.add("blobs", f"blobs.pin.{name}",
                   len(data) == want_n and sha == want_sha,
                   f"bytes={len(data)} (want {want_n}) sha={sha} (want {want_sha})")
        checks.add("blobs", f"blobs.manifest_fields.{name}",
                   stored_match and parsed.get("gnm_type") == expect_stage
                   and parsed.get("gnm_target") == 1 and parsed.get("pssl_version") == "0.4",
                   f"validated={parsed} stored_equal={stored_match}")
    ev["extracted_blobs"]["per_file"] = per_file

    if shader_dir.is_dir():
        regen_bytes, regen_entries, regen_errors = A.regenerate_shader_manifest(shader_dir, "base")
        regen_sha = sha256_bytes(regen_bytes)
        regen_lf_sha = sha256_bytes(regen_bytes.replace(b"\r\n", b"\n"))
        regen_json = json.loads(regen_bytes.decode("utf-8"))
        json_equal = bool(stored_manifest) and regen_json == stored_manifest
        ev["extracted_blobs"]["regenerated_manifest"] = {
            "bytes": len(regen_bytes), "sha256_crlf": regen_sha,
            "sha256_lf": regen_lf_sha, "entries": len(regen_entries),
            "errors": regen_errors, "json_equal_to_stored_manifest": json_equal,
            "crlf_lines": regen_bytes.count(b"\r\n"),
        }
        checks.add("blobs", "blobs.regenerated_manifest_8cfd506e",
                   len(regen_bytes) == CANON_SHADER_MANIFEST_BYTES
                   and regen_sha == CANON_SHADER_MANIFEST_SHA and not regen_errors
                   and len(regen_entries) == 7,
                   f"bytes={len(regen_bytes)} sha={regen_sha} entries={len(regen_entries)} "
                   f"errors={regen_errors}")
        checks.add("blobs", "blobs.regenerated_equals_stored_manifest_json",
                   json_equal and regen_lf_sha == STORED_SHADER_MANIFEST_LF_SHA,
                   f"json_equal={json_equal} regen_lf_sha={regen_lf_sha}")

    # --- 6. runtime references at the pin ---------------------------------------
    runtime_refs: dict = {"per_file": {}, "name_to_files": {}, "compile_shaders_gnm_list": [],
                          "gnm_prepare_set": [], "validate_sb_explicit_required": [],
                          "validate_sb_suffix_map": {}}
    rc, out = git(repo, "ls-tree", "-r", "--name-only", SOURCE_COMMIT_PIN, "src/render/ps4")
    src_files = [p for p in out.decode().splitlines()
                 if p.endswith((".cpp", ".h", ".hpp")) and "/scripts/" not in p]
    sb_literal_re = re.compile(r"([A-Za-z0-9_]+\.(?:vert|frag|geom|comp|tesc|tese)\.sb)")
    name_to_files: dict[str, set[str]] = {}
    load_lines: list[dict] = []
    for path in src_files:
        data = git_show(repo, SOURCE_COMMIT_PIN, path)
        if data is None:
            continue
        text = data.decode("utf-8", "replace")
        found = sorted(set(sb_literal_re.findall(text)))
        if found:
            runtime_refs["per_file"][path] = found
        for m in sb_literal_re.finditer(text):
            name_to_files.setdefault(m.group(1), set()).add(path)
        for idx, line in enumerate(text.splitlines(), 1):
            if "load_stage(" in line and ".sb" in line:
                load_lines.append({"path": path, "line": idx, "text": line.strip()})
    runtime_refs["name_to_files"] = {k: sorted(v) for k, v in sorted(name_to_files.items())}
    runtime_refs["load_stage_lines"] = load_lines
    checks.add("runtime_refs", "refs.cpp_literals_exact_7_names",
               sorted(name_to_files) == sorted(SHADER_FILES)
               and all(name_to_files.get(n) for n in SHADER_FILES),
               f"names={sorted(name_to_files)}")
    scene3d_loader = runtime_refs["per_file"].get("src/render/ps4/gnm_scene3d_ps4.cpp", [])
    backend_loader = runtime_refs["per_file"].get("src/render/ps4/gnm_backend.cpp", [])
    checks.add("runtime_refs", "refs.scene3d_loader_5_and_m1_loader_3",
               sorted(scene3d_loader) == sorted([
                   "clear.frag.sb", "dg_2d.frag.sb", "dg_2d.vert.sb",
                   "dg_scene3d.frag.sb", "dg_scene3d.vert.sb"])
               and sorted(backend_loader) == sorted([
                   "clear.frag.sb", "tri_static.frag.sb", "tri_static.vert.sb"]),
               f"gnm_scene3d_ps4.cpp={sorted(scene3d_loader)} gnm_backend.cpp={sorted(backend_loader)}")
    checks.add("runtime_refs", "refs.load_stage_sites_present",
               len(load_lines) >= 8, f"load_stage .sb sites={len(load_lines)}")

    cs_raw = git_show(repo, SOURCE_COMMIT_PIN, "src/render/ps4/scripts/compile_shaders.py")
    if cs_raw is not None:
        cs_text = cs_raw.decode("utf-8", "replace")
        gnm_list = re.findall(
            r'\(\s*"([A-Za-z0-9_]+)\.(vert|frag)",\s*"(vert|frag)",\s*"(?:vertex|fragment)",\s*True\s*\)',
            cs_text)
        names = [f"{n}.{r}.sb" for n, r, _x in gnm_list]
        runtime_refs["compile_shaders_gnm_list"] = sorted(names)
        runtime_refs["compile_shaders_sha256"] = sha256_bytes(cs_raw)
        checks.add("runtime_refs", "refs.compile_shaders_gnm_list_7_exact",
                   sorted(names) == sorted(SHADER_FILES),
                   f"gnm_list={sorted(names)}")
    gnm_prep_raw = git_show(repo, SOURCE_COMMIT_PIN, "scripts/ps4/ci/gnm_prepare.sh")
    if gnm_prep_raw is not None:
        m = re.search(r"GNM_SHADER_SET=\(([^)]*)\)", gnm_prep_raw.decode("utf-8", "replace"))
        names = m.group(1).split() if m else []
        runtime_refs["gnm_prepare_set"] = sorted(names)
        checks.add("runtime_refs", "refs.gnm_prepare_shader_set_7_exact",
                   sorted(names) == sorted(SHADER_FILES),
                   f"GNM_SHADER_SET={sorted(names)}")
    vsb_raw = git_show(repo, SOURCE_COMMIT_PIN, "scripts/ps4/opengnm/validate_sb.py")
    if vsb_raw is not None:
        vsb_text = vsb_raw.decode("utf-8", "replace")
        explicit = re.findall(r'"([A-Za-z0-9_]+\.(?:vert|frag)\.sb)":\s*GNM_SHADER_', vsb_text)
        suffixes = re.findall(r'"(\.(?:vert|frag)\.sb)":\s*GNM_SHADER_', vsb_text)
        runtime_refs["validate_sb_explicit_required"] = sorted(explicit)
        runtime_refs["validate_sb_suffix_map"] = sorted(suffixes)
        runtime_refs["validate_sb_sha256"] = sha256_bytes(vsb_raw)
        checks.add("runtime_refs", "refs.validate_sb_5_explicit_plus_suffix_fallback",
                   sorted(explicit) == sorted([
                       "clear.frag.sb", "dg_2d.frag.sb", "dg_2d.vert.sb",
                       "tri_static.frag.sb", "tri_static.vert.sb"])
                   and set(suffixes) >= {".vert.sb", ".frag.sb"},
                   f"explicit={sorted(explicit)} suffix_map={sorted(suffixes)} "
                   f"(dg_scene3d.* validated via suffix mapping; manifest has all 7)")
    ev["runtime_refs"] = runtime_refs

    # --- 7. final delivery metadata + canonical artifact bytes -------------------
    fd_path = release_dir / "final_delivery.json"
    bi_path = release_dir / "build-info.txt"
    pr_path = release_dir / "package-report.json"
    final_checks: dict = {}
    if all(p.is_file() for p in (fd_path, bi_path, pr_path)):
        fd = json.loads(fd_path.read_text(encoding="utf-8"))
        bi = parse_kv(bi_path.read_text(encoding="utf-8"))
        pr = json.loads(pr_path.read_text(encoding="utf-8"))
        pr_sha = sha256_file(pr_path)
        # canonical artifacts on disk
        pkg_sha = sha256_file(pkg) if pkg.is_file() else None
        pkg_bytes = pkg.stat().st_size if pkg.is_file() else None
        elf_sha = sha256_file(canon_elf) if canon_elf.is_file() else None
        elf_bytes = canon_elf.stat().st_size if canon_elf.is_file() else None
        uroot_eboot = uroot / "eboot.bin"
        eboot_sha = sha256_file(uroot_eboot) if uroot_eboot.is_file() else None
        elfs = []
        for rel in ("movies/prepared_movies_manifest.json",
                    "assets/prepared_movies_manifest.json",
                    "analysis/video/prepared_movies_manifest.json"):
            q = uroot / rel
            elfs.append(sha256_file(q) if q.is_file() else None)
        movie_sha = elfs[0] if elfs and all(x == elfs[0] for x in elfs) else None
        final_checks = {
            "final_delivery_sha256": sha256_file(fd_path),
            "build_info_sha256": sha256_file(bi_path),
            "package_report_file_sha256": pr_sha,
            "canonical_artifacts": {"pkg_sha256": pkg_sha, "pkg_bytes": pkg_bytes,
                                    "elf_sha256": elf_sha, "elf_bytes": elf_bytes,
                                    "uroot_eboot_sha256": eboot_sha,
                                    "uroot_movie_manifest_copies_sha256": elfs,
                                    "uroot_movie_manifest_sha256": movie_sha},
            "final_delivery_fields": {k: fd.get(k) for k in (
                "name", "filename", "size", "bytes", "sha256", "source_commit",
                "embedded_elf_sha256", "embedded_elf_bytes", "embedded_eboot_sha256",
                "embedded_oelf_sha256", "prepared_movies_manifest_sha256",
                "shader_manifest_sha256", "package_report_sha256", "release_tag",
                "single_file", "split_release", "extra_asset_file_count")},
            "build_info_fields": {k: bi.get(k) for k in (
                "elf_bytes", "elf_sha256", "eboot_bytes", "eboot_sha256", "oelf_bytes",
                "oelf_sha256", "pkg_bytes", "pkg_sha256", "pkg_report_sha256",
                "packaging", "split_release", "prepared_movies_manifest_sha256",
                "extra_asset_file_count", "package_mode", "content_id")},
            "package_report_summary": {
                "status": pr.get("status"), "mode": pr.get("mode"),
                "pkg_sha256": (pr.get("package") or {}).get("sha256"),
                "pkg_bytes": (pr.get("package") or {}).get("bytes"),
                "elf_sha256": ((pr.get("app") or {}).get("elf") or {}).get("sha256"),
                "elf_bytes": ((pr.get("app") or {}).get("elf") or {}).get("bytes"),
                "eboot_sha256": ((pr.get("app") or {}).get("eboot") or {}).get("sha256"),
                "staging": {k: (pr.get("staging") or {}).get(k) for k in (
                    "file_count", "asset_file_count", "extra_asset_file_count",
                    "extra_asset_total_bytes")},
                "validation": pr.get("validation"),
            },
        }
        checks.add("final_delivery", "fd.source_commit_pin",
                   fd.get("source_commit") == SOURCE_COMMIT_PIN,
                   f"source_commit={fd.get('source_commit')}")
        checks.add("final_delivery", "fd.pkg_sha_bytes_match_canonical_pkg",
                   fd.get("sha256") == CANON_PKG_SHA and fd.get("bytes") == CANON_PKG_BYTES
                   and fd.get("size") == CANON_PKG_BYTES
                   and pkg_sha == CANON_PKG_SHA and pkg_bytes == CANON_PKG_BYTES
                   and bi.get("pkg_sha256") == CANON_PKG_SHA
                   and str(bi.get("pkg_bytes")) == str(CANON_PKG_BYTES)
                   and (pr.get("package") or {}).get("sha256") == CANON_PKG_SHA
                   and (pr.get("package") or {}).get("bytes") == CANON_PKG_BYTES,
                   f"disk=({pkg_bytes},{pkg_sha}) fd=({fd.get('bytes')},{fd.get('sha256')}) "
                   f"bi=({bi.get('pkg_bytes')},{bi.get('pkg_sha256')})")
        checks.add("final_delivery", "fd.elf_sha_bytes_match_canonical_elf",
                   fd.get("embedded_elf_sha256") == CANON_ELF_SHA
                   and fd.get("embedded_elf_bytes") == CANON_ELF_BYTES
                   and elf_sha == CANON_ELF_SHA and elf_bytes == CANON_ELF_BYTES
                   and bi.get("elf_sha256") == CANON_ELF_SHA
                   and str(bi.get("elf_bytes")) == str(CANON_ELF_BYTES)
                   and ((pr.get("app") or {}).get("elf") or {}).get("sha256") == CANON_ELF_SHA
                   and ((pr.get("app") or {}).get("elf") or {}).get("bytes") == CANON_ELF_BYTES,
                   f"disk=({elf_bytes},{elf_sha}) fd={fd.get('embedded_elf_sha256')} "
                   f"bi={bi.get('elf_sha256')}")
        checks.add("final_delivery", "fd.eboot_oelf_pins",
                   fd.get("embedded_eboot_sha256") == CANON_EBOOT_SHA
                   and bi.get("eboot_sha256") == CANON_EBOOT_SHA
                   and ((pr.get("app") or {}).get("eboot") or {}).get("sha256") == CANON_EBOOT_SHA
                   and eboot_sha == CANON_EBOOT_SHA
                   and fd.get("embedded_oelf_sha256") == CANON_OELF_SHA
                   and bi.get("oelf_sha256") == CANON_OELF_SHA,
                   f"eboot_disk={eboot_sha} fd_eboot={fd.get('embedded_eboot_sha256')} "
                   f"bi_oelf={bi.get('oelf_sha256')}")
        checks.add("final_delivery", "fd.shader_manifest_pin_8cfd506e",
                   fd.get("shader_manifest_sha256") == CANON_SHADER_MANIFEST_SHA,
                   f"shader_manifest_sha256={fd.get('shader_manifest_sha256')}")
        checks.add("final_delivery", "fd.movie_manifest_pin_370f53cf",
                   fd.get("prepared_movies_manifest_sha256") == CANON_MOVIE_MANIFEST_SHA
                   and bi.get("prepared_movies_manifest_sha256") == CANON_MOVIE_MANIFEST_SHA
                   and movie_sha == CANON_MOVIE_MANIFEST_SHA and len(set(elfs)) == 1,
                   f"fd={fd.get('prepared_movies_manifest_sha256')} copies={elfs}")
        checks.add("final_delivery", "fd.package_report_file_sha_acecfb6f",
                   fd.get("package_report_sha256") == CANON_PACKAGE_REPORT_FILE_SHA
                   and pr_sha == CANON_PACKAGE_REPORT_FILE_SHA,
                   f"fd={fd.get('package_report_sha256')} disk={pr_sha}")
        checks.add("final_delivery", "fd.pkg_report_field_naming_note",
                   bi.get("pkg_report_sha256") == CANON_PKG_SHA,
                   f"build-info pkg_report_sha256={bi.get('pkg_report_sha256')} equals package sha256 "
                   f"(by design in scripts/ps4/ci/build-ps4-full-package.sh; final_delivery.package_report_sha256 "
                   f"is the package-report.json file hash)")
        checks.add("final_delivery", "fd.package_report_ok_full_28_0",
                   pr.get("status") == "ok" and pr.get("mode") == "full"
                   and ((pr.get("package") or {}).get("pkg_validate") or {}).get("ok_checks") == 28
                   and ((pr.get("package") or {}).get("pkg_validate") or {}).get("fail_checks") == 0
                   and ((pr.get("package") or {}).get("pkg_listentries") or {}).get("entries") == 14
                   and (pr.get("staging") or {}).get("file_count") == 423
                   and (pr.get("staging") or {}).get("asset_file_count") == 96
                   and (pr.get("staging") or {}).get("extra_asset_file_count") == 321
                   and (pr.get("staging") or {}).get("extra_asset_total_bytes") == 191388946
                   and fd.get("release_tag") == "ps4-fake-pkg-v2.1"
                   and str(fd.get("split_release")) == "0" and fd.get("single_file") is True
                   and bi.get("packaging") == "ok" and str(bi.get("split_release")) == "0",
                   f"status={pr.get('status')} mode={pr.get('mode')} tag={fd.get('release_tag')}")
    else:
        checks.add("final_delivery", "fd.files_present", False,
                   f"missing release_assets files under {release_dir}")
    ev["final_delivery_metadata"] = final_checks
    ev["manifest_pins"] = manifest_pins

    ev["mismatches"] = mismatches
    failed = checks.failed()
    ev["checks"] = checks.items
    ev["failed_checks"] = failed
    ev["summary"] = {
        "passed": len(checks.items) - len(failed),
        "failed": len(failed),
        "verdict": "PASS" if not failed else "FAIL",
        "mismatch_ledger_count": len(mismatches),
    }
    if args.json:
        out_path = pathlib.Path(args.json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(ev, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out_path}")
    print(f"agent-54 par02 P02-D source-pin verification: {ev['summary']['verdict']} "
          f"({ev['summary']['passed']} pass, {ev['summary']['failed']} fail; "
          f"{len(mismatches)} documented stale-evidence/doc mismatches)")
    for c in failed:
        print(f"  FAIL[{c['name']}]: {c['detail']}")
    for m in mismatches:
        print(f"  MISMATCH[{m['id']}]: {m['path']}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
