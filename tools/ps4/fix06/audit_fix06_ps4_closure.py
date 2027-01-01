#!/usr/bin/env python3
"""fix06 PS4 closure / no-mock audit (agent-59 helper).

Independent, fail-closed audit of the PS4 gameplay path for Drunken Goddess
Reflux.  It answers four questions with reproducible evidence:

  1. CMake closure: for a DG_TARGET_PS4=ON configure, which targets/sources are
     linked into the `drunken_goddess` executable?  The host-only fixtures
     `dg_boot_harness`, `dg_boot_harness_cli` and `dg_scoring_ui` must stay
     outside that link closure (defined for host, or explicitly gated out with
     e.g. `if(NOT DG_TARGET_PS4)`), and no `src/boot_harness/` or
     `src/scoring_ui/` source may enter it.
  2. Default PS4 gameplay path: `src/ps4_app/ps4_entry.cpp` must leave
     `enable_gameplay = true`, and the active (DG_TARGET_PS4=1 preprocessed)
     `RuntimeEngine::Impl::launch_gameplay` body must not call
     `run_full_round_scenario` / `Memory*Service` / `MemoryScriptRunner` /
     synthetic/mock fixtures, and must wire at least one real recovered service
     (story/event runtime, search runtime, persistence, ...).
  3. Active PS4 source scan: every `.cpp` that is part of the CMake PS4 closure
     is preprocessed for `DG_TARGET_PS4=1` (comments/strings stripped) and must
     not contain active references to the blocking mock/memory/synthetic
     identifiers.
  4. ELF symbol audit: the built PS4 ELF `.symtab` must contain no defined or
     undefined symbols in the blocking categories (MemoryScriptRunner,
     Memory*Service, SyntheticBootMediaPlayer, MemoryBoot* fixtures,
     Mock*Provider, run_full_round_scenario, build/load_synthetic_screen,
     SyntheticBuilder), and no boot_harness / scoring_ui namespace symbols.
     Legitimate names such as MemoryAudioStream, MemoryCueAssetProvider,
     MemoryCategory, Ps4OrbisDirectMemoryAllocator or libc++'s
     SyntheticTemplateParamName are NOT flagged.

This is the agent-59 independent gate requested by the fix06 owner; it is
intentionally separate from the owner's own tests so it can be run against any
candidate branch/worktree:

    python tools/ps4/fix06/audit_fix06_ps4_closure.py \
        --tree <repo> --elf <built ELF> [--build-dir <cmake-build>] \
        [--json-out out.json] [--md-out out.md]

Exit code 0 = PASS, 1 = FAIL (any violation), 2 = usage/IO error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

TOOL_VERSION = "fix06-agent59-audit-v3"

# ---------------------------------------------------------------------------
# Blocking symbol / identifier definitions
# ---------------------------------------------------------------------------
BLOCKING_CATEGORIES: list[tuple[str, str]] = [
    ("memory_script_runner", r"MemoryScriptRunner"),
    (
        "memory_services",
        r"Memory(?:Progress|Presentation|SearchMode|MapNavigation|GameMenu)Service",
    ),
    ("synthetic_boot_media", r"SyntheticBootMediaPlayer"),
    ("memory_boot_fixtures", r"MemoryBoot(?:AssetSource|SaveStore)"),
    ("mock_provider", r"Mock\w*Provider"),
    ("run_full_round_scenario", r"run_full_round_scenario"),
    (
        "synthetic_screen",
        r"build_synthetic_screen|SyntheticBuilder|load_synthetic_screen"
        r"|ScreenRuntime\d*load_synthetic",
    ),
]

# Namespace prefixes (_ZN2dg<len><ns>...) that must never appear in the PS4 ELF.
HOST_ONLY_NAMESPACES: list[tuple[str, str]] = [
    ("boot_harness", r"_ZN2dg12boot_harness"),
    ("scoring_ui", r"_ZN2dg10scoring_ui"),
]

HOST_ONLY_REQUIRED_TARGETS = (
    "dg_boot_harness",
    "dg_boot_harness_cli",
    "dg_scoring_ui",
)

HOST_ONLY_SOURCE_PREFIXES = ("src/boot_harness/", "src/scoring_ui/")

# Identifiers that must not be active in the PS4 closure sources / launch path.
BLOCKING_IDENTIFIER_RE = re.compile(
    r"\b(?:"
    r"MemoryScriptRunner"
    r"|Memory(?:Progress|Presentation|SearchMode|MapNavigation|GameMenu)Service"
    r"|MemoryBoot(?:AssetSource|SaveStore)"
    r"|SyntheticBootMediaPlayer"
    r"|SyntheticBoot\w*"
    r"|Mock\w*Provider"
    r"|run_full_round_scenario"
    r"|build_synthetic_screen"
    r"|load_synthetic_screen"
    r"|SyntheticBuilder"
    r")\b"
)

# Real recovered services runtime_engine.cpp already holds after initialize().
REAL_SERVICE_MARKERS_RE = re.compile(
    r"\b(?:"
    r"story_state|story_adapter|script_vm|event_router|seq_builder|"
    r"story_bundle|event_runtime|search_runtime|persistence|"
    r"real_[a-z_]+|Real[A-Z]\w*|MainGameSession|main_game_session|"
    r"start_main_game|launch_main_game|run_real_gameplay|"
    r"script_runner|ScriptRunner|ProgressService|PresentationService|"
    r"SearchModeService|MapNavigationService|GameMenuService"
    r")\b"
)

DEFAULT_PS4_DEFINES: dict[str, str] = {
    "DG_TARGET_PS4": "1",
    "__PS4__": "1",
    "__ORBIS__": "1",
    "__OPENORBIS__": "1",
    "__cplusplus": "202002L",
    "DG_RENDER_PS4_GNM": "0",
    "DG_VIDEO_ENABLE_OPENH264": "0",
    "DG_VIDEO_ENABLE_FFMPEG": "0",
    "DG_VIDEO_PS4_ORBIS": "1",
}


# ---------------------------------------------------------------------------
# ELF64 symbol parsing
# ---------------------------------------------------------------------------
def parse_elf64_symbols(data: bytes) -> list[dict]:
    """Return symbols from an ELF64 little-endian file's SHT_SYMTAB."""
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError("not an ELF file (bad magic)")
    if data[4] != 2:
        raise ValueError("not an ELF64 file (EI_CLASS=%d)" % data[4])
    if data[5] != 1:
        raise ValueError("not a little-endian ELF (EI_DATA=%d)" % data[5])
    (e_shoff,) = struct.unpack_from("<Q", data, 0x28)
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 0x3A)
    if e_shoff == 0 or e_shnum == 0 or e_shentsize < 64:
        raise ValueError("ELF has no section table")
    if e_shoff + e_shentsize * e_shnum > len(data):
        raise ValueError("ELF section table out of bounds")
    sections = []
    for i in range(e_shnum):
        base = e_shoff + i * e_shentsize
        (
            sh_name,
            sh_type,
            sh_flags,
            sh_addr,
            sh_offset,
            sh_size,
            sh_link,
            sh_info,
            sh_addralign,
            sh_entsize,
        ) = struct.unpack_from("<IIQQQQIIQQ", data, base)
        sections.append(
            {
                "index": i,
                "name_off": sh_name,
                "type": sh_type,
                "offset": sh_offset,
                "size": sh_size,
                "link": sh_link,
                "entsize": sh_entsize,
            }
        )
    symbols: list[dict] = []
    for sec in sections:
        if sec["type"] != 2:  # SHT_SYMTAB
            continue
        st = sections[sec["link"]] if 0 <= sec["link"] < len(sections) else None
        if st is None:
            raise ValueError("symtab sh_link %d out of range" % sec["link"])
        strtab = data[st["offset"]: st["offset"] + st["size"]]
        entsize = sec["entsize"] or 24
        count = sec["size"] // entsize
        for j in range(count):
            off = sec["offset"] + j * entsize
            if off + 24 > len(data):
                raise ValueError("symtab entry out of bounds")
            st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from(
                "<IBBHQQ", data, off
            )
            if st_name >= len(strtab):
                name = ""
            else:
                end = strtab.find(b"\x00", st_name)
                if end < 0:
                    end = len(strtab)
                name = strtab[st_name:end].decode("utf-8", errors="replace")
            if not name:
                continue
            symbols.append(
                {
                    "name": name,
                    "bind": st_info >> 4,
                    "type": st_info & 0xF,
                    "shndx": st_shndx,
                    "defined": st_shndx != 0,
                    "value": st_value,
                    "size": st_size,
                }
            )
    return symbols


