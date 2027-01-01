#!/usr/bin/env python3
"""p95 helper (agent-53): independent crash-fix / final-p93 closure evidence auditor.

Audits whether the urgent PS4 crash report on the interim TEST-ONLY package
(sha256 6c411665...) is (a) root-caused with recorded evidence and (b) fixed
and verified in the final single-file PKG v2.1, using only fail-closed checks
over the candidate tree evidence and optional live GitHub release data.

This complements the host boot-slice crash gate (agent-21/50): it does NOT
simulate the game boot.  It checks semantic closure of published evidence:

  * the 3 boot-required /app0 files exist in the candidate tree with the
    pinned sha256/bytes (the proven root cause of the interim crash);
  * p93 docs/evidence record the interim 6c411665 root cause;
  * a final, non-interim, non-stale single-file PKG evidence record exists with
    a passing verifier result, canonical p95+p87 ELF a1b86d9f (8,561,560 B,
    built from 5ad3c14a; be81fbd2/d6942f9a/796913c1/f5f288ed/950c7ed0 are
    rejected as unshippable or superseded), 7-shader manifest 8cfd506e,
    321-extra staging including the 3 boot files, and the uniform720 manifest
    semantic identity (292,017 B, 85/85 1280x720, output_bytes 118,386,369);
    raw sha 4525faa9 is treated as run-volatile;
  * reports/tasks/p93.md exists with the required sections and crash evidence;
  * a ps4-fake-pkg-v2.1 release/tag with a single-file .pkg asset matching the
    declared hash/bytes exists on GitHub (live via --live-github or a fixture);
  * optional local --pkg is hashed/sized/magic-checked and matched.

Exit codes: 0 CRASH_FIX_CLOSURE_VERIFIED, 2 CRASH_FIX_CLOSURE_PENDING (honest
missing prerequisites), 1 CRASH_FIX_EVIDENCE_INCONSISTENT (contradiction /
stale/interim artifact passed off as final), 5 harness error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

SCHEMA = "dgps4.p95.p93-crash-closure-audit.v1"

INTERIM_SHA = "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191"
INTERIM_BYTES = 2783248384
# ELF pin history:
# - be81fbd2 was the previously pinned "final" p93 ELF, but agent-45/agent-59
#   proved it embeds the Git-Bash MSYS path 'C:/Program Files/Git/app0/assets/shaders'
#   (only C:/ string in the ELF) instead of '/app0/assets/shaders' and must not ship.
# - f5f288ed (8,424,520 B) is a shader-dir-clean ELF built from the older
#   ef7b95f4 tree (still carries the synthetic victory_coin_reward=100 hook and
#   predates p86/p87/p90/p20/p95-tip changes) -> superseded, test-only only.
# - 950c7ed0 (8,539,832 B) is the p95-tip a900566a rebuild without the p87 merge
#   -> superseded by the owner-declared canonical p95+p87 rebuild.
# - a1b86d9f (8,561,560 B) is the owner-declared canonical v2.1 ELF built
#   byte-identically (a44/a45+a29+a14+a45-repro) from 5ad3c14a
#   (origin/agent-1/help-p95: p95 a900566a + p87 385fbe40); 0 host tokens, 1
#   NUL-wrapped '/app0/assets/shaders'.  Other future rebuild shas are accepted
#   only if not in SUPERSEDED_ELFS (crash/ELF gate confirms clean path).
OLD_BAD_ELF_SHA = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
STALE_TREE_ELF_SHA = "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208"
P95_TIP_ELF_SHA = "950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8"
CANONICAL_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANONICAL_ELF_BYTES = 8561560
CANONICAL_TREE_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
FINAL_ELF_SHA = CANONICAL_ELF_SHA
FINAL_ELF_BYTES = CANONICAL_ELF_BYTES
SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
OLD_INTERIM_ELF_SHA = "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35"
OLD_P21_ELF_SHA = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
SUPERSEDED_ELFS = {
    OLD_BAD_ELF_SHA: "P0 unshippable: embeds 'C:/Program Files/Git/app0/assets/shaders' (MSYS path rewrite; agent-45/agent-59) instead of '/app0/assets/shaders'",
    OLD_INTERIM_ELF_SHA: "old p92 interim ELF (TEST-ONLY 6c411665 package)",
    OLD_P21_ELF_SHA: "old p21 ELF from PKG v2.0",
    STALE_TREE_ELF_SHA: "stale ef7b95f4 tree: synthetic victory_coin_reward=100 hook, lacks p86/p87/p90/p20 (agent-6/agent-35/agent-51 owner decision: NOT shippable)",
    P95_TIP_ELF_SHA: "p95-tip a900566a rebuild without p87 merge; superseded by canonical 5ad3c14a ELF a1b86d9f",
    "277b75e1": "old pre-final candidate ELF (agent-38 p92 candidate, 8,422,760 B)",
}
BAD_ELF_SHAS = {OLD_BAD_ELF_SHA, STALE_TREE_ELF_SHA, P95_TIP_ELF_SHA}
OLD_TREE_CLEAN_ELFS = {}
KNOWN_CLEAN_ELF_PREFIXES = ("a1b86d9f",)
CANONICAL_PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
CANONICAL_PKG_BYTES = 2784952320
OLD_AGENT51_SPLIT_PKG_SHA = "50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e"
STALE_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
UNIFORM720_SEMANTIC = {
    "bytes": 292017,
    "entries": 85,
    "policy": "uniform720",
    "resolution": "1280x720",
    "output_bytes": 118386369,
    "pack_digest_prefix": "a670e088",
}
VOLATILE_RAW_PIN = "4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da"
BOOT_FILES = {
    "analysis/gameplay/blueprint_probe.json": {
        "sha256": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
        "bytes": 119926,
    },
    "analysis/gameplay/extracted/event_scripts/title.json": {
        "sha256": "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
        "bytes": 8457,
    },
    "analysis/video/video_inventory.json": {
        "sha256": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
        "bytes": 491557,
    },
}
DEFAULT_REPO_SLUG = "aminegold2011-crypto/drunken-goddess-ps4"
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_REPORT_SECTIONS = ("## Summary", "## Findings", "## Changes", "## Verification", "## Handoff")
KNOWN_OLD_PKGS = {
    OLD_AGENT51_SPLIT_PKG_SHA: "old agent-51 split v2.0-era candidate (8 extras, sha 50899a05)",
    "14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82": "agent-50 gofile upload 3riUYlij (a13c run_final_a13c.sh): embeds P0-unshippable be81fbd2 ELF (host-mangled shader path); MUST NOT be published or downloaded as final",
    "79f913b4": "a50 79f913b4 build (F5F288ED-era payload): embeds P0-unshippable be81fbd2 ELF -> not shippable",
    "9619874f": "a14 final_out2 (withdrawn): embeds P0-unshippable be81fbd2 ELF -> not shippable",
    "2f3fd939": "a14 final_out (withdrawn): embeds P0-unshippable be81fbd2 ELF -> not shippable",
    "85696293147fe7373374c93aed914cef5e0db5ca0f3d7753214d80dc7cba57e0": "a59 fixed-ELF candidate on a30: clean shader dir but stale ef7b95f4 tree (F5F288ED, synthetic coin hook, no p86/p87/p90) -> test-only, superseded by canonical a1b86d9f",
    "6a334b321d6badcfa4aa125829d0fca527aad26ef36d21b2adb1d6ff81764823": "a24 fixed-ELF candidate on a30: clean shader dir but stale ef7b95f4 tree (F5F288ED) -> test-only, superseded by canonical a1b86d9f",
}
STALE_PKG_PREFIXES = {
    "14681c9e": KNOWN_OLD_PKGS["14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82"],
    "79f913b4": KNOWN_OLD_PKGS["79f913b4"],
    "9619874f": KNOWN_OLD_PKGS["9619874f"],
    "2f3fd939": KNOWN_OLD_PKGS["2f3fd939"],
    "85696293": KNOWN_OLD_PKGS["85696293147fe7373374c93aed914cef5e0db5ca0f3d7753214d80dc7cba57e0"],
    "6a334b32": KNOWN_OLD_PKGS["6a334b321d6badcfa4aa125829d0fca527aad26ef36d21b2adb1d6ff81764823"],
}


def _utcnow() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
            n += len(b)
    return h.hexdigest(), n


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace")), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def walk_json(obj, prefix=""):
    """Yield (json_path, value, ancestors)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{prefix}.{k}" if prefix else str(k)
            yield from walk_json(v, p)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            p = f"{prefix}[{i}]"
            yield from walk_json(v, p)
    else:
        yield prefix, obj


