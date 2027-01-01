#!/usr/bin/env python3
"""fix06 PS4 gameplay-path closure check (synthetic/mock/memory adapters).

Guard against regressions of the P02-A findings (par02 helper agent-33):
synthetic / mock / in-memory gameplay fixtures must not be reachable from the
PS4 build, and the PS4 default gameplay flow must use the real recovered
EventScript runtime instead of `run_full_round_scenario()`.

Checks (all deterministic, stdlib only):

1. `cmake_ps4_define`        root CMakeLists.txt exports DG_TARGET_PS4=1 for the
                            PS4 build, disables tests on PS4, and keeps the
                            host-only fixture targets (src/playthrough,
                            dg_runtime_app, dg_gameplay_session_trace) out of
                            the PS4 build.
2. `ps4_gameplay_entry`      RuntimeEngine::Impl::launch_gameplay in
                            src/ps4_app/runtime_engine.cpp drives the recovered
                            EventScript entry (story_adapter->run_script) and
                            never calls run_full_round_scenario; the file does
                            not include gameplay/main_game_session.h.
3. `ps4_guard_scan`          every occurrence of a forbidden synthetic/mock/
                            memory-fixture identifier in PS4-compiled src/ code
                            is inside a preprocessor region that is inactive
                            when DG_TARGET_PS4=1 (e.g. `#if !defined(DG_TARGET_PS4)
                            || !DG_TARGET_PS4`). Host-only test/tool/app sources
                            excluded by CMake on PS4 are skipped (and the CMake
                            exclusion itself is asserted by check 1).
4. `elf_symbols` (optional)  when --elf <file> is given, parse the ELF64
                            .symtab and fail if any defined symbol is a
                            forbidden fixture symbol (mangled substring).

Usage:
    python tools/ps4/fix06/ps4_gameplay_path_check.py
    python tools/ps4/fix06/ps4_gameplay_path_check.py --elf out/drunken_goddess.elf
    python tools/ps4/fix06/ps4_gameplay_path_check.py --json out.json

Exit code 0 = all checks pass, 1 = violation found, 2 = usage/parse error.
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.fix06.ps4_gameplay_path_check.v1"

# Synthetic / mock / in-memory fixture identifiers that must not be active in
# the PS4 build (P02-A curated symbol categories: memory_services,
# memory_script_runner, synthetic_boot_media, mock_provider,
# synthetic_ui_builder + the host-only full-round scenario).
FORBIDDEN_TOKENS = [
    "MemoryScriptRunner",
    "MemoryProgressService",
    "MemoryPresentationService",
    "MemorySearchModeService",
    "MemoryMapNavigationService",
    "MemoryGameMenuService",
    "MemoryBootAssetSource",
    "MemoryBootSaveStore",
    "MemoryConditionProvider",
    "SyntheticBootMediaPlayer",
    "MockConditionProvider",
    "SyntheticBuilder",
    "build_synthetic_screen",
    "load_synthetic_screen",
    "run_full_round_scenario",
]

# `load_synthetic` as a member name (ScreenRuntime::load_synthetic) but not the
# longer load_synthetic_screen symbol (matched separately above).
LOAD_SYNTHETIC_RE = re.compile(r"\bload_synthetic\b")

# Sources compiled only in host-only CMake targets that are explicitly excluded
# from the PS4 build (asserted in check_cmake). Paths are repo-relative posix.
HOST_ONLY_SOURCES = [
    # src/playthrough (root CMakeLists: if(NOT DG_TARGET_PS4) add_subdirectory)
    "src/playthrough/",
    # src/gameplay/CMakeLists: if(NOT DG_TARGET_PS4) add_executable(dg_gameplay_session_trace)
    "src/gameplay/main_game_trace_main.cpp",
]

# dg_runtime_app (src/runtime/CMakeLists: if(NOT DG_TARGET_PS4 AND _dg_runtime_app_have_deps))
HOST_ONLY_RUNTIME_APP = [
    "src/runtime/app_options.cpp",
    "src/runtime/input_script.cpp",
    "src/runtime/app_assets.cpp",
    "src/runtime/app_assets.h",
    "src/runtime/app_audio.cpp",
    "src/runtime/bcs_runtime.cpp",
    "src/runtime/app_scene.cpp",
    "src/runtime/app_window.cpp",
    "src/runtime/parity_trace.cpp",
    "src/runtime/runtime_app.cpp",
    "src/runtime/app_selftest.cpp",
    "src/runtime/app_main.cpp",
]
HOST_ONLY_SOURCES += HOST_ONLY_RUNTIME_APP


def is_host_only_source(rel: str) -> bool:
    if "/tests/" in rel or rel.startswith("src/tests/"):
        return True
    for prefix in HOST_ONLY_SOURCES:
        if prefix.endswith("/"):
            if rel.startswith(prefix):
                return True
        elif rel == prefix:
            return True
    return False


def _token_re(token: str) -> re.Pattern[str]:
    return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(token) + r"(?![A-Za-z0-9_])")


TOKEN_RES = [(t, _token_re(t)) for t in FORBIDDEN_TOKENS]


def scan_source_files(repo: Path) -> list[Path]:
    files: list[Path] = []
    src = repo / "src"
    for p in sorted(src.rglob("*")):
        if p.suffix in (".h", ".hpp", ".cpp", ".cc", ".cxx"):
            files.append(p)
    return files


# ---------------------------------------------------------------------------
# Comment / string stripping (so prose or fixture names in strings are ignored)
# ---------------------------------------------------------------------------
def strip_code_line(line: str, in_block: bool) -> tuple[str, bool]:
    out: list[str] = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        nxt = line[i + 1] if i + 1 < n else ""
        if in_block:
            if ch == "*" and nxt == "/":
                in_block = False
                i += 2
                continue
            i += 1
            continue
        if ch == "/" and nxt == "/":
            break
        if ch == "/" and nxt == "*":
            in_block = True
            i += 2
            continue
        if ch == '"' or ch == "'":
            quote = ch
            i += 1
            while i < n:
                c = line[i]
                if c == "\\":
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                i += 1
            out.append(" ")
            continue
        out.append(ch)
        i += 1
    return "".join(out), in_block


# ---------------------------------------------------------------------------
# Preprocessor guard evaluation for DG_TARGET_PS4
# ---------------------------------------------------------------------------
PS4_OFF_COMPACT = {
    "!defined(DG_TARGET_PS4)||!DG_TARGET_PS4",
    "!defined(DG_TARGET_PS4)",
    "!DG_TARGET_PS4",
}
PS4_ON_COMPACT = {
    "defined(DG_TARGET_PS4)&&DG_TARGET_PS4",
    "defined(DG_TARGET_PS4)",
    "DG_TARGET_PS4",
}


def eval_ps4_condition(keyword: str, rest: str) -> bool | None:
    """True = active on PS4, False = inactive on PS4, None = unknown."""
    rest = re.sub(r"\s+", " ", rest.strip())
    if keyword == "ifdef":
        return True if rest == "DG_TARGET_PS4" else None
    if keyword == "ifndef":
        return False if rest == "DG_TARGET_PS4" else None
    if keyword == "if":
        compact = rest.replace(" ", "")
        if compact in PS4_OFF_COMPACT:
            return False
        if compact in PS4_ON_COMPACT:
            return True
        return None
    return None


class Frame:
    __slots__ = ("parent_active", "cur_active", "any_unknown")

    def __init__(self, parent_active: bool, cur_active: bool):
        self.parent_active = parent_active
        self.cur_active = cur_active
        self.any_unknown = False


def scan_guards(path: Path, rel: str) -> tuple[list[dict], int]:
    """Return (forbidden-token occurrences active on the PS4 build, lines)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    stack: list[Frame] = []
    violations: list[dict] = []
    in_block = False
    for lineno, raw in enumerate(lines, 1):
        stripped = raw.strip()
        active = stack[-1].cur_active if stack else True
        if stripped.startswith("#") and not in_block:
            m = re.match(r"#\s*(if|ifdef|ifndef|elif|else|endif)\b(.*)", stripped)
            if m:
                kw, rest = m.group(1), m.group(2)
                if kw in ("if", "ifdef", "ifndef"):
                    val = eval_ps4_condition(kw, rest)
                    if val is None:
                        stack.append(Frame(active, active))  # conservative: active
                    else:
                        stack.append(Frame(active, active and val))
                elif kw == "elif":
                    if stack:
                        fr = stack[-1]
                        val = eval_ps4_condition("if", rest)
                        if fr.any_unknown or val is None:
                            fr.any_unknown = True
                            fr.cur_active = fr.parent_active
                        else:
                            fr.cur_active = fr.parent_active and val
                elif kw == "else":
                    if stack:
                        fr = stack[-1]
                        if fr.any_unknown:
                            fr.cur_active = fr.parent_active
                        else:
                            fr.cur_active = fr.parent_active and not fr.cur_active
                elif kw == "endif":
                    if stack:
                        stack.pop()
            continue
        code, in_block = strip_code_line(raw, in_block)
        if not active or not code.strip():
            continue
        for tok, rx in TOKEN_RES:
            if rx.search(code):
                violations.append({
                    "file": rel,
                    "line": lineno,
                    "token": tok,
                    "text": stripped[:200],
                })
        if LOAD_SYNTHETIC_RE.search(code):
            violations.append({
                "file": rel,
                "line": lineno,
                "token": "load_synthetic",
                "text": stripped[:200],
            })
    return violations, len(lines)