def audit_elf_symbols(symbols: list[dict]) -> dict:
    """Classify ELF symbols against the fix06 blocking categories."""
    blocking: dict[str, dict] = {
        name: {"count": 0, "defined": 0, "undefined": 0, "examples": []}
        for name, _ in BLOCKING_CATEGORIES
    }
    total_blocking = 0
    host_only_ns: dict[str, list[str]] = {name: [] for name, _ in HOST_ONLY_NAMESPACES}
    compiled_patterns = [(n, re.compile(p)) for n, p in BLOCKING_CATEGORIES]
    ns_patterns = [(n, re.compile(p)) for n, p in HOST_ONLY_NAMESPACES]
    for sym in symbols:
        name = sym["name"]
        for cat, rx in compiled_patterns:
            if rx.search(name):
                row = blocking[cat]
                row["count"] += 1
                if sym["defined"]:
                    row["defined"] += 1
                else:
                    row["undefined"] += 1
                if len(row["examples"]) < 5:
                    row["examples"].append(name)
                total_blocking += 1
                break
        for ns, rx in ns_patterns:
            if rx.search(name):
                host_only_ns[ns].append(name)
    violations: list[str] = []
    if not symbols:
        violations.append(
            "ELF has no .symtab symbols (stripped or missing symtab); "
            "cannot verify closure fail-closed"
        )
    else:
        has_entry = any(
            s["defined"] and s["name"] in ("main", "_start") for s in symbols
        )
        if not has_entry:
            violations.append(
                "ELF defines neither main nor _start (wrong or stripped binary)"
            )
        has_launch = any(
            s["defined"] and "launch_gameplay" in s["name"] for s in symbols
        )
        if not has_launch:
            violations.append(
                "ELF defines no RuntimeEngine launch_gameplay symbol "
                "(wrong/stripped binary or non-PS4 runtime)"
            )
    for cat, row in blocking.items():
        if row["count"]:
            violations.append(
                "%d blocking %s symbol(s) in PS4 ELF (defined=%d undefined=%d)"
                % (row["count"], cat, row["defined"], row["undefined"])
            )
    for ns, names in host_only_ns.items():
        if names:
            violations.append(
                "%d host-only %s namespace symbol(s) in PS4 ELF (e.g. %s)"
                % (len(names), ns, names[0])
            )
    return {
        "pass": not violations,
        "violations": violations,
        "total_symbols": len(symbols),
        "total_blocking": total_blocking,
        "categories": blocking,
        "host_only_namespaces": {
            ns: {"count": len(names), "examples": names[:5]}
            for ns, names in host_only_ns.items()
        },
    }