def _walk_with_ancestors(obj, prefix="", ancestors=()):
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{prefix}.{k}" if prefix else str(k)
            yield from _walk_with_ancestors(v, p, ancestors + (obj,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            p = f"{prefix}[{i}]"
            yield from _walk_with_ancestors(v, p, ancestors + (obj,))
    else:
        yield prefix, obj, ancestors


def _positive_context(data, ancestors) -> bool:
    """True when a surrounding mapping records an explicit positive/pass state."""
    dicts = [x for x in ancestors if isinstance(x, dict)]
    if isinstance(data, dict):
        dicts.append(data)
    for d in dicts:
        for k in ("ok", "pass", "passed", "verified", "valid"):
            if d.get(k) is True:
                return True
        for k in ("verdict", "status", "result", "state"):
            v = str(d.get(k, "")).strip().upper()
            if v in ("PASS", "PASSED", "OK", "VERIFIED", "VERIFIED_TRUTHFUL", "COMPLETE", "READY"):
                return True
    return False


def _git_head(root: Path):
    import subprocess

    try:
        r = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=20,
        )
        head = r.stdout.strip() if r.returncode == 0 else None
        r2 = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True, text=True, timeout=20,
        )
        dirty = bool(r2.stdout.strip()) if r2.returncode == 0 else None
        return head, dirty
    except Exception:  # noqa: BLE001
        return None, None


def _collect_text_files(root: Path):
    """Collect p93-relevant report/evidence text files (bounded, deterministic)."""
    out = []
    for pat in (
        "reports/tasks/p93*.md",
        "reports/helpers/p93*.md",
        "reports/evidence/p93/**/*.json",
        "reports/evidence/p93/**/*.md",
        "reports/evidence/p93/**/*.txt",
        "reports/evidence/p93/**/*.tsv",
        "analysis/**/*p93*.json",
        "analysis/**/*p93*.md",
        "analysis/release_gate/final/*p93*.json",
        "analysis/release_gate/final/*p93*.md",
        "analysis/release_gate/final/*delivery*.json",
        "analysis/release_gate/final/*v21*.json",
        "analysis/release_gate/agent53/*.json",
    ):
        for p in sorted(root.glob(pat)):
            if p.is_file() and p.stat().st_size <= 4_000_000:
                out.append(p)
    # dedupe
    seen = set()
    uniq = []
    for p in out:
        rp = str(p.resolve())
        if rp not in seen:
            seen.add(rp)
            uniq.append(p)
    return uniq


def check_boot_files(root: Path, config) -> dict:
    res = {}
    for rel, exp in config["boot_files"].items():
        p = root / rel
        item = {
            "path": rel,
            "present": p.is_file(),
            "expected_sha256": exp["sha256"],
            "expected_bytes": exp["bytes"],
        }
        if p.is_file():
            try:
                sha, n = sha256_file(p)
                item.update({"bytes": n, "sha256": sha})
                item["ok"] = (sha == exp["sha256"] and n == exp["bytes"])
            except OSError as exc:
                item.update({"error": str(exc), "ok": False})
        else:
            item["ok"] = False
        res[rel] = item
    return res


def check_interim_root_cause(texts: dict) -> dict:
    """Check p93 docs/evidence record the interim 6c411665 root cause."""
    combined = "\n".join(texts.values())
    hits = {
        "mentions_interim_sha": bool(re.search(r"6c411665", combined, re.I)),
        "mentions_blueprint_probe": "blueprint_probe.json" in combined,
        "mentions_title_json": "title.json" in combined,
        "mentions_video_inventory": "video_inventory.json" in combined,
        "mentions_boot_cause": bool(
            re.search(r"(AssetMissing|Boot\.umap|boot[- _]?(slice|files|required)|missing\s+/app0|MissingAsset)", combined, re.I)
        ),
        "mentions_stale_manifest": bool(re.search(r"(stale|old|non-uniform720|1df0c144).{0,80}prepared_movies_manifest|prepared_movies_manifest.{0,80}(stale|1df0c144)", combined, re.I | re.S)),
        "mentions_interim_elf": OLD_INTERIM_ELF_SHA[:8] in combined.lower(),
        "mentions_interim_shader_path_cause": bool(
            re.search(
                r"(d6942f9a|0x4d898b|4d898b|C:/Program Files/Git|MSYS|DG_PS4_SHADER_DIR|shader[- ]?(path|dir).{0,50}(mangl|broken|bad|wrong|MSYS|Git))",
                combined,
                re.I,
            )
        ),
    }
    ok = all(
        hits[k]
        for k in (
            "mentions_interim_sha",
            "mentions_blueprint_probe",
            "mentions_title_json",
            "mentions_video_inventory",
            "mentions_boot_cause",
        )
    )
    return {"hits": hits, "ok": ok}


def scan_tree_tools_for_volatile_pin(root: Path) -> list:
    """Find tools/scripts that mention the run-volatile raw uniform720 pin."""
    hits = []
    base = root / "tools"
    if not base.is_dir():
        return hits
    for p in sorted(base.rglob("*.py")):
        try:
            if p.stat().st_size > 2_000_000:
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if VOLATILE_RAW_PIN in txt:
            rel = p.relative_to(root).as_posix()
            semantic = bool(re.search(r"(pack_digest|a670e088|semantic_sha|content_sha|uniform720)", txt))
            # look for hard equality on the raw pin
            hard_eq = bool(re.search(re.escape(VOLATILE_RAW_PIN) + r"[\"']?\s*(?:==|!=)|(?:==|!=)\s*[\"']" + re.escape(VOLATILE_RAW_PIN), txt))
            hits.append({"file": rel, "mentions_semantic_tokens": semantic, "hard_raw_equality": hard_eq})
    # also scan scripts/ps4 scripts for the pin
    sbase = root / "scripts"
    if sbase.is_dir():
        for p in sorted(sbase.rglob("*")):
            if not p.is_file() or p.stat().st_size > 2_000_000:
                continue
            if p.suffix.lower() not in (".py", ".sh", ".ps1", ""):
                continue
            try:
                txt = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if VOLATILE_RAW_PIN in txt:
                rel = p.relative_to(root).as_posix()
                hits.append({
                    "file": rel,
                    "mentions_semantic_tokens": bool(re.search(r"(pack_digest|a670e088|semantic|uniform720)", txt)),
                    "hard_raw_equality": bool(re.search(re.escape(VOLATILE_RAW_PIN) + r"[\"']?\s*(?:==|!=)|(?:==|!=)\s*[\"']" + re.escape(VOLATILE_RAW_PIN), txt)),
                })
    return hits


def stale_pkg_reason(sha: str, old_pkgs: dict, prefixes: dict | None = None) -> str | None:
    """Return stale/superseded reason for a PKG sha (exact or known prefix)."""
    low = str(sha or "").lower()
    if low in old_pkgs:
        return str(old_pkgs[low])
    for pref, why in (prefixes if prefixes is not None else STALE_PKG_PREFIXES).items():
        if low.startswith(pref):
            return str(why)
    return None


