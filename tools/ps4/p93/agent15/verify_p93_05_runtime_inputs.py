#!/usr/bin/env python3
"""P93-05 (fix05 helper agent-15): independent audit of /app0 runtime inputs and
p91 RuntimeEngine wiring in the p93 package tree / build, compared against the
original Windows game artifacts.

The audit is read-only and stdlib-only.  It reads git objects from the local
clone (no network, no checkout) and, when present, hashes/scans the original
game files under --original-root.  Output is a JSON report; the exit status is
nonzero only when a FAIL check is recorded.

Status legend:
  PASS - locally verified from git objects / original files on this RDP
  FAIL - expected invariant violated (regression / evidence drift)
  OPEN - verified gap or unverified item that must stay visible until closed
  INFO - recorded fact / cited evidence (not an assertion of runtime success)

Evidence from p93/a17 closure reports is recorded as cited_not_rerun: the
PKG/ELF were not extracted or executed on this RDP and no PS4 hardware run was
performed here.
"""

import argparse
import hashlib
import json
import mmap
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ---- pinned refs / expectations (point-in-time snapshot for this audit) -----
BUILD_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
P91_COMMIT = "6d4211a677f80b335d576c0be6a12a5e36df1bd3"
MANIFEST_COMMIT = "56097fe2f20ebd6891d40dbc40ccdccbbf342efc"
P93_TIP = "d8d0a25f634d0058f6997891dc3a73ffde1f6945"
P93_BRANCH = "origin/agent-51/p93"
A17_TIP = "32aae23a49b40068062c17c9c1564b7ab74d3217"
A17_REF = "origin/agent-17/help-p93"
A16_REF = "origin/agent-2/help-fix05"
P16_COMMIT = "b713d4efb9eb3b3c185477444c264138dae6fd9a"
MAIN_REF = "origin/main"

META_DIR = "reports/evidence/p93/release_metadata"
UNIFORM_MANIFEST_PATH = "reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json"

EXPECTED_META = {
    "SHA256SUMS.txt": (646, "ff70bcb4"),
    "build-info.txt": (2776, "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc"),
    "package-report.json": (272190, "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"),
    "release-manifest.json": (789, "732400311ee014b32faa07e1c0f5b8e9f8665f1b0a27bd663e92b7624fd87cdf"),
    "reproduce.sh": (96268, "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c"),
}
EXPECTED_PKG = ("c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755", 2784952320)
EXPECTED_ELF = ("a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7", 8561560)
EXPECTED_EBOOT = ("38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70", 6904240)
EXPECTED_MANIFEST_SHA = "370f53cf05af"
EXPECTED_MANIFEST_FULL = None  # filled dynamically from git blob; short prefix is asserted
STALE_DEFAULT_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
EXPECTED_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
EXPECTED_BUNDLE_MANIFEST_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"

