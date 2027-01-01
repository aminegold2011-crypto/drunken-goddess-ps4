#!/usr/bin/env python3
"""agent-40 root-cause delta audit: interim crash PKG 6c411665 vs final c1d9a22a.

Compares agent-40's own PkgTool extracts of the interim TEST-only package
(https://gofile.io/d/izfkEH6A, TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg)
and the official final package (https://gofile.io/d/mIkbc6ge). Emits a small
JSON evidence file with only crash-relevant facts (no game payload copies).
"""
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path

# Defaults are agent-40's local layout under C:\dgps4-a40\work\p93.
# INTERIM = PkgTool extract uroot of the interim TEST-only package
#           https://gofile.io/d/izfkEH6A (6c411665..., 419 files)
# FINAL   = PkgTool extract uroot of the official final package
#           https://gofile.io/d/mIkbc6ge (c1d9a22a..., 422 files)
ROOT = Path(os.environ.get("A40_P93_ROOT", r"C:\dgps4-a40\work\p93"))
INTERIM = Path(os.environ.get("A40_INTERIM_UROOT", str(ROOT / r"dl_interim\extract\uroot")))
FINAL = Path(os.environ.get("A40_FINAL_UROOT", str(ROOT / r"a40_extract\extract\uroot")))
OUT = Path(os.environ.get("A40_INTERIM_OUT", str(ROOT / r"interim_crash_delta_agent40.json")))

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": ("f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": ("f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": ("a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}
MANIFEST_RELS = (
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
)
CRASH_MESSAGE = b"PS4 decode hook factory returned null"
CLEAN_TOKEN = b"/app0/assets/shaders"
BAD_TOKENS = (b"Program Files/Git/app0", b"Program Files/Git/app0/assets/shaders", b"C:/Program Files/Git")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(4 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def audit_tree(root: Path, label: str) -> dict:
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            files[p.relative_to(root).as_posix()] = p
    top = Counter(k.split("/")[0] for k in files)
    out = {
        "label": label,
        "root": str(root),
        "exists": root.is_dir(),
        "file_count": len(files),
        "top_counts": dict(top),
        "boot_pins": {},
        "manifests": {},
        "extras_missing": [],
    }
    for rel, (want_sha, want_bytes) in BOOT_PINS.items():
        p = files.get(rel)
        got = {"present": p is not None}
        if p is not None:
            got.update({"bytes": p.stat().st_size, "sha256": sha256(p)})
        got["ok"] = bool(p is not None and got.get("sha256") == want_sha and got.get("bytes") == want_bytes)
        out["boot_pins"][rel] = got
    for rel in MANIFEST_RELS:
        p = files.get(rel)
        if p is None:
            out["manifests"][rel] = {"present": False}
            continue
        b = p.read_bytes()
        j = {}
        try:
            j = json.loads(b.decode("utf-8"))
        except Exception:
            pass
        out["manifests"][rel] = {
            "present": True,
            "bytes": len(b),
            "sha256": hashlib.sha256(b).hexdigest(),
            "schema": j.get("schema"),
            "policy": j.get("policy"),
            "summary": {k: v for k, v in (j.get("summary") or {}).items() if k in ("inputs", "outputs", "passed", "failed", "output_bytes", "pack_digest_sha256")},
        }
    # layered payloads and counts (extras = analysis/data/movies + assets/prepared_movies_manifest.json)
    for prefix in ("analysis/", "data/", "movies/", "assets/packs/"):
        out.setdefault("prefix_counts", {})[prefix] = sum(1 for k in files if k.startswith(prefix))
    out["prefix_counts"]["assets/prepared_movies_manifest.json"] = int("assets/prepared_movies_manifest.json" in files)
    out["prefix_counts"]["assets/shaders/"] = sum(1 for k in files if k.startswith("assets/shaders/"))
    out["keystone_present"] = "sce_sys/keystone" in files
    # eboot / elf host-token scan
    ebp = files.get("eboot.bin")
    if ebp is not None:
        eb = ebp.read_bytes()
        occ = [m.start() for m in re.finditer(re.escape(CLEAN_TOKEN), eb)]
        nul = [o for o in occ if eb[o - 1:o] == b"\x00" and eb[o + len(CLEAN_TOKEN):o + len(CLEAN_TOKEN) + 1] == b"\x00"]
        out["eboot"] = {
            "bytes": len(eb),
            "sha256": hashlib.sha256(eb).hexdigest(),
            "clean_token_total": len(occ),
            "clean_token_nul_wrapped": len(nul),
            "bad_host_shader_dir_occurrences": eb.count(b"Program Files/Git/app0/assets/shaders"),
            "program_files_git_count": eb.count(b"Program Files/Git"),
            "C_colon_slash_count": eb.count(b"C:/"),
            "decode_hook_null_msg_in_eboot": CRASH_MESSAGE in eb,
        }
    # optional embedded ELF slice: check actual ELF input path strings inside eboot
    if ebp is not None:
        eb = ebp.read_bytes()
        paths = []
        for m in re.finditer(rb"C:/[ -~]{4,160}?\.elf", eb):
            paths.append(m.group(0).decode("latin1", "replace"))
        out["eboot"]["embedded_elf_paths"] = sorted(set(paths))[:5]
    return out


def main():
    ev = {
        "schema": "dgps4.p93.agent40.interim_crash_delta.v1",
        "interim": audit_tree(INTERIM, "interim TEST-only 6c411665"),
        "final": audit_tree(FINAL, "final official c1d9a22a"),
    }
    # summary verdict on the crash-relevant differences
    i, f = ev["interim"], ev["final"]
    diffs = []
    for rel in BOOT_PINS:
        if not i["boot_pins"][rel]["ok"] and f["boot_pins"][rel]["ok"]:
            diffs.append(f"boot pin restored in final: {rel} present_interim={i['boot_pins'][rel]['present']} ok_final={f['boot_pins'][rel]['ok']}")
    for rel in MANIFEST_RELS:
        im, fm = i["manifests"][rel], f["manifests"][rel]
        if im.get("sha256") != fm.get("sha256"):
            diffs.append(f"manifest changed {rel}: interim_policy={im.get('policy')} bytes={im.get('bytes')} sha={im.get('sha256')} -> final_policy={fm.get('policy')} bytes={fm.get('bytes')} sha={fm.get('sha256')}")
    if i.get("eboot", {}).get("bad_host_shader_dir_occurrences", 0) and not f.get("eboot", {}).get("bad_host_shader_dir_occurrences", 0):
        diffs.append(f"eboot host-mangled shader dir fixed: interim bad={i['eboot']['bad_host_shader_dir_occurrences']} clean={i['eboot']['clean_token_total']} -> final bad=0 clean={f['eboot']['clean_token_total']} nul={f['eboot']['clean_token_nul_wrapped']}")
    ev["delta_summary"] = diffs
    ev["file_count_delta"] = f["file_count"] - i["file_count"]
    OUT.write_text(json.dumps(ev, indent=1), encoding="utf-8")
    print(f"INTERIM_DELTA_A40 interim_files={i['file_count']} final_files={f['file_count']} delta_msgs={len(diffs)}")
    for d in diffs:
        print("-", d)
    for k in ("interim", "final"):
        e = ev[k]
        print(k, "boot_ok", [v["ok"] for v in e["boot_pins"].values()], "eboot", {x: e.get("eboot", {}).get(x) for x in ("bytes", "sha256", "clean_token_total", "clean_token_nul_wrapped", "bad_host_shader_dir_occurrences", "program_files_git_count", "C_colon_slash_count", "decode_hook_null_msg_in_eboot", "embedded_elf_paths")})


if __name__ == "__main__":
    main()