def analyze_final_evidence(root: Path, texts: dict, json_files: dict, config) -> dict:
    """Extract declared final pkg, ELF/shaders/321/uniform720 facts from evidence."""
    interim_sha = config["interim_sha"]
    final_elf = config["final_elf_sha"]
    shader_sha = config["shader_manifest_sha"]
    old_pkgs = config["known_old_pkgs"]
    stale_prefixes = config.get("stale_pkg_prefixes", STALE_PKG_PREFIXES)

    pkg_candidates = []
    elf_mentions = []
    elf_shas_in_scope = {}
    shader_mentions = []
    extra_counts = []
    uniform_mentions = []
    stale_markers = []

    pkg_file_re = re.compile(r"(^reports/evidence/p93/|p93.*\.json$|final_delivery|delivery.*p93|(?:final|v21).*verify|verify.*(?:final|v21))", re.I)
    skip_file_re = re.compile(r"(preflight|fixture|synthetic|sample|selftest|dry.?run|mock)", re.I)
    for rel, data in sorted(json_files.items()):
        is_pkg_scope = bool(pkg_file_re.search(rel)) and not bool(skip_file_re.search(rel))
        for jpath, value, ancestors in _walk_with_ancestors(data):
            lp = jpath.lower()
            if isinstance(value, str):
                low = value.lower()
                if low in (interim_sha,):
                    stale_markers.append({"file": rel, "path": jpath, "sha256": low})
                if (
                    is_pkg_scope
                    and HEX64_RE.match(low)
                    and (any(k in lp for k in ("pkg", "package")) or lp == "sha256")
                    and "sha256" in lp
                    and not any(tok in lp for tok in ("part", "payload", ".pack", "manifest", "asset", "fixture", "synthetic", "sample", "reference", "mock", "report_sha256", "gp4", "project_file", "sfo", "log"))
                ):
                    pkg_candidates.append({
                        "file": rel,
                        "path": jpath,
                        "sha256": low,
                        "positive_context": _positive_context(data, ancestors),
                    })
                if (
                    is_pkg_scope
                    and HEX64_RE.match(low)
                    and "elf" in lp
                    and "sha" in lp
                    and "oelf" not in lp
                    and not any(tok in lp for tok in ("fixture", "synthetic", "sample", "reference", "host", "tool"))
                ):
                    elf_mentions.append({"file": rel, "path": jpath, "sha256": low})
                    if is_pkg_scope and not skip_file_re.search(rel):
                        elf_shas_in_scope[(rel, jpath)] = low
                if low == shader_sha or (low.startswith("8cfd506e") and len(low) in (8, 12, 16, 64)):
                    shader_mentions.append({"file": rel, "path": jpath})
                if "uniform720" in low and ("prepared_movies_manifest" in low or "prepared_manifest" in lp):
                    uniform_mentions.append({"file": rel, "path": jpath, "value": value[:160]})
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                if any(k in lp for k in ("extra_file", "extras", "extra_count", "extra_asset_file_count")) and value in (321, 310, 318):
                    extra_counts.append({"file": rel, "path": jpath, "value": int(value)})
            elif isinstance(value, str) and value.strip() in ("321",):
                if any(k in lp for k in ("extra", "staged", "staging", "files")):
                    extra_counts.append({"file": rel, "path": jpath, "value": 321})

    # flat sha occurrences in text (reports/evidence) for ELF/shaders/321
    combined_low = "\n".join(texts.values()).lower()
    text_facts = {
        "final_elf_mentioned": final_elf in combined_low,
        "old_bad_elf_mentioned": OLD_BAD_ELF_SHA in combined_low or OLD_BAD_ELF_SHA[:8] in combined_low,
        "shader_dir_p0_documented": bool(
            re.search(r"(C:/Program Files/Git|MSYS|DG_PS4_SHADER_DIR|shader[- ]dir.{0,40}(P0|rewrit|MSYS)|f5f288ed|a1b86d9f)", combined_low)
        ),
        "canonical_elf_mentioned": CANONICAL_ELF_SHA in combined_low,
        "canonical_pkg_mentioned": CANONICAL_PKG_SHA in combined_low,
        "canonical_tree_mentioned": CANONICAL_TREE_COMMIT[:8] in combined_low,
        "shader_manifest_mentioned": shader_sha in combined_low,
        "has_321": bool(re.search(r"\b321\b", combined_low)),
        "has_uniform720": "uniform720" in combined_low,
        "mentions_interim_sha": "6c411665" in combined_low,
        "mentions_old_interim_elf": OLD_INTERIM_ELF_SHA[:8] in combined_low,
        "mentions_old_p21_elf": OLD_P21_ELF_SHA[:8] in combined_low,
        "mentions_stale_manifest": STALE_MANIFEST_SHA[:8] in combined_low,
        "mentions_volatile_pin": VOLATILE_RAW_PIN in combined_low,
        "mentions_pack_digest_a670e088": "a670e088" in combined_low,
        "mentions_output_bytes": "118386369" in combined_low or "118,386,369" in combined_low,
        "mentions_292017": "292017" in combined_low or "292,017" in combined_low,
        "mentions_1280x720": "1280x720" in combined_low,
    }

    # classify pkg candidates
    for c in pkg_candidates:
        sha = c["sha256"]
        if sha == interim_sha:
            c["classification"] = "interim_sha"
        elif stale_pkg_reason(sha, old_pkgs, stale_prefixes):
            c["classification"] = "known_old_stale"
            c["stale_reason"] = stale_pkg_reason(sha, old_pkgs, stale_prefixes)
        elif sha == config.get("old_p21_elf_sha"):
            c["classification"] = "old_elf_as_pkg"
        elif c["positive_context"]:
            c["classification"] = "candidate_final"
        else:
            c["classification"] = "unverified_mention"

    def _pkg_sha_rank(c):
        lp = c["path"].lower()
        leaf = lp.rsplit(".", 1)[-1] if "." in lp else lp
        if lp in ("sha256", "package.sha256", "pkg.sha256", "pkg_sha256", "package_sha256"):
            return 0
        if leaf == "sha256" and ("package" in lp or "pkg" in lp):
            return 0
        return 1

    # consider final JSONs whose filename looks like a final delivery/verification
    final_named = [
        c for c in pkg_candidates
        if c["classification"] == "candidate_final"
        and re.search(r"(final|delivery|v21|release|pkg)", c["file"].lower())
    ]
    declared = None
    cands = [c for c in pkg_candidates if c["classification"] == "candidate_final"]
    if cands:
        def _cand_key(c):
            fn = c["file"].lower()
            fn_is_final = 0 if re.search(r"(final_delivery|final_verify|final_pkg|final_artifact|delivery|v21|release)", fn) else 1
            return (fn_is_final, _pkg_sha_rank(c), c["file"], c["path"])
        declared = sorted(cands, key=_cand_key)[0]
    if declared is None and final_named:
        declared = final_named[0]

    # label/name contradictions for declared final
    label_issues = []
    if declared:
        base_name = declared["file"].lower()
        if any(tok in base_name for tok in ("interim", "test-incomplete")):
            label_issues.append(f"declared final evidence file name looks interim: {declared['file']}")
    for rel, data in json_files.items():
        if not re.search(r"(final|delivery|v21)", rel.lower()):
            continue
        for jpath, value, ancestors in _walk_with_ancestors(data):
            if isinstance(value, str) and "TEST-INCOMPLETE" in value.upper():
                # only an issue if the same doc also declares a final pkg candidate
                pass
    if declared:
        # look at the file that declared it for TEST-INCOMPLETE near package name
        data = json_files.get(declared["file"])
        if data is not None:
            blob = json.dumps(data).upper()
            if "TEST-INCOMPLETE" in blob:
                label_issues.append(f"{declared['file']} contains TEST-INCOMPLETE marker")

    # uniform720 evaluation from explicit JSON fields where available
    u_fields = {"policy": [], "entries": [], "resolution": [], "output_bytes": [], "bytes": [], "pack_digest": []}
    for rel, data in sorted(json_files.items()):
        if "p93" not in rel.lower() and "release_gate/final" not in rel.lower():
            continue
        for jpath, value, ancestors in _walk_with_ancestors(data):
            lp = jpath.lower()
            if "uniform720" not in json.dumps(ancestors[-1] if ancestors else {}).lower() and "uniform720" not in lp:
                continue
            if isinstance(value, str):
                low = value.lower()
                if "policy" in lp and value == "uniform720":
                    u_fields["policy"].append({"file": rel, "path": jpath})
                if "resolution" in lp and value == "1280x720":
                    u_fields["resolution"].append({"file": rel, "path": jpath})
                if "pack_digest" in lp and low.startswith(config["uniform720"]["pack_digest_prefix"]):
                    u_fields["pack_digest"].append({"file": rel, "path": jpath, "value": low})
            elif isinstance(value, int) and not isinstance(value, bool):
                if lp.endswith("bytes") or lp.endswith("size_bytes") or lp.endswith("total_bytes"):
                    if value == config["uniform720"]["bytes"]:
                        u_fields["bytes"].append({"file": rel, "path": jpath})
                if any(k in lp for k in ("entries", "count", "transcoded", "movies")) and value == 85:
                    u_fields["entries"].append({"file": rel, "path": jpath})
                if "output_bytes" in lp and value == config["uniform720"]["output_bytes"]:
                    u_fields["output_bytes"].append({"file": rel, "path": jpath})
    uniform = {
        "fields": u_fields,
        "semantic_ok": bool(
            (u_fields["policy"] or text_facts["has_uniform720"])
            and (u_fields["resolution"] or text_facts["mentions_1280x720"])
            and (u_fields["output_bytes"] or text_facts["mentions_output_bytes"])
            and (u_fields["bytes"] or text_facts["mentions_292017"])
            and (u_fields["pack_digest"] or text_facts["mentions_pack_digest_a670e088"])
        ),
        "text_facts": text_facts,
    }

    pkg_contradictions = []
    seen_con = set()
    for c in pkg_candidates:
        if c.get("positive_context") and c.get("classification") in ("interim_sha", "known_old_stale", "old_elf_as_pkg"):
            key = (c["file"], c["sha256"])
            if key in seen_con:
                continue
            seen_con.add(key)
            c["final_named_file"] = bool(re.search(r"(final_delivery|final_verify|final_pkg|final_artifact|/final\.json$)", c["file"], re.I))
            pkg_contradictions.append(c)

    # declared final ELF: prefer ELF shas inside the declared final evidence file;
    # fall back to ELF sha tokens recorded in p93/final evidence JSON files.
    declared_elf = None
    if declared is not None:
        data = json_files.get(declared["file"])
        if isinstance(data, dict):
            cands = []
            for jpath, value, ancestors in _walk_with_ancestors(data):
                lp = jpath.lower()
                if isinstance(value, str) and HEX64_RE.match(value.lower()) and "elf" in lp and "sha" in lp and "oelf" not in lp:
                    cands.append((value.lower(), jpath))
            if cands:
                # prefer corrected sha if the final evidence declares both old and new
                chosen = next((c for c in cands if c[0] == final_elf), cands[0])
                declared_elf = {"sha256": chosen[0], "path": chosen[1], "file": declared["file"]}
    if declared_elf is None and elf_shas_in_scope:
        distinct = sorted({v for v in elf_shas_in_scope.values()})
        chosen = next((s for s in distinct if s == final_elf), distinct[0] if len(distinct) == 1 else None)
        if chosen:
            loc = next((k for k, v in elf_shas_in_scope.items() if v == chosen), (None, None))
            declared_elf = {"sha256": chosen, "path": loc[1], "file": loc[0]}

    return {
        "pkg_candidates_total": len(pkg_candidates),
        "pkg_candidates": pkg_candidates[:40],
        "pkg_contradictions": pkg_contradictions[:10],
        "declared_final_pkg": declared,
        "declared_final_elf": declared_elf,
        "final_named_candidates": final_named[:10],
        "label_issues": label_issues,
        "elf_mentions": elf_mentions[:20],
        "shader_mentions": shader_mentions[:20],
        "extra_counts": extra_counts[:20],
        "uniform_mentions": uniform_mentions[:20],
        "uniform720": uniform,
        "stale_markers": stale_markers[:20],
        "text_facts": text_facts,
    }