def check_cmake(repo: Path) -> dict:
    issues: list[str] = []
    root = (repo / "CMakeLists.txt").read_text(encoding="utf-8", errors="replace")
    if "add_compile_definitions(DG_TARGET_PS4=1)" not in root:
        issues.append("root CMakeLists.txt missing add_compile_definitions(DG_TARGET_PS4=1)")
    if not re.search(r"if\(DG_TARGET_PS4\)\s*\n\s*set\(_dg_tests_default OFF\)", root):
        issues.append("root CMakeLists.txt does not disable tests under DG_TARGET_PS4")
    if not re.search(
            r"if\(NOT\s+DG_TARGET_PS4\)\s*\n(?:[^\n]*\n)*?\s*add_subdirectory\(src/playthrough\)",
            root):
        issues.append("src/playthrough (MainGameSession memory fixture) is not guarded by if(NOT DG_TARGET_PS4)")
    gameplay = (repo / "src" / "gameplay" / "CMakeLists.txt").read_text(
        encoding="utf-8", errors="replace")
    if not re.search(r"if\(NOT\s+DG_TARGET_PS4\)\s*\n\s*add_executable\(dg_gameplay_session_trace",
                     gameplay):
        issues.append("dg_gameplay_session_trace (run_full_round_scenario CLI) is not guarded by if(NOT DG_TARGET_PS4)")
    runtime = (repo / "src" / "runtime" / "CMakeLists.txt").read_text(
        encoding="utf-8", errors="replace")
    if not re.search(r"if\(NOT\s+DG_TARGET_PS4\s+AND\s+_dg_runtime_app_have_deps\)\s*\n\s*add_library\(dg_runtime_app",
                     runtime):
        issues.append("dg_runtime_app (MemoryBootAssetSource/SaveStore host shell) is not guarded by if(NOT DG_TARGET_PS4 ...)")
    ui = (repo / "src" / "ui" / "CMakeLists.txt").read_text(encoding="utf-8", errors="replace")
    if "set(DG_UI_BUILD_TESTS OFF)" not in ui:
        issues.append("src/ui/CMakeLists.txt does not disable UI tests for PS4 targets")
    return {"ok": not issues, "issues": issues}


