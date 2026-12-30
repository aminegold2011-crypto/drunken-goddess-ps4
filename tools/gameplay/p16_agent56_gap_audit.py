#!/usr/bin/env python3
"""p16 helper agent-56: deterministic residual gap and call-site audit.

Read-only companion to the conformance matrix in
``analysis/gameplay/p16_agent56_conformance_matrix.json``.  This tool never
edits files owned by other helpers; it records, at the current checkout:

  1. provenance pins (dossier / vectors / generated include / shipping exe);
  2. production call-site coverage of the recovered FAM, search and scoring
     APIs (in particular recovered FAM functions with zero production callers);
  3. clean-room ``bar::`` / ``scoring::`` call sites still on the default
     ``main_game_session`` path;
  4. residual clean-room / hypothesis / host-policy / placeholder comment
     markers across the session, search, FAM, scoring and result-UI files;
  5. known stale audit pins (agent-59 dossier pin, agent-52 generated-include
     count, agent-57 inventory baseline metadata).

Usage:
  python tools/gameplay/p16_agent56_gap_audit.py
  python tools/gameplay/p16_agent56_gap_audit.py --json-out analysis/gameplay/p16_agent56_gap_audit.json
  python tools/gameplay/p16_agent56_gap_audit.py --exe C:/dgps4-cache/original/.../PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, OrderedDict
from pathlib import Path

SCHEMA = "dgps4.p16-agent56-gap-audit.v1"

MODULE_FILES = OrderedDict(
    [
        (
            "session",
            [
                "src/gameplay/main_game_session.h",
                "src/gameplay/main_game_session.cpp",
            ],
        ),
        (
            "search",
            [
                "src/gameplay/search_runtime.h",
                "src/gameplay/search_runtime.cpp",
                "src/gameplay/search_collection.h",
                "src/gameplay/search_collection.cpp",
                "src/gameplay/search_collection_data.inc",
            ],
        ),
        (
            "fam_legacy",
            [
                "src/gameplay/fam_runtime.h",
                "src/gameplay/fam_runtime.cpp",
                "src/gameplay/fam_runtime_host.h",
                "src/gameplay/fam_runtime_host.cpp",
                "src/gameplay/fam_asset_catalog.h",
                "src/gameplay/fam_asset_catalog.cpp",
                "src/gameplay/fam_manifest.cpp",
                "src/gameplay/fam_render_bridge.h",
                "src/gameplay/fam_render_bridge.cpp",
            ],
        ),
        (
            "scoring",
            [
                "src/gameplay/scoring.h",
                "src/gameplay/scoring.cpp",
                "src/gameplay/scoring_data.inc",
            ],
        ),
        (
            "scoring_ui",
            [
                "src/scoring_ui/scoring_ui.h",
                "src/scoring_ui/scoring_ui.cpp",
            ],
        ),
    ]
)

PIN_FILES = [
    "analysis/gameplay/fam_runtime_recovered.json",
    "src/gameplay/fam_skill_runtime_data.inc",
    "src/gameplay/fam_skill_runtime.h",
    "src/gameplay/fam_skill_runtime.cpp",
    "tests/vectors/p16_agent15_fam_vectors.json",
    "analysis/gameplay/scoring_recovered.json",
    "analysis/gameplay/scoring_vectors.json",
    "analysis/gameplay/p16_agent46_c02_c09_vectors.json",
    "analysis/gameplay/p16_agent51_extra_vectors.json",
    "src/gameplay/search_collection_data.inc",
    "src/gameplay/p16_agent12_fam_levels_data.inc",
]

TAG_PATTERNS = [
    ("clean_room", re.compile(r"clean[-_ ]?room", re.I)),
    ("hypothesis", re.compile(r"hypothes", re.I)),
    ("placeholder", re.compile(r"placeholder", re.I)),
    ("host_policy", re.compile(r"host[-_ ]?(?:policy|only)|splitmix", re.I)),
    (
        "unresolved",
        re.compile(r"unresolved|not decoded|not recovered|not fully traced", re.I),
    ),
    ("reconstruction", re.compile(r"reconstruct", re.I)),
    ("assumption", re.compile(r"\bassum(?:e|ed|es|ption|ing)\b", re.I)),
    ("legacy", re.compile(r"\blegacy\b", re.I)),
    ("stub", re.compile(r"\bstub(?:bed|s)?\b", re.I)),
    ("synthetic", re.compile(r"\bsynthetic\b", re.I)),
    ("fallback", re.compile(r"\bfallback\b", re.I)),
    ("reference_policy", re.compile(r"\breference\b", re.I)),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def code_without_line_comment(line: str) -> str:
    return line.split("//", 1)[0]


def comment_slice(line: str) -> str:
    idx = line.find("//")
    if idx >= 0:
        return line[idx:]
    stripped = line.lstrip()
    if stripped.startswith("*") or stripped.startswith("/*"):
        return stripped
    return ""


def git_head(root: Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(root),
            check=True,
            capture_output=True,
            text=True,
        )
        return out.stdout.strip()
    except Exception:
        return None


def src_cpp_and_h_files(root: Path) -> list[Path]:
    paths = [p for p in (root / "src").rglob("*.cpp")] + [
        p for p in (root / "src").rglob("*.h")
    ]
    return sorted(paths, key=lambda p: p.relative_to(root).as_posix())


def scan_call_sites(
    root: Path, symbols: list[str], exclude_rels: set[str]
) -> dict[str, list[str]]:
    """Return symbol -> [relative_path:line] for non-comment call sites in src/."""
    result: dict[str, list[str]] = {s: [] for s in symbols}
    patterns = {
        s: re.compile(r"\b" + re.escape(s) + r"\s*\(") for s in symbols
    }
    for path in src_cpp_and_h_files(root):
        rel = path.relative_to(root).as_posix()
        if rel in exclude_rels:
            continue
        for lineno, line in enumerate(read_text(path).splitlines(), 1):
            code = code_without_line_comment(line)
            if not code.strip():
                continue
            for sym, pat in patterns.items():
                if pat.search(code):
                    result[sym].append(f"{rel}:{lineno}")
    return result


def recovered_fam_api(root: Path) -> dict:
    header_rel = "src/gameplay/fam_skill_runtime.h"
    header = read_text(root / header_rel)
    code = "\n".join(code_without_line_comment(l) for l in header.splitlines())
    symbols = sorted(
        set(
            re.findall(
                r"\b(fam_[a-z0-9_]+|select_fam_skill|combine_cutin_categories)\s*\(",
                code,
            )
        )
    )
    exclude = {
        "src/gameplay/fam_skill_runtime.h",
        "src/gameplay/fam_skill_runtime.cpp",
        "src/gameplay/fam_skill_runtime_data.inc",
    }
    calls = scan_call_sites(root, symbols, exclude)
    entries = []
    for sym in symbols:
        sites = calls[sym]
        entries.append(
            {
                "symbol": sym,
                "call_site_count": len(sites),
                "call_sites": sites,
            }
        )
    # Recovered gauge class methods (FamRuleGauge) referenced outside self/tests.
    gauge_refs = []
    pat_gauge = re.compile(r"\bFamRuleGauge\b")
    for path in src_cpp_and_h_files(root):
        rel = path.relative_to(root).as_posix()
        if rel in {
            "src/gameplay/fam_skill_runtime.h",
            "src/gameplay/fam_skill_runtime.cpp",
        }:
            continue
        for lineno, line in enumerate(read_text(path).splitlines(), 1):
            if pat_gauge.search(code_without_line_comment(line)):
                gauge_refs.append(f"{rel}:{lineno}")

    # Agent-12 bridge: recovered data/functions used by p16_agent12_fam_session.
    bridge_rel = "src/gameplay/p16_agent12_fam_session.cpp"
    bridge_refs: dict[str, list[str]] = {}
    if (root / bridge_rel).is_file():
        for lineno, line in enumerate(read_text(root / bridge_rel).splitlines(), 1):
            code_line = code_without_line_comment(line)
            for m in re.finditer(r"\bfam::([A-Za-z_][A-Za-z0-9_]*)", code_line):
                bridge_refs.setdefault(m.group(1), []).append(f"{bridge_rel}:{lineno}")

    # Session default-path call sites of the agent-12 recovered FAM bridge.
    session_rel = "src/gameplay/main_game_session.cpp"
    bridge_calls: dict[str, list[int]] = {}
    if (root / session_rel).is_file():
        for lineno, line in enumerate(read_text(root / session_rel).splitlines(), 1):
            for m in re.finditer(
                r"\bfam_session::([A-Za-z_][A-Za-z0-9_]*)\s*\(",
                code_without_line_comment(line),
            ):
                bridge_calls.setdefault(m.group(1), []).append(lineno)

    zero_callers = sorted(
        e["symbol"] for e in entries if e["call_site_count"] == 0
    )
    return {
        "header": header_rel,
        "symbol_count": len(symbols),
        "symbols": entries,
        "zero_production_callers": zero_callers,
        "zero_production_caller_count": len(zero_callers),
        "gauge_class_refs_outside_self": gauge_refs,
        "agent12_bridge_recovered_refs": [
            {"symbol": k, "refs": v} for k, v in sorted(bridge_refs.items())
        ],
        "main_game_session_bridge_calls": [
            {"function": k, "lines": v} for k, v in sorted(bridge_calls.items())
        ],
    }


def search_native_api(root: Path) -> dict:
    header_rel = "src/gameplay/search_collection.h"
    header = read_text(root / header_rel)
    code = "\n".join(code_without_line_comment(l) for l in header.splitlines())
    symbols = sorted(set(re.findall(r"\b(native_[a-z0-9_]+)\s*\(", code)))
    all_calls = scan_call_sites(root, symbols, set())
    entries = []
    for sym in symbols:
        sites = all_calls[sym]
        external = [
            s
            for s in sites
            if not s.startswith("src/gameplay/search_collection.h:")
            and not s.startswith("src/gameplay/search_collection.cpp:")
        ]
        internal = [s for s in sites if s not in external]
        entries.append(
            {
                "symbol": sym,
                "external_call_sites": external,
                "internal_call_site_count": len(internal),
            }
        )
    return {"header": header_rel, "symbols": entries}


def session_call_sites(root: Path) -> dict:
    rel = "src/gameplay/main_game_session.cpp"
    text = read_text(root / rel)
    result: dict[str, dict[str, list[int]]] = {
        "bar": {},
        "scoring": {},
        "fam_session": {},
    }
    for lineno, line in enumerate(text.splitlines(), 1):
        code = code_without_line_comment(line)
        for ns in result:
            for m in re.finditer(
                r"\b" + ns + r"::([A-Za-z_][A-Za-z0-9_]*)\s*\(", code
            ):
                result[ns].setdefault(m.group(1), []).append(lineno)
    includes = []
    for hrel in ("src/gameplay/main_game_session.h", rel):
        for lineno, line in enumerate(read_text(root / hrel).splitlines(), 1):
            if re.match(r"\s*#include\s+[\"<]gameplay/(bar_rules|scoring)", line):
                includes.append(f"{hrel}:{lineno}: {line.strip()}")
    return {
        "file": rel,
        "bar_call_sites": [
            {"function": k, "lines": v} for k, v in sorted(result["bar"].items())
        ],
        "scoring_call_sites": [
            {"function": k, "lines": v} for k, v in sorted(result["scoring"].items())
        ],
        "fam_session_call_sites": [
            {"function": k, "lines": v}
            for k, v in sorted(result["fam_session"].items())
        ],
        "clean_room_header_includes": includes,
    }


def scoring_recovered_integration(root: Path) -> dict:
    files = [
        "src/gameplay/scoring.cpp",
        "src/gameplay/scoring.h",
        "src/scoring_ui/scoring_ui.cpp",
        "src/scoring_ui/scoring_ui.h",
    ]
    refs: dict[str, dict[str, list[int]]] = {}
    for rel in files:
        path = root / rel
        if not path.is_file():
            continue
        per_file: dict[str, list[int]] = {}
        for lineno, line in enumerate(read_text(path).splitlines(), 1):
            code = code_without_line_comment(line)
            for m in re.finditer(
                r"\brecovered::([A-Za-z_][A-Za-z0-9_]*)\s*\(", code
            ):
                per_file.setdefault(m.group(1), []).append(lineno)
        refs[rel] = per_file
    return {
        "recovered_call_sites_by_file": [
            {
                "file": rel,
                "functions": [
                    {"function": k, "lines": v}
                    for k, v in sorted(per_file.items())
                ],
            }
            for rel, per_file in refs.items()
        ]
    }


def residual_markers(root: Path) -> dict:
    markers = []
    by_file: Counter[str] = Counter()
    by_module: Counter[str] = Counter()
    by_tag: Counter[str] = Counter()
    for module, rels in MODULE_FILES.items():
        for rel in rels:
            path = root / rel
            if not path.is_file():
                continue
            for lineno, line in enumerate(read_text(path).splitlines(), 1):
                comment = comment_slice(line)
                if not comment:
                    continue
                tags = [name for name, pat in TAG_PATTERNS if pat.search(comment)]
                if not tags:
                    continue
                markers.append(
                    {
                        "module": module,
                        "file": rel,
                        "line": lineno,
                        "tags": tags,
                        "text": comment.strip()[:240],
                    }
                )
                by_file[rel] += 1
                by_module[module] += 1
                for tag in tags:
                    by_tag[tag] += 1
    return {
        "scope": "comment-only markers; see tools/gameplay/p16_agent57_cleanroom_audit.py --json for code anchors",
        "marker_count": len(markers),
        "by_module": dict(sorted(by_module.items())),
        "by_tag": dict(sorted(by_tag.items())),
        "by_file": dict(sorted(by_file.items())),
        "markers": markers,
    }


def stale_audits(root: Path) -> dict:
    # agent-59 dossier pin: expected constant in tool vs actual file hash.
    a59_rel = "tools/gameplay/p16_agent59_fam_data_audit.py"
    expected59 = None
    if (root / a59_rel).is_file():
        m = re.search(
            r'DOSSIER_SHA256\s*=\s*"([0-9a-f]{64})"', read_text(root / a59_rel)
        )
        if m:
            expected59 = m.group(1)
    dossier_rel = "analysis/gameplay/fam_runtime_recovered.json"
    actual59 = sha256_file(root / dossier_rel)
    dossier_bytes = (root / dossier_rel).stat().st_size

    # agent-52 literal audit: test expectations vs actual *_data.inc glob.
    a52_test_rel = "tests/gameplay/test_p16_agent52_generated_data_literals.py"
    expected52: list[int] = []
    if (root / a52_test_rel).is_file():
        t = read_text(root / a52_test_rel)
        expected52 = sorted(
            set(int(x) for x in re.findall(r'summary"\]\["files"\],\s*(\d+)', t))
            | set(int(x) for x in re.findall(r"PASS files=(\d+)", t))
        )
    actual_files = sorted(
        p.relative_to(root).as_posix()
        for p in (root / "src/gameplay").glob("*_data.inc")
    )

    # agent-57 clean-room inventory baseline metadata (drift checked by --diff).
    a57_rel = "analysis/gameplay/p16_agent57_cleanroom_inventory.json"
    a57_baseline = None
    a57_sha = None
    if (root / a57_rel).is_file():
        a57_sha = sha256_file(root / a57_rel)
        inv = json.loads(read_text(root / a57_rel))
        a57_baseline = inv.get("baseline")
        if isinstance(a57_baseline, dict):
            a57_baseline = {
                k: a57_baseline[k]
                for k in sorted(a57_baseline)
                if k in ("commit", "head", "sha", "description")
            }

    return {
        "agent59_dossier_pin": {
            "tool": a59_rel,
            "expected_sha256": expected59,
            "actual_sha256": actual59,
            "actual_bytes": dossier_bytes,
            "match": expected59 == actual59,
        },
        "agent52_generated_include_count": {
            "test": a52_test_rel,
            "expected_files": expected52,
            "actual_count": len(actual_files),
            "actual_files": actual_files,
            "match": expected52 == [len(actual_files)],
        },
        "agent57_inventory": {
            "inventory": a57_rel,
            "inventory_sha256": a57_sha,
            "baseline": a57_baseline,
            "drift_check_command": "python tools/gameplay/p16_agent57_cleanroom_audit.py --diff",
        },
    }


def build_report(root: Path, exe: Path | None) -> dict:
    pins = []
    for rel in PIN_FILES:
        path = root / rel
        if path.is_file():
            pins.append(
                {
                    "path": rel,
                    "exists": True,
                    "bytes": path.stat().st_size,
                    "sha256": sha256_file(path),
                }
            )
        else:
            pins.append({"path": rel, "exists": False})
    exe_pin = None
    if exe is not None and exe.is_file():
        exe_pin = {
            "path": "original_cache/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "bytes": exe.stat().st_size,
            "sha256": sha256_file(exe),
        }

    fam_api = recovered_fam_api(root)
    search_api = search_native_api(root)
    session = session_call_sites(root)
    scoring = scoring_recovered_integration(root)
    markers = residual_markers(root)
    stale = stale_audits(root)

    summary = {
        "head": git_head(root),
        "fam_recovered_symbol_count": fam_api["symbol_count"],
        "fam_zero_production_caller_count": fam_api["zero_production_caller_count"],
        "main_game_session_bar_call_functions": len(session["bar_call_sites"]),
        "main_game_session_scoring_call_functions": len(
            session["scoring_call_sites"]
        ),
        "main_game_session_fam_bridge_functions": len(
            session["fam_session_call_sites"]
        ),
        "residual_marker_count": markers["marker_count"],
        "stale_agent59_dossier_pin": not stale["agent59_dossier_pin"]["match"],
        "stale_agent52_file_count": not stale["agent52_generated_include_count"][
            "match"
        ],
    }

    return {
        "schema": SCHEMA,
        "generator": "tools/gameplay/p16_agent56_gap_audit.py",
        "summary": summary,
        "pins": pins,
        "exe_pin": exe_pin,
        "recovered_fam_api": fam_api,
        "search_native_api": search_api,
        "main_game_session": session,
        "scoring_recovered_integration": scoring,
        "stale_audits": stale,
        "residual_markers": markers,
    }


def print_summary(report: dict, out_path: str | None) -> None:
    s = report["summary"]
    print("p16 agent-56 gap audit")
    print(f"  head: {s['head']}")
    print(
        "  recovered FAM API: "
        f"{s['fam_recovered_symbol_count']} symbols, "
        f"{s['fam_zero_production_caller_count']} with zero production callers"
    )
    for entry in report["recovered_fam_api"]["symbols"]:
        if entry["call_site_count"] == 0:
            print(f"    zero-caller: {entry['symbol']}")
    print(
        "  main_game_session calls: "
        f"bar::={s['main_game_session_bar_call_functions']} functions, "
        f"scoring::={s['main_game_session_scoring_call_functions']} functions, "
        f"fam_session::={s['main_game_session_fam_bridge_functions']} functions"
    )
    print(
        "  residual markers: "
        f"{s['residual_marker_count']} "
        f"{json.dumps(report['residual_markers']['by_module'], sort_keys=True)}"
    )
    a59 = report["stale_audits"]["agent59_dossier_pin"]
    print(
        "  agent59 dossier pin: "
        f"{'MATCH' if a59['match'] else 'STALE'} "
        f"expected={a59['expected_sha256']} actual={a59['actual_sha256']}"
    )
    a52 = report["stale_audits"]["agent52_generated_include_count"]
    print(
        "  agent52 generated include count: "
        f"expected={a52['expected_files']} actual={a52['actual_count']} "
        f"match={a52['match']}"
    )
    if report["exe_pin"]:
        print(
            "  exe: "
            f"bytes={report['exe_pin']['bytes']} "
            f"sha256={report['exe_pin']['sha256']}"
        )
    if out_path:
        print(f"  wrote {out_path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[2]),
        help="repository root (default: derived from script path)",
    )
    parser.add_argument(
        "--exe",
        default=None,
        help="optional shipping exe path for provenance pin",
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help="write the audit JSON to this path (relative to cwd or absolute)",
    )
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    exe = Path(args.exe) if args.exe else None
    report = build_report(root, exe)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(report, indent=1, sort_keys=False) + "\n",
            encoding="utf-8",
        )
    print_summary(report, args.json_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