def fetch_github(slug: str, timeout: int, fixture_path: str | None = None) -> dict:
    out = {
        "checked": False,
        "slug": slug,
        "releases": [],
        "tags": [],
        "v21_release": None,
        "v21_tag": False,
        "pkg_assets": [],
        "split_assets": [],
        "errors": [],
    }
    if fixture_path:
        data, err = load_json(Path(fixture_path))
        if err:
            out["errors"].append(f"fixture {fixture_path}: {err}")
            return out
        out["checked"] = True
        if isinstance(data, dict):
            rels = data.get("releases", [])
            tags = data.get("tags", [])
        else:
            rels = data
            tags = []
        out["releases"] = rels if isinstance(rels, list) else []
        out["tags"] = tags if isinstance(tags, list) else []
    else:
        headers = {"User-Agent": "agent-53-p95-closure-audit", "Accept": "application/vnd.github+json"}
        for key, url in (
            ("releases", f"https://api.github.com/repos/{slug}/releases?per_page=100"),
            ("tags", f"https://api.github.com/repos/{slug}/tags?per_page=100"),
        ):
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                out["checked"] = True
                out[key] = data if isinstance(data, list) else []
            except urllib.error.HTTPError as exc:
                out["errors"].append(f"{key}: HTTP {exc.code}")
            except Exception as exc:  # noqa: BLE001
                out["errors"].append(f"{key}: {type(exc).__name__}: {exc}")

    for r in out["releases"]:
        if not isinstance(r, dict):
            continue
        tag = str(r.get("tag_name") or r.get("name") or "")
        if re.search(r"v2\.1\b", tag, re.I):
            assets = []
            for a in r.get("assets", []) or []:
                if not isinstance(a, dict):
                    continue
                name = str(a.get("name") or "")
                item = {
                    "name": name,
                    "size": a.get("size"),
                    "digest": a.get("digest"),
                    "browser_download_url": a.get("browser_download_url"),
                }
                if name.endswith(".pkg"):
                    out["pkg_assets"].append(item)
                elif ".pkg.part-" in name or name.endswith(".part-aa") or ".part-" in name:
                    out["split_assets"].append(item)
                assets.append(item)
            out["v21_release"] = {
                "tag": tag,
                "name": r.get("name"),
                "html_url": r.get("html_url"),
                "prerelease": bool(r.get("prerelease")),
                "draft": bool(r.get("draft")),
                "body": str(r.get("body") or ""),
                "assets": assets,
            }
            break
    for t in out["tags"]:
        if isinstance(t, dict):
            name = str(t.get("name") or "")
        else:
            name = str(t)
        if re.search(r"ps4-fake-pkg-v2\.1\b|^v2\.1\b", name, re.I):
            out["v21_tag"] = True
    return out


def trim_github(github: dict) -> dict:
    """Keep only the release/tag facts needed as evidence (API bodies are huge)."""
    if not isinstance(github, dict):
        return github
    out = {
        "checked": github.get("checked"),
        "slug": github.get("slug"),
        "errors": github.get("errors", []),
        "v21_tag": github.get("v21_tag"),
        "v21_release": None,
        "pkg_assets": github.get("pkg_assets", []),
        "split_assets": github.get("split_assets", []),
        "releases_summary": [],
        "tags": [],
    }
    rel = github.get("v21_release")
    if isinstance(rel, dict):
        body = str(rel.get("body") or "")
        out["v21_release"] = {
            "tag": rel.get("tag"),
            "name": rel.get("name"),
            "html_url": rel.get("html_url"),
            "prerelease": rel.get("prerelease"),
            "draft": rel.get("draft"),
            "body_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest() if body else None,
            "body_excerpt": body[:240],
            "assets": [
                {k: a.get(k) for k in ("name", "size", "digest")}
                for a in (rel.get("assets") or [])
                if isinstance(a, dict)
            ],
        }
    for r in github.get("releases", []) or []:
        if not isinstance(r, dict):
            continue
        out["releases_summary"].append({
            "tag_name": r.get("tag_name"),
            "name": r.get("name"),
            "published_at": r.get("published_at"),
            "html_url": r.get("html_url"),
            "asset_count": len(r.get("assets") or []),
            "pkg_like_assets": [
                {
                    "name": a.get("name"),
                    "size": a.get("size"),
                    "digest": a.get("digest"),
                }
                for a in (r.get("assets") or [])
                if isinstance(a, dict)
                and (str(a.get("name", "")).endswith(".pkg") or ".pkg.part-" in str(a.get("name", "")))
            ],
        })
    for t in github.get("tags", []) or []:
        out["tags"].append(t.get("name") if isinstance(t, dict) else str(t))
    return out


def analyze_local_pkg(path: Path, config) -> dict:
    out = {"path": str(path), "exists": path.is_file(), "ok": False}
    if not path.is_file():
        out["error"] = "file not found"
        return out
    try:
        sha, n = sha256_file(path)
        with path.open("rb") as f:
            magic = f.read(4).hex()
        stale_reason = stale_pkg_reason(sha, config["known_old_pkgs"], config.get("stale_pkg_prefixes", STALE_PKG_PREFIXES))
        out.update({
            "bytes": n,
            "sha256": sha,
            "magic": magic,
            "magic_ok": magic == "7f434e54",
            "interim": sha == config["interim_sha"],
            "known_old": bool(stale_reason),
            "stale_reason": stale_reason,
            "canonical_candidate": sha == config.get("canonical_pkg_sha", CANONICAL_PKG_SHA),
            "canonical_candidate_bytes_ok": n == config.get("canonical_pkg_bytes", CANONICAL_PKG_BYTES),
        })
    except OSError as exc:
        out["error"] = str(exc)
    return out


