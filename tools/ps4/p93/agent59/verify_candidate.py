import hashlib
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])            # build root containing out/ and build/
expected_elf = sys.argv[2] if len(sys.argv) > 2 else None
exp_manifest = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"

out = root / "out"
work = root / "build"
pkg = out / "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


res = {}
res["root"] = str(root)
res["pkg_bytes"] = pkg.stat().st_size
res["pkg_sha256"] = sha(pkg)

info = {}
for line in (out / "build-info.txt").read_text(encoding="utf-8").splitlines():
    if "=" in line:
        k, v = line.split("=", 1)
        info[k] = v
res["build_info_keys"] = {
    k: info.get(k)
    for k in (
        "elf_bytes", "elf_sha256", "eboot_sha256", "pkg_bytes", "pkg_sha256",
        "packaging", "split_release", "prepared_movies_manifest_sha256",
        "extra_file_count", "extra_file_list_count", "extra_asset_file_count",
        "report_status", "bundle_reference_label", "pkg_validate_ok_checks",
        "pkg_validate_fail_checks", "pkg_extract_checked_files",
        "pkg_extract_matched_files", "bundle_budget_compliant", "render_ps4_gnm",
        "package_mode", "content_id", "title_id", "title", "version",
    )
}
res["out_elf_sha256"] = sha(out / "drunken_goddess.elf")
res["out_elf_ok"] = (expected_elf is None) or (res["out_elf_sha256"] == expected_elf)
res["out_elf_bad_C"] = (out / "drunken_goddess.elf").read_bytes().count(b"C:/")
res["out_elf_good_shader"] = (out / "drunken_goddess.elf").read_bytes().count(b"/app0/assets/shaders")

report = json.loads((out / "package-report.json").read_text(encoding="utf-8"))
app = report.get("app") or {}
res["report_app_elf_sha256"] = (
    app.get("elf", {}).get("sha256") if isinstance(app.get("elf"), dict) else app.get("elf")
)
res["report_app_eboot"] = app.get("eboot")
pkg_rep = report.get("package") or {}
res["report_pkg"] = {k: pkg_rep.get(k) for k in ("name", "bytes", "sha256", "magic")}
res["report_validate"] = {
    k: (pkg_rep.get("pkg_validate") or {}).get(k)
    for k in ("ok_checks", "fail_checks")
}
res["report_extract"] = (report.get("validation") or {}).get("pkg_extract")
res["report_extra_asset_file_count"] = (report.get("staging") or {}).get("extra_asset_file_count")

# raw eboot token scan + embedded ELF check via searching for ELF magic within SELF
eb = (out / "drunken_goddess.eboot.bin").read_bytes()
res["out_eboot_bytes"] = len(eb)
res["out_eboot_sha256"] = sha(out / "drunken_goddess.eboot.bin")
res["out_eboot_bad_token"] = eb.count(b"C:/Program Files/Git/app0/assets/shaders")
res["out_eboot_good_token"] = eb.count(b"/app0/assets/shaders")
res["out_eboot_program_files"] = eb.count(b"Program Files")
res["out_eboot_c_slash_offsets"] = [m.start() for m in re.finditer(rb"C:/[ -~]{0,90}", eb)][:5]

# extracted uroot
roots = [p for p in work.rglob("uroot") if p.is_dir()]
res["uroots"] = [str(p) for p in roots]
if roots:
    uroot = roots[0]
    files = {p.relative_to(uroot).as_posix(): p for p in uroot.rglob("*") if p.is_file()}
    res["uroot_file_count"] = len(files)
    res["uroot_total_bytes"] = sum(p.stat().st_size for p in files.values())
    man_paths = [
        "analysis/video/prepared_movies_manifest.json",
        "movies/prepared_movies_manifest.json",
        "assets/prepared_movies_manifest.json",
    ]
    res["manifests"] = {
        rel: (
            sha(uroot / rel) if (uroot / rel).is_file() else None,
            (uroot / rel).stat().st_size if (uroot / rel).is_file() else None,
        )
        for rel in man_paths
    }
    res["manifest_ok"] = all(v[0] == exp_manifest and v[1] == 292017 for v in res["manifests"].values())
    res["prepared_manifest_paths"] = sorted(
        k for k in files if k.endswith("prepared_movies_manifest.json")
    )
    shaders = sorted(k for k in files if k.startswith("assets/shaders/") and k.endswith(".sb"))
    res["shader_count"] = len(shaders)
    res["shaders"] = {k: sha(files[k]) for k in shaders}
    sfo = files.get("sce_sys/param.sfo")
    if sfo:
        strs = re.findall(rb"[\x20-\x7e]{3,}", sfo.read_bytes())
        res["param_sfo_strings"] = [s.decode("ascii", "replace") for s in strs][:30]
    ub = files.get("eboot.bin")
    if ub:
        d = ub.read_bytes()
        res["uroot_eboot_sha256"] = sha(ub)
        res["uroot_eboot_bytes"] = len(d)
        res["uroot_eboot_bad_token"] = d.count(b"C:/Program Files/Git/app0/assets/shaders")
        res["uroot_eboot_good_token"] = d.count(b"/app0/assets/shaders")
        res["uroot_eboot_program_files"] = d.count(b"Program Files")
    # TOC / file counts
    res["has_trophy"] = "sce_sys/trophy/trophy00.trp" in files or any(
        k.startswith("sce_sys/trophy/") for k in files
    )

print(json.dumps(res, indent=1, default=str))