# ---------------------------------------------------------------------------
# Minimal CMake interpreter for the PS4 link closure
# ---------------------------------------------------------------------------
class CmakeGraph:
    """Small CMake source interpreter sufficient for the DG link closure.

    It evaluates `if`/`elseif`/`else`/`endif`, `foreach`/`endforeach`,
    `function`/`endfunction`, `macro`/`endmacro`, `set`, `option`, `list`,
    `add_subdirectory`, `add_library`, `add_executable`, `target_sources` and
    `target_link_libraries` with DG_TARGET_PS4=ON / DG_BUILD_TESTS=OFF.
    Anything else is ignored (no commands/install/compile flags needed).
    """

    def __init__(self, tree: Path):
        self.tree = Path(tree).resolve()
        self.vars: dict[str, str] = {
            "CMAKE_SYSTEM_NAME": "Orbis",
            "CMAKE_SYSTEM_PROCESSOR": "x86_64",
            "CMAKE_HOST_WIN32": "ON",
            "WIN32": "ON",
            "CMAKE_SOURCE_DIR": str(self.tree).replace("\\", "/"),
            "CMAKE_BINARY_DIR": str(self.tree / "build").replace("\\", "/"),
            "PROJECT_VERSION": "0.1.0",
            "PROJECT_VERSION_MAJOR": "0",
            "PROJECT_VERSION_MINOR": "1",
            "PROJECT_VERSION_PATCH": "0",
            "DG_TARGET_PS4": "ON",
            "DG_BUILD_TESTS": "OFF",
            "DG_RENDER_PS4_GNM": "OFF",
            "DG_VIDEO_ENABLE_OPENH264": "OFF",
            "DG_VIDEO_ENABLE_FFMPEG": "OFF",
            "DG_VIDEO_PS4_ORBIS": "ON",
            "CMAKE_CROSSCOMPILING": "ON",
        }
        self.targets: dict[str, dict] = {}
        self.aliases: dict[str, str] = {}
        self.excluded: dict[str, str] = {}
        self.functions: dict[str, tuple[list[str], list[tuple[str, list[str]]]]] = {}
        self.cmake_files: list[str] = []
        self._visited: set[Path] = set()
        self._depth = 0

    # ---- tokenizer -------------------------------------------------------
    @staticmethod
    def _strip_comments(text: str) -> str:
        out: list[str] = []
        i, n = 0, len(text)
        in_str = False
        while i < n:
            c = text[i]
            if in_str:
                out.append(c)
                if c == "\\" and i + 1 < n:
                    out.append(text[i + 1])
                    i += 2
                    continue
                if c == '"':
                    in_str = False
                i += 1
                continue
            if c == '"':
                in_str = True
                out.append(c)
                i += 1
                continue
            if c == "#":
                # CMake bracket comment #[=[ ... ]=] not used in this repo.
                while i < n and text[i] != "\n":
                    i += 1
                continue
            out.append(c)
            i += 1
        return "".join(out)

    @classmethod
    def _parse_commands(cls, text: str) -> list[tuple[str, list[str]]]:
        text = cls._strip_comments(text)
        cmds: list[tuple[str, list[str]]] = []
        i, n = 0, len(text)
        while i < n:
            while i < n and text[i] in " \t\r\n;":
                i += 1
            if i >= n:
                break
            m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", text[i:])
            if not m:
                i += 1
                continue
            name = m.group(0)
            i += len(name)
            while i < n and text[i] in " \t\r\n":
                i += 1
            if i >= n or text[i] != "(":
                continue
            i += 1
            depth = 1
            args: list[str] = []
            buf: list[str] = []
            while i < n and depth > 0:
                c = text[i]
                if c == '"':
                    i += 1
                    while i < n and text[i] != '"':
                        if text[i] == "\\" and i + 1 < n:
                            buf.append(text[i + 1])
                            i += 2
                            continue
                        buf.append(text[i])
                        i += 1
                    i += 1  # closing quote
                    continue
                if c == "(":
                    depth += 1
                    if depth == 1:
                        i += 1
                        continue
                    buf.append(c)
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        if buf:
                            args.append("".join(buf))
                            buf = []
                        break
                    buf.append(c)
                elif c in " \t\r\n":
                    if buf:
                        args.append("".join(buf))
                        buf = []
                else:
                    buf.append(c)
                i += 1
            if buf:
                args.append("".join(buf))
            cmds.append((name.lower(), args))
        return cmds

    # ---- expansion -------------------------------------------------------
    def _expand(self, tok: str) -> str:
        def repl(m: re.Match) -> str:
            name = m.group(1) or m.group(2)
            if m.group(1) is not None and name.startswith("ENV{"):
                return ""
            return self.vars.get(name, "")

        out = re.sub(r"\$\{([A-Za-z0-9_./+\-]+)\}|\$ENV\{([^}]*)\}", repl, tok)
        return out

    def _expand_args(self, args: list[str]) -> list[str]:
        out: list[str] = []
        for a in args:
            v = self._expand(a)
            if v == "":
                if "${" not in a:
                    out.append(v)
                continue
            # CMake variables hold ';'-separated lists: expanding
            # ${DG_X_SOURCES} into add_library/target_sources yields one
            # argument per list element, not one semicolon-joined path.
            for part in v.split(";"):
                if part != "":
                    out.append(part)
        return out

    def _list_expand(self, args: list[str]) -> list[str]:
        out: list[str] = []
        for a in args:
            for part in a.split(";"):
                if part != "":
                    out.append(part)
        return out

    # ---- condition evaluation -------------------------------------------
    def _split_condition(self, args: list[str]) -> list[str]:
        # tokens may contain parenthesised subexpressions glued to operands
        toks: list[str] = []
        for a in args:
            s = a
            while s.startswith("("):
                toks.append("(")
                s = s[1:]
            trailing = []
            while s.endswith(")") and s:
                trailing.append(")")
                s = s[:-1]
            if s:
                toks.append(s)
            toks.extend(trailing)
        return toks

    def _is_truthy(self, value: str) -> bool:
        v = value.strip().upper()
        if v in ("", "0", "OFF", "NO", "FALSE", "N", "IGNORE", "NOTFOUND"):
            return False
        if v.endswith("-NOTFOUND"):
            return False
        return True

    def eval_condition(self, args: list[str]) -> bool:
        toks = self._split_condition(self._expand_args(args))
        pos = 0

        def peek() -> str | None:
            return toks[pos] if pos < len(toks) else None

        def parse_or() -> bool:
            nonlocal pos
            val = parse_and()
            while peek() is not None and peek().upper() == "OR":
                pos += 1
                rhs = parse_and()
                val = val or rhs
            return val

        def parse_and() -> bool:
            nonlocal pos
            val = parse_not()
            while peek() is not None and peek().upper() == "AND":
                pos += 1
                rhs = parse_not()
                val = val and rhs
            return val

        def parse_not() -> bool:
            nonlocal pos
            if peek() is not None and peek().upper() == "NOT":
                pos += 1
                return not parse_not()
            return parse_primary()

        def parse_primary() -> bool:
            nonlocal pos
            tok = peek()
            if tok is None:
                return False
            if tok == "(":
                pos += 1
                val = parse_or()
                if peek() == ")":
                    pos += 1
                return val
            up = tok.upper()
            if up == "TARGET":
                pos += 1
                name = peek() or ""
                pos += 1
                return name in self.targets or name in self.aliases
            if up == "DEFINED":
                pos += 1
                name = peek() or ""
                pos += 1
                return name in self.vars
            if up == "EXISTS":
                pos += 1
                p = peek() or ""
                pos += 1
                cand = Path(p)
                if not cand.is_absolute():
                    cand = self.tree / cand
                return cand.exists()
            # binary comparison
            if pos + 2 < len(toks) and toks[pos + 1].upper() in (
                "STREQUAL",
                "STRLESS",
                "STRGREATER",
                "MATCHES",
                "EQUAL",
                "LESS",
                "GREATER",
                "LESS_EQUAL",
                "GREATER_EQUAL",
                "VERSION_EQUAL",
                "VERSION_LESS",
                "VERSION_GREATER",
            ):
                lhs, op, rhs = toks[pos], toks[pos + 1].upper(), toks[pos + 2]
                pos += 3
                return self._compare(lhs, op, rhs)
            pos += 1
            # variable dereference semantics: bare name that is a defined var
            if tok in self.vars:
                return self._is_truthy(self.vars[tok])
            # literal constants
            return self._is_truthy(tok)

        result = parse_or()
        return result

    @staticmethod
    def _compare(lhs: str, op: str, rhs: str) -> bool:
        if op == "STREQUAL":
            return lhs == rhs
        if op == "STRLESS":
            return lhs < rhs
        if op == "STRGREATER":
            return lhs > rhs
        if op == "MATCHES":
            try:
                return re.search(rhs, lhs) is not None
            except re.error:
                return False
        try:
            a, b = float(lhs), float(rhs)
        except ValueError:
            return False
        return {
            "EQUAL": a == b,
            "LESS": a < b,
            "GREATER": a > b,
            "LESS_EQUAL": a <= b,
            "GREATER_EQUAL": a >= b,
            "VERSION_EQUAL": a == b,
            "VERSION_LESS": a < b,
            "VERSION_GREATER": a > b,
        }.get(op, False)

    # ---- command interpreter --------------------------------------------
    def _record_excluded(
        self, cmds: list[tuple[str, list[str]]], rel: str, source_dir: Path | None = None
    ) -> None:
        """Record add_library/add_executable targets inside a skipped branch.

        A skipped `add_subdirectory(dir)` may define the host-only targets, so
        its CMakeLists.txt is parsed purely to collect target declarations
        (every target under it is excluded for the PS4 configure).
        """
        for name, args in cmds:
            if name in ("add_library", "add_executable") and args:
                if name == "add_library" and len(args) > 1 and args[1] == "ALIAS":
                    continue
                tname = self._expand(args[0])
                if tname and "$" not in tname:
                    self.excluded.setdefault(tname, rel)
                continue
            if name == "add_subdirectory" and source_dir is not None:
                sub_args = self._expand_args(args)
                if not sub_args:
                    continue
                sub_dir = Path(sub_args[0])
                if not sub_dir.is_absolute():
                    sub_dir = source_dir / sub_dir
                sub_dir = sub_dir.resolve()
                cm = sub_dir / "CMakeLists.txt"
                if not cm.exists():
                    continue
                try:
                    sub_rel = cm.relative_to(self.tree).as_posix()
                except ValueError:
                    sub_rel = cm.as_posix()
                try:
                    sub_cmds = self._parse_commands(
                        cm.read_text(encoding="utf-8", errors="replace")
                    )
                except OSError:
                    continue
                self._record_excluded(sub_cmds, sub_rel, sub_dir)

    def _find_block_end(
        self, cmds: list[tuple[str, list[str]]], start: int, open_kw: str, close_kw: str
    ) -> int:
        depth = 1
        i = start
        while i < len(cmds):
            name = cmds[i][0]
            if name == open_kw:
                depth += 1
            elif name == close_kw:
                depth -= 1
                if depth == 0:
                    return i
            i += 1
        return len(cmds) - 1

    def _split_if_branches(
        self, cmds: list[tuple[str, list[str]]], start: int, endif_idx: int
    ) -> list[tuple[list[str] | None, list[tuple[str, list[str]]]]]:
        """Split an if(...)..endif() range into (condition, body) branches."""
        branches: list[tuple[list[str] | None, list[tuple[str, list[str]]]]] = []
        cond: list[str] | None = cmds[start][1]
        body: list[tuple[str, list[str]]] = []
        depth = 0
        i = start + 1
        while i < endif_idx:
            name = cmds[i][0]
            if name == "if":
                depth += 1
                body.append(cmds[i])
            elif name == "endif":
                depth -= 1
                body.append(cmds[i])
            elif depth == 0 and name in ("elseif", "else"):
                branches.append((cond, body))
                cond = cmds[i][1] if name == "elseif" else None
                body = []
            else:
                body.append(cmds[i])
            i += 1
        branches.append((cond, body))
        return branches

    def _filter_if_blocks(
        self, cmds: list[tuple[str, list[str]]], pos: int, endif_idx: int
    ) -> list[tuple[str, list[str]]]:
        """Return the commands of an if-range with nested ifs resolved."""
        return cmds[pos:endif_idx + 1]

    def run_commands(
        self, cmds: list[tuple[str, list[str]]], source_dir: Path, rel: str
    ) -> None:
        i = 0
        while i < len(cmds):
            name, raw_args = cmds[i]
            if name == "if":
                endif_idx = self._find_block_end(cmds, i + 1, "if", "endif")
                branches = self._split_if_branches(cmds, i, endif_idx)
                taken = False
                for cond, body in branches:
                    if taken:
                        self._record_excluded(body, rel, source_dir)
                        continue
                    if cond is None or self.eval_condition(cond):
                        taken = True
                        self.run_commands(body, source_dir, rel)
                    else:
                        self._record_excluded(body, rel, source_dir)
                i = endif_idx + 1
                continue
            if name == "foreach":
                end_idx = self._find_block_end(cmds, i + 1, "foreach", "endforeach")
                args = self._expand_args(raw_args)
                if args:
                    var = args[0]
                    rest = args[1:]
                    items: list[str] = []
                    if rest and rest[0] == "IN" and len(rest) >= 2:
                        mode = rest[1].upper()
                        if mode == "LISTS":
                            for lst in rest[2:]:
                                items.extend(self._list_expand([self.vars.get(lst, "")]))
                        else:  # ITEMS
                            items.extend(rest[2:])
                    elif rest and rest[0] == "RANGE":
                        try:
                            nums = [int(x) for x in rest[1:]]
                            if len(nums) == 1:
                                items = [str(x) for x in range(0, nums[0] + 1)]
                            elif len(nums) == 2:
                                items = [str(x) for x in range(nums[0], nums[1] + 1)]
                            elif len(nums) == 3:
                                items = [
                                    str(x)
                                    for x in range(nums[0], nums[2] + 1, nums[1] or 1)
                                ]
                        except ValueError:
                            items = []
                    else:
                        items = rest
                    body = cmds[i + 1:end_idx]
                    for item in items:
                        self.vars[var] = item
                        self.run_commands(body, source_dir, rel)
                    self.vars.pop(var, None)
                i = end_idx + 1
                continue
            if name in ("function", "macro"):
                close = "endfunction" if name == "function" else "endmacro"
                end_idx = self._find_block_end(cmds, i + 1, name, close)
                args = self._expand_args(raw_args)
                if args:
                    self.functions[args[0]] = (args[1:], cmds[i + 1:end_idx])
                i = end_idx + 1
                continue
            self._exec_simple(name, raw_args, source_dir, rel)
            i += 1

    def _exec_simple(
        self, name: str, raw_args: list[str], source_dir: Path, rel: str
    ) -> None:
        if name in self.functions:
            params, body = self.functions[name]
            args = self._expand_args(raw_args)
            saved = {p: self.vars.get(p) for p in params}
            for idx, p in enumerate(params):
                self.vars[p] = args[idx] if idx < len(args) else ""
            self.run_commands(body, source_dir, rel)
            for p, old in saved.items():
                if old is None:
                    self.vars.pop(p, None)
                else:
                    self.vars[p] = old
            return
        if name == "set":
            args = self._expand_args(raw_args)
            if not args:
                return
            var = args[0]
            values = args[1:]
            if "CACHE" in values:
                values = values[: values.index("CACHE")]
            if "PARENT_SCOPE" in values:
                values = [v for v in values if v != "PARENT_SCOPE"]
            self.vars[var] = ";".join(values)
            return
        if name == "option":
            args = self._expand_args(raw_args)
            if len(args) >= 3 and args[0] not in self.vars:
                self.vars[args[0]] = "ON" if self._is_truthy(args[2]) else "OFF"
            return
        if name == "list":
            args = self._expand_args(raw_args)
            if len(args) >= 2 and args[0].upper() == "APPEND":
                var = args[1]
                cur = self.vars.get(var, "")
                parts = [p for p in cur.split(";") if p]
                parts.extend(args[2:])
                self.vars[var] = ";".join(parts)
            return
        if name == "unset":
            args = self._expand_args(raw_args)
            if args:
                self.vars.pop(args[0], None)
            return
        if name == "add_subdirectory":
            args = self._expand_args(raw_args)
            if not args:
                return
            if self._depth > 12:
                return
            sub = Path(args[0])
            sub_dir = (sub if sub.is_absolute() else source_dir / sub).resolve()
            cm = sub_dir / "CMakeLists.txt"
            if cm.exists():
                self._depth += 1
                self._parse_file(cm, sub_dir)
                self._depth -= 1
            return
        if name == "add_library":
            args = self._expand_args(raw_args)
            if not args:
                return
            if len(args) >= 2 and args[1] == "ALIAS":
                self.aliases[args[0]] = args[2] if len(args) > 2 else ""
                return
            tname = args[0]
            rest = args[1:]
            ltype = "STATIC"
            if rest and rest[0].upper() in (
                "STATIC",
                "SHARED",
                "MODULE",
                "OBJECT",
                "INTERFACE",
                "IMPORTED",
                "UNKNOWN",
            ):
                ltype = rest[0].upper()
                rest = rest[1:]
            row = self.targets.setdefault(
                tname, {"type": ltype, "sources": [], "links": [], "defined_in": rel}
            )
            row["type"] = ltype
            row["sources"].extend(self._resolve_sources(rest, source_dir))
            return
        if name == "add_executable":
            args = self._expand_args(raw_args)
            if not args:
                return
            if len(args) >= 2 and args[1] == "ALIAS":
                self.aliases[args[0]] = args[2] if len(args) > 2 else ""
                return
            tname = args[0]
            rest = [a for a in args[1:] if a.upper() not in ("WIN32", "MACOSX_BUNDLE", "EXCLUDE_FROM_ALL")]
            row = self.targets.setdefault(
                tname, {"type": "EXECUTABLE", "sources": [], "links": [], "defined_in": rel}
            )
            row["type"] = "EXECUTABLE"
            row["sources"].extend(self._resolve_sources(rest, source_dir))
            return
        if name == "target_sources":
            args = self._expand_args(raw_args)
            if len(args) < 2:
                return
            tname = args[0]
            files = [a for a in args[1:] if a.upper() not in ("PRIVATE", "PUBLIC", "INTERFACE")]
            row = self.targets.get(tname)
            if row is not None:
                row["sources"].extend(self._resolve_sources(files, source_dir))
            return
        if name == "target_link_libraries":
            args = self._expand_args(raw_args)
            if len(args) < 2:
                return
            tname = args[0]
            row = self.targets.get(tname)
            if row is None:
                return
            for a in args[1:]:
                up = a.upper()
                if up in ("PRIVATE", "PUBLIC", "INTERFACE", "LINK_PRIVATE", "LINK_PUBLIC"):
                    continue
                if "$<" in a or a.startswith("-"):
                    continue
                row["links"].append(a)
            return
        # all other commands are irrelevant for the static link closure

    def _resolve_sources(self, files: list[str], source_dir: Path) -> list[str]:
        out: list[str] = []
        for f in files:
            if not f or "$<" in f or f.startswith("-"):
                continue
            p = Path(f)
            cand = (p if p.is_absolute() else source_dir / p).resolve()
            try:
                rel = cand.relative_to(self.tree).as_posix()
            except ValueError:
                rel = cand.as_posix()
            out.append(rel)
        return out

    def _parse_file(self, path: Path, source_dir: Path) -> None:
        path = path.resolve()
        if path in self._visited:
            return
        self._visited.add(path)
        try:
            rel = path.relative_to(self.tree).as_posix()
        except ValueError:
            rel = path.as_posix()
        self.cmake_files.append(rel)
        text = path.read_text(encoding="utf-8", errors="replace")
        cmds = self._parse_commands(text)
        self.run_commands(cmds, source_dir, rel)

    def parse(self) -> None:
        root_cm = self.tree / "CMakeLists.txt"
        if not root_cm.exists():
            raise FileNotFoundError("CMakeLists.txt not found under %s" % self.tree)
        self._parse_file(root_cm, self.tree)

    # ---- closure ---------------------------------------------------------
    def closure(self, root_target: str = "drunken_goddess") -> list[str]:
        seen: list[str] = []
        stack = [root_target]
        while stack:
            t = stack.pop()
            real = self.aliases.get(t, t)
            if real in seen:
                continue
            if real not in self.targets:
                continue
            seen.append(real)
            for link in self.targets[real]["links"]:
                target = self.aliases.get(link, link)
                if target in self.targets and target not in seen:
                    stack.append(target)
        return seen

    def python_source_file_names(self, target_names: list[str]) -> list[str]:
        files: list[str] = []
        for t in target_names:
            for s in self.targets.get(t, {}).get("sources", []):
                if s not in files:
                    files.append(s)
        return files