def run_audit(root: Path, pkg: str | None = None, live_github: bool = False,
              github_fixture: str | None = None, slug: str = DEFAULT_REPO_SLUG,
              timeout: int = 30, config: dict | None = None) -> dict:
    config = config or {}
    cfg = {
        "interim_sha": config.get("interim_sha", INTERIM_SHA),
        "interim_bytes": config.get("interim_bytes", INTERIM_BYTES),
        "final_elf_sha": config.get("final_elf_sha", FINAL_ELF_SHA),
        "final_elf_bytes": config.get("final_elf_bytes", FINAL_ELF_BYTES),
        "shader_manifest_sha": config.get("shader_manifest_sha", SHADER_MANIFEST_SHA),
        "old_interim_elf_sha": config.get("old_interim_elf_sha", OLD_INTERIM_ELF_SHA),
        "old_p21_elf_sha": config.get("old_p21_elf_sha", OLD_P21_ELF_SHA),
        "bad_elf_shas": config.get("bad_elf_shas", BAD_ELF_SHAS),
        "superseded_elfs": config.get("superseded_elfs", SUPERSEDED_ELFS),
        "known_old_pkgs": config.get("known_old_pkgs", KNOWN_OLD_PKGS),
        "stale_pkg_prefixes": config.get("stale_pkg_prefixes", STALE_PKG_PREFIXES),
        "canonical_pkg_sha": config.get("canonical_pkg_sha", CANONICAL_PKG_SHA),
        "canonical_pkg_bytes": config.get("canonical_pkg_bytes", CANONICAL_PKG_BYTES),
        "boot_files": config.get("boot_files", BOOT_FILES),
        "uniform720": config.get("uniform720", UNIFORM720_SEMANTIC),
        "volatile_raw_pin": config.get("volatile_raw_pin", VOLATILE_RAW_PIN),
    }
    root = Path(root).resolve()
    head, dirty = _git_head(root)

    checks = []
    blockers = []
    warnings = []

    def add(cid, status, detail, reason=None):
        checks.append({"id": cid, "status": status, "detail": detail})
        if status == "FAIL":
            blockers.append(reason or f"{cid}: {detail}")
        elif status == "PENDING":
            blockers.append(reason or f"{cid}: {detail}")
        elif status == "WARN":
            warnings.append(f"{cid}: {detail}")

    # --- boot files in tree
    boot = check_boot_files(root, cfg)
    for rel, item in boot.items():
        if item.get("ok"):
            add(f"boot_file:{rel}", "PASS", f"{item['bytes']} B sha256 {item['sha256']}")
        else:
            add(
                f"boot_file:{rel}",
                "FAIL" if item.get("present") else "PENDING",
                f"present={item.get('present')} bytes={item.get('bytes')} sha256={str(item.get('sha256'))[:16]} expected={item['expected_sha256'][:16]}",
                reason=f"boot-required file missing/wrong in candidate tree: {rel}",
            )

    # --- collect texts/json
    text_files = _collect_text_files(root)
    texts = {}
    json_files = {}
    for p in text_files:
        try:
            rel = p.relative_to(root).as_posix()
            texts[rel] = p.read_text(encoding="utf-8", errors="replace")
            if p.suffix.lower() == ".json":
                data, err = load_json(p)
                if data is not None:
                    json_files[rel] = data
        except OSError:
            continue

    # --- interim root cause documentation
    rc = check_interim_root_cause(texts)
    if rc["ok"]:
        add("interim_root_cause_documented", "PASS", f"hits={rc['hits']}")
    else:
        missing = [k for k, v in rc["hits"].items() if not v and k != "mentions_stale_manifest" and k != "mentions_interim_elf"]
        add(
            "interim_root_cause_documented",
            "PENDING",
            f"missing hits={missing}; hits={rc['hits']}",
            reason="p93 docs/evidence do not fully record the interim 6c411665 crash root cause (3 boot files)",
        )
    if rc["hits"]["mentions_stale_manifest"] or rc["hits"]["mentions_interim_elf"]:
        add("interim_secondary_causes_documented", "PASS", f"stale_manifest={rc['hits']['mentions_stale_manifest']} old_elf={rc['hits']['mentions_interim_elf']}")
    else:
        add("interim_secondary_causes_documented", "PENDING", "stale movie manifest / old ELF d6942f9a not both recorded in p93 texts")
    # agent-15/45/59: the interim ELF d6942f9a ALSO embeds the mangled
    # 'C:/Program Files/Git/app0/assets/shaders' path (0x4D898B), so the user
    # crash has two root causes: missing boot files AND broken GNM shader dir.
    if rc["hits"]["mentions_interim_shader_path_cause"]:
        add("interim_shader_path_cause_documented", "PASS", "interim mangled shader-dir cause documented")
    else:
        add(
            "interim_shader_path_cause_documented",
            "PENDING",
            "interim ELF d6942f9a mangled shader path (C:/Program Files/Git/app0/assets/shaders @0x4D898B) not recorded in p93 texts (second root cause of user crash per agent-15/45/59)",
        )

    # --- final evidence analysis
    fe = analyze_final_evidence(root, texts, json_files, cfg)
    declared = fe.get("declared_final_pkg")
    tf = fe["text_facts"]

    interim_only = bool(fe["stale_markers"]) and not declared
    # evidence contradictions -> inconsistent
    inconsistent = False
    for c in fe.get("pkg_contradictions", []):
        msg = (
            f"positive-context package sha classified {c['classification']} in "
            f"{c['file']} ({c['path']}): {c['sha256']}"
        )
        if c.get("final_named_file") or declared is not None:
            add("no_interim_or_stale_pkg_passed_as_final", "FAIL", msg, reason=msg)
            inconsistent = True
        else:
            add(
                "stale_pre_fix_pkg_evidence_remains",
                "WARN",
                msg + " (pre-fix evidence; must be superseded by final v2.1 verification)",
                None,
            )
    for li in fe.get("label_issues", []):
        add("final_label_not_test_incomplete", "FAIL", li, reason=li)
        inconsistent = True
    if fe.get("label_issues") == [] and declared is not None:
        add("final_label_not_test_incomplete", "PASS", f"{declared['file']} has no TEST-INCOMPLETE marker")
    elif declared is None:
        add("final_label_not_test_incomplete", "PENDING", "no declared final pkg yet")

    if declared is not None:
        sha = declared["sha256"]
        if sha == cfg["interim_sha"]:
            add("declared_final_not_interim", "FAIL", f"declared final pkg uses interim sha {sha}", reason="declared final pkg uses interim TEST sha 6c411665")
            inconsistent = True
        elif stale_pkg_reason(sha, cfg["known_old_pkgs"], cfg.get("stale_pkg_prefixes", STALE_PKG_PREFIXES)):
            why = stale_pkg_reason(sha, cfg["known_old_pkgs"], cfg.get("stale_pkg_prefixes", STALE_PKG_PREFIXES))
            msg = f"declared final pkg uses known stale/superseded candidate {sha}: {why}"
            add("declared_final_not_stale", "FAIL", msg, reason=msg)
            inconsistent = True
        else:
            add("declared_final_not_stale", "PASS", f"declared final pkg {sha[:16]}... in {declared['file']} ({declared['path']})")
            if sha == cfg["canonical_pkg_sha"]:
                add("declared_pkg_is_canonical_candidate", "PASS", f"declared final pkg is canonical a44 build c1d9a22a (2,784,952,320 B, ELF a1b86d9f)")
            elif sha == CANONICAL_PKG_SHA:
                add("declared_pkg_is_canonical_candidate", "PASS", "declared final pkg is canonical a44 build c1d9a22a")

        # final verifier pass context (all pkg/verification evidence that is anchored to candidate should pass)
        # check for explicit ok/verdict false on final-named verification files
        bad_final = []
        for rel, data in json_files.items():
            if not re.search(r"(final|delivery|v21)", rel.lower()):
                continue
            if not isinstance(data, dict):
                continue
            if data.get("ok") is False or str(data.get("verdict", "")).upper() in ("FAIL", "FAILED", "BLOCKED"):
                bad_final.append((rel, data.get("ok"), data.get("verdict")))
        if bad_final:
            msg = f"final-named evidence reports failure: {bad_final[:5]}"
            add("final_evidence_passing", "FAIL", msg, reason=msg)
            inconsistent = True
        else:
            add("final_evidence_passing", "PASS", "no final-named evidence JSON reports ok=false/FAIL/BLOCKED")

        # ELF / shaders facts
        if bad_final or declared is None:
            pass
        # detect final ELF bytes evidence if available (8,561,560 = canonical
        # a1b86d9f p95+p87; older 8,424,520/8,539,832 are superseded)
        elf_bytes_ok = bool(re.search(r"8561560|8,561,560", "\n".join(texts.values())))
        if elf_bytes_ok:
            add("final_elf_bytes_evidenced", "PASS", "canonical final ELF size (8,561,560 B for a1b86d9f) mentioned")
        else:
            add("final_elf_bytes_evidenced", "PENDING", "canonical final ELF bytes (8,561,560 for a1b86d9f from 5ad3c14a) not mentioned in p93/final evidence")
        if tf["shader_manifest_mentioned"] or fe["shader_mentions"]:
            add("shader_manifest_8cfd506e_evidenced", "PASS", f"manifest sha mentioned; json paths={len(fe['shader_mentions'])}")
        else:
            add("shader_manifest_8cfd506e_evidenced", "PENDING", "7-shader manifest sha 8cfd506e not evidenced")
        if tf["has_321"] or any(c["value"] == 321 for c in fe["extra_counts"]):
            add("extras_321_evidenced", "PASS", f"321 extras evidenced (json counts={fe['extra_counts'][:4]})")
        else:
            add("extras_321_evidenced", "PENDING", "321-extra staging count not evidenced")
        if tf["mentions_stale_manifest"]:
            add("stale_manifest_1df0c144_absent_from_final", "WARN", "stale manifest 1df0c144 mentioned in p93 texts (ensure labelled superseded)", None)
        # boot files referenced in staging evidence
        missing_boot_refs = [Path(rel).name for rel in cfg["boot_files"] if Path(rel).name not in "\n".join(texts.values())]
        if not missing_boot_refs:
            add("boot_files_referenced_in_final_evidence", "PASS", "all 3 boot file names referenced")
        else:
            add("boot_files_referenced_in_final_evidence", "PENDING", f"missing refs={missing_boot_refs}")
    else:
        add("declared_final_pkg_present", "PENDING", "no final single-file v2.1 PKG evidence record found in tree")
        if interim_only:
            add("interim_evidence_only", "WARN", "scanned evidence only references interim sha 6c411665", None)

    # --- final ELF shader-path P0 check (be81fbd2 embeds C:/Program Files/Git/... shader dir)
    declared_elf = fe.get("declared_final_elf")
    superseded = cfg.get("superseded_elfs", SUPERSEDED_ELFS)
    bad_shas = set(cfg.get("bad_elf_shas", BAD_ELF_SHAS))
    superseded_64 = {k: v for k, v in superseded.items() if len(k) == 64}
    superseded_prefix = {k: v for k, v in superseded.items() if len(k) < 64}

    def _superseded_reason(sha: str):
        low = sha.lower()
        if low in superseded_64:
            return superseded_64[low]
        for pref, why in superseded_prefix.items():
            if low.startswith(pref):
                return why
        return None

    if declared_elf is not None:
        esha = declared_elf["sha256"]
        why = _superseded_reason(esha)
        if why:
            msg = f"declared final ELF {esha[:16]}... is superseded/unshippable: {why}"
            add("final_elf_not_superseded", "FAIL", msg, reason=msg)
            inconsistent = True
        elif esha == cfg["final_elf_sha"]:
            add("final_elf_not_superseded", "PASS", f"declared final ELF is owner-canonical {esha} ({declared_elf['file']} {declared_elf['path']})")
            add(
                "final_elf_canonical_tree_provenance",
                "PASS",
                f"canonical p95+p87 ELF a1b86d9f (8,561,560 B) from {CANONICAL_TREE_COMMIT[:12]} (0 host tokens, 1 NUL /app0/assets/shaders; a44/a29/a14/a45 reproductions)",
            )
        elif any(esha.startswith(p) for p in KNOWN_CLEAN_ELF_PREFIXES):
            add("final_elf_not_superseded", "PASS", f"declared final ELF is known-clean candidate {esha[:16]}... ({declared_elf['file']} {declared_elf['path']})")
            add("final_elf_canonical_tree_provenance", "PASS", f"declared final ELF {esha[:16]}... is from canonical/p95-tip rebuild (verify ELF bytes clean via crash gate)")
        else:
            add(
                "final_elf_not_superseded",
                "PASS",
                f"declared final ELF {esha[:16]}... is a new/unsuperseded sha ({declared_elf['file']} {declared_elf['path']}); verify embedded shader dir has no C:/ path via crash/ELF gate",
            )
    elif declared is not None:
        if tf.get("old_bad_elf_mentioned"):
            add(
                "final_elf_not_superseded",
                "PENDING",
                "final evidence mentions only previously pinned ELF be81fbd2, which agent-45/agent-59 flagged P0 unshippable (embeds C:/Program Files/Git/app0/assets/shaders); canonical ELF a1b86d9f (8,561,560 B, 5ad3c14a) not yet evidenced in final package",
            )
        else:
            add("final_elf_not_superseded", "PENDING", "no final ELF sha in declared final evidence")
    else:
        add(
            "final_elf_not_superseded",
            "PENDING",
            "no declared final pkg yet; note be81fbd2 is P0-unshippable (C:/Program Files/Git shader path), f5f288ed is stale ef7 tree and 950c7ed0 lacks p87 -> final must use owner-canonical ELF a1b86d9f (8,561,560 B, 5ad3c14a)",
        )

    if tf.get("shader_dir_p0_documented"):
        add("shader_dir_p0_documented", "PASS", "p93 docs/evidence mention shader-dir P0 / canonical ELF a1b86d9f")
    else:
        add("shader_dir_p0_documented", "WARN", "p93 docs/evidence do not mention the be81fbd2 C:/Program Files/Git shader-dir P0 / corrected ELF", None)

    # uniform720 semantic check (only meaningful once final evidence exists)
    if declared is not None:
        if fe["uniform720"]["semantic_ok"]:
            add("uniform720_semantic_identity", "PASS", f"fields={ {k: len(v) for k, v in fe['uniform720']['fields'].items()} } raw_pin_mentioned={tf['mentions_volatile_pin']}")
        else:
            add("uniform720_semantic_identity", "PENDING", f"uniform720 semantic identity incomplete: {fe['uniform720']['fields']}")
    else:
        add("uniform720_semantic_identity", "PENDING", "no final pkg evidence yet (uniform720 manifest semantic identity unverified)")

    # volatile raw pin hazards in tree tools
    pin_hits = scan_tree_tools_for_volatile_pin(root)
    hard = [h for h in pin_hits if h.get("hard_raw_equality")]
    if hard:
        add(
            "volatile_manifest_pin_not_hard_required",
            "WARN",
            f"{len(hard)} tool(s) hard-require run-volatile raw pin 4525faa9: {[h['file'] for h in hard[:5]]}; fresh manifests differ only in generated_utc/wall_seconds - verifiers should pin semantic identity",
            None,
        )
    elif pin_hits:
        add("volatile_manifest_pin_not_hard_required", "PASS", f"raw pin mentioned in {len(pin_hits)} tool(s), no hard equality found")
    else:
        add("volatile_manifest_pin_not_hard_required", "PASS", "raw pin 4525faa9 not hard-required in tree tools")

    # p93 report
    p93_report = root / "reports/tasks/p93.md"
    if p93_report.is_file():
        txt = p93_report.read_text(encoding="utf-8", errors="replace")
        missing_sec = [s for s in REQUIRED_REPORT_SECTIONS if s not in txt]
        if missing_sec:
            add("reports_tasks_p93_md", "PENDING", f"report present ({len(txt)} chars) but missing sections {missing_sec}")
        else:
            add("reports_tasks_p93_md", "PASS", f"report present ({len(txt)} chars) with required sections")
    else:
        add("reports_tasks_p93_md", "PENDING", "reports/tasks/p93.md missing on candidate tree")

    # p93 final verification JSON must be more than old 18:35 split artifact
    old_split_json = root / "reports/evidence/p93/verify_p30_release_v21_artifact.json"
    if old_split_json.is_file():
        d, _ = load_json(old_split_json)
        if isinstance(d, dict):
            summary = d.get("summary") if isinstance(d.get("summary"), dict) else {}
            pkg_name = str(summary.get("pkg_name", ""))
            full_pkg = summary.get("full_pkg") or summary.get("full_package")
            if pkg_name and not full_pkg and declared is None:
                add(
                    "committed_p93_artifact_evidence_is_final_single_file",
                    "PENDING",
                    "reports/evidence/p93/verify_p30_release_v21_artifact.json is the old split-output verification (no full single-file PKG declaration); final artifact evidence not published",
                )

    # --- local pkg
    local = None
    if pkg:
        local = analyze_local_pkg(Path(pkg), cfg)
        if not local.get("exists"):
            add("local_pkg_exists", "FAIL", f"{pkg} not found", reason=f"local --pkg not found: {pkg}")
            local["ok"] = False
        else:
            if not local.get("magic_ok"):
                msg = f"local pkg magic {local.get('magic')} != 7f434e54"
                add("local_pkg_magic", "FAIL", msg, reason=msg)
                inconsistent = True
            else:
                add("local_pkg_magic", "PASS", f"magic={local['magic']}")
            if local.get("interim"):
                msg = f"local pkg is the interim TEST package {cfg['interim_sha']}"
                add("local_pkg_not_interim", "FAIL", msg, reason=msg)
                inconsistent = True
            elif local.get("known_old"):
                msg = f"local pkg is known stale/superseded candidate: {local.get('stale_reason')}"
                add("local_pkg_not_interim", "FAIL", msg, reason=msg)
                inconsistent = True
            else:
                add("local_pkg_not_interim", "PASS", f"sha256={local['sha256']} bytes={local['bytes']}")
                if local.get("canonical_candidate"):
                    add("local_pkg_is_canonical_candidate", "PASS", f"canonical a44 build c1d9a22a bytes={local['bytes']}")
            if declared is not None:
                if local["sha256"] == declared["sha256"]:
                    add("local_pkg_matches_declared", "PASS", f"sha256 matches {declared['file']}")
                    local["ok"] = True
                else:
                    msg = f"local pkg sha {local['sha256']} != declared final evidence sha {declared['sha256']}"
                    add("local_pkg_matches_declared", "FAIL", msg, reason=msg)
                    inconsistent = True
            else:
                add("local_pkg_matches_declared", "PENDING", "no declared final evidence sha to compare local pkg against")

    # --- github live check
    github = None
    if live_github or github_fixture:
        github = fetch_github(slug, timeout, github_fixture)
        if not github["checked"]:
            add("github_v21_release", "PENDING", f"github API unavailable: {github['errors']}")
        else:
            rel = github.get("v21_release")
            if rel:
                add("github_v21_tag_release", "PASS", f"release tag={rel['tag']} url={rel.get('html_url')}")
                pkg_assets = github.get("pkg_assets", [])
                if not pkg_assets:
                    if github.get("split_assets"):
                        add(
                            "github_v21_single_file_pkg_asset",
                            "FAIL",
                            f"v2.1 release has only split parts ({len(github['split_assets'])}), no single-file .pkg",
                            reason="v2.1 release has only split parts; final requires single-file .pkg asset",
                        )
                        inconsistent = True
                    else:
                        # GitHub caps release assets at 2 GiB; a 2.78 GB single-file
                        # PKG may be published externally (release body declares its
                        # sha256 + download URL) while metadata/verifier assets ride
                        # on the release. Accept that only if the declared final sha
                        # is named in the release body and metadata assets exist.
                        rel_body = str((rel or {}).get("body") or "").lower()
                        rel_assets = rel.get("assets") or []
                        rel_has_link = "http://" in rel_body or "https://" in rel_body
                        if declared is not None and declared["sha256"] in rel_body and rel_assets and rel_has_link:
                            add(
                                "github_v21_single_file_pkg_asset",
                                "PASS",
                                f"single-file PKG hosted externally (declared sha {declared['sha256'][:16]}... in release body with download link); "
                                f"release carries {len(rel_assets)} metadata/verifier assets and no split .pkg parts"
                                + (" [release marked prerelease]" if (rel or {}).get("prerelease") else ""),
                            )
                        else:
                            add("github_v21_single_file_pkg_asset", "PENDING", "v2.1 release has no .pkg assets and body does not declare the final sha with metadata assets")
                else:
                    matched = False
                    best = None
                    for a in pkg_assets:
                        digest = str(a.get("digest") or "")
                        dsha = digest.split("sha256:", 1)[1].lower() if digest.lower().startswith("sha256:") else ""
                        if declared is not None and dsha and dsha == declared["sha256"]:
                            matched = True
                            best = a
                            break
                        if best is None:
                            best = a
                    if matched:
                        add("github_v21_single_file_pkg_asset", "PASS", f"asset={best.get('name')} size={best.get('size')} digest matches declared final sha")
                    elif declared is not None and best is not None and best.get("digest"):
                        msg = f"v2.1 pkg asset digest {best.get('digest')} != declared final sha {declared['sha256']}"
                        add("github_v21_single_file_pkg_asset", "FAIL", msg, reason=msg)
                        inconsistent = True
                    else:
                        add(
                            "github_v21_single_file_pkg_asset",
                            "PENDING",
                            f"single-file asset(s) present ({[a.get('name') for a in pkg_assets]}) but digest/declared sha comparison incomplete",
                        )
            else:
                if github.get("v21_tag"):
                    add("github_v21_tag_release", "PENDING", "v2.1 tag exists but no v2.1 release object found")
                else:
                    add(
                        "github_v21_tag_release",
                        "PENDING",
                        f"no ps4-fake-pkg-v2.1 release or tag on GitHub (tags={len(github.get('tags', []))}, releases={len(github.get('releases', []))})",
                        reason="no ps4-fake-pkg-v2.1 release/tag published on GitHub yet",
                    )
    else:
        add("github_v21_release", "PENDING", "not checked (pass --live-github or --github-releases-json)")

    # --- overall verdict
    if inconsistent:
        verdict = "CRASH_FIX_EVIDENCE_INCONSISTENT"
        exit_code = 1
    elif blockers:
        verdict = "CRASH_FIX_CLOSURE_PENDING"
        exit_code = 2
    else:
        verdict = "CRASH_FIX_CLOSURE_VERIFIED"
        exit_code = 0

    return {
        "schema": SCHEMA,
        "generated_utc": _utcnow(),
        "tool": "tools/ps4/release_gate/audit_p93_crash_closure_agent53.py",
        "root": str(root),
        "head": head,
        "dirty": dirty,
        "constants": {
            "interim_sha": cfg["interim_sha"],
            "interim_bytes": cfg["interim_bytes"],
            "final_elf_sha": cfg["final_elf_sha"],
            "final_elf_bytes": cfg["final_elf_bytes"],
            "bad_elf_shas": sorted(bad_shas),
            "superseded_elfs": superseded,
            "shader_manifest_sha": cfg["shader_manifest_sha"],
            "volatile_raw_pin": cfg["volatile_raw_pin"],
            "uniform720_semantic": cfg["uniform720"],
        },
        "boot_files": boot,
        "interim_root_cause": rc,
        "final_evidence": {
            "text_files_scanned": len(texts),
            "json_files_scanned": len(json_files),
            "text_facts": tf,
            "declared_final_pkg": declared,
            "declared_final_elf": declared_elf,
            "pkg_candidates_total": fe["pkg_candidates_total"],
            "final_named_candidates": fe["final_named_candidates"],
            "elf_mentions": fe["elf_mentions"],
            "shader_mentions": fe["shader_mentions"],
            "extra_counts": fe["extra_counts"],
            "uniform720": fe["uniform720"],
            "label_issues": fe["label_issues"],
            "stale_markers": fe["stale_markers"],
        },
        "volatile_pin_tool_hits": pin_hits,
        "local_pkg": local,
        "github": trim_github(github) if github else github,
        "checks": checks,
        "blockers": blockers,
        "warnings": warnings,
        "verdict": verdict,
        "exit_code": exit_code,
    }


