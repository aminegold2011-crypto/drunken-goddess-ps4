#!/usr/bin/env python3
"""agent-39 par01 P01-B: assemble compact parity evidence from fresh downloads,
PkgTool extractions, boot-slice runs, manifest checks and ELF/eboot byte scans."""
from __future__ import annotations
import hashlib, json, sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
D = Path(r"D:/p01b_a39")
W = Path(r"C:/dgps4-a39/work")
OUT = Path(r"C:/dgps4-a39/work/p01b_a39/out")
OUT.mkdir(parents=True, exist_ok=True)

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

def read_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))

def count_log(p: Path):
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    return {
        "lines": len(lines),
        "ok": sum(1 for l in lines if l.startswith("[OK]")),
        "fail": sum(1 for l in lines if l.startswith("[FAIL]") or "[ERROR]" in l),
        "first": lines[:2], "last": lines[-2:],
    }

# ---------- 1. Fresh downloads + package validation ----------
pkg = {}
for label, dl in (("canonical", "dl_canon"), ("interim", "dl_interim")):
    d = read_json(D / dl / "download.json")
    dlr = d["download"]
    pkg[label] = {
        "gofile": "https://gofile.io/d/mIkbc6ge" if label == "canonical" else "https://gofile.io/d/izfkEH6A",
        "file_name": d["resolve"]["file"]["name"], "download_bytes": dlr["bytes"], "download_sha256": dlr["sha256"],
        "download_md5": dlr["md5"], "http_status": dlr["http_status"],
        "dest": dlr["dest"],
        "pkg_validate": count_log(D / dl / "pkg_validate.log"),
        "pkg_listentries": count_log(D / dl / "pkg_listentries.log"),
    }
ur = read_json(D / "analysis/uroot_compare.json")
pkg["uroot_diff"] = {
    "canonical": {"files": ur["canonical"]["files"], "bytes": ur["canonical"]["bytes"], "top": ur["canonical"]["top"],
                  "boot_pins": ur["canonical"]["boot_pins"]},
    "interim": {"files": ur["interim"]["files"], "bytes": ur["interim"]["bytes"], "top": ur["interim"]["top"],
                "boot_pins": ur["interim"]["boot_pins"]},
    "only_canonical": ur["diff"]["only_canonical"],
    "only_interim": ur["diff"]["only_interim"],
    "changed": ur["diff"]["changed"],
    "shader_files_canonical": ur["canonical"]["shader_files"],
    "shader_files_interim": ur["interim"]["shader_files"],
    "same_manifest_files": {k: {"canonical": ur["canonical"].get(k), "interim": ur["interim"].get(k)}
                             for k in ("data/config/boot_config.json", "analysis/fonts/font_atlas_manifest.json",
                                       "data/ui/font_manifest.json", "analysis/ui/runtime/ui_texture_index.json",
                                       "analysis/ui/runtime/p18_flow_bindings.json", "analysis/gameplay/story_bundle.json",
                                       "data/audio/audio_cue_manifest.json", "assets/manifest.json")},
    "prepared_manifest_files": {k: {"canonical": ur["canonical"].get(k), "interim": ur["interim"].get(k)}
                                 for k in ("assets/prepared_movies_manifest.json",
                                           "analysis/video/prepared_movies_manifest.json",
                                           "movies/prepared_movies_manifest.json")},
}
# keep only changed entries (full only lists already above)
pkg["uroot_diff"]["changed"] = [
    {"path": c["path"], "canonical": c["canonical"], "interim": c["interim"]} for c in ur["diff"]["changed"]
]