def discover_cmake_targets(tree: Path) -> dict:
    graph = CmakeGraph(tree)
    graph.parse()
    return {
        "targets": graph.targets,
        "aliases": graph.aliases,
        "excluded_targets": graph.excluded,
        "cmake_files": graph.cmake_files,
        "closure": graph.closure("drunken_goddess"),
    }


def analyze_cmake(tree: Path) -> dict:
    tree = Path(tree).resolve()
    data = discover_cmake_targets(tree)
    targets = data["targets"]
    closure = data["closure"]
    closure_set = set(closure)
    graph_targets = set(targets) | set(data["aliases"].values())
    excluded = data["excluded_targets"]

    violations: list[str] = []
    warnings: list[str] = []

    if "drunken_goddess" not in targets:
        violations.append("drunken_goddess target not found in CMake graph")
    if "dg_ps4_app" not in closure_set:
        violations.append("dg_ps4_app is not in the drunken_goddess PS4 link closure")
    if "dg_gameplay_session" not in closure_set:
        violations.append("dg_gameplay_session is not in the drunken_goddess PS4 link closure")

    host_only_rows = []
    for tname in HOST_ONLY_REQUIRED_TARGETS:
        present = tname in graph_targets
        excluded_for_ps4 = (not present) and tname in excluded
        in_closure = tname in closure_set
        host_only_rows.append(
            {
                "target": tname,
                "present_in_graph": present,
                "excluded_for_ps4": excluded_for_ps4,
                "excluded_in": excluded.get(tname) if excluded_for_ps4 else None,
                "in_ps4_closure": in_closure,
            }
        )
        if not present and not excluded_for_ps4:
            violations.append("%s is missing from the CMake target graph" % tname)
        if in_closure:
            violations.append("%s leaked into the PS4 link closure" % tname)

    closure_sources: list[str] = []
    for t in closure:
        for s in targets[t]["sources"]:
            if s not in closure_sources:
                closure_sources.append(s)

    host_only_sources = []
    for s in closure_sources:
        norm = s.replace("\\", "/")
        for prefix in HOST_ONLY_SOURCE_PREFIXES:
            if norm.startswith(prefix) or ("/" + prefix) in norm:
                host_only_sources.append(s)
                violations.append("host-only source compiled into PS4 closure: %s" % s)

    # Advisory: non-existent source files listed for closure targets.
    missing_sources = [s for s in closure_sources if not (tree / s).exists()]
    if missing_sources:
        warnings.append(
            "%d closure source path(s) not found on disk (e.g. %s)"
            % (len(missing_sources), missing_sources[0])
        )

    py_sources = [
        s for s in closure_sources if s.endswith((".cpp", ".cc", ".cxx", ".c"))
    ]

    return {
        "pass": not violations,
        "violations": violations,
        "warnings": warnings,
        "closure": closure,
        "operation_closure_size": len(closure),
        "host_only_targets": host_only_rows,
        "host_only_sources_in_closure": host_only_sources,
        "closure_source_count": len(closure_sources),
        "closure_cpp_sources": py_sources,
        "closure_sources": closure_sources,
        "excluded_targets": sorted(excluded.keys()),
        "target_count": len(targets),
        "cmake_files_parsed": data["cmake_files"],
        "graph_targets": sorted(graph_targets),
    }


