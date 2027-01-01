#!/usr/bin/env python3
"""Audit the canonical PS4 ELF's embedded path strings against the 321 /app0 extras (agent-17, p93).

For the canonical p95+p87 GNM-ON ELF (a1b86d9f...) this answers the release
question: are every compile-time /app0 path and every repo-relative runtime
path literal inside the ELF actually staged by the final PKG v2.1 extras?

Inputs:
  --elf PATH          final ELF bytes (e.g. drunken_goddess.elf)
  --tsv PATH          the 313-row extra_files TSV (source<TAB>dest)
  --source-root DIR   clean source tree at the build commit (checked out at
                      5ad3c14a or equivalent) for provenance lookups
  --out PATH          JSON evidence output

Checks (fail-closed except where explicitly classified):
  1. Host-path token scan over raw ELF bytes: C:/, C:\\, D:/, Program Files,
     \\Users\\, /Users/, dgps4-a, AppData, OneDrive, /Git/. Must be 0.
  2. NUL-delimited /app0 strings. The clean shader dir token
     "/app0/assets/shaders" must exist as an exact NUL-terminated string.
  3. Every NUL-delimited repo-relative path literal (analysis/, data/,
     movies/, assets/, config/, fonts/) that has a file extension or ends in
     "/" is matched against the 321 extras = 313 TSV destinations + 7 shaders
     + assets/prepared_movies_manifest.json.
  4. Literals NOT in the extras must be classified with source evidence:
       * provenance_no_io      - only appears in TUs with zero file-open APIs
                                 (evidence/provenance tables, generated .inc
                                 comments); not a runtime file read.
       * host_ui_only          - only referenced by ScreenManager, which is not
                                 referenced from the PS4 runtime sources.
       * host_cli_only         - only referenced by standalone host/CLI tools
                                 (dg_ps4_scene3d / scene3d_cli / tests).
     Any other uncovered literal fails the audit (exit 2).

Stdlib only. Exit 0 PASS, 2 FAIL, 1 usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.p93.agent17-elf-refs-vs-extras/1"
SHADERS = [
    "clear.frag.sb", "dg_2d.frag.sb", "dg_2d.vert.sb", "dg_scene3d.frag.sb",
    "dg_scene3d.vert.sb", "tri_static.frag.sb", "tri_static.vert.sb",
]
HOST_TOKENS = ["C:/", "C:\\", "D:/", "Program Files", "\\Users\\", "/Users/",
               "dgps4-a", "AppData", "OneDrive", "/Git/"]
IO_APIS = ["ifstream", "fopen", "load_file", "read_file", "readFile",
           "std::filesystem", "CreateFile", "open("]
PATH_TOKEN_RE = re.compile(r"(?:analysis|data|movies|assets|config|fonts)/[A-Za-z0-9_./-]+")
PS4_RUNTIME_DIRS = ["src/ps4_app", "src/runtime", "src/bootslice"]
HOST_UI_REASON = "host_ui_only: referenced only by ScreenManager/x07 bundle code; ScreenManager is not referenced from src/ps4_app|src/runtime|src/bootslice"
HOST_CLI_REASON = "host_cli_only: referenced only by standalone host/CLI tools (scene3d_cli / dg_ps4_scene3d_main / tests), not the booted PS4 app"
SAVE_REASON = ("save_root_output_not_app0_input: persistence path relative to the writable save root "
               "(<root>/config/...; PS4 save root /data/DGR-PS4, overridable by --save-root/DG_SAVE_DIR); "
               "created/written at runtime by PersistenceService, not read as a staged /app0 input")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def nul_strings(data: bytes):
    """Yield (offset, ascii-string) for NUL-delimited printable runs >= 4 chars."""
    out = []
    for m in re.finditer(rb"[\x20-\x7e]{4,}", data):
        start, end = m.start(), m.end()
        before_ok = start == 0 or data[start - 1] == 0
        after_ok = end == len(data) or data[end] == 0
        if before_ok and after_ok:
            out.append((start, m.group().decode("latin1")))
    return out


def load_extras(tsv: Path):
    dests = []
    rows = 0
    for line in tsv.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        src, dest = parts[0], parts[1]
        rows += 1
        dests.append((src, dest))
    extra_dests = {d for _, d in dests}
    extra_dests.add("assets/prepared_movies_manifest.json")
    for s in SHADERS:
        extra_dests.add("assets/shaders/" + s)
    return rows, dests, sorted(extra_dests)


def scan_source_literal(root: Path, literal: str):
    hits = []
    for sub in ("src",):
        base = root / sub
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in (".cpp", ".h", ".hpp", ".cc", ".c", ".inc"):
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if literal not in text:
                continue
            rel = p.relative_to(root).as_posix()
            for i, line in enumerate(text.splitlines(), 1):
                if literal in line:
                    hits.append({"file": rel, "line": i, "text": line.strip()[:200]})
    return hits


def tu_has_io(root: Path, rel: str) -> bool:
    p = root / rel
    if not p.is_file():
        return False
    if p.suffix.lower() not in (".cpp", ".h", ".hpp", ".cc", ".c", ".inc"):
        return False
    text = p.read_text(encoding="utf-8", errors="replace")
    return any(api in text for api in IO_APIS)


def dir_has_reference(root: Path, dirs, needle: str) -> list:
    found = []
    for d in dirs:
        base = root / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in (".cpp", ".h", ".hpp", ".cc", ".c", ".inc"):
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if needle in text:
                found.append(p.relative_to(root).as_posix())
    return found


def classify_missing(root: Path, literal: str, hits: list) -> dict:
    files = sorted({h["file"] for h in hits})
    if not files:
        return {"reason": "unreferenced_in_source_tree", "ok": False, "files": []}
    code_files = files
    io_any = [f for f in code_files if tu_has_io(root, f)]
    save_dirs = ("src/persistence/", "src/save/", "src/settings_ui/", "src/runtime/",
                 "src/ps4_app/", "src/ui/tests/")
    if literal.startswith("config/") and all(f.startswith(save_dirs) for f in code_files) \
            and any(f.endswith(("src/persistence/src/paths.cpp", "src/save/src/paths.cpp")) for f in code_files):
        return {"reason": SAVE_REASON, "ok": True, "files": code_files,
                "ps4_save_root_evidence": ["src/save/include/dg/save/paths.hpp:kPs4DgrsSaveRoot=/data/DGR-PS4",
                                           "src/persistence/src/paths.cpp:root_file(root, \"config/...\")"]}
    if any(f.startswith(("src/ui/screens/", "src/ui/tests/")) for f in code_files) and \
            not dir_has_reference(root, PS4_RUNTIME_DIRS, "ScreenManager") and \
            not dir_has_reference(root, PS4_RUNTIME_DIRS, "ui_layouts_bundle"):
        return {"reason": HOST_UI_REASON, "ok": True, "files": code_files,
                "runtime_dirs_reference_screen_manager": []}
    if all(f.startswith(("src/render/scene3d/", "src/render/ps4/ps4_scene3d_main.cpp")) or
           f.startswith("src/render/tests/") or "/tests/" in f for f in code_files):
        rt_refs = dir_has_reference(root, PS4_RUNTIME_DIRS, literal)
        if not rt_refs:
            return {"reason": HOST_CLI_REASON, "ok": True, "files": code_files,
                    "runtime_dirs_reference_literal": []}
    if not io_any:
        return {
            "reason": "provenance_no_io: literal is an evidence/provenance string or generated-.inc comment; "
                      "no file-open API in any referencing TU (ifstream/fopen/load_file/read_file/filesystem/CreateFile/open)",
            "ok": True, "files": code_files, "io_apis_in_referencing_tus": [],
            "bundle_note": "gameplay runtime datasets are compiled into generated .inc tables or packed in bundle packs (gameplay/*)",
        }
    return {"reason": "unresolved_io_reference", "ok": False, "files": code_files,
            "io_apis_in_referencing_tus": io_any}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="agent-17 p93 ELF path refs vs 321 /app0 extras audit")
    ap.add_argument("--elf", required=True)
    ap.add_argument("--tsv", required=True)
    ap.add_argument("--source-root", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    try:
        elf_path = Path(args.elf)
        tsv_path = Path(args.tsv)
        root = Path(args.source_root)
        data = elf_path.read_bytes()
        rows, tsv_rows, extra_dests = load_extras(tsv_path)
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 1

    ev = {
        "schema": SCHEMA,
        "elf": {"path": str(elf_path), "bytes": len(data), "sha256": sha256_bytes(data)},
        "tsv": {"path": str(tsv_path), "rows": rows, "sha256": sha256_file(tsv_path),
                "bytes": tsv_path.stat().st_size},
        "extras": {"count": len(extra_dests), "shaders": len(SHADERS),
                   "tsv_destinations": rows,
                   "includes_assets_manifest": "assets/prepared_movies_manifest.json" in extra_dests},
        "source_root": str(root),
    }

    # 1. host tokens over raw bytes
    host = {t: data.count(t.encode("latin1")) for t in HOST_TOKENS}
    ev["host_token_counts"] = host
    ev["host_tokens_clean"] = all(v == 0 for v in host.values())

    # 2. NUL-delimited /app0 strings
    strs = nul_strings(data)
    app0 = [{"offset": hex(off), "text": s} for off, s in strs if "/app0" in s]
    ev["app0_strings"] = app0
    ev["clean_shader_dir_exact_nul_string_count"] = sum(
        1 for _, s in strs if s == "/app0/assets/shaders")
    ev["mangled_shader_dir_count"] = data.count(b"C:/Program Files/Git/app0/assets/shaders")

    # 3. relative path tokens inside NUL-delimited strings (full-string and embedded in prose)
    refs = {}
    for off, s in strs:
        for m in PATH_TOKEN_RE.finditer(s):
            tok = m.group()
            base = tok.rstrip("/").split("/")[-1]
            if not ("." in base or tok.endswith("/")):
                continue
            ent = refs.setdefault(tok, {"offsets": [], "full_string": False, "context": None})
            if len(ent["offsets"]) < 8:
                ent["offsets"].append(hex(off + m.start()))
            if s == tok:
                ent["full_string"] = True
            if ent["context"] is None:
                ent["context"] = s[:240]
    exact, by_dir, missing = [], [], []
    for ref in sorted(refs):
        if ref in extra_dests:
            exact.append(ref)
        elif ref.endswith("/") or any(d.startswith(ref.rstrip("/") + "/") for d in extra_dests):
            by_dir.append(ref)
        else:
            hits = scan_source_literal(root, ref)
            cls = classify_missing(root, ref, hits)
            missing.append({"ref": ref, "elf_offsets": refs[ref]["offsets"],
                            "full_string_in_elf": refs[ref]["full_string"],
                            "elf_context": refs[ref]["context"],
                            "source_hits": hits[:6],
                            "hit_count": len(hits), **cls})
    ev["relative_path_literals"] = {
        "total": len(refs), "exact_in_extras": exact, "dir_prefix_covered": by_dir,
        "not_in_extras": missing,
        "exact_count": len(exact), "dir_prefix_count": len(by_dir),
        "not_in_extras_count": len(missing),
        "not_in_extras_all_classified": all(m["ok"] for m in missing),
    }

    checks = {
        "host_tokens_clean": ev["host_tokens_clean"],
        "exact_clean_shader_dir_present": ev["clean_shader_dir_exact_nul_string_count"] == 1,
        "no_mangled_shader_dir": ev["mangled_shader_dir_count"] == 0,
        "extras_count_321": len(extra_dests) == 321,
        "tsv_rows_313": rows == 313,
        "all_app0_strings_expected": all(
            s["text"] in ("/app0", "/app0/", "/app0/assets", "/app0/assets/shaders",
                          "/app0/eboot.bin", "/app0/assets/prepared_movies_manifest.json",
                          "/app0/movies/prepared_movies_manifest.json",
                          "/app0/prepared_movies_manifest.json")
            or s["text"].startswith("output.app0_prefix") for s in app0),
        "uncovered_literals_classified": ev["relative_path_literals"]["not_in_extras_all_classified"],
    }
    ev["checks"] = checks
    ev["verdict"] = "PASS" if all(checks.values()) else "FAIL"
    if args.out:
        Path(args.out).write_text(json.dumps(ev, indent=1) + "\n", encoding="utf-8")
    print(f"AGENT17_ELF_REFS_{ev['verdict']}: elf={ev['elf']['sha256'][:16]} refs={len(refs)} "
          f"exact={len(exact)} dir={len(by_dir)} missing={len(missing)} "
          f"host_clean={ev['host_tokens_clean']} shader_dir_nul={ev['clean_shader_dir_exact_nul_string_count']} "
          f"mangled={ev['mangled_shader_dir_count']}")
    for m in missing:
        print(f"  missing {m['ref']} -> ok={m['ok']} :: {m['reason'][:100]}")
    for k, v in checks.items():
        if not v:
            print(f"  FAIL {k}")
    return 0 if ev["verdict"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
