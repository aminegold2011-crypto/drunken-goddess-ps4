#!/usr/bin/env python3
"""p95 crash-fix gate for the PS4 interim TEST package crash (agent-21 helper).

Fail-closed, evidence-backed checker for the user-reported PS4 crash of the
gofile interim TEST-only package
``TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg``
(2,783,248,384 B, sha256 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191).

Root cause (independently reproduced from the interim extract / fixed root
runtime-package-closure runs and the two packaged ELF identities):

* The interim /app0 tree is missing exactly three boot-required inputs:
    - analysis/gameplay/blueprint_probe.json   f65d1295... (Boot.umap map/asset resolution)
    - analysis/gameplay/extracted/event_scripts/title.json f393fbe3... (CS_Title_NewGame)
    - analysis/video/video_inventory.json      a706f8b9... (boot logo playback)
* Host boot closure on the interim extract fails 14/20 with
  ``AssetMissing: missing asset: Boot.umap``; removing title.json fails with
  ``AssetMissing: missing asset: CS_Title_NewGame``; removing video_inventory.json
  fails with ``MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4``.
* The fixed root (3 files present) passes 50/50 closure checks, boot reaches
  title (phase=title, 2482 ticks) and all 8 runtime stages render non-blank.
* Both the interim ELF (d6942f9a, 7,950,664 B) and the final ELF (be81fbd2,
  8,424,520 B) embed all three paths; the final ELF additionally embeds
  ``/analysis/video/prepared_movies_manifest.json`` for the uniform720 manifest.

This is the p95-side evidence gate only (agent-12's verifier covers PKG
identity/extract/ELF reproduction). It never claims the crash is fixed in a
final package unless a final-package extract/closure is supplied and passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

BOOT_FILES = {
    "analysis/gameplay/blueprint_probe.json":
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    "analysis/gameplay/extracted/event_scripts/title.json":
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    "analysis/video/video_inventory.json":
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
}
EXPECTED_INTERIM_EXTRA = {
    "eboot.bin",
    "sce_module/libc.prx",
    "sce_module/libSceFios2.prx",
    "sce_sys/keystone",
    "sce_sys/about/right.sprx",
}
INTERIM_ELF_SHA = "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35"
INTERIM_ELF_BYTES = 7950664
FINAL_ELF_SHA = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
FINAL_ELF_BYTES = 8424520
FINAL_MANIFEST_STRING = "/analysis/video/prepared_movies_manifest.json"
SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
SHADER_MANIFEST_BYTES = 3059
UNIFORM720_POLICY = "uniform720"
UNIFORM720_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
UNIFORM720_OUTPUT_BYTES = 118386369
UNIFORM720_MANIFEST_SHA_PINS = {
    "4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da",
}
MANIFEST_COPIES = (
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
)
STALE_ACTION_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def norm_list(path: Path) -> set[str]:
    out = set()
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        s = line.strip().replace("\\", "/").lstrip("./")
        if s:
            out.add(s)
    return out


def elf_strings(path: Path, needles: list[str]) -> dict:
    data = path.read_bytes()
    found = {}
    for n in needles:
        nb = n.encode("utf-8", "ignore")
        found[n] = data.count(nb)
    return {
        "path": str(path),
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "strings": found,
    }


def closure_summary(j: dict) -> dict:
    st = j.get("status_final") or {}
    return {
        "passed": j.get("passed"),
        "checks_passed": j.get("checks_passed"),
        "checks_total": j.get("checks_total"),
        "init_error": j.get("init_error") or "",
        "start_error": j.get("start_error") or "",
        "boot_slice_ok": st.get("boot_slice_ok"),
        "boot_reached_title": st.get("boot_reached_title"),
        "boot_phase": st.get("boot_phase"),
        "boot_ticks": st.get("boot_ticks"),
        "stages": len(j.get("stages") or []),
        "renders": len(j.get("renders") or []),
        "assets_mounted_entries": st.get("asset_entries"),
    }


def manifest_check(root: Path) -> list[dict]:
    checks = []
    copies = {}
    for rel in MANIFEST_COPIES:
        p = root / rel
        copies[rel] = sha256_file(p) if p.is_file() else None
    present = all(v is not None for v in copies.values())
    same = present and len(set(copies.values())) == 1
    detail = {"copies_sha256": copies, "present": present, "identical": same}
    mpath = root / MANIFEST_COPIES[0]
    if not present:
        checks.append({"id": "final_pkg_uniform720_manifests", "ok": False,
                       "detail": detail})
        return checks
    m = load_json(mpath)
    videos = m.get("videos") or []
    summary = m.get("summary") or {}
    res = sorted({f"{v.get('output', {}).get('width')}x{v.get('output', {}).get('height')}"
                  for v in videos})
    pack = summary.get("pack_digest_sha256")
    sha = copies[MANIFEST_COPIES[0]]
    ok = (
        same
        and m.get("schema") == "dgps4.prepared-movies.v1"
        and m.get("policy") == UNIFORM720_POLICY
        and len(videos) == 85
        and res == ["1280x720"]
        and summary.get("output_bytes") == UNIFORM720_OUTPUT_BYTES
        and pack == UNIFORM720_PACK_DIGEST
        and (sha in UNIFORM720_MANIFEST_SHA_PINS or pack == UNIFORM720_PACK_DIGEST)
    )
    detail.update({
        "schema": m.get("schema"),
        "policy": m.get("policy"),
        "videos": len(videos),
        "output_resolutions": res,
        "output_bytes": summary.get("output_bytes"),
        "pack_digest_sha256": pack,
        "sha_pin_4525faa9": sha in UNIFORM720_MANIFEST_SHA_PINS,
    })
    checks.append({"id": "final_pkg_uniform720_manifests", "ok": bool(ok),
                   "detail": detail})
    return checks


def evaluate(args, interim_set=None, fixed_set=None, closures=None,
             elf_override=None) -> dict:
    checks = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    fixed_set = fixed_set if fixed_set is not None else norm_list(Path(args.fixed_root_list))
    interim_set = interim_set if interim_set is not None else norm_list(Path(args.interim_root_list))

    # 1/2: tree diff root cause
    fixed_only = sorted(fixed_set - interim_set)
    interim_only = sorted(interim_set - fixed_set)
    missing_ok = all(f not in interim_set and f in fixed_set for f in BOOT_FILES)
    add("interim_missing_three_boot_files", missing_ok, {
        "required": sorted(BOOT_FILES),
        "fixed_files": len(fixed_set),
        "interim_files": len(interim_set),
    })
    add("root_vs_interim_diff_exact", fixed_only == sorted(BOOT_FILES)
        and set(interim_only) == EXPECTED_INTERIM_EXTRA, {
        "fixed_only": fixed_only,
        "interim_only": interim_only,
        "expected_interim_only": sorted(EXPECTED_INTERIM_EXTRA),
    })

    # 3-6: closure runs
    cdir = Path(args.closure_dir)

    def cl(name):
        if closures is not None and name in closures:
            return closures[name]
        return load_json(cdir / name)

    interim = cl("agent15_closure_interim.json")
    root = cl("agent15_closure_root.json")
    no_title = cl("agent15_case_no_title_scripts.json")
    no_video = cl("agent15_case_no_video_inventory.json")
    si, sr = closure_summary(interim), closure_summary(root)
    sn, sv = closure_summary(no_title), closure_summary(no_video)
    add("interim_closure_fails_boot_umap",
        si["passed"] is False and si["boot_slice_ok"] is False
        and "AssetMissing: missing asset: Boot.umap" in si["start_error"]
        and isinstance(si["checks_passed"], int) and isinstance(si["checks_total"], int)
        and si["checks_passed"] < si["checks_total"], si)
    add("no_title_control_fails_cs_title_newgame",
        sn["passed"] is False and sn["boot_slice_ok"] is False
        and "AssetMissing: missing asset: CS_Title_NewGame" in sn["start_error"], sn)
    add("no_video_inventory_control_fails_mediaplayback",
        sv["passed"] is False and sv["boot_slice_ok"] is False
        and "MediaPlaybackFailed" in sv["start_error"]
        and "analysis/video/video_inventory.json" in sv["start_error"], sv)
    add("fixed_root_closure_passes",
        sr["passed"] is True and sr["checks_passed"] == sr["checks_total"]
        and (sr["checks_total"] or 0) >= 50 and sr["boot_slice_ok"] is True
        and sr["boot_reached_title"] is True and sr["boot_phase"] == "title"
        and sr["stages"] == 8 and sr["assets_mounted_entries"] == 2681, sr)

    # 7-10: ELF identities and embedded boot paths
    needles = sorted(BOOT_FILES) + ["Boot.umap", "CS_Title_NewGame",
                                    FINAL_MANIFEST_STRING]
    if elf_override is not None:
        ei, ef = elf_override
    else:
        ei = elf_strings(Path(args.interim_elf), needles)
        ef = elf_strings(Path(args.final_elf), needles)
    add("interim_elf_identity",
        ei["sha256"] == INTERIM_ELF_SHA and ei["bytes"] == INTERIM_ELF_BYTES, ei)
    add("final_elf_identity",
        ef["sha256"] == FINAL_ELF_SHA and ef["bytes"] == FINAL_ELF_BYTES, ef)
    add("both_elfs_embed_three_boot_paths",
        all(ei["strings"][f] > 0 and ef["strings"][f] > 0 for f in BOOT_FILES)
        and ei["strings"]["Boot.umap"] > 0 and ef["strings"]["Boot.umap"] > 0
        and ei["strings"]["CS_Title_NewGame"] > 0
        and ef["strings"]["CS_Title_NewGame"] > 0,
        {"interim": ei["strings"], "final": ef["strings"]})
    add("final_elf_adds_analysis_manifest_path",
        ef["strings"][FINAL_MANIFEST_STRING] > 0
        and ei["strings"][FINAL_MANIFEST_STRING] == 0,
        {"final": ef["strings"][FINAL_MANIFEST_STRING],
         "interim": ei["strings"][FINAL_MANIFEST_STRING]})

    # 11: shader manifest pin (+ optional shader dir hashes)
    if args.shader_manifest:
        sp = Path(args.shader_manifest)
        sm_sha = sha256_file(sp)
        sm = load_json(sp)
        shaders = sm.get("shaders") or []
        sm_ok = (sm_sha == SHADER_MANIFEST_SHA and sp.stat().st_size == SHADER_MANIFEST_BYTES
                 and len(shaders) == 7)
        sdet = {"sha256": sm_sha, "bytes": sp.stat().st_size, "shaders": len(shaders)}
        if sm_ok and args.shader_dir:
            sd = Path(args.shader_dir)
            mismatches = []
            for s in shaders:
                fp = sd / s["file"]
                if not fp.is_file() or sha256_file(fp) != s["sha256"] or fp.stat().st_size != s["size"]:
                    mismatches.append(s["file"])
            sm_ok = not mismatches
            sdet["shader_dir_mismatches"] = mismatches
        add("shader_manifest_pin_8cfd506e", sm_ok, sdet)

    # 12: candidate tree boot pins + manifest observation
    if args.candidate_root:
        cr = Path(args.candidate_root)
        pins = {}
        ok = True
        for rel, want in BOOT_FILES.items():
            fp = cr / rel
            got = sha256_file(fp) if fp.is_file() else None
            pins[rel] = {"sha256": got, "matches_pin": got == want}
            ok = ok and got == want
        mp = cr / "analysis/video/prepared_movies_manifest.json"
        msha = sha256_file(mp) if mp.is_file() else None
        pol = None
        if msha:
            try:
                pol = load_json(mp).get("policy")
            except Exception:
                pol = "unparseable"
        add("candidate_tree_boot_pins_match", ok, {
            "boot_pins": pins,
            "candidate_prepared_movies_manifest": {
                "sha256": msha,
                "policy": pol,
                "is_uniform720_pin": msha in UNIFORM720_MANIFEST_SHA_PINS,
                "is_stale_action_1df0c144": msha == STALE_ACTION_MANIFEST_SHA,
            },
        })

    # 13-15: optional final package extract/closure proof
    final_checks_passed = None
    if args.final_pkg_root_dir:
        fr = Path(args.final_pkg_root_dir)
        fpins = {}
        fok = True
        for rel, want in BOOT_FILES.items():
            fp = fr / rel
            got = sha256_file(fp) if fp.is_file() else None
            fpins[rel] = {"sha256": got, "matches_pin": got == want}
            fok = fok and got == want
        add("final_pkg_boot_files_pinned", fok, fpins)
        checks.extend(manifest_check(fr))
        if args.final_closure:
            fj = load_json(Path(args.final_closure))
            fs = closure_summary(fj)
            add("final_pkg_closure_passes",
                fs["passed"] is True and fs["boot_slice_ok"] is True
                and fs["boot_reached_title"] is True and fs["boot_phase"] == "title"
                and fs["stages"] >= 8 and (fs["checks_passed"] == fs["checks_total"]),
                fs)
        else:
            add("final_pkg_closure_passes", False,
                {"error": "no --final-closure supplied; final package runtime boot closure unproven"})
        final_checks_passed = all(c["ok"] for c in checks
                                  if c["id"].startswith("final_pkg_"))
    else:
        add("final_pkg_boot_files_pinned", False,
            {"error": "no --final-pkg-root-dir supplied; no published final package extract verified"})
        add("final_pkg_uniform720_manifests", False,
            {"error": "no --final-pkg-root-dir supplied"})
        add("final_pkg_closure_passes", False,
            {"error": "no --final-closure supplied"})
        final_checks_passed = False

    root_cause_ids = [c for c in checks if not c["id"].startswith("final_pkg_")]
    root_cause_proven = all(c["ok"] for c in root_cause_ids)
    final_fix_verified = bool(final_checks_passed)
    require_final = bool(args.require_final_package)
    verdict_ok = root_cause_proven and (final_fix_verified or not require_final)
    if not root_cause_proven:
        verdict = "CRASH_ROOT_CAUSE_UNPROVEN"
    elif final_fix_verified:
        verdict = "CRASH_FIX_VERIFIED_IN_FINAL_PKG"
    elif require_final:
        verdict = "BLOCKED_NO_VERIFIED_FINAL_PKG"
    else:
        verdict = "ROOT_CAUSE_PROVEN_FINAL_PKG_PENDING"
    out = {
        "schema": "dgps4.p95.crash-gate.agent21.v1",
        "tool": "tools/ps4/release_gate/p95_crash_gate_agent21.py",
        "helper": "agent-21",
        "task": "p95",
        "interim_package": {
            "name": "TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg",
            "bytes": 2783248384,
            "sha256": "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191",
            "url": "https://gofile.io/d/izfkEH6A",
        },
        "checks": checks,
        "summary": {
            "checks_total": len(checks),
            "checks_passed": sum(1 for c in checks if c["ok"]),
            "checks_failed": sum(1 for c in checks if not c["ok"]),
            "failed_ids": [c["id"] for c in checks if not c["ok"]],
            "crash_root_cause_proven": root_cause_proven,
            "final_package_fix_verified": final_fix_verified,
            "require_final_package": require_final,
            "verdict": verdict,
            "gate_exit_zero": verdict_ok,
        },
    }
    return out


def md_report(out: dict) -> str:
    s = out["summary"]
    lines = [
        "# p95 crash-gate evidence - user PS4 crash on interim TEST package (agent-21)",
        "",
        f"- Verdict: **{s['verdict']}**",
        f"- Checks: {s['checks_passed']}/{s['checks_total']} passed; failed: {s['failed_ids']}",
        f"- Crash root cause proven: **{s['crash_root_cause_proven']}**; "
        f"fix verified in final package: **{s['final_package_fix_verified']}**",
        "",
        "Interim package: `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, "
        "2,783,248,384 B, sha256 `6c411665...3191`, https://gofile.io/d/izfkEH6A",
        "",
        "| Check | OK | Detail |",
        "| --- | --- | --- |",
    ]
    for c in out["checks"]:
        d = json.dumps(c["detail"], sort_keys=True, separators=(",", ":"))
        if len(d) > 220:
            d = d[:217] + "..."
        lines.append(f"| {c['id']} | {'PASS' if c['ok'] else 'FAIL'} | `{d}` |")
    lines.append("")
    return "\n".join(lines)


def negative_controls(args) -> tuple[bool, list[dict]]:
    """Mutate temp copies of the evidence and require the matching check to fail."""
    base = evaluate(args)
    by_id = {c["id"]: c["ok"] for c in base["checks"]}
    controls = []
    with tempfile.TemporaryDirectory(prefix="p95_crash_neg_") as td:
        tdp = Path(td)
        cdir = Path(args.closure_dir)

        def closure_map():
            return {n: load_json(cdir / n) for n in (
                "agent15_closure_interim.json", "agent15_closure_root.json",
                "agent15_case_no_title_scripts.json", "agent15_case_no_video_inventory.json")}

        # 1: put one boot file into the interim list
        interim = norm_list(Path(args.interim_root_list))
        interim.add(sorted(BOOT_FILES)[0])
        o = evaluate(args, interim_set=interim)
        ok = by_id["interim_missing_three_boot_files"] and not {c["id"]: c["ok"] for c in o["checks"]}["interim_missing_three_boot_files"]
        controls.append({"id": "interim_list_contains_boot_file", "ok": ok})

        # 2: break fixed-root closure pass
        cm = closure_map()
        cm["agent15_closure_root.json"]["passed"] = False
        o = evaluate(args, closures=cm)
        ok = by_id["fixed_root_closure_passes"] and not {c["id"]: c["ok"] for c in o["checks"]}["fixed_root_closure_passes"]
        controls.append({"id": "fixed_root_closure_flipped_failed", "ok": ok})

        # 3: interim closure error changed
        cm = closure_map()
        cm["agent15_closure_interim.json"]["start_error"] = "some other error"
        o = evaluate(args, closures=cm)
        ok = by_id["interim_closure_fails_boot_umap"] and not {c["id"]: c["ok"] for c in o["checks"]}["interim_closure_fails_boot_umap"]
        controls.append({"id": "interim_closure_error_swapped", "ok": ok})

        # 4: no-title control made to pass
        cm = closure_map()
        cm["agent15_case_no_title_scripts.json"]["passed"] = True
        o = evaluate(args, closures=cm)
        ok = by_id["no_title_control_fails_cs_title_newgame"] and not {c["id"]: c["ok"] for c in o["checks"]}["no_title_control_fails_cs_title_newgame"]
        controls.append({"id": "no_title_control_flipped_pass", "ok": ok})

        # 5: final ELF tampered (copy + flip byte)
        efi = elf_strings(Path(args.interim_elf), sorted(BOOT_FILES) + ["Boot.umap", "CS_Title_NewGame", FINAL_MANIFEST_STRING])
        bad = tdp / "tampered.elf"
        data = bytearray(Path(args.final_elf).read_bytes())
        data[-1] ^= 0xFF
        bad.write_bytes(bytes(data))
        eff = elf_strings(bad, sorted(BOOT_FILES) + ["Boot.umap", "CS_Title_NewGame", FINAL_MANIFEST_STRING])
        o = evaluate(args, elf_override=(efi, eff))
        ok = by_id["final_elf_identity"] and not {c["id"]: c["ok"] for c in o["checks"]}["final_elf_identity"]
        controls.append({"id": "final_elf_byte_tampered", "ok": ok})

    return all(c["ok"] for c in controls), controls


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fixed-root-list", required=True)
    ap.add_argument("--interim-root-list", required=True)
    ap.add_argument("--interim-elf", required=True)
    ap.add_argument("--final-elf", required=True)
    ap.add_argument("--closure-dir", required=True)
    ap.add_argument("--shader-manifest")
    ap.add_argument("--shader-dir")
    ap.add_argument("--candidate-root")
    ap.add_argument("--final-pkg-root-dir")
    ap.add_argument("--final-closure")
    ap.add_argument("--require-final-package", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--negative-controls", action="store_true")
    args = ap.parse_args()
    if args.negative_controls:
        ok, controls = negative_controls(args)
        for c in controls:
            print(f"{'PASS' if c['ok'] else 'FAIL'} {c['id']}")
        print(f"p95_crash_gate_agent21 negative-controls: {sum(c['ok'] for c in controls)}/{len(controls)} passed all_controls_ok={ok}")
        return 0 if ok else 1
    out = evaluate(args)
    text = json.dumps(out, indent=2, sort_keys=False) + "\n"
    if args.json_out:
        Path(args.json_out).write_text(text, encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md_report(out), encoding="utf-8")
    s = out["summary"]
    print(f"p95_crash_gate_agent21: verdict={s['verdict']} checks={s['checks_passed']}/{s['checks_total']} "
          f"root_cause_proven={s['crash_root_cause_proven']} final_pkg_fix_verified={s['final_package_fix_verified']} "
          f"failed={s['failed_ids']}")
    return 0 if s["gate_exit_zero"] else 2


if __name__ == "__main__":
    sys.exit(main())