# ---------------------------------------------------------------------------
# C preprocessor (subset) + source gates
# ---------------------------------------------------------------------------
def strip_cxx_comments_and_strings(text: str) -> str:
    """Replace comments with spaces and string/char literals with "" while
    preserving line count (newlines kept)."""
    out: list[str] = []
    i, n = 0, len(text)
    state = "code"
    while i < n:
        c = text[i]
        if state == "code":
            if c == "/" and i + 1 < n and text[i + 1] == "/":
                state = "line"
                out.append("  ")
                i += 2
                continue
            if c == "/" and i + 1 < n and text[i + 1] == "*":
                state = "block"
                out.append("  ")
                i += 2
                continue
            if c == '"':
                # raw string literal R"delim(...)delim" is not used in repo
                state = "string"
                out.append('""')
                i += 1
                continue
            if c == "'":
                state = "char"
                out.append("''")
                i += 1
                continue
            out.append(c)
            i += 1
            continue
        if state == "line":
            if c == "\n":
                state = "code"
                out.append("\n")
            else:
                out.append(" ")
            i += 1
            continue
        if state == "block":
            if c == "*" and i + 1 < n and text[i + 1] == "/":
                state = "code"
                out.append("  ")
                i += 2
                continue
            out.append("\n" if c == "\n" else " ")
            i += 1
            continue
        if state in ("string", "char"):
            quote = '"' if state == "string" else "'"
            if c == "\\" and i + 1 < n:
                out.append(" ")
                out.append("\n" if text[i + 1] == "\n" else " ")
                i += 2
                continue
            if c == quote:
                state = "code"
                i += 1
                continue
            out.append("\n" if c == "\n" else " ")
            i += 1
            continue
    return "".join(out)


def _strip_comments_keep_strings(text: str) -> str:
    """Strip C/C++ comments but keep string literals (for preprocessor)."""
    # Temporarily protect strings via comment-forbidden markers is complex;
    # implement a small state machine preserving strings.
    out: list[str] = []
    i, n = 0, len(text)
    state = "code"
    while i < n:
        c = text[i]
        if state == "code":
            if c == "/" and i + 1 < n and text[i + 1] == "/":
                state = "line"
                out.append("  ")
                i += 2
                continue
            if c == "/" and i + 1 < n and text[i + 1] == "*":
                state = "block"
                out.append("  ")
                i += 2
                continue
            if c == '"':
                state = "string"
                out.append(c)
                i += 1
                continue
            if c == "'":
                state = "char"
                out.append(c)
                i += 1
                continue
            out.append(c)
            i += 1
            continue
        if state == "line":
            if c == "\n":
                state = "code"
                out.append("\n")
            else:
                out.append(" ")
            i += 1
            continue
        if state == "block":
            if c == "*" and i + 1 < n and text[i + 1] == "/":
                state = "code"
                out.append("  ")
                i += 2
                continue
            out.append("\n" if c == "\n" else " ")
            i += 1
            continue
        # string/char state: copy verbatim
        out.append(c)
        if c == "\\" and i + 1 < n:
            out.append(text[i + 1])
            i += 2
            continue
        if (state == "string" and c == '"') or (state == "char" and c == "'"):
            state = "code"
        i += 1
    return "".join(out)


_PP_EXPR_TOKEN_RE = re.compile(
    r"\s*(defined|[A-Za-z_][A-Za-z0-9_]*|0[xX][0-9a-fA-F]+[uUlL]*|\d+[uUlL]*|&&|\|\||==|!=|<=|>=|[()!~&|<>+\-*/%])"
)

# Host-OS macros that are definitely not defined when compiling for PS4 with
# the OpenOrbis toolchain.  Any other absent macro in #if/#ifdef is treated as
# UNKNOWN (conservatively active) rather than as 0, so a blocking call hidden
# behind an unrecognised build flag cannot slip past the audit.
KNOWN_UNDEFINED_PLATFORM_MACROS = frozenset(
    {
        "_WIN32",
        "WIN32",
        "_WIN64",
        "_MSC_VER",
        "__APPLE__",
        "__MACH__",
        "__linux__",
        "__linux",
        "__gnu_linux__",
    }
)


def _parse_macro_int(value: str) -> int | None:
    s = value.strip()
    s = re.sub(r"[uUlL]+$", "", s)
    if not s:
        return 1  # defined empty macro in #if is an error; treat as true
    try:
        return int(s, 0)
    except ValueError:
        return 1