# ---------- 2. Boot-slice runs ----------
RUNS = [
    ("source_5ad3c14a_clean", "src5ad"),
    ("canonical_uroot_full", "canon_full"),
    ("canonical_uroot_verify_golden", "canon_golden"),
    ("interim_uroot_full", "interim_full"),
    ("interim_uroot_plus_3_canonical_pins", "interim_plus_3pins"),
    ("canonical_uroot_minus_blueprint_probe", "neg_no_pin1"),
    ("canonical_uroot_minus_title_json", "neg_no_pin2"),
    ("canonical_uroot_minus_video_inventory", "neg_no_pin3"),
    ("canonical_uroot_with_stale_interim_manifest", "canon_stale_manifest"),
]
runs = {}
for name, d in RUNS:
    s = read_json(D / "bootslice_run" / d / "summary.json")
    runs[name] = {
        "ok": s["ok"], "reached_title": s["reached_title"], "final_phase": s["final_phase"],
        "entered_states": s["entered_states"], "ticks": s["ticks"],
        "simulated_seconds": s["simulated_seconds"],
        "trace_lines": s["trace"]["lines"], "trace_hash": s["trace"]["hash"],
        "assets_loaded": f"{sum(1 for a in s['assets'] if a.get('loaded'))}/{len(s['assets'])}",
        "error_code": s["error_code"], "error": s["error"],
        "logo": s["logo"], "warnings": s["warnings"],
        "media": [{k: m.get(k) for k in ("name", "variant", "uri", "data_size", "sha256", "duration_seconds",
                                         "width", "height", "metadata_verified", "payload_present", "detail")} for m in s.get("media", [])],
        "golden_format": s.get("golden_format"), "golden_entry_count": s.get("golden_entry_count"),
        "summary_path": str(D / "bootslice_run" / d / "summary.json"),
    }
    log = D / "analysis" / f"bootslice_{'canon_full' if d == 'canon_full' else 'canon_golden' if d == 'canon_golden' else 'interim_full' if d == 'interim_full' else 'interim_plus_3pins' if d == 'interim_plus_3pins' else 'canon_stale_manifest' if d == 'canon_stale_manifest' else 'neg_no_pin1' if d == 'neg_no_pin1' else 'neg_no_pin2' if d == 'neg_no_pin2' else 'neg_no_pin3'}.txt"
    if log.is_file():
        runs[name]["cli_log"] = log.read_text(encoding="utf-8", errors="replace").splitlines()

# canonical asset list detail (from canonical summary)
cs = read_json(D / "bootslice_run/canon_golden/summary.json")
runs["canonical_assets"] = [
    {"asset_id": a["asset_id"], "kind": a["kind"], "role": a["role"], "primary_source": a["primary_source"],
     "present": a["present"], "loaded": a["loaded"], "bytes": a["bytes"], "sha256": a["sha256"]}
    for a in cs["assets"]
]
runs["canonical_ui_screens"] = cs.get("ui_screens")
runs["canonical_languages"] = cs.get("languages")

# ---------- 3. Prepared movie manifest parity ----------
mv = read_json(D / "analysis/manifest_vs_actual.json")
cm = read_json(D / "uroot_canon_extract/uroot/assets/prepared_movies_manifest.json")
im = read_json(D / "uroot_interim_extract/uroot/assets/prepared_movies_manifest.json")
actual = {}
for p in sorted((D / "uroot_canon_extract/uroot/movies").glob("*.mp4")):
    actual[p.name] = {"size": p.stat().st_size, "sha256": sha256_file(p)}
interim_mismatches = []
for e in im["videos"]:
    oname = Path(e["output_relpath"]).name
    a = actual[oname]
    out = e["output"]
    if a["sha256"] != out["sha256"] or a["size"] != out["bytes"]:
        interim_mismatches.append({
            "index": e["index"], "filename": e["filename"], "category": e["category"],
            "output_relpath": e["output_relpath"], "manifest_action": e["action"],
            "manifest_declared_output": {"sha256": out["sha256"], "bytes": out["bytes"]},
            "manifest_input": {"sha256": e["input"]["sha256"], "bytes": e["input"]["bytes"]},
            "actual_payload": {"sha256": a["sha256"], "bytes": a["size"]},
        })
canon_all_match = all(actual[Path(e["output_relpath"]).name]["sha256"] == e["output"]["sha256"] and
                      actual[Path(e["output_relpath"]).name]["size"] == e["output"]["bytes"]
                      for e in cm["videos"])