ORIGINAL_FILES = {
    "exe": ("PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            151393064, "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"),
    "pak": ("PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
            592471391, "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"),
    "ucas": ("PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas",
             390163568, "03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b"),
    "utoc": ("PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
             849459, "6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0"),
    "global_ucas": ("PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.ucas",
                    3485872, "40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412"),
}

REQUIRED_STAGED = [
    "eboot.bin",
    "assets/manifest.json",
    "analysis/ui/runtime/ui_texture_index.json",
    "analysis/ui/runtime/p18_flow_bindings.json",
    "analysis/ui/widget_inventory.json",
    "analysis/ui/layouts/index.json",
    "analysis/ui/layouts/screens.json",
    "analysis/ui/layouts/README.md",
    "analysis/fonts/font_atlas_manifest.json",
    "data/ui/font_manifest.json",
    "data/ui/font_cmap_ranges.json",
    "analysis/gameplay/story_bundle.json",
    "analysis/gameplay/blueprint_probe.json",
    "analysis/gameplay/extracted/event_scripts/title.json",
    "data/audio/audio_cue_manifest.json",
    "data/config/boot_config.json",
    "analysis/video/video_inventory.json",
    "data/localization/localization.json",
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
]


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest(), os.path.getsize(path)


def scan_tokens(path, tokens):
    """Count non-overlapping occurrences of byte patterns via mmap."""
    counts = {}
    with open(path, "rb") as f:
        if os.path.getsize(path) == 0:
            return {k: 0 for k in tokens}
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            for name, pat in tokens.items():
                n = 0
                pos = 0
                while True:
                    idx = mm.find(pat, pos)
                    if idx < 0:
                        break
                    n += 1
                    pos = idx + len(pat)
                counts[name] = n
    return counts


class Git:
    def __init__(self, repo):
        self.repo = str(repo)
        self.cache = {}

    def run(self, *args, binary=False):
        p = subprocess.run(["git", "-C", self.repo] + list(args), capture_output=True)
        return p.returncode, (p.stdout if binary else p.stdout)

    def rev(self, ref):
        key = ("rev", ref)
        if key not in self.cache:
            rc, out = self.run("rev-parse", "--verify", ref + "^{commit}")
            self.cache[key] = out.decode("ascii", "replace").strip() if rc == 0 else None
        return self.cache[key]

    def show(self, ref, path):
        key = ("show", ref, path)
        if key not in self.cache:
            rc, out = self.run("show", ref + ":" + path)
            self.cache[key] = out if rc == 0 else None
        return self.cache[key]

    def text(self, ref, path):
        b = self.show(ref, path)
        return b.decode("utf-8", "replace") if b is not None else None

    def exists(self, ref, path):
        rc, _ = self.run("cat-file", "-e", ref + ":" + path)
        return rc == 0

    def is_ancestor(self, a, b):
        rc, _ = self.run("merge-base", "--is-ancestor", a, b)
        return rc == 0

    def ls_files(self, ref, prefix):
        rc, out = self.run("ls-tree", "-r", "--name-only", ref, prefix)
        if rc != 0:
            return []
        return [x for x in out.decode("utf-8", "replace").splitlines() if x]

    def blob_info(self, ref, path):
        rc, out = self.run("ls-tree", ref, "--", path)
        if rc != 0 or not out:
            return None
        line = out.decode("utf-8", "replace").splitlines()[0]
        parts = line.split()
        return {"mode": parts[0], "type": parts[1], "blob": parts[2]}


class Audit:
    def __init__(self):
        self.checks = []

    def add(self, cid, title, status, detail="", **data):
        entry = {"id": cid, "title": title, "status": status, "detail": detail}
        if data:
            entry["data"] = data
        self.checks.append(entry)
        mark = {"PASS": "PASS", "FAIL": "FAIL", "OPEN": "OPEN", "INFO": "INFO"}[status]
        line = "[%s] %s: %s" % (mark, cid, title)
        if detail:
            line += " -- " + str(detail)
        print(line[:400])

    def token_check(self, cid, title, text, required=(), forbidden=(), note=""):
        if text is None:
            self.add(cid, title, "FAIL", "source object missing")
            return False
        missing = [t for t in required if t not in text]
        bad = [t for t in forbidden if t in text]
        ok = not missing and not bad
        detail = "checked=%d missing=%d forbidden_present=%d" % (len(required), len(missing), len(bad))
        if miss := missing:
            detail += " missing_tokens=" + json.dumps(miss)[:300]
        if bad:
            detail += " forbidden_tokens=" + json.dumps(bad)[:300]
        if note:
            detail += " (" + note + ")"
        self.add(cid, title, "PASS" if ok else "FAIL", detail,
                 missing=missing, forbidden_present=bad)
        return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="repo")
    ap.add_argument("--original-root", default=r"C:\dgps4-cache\original")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    repo = Path(args.repo)
    if not (repo / ".git").exists() and not (repo / "HEAD").exists():
        print("not a git repository: %s" % repo, file=sys.stderr)
        return 2
    git = Git(repo)
    a = Audit()
    orig_root = Path(args.original_root)

    # ------------------------------------------------------------------ refs
    refs = {
        "build": BUILD_COMMIT,
        "p91": P91_COMMIT,
        "manifest_commit": MANIFEST_COMMIT,
        "p93_tip": P93_TIP,
        "p93_branch": P93_BRANCH,
        "a17_tip": A17_TIP,
        "a17_ref": A17_REF,
        "main": MAIN_REF,
        "helper_fix05_branch": A16_REF,
        "p16": P16_COMMIT,
    }
    resolved = {}
    missing_refs = []
    for k, ref in refs.items():
        sha = git.rev(ref if k in ("p93_branch", "main", "helper_fix05_branch") else ref)
        if sha is None and k == "p93_branch":
            sha = git.rev(P93_TIP)
        resolved[k] = sha
        if sha is None:
            missing_refs.append(ref)
    if missing_refs:
        a.add("refs.resolve", "all pinned refs resolve in local clone", "FAIL",
              "missing refs: %s" % missing_refs)
        verdict = "FAIL"
        emit(args, a, resolved, {}, [], verdict)
        return 1
    a.add("refs.resolve", "all pinned refs resolve in local clone", "PASS",
          "build=%s p91=%s manifest=%s p93=%s main=%s a17=%s" % (
              resolved["build"], resolved["p91"], resolved["manifest_commit"],
              resolved["p93_branch"], resolved["main"], resolved["a17_tip"]))

    # ------------------------------------------------------------ provenance
    p91_in_build = git.is_ancestor(P91_COMMIT, BUILD_COMMIT)
    a.add("provenance.p91_in_build", "p91 (6d4211a) is an ancestor of p93 build source 5ad3c14a",
          "PASS" if p91_in_build else "FAIL", "merge-base --is-ancestor rc=%s" % p91_in_build)

    branch_p93_missing_p91 = not git.is_ancestor(P91_COMMIT, resolved["p93_branch"])
    p93_entry = git.text(resolved["p93_branch"], "src/ps4_app/ps4_entry.cpp")
    p93_entry_has_engine = p93_entry is not None and "RuntimeEngine" in p93_entry
    if branch_p93_missing_p91 and not p93_entry_has_engine:
        a.add("provenance.p93_branch_carries_p91_p92",
              "origin/agent-51/p93 tip contains the p91/p92 RuntimeEngine entry",
              "OPEN",
              "p93 evidence branch tip %s is not a descendant of p91/p92; its ps4_entry.cpp is the "
              "legacy pre-p91 shell (%d bytes, no RuntimeEngine). Package source 5ad3c14a is only "
              "reachable on helper/build refs; merge p91+p92+p93 source into the delivery branch." % (
                  resolved["p93_branch"], len((p93_entry or "").encode("utf-8"))),
              p93_entry_bytes=len((p93_entry or "").encode("utf-8")),
              p91_ancestor_of_p93_tip=git.is_ancestor(P91_COMMIT, resolved["p93_branch"]))
    else:
        a.add("provenance.p93_branch_carries_p91_p92",
              "origin/agent-51/p93 tip contains the p91/p92 RuntimeEngine entry", "PASS",
              "p91 ancestor=%s entry_has_RuntimeEngine=%s" % (
                  git.is_ancestor(P91_COMMIT, resolved["p93_branch"]), p93_entry_has_engine))

    build_in_main = git.is_ancestor(BUILD_COMMIT, resolved["main"])
    a.add("provenance.build_in_main", "build source 5ad3c14a is reachable from origin/main",
          "INFO" if not build_in_main else "PASS",
          "is_ancestor=%s (package was built from a branch-local commit; integrate before release)" % build_in_main)

    manifest_commit_in_build = git.is_ancestor(MANIFEST_COMMIT, BUILD_COMMIT)
    manifest_commit_in_p93 = git.is_ancestor(MANIFEST_COMMIT, resolved["p93_branch"])
    a.add("provenance.uniform_manifest_commit",
          "uniform720 manifest evidence commit 56097fe2 is in build/p93 history",
          "INFO" if not (manifest_commit_in_build or manifest_commit_in_p93) else "PASS",
          "manifest bytes ship only as staging override (blob 56097fe2:%s); "
          "ancestor_of_build=%s ancestor_of_p93=%s" % (
              UNIFORM_MANIFEST_PATH, manifest_commit_in_build, manifest_commit_in_p93))

    p16_in_build = git.is_ancestor(P16_COMMIT, BUILD_COMMIT)
    a.add("provenance.p16_delta_in_build",
          "p16 search-collection/native-rules delta (b713d4ef) is included in 5ad3c14a",
          "OPEN" if not p16_in_build else "PASS",
          "is_ancestor(b713d4ef, 5ad3c14a)=%s; p16 fixes (search_collection U10 overflow, "
          "search_native_rules U11/U18/U19) are not in the package source" % p16_in_build)

    build_in_helper = git.is_ancestor(BUILD_COMMIT, resolved["helper_fix05_branch"])
    a.add("provenance.helper_branch_contains_build",
          "fix05 helper tip (50a60f91) is based on p93 build source 5ad3c14a",
          "INFO",
          "is_ancestor(5ad3c14a, agent-2/help-fix05)=%s; helper tip contains build tree for decode work" % build_in_helper)

    # ------------------------------------------------ source integrity / a17
    a17_launch_path = "analysis/release_gate/p93_agent17_launch_failfast_5ad3c14a.json"
    a17_launch_b = git.show(resolved["a17_ref"], a17_launch_path)
    if a17_launch_b is None:
        a17_launch_b = git.show(resolved["a17_tip"], a17_launch_path)
    source_hash_mismatches = []
    source_hashes_checked = 0
    if a17_launch_b is None:
        a.add("source.a17_pin_hashes", "a17 launch/fail-fast source hashes match 5ad3c14a",
              "OPEN", "a17 launch_failfast json not found at origin/agent-17/help-p93")
    else:
        a17_launch = json.loads(a17_launch_b)
        for path, meta in a17_launch.get("source_hashes", {}).items():
            blob = git.show(BUILD_COMMIT, path)
            source_hashes_checked += 1
            if blob is None:
                source_hash_mismatches.append([path, "missing_at_build"])
                continue
            h = sha256_bytes(blob)
            if h != meta.get("sha256") or (meta.get("bytes") is not None and len(blob) != meta["bytes"]):
                source_hash_mismatches.append([path, len(blob), h, meta.get("sha256")])
        a.add("source.a17_pin_hashes", "a17 launch/fail-fast source hashes match 5ad3c14a",
              "PASS" if not source_hash_mismatches else "FAIL",
              "checked=%d mismatches=%d" % (source_hashes_checked, len(source_hash_mismatches)),
              mismatches=source_hash_mismatches,
              a17_launch_failfast_blob={"bytes": len(a17_launch_b), "sha256": sha256_bytes(a17_launch_b)})

    entry = git.text(BUILD_COMMIT, "src/ps4_app/ps4_entry.cpp")
    ports = git.text(BUILD_COMMIT, "src/ps4_app/ps4_runtime_ports.cpp")
    ports_h = git.text(BUILD_COMMIT, "src/ps4_app/ps4_runtime_ports.h")
    engine = git.text(BUILD_COMMIT, "src/ps4_app/runtime_engine.cpp")
    engine_h = git.text(BUILD_COMMIT, "src/ps4_app/runtime_engine.h")
    flow = git.text(BUILD_COMMIT, "src/ps4_app/runtime_entry_flow.cpp")
    flow_h = git.text(BUILD_COMMIT, "src/ps4_app/runtime_entry_flow.h")
    cli = git.text(BUILD_COMMIT, "src/core/cli.cpp")
    boot_h = git.text(BUILD_COMMIT, "src/gameplay/boot_sequence.h")
    paths_h = git.text(BUILD_COMMIT, "src/platform/paths.h")
    ps4_files = git.ls_files(BUILD_COMMIT, "src/ps4_app")
    ps4_hashes = {}
    for p in ps4_files:
        b = git.show(BUILD_COMMIT, p)
        if b is not None:
            ps4_hashes[p] = {"bytes": len(b), "sha256": sha256_bytes(b)}
    a.add("source.ps4_app_inventory", "p93 build tree src/ps4_app file inventory",
          "INFO", "files=%d (p91 baseline had 14; p92 adds runtime_entry_flow.cpp/.h)" % len(ps4_files),
          files=ps4_hashes)

    # ------------------------------------------------------- wiring: defaults
    a.token_check("wiring.entry_defaults",
                  "ps4_entry.cpp default roots (/app0, /app0/assets, en)",
                  entry,
                  required=[
                      'constexpr const char* kDefaultRepoRoot = "/app0";',
                      'constexpr const char* kDefaultAssetRoot = "/app0/assets";',
                      'constexpr const char* kDefaultLanguage = "en";',
                      "RuntimeEngineConfig engine_config;",
                      "engine_config.repo_root = launch.repo_root;",
                      "engine_config.asset_root = engine_asset_root;",
                      "engine_config.language = launch.language;",
                  ])
    a.token_check("wiring.launch_options",
                  "ps4_entry.cpp parses the 6 runtime launch options (--name value / --name=value, -- separator)",
                  entry,
                  required=[
                      'name == "replay"', 'name == "save-root"', 'name == "asset-root"',
                      'name == "repo-root"', 'name == "movies-manifest"', 'name == "language"',
                      "parse_launch_options", 'arg == "--"', "assign_runtime_option",
                  ])

    # manifest candidate order
    if entry is None:
        a.add("wiring.manifest_candidate_order", "movies manifest resolution order", "FAIL", "entry source missing")
    else:
        cands = [
            '"/app0/movies/prepared_movies_manifest.json"',
            'asset_root + "/prepared_movies_manifest.json"',
            '"/app0/prepared_movies_manifest.json"',
            'launch.repo_root + "/analysis/video/prepared_movies_manifest.json"',
        ]
        positions = [entry.find(c) for c in cands]
        has_resolver = "resolve_movies_manifest" in entry
        ok = has_resolver and all(p >= 0 for p in positions) and positions == sorted(positions)
        a.add("wiring.manifest_candidate_order",
              "movies manifest resolution order: explicit -> /app0/movies -> asset_root -> /app0 -> repo_root/analysis/video",
              "PASS" if ok else "FAIL",
              "resolver=%s positions=%s" % (has_resolver, positions),
              candidates=cands,
              explicit_override_present="launch.movies_manifest_path" in entry)

    a.token_check("wiring.engine_lifecycle",
                  "ps4_entry.cpp RuntimeEngine/RuntimeFacade lifecycle and telemetry wiring",
                  entry,
                  required=[
                      '#include "ps4_app/runtime_engine.h"',
                      '#include "ps4_app/runtime_entry_flow.h"',
                      '#include "ui/d04_render_sink.h"',
                      "dg::ps4app::RuntimeEngine engine(",
                      "engine.attachTelemetry(telemetry.telemetry())",
                      "engine.initialize(&engine_error)",
                      "engine.start(&engine_error)",
                      "engine.finishStateTelemetry()",
                      "engine.shutdown()",
                      "dg::ps4app::RuntimeFacade facade;",
                      "facade.start(ports, &runtime_error)",
                      "facade.pump(ports, options.max_frames)",
                      "facade.shutdown(ports)",
                  ])
    a.token_check("wiring.overlay_bridge",
                  "p92 input-driven entry bridge renders D04RenderSink overlay inside engine.tick",
                  entry,
                  required=[
                      "std::unique_ptr<dg::ui::D04RenderSink> sink",
                      "drawEngineOverlay()",
                      "std::make_unique<dg::ui::D04RenderSink>(*renderer)",
                      "engine->renderOverlay(*sink",
                      "dispatchEntryFlowInput(",
                      "overlay_callback",
                      "engine->tick(dt)",
                  ])
    a.token_check("wiring.fail_fast_config",
                  "ps4_entry.cpp fail-closed config: allow_missing_assets=false and real runtime slices enabled",
                  entry,
                  required=[
                      "allow_missing_assets = false",
                      "enable_boot_slice = true",
                      "enable_ui = true",
                      "enable_story = true",
                      "enable_gameplay = true",
                      "enable_overlay_render = true",
                      "write_boot_outputs = false",
                      "replay_boot_flow = false",
                      "render_width", "render_height",
                  ])
    a.token_check("wiring.cli_preflight",
                  "core CLI + preflight ordering before logger/engine start",
                  entry,
                  required=[
                      "dg::core::parse_cli(launch.remaining_args)",
                      "run_console_commands_check_cli(options.log_file)",
                      "options.simulate_fatal",
                      "options.max_frames",
                  ])
    a.token_check("wiring.cli_flags",
                  "core CLI implements --help/--version/--self-test/--console-commands-check/--max-frames/telemetry flags",
                  cli,
                  required=[
                      "--help", "--version", "--self-test", "--console-commands-check",
                      "--max-frames", "--log-file", "--telemetry-file", "--no-telemetry",
                      "--simulate-fatal",
                  ])
    a.token_check("wiring.ports_defaults",
                  "ps4_runtime_ports.cpp defaults to /app0 and /app0/assets and configures VideoService app0Root",
                  ports,
                  required=[
                      'constexpr const char* kAppName = "DrunkenGoddessReflux";',
                      'constexpr const char* kAssetRootDefault = "/app0/assets";',
                      'constexpr const char* kApp0Root = "/app0";',
                      'kDefaultMoviesManifest =',
                      "video_config.paths.app0Root = kApp0Root;",
                      "Ps4RendererPreference::Software",
                      "Ps4RendererPreference::Null",
                  ])
    a.token_check("wiring.default_runtime_dirs",
                  "doc default runtime dirs documented/used: /data/DrunkenGoddessReflux/save and /temp0 cache",
                  (ports_h or "") + "\n" + (paths_h or ""),
                  required=[
                      "/data/DrunkenGoddessReflux/save",
                      "/data/<app>/save",
                      "/temp0/<app>/cache",
                  ],
                  note="verified in code comments/declarations; not executed on PS4 in this audit")

    # no playback call yet / empty VideoService config (latent defect seen in a17, re-verified here)
    play_calls = {}
    for p in ps4_files:
        t = git.text(BUILD_COMMIT, p) or ""
        n = t.count(".play(") + t.count("->play(")
        if n:
            play_calls[p] = n
    a.add("wiring.video_play_calls",
          "some src/ps4_app file actually invokes VideoService::play()",
          "OPEN" if not play_calls else "PASS",
          "play call sites in src/ps4_app at 5ad3c14a: %d" % sum(play_calls.values()),
          call_sites=play_calls)

    empty_cfg = ("VideoServiceConfig{}" in (engine or ""))
    set_path_cfg = ("setPathConfig" in (engine or "")) or ("set_path_config" in (engine or ""))
    ports_has_app0 = "video_config.paths.app0Root = kApp0Root;" in (ports or "")
    if empty_cfg and not set_path_cfg and ports_has_app0:
        a.add("wiring.engine_video_service_empty_config",
              "RuntimeEngine-owned VideoService has /app0 path config",
              "OPEN",
              "runtime_engine.cpp constructs VideoService with VideoServiceConfig{} (empty app0Root) "
              "without setPathConfig; Ps4RuntimePorts builds a second VideoService with app0Root=/app0. "
              "Any play() through the engine-owned service would fail path resolution; unify on one "
              "configured service before enabling playback.",
              engine_play_calls=play_calls)
    else:
        a.add("wiring.engine_video_service_empty_config",
              "RuntimeEngine-owned VideoService has /app0 path config",
              "PASS" if not empty_cfg else "INFO",
              "empty_cfg=%s set_path_cfg=%s ports_has_app0=%s" % (empty_cfg, set_path_cfg, ports_has_app0))

    tok_tick = any(t and "tickBootVideo" in t for t in [entry, ports, engine, flow])
    tok_logo = any(t and "BootLogoVideoBackend" in t for t in [entry, ports, engine, flow])
    a.add("wiring.live_boot_video_backend",
          "boot logo video backend (tickBootVideo / BootLogoVideoBackend) exists in build source",
          "OPEN" if not (tok_tick or tok_logo) else "PASS",
          "tickBootVideo=%s BootLogoVideoBackend=%s at 5ad3c14a; live video decode wiring is pending fix05 decode work" % (
              tok_tick, tok_logo))

    # ------------------------------------------------ release metadata checks
    meta_blobs = {}
    for name, (exp_bytes, exp_sha) in EXPECTED_META.items():
        b = git.show(resolved["p93_branch"], META_DIR + "/" + name)
        if b is None:
            meta_blobs[name] = None
            continue
        meta_blobs[name] = b
        h = sha256_bytes(b)
        ok = len(b) == exp_bytes and h.startswith(exp_sha)
        a.add("meta." + name.replace(".", "_"),
              "%s/%s pinned bytes/sha integrity" % (META_DIR, name),
              "PASS" if ok else "FAIL",
              "bytes=%d sha256=%s expected_bytes=%d expected_sha_prefix=%s" % (
                  len(b), h, exp_bytes, exp_sha))
    sums_b = meta_blobs.get("SHA256SUMS.txt")
    if sums_b:
        sums = {}
        for line in sums_b.decode("utf-8", "replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^([0-9a-f]{64})\s+\*?(.+)$", line)
            if m:
                sums[m.group(2)] = m.group(1)
        bad = []
        for fname in ("package-report.json", "build-info.txt", "reproduce.sh", "release-manifest.json"):
            b = meta_blobs.get(fname)
            if b is None or sums.get(fname) != sha256_bytes(b):
                bad.append(fname)
        pkg_ok = sums.get("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg") == EXPECTED_PKG[0]
        a.add("meta.sha256sums_crosscheck",
              "SHA256SUMS.txt matches the 4 metadata blobs and the single-file PKG hash",
              "PASS" if not bad and pkg_ok else "FAIL",
              "entries=%d metadata_mismatches=%s pkg_hash_matches_report=%s" % (len(sums), bad, pkg_ok),
              pkg_bytes=EXPECTED_PKG[1],
              note="PKG itself is not present on this RDP; only report hash cross-checked")

    rm_b = meta_blobs.get("release-manifest.json")
    if rm_b:
        rm = json.loads(rm_b)
        bad = []
        for e in rm.get("files", []):
            b = meta_blobs.get(e["name"])
            if b is None or len(b) != e["bytes"] or sha256_bytes(b) != e["sha256"]:
                bad.append(e["name"])
        a.add("meta.release_manifest_crosscheck",
              "release-manifest.json file list matches the 3 referenced metadata blobs",
              "PASS" if not bad else "FAIL",
              "files=%d mismatches=%s generated_utc=%s" % (len(rm.get("files", [])), bad, rm.get("generated_utc")))

    bi_b = meta_blobs.get("build-info.txt")
    if bi_b:
        bi_txt = bi_b.decode("utf-8", "replace")
        bi = {}
        for line in bi_txt.splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, _, v = line.partition("=")
                bi[k.strip()] = v.strip()
        req = {
            "elf_sha256": EXPECTED_ELF[0],
            "eboot_sha256": EXPECTED_EBOOT[0],
            "pkg_sha256": EXPECTED_PKG[0],
            "bundle_manifest_sha256": EXPECTED_BUNDLE_MANIFEST_SHA,
            "prepared_movies_manifest_sha256": EXPECTED_MANIFEST_SHA,
            "pkg_report_sha256": EXPECTED_PKG[0],
        }
        found = {}
        for k, want in req.items():
            hit = [k2 for k2 in bi if k2.endswith(k) or k2 == k]
            found[k] = bi.get(hit[0], "") if hit else ""
        mism = [k for k, want in req.items()
                if not (found[k] == want or found[k].startswith(want))]
        a.add("meta.build_info_pins",
              "build-info.txt pins ELF/EBOOT/PKG/bundle-manifest/uniform720-manifest hashes",
              "PASS" if not mism else "FAIL",
              "keys=%d mismatches=%s" % (len(bi), mism),
              build_info_subset={k: found[k] for k in req})
        rep_b2 = meta_blobs.get("reproduce.sh")
        rep_txt = rep_b2.decode("utf-8", "replace") if rep_b2 else ""
        rep_ok = ("repo_commit_at_build='%s'" % BUILD_COMMIT) in rep_txt
        a.add("meta.reproduce_repo_commit",
              "reproduce.sh records repo_commit_at_build=5ad3c14a (package source commit)",
              "PASS" if rep_ok else "FAIL",
              "token_found=%s" % rep_ok)

    # -------------------------------------------------- package report staging
    pr_b = meta_blobs.get("package-report.json")
    pr = json.loads(pr_b) if pr_b else None
    staged = {}
    staged_paths = set()
    staging_summary = {}
    if pr is None:
        a.add("staging.package_report", "package-report.json readable", "FAIL", "missing")
    else:
        schema_ok = (pr.get("schema") == "dg.ps4-package-report/1" and pr.get("status") == "ok"
                     and pr.get("mode") == "full")
        a.add("staging.package_report", "package-report.json schema=status=ok mode=full",
              "PASS" if schema_ok else "FAIL",
              "schema=%s status=%s mode=%s generated_utc=%s" % (
                  pr.get("schema"), pr.get("status"), pr.get("mode"), pr.get("generated_utc")))
        stg = pr["staging"]
        files = stg["files"]
        extras = stg["extras"]
        assets = stg["assets"]
        staged = {x["path"]: x for x in files}
        staged_paths = set(staged)
        extras_paths = {x["path"] for x in extras}
        assets_paths = {x["path"] for x in assets}
        kinds = {}
        for x in files:
            kinds[x.get("kind", "")] = kinds.get(x.get("kind", ""), 0) + 1
        sums_ok = (
            len(files) == stg.get("file_count") == 423
            and len(staged_paths) == len(files)
            and len(extras) == stg.get("extra_asset_file_count") == 321
            and len(assets) == stg.get("asset_file_count") == 96
            and sum(x["bytes"] for x in extras) == stg.get("extra_asset_total_bytes") == 191388946
            and sum(x["bytes"] for x in assets) == stg.get("asset_total_bytes")
            and sum(x["bytes"] for x in files) == stg.get("total_bytes")
            and extras_paths <= staged_paths and assets_paths <= staged_paths
            and not (extras_paths & assets_paths)
        )
        staging_summary = {
            "file_count": len(files), "unique_paths": len(staged_paths),
            "extras": len(extras), "assets": len(assets),
            "non_extra_non_asset": len(files) - len(extras) - len(assets),
            "total_bytes": sum(x["bytes"] for x in files),
            "extras_bytes": sum(x["bytes"] for x in extras),
            "assets_bytes": sum(x["bytes"] for x in assets),
            "kinds": kinds,
            "extras_subset_of_files": extras_paths <= staged_paths,
            "assets_subset_of_files": assets_paths <= staged_paths,
            "extras_assets_disjoint": not (extras_paths & assets_paths),
        }
        a.add("staging.counts_and_sums",
              "staging 423 files = 321 extras + 96 assets + 6 core files; byte sums and subsets consistent",
              "PASS" if sums_ok else "FAIL",
              "files=%(file_count)d extras=%(extras)d assets=%(assets)d other=%(non_extra_non_asset)d total_bytes=%(total_bytes)d" % staging_summary,
              **staging_summary)

        # app pins inside staging
        eb = staged.get("eboot.bin")
        app = pr.get("app", {})
        app_ok = (eb is not None and app.get("eboot", {}).get("sha256") == EXPECTED_EBOOT[0]
                  and app.get("eboot", {}).get("bytes") == EXPECTED_EBOOT[1]
                  and app.get("elf", {}).get("sha256") == EXPECTED_ELF[0]
                  and app.get("elf", {}).get("bytes") == EXPECTED_ELF[1]
                  and pr.get("package", {}).get("sha256") == EXPECTED_PKG[0]
                  and pr.get("package", {}).get("bytes") == EXPECTED_PKG[1]
                  and str(pr.get("package", {}).get("magic")) == "7f434e54")
        a.add("staging.app_and_pkg_pins",
              "staging eboot.bin matches reported EBoot; ELF/PKG hashes match p93 release pins",
              "PASS" if app_ok else "FAIL",
              "eboot_staged=%s elf=%s(%d) pkg=%s(%d) magic=%s" % (
                  (eb or {}).get("sha256", "")[:16], app.get("elf", {}).get("sha256", "")[:16],
                  app.get("elf", {}).get("bytes", 0), pr.get("package", {}).get("sha256", "")[:16],
                  pr.get("package", {}).get("bytes", 0), pr.get("package", {}).get("magic")),
              note="ELF/EBoot/PKG binaries are not downloaded on this RDP; values are from the signed-off package-report.json blob")

        # reproduce.sh extra file rows
        rep_b = meta_blobs.get("reproduce.sh")
        if rep_b:
            rep = rep_b.decode("utf-8", "replace")
            rows = re.findall(r"# extra_file_at_build='[^']*' -> '([^']*)'", rep)
            diff_missing = sorted(extras_paths - set(rows))
            diff_extra = sorted(set(rows) - extras_paths)
            expected_missing = [
                "assets/prepared_movies_manifest.json",
                "assets/shaders/clear.frag.sb", "assets/shaders/dg_2d.frag.sb",
                "assets/shaders/dg_2d.vert.sb", "assets/shaders/dg_scene3d.frag.sb",
                "assets/shaders/dg_scene3d.vert.sb", "assets/shaders/tri_static.frag.sb",
                "assets/shaders/tri_static.vert.sb",
            ]
            ok = (len(rows) == 313 and len(set(rows)) == 313 and not diff_extra
                  and diff_missing == expected_missing)
            a.add("staging.reproduce_rows_vs_extras",
                  "reproduce.sh has 313 extra_file rows = staging extras minus 7 shaders and assets/ manifest copy",
                  "PASS" if ok else "FAIL",
                  "rows=%d extras=%d rows_minus_extras=%d extras_minus_rows=%s" % (
                      len(rows), len(extras), len(diff_extra), diff_missing),
                  reproduce_repo_commit=("5ad3c14af19980e608cbaf7f840f82773c52d967"
                                         if "repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'" in rep else "unmatched"))

        # bundle manifest vs staging assets (packs + loose)
        bm_b = git.show(resolved["p93_branch"], "analysis/bundle_v2/manifest.json")
        if bm_b is None:
            a.add("staging.bundle_v2_manifest", "bundle_v2 manifest reconciliation", "FAIL", "manifest missing")
        else:
            bm_sha = sha256_bytes(bm_b)
            bm = json.loads(bm_b)
            loose = [e for e in bm.get("entries", []) if e.get("storage") == "loose"]
            packs = bm.get("packs", [])
            pack_ok = 0
            for p in packs:
                sp = "assets/" + p["path"]
                x = staged.get(sp)
                if x and x["sha256"] == p["sha256"] and x["bytes"] == p["bytes"]:
                    pack_ok += 1
            loose_ok = 0
            loose_bytes = 0
            for e in loose:
                sp = "assets/" + e["path"]
                x = staged.get(sp)
                if x and x["sha256"] == e["sha256"] and x["bytes"] == e["size"]:
                    loose_ok += 1
                    loose_bytes += e["size"]
            ok = (bm_sha == EXPECTED_BUNDLE_MANIFEST_SHA and len(packs) == 10 and len(loose) == 85
                  and pack_ok == len(packs) and loose_ok == len(loose) and loose_bytes == 118386369)
            a.add("staging.bundle_v2_manifest",
                  "bundle_v2 manifest (10 packs/85 loose) matches staged assets/manifest.json + packs + loose files",
                  "PASS" if ok else "FAIL",
                  "manifest_sha_matches=%s packs_matched=%d/%d loose_matched=%d/%d loose_bytes=%d entries=%d" % (
                      bm_sha == EXPECTED_BUNDLE_MANIFEST_SHA, pack_ok, len(packs), loose_ok, len(loose),
                      loose_bytes, len(bm.get("entries", []))))

    # ------------------------------------------------- required /app0 layout
    if staged:
        missing_req = [p for p in REQUIRED_STAGED if p not in staged]
        a.add("layout.required_paths",
              "all required /app0 runtime inputs (UI/fonts/story/audio/config/movies/manifests) are staged",
              "PASS" if not missing_req else "FAIL",
              "required=%d present=%d missing=%s" % (
                  len(REQUIRED_STAGED), len(REQUIRED_STAGED) - len(missing_req), missing_req),
              present={p: {"bytes": staged[p]["bytes"], "sha256": staged[p]["sha256"]}
                       for p in REQUIRED_STAGED if p in staged})
        a.add("layout.ps4_core_files",
              "PS4 core files present: eboot.bin, param.sfo (generated), icon0.png, sce_module prx",
              "PASS" if all([
                  "eboot.bin" in staged,
                  "sce_sys/param.sfo" in staged,
                  "sce_sys/icon0.png" in staged,
                  "sce_module/libc.prx" in staged,
                  "sce_module/libSceFios2.prx" in staged,
                  "sce_sys/about/right.sprx" in staged,
              ]) else "FAIL",
              non_asset_non_extra_files=len(staged) - sum(
                  1 for x in pr["staging"]["files"] if x["path"] in
                  {e["path"] for e in pr["staging"]["extras"]} | {x2["path"] for x2 in pr["staging"]["assets"]}))

        # per-directory counts
        def cnt(pred):
            return sum(1 for p in staged_paths if pred(p))
        counts = {
            "analysis/fonts/atlas/": cnt(lambda p: p.startswith("analysis/fonts/atlas/")),
            "analysis/ui/layouts/": cnt(lambda p: p.startswith("analysis/ui/layouts/")),
            "analysis/ui/layouts/widgets/": cnt(lambda p: p.startswith("analysis/ui/layouts/widgets/")),
            "assets/video/": cnt(lambda p: p.startswith("assets/video/")),
            "assets/packs/": cnt(lambda p: p.startswith("assets/packs/")),
            "movies/movie_": cnt(lambda p: p.startswith("movies/movie_")),
            "assets/shaders/": cnt(lambda p: p.startswith("assets/shaders/")),
            "analysis/video/": cnt(lambda p: p.startswith("analysis/video/")),
            "analysis/ui/": cnt(lambda p: p.startswith("analysis/ui/")),
        }
        a.add("layout.directory_counts", "staged runtime directory file counts (atlas 47, layouts 104, widgets 101, movies 85, packs 10, shaders 7)",
              "INFO", json.dumps(counts), counts=counts)

        # font atlas manifest
        fam_b = git.show(BUILD_COMMIT, "analysis/fonts/font_atlas_manifest.json")
        if fam_b is None:
            a.add("layout.font_atlas", "font atlas pages staged match font_atlas_manifest.json", "OPEN",
                  "analysis/fonts/font_atlas_manifest.json missing at build commit")
        else:
            fam = json.loads(fam_b)
            pages = fam.get("pages", [])
            bad = []
            for pg in pages:
                p = "analysis/fonts/atlas/" + pg["file"]
                x = staged.get(p)
                if not x or x["sha256"] != pg["sha256"] or x["bytes"] != pg["bytes"]:
                    bad.append(pg["file"])
            staged_atlas = {p for p in staged_paths if p.startswith("analysis/fonts/atlas/")}
            extra_atlas = sorted(staged_atlas - {"analysis/fonts/atlas/" + pg["file"] for pg in pages})
            ok = len(pages) == 47 and not bad and not extra_atlas
            a.add("layout.font_atlas",
                  "font_atlas_manifest.json (47 pages) matches staged analysis/fonts/atlas/*.r8 bytes+sha",
                  "PASS" if ok else "FAIL",
                  "pages=%d staged_atlas=%d mismatched=%s unexpected=%s" % (
                      len(pages), len(staged_atlas), bad[:5], extra_atlas[:5]),
                  manifest_sha256=sha256_bytes(fam_b))

        # layout index widgets
        idx_b = git.show(BUILD_COMMIT, "analysis/ui/layouts/index.json")
        if idx_b is None:
            a.add("layout.widget_catalog", "WidgetCatalog layout packages staged", "OPEN", "layouts index missing")
        else:
            idx = json.loads(idx_b)
            pkgs = idx.get("packages", [])
            miss = [p["widget_output"] for p in pkgs if ("analysis/ui/layouts/" + p["widget_output"]) not in staged]
            a.add("layout.widget_catalog",
                  "analysis/ui/layouts/index.json widget packages (101) + screens.json + README staged",
                  "PASS" if (len(pkgs) == 101 and not miss
                             and "analysis/ui/layouts/screens.json" in staged
                             and "analysis/ui/layouts/README.md" in staged) else "FAIL",
                  "packages=%d missing=%s" % (len(pkgs), miss[:5]))

        # staged manifest copies / stale default absence
        man_sha = sha256_bytes(git.show(resolved["manifest_commit"], UNIFORM_MANIFEST_PATH) or b"")
        copies = ["movies/prepared_movies_manifest.json", "assets/prepared_movies_manifest.json",
                  "analysis/video/prepared_movies_manifest.json"]
        copy_state = {p: (staged.get(p, {}).get("sha256"), staged.get(p, {}).get("bytes")) for p in copies}
        stale_shas = [p for p, x in staged.items() if x["sha256"] == STALE_DEFAULT_MANIFEST_SHA]
        ok = (man_sha.startswith(EXPECTED_MANIFEST_SHA) and all(v == (man_sha, 292017) for v in copy_state.values())
              and not stale_shas)
        a.add("layout.manifest_copies",
              "3 staged manifest copies carry uniform720 sha 370f53cf (292017 B); stale 1df0c144 manifest absent",
              "PASS" if ok else "FAIL",
              "uniform720_manifest_sha=%s copies=%s stale_staged=%s" % (
                  man_sha, copy_state, stale_shas),
              manifest_commit_blob={"ref": MANIFEST_COMMIT, "path": UNIFORM_MANIFEST_PATH,
                                    "bytes": len(git.show(resolved["manifest_commit"], UNIFORM_MANIFEST_PATH) or b""),
                                    "sha256": man_sha})

        # staged extras vs build tree (where files are tracked in git)
        in_build = []
        not_in_build = []
        mismatched_build = []
        for x in pr["staging"]["extras"]:
            b = git.show(BUILD_COMMIT, x["path"])
            if b is None:
                not_in_build.append(x["path"])
            else:
                in_build.append(x["path"])
                if sha256_bytes(b) != x["sha256"]:
                    mismatched_build.append(x["path"])
        a.add("layout.extras_vs_build_tree",
              "staged extras reconcile with build tree tracked files; only generated/override inputs differ",
              "INFO",
              "extras=%d tracked_at_build=%d identical=%d differ=%s untracked=%d (font atlas, movies, shaders, staging overrides)" % (
                  len(pr["staging"]["extras"]), len(in_build), len(in_build) - len(mismatched_build),
                  mismatched_build, len(not_in_build)),
              mismatched_tracked=mismatched_build)

        # shader extras vs a17 p92 shader manifest
        sh_b = git.show(resolved["a17_ref"], "analysis/release_gate/p93_agent17_shader_manifest_p92.json")
        if sh_b is None:
            a.add("layout.shaders", "staged shaders match a17 p92 shader manifest", "OPEN", "a17 shader manifest missing")
        else:
            shm = json.loads(sh_b)
            sh_bad = []
            for s in shm.get("shaders", []):
                p = "assets/shaders/" + s["file"]
                x = staged.get(p)
                if not x or x["sha256"] != s["sha256"] or x["bytes"] != s["size"]:
                    sh_bad.append(s["file"])
            a.add("layout.shaders",
                  "7 staged assets/shaders/*.sb match a17 p92 shader manifest bytes+sha",
                  "PASS" if (len(shm.get("shaders", [])) == 7 and not sh_bad) else "FAIL",
                  "shaders=%d mismatched=%s" % (len(shm.get("shaders", [])), sh_bad))

        # staging override check: does any file at build tree differ from staging?
        tracked_in_formats = [p for p in staged_paths if p.startswith(("data/", "analysis/ui/", "analysis/gameplay/", "analysis/video/", "assets/manifest.json"))]
        diff_tracked = []
        same_tracked = 0
        for p in tracked_in_formats:
            b = git.show(BUILD_COMMIT, p)
            if b is None:
                continue
            if sha256_bytes(b) == staged[p]["sha256"]:
                same_tracked += 1
            else:
                diff_tracked.append(p)
        expect_diff = ["analysis/video/prepared_movies_manifest.json"]
        a.add("layout.override_files",
              "staged /app0 data/manifest files equal build tree except analysis/video manifest override",
              "PASS" if sorted(diff_tracked) == expect_diff else "INFO",
              "compared=%d identical=%d overridden=%s" % (
                  same_tracked + len(diff_tracked), same_tracked, diff_tracked),
              expected_override=expect_diff)

    # ---------------------------------------------------------- movies checks
    uniform_b = git.show(resolved["manifest_commit"], UNIFORM_MANIFEST_PATH)
    uniform = json.loads(uniform_b) if uniform_b else None
    if uniform is None:
        a.add("movies.uniform720_manifest", "uniform720 manifest readable", "FAIL", "missing blob")
    else:
        uh = sha256_bytes(uniform_b)
        vids = uniform.get("videos", [])
        sm = uniform.get("summary", {})
        digest_lines = "".join(
            "%d\t%s\t%s\t%s\t%d\n" % (
                v["index"], v["action"], v["input"]["sha256"], v["output"]["sha256"], v["output"]["bytes"])
            for v in sorted(vids, key=lambda v: v["index"]))
        digest = hashlib.sha256(digest_lines.encode("ascii")).hexdigest()
        outs = [v["output"] for v in vids]
        res_ok = all(o["width"] == 1280 and o["height"] == 720 and o["profile"] == "High" and o["level"] == 40
                     for o in outs)
        all_ok = all(v.get("ok") for v in vids)
        ok = (
            uh.startswith(EXPECTED_MANIFEST_SHA) and len(uniform_b) == 292017
            and uniform.get("schema") == "dgps4.prepared-movies.v1"
            and uniform.get("policy") == "uniform720"
            and uniform.get("task") == "e10"
            and len(vids) == 85 and all_ok
            and sm.get("passed") == 85 and sm.get("failed") == 0
            and sm.get("input_bytes") == 484012981 and sm.get("output_bytes") == 118386369
            and sum(o["bytes"] for o in outs) == 118386369
            and sm.get("actions") == {"transcode": 85}
            and res_ok and digest == EXPECTED_PACK_DIGEST
            and digest == sm.get("pack_digest_sha256")
        )
        a.add("movies.uniform720_manifest",
              "uniform720 manifest: 85/85 transcode passed, 1280x720 High@L4.0, output 118386369 B, pack digest recomputed",
              "PASS" if ok else "FAIL",
              "sha=%s bytes=%d videos=%d passed=%s failed=%s output_bytes=%d digest_match=%s res_720p=%s" % (
                  uh, len(uniform_b), len(vids), sm.get("passed"), sm.get("failed"),
                  sum(o["bytes"] for o in outs), digest == sm.get("pack_digest_sha256"), res_ok),
              pack_digest_recomputed=digest, pack_digest_expected=EXPECTED_PACK_DIGEST)

        # staged assets/video + movies copies vs manifest
        if staged:
            byidx = {v["index"]: v for v in vids}
            def match_movie(x):
                m = re.search(r"movie_(\d+)\.mp4$", x["path"])
                if not m:
                    return False
                o = byidx.get(int(m.group(1)), {}).get("output")
                return bool(o and o["sha256"] == x["sha256"] and o["bytes"] == x["bytes"])
            av = [x for x in pr["staging"]["assets"] if x["path"].startswith("assets/video/")]
            mv = [x for x in pr["staging"]["extras"] if x["path"].startswith("movies/movie_")]
            av_ok = sum(1 for x in av if match_movie(x))
            mv_ok = sum(1 for x in mv if match_movie(x))
            a.add("movies.staged_payload_match",
                  "85 assets/video/movie_XX.mp4 + 85 movies/movie_XX.mp4 staged files match manifest output sha+bytes",
                  "PASS" if (len(av) == 85 and av_ok == 85 and len(mv) == 85 and mv_ok == 85
                             and sum(x["bytes"] for x in av) == 118386369) else "FAIL",
                  "assets_video=%d matched=%d movies=%d matched=%d bytes=%d" % (
                      len(av), av_ok, len(mv), mv_ok, sum(x["bytes"] for x in av)))

        # logo entries
        logo_map = {}
        for name in ("T_PRERENDER_OP_EN.mp4", "T_PRERENDER_OP_JP.mp4", "T_PRERENDER_OP_SC.mp4"):
            hit = [v for v in vids if v["filename"] == name]
            if hit:
                v = hit[0]
                logo_map[name] = {
                    "index": v["index"], "output_relpath": v["output_relpath"],
                    "input": {k: v["input"].get(k) for k in ("width", "height", "profile", "level",
                                                             "fps", "nb_frames", "duration", "bytes",
                                                             "sha256", "has_audio")},
                    "output": {k: v["output"].get(k) for k in ("width", "height", "profile", "level",
                                                               "fps", "nb_frames", "duration", "bytes",
                                                               "sha256", "has_audio")},
                }
        logo_inputs_1080 = all(l["input"]["width"] == 1920 and l["input"]["height"] == 1080
                               and l["input"]["profile"] == "High" and l["input"]["level"] == 42
                               and abs(l["input"]["duration"] - 40.541667) < 1e-4
                               and l["input"]["nb_frames"] == 973 for l in logo_map.values())
        logo_outputs_720 = all(l["output"]["width"] == 1280 and l["output"]["height"] == 720
                               and abs(l["output"]["duration"] - 40.541667) < 1e-4
                               and l["output"]["nb_frames"] == 973 for l in logo_map.values())
        a.add("movies.logo_variants",
              "3 logo variants detected: original 1920x1080 High@L4.2 973f/40.541667s -> prepared 1280x720 973f/40.541667s",
              "PASS" if (len(logo_map) == 3 and logo_inputs_1080 and logo_outputs_720) else "FAIL",
              "variants=%d inputs_1080p_High42=%s outputs_720p_973f=%s" % (
                  len(logo_map), logo_inputs_1080, logo_outputs_720),
              logos=logo_map)
        if logo_inputs_1080 and logo_outputs_720:
            a.add("movies.logo_720p_downgrade",
                  "boot logo movies preserve original 1080p resolution/profile (parity with original ElectraPlayer playback)",
                  "OPEN",
                  "Original T_PRERENDER_OP_{EN,JP,SC}.mp4 are 1920x1080 High@L4.2; packaged uniform720 copies are "
                  "1280x720 High@L4.0 with identical frame count/duration. Output resolution/profile differ from "
                  "the original shipping asset; visual parity on PS4 output is unverified (uniform720 policy).",
                  output_resolutions=sm.get("output_resolutions"))

        # fam notice clip mapping against boot_config
        bc_b = git.show(BUILD_COMMIT, "data/config/boot_config.json")
        bc = json.loads(bc_b) if bc_b else {}
        fam_clip_cfg = (bc.get("logo_media") or {}).get("fam_clip") or ""
        fam_name = fam_clip_cfg.get("name", "") if isinstance(fam_clip_cfg, dict) else str(fam_clip_cfg)
        fam_hits = [v for v in vids if fam_name and v["filename"] == fam_name + ".mp4"]
        # boot_config independent extraction of logo media metadata vs manifest inputs
        logo_cfg_mismatch = []
        for variant, meta in ((bc.get("logo_media") or {}).get("movies") or {}).items():
            rel = meta.get("relative_path", "")
            fname = rel.split("/")[-1]
            v = [x for x in vids if x["filename"] == fname]
            if not v:
                logo_cfg_mismatch.append([variant, "missing_in_manifest"])
                continue
            vv = v[0]
            if (meta.get("bytes") != vv["input"].get("bytes")
                    or meta.get("sha256") != vv["input"].get("sha256")):
                logo_cfg_mismatch.append([variant, "input_bytes_or_sha_differs"])
        a.add("movies.boot_config_logo_metadata",
              "boot_config.json logo_media.movies (EN/JP/SC) bytes+sha256 match uniform720 manifest input fields",
              "PASS" if not logo_cfg_mismatch and len((bc.get("logo_media") or {}).get("movies") or {}) == 3 else "FAIL",
              "variants=%d mismatches=%s" % (len((bc.get("logo_media") or {}).get("movies") or {}), logo_cfg_mismatch),
              boot_config_logo_media=(bc.get("logo_media") or {}))
        fam_ok = False
        fam_detail = {}
        if fam_hits:
            v = fam_hits[0]
            fam_ok = (v["input"]["width"] == 2560 and v["input"]["height"] == 1440
                      and v["input"]["profile"] == "Main" and v["input"]["level"] == 50
                      and v["output"]["width"] == 1280 and v["output"]["height"] == 720
                      and v["input"]["nb_frames"] == 24 and v["output"]["nb_frames"] == 24)
            fam_detail = {
                "boot_config_logo_media": bc.get("logo_media"),
                "manifest_index": v["index"], "filename": v["filename"],
                "output_relpath": v["output_relpath"],
                "input": {k: v["input"].get(k) for k in ("width", "height", "profile", "level", "fps",
                                                         "nb_frames", "duration", "bytes", "sha256")},
                "output": {k: v["output"].get(k) for k in ("width", "height", "profile", "level", "fps",
                                                           "nb_frames", "duration", "bytes", "sha256")},
            }
        a.add("movies.notice_fam_clip",
              "boot_config logo_media.fam_clip (T_FAM_STANDBY_A_TYPEC_07) is present in prepared manifest",
              "PASS" if fam_ok else "FAIL",
              "fam_clip=%s manifest_match=%s output=%s" % (
                  fam_name, fam_ok, fam_detail.get("output_relpath", "")),
              **fam_detail)
        a.add("movies.notice_720p_downgrade",
              "notice fam clip preserves original 2560x1440 Main@L5.0 source (timeline/scale parity)",
              "OPEN",
              "boot_config fam_clip resolves to %s; package ships %s as 1280x720 transcode; notice timeline "
              "(fade_in 0.25/hold 0.75/min_input 0.50/timeout 5.0 s in boot_sequence.h) and clip framing/"
              "duration parity vs original are not confirmed by a live playback comparison here." % (
                  fam_name, fam_detail.get("output_relpath", "movie_?")),
              boot_config_notice_timeline=bc.get("notice_timeline"))

        # language mapping consistency (boot_config from original extraction vs manifest/entry)
        lang_map = bc.get("logo_variant_for_language") or {}
        lm_ok = (lang_map.get("ja") == "JP" and lang_map.get("zh-Hans") == "SC"
                 and lang_map.get("en") == "EN" and bc.get("default_language") == "en")
        a.add("movies.language_mapping",
              "original boot_config language->logo variant mapping (ja->JP, zh-Hans->SC, default en->EN)",
              "PASS" if lm_ok else "FAIL",
              "default_language=%s ja=%s zh-Hans=%s en=%s" % (
                  bc.get("default_language"), lang_map.get("ja"), lang_map.get("zh-Hans"), lang_map.get("en")))

        # original Gameplay/Boot sequence docs + video inventory summary
        vi_b = git.show(BUILD_COMMIT, "analysis/video/video_inventory.json")
        if vi_b:
            vi = json.loads(vi_b)
            vs = vi.get("summary", {})
            ok = (vs.get("movie_count") == 85 and vs.get("total_bytes") == 484012981)
            a.add("movies.original_inventory",
                  "analysis/video/video_inventory.json records 85 original movies / 484012981 bytes (source for manifest)",
                  "PASS" if ok else "FAIL",
                  "movies=%s total_bytes=%s duration=%s frames=%s" % (
                      vs.get("movie_count"), vs.get("total_bytes"),
                      vs.get("total_duration_seconds"), vs.get("total_video_frames")))
            # boot doc tokens
            bsd = git.text(BUILD_COMMIT, "docs/gameplay/boot_state_machine.md") or ""
            a.add("movies.boot_state_machine_doc",
                  "docs/gameplay/boot_state_machine.md documents original boot flow (ElectraPlayer/logo/title)",
                  "INFO" if not any(t in bsd for t in ("T_PRERENDER_OP", "ElectraPlayer", "Boot.umap")) else "PASS",
                  "doc_bytes=%d contains_T_PRERENDER_OP=%s ElectraPlayer=%s Boot.umap=%s" % (
                      len(bsd.encode("utf-8")), "T_PRERENDER_OP" in bsd,
                      "ElectraPlayer" in bsd, "Boot.umap" in bsd))

    # ------------------------------------------------------------ docs checks
    v2_build_b = git.show(BUILD_COMMIT, "docs/ps4/runtime_entry_v2.md")
    v2_p91_b = git.show(P91_COMMIT, "docs/ps4/runtime_entry_v2.md")
    v2_p93_b = git.show(resolved["p93_branch"], "docs/ps4/runtime_entry_v2.md")
    if v2_build_b is None:
        a.add("docs.runtime_entry_v2", "docs/ps4/runtime_entry_v2.md present at build commit", "OPEN", "missing")
    else:
        v2_sha = sha256_bytes(v2_build_b)
        v2_txt = v2_build_b.decode("utf-8", "replace")
        same_as_p91 = v2_p91_b is not None and sha256_bytes(v2_p91_b) == v2_sha
        a.add("docs.runtime_entry_v2_identity",
              "runtime_entry_v2.md at 5ad3c14a equals p91 doc 6d4211a (unchanged since p91)",
              "INFO",
              "sha256=%s bytes=%d same_as_p91=%s present_at_p93_tip=%s" % (
                  v2_sha, len(v2_build_b), same_as_p91, v2_p93_b is not None),
              p91_sha256=sha256_bytes(v2_p91_b) if v2_p91_b else None)
        bridge_tokens = ["RuntimeEntryBridge", "dispatchEntryFlowInput", "drawEngineOverlay", "overlay_callback"]
        doc_has = [t for t in bridge_tokens if t in v2_txt]
        src_has = [t for t in bridge_tokens if t in (entry or "")]
        if len(doc_has) < len(bridge_tokens) and len(src_has) >= len(bridge_tokens) - 1:
            a.add("docs.p92_bridge_drift",
                  "runtime_entry_v2.md documents p92 input-driven RuntimeEntryBridge/overlay flow present in build source",
                  "OPEN",
                  "doc mentions %s; build ps4_entry.cpp uses %s. Doc still describes the p91 11-step "
                  "entry flow while 5ad3c14a runs the p92 overlay_callback bridge." % (
                      doc_has, src_has),
                  doc_tokens=doc_has, source_tokens=src_has)
        else:
            a.add("docs.p92_bridge_drift",
                  "runtime_entry_v2.md documents p92 input-driven RuntimeEntryBridge/overlay flow", "PASS",
                  "doc_tokens=%s source_tokens=%s" % (doc_has, src_has))

        # doc section 5 table paths vs staging
        sec5 = re.search(r"## 5[^\n]*\n(.*?)(?=\n## |\Z)", v2_txt, re.S)
        sec5_txt = sec5.group(1) if sec5 else ""
        table_paths = []
        for line in sec5_txt.splitlines():
            if line.startswith("|"):
                for p in re.findall(r"`(/[^`]+)`", line):
                    if p not in table_paths:
                        table_paths.append(p)
        app0_checks = {}
        if staged:
            for p in table_paths:
                if p.startswith("/app0/"):
                    rel = p[len("/app0/"):]
                    if rel in staged:
                        app0_checks[p] = "file"
                    elif any(sf.startswith(rel.rstrip("/") + "/") for sf in staged):
                        app0_checks[p] = "dir"
                    else:
                        app0_checks[p] = "MISSING"
            app0_table = [p for p in table_paths if p.startswith("/app0/")]
            miss = [p for p, v in app0_checks.items() if v == "MISSING"]
            a.add("docs.sec5_paths_staged",
                  "all /app0 paths listed in runtime_entry_v2.md section 5 layout table are present in p93 staging",
                  "PASS" if app0_table and not miss else "FAIL",
                  "table_paths=%d app0_paths=%d missing=%s" % (len(table_paths), len(app0_table), miss),
                  table_paths=table_paths, app0_state=app0_checks)
            pending_claim = "**PENDING**" in sec5_txt or "PENDING" in sec5_txt
            if pending_claim:
                a.add("docs.sec5_stale_pending",
                      "runtime_entry_v2.md section 5 staging PENDING statement matches current package staging",
                      "OPEN",
                      "doc still says these /app0 inputs are PENDING in PS4 staging scripts; p93 staging "
                      "now ships them (321 extras). Update doc when staging script/doc are merged.")
        # runtime dirs in doc vs code comments
        doc_dirs = [p for p in table_paths if p.startswith(("/data/", "/temp0/"))]
        a.add("docs.runtime_dirs",
              "documented /data and /temp0 default dirs align with platform/paths.h conventions",
              "PASS" if ("/data/<app>/save" in (paths_h or "") and "/temp0/<app>/cache" in (paths_h or "")) else "OPEN",
              "doc_dirs=%s platform_paths_comment=%s" % (
                  doc_dirs, "/data/<app>/save" in (paths_h or "")))

    # --------------------------------------------------- original game files
    original_info = {}
    token_scans = {}
    if not orig_root.exists():
        a.add("original.present", "original game artifacts present under original-root", "OPEN",
              "not found: %s" % orig_root)
    else:
        hashes_ok = True
        for key, (rel, exp_bytes, exp_sha) in ORIGINAL_FILES.items():
            fp = orig_root / rel
            if not fp.exists():
                a.add("original.file_" + key, "original %s present and hashed" % key, "OPEN",
                      "missing: %s" % rel)
                hashes_ok = False
                original_info[key] = {"path": rel, "present": False}
                continue
            h, n = sha256_file(fp)
            ok = (n == exp_bytes and h == exp_sha)
            hashes_ok = hashes_ok and ok
            original_info[key] = {"path": rel, "present": True, "bytes": n, "sha256": h, "pin_ok": ok}
            a.add("original.file_" + key,
                  "original %s matches pinned size/sha256" % key,
                  "PASS" if ok else "FAIL",
                  "bytes=%d sha256=%s" % (n, h))
        # global.utoc small companion
        gu = orig_root / "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.utoc"
        if gu.exists():
            h, n = sha256_file(gu)
            original_info["global_utoc"] = {"path": "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.utoc",
                                            "present": True, "bytes": n, "sha256": h}
            a.add("original.file_global_utoc", "original global.utoc recorded", "INFO",
                  "bytes=%d sha256=%s" % (n, h))

        # token scans
        def add_scan(key, expectations):
            info = original_info.get(key, {})
            if not info.get("present"):
                return
            fp = orig_root / info["path"]
            toks = {}
            for name, spec in expectations.items():
                pat = spec["b"].encode(spec.get("enc", "ascii"))
                toks[name] = pat
            counts = scan_tokens(fp, toks)
            token_scans[key] = counts
            missing = [name for name, spec in expectations.items() if spec.get("expect", ">0") == ">0" and counts[name] == 0]
            unexpected = [name for name, spec in expectations.items() if spec.get("expect") == "==0" and counts[name] != 0]
            ok = not missing and not unexpected
            a.add("original.tokens_" + key,
                  "original %s token scan matches expected presence/absence" % key,
                  "PASS" if ok else "FAIL",
                  "missing=%s unexpected=%s" % (missing, unexpected), counts=counts)

        add_scan("exe", {
            "ElectraPlayer": {"b": "ElectraPlayer", "expect": ">0"},
            "DrunkenGoddessReflux_utf16": {"b": "DrunkenGoddessReflux", "enc": "utf-16le", "expect": ">0"},
            "-fullscreen_utf16": {"b": "-fullscreen", "enc": "utf-16le", "expect": ">0"},
            "T_PRERENDER_OP": {"b": "T_PRERENDER_OP", "expect": "==0"},
            "Movie/Logo": {"b": "Movie/Logo", "expect": "==0"},
            "prepared_movies_manifest": {"b": "prepared_movies_manifest", "expect": "==0"},
            "/app0": {"b": "/app0", "expect": "==0"},
            "Boot.umap": {"b": "Boot.umap", "expect": "==0"},
        })
        add_scan("pak", {
            "T_PRERENDER_OP": {"b": "T_PRERENDER_OP", "expect": ">0"},
            "Movie/Logo": {"b": "Movie/Logo", "expect": ">0"},
            "T_PRERENDER_OP_EN.mp4": {"b": "T_PRERENDER_OP_EN.mp4", "expect": ">0"},
            "ElectraPlayer": {"b": "ElectraPlayer", "expect": ">0"},
            "prepared_movies_manifest": {"b": "prepared_movies_manifest", "expect": "==0"},
        })
        add_scan("ucas", {
            "T_PRERENDER_OP": {"b": "T_PRERENDER_OP", "expect": ">0"},
            "Movie/Logo": {"b": "Movie/Logo", "expect": ">0"},
            "CS_Title_NewGame": {"b": "CS_Title_NewGame", "expect": ">0"},
            "ElectraPlayer": {"b": "ElectraPlayer", "expect": ">0"},
        })
        add_scan("utoc", {
            "T_PRERENDER_OP": {"b": "T_PRERENDER_OP", "expect": ">0"},
            "T_PRERENDER_OP_EN": {"b": "T_PRERENDER_OP_EN", "expect": ">0"},
            "BP_GameMode_Boot": {"b": "BP_GameMode_Boot", "expect": ">0"},
            "BP_PlayerController_Boot": {"b": "BP_PlayerController_Boot", "expect": ">0"},
            "CS_Title_NewGame": {"b": "CS_Title_NewGame", "expect": ">0"},
            "Boot.umap": {"b": "Boot.umap", "expect": ">0"},
        })

    # --------------------------------------------- entry-flow comparison rows
    rows = []
    def row(aspect, original, port, status, note=""):
        rows.append({"aspect": aspect, "original": original, "port": port, "status": status, "note": note})

    row("boot engine / map",
        "Original UE5.8 Win64 shipping exe (151393064 B, sha 9c657b78...) with Boot.umap, "
        "BP_GameMode_Boot, BP_PlayerController_Boot, CS_Title_NewGame (utoc/ucas tokens).",
        "Native PS4 ELF drunken_goddess.elf 8561560 B sha a1b86d9f... (package-report), entry "
        "ps4_entry.cpp drives RuntimeEngine/RuntimeFacade over /app0.",
        "PORT_REIMPLEMENTATION",
        "ELF not extracted locally; hashes cited from package-report.json; original tokens locally scanned.")
    row("boot media player",
        "ElectraPlayer media player tokens in exe/pak/ucas; logo and notice clips from package media.",
        "VideoService loads 85-movie manifest from /app0/movies/prepared_movies_manifest.json; no .play() "
        "call in src/ps4_app at 5ad3c14a; p93 report states shipped ELF has OpenH264 OFF "
        "(decode hook factory returns null).",
        "OPEN", "Live decode/playback parity pending fix05 work; cited OpenH264 state not re-derived from ELF here.")
    row("boot logo movies",
        "3 variants EN/JP/SC: 1920x1080 High@L4.2 24fps, 973 frames, 40.541667 s, AAC 48k stereo "
        "(uniform720 manifest input fields; T_PRERENDER_OP tokens in pak/ucas/utoc).",
        "movie_68/69/70.mp4: 1280x720 High@L4.0 24fps, 973 frames, 40.541667 s, AAC LC 48k stereo; "
        "staged under movies/ and assets/video/. boot_config logo_movies map EN/JP/SC.",
        "OPEN", "Resolution/profile downgraded by uniform720 policy; on-screen parity unverified.")
    row("boot notice / fam clip",
        "boot_config logo_media.fam_clip=T_FAM_STANDBY_A_TYPEC_07 (2560x1440 Main@L5.0 24fps 24f 1.0 s, "
        "445146 B sha b57ec5a2...); notice_timeline fade_in/hold values extracted from original data.",
        "manifest index 60 movie_60.mp4 1280x720 24fps 24f 1.0 s; boot_sequence.h notice defaults "
        "fade_in 0.25/hold 0.75/min_input 0.50/timeout 5.0 s (only logo_fallback 40.541667 s confirmed).",
        "OPEN", "Notice clip transcode + timeline defaults not verified against original runtime playback.")
    row("launch options",
        "Original exe has no /app0, prepared_movies_manifest, --replay tokens (port-only layout).",
        "ps4_entry.cpp adds --replay --save-root --asset-root --repo-root --movies-manifest --language "
        "and core CLI (--help/--version/--self-test/--console-commands-check/--max-frames/telemetry).",
        "EXPECTED_DIVERGENCE", "PS4 /app0 launch surface; documented in runtime_entry_v2.md.")
    row("movies manifest source",
        "Original pak holds the 85 source .mp4 assets (484012981 B, 354.18329 s); uniform720 manifest "
        "records per-movie input sha256 matching source inventory.",
        "Repo default analysis/video/prepared_movies_manifest.json is stale (sha 1df0c144, 165744 B) at "
        "main/p93/5ad3c14a; package staging overrides 3 /app0 copies with 370f53cf (292017 B).",
        "OPEN", "Commit the uniform720 manifest (or a reproducible pointer) to the source tree so repo == package.")
    row("render viewport",
        "Original Windows runtime renders UE5 viewport (source assets up to 2560x1440/1920x1080).",
        "ps4_entry.cpp engine_config default viewport = render_width/render_height (1280x720 default); "
        "closure_a44 ran with viewport override 1920x1080 (2,073,600 px/frame, 16 rendered frames).",
        "OPEN", "Closure evidence exercises 1920x1080 override, not the compiled 1280x720 default.")
    row("language selection",
        "Original boot_config default_language=en, ja->JP, zh-Hans->SC, other 12 languages->EN.",
        "ps4_entry.cpp kDefaultLanguage=\"en\" + --language override; same mapping in staged boot_config.",
        "ALIGNED", "Mapping is extracted from original data.")
    row("entry flow docs vs source",
        "n/a (port documentation).",
        "runtime_entry_v2.md (p91, sha 8d5ea5d9) describes 11-step flow; 5ad3c14a has p92 "
        "RuntimeEntryBridge/dispatchEntryFlowInput/overlay_callback not in doc.",
        "OPEN", "Doc drift between p91 doc and p92/p93 source.")
    row("branch provenance / residual deltas",
        "n/a (port repository state).",
        "p93 tip origin/agent-51/p93 lacks p91/p92 merge (legacy entry shell); p16 b713d4ef not in "
        "5ad3c14a; successor candidates 515bfc8f/881542f9 cited as not adopted.",
        "OPEN", "Merge p91+p92+p16 and rebuild final candidate; then re-run parity + console checks.")
    row("RuntimeEngine VideoService path config",
        "n/a (port defect).",
        "runtime_engine.cpp line ~518 constructs VideoService(VideoServiceConfig{}) with empty app0Root; "
        "Ps4RuntimePorts constructs a second VideoService with app0Root=/app0. No play() call anywhere.",
        "OPEN", "Latent defect: unify on one /app0-configured VideoService before enabling playback.")
    a.add("comparison.entry_flow_rows", "original-vs-port entry-flow comparison rows recorded",
          "INFO", "%d rows" % len(rows), rows=rows)

    # ---------------------------------------------------- cited closure data
    def load_json_ref(ref, path, cid, title, summarize):
        b = git.show(ref, path)
        if b is None:
            a.add(cid, title, "OPEN", "not found: %s:%s" % (ref, path))
            return None
        try:
            d = json.loads(b)
        except Exception as exc:
            a.add(cid, title, "FAIL", "unparseable json: %s" % exc)
            return None
        a.add(cid, title, "INFO",
              summarize(d) + " [cited_not_rerun; blob sha256=%s bytes=%d]" % (sha256_bytes(b), len(b)))
        return d

    p93_ref = resolved["p93_branch"]
    a17_ref = resolved["a17_ref"]
    closure_a44 = load_json_ref(
        p93_ref, "reports/evidence/p93/agent13/closure_a44.json",
        "cited.closure_a44",
        "a13 runtime_package_closure on package payload (cited)",
        lambda d: "checks=%s/%s passed=%s boot_phase=%s boot_ticks=%s movies=%s assets=%s stages=%d viewport=%sx%s" % (
            d.get("checks_passed"), d.get("checks_total"), d.get("passed"),
            (d.get("status_final") or {}).get("boot_phase"), (d.get("status_final") or {}).get("boot_ticks"),
            (d.get("status_final") or {}).get("video_movie_count"),
            (d.get("status_final") or {}).get("asset_entries"),
            len(d.get("stages") or []), (d.get("config") or {}).get("viewport_width"),
            (d.get("config") or {}).get("viewport_height")))
    load_json_ref(
        p93_ref, "reports/evidence/p93/agent13/closure_negctl_missing3.json",
        "cited.closure_negctl",
        "a13 negative control without the 3 boot pins (cited)",
        lambda d: "started=%s start_error=%s" % (d.get("started"), str(d.get("start_error"))[:140]))
    sbc = load_json_ref(
        p93_ref, "reports/evidence/p93/agent13/staging_boot_cases.json",
        "cited.staging_boot_cases",
        "a13 staging boot cases: 321-file base + 3 boot pins positive, base negative (cited)",
        lambda d: "cases=%d" % len(d.get("cases", [])))
    load_json_ref(
        p93_ref, "reports/evidence/p93/agent27/candidate_audit_a44_c1d9a22a.json",
        "cited.candidate_audit",
        "agent27 candidate audit of pkg c1d9a22a (cited)",
        lambda d: "summary=%s" % json.dumps(d.get("summary", {}))[:240])
    load_json_ref(
        p93_ref, "reports/evidence/p93/agent27/closure_ledger_a44_c1d9a22a.json",
        "cited.closure_ledger",
        "agent27 closure ledger of pkg c1d9a22a (cited)",
        lambda d: "keys=%s" % list(d.keys())[:8])
    a17_summary = load_json_ref(
        a17_ref, "analysis/release_gate/p93_agent17_canonical_c1d9a22a_summary.json",
        "cited.a17_canonical_summary",
        "a17 canonical package summary for pkg c1d9a22a (cited)",
        lambda d: "summary=%s" % json.dumps(d.get("summary") or d.get("verdict") or {k: d[k] for k in list(d)[:8]})[:260])
    a17_orig_cmp = load_json_ref(
        a17_ref, "analysis/release_gate/p93_agent17_original_game_compare.json",
        "cited.a17_original_compare",
        "a17 original game comparison evidence (cited)",
        lambda d: "keys=%s" % list(d.keys())[:8])

    # p93 report residuals
    p93_rep_b = git.show(p93_ref, "reports/tasks/p93.md")
    p93_rep = p93_rep_b.decode("utf-8", "replace") if p93_rep_b else ""
    openh264_off = "DG_VIDEO_ENABLE_OPENH264=OFF" in p93_rep
    if openh264_off or (a17_launch_b and b"OpenH264" in a17_launch_b):
        a.add("residual.openh264_off",
              "shipped ELF decodes H.264 via OpenH264 (decode hook factory returns non-null)",
              "OPEN",
              "p93 owner report records DG_VIDEO_ENABLE_OPENH264=OFF in final ELF a1b86d9f and runtime decode "
              "failure 'PS4 decode hook factory returned null'; ON variant (9092056 B prefix 8A3B...) and "
              "a29 libdg_openh264.a not adopted. Cited from p93 report; ELF not extracted locally.",
              cited_tokens={"DG_VIDEO_ENABLE_OPENH264=OFF": openh264_off})
    else:
        a.add("residual.openh264_off", "shipped ELF H.264 decode capability", "INFO",
              "p93 report token not found; cannot confirm decode backend state")

    a.add("residual.console_hardware",
          "PS4 console hardware run of final PKG (install, boot video decode, no crash)",
          "OPEN",
          "No PS4 console/hardware execution was available in this audit; p93/closure evidence is host-side "
          "(staging boot cases/closure harness) and cited_not_rerun. Hardware PASS remains PENDING.")
    a.add("residual.closure_viewport_override",
          "closure harness exercises the compiled default 1280x720 viewport",
          "OPEN",
          "closure_a44 config viewport_width/height=%sx%s while ps4_entry.cpp default render_width/render_height "
          "is 1280x720; closure therefore does not cover the compiled default viewport." % (
              (closure_a44 or {}).get("config", {}).get("viewport_width"),
              (closure_a44 or {}).get("config", {}).get("viewport_height")))
    a.add("residual.stale_repo_default_manifest",
          "repo default analysis/video/prepared_movies_manifest.json matches packaged uniform720 manifest",
          "OPEN",
          "At 5ad3c14a/main/p93 the tracked analysis/video/prepared_movies_manifest.json is sha 1df0c144 "
          "(165744 B); package ships 370f53cf (292017 B) via staging override. Rebuilds without the override "
          "would package the stale non-uniform720 manifest (resolution mismatch with what was tested).")

    # ----------------------------------------------------------- verdict/json
    counts = {"PASS": 0, "FAIL": 0, "OPEN": 0, "INFO": 0}
    for c in a.checks:
        counts[c["status"]] = counts.get(c["status"], 0) + 1
    if counts["FAIL"]:
        verdict = "FAIL"
    elif counts["OPEN"]:
        verdict = "PASS_WITH_OPEN_GAPS"
    else:
        verdict = "PASS"
    emit(args, a, resolved, original_info, rows, verdict,
         token_scans=token_scans, source_summary=ps4_hashes)
    return 1 if counts["FAIL"] else 0


