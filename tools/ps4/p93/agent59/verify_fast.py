import hashlib
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
out = root / "out"
work = root / "build"
pkg = out / "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
sha_mode = len(sys.argv) > 2 and sys.argv[2] == "hashpkg"

res = {}
res["pkg_bytes"] = pkg.stat().st_size
if sha_mode:
    h = hashlib.sha256()
    with open(pkg, "rb") as f:
        for chunk in iter(lambda: f.read(32 << 20), b""):
            h.update(chunk)
    res["pkg_sha256"] = h.hexdigest()

info = {}
for line in (out / "build-info.txt").read_text(encoding="utf-8").splitlines():
    if "=" in line:
        k, v = line.split("=", 1)
        info[k] = v
res["build_info"] = {
    k: info.get(k)
    for k in (
        "elf_bytes", "elf_sha256", "eboot_sha256", "pkg_bytes", "pkg_sha256",
        "packaging", "split_release", "prepared_movies_manifest_sha256",
        "extra_file_count", "extra_file_list_count", "extra_asset_file_count",
        "report_status", "bundle_reference_label", "pkg_validate_ok_checks",
        "pkg_validate_fail_checks", "pkg_extract_checked_files",
        "pkg_extract_matched_files", "bundle_budget_compliant", "render_ps4_gnm",
        "package_mode", "content_id", "title_id", "title", "version",
        "pkg_name", "bundle_packs", "bundle_entries",
    )
}
elf = (out / "drunken_goddess.elf").read_bytes()
res["out_elf_bytes"] = len(elf)
res["out_elf_sha256"] = hashlib.sha256(elf).hexdigest()
res["out_elf_C_slash"] = elf.count(b"C:/")
res["out_elf_good_shader"] = elf.count(b"/app0/assets/shaders")
eb = (out / "drunken_goddess.eboot.bin").read_bytes()
res["out_eboot_bytes"] = len(eb)
res["out_eboot_sha256"] = hashlib.sha256(eb).hexdigest()
res["out_eboot_program_files"] = eb.count(b"Program Files")
res["out_eboot_good_token"] = eb.count(b"/app0/assets/shaders")
res["out_eboot_c_slash_strings"] = [
    m.group(0).decode("ascii", "replace")[:120] for m in re.finditer(rb"C:/[ -~]{0,120}", eb)
][:4]

report = json.loads((out / "package-report.json").read_text(encoding="utf-8"))
app = report.get("app") or {}
res["report_app"] = {
    "elf": app.get("elf"),
    "eboot": app.get("eboot"),
    "fself": app.get("fself"),
}
pkg_rep = report.get("package") or {}
res["report_pkg"] = {k: pkg_rep.get(k) for k in ("name", "bytes", "sha256", "magic")}
res["report_validate"] = {
    k: (pkg_rep.get("pkg_validate") or {}).get(k) for k in ("ok_checks", "fail_checks")
}
res["report_extract"] = (report.get("validation") or {}).get("pkg_extract")
res["report_status"] = report.get("status")
res["report_extra_asset_file_count"] = (report.get("staging") or {}).get("extra_asset_file_count")

roots = [p for p in work.rglob("uroot") if p.is_dir()]
res["uroots"] = [str(p) for p in roots]
if roots:
    uroot = roots[0]
    files = {p.relative_to(uroot).as_posix(): p for p in uroot.rglob("*") if p.is_file()}
    res["uroot_file_count"] = len(files)
    res["uroot_total_bytes"] = sum(p.stat().st_size for p in files.values())

    def fsha(p):
        d = p.read_bytes()
        return hashlib.sha256(d).hexdigest()

    man_sha = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
    man_paths = [
        "analysis/video/prepared_movies_manifest.json",
        "movies/prepared_movies_manifest.json",
        "assets/prepared_movies_manifest.json",
    ]
    res["manifests"] = {
        rel: (fsha(uroot / rel), (uroot / rel).stat().st_size)
        if (uroot / rel).is_file() else None
        for rel in man_paths
    }
    res["manifest_ok"] = all(
        v and v[0] == man_sha and v[1] == 292017 for v in res["manifests"].values()
    )
    res["manifest_paths_all"] = sorted(k for k in files if k.endswith("prepared_movies_manifest.json"))
    shaders = sorted(k for k in files if k.startswith("assets/shaders/") and k.endswith(".sb"))
    res["shaders"] = {k: fsha(files[k]) for k in shaders}
    res["shader_count"] = len(shaders)
    sfo = files.get("sce_sys/param.sfo")
    if sfo:
        strs = re.findall(rb"[\x20-\x7e]{3,}", sfo.read_bytes())
        res["param_sfo_strings"] = [s.decode("ascii", "replace") for s in strs][:30]
    ub = files.get("eboot.bin")
    if ub:
        d = ub.read_bytes()
        res["uroot_eboot_sha256"] = hashlib.sha256(d).hexdigest()
        res["uroot_eboot_bytes"] = len(d)
        res["uroot_eboot_program_files"] = d.count(b"Program Files")
        res["uroot_eboot_good_token"] = d.count(b"/app0/assets/shaders")
    # boot pins and movie counts
    res["boot_pins"] = {}
    for rel in ("data/blueprint_probe.json", "assets/title.json", "assets/video_inventory.json"):
        p = uroot / rel
        res["boot_pins"][rel] = (fsha(p), p.stat().st_size) if p.is_file() else None
    res["mp4_movies"] = sum(1 for k in files if k.startswith("movies/") and k.endswith(".mp4"))
    res["mp4_assets_video"] = sum(1 for k in files if k.startswith("assets/video/") and k.endswith(".mp4"))

print(json.dumps(res, indent=1, default=str))