manifest = {
    "canonical": {
        "manifest_sha256": mv["canon_manifest_sha256"],
        "summary": {k: cm["summary"].get(k) for k in ("inputs", "outputs", "passed", "failed", "actions", "input_bytes",
                                                      "output_bytes", "output_resolutions", "output_video_profiles",
                                                      "pack_digest_sha256", "input_duration_seconds", "output_duration_seconds")},
        "entries": len(cm["videos"]),
        "actual_outputs_match_declared": f"{sum(1 for e in cm['videos'] if actual[Path(e['output_relpath']).name]['sha256'] == e['output']['sha256'] and actual[Path(e['output_relpath']).name]['size'] == e['output']['bytes'])}/{len(cm['videos'])}",
        "inputs_match_original_inventory": f"{mv['canonical']['input_match_inventory']}/{mv['canonical']['entries']}",
        "all_match": canon_all_match,
        "logo_rows": mv["canonical"]["logo_rows"],
    },
    "interim": {
        "manifest_sha256": mv["interim_manifest_sha256"],
        "summary": {k: im["summary"].get(k) for k in ("inputs", "outputs", "passed", "failed", "actions", "input_bytes",
                                                      "output_bytes", "output_resolutions", "output_video_profiles",
                                                      "pack_digest_sha256")},
        "entries": len(im["videos"]),
        "actual_outputs_match_declared": f"{len(im['videos']) - len(interim_mismatches)}/{len(im['videos'])}",
        "inputs_match_original_inventory": f"{mv['interim']['input_match_inventory']}/{mv['interim']['entries']}",
        "mismatch_count": len(interim_mismatches),
        "mismatches": interim_mismatches,
        "logo_rows": mv["interim"]["logo_rows"],
    },
    "movies_identical_between_packages": mv["movies_identical_between_packages"],
    "actual_movies_count": len(actual),
    "actual_movies_bytes": sum(v["size"] for v in actual.values()),
}

# ---------- 4. ELF / eboot byte scans + static disassembly ----------
def tokens(b: bytes):
    return {
        "/app0/assets/shaders": b.count(b"/app0/assets/shaders"),
        "C:/Program Files/Git": b.count(b"C:/Program Files/Git"),
        "Program Files/Git/app0": b.count(b"Program Files/Git/app0"),
        "C:/dgps4": b.count(b"C:/dgps4"),
        "app0/assets/shaders": b.count(b"app0/assets/shaders"),
        "/app0/": b.count(b"/app0/"),
    }

def shader_ctx(b: bytes):
    out = []
    i = 0
    while True:
        j = b.find(b"app0/assets/shaders", i)
        if j < 0:
            break
        out.append(b[max(0, j - 12): j + len(b"app0/assets/shaders") + 20])
        i = j + 1
    return out

elf_paths = {
    "canonical_raw_elf": W / "p93_a39/drunken_goddess.elf",
    "interim_raw_elf": W / "elf-ev/interim_a30.elf",
    "canonical_eboot_bin": D / "uroot_canon_extract/uroot/eboot.bin",
    "interim_eboot_bin": D / "uroot_interim_extract/uroot/eboot.bin",
}
elf = {}
for k, p in elf_paths.items():
    b = p.read_bytes()
    elf[k] = {"path": str(p), "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(),
              "tokens": tokens(b), "shader_path_context": [repr(x) for x in shader_ctx(b)]}