def eval_pp_expr_tristate(
    expr: str,
    macros: dict[str, str],
    undefined_macros: set[str] | frozenset[str] = frozenset(),
) -> bool | None:
    """Evaluate a C preprocessor #if expression: True, False or None (unknown).

    `defined(X)` is always known from the macros table.  A bare identifier that
    is neither in `macros` nor in `undefined_macros` /
    KNOWN_UNDEFINED_PLATFORM_MACROS is unknown; unknown operands propagate
    through operators (with C short-circuit rules for && / ||).  Anything
    unparsable returns None so callers stay conservative.
    """
    tokens: list[str] = []
    pos = 0
    s = expr.strip()
    while pos < len(s):
        m = _PP_EXPR_TOKEN_RE.match(s, pos)
        if not m:
            pos += 1
            continue
        tokens.append(m.group(1))
        pos = m.end()

    resolved: list[int | None] = []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t == "defined":
            if i + 1 < len(tokens) and tokens[i + 1] == "(":
                name = tokens[i + 2] if i + 2 < len(tokens) else ""
                resolved.append(1 if name in macros else 0)
                i += 4 if i + 3 < len(tokens) and tokens[i + 3] == ")" else 3
            else:
                name = tokens[i + 1] if i + 1 < len(tokens) else ""
                resolved.append(1 if name in macros else 0)
                i += 2
            continue
        if re.match(r"^[A-Za-z_]", t):
            if t in macros:
                resolved.append(_parse_macro_int(macros[t]))
            elif t in KNOWN_UNDEFINED_PLATFORM_MACROS or t in undefined_macros:
                resolved.append(0)
            else:
                resolved.append(None)
            i += 1
            continue
        if re.match(r"^(?:0[xX][0-9a-fA-F]+|\d+)[uUlL]*$", t):
            resolved.append(_parse_macro_int(t))
            i += 1
            continue
        resolved.append(t)  # operator token; type ignored with a marker below
        i += 1

    # Operator tokens are kept as strings; operand values are int | None.
    idx = 0

    def peek() -> object:
        return resolved[idx] if idx < len(resolved) else None

    def is_op(tk: object, *ops: str) -> bool:
        return isinstance(tk, str) and tk in ops

    def parse_or() -> int | None:
        nonlocal idx
        v = parse_and()
        while is_op(peek(), "||"):
            idx += 1
            r = parse_and()
            if (v is not None and v != 0) or (r is not None and r != 0):
                v = 1
            elif v is None or r is None:
                v = None
            else:
                v = 0
        return v

    def parse_and() -> int | None:
        nonlocal idx
        v = parse_bitor()
        while is_op(peek(), "&&"):
            idx += 1
            r = parse_bitor()
            if (v is not None and v == 0) or (r is not None and r == 0):
                v = 0
            elif v is None or r is None:
                v = None
            else:
                v = 1
        return v

    def parse_bitor() -> int | None:
        nonlocal idx
        v = parse_cmp()
        while is_op(peek(), "|"):
            idx += 1
            r = parse_cmp()
            v = None if (v is None or r is None) else (v | r)
        return v

    def parse_cmp() -> int | None:
        nonlocal idx
        v = parse_add()
        while is_op(peek(), "==", "!=", "<", ">", "<=", ">="):
            op = resolved[idx]
            idx += 1
            r = parse_add()
            if v is None or r is None:
                v = None
            else:
                assert isinstance(op, str)
                v = int(
                    {
                        "==": v == r,
                        "!=": v != r,
                        "<": v < r,
                        ">": v > r,
                        "<=": v <= r,
                        ">=": v >= r,
                    }[op]
                )
        return v

    def parse_add() -> int | None:
        nonlocal idx
        v = parse_unary()
        while is_op(peek(), "+", "-", "*", "/", "%"):
            op = resolved[idx]
            idx += 1
            r = parse_unary()
            if v is None or r is None:
                v = None
                continue
            assert isinstance(op, str)
            if op == "+":
                v = v + r
            elif op == "-":
                v = v - r
            elif op == "*":
                v = v * r
            elif op == "/":
                v = int(v / r) if r else None
            else:
                v = v % r if r else None
        return v

    def parse_unary() -> int | None:
        nonlocal idx
        t = peek()
        if isinstance(t, str) and t == "!":
            idx += 1
            v = parse_unary()
            return None if v is None else (0 if v else 1)
        if isinstance(t, str) and t == "~":
            idx += 1
            v = parse_unary()
            return None if v is None else (~v)
        if isinstance(t, str) and t == "-":
            idx += 1
            v = parse_unary()
            return None if v is None else -v
        if isinstance(t, str) and t == "+":
            idx += 1
            return parse_unary()
        if isinstance(t, str) and t == "(":
            idx += 1
            v = parse_or()
            if is_op(peek(), ")"):
                idx += 1
            return v
        idx += 1
        if t is None or isinstance(t, str):
            return None
        return int(t)

    try:
        value = parse_or()
    except Exception:
        return None
    if value is None:
        return None
    return bool(value)


def eval_pp_expr(expr: str, macros: dict[str, str]) -> bool:
    """Boolean wrapper: unknown evaluates conservatively to True."""
    v = eval_pp_expr_tristate(expr, macros)
    return True if v is None else bool(v)


def preprocess_active_text(text: str, defines: dict[str, str] | None = None) -> str:
    """Preprocess C/C++ source for DG_TARGET_PS4=1.

    Returns the concatenation of active lines (comments stripped).  Only
    directive lines are interpreted; all other lines are kept verbatim when
    active.

    Conservative tri-state handling:
      * conditions known true/false from DEFAULT_PS4_DEFINES (and #define/#undef
        in active code), plus the known host-platform macros, choose the branch
        normally;
      * a condition involving an unknown macro is treated as potentially active
        for BOTH the unknown branch and following #else/#elif branches, so a
        blocking call cannot hide behind an unrecognised build flag.
    """
    macros = dict(DEFAULT_PS4_DEFINES)
    if defines:
        macros.update(defines)
    text = _strip_comments_keep_strings(text)
    # join backslash-continued lines
    text = re.sub(r"\\\r?\n", " ", text)
    out: list[str] = []
    # stack entries: {parent, active, taken_true}
    stack: list[dict] = []
    active = True
    # Macros known to be undefined for this translation unit: host platform
    # macros plus anything removed by an ACTIVE #undef (an active #undef wins
    # over command-line -D in the same TU).  Other absent macros stay unknown.
    forced_undefined: set[str] = set(KNOWN_UNDEFINED_PLATFORM_MACROS) - set(macros)

    def condition_state(macro_name: str) -> bool | None:
        if macro_name in macros:
            return True
        if macro_name in forced_undefined:
            return False
        return None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("#"):
            body = line[1:].strip()
            m = re.match(r"([A-Za-z_]+)\b(.*)", body)
            if not m:
                continue
            d, rest = m.group(1), m.group(2).strip()
            if d in ("if", "ifdef", "ifndef"):
                parent = active
                if d == "if":
                    cond = eval_pp_expr_tristate(rest, macros, forced_undefined)
                else:
                    name = rest.split()[0] if rest.split() else ""
                    cond = condition_state(name)
                    if d == "ifndef" and cond is not None:
                        cond = not cond
                branch_active = parent and (cond is not False)
                stack.append(
                    {
                        "parent": parent,
                        "active": branch_active,
                        "taken_true": cond is True,
                    }
                )
                active = branch_active
            elif d == "elif":
                if stack:
                    frame = stack[-1]
                    if frame["taken_true"]:
                        frame["active"] = False
                    else:
                        cond = eval_pp_expr_tristate(rest, macros, forced_undefined)
                        frame["active"] = frame["parent"] and (cond is not False)
                        if cond is True:
                            frame["taken_true"] = True
                    active = frame["active"]
            elif d == "else":
                if stack:
                    frame = stack[-1]
                    frame["active"] = frame["parent"] and (not frame["taken_true"])
                    frame["taken_true"] = True
                    active = frame["active"]
            elif d == "endif":
                if stack:
                    stack.pop()
                active = stack[-1]["active"] if stack else True
            elif d == "define" and active:
                mm = re.match(r"([A-Za-z_][A-Za-z0-9_]*)(\([^)]*\))?\s*(.*)", rest)
                if mm and not mm.group(2):
                    macros[mm.group(1)] = mm.group(3).strip()
                    forced_undefined.discard(mm.group(1))
            elif d == "undef" and active:
                name = rest.split()[0] if rest.split() else ""
                macros.pop(name, None)
                if name:
                    forced_undefined.add(name)
            continue
        if active:
            out.append(raw_line)
    return "\n".join(out)


def extract_function_body(text: str, signature_re: str) -> str | None:
    """Return the brace-matched body of a function definition matching sig."""
    m = re.search(signature_re, text)
    if not m:
        return None
    brace = text.find("{", m.end())
    if brace < 0:
        return None
    # Ensure there is no ';' between signature and brace (prototype only)
    semi = text.find(";", m.end())
    if 0 <= semi < brace:
        return None
    depth = 0
    i = brace
    while i < len(text):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[brace + 1: i]
        i += 1
    return None