def check_gameplay_entry(repo: Path) -> dict:
    issues: list[str] = []
    path = repo / "src" / "ps4_app" / "runtime_engine.cpp"
    text = path.read_text(encoding="utf-8", errors="replace")
    code_text, _ = strip_all_comments_and_strings(text)
    if "gameplay/main_game_session.h" in text:
        issues.append("runtime_engine.cpp includes gameplay/main_game_session.h")
    m = re.search(r"bool\s+RuntimeEngine::Impl::launch_gameplay\s*\([^)]*\)\s*\{", code_text)
    body = ""
    if not m:
        issues.append("RuntimeEngine::Impl::launch_gameplay not found in runtime_engine.cpp")
    else:
        i = m.end() - 1
        depth = 0
        j = i
        while j < len(code_text):
            if code_text[j] == "{":
                depth += 1
            elif code_text[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        body = code_text[i:j + 1]
    for tok in ("run_full_round_scenario", "MemoryScriptRunner", "MemoryProgressService",
                "MemoryPresentationService", "MemorySearchModeService",
                "MemoryMapNavigationService", "MemoryGameMenuService"):
        if tok in body:
            issues.append(f"launch_gameplay references forbidden token '{tok}'")
    if "story_adapter->run_script" not in body:
        issues.append("launch_gameplay does not drive story_adapter->run_script (real EventScript runtime)")
    # Script names live in string literals, so check the raw body as well.
    raw_m = re.search(r"bool\s+RuntimeEngine::Impl::launch_gameplay\s*\([^)]*\)\s*\{", text)
    raw_body = text[raw_m.start():raw_m.start() + len(body) + 400] if raw_m else ""
    for script in ("CS_EVENT_000_00", "CS_Battle_Start"):
        if script not in raw_body:
            issues.append(f"launch_gameplay missing recovered entry script name {script}")
    return {"ok": not issues, "issues": issues,
            "entry_scripts": ["CS_EVENT_000_00", "CS_Battle_Start"]}


def strip_all_comments_and_strings(text: str) -> tuple[str, bool]:
    out_lines = []
    in_block = False
    for line in text.splitlines():
        code, in_block = strip_code_line(line, in_block)
        out_lines.append(code)
    return "\n".join(out_lines), in_block


def check_source_guards(repo: Path) -> dict:
    violations: list[dict] = []
    files = scan_source_files(repo)
    scanned = 0
    skipped: list[str] = []
    for p in files:
        rel = p.relative_to(repo).as_posix()
        if is_host_only_source(rel):
            skipped.append(rel)
            continue
        scanned += 1
        v, _ = scan_guards(p, rel)
        violations.extend(v)
    return {
        "ok": not violations,
        "violations": violations,
        "files_scanned": scanned,
        "host_only_skipped": len(skipped),
    }


# ---------------------------------------------------------------------------
# ELF64 .symtab scan
# ---------------------------------------------------------------------------
def parse_elf64_symtab(data: bytes) -> list[str]:
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2:
        raise ValueError("not an ELF64 file")
    e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
    e_shentsize = struct.unpack_from("<H", data, 0x3A)[0]
    e_shnum = struct.unpack_from("<H", data, 0x3C)[0]
    sections = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        if off + 64 > len(data):
            break
        (sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size, sh_link,
         sh_info, sh_addralign, sh_entsize) = struct.unpack_from("<IIQQQQIIQQ", data, off)
        sections.append((sh_type, sh_offset, sh_size, sh_link, sh_entsize))
    names: list[str] = []
    for sh_type, sh_offset, sh_size, sh_link, sh_entsize in sections:
        if sh_type != 2 or sh_entsize == 0:  # SHT_SYMTAB
            continue
        if sh_link >= len(sections):
            continue
        _, str_off, str_size, _, _ = sections[sh_link]
        strtab = data[str_off:str_off + str_size]
        n = sh_size // sh_entsize
        for k in range(n):
            o = sh_offset + k * sh_entsize
            if o + 24 > len(data):
                break
            st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from(
                "<IBBHQQ", data, o)
            if st_name == 0 or st_name >= len(strtab):
                continue
            end = strtab.find(b"\x00", st_name)
            if end < 0:
                continue
            name = strtab[st_name:end].decode("utf-8", errors="replace")
            if st_shndx != 0:  # defined symbol
                names.append(name)
    return names


def elf_matches(symbols: list[str]) -> dict[str, list[str]]:
    needles = FORBIDDEN_TOKENS + ["load_synthetic"]
    hits: dict[str, list[str]] = {}
    for sym in symbols:
        for needle in needles:
            if needle in sym:
                hits.setdefault(needle, []).append(sym)
    # `load_synthetic_screen` also contains `load_synthetic`; report the longer
    # token only.
    if "load_synthetic_screen" in hits:
        hits.pop("load_synthetic", None)
    return hits


def check_elf(path: Path) -> dict:
    data = path.read_bytes()
    syms = parse_elf64_symtab(data)
    hits = elf_matches(syms)
    total = sum(len(v) for v in hits.values())
    return {
        "ok": total == 0,
        "path": str(path),
        "defined_symbols": len(syms),
        "forbidden_symbol_count": total,
        "hits": {k: sorted(set(v))[:20] for k, v in hits.items()},
    }


def run(repo: Path, elf: Path | None) -> dict:
    report = {"schema": SCHEMA, "repo": str(repo), "checks": {}}
    report["checks"]["cmake_ps4_define"] = check_cmake(repo)
    report["checks"]["ps4_gameplay_entry"] = check_gameplay_entry(repo)
    report["checks"]["ps4_guard_scan"] = check_source_guards(repo)
    if elf is not None:
        report["checks"]["elf_symbols"] = check_elf(elf)
    report["ok"] = all(c["ok"] for c in report["checks"].values())
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[3]))
    ap.add_argument("--elf", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    repo = Path(args.repo)
    elf = Path(args.elf) if args.elf else None
    try:
        report = run(repo, elf)
    except Exception as exc:  # pragma: no cover - usage/parse error
        print(f"error: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.json:
        Path(args.json).write_text(text + "\n", encoding="utf-8")
    print(f"schema={report['schema']}")
    for name, chk in report["checks"].items():
        if name == "ps4_guard_scan":
            print(f"  {name}: {'PASS' if chk['ok'] else 'FAIL'} "
                  f"files={chk['files_scanned']} host_only_skipped={chk['host_only_skipped']} "
                  f"violations={len(chk['violations'])}")
            for v in chk["violations"][:40]:
                print(f"    VIOLATION {v['file']}:{v['line']} [{v['token']}] {v['text']}")
        elif name == "elf_symbols":
            print(f"  {name}: {'PASS' if chk['ok'] else 'FAIL'} "
                  f"defined={chk['defined_symbols']} forbidden={chk['forbidden_symbol_count']}")
            for k, v in sorted(chk["hits"].items()):
                print(f"    HIT {k}: {len(v)} e.g. {v[0]}")
        else:
            print(f"  {name}: {'PASS' if chk['ok'] else 'FAIL'} {'; '.join(chk['issues'])}")
    print(f"RESULT {'PASS' if report['ok'] else 'FAIL'}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
