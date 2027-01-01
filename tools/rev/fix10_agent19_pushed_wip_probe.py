#!/usr/bin/env python3
"""fix10 agent-19 round 3: audit/review runner for the pushed owner WIP.

Targets the new surface pushed in agent-30/fix10 @ 5f5762fb on top of the
round-2 save-layer probe:
  * fresh_bcs_game_user_settings_ini_bytes() / default_bcs_game_user_settings_ini()
    (byte-exactness vs the live original GameUserSettings.ini, template shape,
    embedded machine-specific values vs recovered schema defaults);
  * directory_exists / list_directory / remove_directory (src/save/src/save_io.cpp);
  * bcs_paths_for_ps4().legacy_save_root and its relation to pre-BCS PS4 DGRS
    save files (profile/challenge/system.sav, DGRS magic, not GVAS).

It also emits a deterministic static review of the tree (fresh-template
callers, residual SaveDataVersion cap / forced-3 sites, RuntimeEngine DGRS
persistence, playthrough fresh values, stale assertions, POSIX rmdir ENOTDIR
branch) under "static_review" / "residual_blockers".

Usage:
  python -X utf8 tools/rev/fix10_agent19_pushed_wip_probe.py \
      --tree work/wt-a19-owner --live-dir work/fix10/live_orig \
      [--out-dir work/fix10/a19_pushed_probe] [--emit FILE] [--check]
      [--gate] [--strict-fixed]

--gate exits 1 when any executable probe check FAILs.
--strict-fixed additionally exits 1 while residual_blockers is non-empty
(use on a candidate claimed ready for fixed-tree acceptance).
--check re-runs and compares the JSON with --emit byte-for-byte.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

SCHEMA = "dgps4.fix10.agent19.pushed_wip_probe.v2"
GENERATOR = "tools/rev/fix10_agent19_pushed_wip_probe.py"

LIVE_INPUTS = {
    "GameData_live.sav": (2190, "29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72"),
    "GameData_live_run2.sav": (2190, "67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a"),
    "SystemData.sav": (1866, "7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0"),
    "GameUserSettings.ini": (2232, "270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d"),
}

PROBE_SOURCES = [
    "src/save/src/bcs_paths.cpp",
    "src/save/src/bcs_save.cpp",
    "src/save/src/bcs_settings_ini.cpp",
    "src/save/src/gvas.cpp",
    "src/save/src/save_io.cpp",
]
REVIEW_FILES = PROBE_SOURCES + [
    "src/save/include/dg/save/bcs_save.hpp",
    "src/save/include/dg/save/bcs_settings_ini.hpp",
    "src/save/include/dg/save/bcs_paths.hpp",
    "src/save/include/dg/save/save_io.hpp",
    "src/save/include/dg/save/gvas.hpp",
    "src/save/tests/test_bcs_save.cpp",
    "src/runtime/bcs_runtime.cpp",
    "src/runtime/bcs_runtime.h",
    "src/ps4_app/runtime_engine.cpp",
    "src/playthrough/playthrough.cpp",
]

LINE_RE = re.compile(r"^\[(PASS|FAIL)\] (\S+) : (.*)$")
SUMMARY_RE = re.compile(r"^probe summary: (\d+) PASS, (\d+) FAIL$")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_cxx(explicit: str | None) -> str:
    candidates = []
    if explicit:
        candidates.append(explicit)
    if os.environ.get("CXX"):
        candidates.append(os.environ["CXX"])
    candidates.append("C:/mingw64/bin/g++.exe")
    found = shutil.which("g++")
    if found:
        candidates.append(found)
    for c in candidates:
        if c and (pathlib.Path(c).is_file() or shutil.which(c)):
            return c
    raise SystemExit("no C++ compiler found (pass --cxx or set CXX to g++)")


def git_head(tree: pathlib.Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(tree), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=30, check=False,
        )
        if out.returncode == 0:
            return out.stdout.strip()
    except Exception:
        pass
    return None


def grep_lines(path: pathlib.Path, pattern: str) -> list[dict]:
    out = []
    if not path.is_file():
        return out
    rx = re.compile(pattern)
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if rx.search(line):
            out.append({"line": i, "text": line.strip()[:200]})
    return out


def _negative_assert_after(lines: list[str], anchor: str, within: int = 3) -> bool:
    """True when the first call site of ``anchor`` is asserted to fail.

    Uses only the first occurrence so a later negative-SDV case that reuses the
    same call (e.g. save_bcs_system_savegame(sys) with SaveDataVersion=-1) does
    not count as a stale version-cap assertion.
    """
    rx = re.compile(r"CHECK\(!\w+\.ok\(\)\)")
    for i, line in enumerate(lines):
        if anchor in line:
            return any(rx.search(nxt) for nxt in lines[i + 1:i + 1 + within])
    return False


def static_review(tree: pathlib.Path) -> tuple[dict, list[str], list[str]]:
    sr: dict = {}

    # fresh template references across src/ + tests/
    refs = []
    for root in ("src", "tests"):
        base = tree / root
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if p.suffix not in (".cpp", ".h", ".hpp", ".c"):
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                if "fresh_bcs_game_user_settings_ini_bytes" in line or "default_bcs_game_user_settings_ini" in line:
                    stripped = line.strip()
                    is_comment = stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*")
                    is_decl = stripped.endswith("();") and (
                        stripped.startswith("std::string fresh_") or stripped.startswith("Result<IniDocument> default_"))
                    is_def = stripped.startswith("std::string fresh_bcs_game_user_settings_ini_bytes() {") or \
                        stripped.startswith("Result<IniDocument> default_bcs_game_user_settings_ini() {")
                    refs.append({
                        "file": p.relative_to(tree).as_posix(),
                        "line": i,
                        "kind": "comment" if is_comment else ("decl" if is_decl else ("def" if is_def else "caller")),
                    })
    sr["fresh_template_references"] = refs
    helper_files = ("src/save/src/bcs_settings_ini.cpp", "src/save/include/dg/save/bcs_settings_ini.hpp")
    sr["fresh_template_callers"] = [
        r for r in refs if r["kind"] == "caller" and r["file"] not in helper_files
    ]

    sr["boot_store_cap_lines"] = grep_lines(
        tree / "src/runtime/bcs_runtime.cpp",
        r">\s*(?:ds::)?kCurrentBcsSaveDataVersion|host supports up to|"
        r"refuse_overwrite_newer_\s*=\s*true|refusing to overwrite newer",
    )
    sr["playthrough_fresh_lines"] = grep_lines(
        tree / "src/playthrough/playthrough.cpp",
        r"kCurrentBcsSaveDataVersion|\"en-US\"",
    )
    sr["runtime_engine_dgrs_lines"] = grep_lines(
        tree / "src/ps4_app/runtime_engine.cpp",
        r"PersistenceService|dg::persistence::|persistence/service\.hpp|"
        r"resolve_persistence_paths|dg/persistence/",
    )
    sr["runtime_engine_bcs_lines"] = grep_lines(
        tree / "src/ps4_app/runtime_engine.cpp",
        r"BcsPersistence|bcs_persistence\.h|GameData\.sav|SystemData\.sav|GameUserSettings\.ini",
    )
    sr["bcs_save_hpp_version_lines"] = grep_lines(
        tree / "src/save/include/dg/save/bcs_save.hpp",
        r"kCurrentBcsSaveDataVersion|kFreshBcs",
    )

    tbc = tree / "src/save/tests/test_bcs_save.cpp"
    stale = []
    if tbc.is_file():
        lines = tbc.read_text(encoding="utf-8", errors="replace").splitlines()
        block: list[tuple[int, str]] = []
        in_block = False
        for i, line in enumerate(lines, 1):
            if line.startswith("TEST_CASE(version_and_envelope_refusals)"):
                in_block = True
                continue
            if in_block and line.startswith("TEST_CASE("):
                break
            if in_block:
                block.append((i, line))
        block_lines = [text for _, text in block]
        anchors = [
            ("future_sdv4_refused", "load_bcs_savegame(future.bytes)"),
            ("fv4_typed_refused", "load_bcs_savegame(fv4.bytes)"),
            ("fv4_file_refused", "load_bcs_savegame_file(fv4.bytes)"),
            ("system_sdv4_save_refused", "save_bcs_system_savegame(sys)"),
        ]
        for name, anchor in anchors:
            if _negative_assert_after(block_lines, anchor):
                for lineno, text in block:
                    if anchor in text:
                        stale.append({"check": name, "line": lineno, "text": text.strip()[:200]})
                        break
        if "host supports up to" in "\n".join(block_lines):
            stale.append({"check": "host_cap_message", "line": 0, "text": "host supports up to"})
    sr["stale_test_assertion_anchor_lines"] = stale

    # POSIX rmdir ENOTDIR-as-success branch inside remove_directory
    posix_rmdir = []
    sio = tree / "src/save/src/save_io.cpp"
    if sio.is_file():
        lines = sio.read_text(encoding="utf-8", errors="replace").splitlines()
        in_rmdir = False
        for i, line in enumerate(lines, 1):
            if line.startswith("Result<void> remove_directory("):
                in_rmdir = True
            if in_rmdir and "rmdir(" in line:
                for j in range(i, min(i + 8, len(lines) + 1)):
                    if "ENOENT" in lines[j - 1] or "ENOTDIR" in lines[j - 1] or "IoError" in lines[j - 1]:
                        posix_rmdir.append({"line": j, "text": lines[j - 1].strip()[:200]})
                break
    sr["posix_rmdir_lines"] = posix_rmdir

    sr["ps4_legacy_root_line"] = grep_lines(
        tree / "src/save/src/bcs_paths.cpp",
        r"legacy_save_root = join_slash\(paths\.save_root, \"save\"\)",
    )
    sr["ps4_dgrs_default_save_root_lines"] = grep_lines(
        tree / "src/platform/paths_ps4.cpp",
        r"platformDefaultSaveRoot|pathJoin\(pathJoin\(\"/data\", appName\), \"save\"\)",
    )
    sr["ps4_dgrs_profile_relpath_lines"] = grep_lines(
        tree / "src/persistence/src/paths.cpp",
        r"root_file\(root, \"save/profile\.sav\"\)|root_file\(root, \"config/settings\.sav\"\)",
    )

    tpl = ""
    ini_cpp = tree / "src/save/src/bcs_settings_ini.cpp"
    if ini_cpp.is_file():
        text = ini_cpp.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"kFreshBcsGameUserSettingsIniLines\[\] = \{(.*?)\n\};", text, re.S)
        if m:
            lits = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))
            unesc = []
            for lit in lits:
                unesc.append(lit.replace('\\"', '"').replace("\\\\", "\\"))
            tpl = "".join(x + "\r\n" for x in unesc)
    sr["fresh_template_embedded_live_benchmark"] = (
        "LastCPUBenchmarkResult=163.497223" in tpl and "LastGPUBenchmarkResult=3.637414" in tpl
    )
    sr["fresh_template_embedded_960x720_borderless"] = "BorderlessRenderResolution=(X=960,Y=720)" in tpl
    sr["fresh_template_sha256_from_source"] = hashlib.sha256(tpl.encode("utf-8")).hexdigest() if tpl else ""

    sr["legacy_scan_documented_lines"] = grep_lines(
        tree / "src/ps4_app/bcs_persistence.cpp",
        r"child of the active root|nested layout|DGRS files under save/|"
        r"left untouched and ignored|legacy_scan\(\)",
    )

    blockers = []
    if not sr["fresh_template_callers"]:
        blockers.append("fresh_ini_template_unwired")
    if sr["boot_store_cap_lines"]:
        blockers.append("boot_store_save_dataversion_cap_or_forced_3")
    if sr["runtime_engine_dgrs_lines"] and not sr["runtime_engine_bcs_lines"]:
        blockers.append("runtime_engine_still_dgrs_persistence")
    if sr["stale_test_assertion_anchor_lines"]:
        blockers.append("stale_version_and_envelope_refusals_assertions")

    open_findings = []
    if any("ENOTDIR" in x["text"] for x in sr["posix_rmdir_lines"]):
        open_findings.append("posix_remove_directory_treats_enotdir_as_success")
    if sr["playthrough_fresh_lines"]:
        open_findings.append("playthrough_fixture_writes_legacy_3_en_US")
    if sr["fresh_template_embedded_live_benchmark"] or sr["fresh_template_embedded_960x720_borderless"]:
        open_findings.append("fresh_ini_template_embeds_live_capture_machine_values")
    if sr["ps4_legacy_root_line"] and sr["ps4_dgrs_profile_relpath_lines"]:
        if sr["legacy_scan_documented_lines"]:
            open_findings.append("ps4_legacy_nested_dgrs_scan_is_documented_noop")
        else:
            open_findings.append("ps4_legacy_root_is_dgrs_root_no_top_level_sav_or_migration")
    return sr, blockers, open_findings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tree", type=pathlib.Path, required=True)
    ap.add_argument("--live-dir", type=pathlib.Path, required=True)
    ap.add_argument("--out-dir", type=pathlib.Path, default=None)
    ap.add_argument("--cxx", default=None)
    ap.add_argument("--no-compile", action="store_true")
    ap.add_argument("--emit", type=pathlib.Path, default=None)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--strict-fixed", action="store_true")
    args = ap.parse_args(argv)

    repo_root = pathlib.Path(__file__).resolve().parents[2]
    tree = args.tree.resolve()
    probe_cpp = repo_root / "tools" / "rev" / "fix10_agent19_pushed_wip_probe.cpp"
    if not probe_cpp.is_file():
        raise SystemExit(f"probe source missing: {probe_cpp}")
    for rel in PROBE_SOURCES + ["src/save/tests/fixtures"]:
        if not (tree / rel).exists():
            raise SystemExit(f"candidate tree missing {rel}: {tree}")

    live_inputs = {}
    for name, (size, digest) in LIVE_INPUTS.items():
        p = args.live_dir / name
        if not p.is_file():
            raise SystemExit(f"missing live capture {p}")
        got = sha256_file(p)
        if p.stat().st_size != size or got != digest:
            raise SystemExit(
                f"live capture {name} mismatch: size={p.stat().st_size} sha256={got} (expected {size} {digest})")
        live_inputs[name] = {"size": size, "sha256": got}

    tree_files = {}
    for rel in REVIEW_FILES:
        p = tree / rel
        tree_files[rel] = sha256_file(p) if p.is_file() else None

    out_dir = args.out_dir or (pathlib.Path(os.environ.get("TEMP", ".")) / "fix10_agent19_pushed_wip_probe")
    out_dir.mkdir(parents=True, exist_ok=True)
    exe = out_dir / "fix10_agent19_pushed_wip_probe.exe"
    tmp_dir = out_dir / "probe_tmp"

    if not args.no_compile:
        cxx = find_cxx(args.cxx)
        cmd = [
            cxx, "-std=c++20", "-O2",
            f"-I{tree / 'src' / 'save' / 'include'}",
            f"-I{tree / 'src' / 'runtime'}",
            f"-I{tree / 'src'}",
            str(probe_cpp),
            *[str(tree / rel) for rel in PROBE_SOURCES],
            "-o", str(exe),
        ]
        comp = subprocess.run(cmd, capture_output=True, text=True, timeout=600, check=False)
        if comp.returncode != 0:
            sys.stderr.write(comp.stdout)
            sys.stderr.write(comp.stderr)
            raise SystemExit(f"probe compile failed ({cxx}, rc={comp.returncode})")
        print(f"compiled probe: {exe} ({exe.stat().st_size} B)")

    run = subprocess.run(
        [str(exe), str(args.live_dir), str(tree / "src/save/tests/fixtures"), str(tmp_dir)],
        capture_output=True, text=True, timeout=120, check=False,
    )
    checks = []
    template_path = None
    summary_pass = summary_fail = None
    for line in run.stdout.splitlines():
        line = line.rstrip("\r")
        m = LINE_RE.match(line)
        if m:
            checks.append({"id": m.group(2), "ok": m.group(1) == "PASS", "detail": m.group(3)})
            continue
        if line.startswith("template_file="):
            template_path = pathlib.Path(line.split("=", 1)[1])
            continue
        sm = SUMMARY_RE.match(line)
        if sm:
            summary_pass, summary_fail = int(sm.group(1)), int(sm.group(2))

    cpp_total = len(checks)
    live_ini = (args.live_dir / "GameUserSettings.ini").read_bytes()
    if template_path is not None and template_path.is_file():
        tpl_bytes = template_path.read_bytes()
        tpl_sha = hashlib.sha256(tpl_bytes).hexdigest()
        checks.append({
            "id": "template_bytes_equal_live_ini",
            "ok": tpl_bytes == live_ini,
            "detail": f"template_size={len(tpl_bytes)} live_size={len(live_ini)}",
        })
        checks.append({
            "id": "template_sha256_matches_live_capture",
            "ok": tpl_sha == LIVE_INPUTS["GameUserSettings.ini"][1],
            "detail": f"sha256={tpl_sha}",
        })
    else:
        checks.append({"id": "template_bytes_equal_live_ini", "ok": False, "detail": "template file missing"})
        checks.append({"id": "template_sha256_matches_live_capture", "ok": False, "detail": "template file missing"})

    passed = sum(1 for c in checks if c["ok"])
    failed = len(checks) - passed
    sr, blockers, open_findings = static_review(tree)
    result = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "tree_head": git_head(tree),
        "tree_sources": tree_files,
        "live_inputs": live_inputs,
        "probe_exit_code": run.returncode,
        "checks_total": len(checks),
        "checks_passed": passed,
        "checks_failed": failed,
        "checks": checks,
        "static_review": sr,
        "residual_blockers": blockers,
        "open_findings": open_findings,
    }
    for c in checks:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']} : {c['detail']}")
    print(f"fix10 agent19 pushed-WIP probe: {passed}/{len(checks)} checks passed")
    if run.stderr.strip():
        print("probe stderr:", run.stderr.strip())
    print("residual blockers:", ", ".join(blockers) if blockers else "(none)")
    print("open findings:", ", ".join(open_findings) if open_findings else "(none)")

    if summary_pass is None:
        raise SystemExit(f"probe produced no summary line (rc={run.returncode})")
    if summary_pass + summary_fail != cpp_total:
        raise SystemExit(
            f"probe summary mismatch: cpp={summary_pass}/{summary_fail} parsed={cpp_total}")

    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.emit is not None:
        out = args.emit if args.emit.is_absolute() else (repo_root / args.emit)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload, encoding="utf-8")
        print(f"evidence written: {out}")
    if args.check:
        if args.emit is None:
            raise SystemExit("--check requires --emit FILE")
        out = args.emit if args.emit.is_absolute() else (repo_root / args.emit)
        if not out.is_file():
            raise SystemExit(f"evidence check FAILED: missing {out}")
        if json.loads(payload) != json.loads(out.read_text(encoding="utf-8")):
            raise SystemExit(f"evidence check FAILED: {out} differs from fresh run")
        print(f"evidence check OK: {out}")
    if args.gate and failed:
        return 1
    if args.strict_fixed and blockers:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