def analyze_default_gameplay_path(tree: Path, closure_cpp: list[str] | None = None) -> dict:
    tree = Path(tree).resolve()
    violations: list[str] = []
    warnings: list[str] = []
    entry_rel = "src/ps4_app/ps4_entry.cpp"
    engine_rel = "src/ps4_app/runtime_engine.cpp"
    entry_path = tree / entry_rel
    engine_path = tree / engine_rel
    info: dict = {"entry_enable_gameplay_true": False, "launch_gameplay_found": None}

    if not entry_path.exists():
        violations.append("%s missing (PS4 entry point)" % entry_rel)
    else:
        active_entry = strip_cxx_comments_and_strings(
            preprocess_active_text(entry_path.read_text(encoding="utf-8", errors="replace"))
        )
        enables = re.findall(
            r"enable_gameplay\s*=\s*(true|false)\b", active_entry
        )
        info["enable_gameplay_assignments"] = enables
        if not enables:
            violations.append(
                "no active enable_gameplay assignment in PS4 %s (default gameplay path unclear)"
                % entry_rel
            )
        elif not any(v == "true" for v in enables) or enables[-1] != "true":
            violations.append(
                "PS4 %s disables enable_gameplay (%s): default PS4 flow would skip gameplay"
                % (entry_rel, ",".join(enables))
            )
        else:
            info["entry_enable_gameplay_true"] = True
        # ps4_entry must still pass launchGameplay into the default entry flow
        if "launchGameplay" not in active_entry and "LaunchGameplay" not in active_entry:
            warnings.append("%s has no active launchGameplay reference" % entry_rel)

    if not engine_path.exists():
        violations.append("%s missing (RuntimeEngine)" % engine_rel)
    else:
        raw_engine = engine_path.read_text(encoding="utf-8", errors="replace")
        active_engine = preprocess_active_text(raw_engine)
        info["engine_active_has_scenario"] = bool(
            re.search(r"\brun_full_round_scenario\b", active_engine)
        )
        body_raw = extract_function_body(
            active_engine,
            r"bool\s+RuntimeEngine::Impl::launch_gameplay\s*\([^)]*\)\s*",
        )
        info["launch_gameplay_found"] = body_raw is not None
        if body_raw is None:
            violations.append(
                "active PS4 RuntimeEngine::Impl::launch_gameplay definition not found in %s"
                % engine_rel
            )
        else:
            body = strip_cxx_comments_and_strings(body_raw)
            info["launch_gameplay_active_chars"] = len(body.strip())
            blocking = sorted(set(m.group(0) for m in BLOCKING_IDENTIFIER_RE.finditer(body)))
            info["launch_gameplay_blocking_identifiers"] = blocking
            if blocking:
                violations.append(
                    "PS4 launch_gameplay active body calls blocking mock/memory/synthetic API: %s"
                    % ", ".join(blocking)
                )
            real_hits = sorted(set(m.group(0) for m in REAL_SERVICE_MARKERS_RE.finditer(body)))
            info["launch_gameplay_real_service_markers"] = real_hits
            if not real_hits:
                violations.append(
                    "PS4 launch_gameplay active body wires no real recovered service "
                    "(story/search/persistence/real adapters); empty or stub path"
                )
            stripped = re.sub(r"\s+", "", body)
            if stripped in ("", "returntrue;"):
                violations.append("PS4 launch_gameplay active body is empty/stub")
        # Full active engine TU must not reference blocking identifiers either.
        active_plain = strip_cxx_comments_and_strings(active_engine)
        engine_hits = sorted(set(m.group(0) for m in BLOCKING_IDENTIFIER_RE.finditer(active_plain)))
        info["runtime_engine_active_blocking_identifiers"] = engine_hits
        if engine_hits and body_raw is not None:
            extra = [h for h in engine_hits if h not in info.get("launch_gameplay_blocking_identifiers", [])]
            if extra:
                violations.append(
                    "%s active PS4 code still references blocking identifiers outside launch_gameplay: %s"
                    % (engine_rel, ", ".join(extra))
                )

    # Scan every closure .cpp for active blocking identifiers.
    source_violations: list[dict] = []
    if closure_cpp is None:
        cmake = analyze_cmake(tree)
        closure_cpp = cmake["closure_cpp_sources"]
    scanned = 0
    for rel in sorted(set(closure_cpp)):
        p = tree / rel
        if not p.exists() or not rel.endswith((".cpp", ".cc", ".cxx", ".c")):
            continue
        scanned += 1
        raw = p.read_text(encoding="utf-8", errors="replace")
        active = strip_cxx_comments_and_strings(preprocess_active_text(raw))
        hits = sorted(set(m.group(0) for m in BLOCKING_IDENTIFIER_RE.finditer(active)))
        if hits:
            source_violations.append({"source": rel, "identifiers": hits})
            violations.append(
                "active PS4 closure source %s references blocking identifiers: %s"
                % (rel, ", ".join(hits))
            )
    info["closure_cpp_scanned"] = scanned
    info["source_blocking_violations"] = source_violations

    return {
        "pass": not violations,
        "violations": violations,
        "warnings": warnings,
        "details": info,
    }