def emit(args, audit, resolved, original_info, rows, verdict, **extra):
    counts = {"PASS": 0, "FAIL": 0, "OPEN": 0, "INFO": 0}
    for c in audit.checks:
        counts[c["status"]] = counts.get(c["status"], 0) + 1
    report = {
        "tool": "verify_p93_05_runtime_inputs",
        "schema": "dgps4.ps4.p93.agent15.runtime_inputs_audit.v1",
        "task": "fix05 / P93-05 helper agent-15",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict,
        "summary": {
            "verdict": verdict,
            "checks_total": len(audit.checks),
            "counts": counts,
            "open_gaps": [c["id"] for c in audit.checks if c["status"] == "OPEN"],
            "failed": [c["id"] for c in audit.checks if c["status"] == "FAIL"],
        },
        "pins": {
            "build_commit": BUILD_COMMIT,
            "p91_commit": P91_COMMIT,
            "manifest_commit": MANIFEST_COMMIT,
            "p93_tip": P93_TIP,
            "a17_tip": A17_TIP,
            "p16_commit": P16_COMMIT,
            "resolved_refs": resolved,
        },
        "original_files": original_info,
        "entry_flow_comparison": rows,
        "checks": audit.checks,
    }
    report.update(extra)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("\nVERDICT: %s  counts=%s  checks=%d" % (verdict, counts, len(audit.checks)))


if __name__ == "__main__":
    sys.exit(main())
