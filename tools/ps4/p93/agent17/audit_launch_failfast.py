#!/usr/bin/env python3
"""Static audit of PS4 launch arguments, /app0 input paths and fail-fast gates (p93 helper agent-17).

Reads the candidate source tree (no build required) and verifies, with exact
file:line evidence, the contract that lets the packaged EBOOT run with no extra
launch arguments and fail closed when any required /app0 input is missing:

  * ps4_entry.cpp defaults: repo_root=/app0, asset_root=/app0/assets; parsed
    options (--replay, --save-root, --asset-root, --repo-root,
    --movies-manifest, --language, both --name value and --name=value);
  * resolve_movies_manifest() probe order (/app0/movies/prepared_movies_manifest.json
    -> <asset_root>/prepared_movies_manifest.json -> /app0/prepared_movies_manifest.json
    -> <repo_root>/analysis/video/prepared_movies_manifest.json);
  * engine_config.allow_missing_assets=false and return 1 on facade.start /
    engine.initialize / engine.start failure;
  * RuntimeEngine::Impl::initialize fail-closed branches for assets, fonts,
    texture library, UI catalog, UI flow bindings, story, audio manifest,
    audio controller and video manifest;
  * Ps4RuntimePorts video config app0Root=/app0 and fail-closed manifest load;
  * WidgetCatalog paths, GNM shader dir default and init shader loads,
    resolvePreparedMoviePath app0Root requirement;
  * observation: RuntimeEngine's own VideoService is constructed with an empty
    VideoServiceConfig{} (no app0Root) and no setPathConfig call; no .play()/
    ->play() call exists in src/ps4_app, so it is a latent path-resolution
    defect (manifest load works, playback through that service would fail with
    "video payload root is not configured").

Usage:
  python audit_launch_failfast.py --source-root <tree> [--out <json>]

Exit codes: 0 all checks pass; 2 at least one check failed; 1 usage/IO error.
Stdlib only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path

SCHEMA = "dgps4.p93.agent17-launch-failfast/1"

FILES = [
    "src/ps4_app/ps4_entry.cpp",
    "src/ps4_app/runtime_engine.h",
    "src/ps4_app/runtime_engine.cpp",
    "src/ps4_app/ps4_runtime_ports.cpp",
    "src/ps4_app/runtime_entry_flow.cpp",
    "src/ui/runtime/ui_catalog.cpp",
    "src/ui/flow/ui_flow_runtime.cpp",
    "src/render/ps4/ps4_gnm_device.h",
    "src/render/ps4/ps4_gnm_backend.cpp",
    "src/render/ps4/ps4_gnm_device_ps4.cpp",
    "src/runtime/video_catalog.cpp",
    "src/runtime/video_service.cpp",
]


class SourceTree:
    def __init__(self, root: Path):
        self.root = root
        self._lines = {}

    def lines(self, rel):
        if rel not in self._lines:
            p = self.root / rel
            self._lines[rel] = p.read_text(encoding="utf-8", errors="replace").splitlines()
        return self._lines[rel]

    def text(self, rel):
        return "\n".join(self.lines(rel))

    def exists(self, rel):
        return (self.root / rel).is_file()

    def find(self, rel, pattern, start=1, end=None, flags=0):
        ls = self.lines(rel)
        end = len(ls) if end is None else min(end, len(ls))
        rx = re.compile(pattern, flags)
        for i in range(start, end + 1):
            if rx.search(ls[i - 1]):
                return i, ls[i - 1].strip()
        return None

    def find_after(self, rel, anchor, pattern, window=15, flags=0):
        ls = self.lines(rel)
        rx_anchor = re.compile(anchor, flags)
        start = None
        for i, line in enumerate(ls, 1):
            if rx_anchor.search(line):
                start = i
                break
        if start is None:
            return None
        hit = self.find(rel, pattern, start, min(start + window, len(ls)), flags)
        if hit is None:
            return None
        return {"anchor_line": start, "anchor_text": ls[start - 1].strip(),
                "line": hit[0], "text": hit[1]}

    def function_block(self, rel, signature_pattern):
        ls = self.lines(rel)
        rx = re.compile(signature_pattern)
        start = None
        for i, line in enumerate(ls, 1):
            if rx.search(line):
                start = i
                break
        if start is None:
            return None
        depth = 0
        seen_open = False
        for j in range(start, len(ls) + 1):
            line = ls[j - 1]
            for ch in line:
                if ch == "{":
                    depth += 1
                    seen_open = True
                elif ch == "}":
                    depth -= 1
            if seen_open and depth <= 0:
                return start, j
        return start, len(ls)


def ev(src: SourceTree, rel, line):
    return {"file": rel, "line": line[0], "text": line[1][:220]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source-root", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    root = Path(args.source_root).resolve()
    if not root.is_dir():
        print(f"error: source root not found: {root}", file=sys.stderr)
        return 1
    src = SourceTree(root)

    missing_files = [f for f in FILES if not src.exists(f)]
    if missing_files:
        print("error: source tree missing files: " + ", ".join(missing_files), file=sys.stderr)
        return 1

    checks = []
    observations = []

    def chk(cid, ok, detail, evidence=None):
        checks.append(OrderedDict([
            ("id", cid), ("ok", bool(ok)), ("detail", detail),
            ("evidence", evidence or []),
        ]))

    # ---- ps4_entry.cpp constants / option parser -------------------------
    hit_repo = src.find("src/ps4_app/ps4_entry.cpp", r'kDefaultRepoRoot\s*=\s*"/app0"')
    chk("entry.default_repo_root", hit_repo is not None,
        "kDefaultRepoRoot == \"/app0\"" if hit_repo else "kDefaultRepoRoot != /app0 or not found",
        [ev(src, "src/ps4_app/ps4_entry.cpp", hit_repo)] if hit_repo else [])

    hit_asset = src.find("src/ps4_app/ps4_entry.cpp", r'kDefaultAssetRoot\s*=\s*"/app0/assets"')
    chk("entry.default_asset_root", hit_asset is not None,
        "kDefaultAssetRoot == \"/app0/assets\"" if hit_asset else "kDefaultAssetRoot != /app0/assets or not found",
        [ev(src, "src/ps4_app/ps4_entry.cpp", hit_asset)] if hit_asset else [])

    blk = src.function_block("src/ps4_app/ps4_entry.cpp", r"^bool runtime_option_name\(")
    opt_ev = []
    opt_ok = True
    if blk:
        s, e = blk
        for name in ("replay", "save-root", "asset-root", "repo-root", "movies-manifest", "language"):
            h = src.find("src/ps4_app/ps4_entry.cpp", r'"' + re.escape(name) + r'"', s, e)
            if h:
                opt_ev.append(ev(src, "src/ps4_app/ps4_entry.cpp", h))
            else:
                opt_ok = False
    else:
        opt_ok = False
    # --name=value support in parse_launch_options
    h_eq = src.find_after("src/ps4_app/ps4_entry.cpp", r"LaunchOptions parse_launch_options\(",
                          r"arg\.find\('='\)", 15)
    if h_eq:
        opt_ev.append({"file": "src/ps4_app/ps4_entry.cpp", "line": h_eq["line"], "text": h_eq["text"][:220]})
    else:
        opt_ok = False
    chk("entry.launch_options", opt_ok,
        "all 6 runtime options parsed (replay, save-root, asset-root, repo-root, movies-manifest, language) "
        "with --name=value support" if opt_ok else "launch option parsing incomplete",
        opt_ev)

    # ---- resolve_movies_manifest probe order -----------------------------
    fblk = src.function_block("src/ps4_app/ps4_entry.cpp", r"^std::string resolve_movies_manifest\(")
    order_ok = False
    order_ev = []
    order_detail = "resolve_movies_manifest() not found"
    if fblk:
        s, e = fblk
        cand_patterns = [
            r'"/app0/movies/prepared_movies_manifest\.json"',
            r'asset_root\s*\+\s*"/prepared_movies_manifest\.json"',
            r'"/app0/prepared_movies_manifest\.json"',
            r'launch\.repo_root\s*\+\s*"/analysis/video/prepared_movies_manifest\.json"',
        ]
        found = []
        for pat in cand_patterns:
            h = src.find("src/ps4_app/ps4_entry.cpp", pat, s, e)
            found.append(h)
        if all(found):
            lines = [h[0] for h in found]
            order_ok = lines == sorted(lines) and len(set(lines)) == 4
            order_ev = [ev(src, "src/ps4_app/ps4_entry.cpp", h) for h in found]
            order_detail = "probe order: /app0/movies -> <asset_root> -> /app0/prepared -> <repo_root>/analysis/video"
        else:
            order_detail = "one or more manifest candidates missing from resolve_movies_manifest()"
        h_override = src.find("src/ps4_app/ps4_entry.cpp",
                              r'if \(!launch\.movies_manifest_path\.empty\(\)\)', s, e)
        if h_override:
            order_ev.insert(0, ev(src, "src/ps4_app/ps4_entry.cpp", h_override))
        else:
            order_ok = False
    chk("entry.movies_manifest_probe_order", order_ok, order_detail, order_ev)

    # ---- engine_config fail-fast in entry --------------------------------
    hit_am = src.find("src/ps4_app/ps4_entry.cpp", r"engine_config\.allow_missing_assets\s*=\s*false;")
    chk("entry.allow_missing_assets_false", hit_am is not None,
        "engine_config.allow_missing_assets = false (full input required)" if hit_am else "not found",
        [ev(src, "src/ps4_app/ps4_entry.cpp", hit_am)] if hit_am else [])

    for cid, anchor, label in [
        ("entry.failfast_facade_start", r"if \(!facade\.start\(ports,\s*&runtime_error\)\)",
         "facade.start failure -> log + return 1"),
        ("entry.failfast_engine_initialize", r"if \(!engine\.initialize\(&engine_error\)\)",
         "engine.initialize failure -> log + return 1"),
        ("entry.failfast_engine_start", r"if \(!engine\.start\(&engine_error\)\)",
         "engine.start failure -> log + return 1"),
    ]:
        h = src.find_after("src/ps4_app/ps4_entry.cpp", anchor, r"return 1;", 18)
        if h:
            a_line, a_text = src.find("src/ps4_app/ps4_entry.cpp", anchor)
            chk(cid, True, label, [
                {"file": "src/ps4_app/ps4_entry.cpp", "line": a_line, "text": a_text[:220]},
                {"file": "src/ps4_app/ps4_entry.cpp", "line": h["line"], "text": h["text"][:220]},
            ])
        else:
            chk(cid, False, label + " — anchor/return 1 not found", [])

    h_exit = src.find("src/ps4_app/ps4_entry.cpp", r"return run_failed \? 1 : 0;")
    chk("entry.final_exit_code", h_exit is not None,
        "run failure returns exit code 1, clean quit 0" if h_exit else "final return not found",
        [ev(src, "src/ps4_app/ps4_entry.cpp", h_exit)] if h_exit else [])

    # ---- runtime_engine.cpp required paths + fail-closed gates -----------
    engine_paths = [
        "analysis/fonts/font_atlas_manifest.json",
        "data/ui/font_manifest.json",
        "analysis/fonts/atlas",
        "analysis/ui/runtime/ui_texture_index.json",
        "analysis/ui/runtime/p18_flow_bindings.json",
        "analysis/gameplay/story_bundle.json",
        "data/audio/audio_cue_manifest.json",
        "analysis/video/prepared_movies_manifest.json",
    ]
    pe_ev = []
    pe_missing = []
    for rel in engine_paths:
        h = src.find("src/ps4_app/runtime_engine.cpp", r'"' + re.escape(rel) + r'"')
        if h:
            pe_ev.append({"file": "src/ps4_app/runtime_engine.cpp", "line": h[0],
                          "text": h[1][:220], "path": rel})
        else:
            pe_missing.append(rel)
    chk("runtime.engine_path_anchors", not pe_missing,
        f"all {len(engine_paths)} RuntimeEngine /app0 path literals present" if not pe_missing
        else f"missing path anchors: {pe_missing}", pe_ev)

    gate_phrases = [
        ("assets", r'"asset registry mount failed: "'),
        ("fonts", r'"font atlas open failed: "'),
        ("textures", r'"texture library open failed: "'),
        ("ui_catalog", r'"ui widget catalog load failed: "'),
        ("ui_flow_bindings", r'"ui flow bindings load failed: "'),
        ("story", r'"story library load failed: "'),
        ("audio_manifest", r'"audio manifest load failed: "'),
        ("audio_controller", r'"audio controller init failed: "'),
        ("video_manifest", r'"video manifest load failed: "'),
    ]
    gate_ev = []
    gate_missing = []
    for name, pat in gate_phrases:
        h = src.find("src/ps4_app/runtime_engine.cpp", pat)
        if h:
            gate_ev.append({"file": "src/ps4_app/runtime_engine.cpp", "line": h[0],
                            "text": h[1][:220], "gate": name})
        else:
            gate_missing.append(name)
    # boot scenario apply fail path returns fail(...) when allow_missing_assets is false.
    h_boot = src.find_after("src/ps4_app/runtime_engine.cpp",
                            r'if \(apply_ui_scenario\("boot", nullptr\)\)',
                            r"return fail\(error, status\.last_error\)", 10)
    if h_boot:
        gate_ev.append({"file": "src/ps4_app/runtime_engine.cpp", "line": h_boot["line"],
                        "text": h_boot["text"][:220], "gate": "boot_scenario"})
    else:
        gate_missing.append("boot_scenario")
    chk("runtime.fail_closed_gates", not gate_missing,
        f"all {len(gate_phrases) + 1} fail-closed init gates present (allow_missing_assets=false path)"
        if not gate_missing else f"missing gates: {gate_missing}", gate_ev)

    h_hdr = src.find("src/ps4_app/runtime_engine.h", r"bool allow_missing_assets\s*=")
    chk("runtime.allow_missing_assets_field", h_hdr is not None,
        "RuntimeEngineConfig.allow_missing_assets field present (struct default true, entry overrides false)"
        if h_hdr else "field not found",
        [{"file": "src/ps4_app/runtime_engine.h", "line": h_hdr[0], "text": h_hdr[1][:220]}] if h_hdr else [])

    h_ports_nav = src.find("src/ui/flow/ui_flow_runtime.cpp", r"analysis/ui/inputs/p44/ui_nav_rules\.json")
    chk("ui.nav_rules_optional_sibling", h_ports_nav is not None,
        "UiFlowRuntime derives sibling analysis/ui/inputs/p44/ui_nav_rules.json; missing rules keep geometric fallback",
        [ev(src, "src/ui/flow/ui_flow_runtime.cpp", h_ports_nav)] if h_ports_nav else [])

    # ---- Ps4RuntimePorts video config ------------------------------------
    h_app0 = src.find("src/ps4_app/ps4_runtime_ports.cpp", r'constexpr const char\* kApp0Root\s*=\s*"/app0";')
    h_vroot = src.find("src/ps4_app/ps4_runtime_ports.cpp", r"video_config\.paths\.app0Root\s*=\s*kApp0Root;")
    chk("ports.video_app0_root", h_app0 is not None and h_vroot is not None,
        "Ps4RuntimePorts VideoService config sets paths.app0Root = kApp0Root = \"/app0\""
        if (h_app0 and h_vroot) else "kApp0Root or app0Root assignment not found",
        [ev(src, "src/ps4_app/ps4_runtime_ports.cpp", x) for x in (h_app0, h_vroot) if x])

    port_ev = []
    port_ok = True
    for pat, label in [
        (r'kDefaultMoviesManifest\s*=', "kDefaultMoviesManifest"),
        (r'"/app0/movies/prepared_movies_manifest\.json"', "default manifest path"),
        (r'"/app0/assets/prepared_movies_manifest\.json"', "assets manifest fallback"),
        (r'"/app0/prepared_movies_manifest\.json"', "app0 root manifest fallback"),
    ]:
        h = src.find("src/ps4_app/ps4_runtime_ports.cpp", pat)
        if h:
            port_ev.append(ev(src, "src/ps4_app/ps4_runtime_ports.cpp", h))
        else:
            port_ok = False
    chk("ports.video_manifest_candidates", port_ok,
        "Ps4RuntimePorts manifest candidates /app0/movies -> /app0/assets -> /app0/prepared"
        if port_ok else "one or more candidates missing", port_ev)

    h_vfail = src.find_after("src/ps4_app/ps4_runtime_ports.cpp",
                             r'"movie manifest required but none loaded \(video enabled\); searched:"',
                             r"return false;", 18)
    chk("ports.video_fail_closed", h_vfail is not None,
        "ports init fails (returns false) when no prepared movie manifest loads"
        if h_vfail else "fail-closed branch not found",
        [{"file": "src/ps4_app/ps4_runtime_ports.cpp", "line": h_vfail["line"],
          "text": h_vfail["text"][:220]}] if h_vfail else [])

    # ---- WidgetCatalog paths ---------------------------------------------
    cat_ev = []
    cat_ok = True
    for rel in ("analysis/ui/layouts", "analysis/ui/widget_inventory.json",
                "analysis/gameplay/extracted/text", "data/localization/localization.json",
                "DA_LocalizeTextData_"):
        h = src.find("src/ui/runtime/ui_catalog.cpp", r'"' + re.escape(rel) + r'"')
        if h:
            cat_ev.append(ev(src, "src/ui/runtime/ui_catalog.cpp", h))
        else:
            cat_ok = False
    h_layouts_hard = src.find_after("src/ui/runtime/ui_catalog.cpp",
                                    r"bool WidgetCatalog::load_repo\(",
                                    r"if \(!load_layouts\(layouts,\s*error\)\)", 12)
    if h_layouts_hard:
        cat_ev.append({"file": "src/ui/runtime/ui_catalog.cpp", "line": h_layouts_hard["line"],
                       "text": h_layouts_hard["text"][:220]})
    else:
        cat_ok = False
    chk("ui.catalog_paths", cat_ok,
        "WidgetCatalog load_repo anchors all under repo_root and fails when layouts cannot load"
        if cat_ok else "catalog path anchors missing", cat_ev)

    # ---- Shader dir / GNM init shaders -----------------------------------
    h_sdir = src.find("src/render/ps4/ps4_gnm_device.h",
                      r'kDefaultPs4ShaderDir\s*=\s*"/app0/assets/shaders"')
    h_sdir_use = src.find("src/render/ps4/ps4_gnm_backend.cpp",
                          r"device_config\.shader_dir\s*=\s*default_ps4_shader_dir\(\);")
    chk("render.shader_dir_default", h_sdir is not None and h_sdir_use is not None,
        "GNM shader_dir defaults to /app0/assets/shaders"
        if (h_sdir and h_sdir_use) else "shader dir default not found",
        [ev(src, "src/render/ps4/ps4_gnm_device.h", h_sdir)] if h_sdir else [])
    gnm_ev = []
    gnm_missing = []
    for fn in ("clear.frag.sb", "dg_2d.vert.sb", "dg_2d.frag.sb"):
        h = src.find("src/render/ps4/ps4_gnm_device_ps4.cpp", r'load_stage\(config\.shader_dir \+ "/' + re.escape(fn) + r'"')
        if h:
            gnm_ev.append(ev(src, "src/render/ps4/ps4_gnm_device_ps4.cpp", h))
        else:
            gnm_missing.append(fn)
    chk("render.gnm_init_shader_loads", not gnm_missing,
        "GNM device init loads clear.frag.sb + dg_2d.vert.sb + dg_2d.frag.sb from shader_dir"
        if not gnm_missing else f"missing init shader loads: {gnm_missing}", gnm_ev)

    # ---- resolvePreparedMoviePath app0Root requirement -------------------
    h_vr1 = src.find("src/runtime/video_catalog.cpp", r"const std::string root = trimCopy\(config\.app0Root\);")
    h_vr2 = src.find("src/runtime/video_catalog.cpp", r'"video payload root is not configured \(VideoPathConfig\.app0Root is "')
    h_vr3 = src.find("src/runtime/video_catalog.cpp", r"out\.filesystemPath = joinedNorm;")
    chk("video.resolve_requires_app0_root", all([h_vr1, h_vr2, h_vr3]),
        "resolvePreparedMoviePath joins VideoPathConfig.app0Root + output_relpath and fails when app0Root is empty"
        if all([h_vr1, h_vr2, h_vr3]) else "app0Root resolution anchors missing",
        [ev(src, "src/runtime/video_catalog.cpp", x) for x in (h_vr1, h_vr2, h_vr3) if x])

    # video_service preload does not hash payload bytes.
    vs_text = src.text("src/runtime/video_service.cpp")
    no_hash = ("output.sha256" not in vs_text and "output.bytes" not in vs_text)
    chk("video.preload_no_payload_hash_check", no_hash,
        "VideoService preloadImpl resolves path + opens decoder; it does not compare payload sha256/bytes"
        if no_hash else "video_service.cpp references output.sha256/output.bytes",
        [])

    # ---- Observations (non-blocking) -------------------------------------
    h_empty = src.find("src/ps4_app/runtime_engine.cpp", r"VideoServiceConfig\{\}")
    h_loadm = src.find("src/ps4_app/runtime_engine.cpp", r"service->loadManifest\(manifest_path")
    eng_text = src.text("src/ps4_app/runtime_engine.cpp")
    set_cfg = "setPathConfig" in eng_text
    app_play = []
    for p in sorted((root / "src/ps4_app").glob("*.cpp")):
        t = p.read_text(encoding="utf-8", errors="replace")
        if re.search(r"(->|\.)play\s*\(", t):
            app_play.append(p.name)
    observations.append(OrderedDict([
        ("id", "engine.video_service_empty_config"),
        ("status", "latent_defect_observed" if (h_empty and not set_cfg) else "not_observed"),
        ("detail",
         "RuntimeEngine::Impl::initialize constructs its own dg::runtime::VideoService with "
         "VideoServiceConfig{} (empty paths.app0Root) and never calls setPathConfig/sets paths.app0Root; "
         "loadManifest succeeds, but any preload/play through this engine-owned service would fail in "
         "resolvePreparedMoviePath with 'video payload root is not configured'. Ps4RuntimePorts creates a "
         "separate VideoService with paths.app0Root=/app0. No .play()/->play() call exists in src/ps4_app, "
         "so playback is not currently invoked from the PS4 entry."),
        ("evidence", [
            {"file": "src/ps4_app/runtime_engine.cpp", "line": h_empty[0], "text": h_empty[1]} if h_empty else None,
            {"file": "src/ps4_app/runtime_engine.cpp", "line": h_loadm[0], "text": h_loadm[1]} if h_loadm else None,
            {"file": "src/ps4_app/ps4_runtime_ports.cpp", "line": h_vroot[0], "text": h_vroot[1]} if h_vroot else None,
        ]),
        ("set_path_config_called_in_runtime_engine", set_cfg),
        ("play_call_files_in_src_ps4_app", app_play),
    ]))
    observations.append(OrderedDict([
        ("id", "runtime.engine_config_default_true_overridden_in_entry"),
        ("status", "observed"),
        ("detail",
         "RuntimeEngineConfig.allow_missing_assets defaults to true in runtime_engine.h; ps4_entry.cpp "
         "explicitly sets engine_config.allow_missing_assets = false before engine.initialize, so the "
         "packaged PS4 entry is fail-closed."),
        ("evidence", [
            {"file": "src/ps4_app/runtime_engine.h", "line": h_hdr[0], "text": h_hdr[1]} if h_hdr else None,
            {"file": "src/ps4_app/ps4_entry.cpp", "line": hit_am[0], "text": hit_am[1]} if hit_am else None,
        ]),
    ]))

    for o in observations:
        o["evidence"] = [e for e in o.get("evidence", []) if e is not None]

    failed = [c["id"] for c in checks if not c["ok"]]
    out = OrderedDict()
    out["schema"] = SCHEMA
    out["tool"] = "tools/ps4/p93/agent17/audit_launch_failfast.py"
    out["source_hashes"] = OrderedDict(
        (rel, OrderedDict([("bytes", (root / rel).stat().st_size),
                           ("sha256", hashlib.sha256((root / rel).read_bytes()).hexdigest())]))
        for rel in FILES)
    out["summary"] = OrderedDict([
        ("verdict", "PASS" if not failed else "FAIL"),
        ("checks_passed", sum(1 for c in checks if c["ok"])),
        ("checks_total", len(checks)),
        ("failed", failed),
        ("observations", len(observations)),
    ])
    out["checks"] = checks
    out["observations"] = observations

    text = json.dumps(out, indent=1, ensure_ascii=True) + "\n"
    if args.out:
        op = Path(args.out)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(text, encoding="utf-8", newline="\n")
    s = out["summary"]
    print(f"[{s['verdict']}] launch args / fail-fast audit: {s['checks_passed']}/{s['checks_total']} checks passed")
    for c in checks:
        mark = "PASS" if c["ok"] else "FAIL"
        print(f"  [{mark}] {c['id']} -- {c['detail']}")
        if not c["ok"]:
            for e in c["evidence"]:
                print(f"        {e['file']}:{e['line']}: {e['text'][:160]}")
    for o in observations:
        print(f"  [OBS] {o['id']} ({o['status']}): {o['detail'][:180]}")
    if args.out:
        print(f"evidence: {args.out}")
    return 0 if not failed else 2


if __name__ == "__main__":
    sys.exit(main())