# ---------------------------------------------------------------------------
# Optional Ninja ground-truth closure
# ---------------------------------------------------------------------------
def analyze_ninja_closure(build_dir: Path, tree: Path, target: str = "bin/drunken_goddess") -> dict:
    build_dir = Path(build_dir).resolve()
    tree = Path(tree).resolve()
    violations: list[str] = []
    warnings: list[str] = []
    ninja = shutil.which("ninja")
    if not ninja:
        return {
            "pass": False,
            "skipped": True,
            "violations": [],
            "warnings": ["ninja not found on PATH; --build-dir closure check skipped"],
            "inputs": [],
        }
    try:
        proc = subprocess.run(
            [ninja, "-C", str(build_dir), "-t", "inputs", target],
            capture_output=True,
            text=True,
            timeout=120,
        )
    except Exception as exc:  # pragma: no cover - environment dependent
        return {
            "pass": False,
            "skipped": True,
            "violations": [],
            "warnings": ["ninja -t inputs failed: %s" % exc],
            "inputs": [],
        }
    if proc.returncode != 0:
        return {
            "pass": False,
            "skipped": True,
            "violations": [],
            "warnings": [
                "ninja -t inputs %s returned %d: %s"
                % (target, proc.returncode, (proc.stderr or "").strip()[:300])
            ],
            "inputs": [],
        }
    inputs = [line.strip().replace("\\", "/") for line in proc.stdout.splitlines() if line.strip()]
    objects = [i for i in inputs if i.endswith(".obj") or i.endswith(".o")]
    sources: list[str] = []
    for i in inputs:
        if not (i.endswith(".cpp") or i.endswith(".cc") or i.endswith(".cxx") or i.endswith(".c")):
            continue
        p = Path(i)
        if not p.is_absolute():
            p = (build_dir / p).resolve()
        try:
            rel = p.resolve().relative_to(tree).as_posix()
        except ValueError:
            rel = p.as_posix()
        sources.append(rel)
    sources = sorted(set(sources))
    host_only_sources = [
        s for s in sources if any(("/" + pre) in ("/" + s) or s.startswith(pre) for pre in HOST_ONLY_SOURCE_PREFIXES)
    ]
    for s in host_only_sources:
        violations.append("ninja closure compiles host-only source into PS4 target: %s" % s)
    host_only_objects = [
        o for o in objects if any(tok in o for tok in ("boot_harness", "scoring_ui"))
    ]
    for o in host_only_objects:
        violations.append("ninja closure links host-only object into PS4 target: %s" % o)
    return {
        "pass": not violations,
        "skipped": False,
        "violations": violations,
        "warnings": warnings,
        "input_count": len(inputs),
        "object_count": len(objects),
        "source_count": len(sources),
        "sources": sources,
        "host_only_sources": host_only_sources,
        "host_only_objects": host_only_objects,
    }


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------
def render_markdown(result: dict) -> str:
    lines: list[str] = []
    lines.append("# fix06 PS4 closure / no-mock audit")
    lines.append("")
    lines.append("- Tool: `%s`" % result["tool"])
    lines.append("- Tree: `%s`" % result.get("tree", ""))
    lines.append("- ELF: `%s`" % (result.get("elf") or "(not supplied)"))
    if result.get("elf_sha256"):
        lines.append("- ELF SHA-256: `%s` (%d bytes)" % (result["elf_sha256"], result["elf_size"]))
    lines.append("- Verdict: **%s**" % result["verdict"])
    lines.append("")
    cmake = result.get("cmake", {})
    lines.append("## CMake PS4 link closure")
    lines.append("")
    lines.append(
        "- targets in graph: %d; closure of `drunken_goddess`: %d targets; closure sources: %d (%d C/C++)"
        % (
            cmake.get("target_count", 0),
            cmake.get("operation_closure_size", 0),
            cmake.get("closure_source_count", 0),
            len(cmake.get("closure_cpp_sources", [])),
        )
    )
    lines.append("- closure: `%s`" % ", ".join(cmake.get("closure", [])))
    for row in cmake.get("host_only_targets", []):
        lines.append(
            "- host-only `%s`: present_in_graph=%s excluded_for_ps4=%s in_ps4_closure=%s"
            % (
                row["target"],
                row["present_in_graph"],
                row["excluded_for_ps4"],
                row["in_ps4_closure"],
            )
        )
    for v in cmake.get("violations", []):
        lines.append("- VIOLATION: %s" % v)
    for w in cmake.get("warnings", []):
        lines.append("- warning: %s" % w)
    lines.append("")
    dp = result.get("default_path", {})
    lines.append("## Default PS4 gameplay path")
    lines.append("")
    details = dp.get("details", {})
    lines.append("- enable_gameplay assignments in ps4_entry.cpp: `%s`" % details.get("enable_gameplay_assignments"))
    lines.append("- launch_gameplay found: %s" % details.get("launch_gameplay_found"))
    lines.append(
        "- launch_gameplay blocking identifiers: `%s`"
        % details.get("launch_gameplay_blocking_identifiers")
    )
    lines.append(
        "- launch_gameplay real service markers: `%s`"
        % details.get("launch_gameplay_real_service_markers")
    )
    lines.append(
        "- closure .cpp preprocessed (DG_TARGET_PS4=1): %d"
        % details.get("closure_cpp_scanned", 0)
    )
    for v in dp.get("violations", []):
        lines.append("- VIOLATION: %s" % v)
    for w in dp.get("warnings", []):
        lines.append("- warning: %s" % w)
    lines.append("")
    ninja = result.get("ninja_closure")
    if ninja:
        lines.append("## Ninja build closure (ground truth)")
        lines.append("")
        if ninja.get("skipped"):
            for w in ninja.get("warnings", []):
                lines.append("- skipped: %s" % w)
        else:
            lines.append(
                "- inputs: %d; objects: %d; sources: %d; host-only sources in closure: %d"
                % (
                    ninja.get("input_count", 0),
                    ninja.get("object_count", 0),
                    ninja.get("source_count", 0),
                    len(ninja.get("host_only_sources", [])),
                )
            )
            for v in ninja.get("violations", []):
                lines.append("- VIOLATION: %s" % v)
        lines.append("")
    elf = result.get("symbols")
    lines.append("## ELF symbol audit")
    lines.append("")
    if not elf:
        lines.append("- not run (no --elf supplied)")
    else:
        lines.append(
            "- symbols: %d; blocking symbols: %d"
            % (elf.get("total_symbols", 0), elf.get("total_blocking", 0))
        )
        for cat, row in elf.get("categories", {}).items():
            if row["count"]:
                lines.append(
                    "- `%s`: %d (defined=%d undefined=%d) e.g. `%s`"
                    % (
                        cat,
                        row["count"],
                        row["defined"],
                        row["undefined"],
                        row["examples"][0] if row["examples"] else "",
                    )
                )
        for ns, row in elf.get("host_only_namespaces", {}).items():
            if row["count"]:
                lines.append("- host-only namespace `%s`: %d symbols" % (ns, row["count"]))
        for v in elf.get("violations", []):
            lines.append("- VIOLATION: %s" % v)
    lines.append("")
    lines.append("## Violations summary")
    lines.append("")
    all_v = result.get("all_violations", [])
    if not all_v:
        lines.append("- none")
    for v in all_v:
        lines.append("- %s" % v)
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Top-level audit
# ---------------------------------------------------------------------------
def run_audit(
    tree: Path,
    elf: Path | None = None,
    build_dir: Path | None = None,
    require_elf: bool = False,
) -> dict:
    tree = Path(tree).resolve()
    result: dict = {
        "tool": TOOL_VERSION,
        "tree": str(tree),
        "elf": str(Path(elf).resolve()) if elf else None,
        "verdict": "FAIL",
        "all_violations": [],
    }
    cmake = analyze_cmake(tree)
    result["cmake"] = cmake
    default_path = analyze_default_gameplay_path(tree, cmake["closure_cpp_sources"])
    result["default_path"] = default_path
    all_violations = list(cmake["violations"]) + list(default_path["violations"])
    if build_dir is not None:
        ninja = analyze_ninja_closure(Path(build_dir), tree)
        result["ninja_closure"] = ninja
        all_violations.extend(ninja.get("violations", []))
        if ninja.get("skipped"):
            # Advisory only: static CMake audit remains authoritative.
            pass
    if elf is None:
        if require_elf:
            all_violations.append("--elf is required but was not supplied")
    else:
        elf = Path(elf)
        if not elf.exists():
            all_violations.append("ELF not found: %s" % elf)
        else:
            data = elf.read_bytes()
            result["elf_sha256"] = hashlib.sha256(data).hexdigest()
            result["elf_size"] = len(data)
            try:
                symbols = parse_elf64_symbols(data)
            except Exception as exc:
                all_violations.append("ELF parse failed: %s" % exc)
            else:
                sym = audit_elf_symbols(symbols)
                if not sym["pass"]:
                    sym["violations"] = sym["violations"]
                result["symbols"] = sym
                all_violations.extend(sym["violations"])
    result["all_violations"] = all_violations
    result["verdict"] = "PASS" if not all_violations else "FAIL"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tree", required=True, help="repository/worktree root")
    parser.add_argument("--elf", help="built PS4 ELF to audit (.symtab)")
    parser.add_argument("--build-dir", help="CMake build dir for ninja closure check")
    parser.add_argument("--require-elf", action="store_true", help="fail if --elf is missing")
    parser.add_argument("--json-out", help="write JSON result")
    parser.add_argument("--md-out", help="write Markdown report")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    tree = Path(args.tree)
    if not tree.exists():
        print("ERROR: tree not found: %s" % tree, file=sys.stderr)
        return 2
    result = run_audit(
        tree,
        Path(args.elf) if args.elf else None,
        Path(args.build_dir) if args.build_dir else None,
        require_elf=args.require_elf,
    )
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, sort_keys=False), encoding="utf-8")
    if args.md_out:
        out = Path(args.md_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_markdown(result), encoding="utf-8")
    if not args.quiet:
        print("fix06 PS4 closure audit: %s" % result["verdict"])
        if result.get("elf_sha256"):
            print("  ELF sha256: %s (%d bytes)" % (result["elf_sha256"], result["elf_size"]))
        cmake = result["cmake"]
        print(
            "  closure: %d targets, %d sources (%d C/C++); host-only targets outside closure: %s"
            % (
                cmake["operation_closure_size"],
                cmake["closure_source_count"],
                len(cmake["closure_cpp_sources"]),
                all(
                    (not r["in_ps4_closure"])
                    and (r["present_in_graph"] or r["excluded_for_ps4"])
                    for r in cmake["host_only_targets"]
                ),
            )
        )
        sym = result.get("symbols")
        if sym:
            print(
                "  ELF symbols: %d; blocking: %d"
                % (sym["total_symbols"], sym["total_blocking"])
            )
            for cat, row in sym["categories"].items():
                if row["count"]:
                    print("    %-26s %d" % (cat, row["count"]))
        for v in result["all_violations"]:
            print("  VIOLATION: %s" % v)
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