def _write_fixture_tree(root: Path, boot_map: dict, *, boot_ok=True, final_evidence=None, report_text=None):
    """Create a synthetic candidate tree for selftest/unit fixtures."""
    (root / "reports/evidence/p93").mkdir(parents=True, exist_ok=True)
    (root / "reports/tasks").mkdir(parents=True, exist_ok=True)
    (root / "analysis/release_gate/final").mkdir(parents=True, exist_ok=True)
    for rel, exp in boot_map.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if boot_ok:
            p.write_bytes(exp["_content"])
        else:
            p.write_bytes(b"wrong-content")
    if final_evidence is not None:
        (root / "reports/evidence/p93/final_delivery.json").write_text(
            json.dumps(final_evidence, indent=1), encoding="utf-8"
        )
    if report_text is not None:
        (root / "reports/tasks/p93.md").write_text(report_text, encoding="utf-8")


def _selftest() -> int:
    import shutil

    passed = 0
    total = 0

    def check(name, cond, detail=""):
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
            print(f"[PASS] {name}: {detail}")
        else:
            print(f"[FAIL] {name}: {detail}")

    tmp = Path(tempfile.mkdtemp(prefix="a53_p93_closure_selftest_"))
    try:
        # synthetic config with hashable boot pins
        boot = {}
        for rel in BOOT_FILES:
            content = ("synthetic boot payload " + rel).encode()
            boot[rel] = {
                "sha256": hashlib.sha256(content).hexdigest(),
                "bytes": len(content),
                "_content": content,
            }
        cfg = {
            "boot_files": {k: {"sha256": v["sha256"], "bytes": v["bytes"]} for k, v in boot.items()},
            "interim_sha": INTERIM_SHA,
            "final_elf_sha": FINAL_ELF_SHA,
            "shader_manifest_sha": SHADER_MANIFEST_SHA,
            "old_interim_elf_sha": OLD_INTERIM_ELF_SHA,
            "old_p21_elf_sha": OLD_P21_ELF_SHA,
            "bad_elf_shas": BAD_ELF_SHAS,
            "superseded_elfs": SUPERSEDED_ELFS,
            "known_old_pkgs": KNOWN_OLD_PKGS,
            "volatile_raw_pin": VOLATILE_RAW_PIN,
            "uniform720": UNIFORM720_SEMANTIC,
        }
        final_sha = "a" * 64
        report = "# p93\n## Summary\ninterim 6c411665 3 boot files blueprint_probe.json title.json video_inventory.json AssetMissing Boot.umap\n## Findings\nstale 1df0c144 prepared_movies_manifest old d6942f9a\n## Changes\n## Verification\n## Handoff\n"
        good_evidence = {
            "ok": True,
            "verdict": "PASS",
            "package": {"sha256": final_sha, "bytes": 2785000000, "name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"},
            "elf": {"sha256": FINAL_ELF_SHA, "bytes": FINAL_ELF_BYTES},
            "shaders": {"manifest_sha256": SHADER_MANIFEST_SHA},
            "staging": {"extra_files": 321},
            "uniform720": {
                "policy": "uniform720", "entries": 85, "resolution": "1280x720",
                "output_bytes": 118386369, "bytes": 292017,
                "pack_digest": "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
            },
            "text": f"final ELF {FINAL_ELF_SHA} 8424520 bytes 321 extras 8cfd506e 118386369 292017 1280x720 a670e088",
        }
        fixture_releases = [{
            "tag_name": "ps4-fake-pkg-v2.1",
            "name": "ps4-fake-pkg-v2.1",
            "html_url": "https://example.invalid/release",
            "assets": [{"name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg", "size": 2785000000, "digest": "sha256:" + final_sha}],
        }]
        fx = tmp / "releases.json"
        fx.write_text(json.dumps({"releases": fixture_releases, "tags": [{"name": "ps4-fake-pkg-v2.1"}]}), encoding="utf-8")
        good_report = report.replace("8cfd506e", SHADER_MANIFEST_SHA).replace("d6942f9a", OLD_INTERIM_ELF_SHA[:8])

        # 1. complete synthetic positive fixture
        r1 = tmp / "pos"
        _write_fixture_tree(r1, boot, boot_ok=True, final_evidence=good_evidence, report_text=good_report)
        a1 = run_audit(r1, live_github=True, github_fixture=str(fx), config=cfg)
        check("complete_fixture_verified", a1["verdict"] == "CRASH_FIX_CLOSURE_VERIFIED" and a1["exit_code"] == 0, f"{a1['verdict']} rc={a1['exit_code']} blockers={a1['blockers'][:2]}")

        # 2. interim sha passed off as final -> inconsistent
        bad = json.loads(json.dumps(good_evidence))
        bad["package"]["sha256"] = INTERIM_SHA
        r2 = tmp / "interim"
        _write_fixture_tree(r2, boot, boot_ok=True, final_evidence=bad, report_text=good_report)
        a2 = run_audit(r2, live_github=True, github_fixture=str(fx), config=cfg)
        check("interim_as_final_detected", a2["verdict"] == "CRASH_FIX_EVIDENCE_INCONSISTENT" and a2["exit_code"] == 1, f"{a2['verdict']} rc={a2['exit_code']}")

        # 3. old split candidate as final -> inconsistent
        bad3 = json.loads(json.dumps(good_evidence))
        bad3["package"]["sha256"] = OLD_AGENT51_SPLIT_PKG_SHA
        r3 = tmp / "old"
        _write_fixture_tree(r3, boot, boot_ok=True, final_evidence=bad3, report_text=good_report)
        a3 = run_audit(r3, live_github=True, github_fixture=str(fx), config=cfg)
        check("old_split_as_final_detected", a3["verdict"] == "CRASH_FIX_EVIDENCE_INCONSISTENT", f"{a3['verdict']} rc={a3['exit_code']}")

        # 4. missing/wrong boot file -> pending/fail (not verified)
        r4 = tmp / "boot"
        _write_fixture_tree(r4, boot, boot_ok=False, final_evidence=good_evidence, report_text=good_report)
        a4 = run_audit(r4, live_github=True, github_fixture=str(fx), config=cfg)
        check("wrong_boot_file_not_verified", a4["verdict"] != "CRASH_FIX_CLOSURE_VERIFIED" and any("boot-required" in b for b in a4["blockers"]), f"{a4['verdict']} blockers={len(a4['blockers'])}")

        # 5. no final evidence when live GitHub has no v2.1 release -> pending
        r5 = tmp / "pending"
        _write_fixture_tree(r5, boot, boot_ok=True, final_evidence=None, report_text=report)
        empty_fx = tmp / "releases_empty.json"
        empty_fx.write_text(json.dumps({"releases": [{"tag_name": "ps4-fake-pkg-v2.0", "assets": []}], "tags": [{"name": "ps4-fake-pkg-v2.0"}]}), encoding="utf-8")
        a5 = run_audit(r5, live_github=True, github_fixture=str(empty_fx), config=cfg)
        check("missing_final_evidence_pending", a5["verdict"] == "CRASH_FIX_CLOSURE_PENDING" and a5["exit_code"] == 2, f"{a5['verdict']} rc={a5['exit_code']} blockers={len(a5['blockers'])}")

        # 6. v2.1 release with split parts only -> inconsistent (single-file required)
        split_fx = tmp / "releases_split.json"
        split_fx.write_text(json.dumps({"releases": [{"tag_name": "ps4-fake-pkg-v2.1", "assets": [{"name": "X.pkg.part-aa", "size": 1, "digest": None}]}], "tags": []}), encoding="utf-8")
        r6 = tmp / "split"
        _write_fixture_tree(r6, boot, boot_ok=True, final_evidence=good_evidence, report_text=good_report)
        a6 = run_audit(r6, live_github=True, github_fixture=str(split_fx), config=cfg)
        check("split_only_v21_detected", a6["verdict"] == "CRASH_FIX_EVIDENCE_INCONSISTENT", f"{a6['verdict']} rc={a6['exit_code']}")

        # 7. local pkg interim detection
        lp = tmp / "fake_interim.pkg"
        # create a file then monkeypatch? cannot match interim sha; use magic mismatch + known-old impossible.
        # test magic check instead
        lp.write_bytes(b"NOTPKG")
        r7 = tmp / "localpkg"
        _write_fixture_tree(r7, boot, boot_ok=True, final_evidence=good_evidence, report_text=good_report)
        a7 = run_audit(r7, pkg=str(lp), live_github=True, github_fixture=str(fx), config=cfg)
        check("bad_local_pkg_magic_detected", a7["verdict"] == "CRASH_FIX_EVIDENCE_INCONSISTENT", f"{a7['verdict']} rc={a7['exit_code']}")

        # 8. hardcoded volatile pin warning
        r8 = tmp / "pin"
        _write_fixture_tree(r8, boot, boot_ok=True, final_evidence=good_evidence, report_text=good_report)
        (r8 / "tools/ps4").mkdir(parents=True, exist_ok=True)
        (r8 / "tools/ps4/bad_verifier.py").write_text(
            f'EXPECTED = "{VOLATILE_RAW_PIN}"\nif manifest_sha == "{VOLATILE_RAW_PIN}":\n    pass\n',
            encoding="utf-8",
        )
        a8 = run_audit(r8, live_github=True, github_fixture=str(fx), config=cfg)
        check("volatile_pin_hazard_flagged", any("run-volatile raw pin" in w for w in a8["warnings"]), f"warnings={a8['warnings']}")

        # 9. forged final-named evidence with ok=false -> inconsistent
        bad9 = tmp / "bad_final_ev"
        _write_fixture_tree(bad9, boot, boot_ok=True, final_evidence=good_evidence, report_text=good_report)
        (bad9 / "reports/evidence/p93/final_verify.json").write_text(json.dumps({"ok": False, "verdict": "FAIL"}), encoding="utf-8")
        a9 = run_audit(bad9, live_github=True, github_fixture=str(fx), config=cfg)
        check("failing_final_evidence_detected", a9["verdict"] == "CRASH_FIX_EVIDENCE_INCONSISTENT", f"{a9['verdict']} rc={a9['exit_code']}")

        # 10. TEST-INCOMPLETE label on declared final -> inconsistent
        bad10 = json.loads(json.dumps(good_evidence))
        bad10["package"]["label"] = "TEST-INCOMPLETE-NOT-RELEASE"
        r10 = tmp / "label"
        _write_fixture_tree(r10, boot, boot_ok=True, final_evidence=bad10, report_text=good_report)
        a10 = run_audit(r10, live_github=True, github_fixture=str(fx), config=cfg)
        check("test_incomplete_label_detected", a10["verdict"] == "CRASH_FIX_EVIDENCE_INCONSISTENT", f"{a10['verdict']} rc={a10['exit_code']}")

        print(f"SELFTEST {passed}/{total} checks passed")
        return 0 if passed == total else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="p95 helper (agent-53): independent crash-fix / final-p93 closure evidence auditor."
    )
    ap.add_argument("--root", default=".", help="candidate repository root (default: cwd)")
    ap.add_argument("--pkg", default=None, help="optional local final PKG file to hash/size/magic-check")
    ap.add_argument("--live-github", action="store_true", help="query GitHub releases/tags for ps4-fake-pkg-v2.1")
    ap.add_argument("--github-releases-json", default=None, help="offline fixture JSON ({releases:[...],tags:[...]}) instead of live GitHub")
    ap.add_argument("--repo-slug", default=DEFAULT_REPO_SLUG, help="GitHub owner/repo slug")
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--selftest", action="store_true", help="run synthetic negative-control selftest and exit")
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    try:
        root = Path(args.root).resolve()
        if not root.is_dir():
            print(f"ERROR: root not found: {root}", file=sys.stderr)
            return 5
        if args.github_releases_json and not Path(args.github_releases_json).is_file():
            print(f"ERROR: github fixture not found: {args.github_releases_json}", file=sys.stderr)
            return 5
        result = run_audit(
            root,
            pkg=args.pkg,
            live_github=args.live_github,
            github_fixture=args.github_releases_json,
            slug=args.repo_slug,
            timeout=args.timeout,
        )
        if args.json_out:
            outp = Path(args.json_out)
            outp.parent.mkdir(parents=True, exist_ok=True)
            outp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if not args.quiet:
            print(f"p93 crash-fix closure audit (agent-53) schema={SCHEMA}")
            print(f"root={result['root']} head={result['head']} dirty={result['dirty']}")
            for c in result["checks"]:
                print(f"  [{c['status']:7s}] {c['id']}: {c['detail'][:220]}")
            if result["warnings"]:
                print("WARNINGS:")
                for w in result["warnings"]:
                    print(f"  - {w}")
            if result["blockers"]:
                print("BLOCKERS:")
                for b in result["blockers"]:
                    print(f"  - {b}")
            print(f"SUMMARY {result['verdict']} exit={result['exit_code']} blockers={len(result['blockers'])} warnings={len(result['warnings'])}")
        else:
            print(f"{result['verdict']} exit={result['exit_code']} blockers={len(result['blockers'])} warnings={len(result['warnings'])}")
        return result["exit_code"]
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR harness failure: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
