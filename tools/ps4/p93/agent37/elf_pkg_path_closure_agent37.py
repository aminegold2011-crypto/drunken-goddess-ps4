#!/usr/bin/env python3
"""p93 agent-37: ELF <-> PKG payload path-closure and PS4 runtime-hostile audit.

Static, deterministic audit of a PS4 ELF (drunken_goddess.elf) against the
extracted PKG uroot file listing:

  * host-build path leaks (C:/, C:\\, Program Files, /c/, MSYS mangling) that
    break Orbis file access on console;
  * the exact NUL-wrapped /app0/assets/shaders default token (must be 1 and
    must not be a host path);
  * every /app0/... and relative repo-root literal embedded in the ELF,
    resolved as file/directory against the uroot listing;
  * writable runtime literals (/data, /temp0) reported separately;
  * the source-derived required runtime input set (boot pins, asset manifest +
    packs, shaders, movies, fonts/atlas, UI, story, audio, config) and
    manifest-driven closure (assets/manifest.json packs+entries,
    prepared_movies_manifest.json -> movies, font_atlas_manifest.json -> r8
    pages).

Negative controls (be81fbd2, interim d6942f9a) MUST fail; fixed candidates
(950c7ed0, a1b86d9f, f5f288ed) MUST pass.

Usage:
  python tools/ps4/p93/agent37/elf_pkg_path_closure_agent37.py \
      --elf work/elfs/elf_a1b86d9f.elf --elf work/elfs/elf_be81fbd2.elf \
      --uroot-list work/uroot_a44_files.txt \
      --manifests work/uroot_key \
      --out reports/evidence/p93/agent37/elf_path_closure.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from typing import Any

SCHEMA = "dgps4.p93.agent37.elf-path-closure/1"

# Compiled-in provenance metadata strings: ELF evidence tables
# (src/gameplay/scoring_data.inc `d.path`, scoring_recovered_data.inc
# `kDataSourceSha256Json`, bar_rules.cpp/search_collection.cpp EvidenceRef,
# main_game_session.cpp "data/CDO-only" note, command_table.cpp comment).
# They are never opened at runtime; the recovered values are compiled in.
PROVENANCE_METADATA_TOKENS = {
    "analysis/gameplay/event_scripts_decoded.json",
    "analysis/gameplay/extracted/audio/cues.json",
    "analysis/gameplay/extracted/data/deck_templates.json",
    "analysis/gameplay/extracted/data/drinks.json",
    "analysis/gameplay/extracted/data/fam_skills.json",
    "analysis/gameplay/extracted/data/game_levels.json",
    "analysis/gameplay/extracted/data/key_items.json",
    "analysis/gameplay/extracted/data/main_game_rule.json",
    "analysis/gameplay/extracted/data/skill_items.json",
    "analysis/gameplay/extracted/data/souls.json",
    "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json",
    "analysis/gameplay/scoring.json",
    "analysis/gameplay/scoring_recovered.json",
    "analysis/gameplay/search_rules_recovered.json",
    "analysis/gameplay/skill_items.json",
    "analysis/gameplay/state_machine.json",
    "data/CDO-only",
}

OPTIONAL_FALLBACK_PROBES = {
    # resolve_movies_manifest() candidate 3; candidate 1 /app0/movies/... exists.
    "/app0/prepared_movies_manifest.json",
}

SHADER_FILES = [
    "clear.frag.sb",
    "dg_2d.frag.sb",
    "dg_2d.vert.sb",
    "dg_scene3d.frag.sb",
    "dg_scene3d.vert.sb",
    "tri_static.frag.sb",
    "tri_static.vert.sb",
]

PACK_FILES = [
    "audio.dgpack",
    "audio_bgm.dgpack",
    "audio_se.dgpack",
    "audio_voice.dgpack",
    "core.dgpack",
    "data.dgpack",
    "fonts.dgpack",
    "misc.dgpack",
    "textures.dgpack",
    "ui.dgpack",
]

TEXT_TABLES = [
    "DA_LocalizeTextData_BarTalk.json",
    "DA_LocalizeTextData_Bar_Femme.json",
    "DA_LocalizeTextData_Bar_Souls.json",
    "DA_LocalizeTextData_Battle.json",
    "DA_LocalizeTextData_DEMO.json",
    "DA_LocalizeTextData_Drink.json",
    "DA_LocalizeTextData_EndingCall.json",
    "DA_LocalizeTextData_Event.json",
    "DA_LocalizeTextData_FamRule.json",
    "DA_LocalizeTextData_Help.json",
    "DA_LocalizeTextData_Item.json",
    "DA_LocalizeTextData_Past.json",
    "DA_LocalizeTextData_SoulsSkill.json",
    "DA_LocalizeTextData_System.json",
    "DA_LocalizeTextData_Trick.json",
    "DA_LocalizeTextData_Trophy.json",
    "DA_LocalizeTextData_UI.json",
]


def sha256_file(path: str, chunk: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def load_uroot_list(path: str) -> dict[str, int]:
    files: dict[str, int] = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or "|" not in line:
                continue
            rel, size = line.rsplit("|", 1)
            rel = rel.replace("\\", "/").strip("/").lower()
            if not rel:
                continue
            try:
                files[rel] = int(size)
            except ValueError:
                continue
    return files


def make_resolver(uroot: dict[str, int]):
    def resolve(token: str):
        rel = token
        if rel.startswith("/app0/"):
            rel = rel[len("/app0/"):]
        rel = rel.lstrip("/").rstrip("/").lower()
        if rel in uroot:
            return {"kind": "file", "path": rel, "bytes": uroot[rel]}
        prefix = rel + "/"
        children = [k for k in uroot if k.startswith(prefix)]
        if children:
            return {
                "kind": "dir",
                "path": rel,
                "children": len(children),
                "bytes": sum(uroot[k] for k in children),
            }
        return {"kind": "missing", "path": rel}

    return resolve


def cstrings(data: bytes):
    """NUL-terminated printable ASCII runs (>=3 chars) with byte offsets."""
    out = []
    for m in re.finditer(rb"(?:^|\x00)([\x20-\x7e]{3,})(?=\x00)", data):
        out.append((m.start(1), m.group(1).decode("ascii")))
    return out


HOST_PATTERNS = {
    "windows_drive_slash": re.compile(r"(?<![A-Za-z])[C-Fc-f]:/"),
    "windows_drive_backslash": re.compile(r"(?<![A-Za-z])[C-Fc-f]:\\"),
    "msys_c_drive": re.compile(r"/c/"),
    "program_files": re.compile(r"Program Files"),
    "users_dir": re.compile(r"Users[\\/]", re.IGNORECASE),
    "cygdrive": re.compile(r"/cygdrive/"),
    "dgps4_build_root": re.compile(r"dgps4-(?:a\d+|cache)", re.IGNORECASE),
}

TOKEN_APP0 = re.compile(r"/app0/[A-Za-z0-9_.\-/]+")
TOKEN_REL = re.compile(
    r"(?<![A-Za-z0-9_./\-])((?:analysis|data|assets|movies|sce_sys|sce_module)/[A-Za-z0-9_.\-/]+)"
)
TOKEN_WRITABLE = re.compile(r"(?<![A-Za-z0-9_./-])(?:/data/|/temp0/)[A-Za-z0-9_.\-/]*")

TRIM_CHARS = ".,;:'\")]}>"


def clean_token(tok: str) -> str:
    return tok.rstrip(TRIM_CHARS)


def audit_elf(path: str, uroot: dict[str, int], resolve) -> dict[str, Any]:
    data = open(path, "rb").read()
    strs = cstrings(data)
    name = os.path.basename(path)
    result: dict[str, Any] = {
        "name": name,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "cstring_count": len(strs),
    }

    # --- host path leaks -------------------------------------------------
    leaks: dict[str, list[dict[str, Any]]] = {k: [] for k in HOST_PATTERNS}
    toolchain_paths: list[dict[str, Any]] = []
    for off, s in strs:
        if "/home/runner/work/llvm-project" in s:
            toolchain_paths.append({"offset": hex(off), "text": s[:160]})
            continue
        for key, rx in HOST_PATTERNS.items():
            if rx.search(s):
                leaks[key].append({"offset": hex(off), "text": s[:200]})
    result["host_path_leaks"] = {k: v for k, v in leaks.items() if v}
    result["host_path_leak_count"] = sum(len(v) for v in leaks.values())
    result["toolchain_debug_paths"] = {
        "count": len(toolchain_paths),
        "sample": toolchain_paths[:6],
    }

    # --- shader directory token -----------------------------------------
    exact_nul = data.count(b"\x00/app0/assets/shaders\x00")
    shader_mentions = [
        {"offset": hex(off), "text": s[:160]}
        for off, s in strs
        if "shaders" in s and ("app0" in s or ":/" in s or ":\\" in s or "Program Files" in s)
    ]
    result["shader_dir_token"] = {
        "exact_nul_wrapped_/app0/assets/shaders": exact_nul,
        "expected": 1,
        "ok": exact_nul == 1,
        "shader_path_mentions": shader_mentions,
    }

    # --- /app0 literals --------------------------------------------------
    app0_hits: dict[str, list[int]] = {}
    rel_hits: dict[str, list[int]] = {}
    writable_hits: dict[str, list[int]] = {}
    for off, s in strs:
        for m in TOKEN_APP0.finditer(s):
            tok = clean_token(m.group(0))
            if tok and tok not in ("/app0/",):
                app0_hits.setdefault(tok, []).append(off)
        for m in TOKEN_REL.finditer(s):
            tok = clean_token(m.group(1))
            if tok and tok not in ("/",):
                rel_hits.setdefault(tok, []).append(off)
        for m in TOKEN_WRITABLE.finditer(s):
            tok = clean_token(m.group(0))
            if tok:
                writable_hits.setdefault(tok, []).append(off)

    app0_list = []
    app0_unresolved = []
    for tok, offs in sorted(app0_hits.items()):
        res = resolve(tok)
        cls = "app0_literal"
        if res["kind"] == "missing":
            if tok in OPTIONAL_FALLBACK_PROBES:
                cls = "optional_fallback_probe_missing"
            else:
                cls = "UNRESOLVED_APP0_LITERAL"
                app0_unresolved.append(tok)
        app0_list.append(
            {"token": tok, "resolution": res, "class": cls, "offsets": [hex(o) for o in offs[:4]]}
        )
    result["app0_literals"] = app0_list

    rel_list = []
    rel_unresolved = []
    rel_provenance = []
    for tok, offs in sorted(rel_hits.items()):
        res = resolve(tok)
        if res["kind"] != "missing":
            cls = "present_" + res["kind"]
        elif tok in PROVENANCE_METADATA_TOKENS:
            cls = "provenance_metadata_only"
            rel_provenance.append(tok)
        else:
            cls = "UNRESOLVED_RELATIVE_LITERAL"
            rel_unresolved.append(tok)
        rel_list.append(
            {"token": tok, "resolution": res, "class": cls, "offsets": [hex(o) for o in offs[:4]]}
        )
    result["relative_literals"] = rel_list

    writable_list = []
    for tok, offs in sorted(writable_hits.items()):
        writable_list.append({"token": tok, "offsets": [hex(o) for o in offs[:4]]})
    result["writable_runtime_literals"] = writable_list

    required_app0 = {
        "/app0/assets/shaders",
        "/app0/movies/prepared_movies_manifest.json",
        "/app0/assets/prepared_movies_manifest.json",
    }
    app0_present = {x["token"] for x in app0_list if x["resolution"]["kind"] != "missing"}
    required_app0_missing = sorted(required_app0 - app0_present)

    violations = []
    if result["host_path_leak_count"]:
        violations.append("host_path_leaks=%d" % result["host_path_leak_count"])
    if exact_nul != 1:
        violations.append("shader_dir_token_count=%d(expected 1)" % exact_nul)
    if app0_unresolved:
        violations.append("unresolved_app0_literals=%s" % ",".join(app0_unresolved))
    if rel_unresolved:
        violations.append("unresolved_relative_literals=%s" % ",".join(rel_unresolved))
    if required_app0_missing:
        violations.append("missing_required_app0_literals=%s" % ",".join(required_app0_missing))

    result["summary"] = {
        "app0_literals": len(app0_list),
        "app0_present": sum(1 for x in app0_list if x["resolution"]["kind"] != "missing"),
        "app0_optional_fallbacks": sum(
            1 for x in app0_list if x["class"] == "optional_fallback_probe_missing"
        ),
        "relative_literals": len(rel_list),
        "relative_present": sum(1 for x in rel_list if x["class"].startswith("present_")),
        "relative_provenance_metadata": len(rel_provenance),
        "relative_unresolved": len(rel_unresolved),
        "writable_runtime_literals": len(writable_list),
    }
    result["violations"] = violations
    result["verdict"] = "PASS" if not violations else "FAIL"
    return result


def check_required_inputs(uroot: dict[str, int]) -> dict[str, Any]:
    groups: dict[str, list[str]] = {
        "loader": ["eboot.bin"],
        "asset_mount": ["assets/manifest.json"]
        + ["assets/packs/" + p for p in PACK_FILES],
        "shaders": ["assets/shaders/" + s for s in SHADER_FILES],
        "movies": [
            "movies/prepared_movies_manifest.json",
            "assets/prepared_movies_manifest.json",
            "analysis/video/prepared_movies_manifest.json",
            "analysis/video/video_inventory.json",
        ]
        + ["movies/movie_%02d.mp4" % i for i in range(85)]
        + ["assets/video/movie_%02d.mp4" % i for i in range(85)],
        "fonts": [
            "analysis/fonts/font_atlas_manifest.json",
            "analysis/fonts/font_atlas_coverage.json",
            "data/ui/font_manifest.json",
            "data/ui/font_cmap_ranges.json",
        ]
        + ["analysis/fonts/atlas/font_atlas_%03d.r8" % i for i in range(47)],
        "ui": [
            "analysis/ui/runtime/ui_texture_index.json",
            "analysis/ui/runtime/p18_flow_bindings.json",
            "analysis/ui/layouts/index.json",
            "analysis/ui/layouts/screens.json",
            "analysis/ui/widget_inventory.json",
            "analysis/ui/inputs/p44/ui_nav_rules.json",
            "data/localization/localization.json",
            "data/localization/index.json",
            "analysis/gameplay/extracted/text/index.json",
        ]
        + ["analysis/gameplay/extracted/text/" + t for t in TEXT_TABLES],
        "story": ["analysis/gameplay/story_bundle.json", "data/gameplay/index.json"],
        "audio": ["data/audio/audio_cue_manifest.json", "data/audio/audio_catalog.json"],
        "config": [
            "data/config/save_schema.json",
            "data/config/boot_config.json",
            "data/config/input_map.json",
            "data/config/index.json",
            "data/config/audio_cues.json",
            "data/config/replay_version.json",
            "data/config/boot_harness_scenarios.json",
        ],
        "boot_pins": [
            "analysis/gameplay/blueprint_probe.json",
            "analysis/gameplay/extracted/event_scripts/title.json",
            "analysis/video/video_inventory.json",
        ],
    }
    out: dict[str, Any] = {"groups": {}, "missing": [], "checked": 0, "present": 0}
    for g, paths in groups.items():
        present = []
        missing = []
        for p in paths:
            if p.lower() in uroot:
                present.append({"path": p, "bytes": uroot[p.lower()]})
            else:
                missing.append(p)
                out["missing"].append({"group": g, "path": p})
        out["checked"] += len(paths)
        out["present"] += len(present)
        out["groups"][g] = {
            "checked": len(paths),
            "present": len(present),
            "missing": missing,
            "bytes": sum(x["bytes"] for x in present),
        }
    out["ok"] = not out["missing"]
    return out


def check_manifests(manifest_dir: str, uroot: dict[str, int], resolve) -> dict[str, Any]:
    out: dict[str, Any] = {"manifest_dir": manifest_dir, "present": False}
    am_path = os.path.join(manifest_dir, "assets", "manifest.json")
    pm_path = os.path.join(manifest_dir, "assets", "prepared_movies_manifest.json")
    fm_path = os.path.join(manifest_dir, "analysis", "fonts", "font_atlas_manifest.json")
    if not (os.path.isfile(am_path) and os.path.isfile(pm_path) and os.path.isfile(fm_path)):
        out["missing_manifest_files"] = [
            p for p in (am_path, pm_path, fm_path) if not os.path.isfile(p)
        ]
        return out
    out["present"] = True

    # --- assets/manifest.json -------------------------------------------
    am = json.load(open(am_path, encoding="utf-8"))
    packs = am.get("packs", [])
    entries = am.get("entries", [])
    pack_ok = 0
    pack_missing = []
    pack_size_mismatch = []
    for p in packs:
        rel = "assets/" + p["path"].lstrip("/")
        if rel.lower() not in uroot:
            pack_missing.append(rel)
            continue
        if uroot[rel.lower()] != p.get("bytes"):
            pack_size_mismatch.append(
                {"path": rel, "manifest": p.get("bytes"), "uroot": uroot[rel.lower()]}
            )
            continue
        pack_ok += 1
    storage_counts: dict[str, int] = {}
    loose_ok = 0
    loose_missing = []
    loose_size_mismatch = []
    loose_bytes = 0
    packed_entries = 0
    packed_bytes = 0
    entry_paths = []
    for e in entries:
        st = e.get("storage")
        storage_counts[st] = storage_counts.get(st, 0) + 1
        entry_paths.append(e.get("path"))
        if st == "loose":
            rel = "assets/" + e["path"].lstrip("/")
            if rel.lower() not in uroot:
                loose_missing.append(rel)
            elif uroot[rel.lower()] != e.get("size"):
                loose_size_mismatch.append(
                    {"path": rel, "manifest": e.get("size"), "uroot": uroot[rel.lower()]}
                )
            else:
                loose_ok += 1
                loose_bytes += uroot[rel.lower()]
        else:
            packed_entries += 1
            packed_bytes += int(e.get("size", 0))
    pack_ids = {p["id"] for p in packs}
    bad_pack_refs = sorted(
        {str(e.get("pack")) for e in entries if e.get("storage") != "loose" and e.get("pack") not in pack_ids}
    )
    out["asset_manifest"] = {
        "sha256": sha256_file(am_path),
        "bytes": os.path.getsize(am_path),
        "build_id": am.get("build_id"),
        "packs_declared": len(packs),
        "packs_ok": pack_ok,
        "packs_missing": pack_missing,
        "packs_size_mismatch": pack_size_mismatch,
        "entries": len(entries),
        "entry_unique_paths": len(set(entry_paths)),
        "storage_counts": storage_counts,
        "loose_ok": loose_ok,
        "loose_missing": loose_missing,
        "loose_size_mismatch": loose_size_mismatch,
        "loose_bytes": loose_bytes,
        "packed_entries": packed_entries,
        "packed_bytes": packed_bytes,
        "bad_pack_refs": bad_pack_refs,
        "ok": not (
            pack_missing
            or pack_size_mismatch
            or loose_missing
            or loose_size_mismatch
            or bad_pack_refs
        ),
    }

    # --- prepared_movies_manifest.json ----------------------------------
    pm = json.load(open(pm_path, encoding="utf-8"))
    videos = pm.get("videos", [])
    v_ok = 0
    v_problems = []
    for v in videos:
        rel = v.get("output_relpath", "").lstrip("/")
        app0 = v.get("app0_path", "")
        want = v.get("output", {}).get("bytes")
        for token in (rel, app0):
            res = resolve(token)
            if res["kind"] != "file":
                v_problems.append({"index": v.get("index"), "token": token, "problem": "missing"})
            elif want is not None and res["bytes"] != want:
                v_problems.append(
                    {
                        "index": v.get("index"),
                        "token": token,
                        "problem": "size_mismatch",
                        "want": want,
                        "got": res["bytes"],
                    }
                )
        av = "assets/video/" + os.path.basename(rel)
        if av.lower() not in uroot:
            v_problems.append({"index": v.get("index"), "token": av, "problem": "missing"})
        elif want is not None and uroot[av.lower()] != want:
            v_problems.append(
                {
                    "index": v.get("index"),
                    "token": av,
                    "problem": "size_mismatch",
                    "want": want,
                    "got": uroot[av.lower()],
                }
            )
        if not any(p["index"] == v.get("index") for p in v_problems):
            v_ok += 1
    out["prepared_movies_manifest"] = {
        "sha256": sha256_file(pm_path),
        "bytes": os.path.getsize(pm_path),
        "schema": pm.get("schema"),
        "policy": pm.get("policy"),
        "declared": len(videos),
        "ok_videos": v_ok,
        "summary_output_bytes": pm.get("summary", {}).get("output_bytes"),
        "problems": v_problems[:20],
        "ok": len(videos) == 85 and v_ok == len(videos),
    }

    # --- font_atlas_manifest.json ---------------------------------------
    fm = json.load(open(fm_path, encoding="utf-8"))
    pages = fm.get("pages", [])
    p_ok = 0
    p_problems = []
    for pg in pages:
        rel = "analysis/fonts/atlas/" + pg["file"]
        if rel.lower() not in uroot:
            p_problems.append({"page": pg.get("index"), "problem": "missing", "path": rel})
        elif uroot[rel.lower()] != pg.get("bytes"):
            p_problems.append(
                {
                    "page": pg.get("index"),
                    "problem": "size_mismatch",
                    "path": rel,
                    "want": pg.get("bytes"),
                    "got": uroot[rel.lower()],
                }
            )
        else:
            p_ok += 1
    out["font_atlas_manifest"] = {
        "sha256": sha256_file(fm_path),
        "bytes": os.path.getsize(fm_path),
        "page_count": fm.get("page_count"),
        "declared_pages": len(pages),
        "ok_pages": p_ok,
        "problems": p_problems[:20],
        "ok": fm.get("page_count") == len(pages) == 47 and p_ok == len(pages),
    }
    out["ok"] = bool(
        out["asset_manifest"]["ok"] and out["prepared_movies_manifest"]["ok"] and out["font_atlas_manifest"]["ok"]
    )
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", action="append", default=[], help="ELF file or directory of *.elf")
    ap.add_argument("--uroot-list", required=True, help="TSV path|size listing of extracted uroot")
    ap.add_argument("--manifests", default="", help="dir containing assets/manifest.json etc.")
    ap.add_argument("--out", default="", help="write JSON report here")
    ap.add_argument(
        "--expect-fail",
        action="append",
        default=[],
        help="ELF basename that is a negative control and MUST fail (repeatable)",
    )
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    elf_paths: list[str] = []
    for e in args.elf:
        if os.path.isdir(e):
            for fn in sorted(os.listdir(e)):
                if fn.lower().endswith(".elf"):
                    elf_paths.append(os.path.join(e, fn))
        else:
            elf_paths.append(e)
    if not elf_paths:
        print("no ELF inputs", file=sys.stderr)
        return 2

    uroot = load_uroot_list(args.uroot_list)
    resolve = make_resolver(uroot)
    report: dict[str, Any] = {
        "schema": SCHEMA,
        "uroot_list": os.path.abspath(args.uroot_list),
        "uroot_files": len(uroot),
        "uroot_bytes": sum(uroot.values()),
        "required_inputs": check_required_inputs(uroot),
        "elfs": {},
    }
    if args.manifests:
        report["manifest_closure"] = check_manifests(args.manifests, uroot, resolve)

    for p in elf_paths:
        r = audit_elf(p, uroot, resolve)
        report["elfs"][r["name"]] = r

    if not args.quiet:
        ri = report["required_inputs"]
        print(
            "uroot: %d files, %d bytes" % (report["uroot_files"], report["uroot_bytes"])
        )
        print(
            "required inputs: %d/%d present missing=%d ok=%s"
            % (ri["present"], ri["checked"], len(ri["missing"]), ri["ok"])
        )
        for m in ri["missing"]:
            print("  REQUIRED MISSING [%s] %s" % (m["group"], m["path"]))
        mc = report.get("manifest_closure")
        if mc and mc.get("present"):
            print("manifest closure: ok=%s" % mc["ok"])
            for k in ("asset_manifest", "prepared_movies_manifest", "font_atlas_manifest"):
                g = mc[k]
                print("  %s ok=%s" % (k, g["ok"]))
        for name, r in report["elfs"].items():
            s = r["summary"]
            print(
                "ELF %-24s %s sha256=%s bytes=%d host_leaks=%d shader_token=%d "
                "app0=%d/%d rel_present=%d prov=%d unresolved_rel=%d"
                % (
                    name,
                    r["verdict"],
                    r["sha256"],
                    r["bytes"],
                    r["host_path_leak_count"],
                    r["shader_dir_token"]["exact_nul_wrapped_/app0/assets/shaders"],
                    s["app0_present"],
                    s["app0_literals"],
                    s["relative_present"],
                    s["relative_provenance_metadata"],
                    s["relative_unresolved"],
                )
            )
            for v in r["violations"]:
                print("   VIOLATION %s" % v)
            for lk, items in sorted(r["host_path_leaks"].items()):
                for it in items[:3]:
                    print("   LEAK[%s] @%s %r" % (lk, it["offset"], it["text"][:140]))
            for x in r["app0_literals"]:
                if x["resolution"]["kind"] == "missing":
                    print("   APP0 %s %s" % (x["class"], x["token"]))
            for x in r["relative_literals"]:
                if x["resolution"]["kind"] == "missing" and x["class"] == "UNRESOLVED_RELATIVE_LITERAL":
                    print("   REL_UNRESOLVED %s" % x["token"])

    controls = set(args.expect_fail)
    control_results = {}
    overall_ok = True
    for name, r in report["elfs"].items():
        if name in controls:
            ok = r["verdict"] == "FAIL"
            control_results[name] = {"expected": "FAIL", "verdict": r["verdict"], "ok": ok}
        else:
            ok = r["verdict"] == "PASS"
        overall_ok = overall_ok and ok
    if controls:
        report["negative_controls"] = control_results
        report["all_controls_behaved"] = all(v["ok"] for v in control_results.values())
    report["overall_ok"] = overall_ok
    if not args.quiet and controls:
        print(
            "negative controls: %s"
            % ", ".join("%s=%s" % (k, "OK" if v["ok"] else "WRONG") for k, v in control_results.items())
        )

    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(report, f, indent=1, sort_keys=True)
            f.write("\n")
        print("wrote %s (%d bytes)" % (args.out, os.path.getsize(args.out)))
    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