# static function bytes from canonical raw ELF (.text file offset 0x4000, vaddr 0)
cb = elf_paths["canonical_raw_elf"].read_bytes()
ib = elf_paths["interim_raw_elf"].read_bytes()
FUNCS = {
    "ps4FfmpegHookCompiled": (0x4b8df0, "554889e531c05dc3", "push rbp; mov rbp,rsp; xor eax,eax; pop rbp; ret -> returns false"),
    "createPs4FfmpegDecodeHook": (0x4b8e00, "554889e54889f848c707000000005dc3", "stores null at *rdi -> returns null"),
    "ps4OpenH264HookCompiled": (0x4b8e10, "554889e531c05dc3", "push rbp; mov rbp,rsp; xor eax,eax; pop rbp; ret -> returns false"),
    "createPs4OpenH264DecodeHook": (0x4b8e20, "554889e54889f848c707000000005dc3", "stores null at *rdi -> returns null"),
}
fa = {}
for name, (va, exp, desc) in FUNCS.items():
    off = 0x4000 + va
    got = cb[off: off + len(bytes.fromhex(exp))].hex()
    fa[name] = {"vaddr": hex(va), "file_offset": hex(off), "expected_bytes_hex": exp, "actual_bytes_hex": got,
                "match": got == exp, "meaning": desc}
elf["canonical_video_backend_functions"] = fa
# build-info selected fields
bi = {}
for line in (W / "p93_a39/build-info.txt").read_text(encoding="utf-8", errors="replace").splitlines():
    if "=" in line:
        k, v = line.split("=", 1)
        if k in ("openorbis_version", "openorbis_sha256", "render_ps4_gnm", "elf_bytes", "elf_sha256", "eboot_bytes",
                 "eboot_sha256", "oelf_bytes", "pkg_bytes", "pkg_sha256", "prepared_movies_manifest_sha256",
                 "app_fself", "app_eboot_sha256", "pkg_report_sha256", "shader_dir", "package_mode", "extra_file_count",
                 "bundle_manifest_sha256", "bundle_packs", "bundle_entries", "bundle_loose_entries",
                 "bundle_loose_hashes_verified", "bundle_reference_label"):
            bi[k] = v
elf["build_info_canonical"] = bi

# ---------- 5. Write evidence ----------
out1 = {
    "schema": "dgps4.par01.agent39.pkg_bootslice_parity/1",
    "agent": 39, "task": "par01", "row": "P01-B",
    "packages": pkg,
    "bootslice_runs": runs,
    "bootslice_cli_sha256": sha256_file(W / "p93_build39/bin/dg_boot_slice_cli.exe"),
    "bootslice_cli_path": str(W / "p93_build39/bin/dg_boot_slice_cli.exe"),
    "golden_source": {"path": str(W / "src_5ad3c14a/tests/bootslice/golden/boot_slice_golden.txt"),
                      "sha256": sha256_file(W / "src_5ad3c14a/tests/bootslice/golden/boot_slice_golden.txt"),
                      "entry_count": cs.get("golden_entry_count")},
}
out2 = {
    "schema": "dgps4.par01.agent39.elf_manifest_parity/1",
    "agent": 39, "task": "par01", "row": "P01-B",
    "prepared_movies_manifest": manifest,
    "elf_and_eboot": elf,
    "elf_disassembly_command": "objdump -d --start-address=0x4b8df0 --stop-address=0x4b8e30 work/p93_a39/drunken_goddess.elf",
}
(OUT / "pkg_bootslice_parity.json").write_text(json.dumps(out1, indent=1), encoding="utf-8")
(OUT / "elf_manifest_parity.json").write_text(json.dumps(out2, indent=1), encoding="utf-8")
print("wrote", OUT / "pkg_bootslice_parity.json", (OUT / "pkg_bootslice_parity.json").stat().st_size)
print("wrote", OUT / "elf_manifest_parity.json", (OUT / "elf_manifest_parity.json").stat().st_size)
print("runs:", {k: (v.get("ok"), v.get("ticks"), v.get("trace_hash"), v.get("error_code") if isinstance(v, dict) else None) for k, v in runs.items() if isinstance(v, dict)})
print("interim mismatches:", len(interim_mismatches), "canon match all:", canon_all_match)
print("canonical fn check:", {k: v["match"] for k, v in fa.items()})
print("tokens:", {k: v["tokens"] for k, v in elf.items() if isinstance(v, dict) and "tokens" in v})
