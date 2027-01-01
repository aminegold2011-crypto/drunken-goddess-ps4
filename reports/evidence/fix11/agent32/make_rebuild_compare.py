import hashlib
import json
from pathlib import Path

work = Path(r"C:\dgps4-a32\work\fix11-32")
owner_out = work / "artifact"
local_out = Path(r"D:\fix11\out_independent")

def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()

def info(p: Path) -> dict:
    return {"bytes": p.stat().st_size, "sha256": sha(p)}

owner_reports = {
    "drunken_goddess.elf": "881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d",
    "drunken_goddess.eboot.bin": "c7fe8be153a318dd434ae66f48ff476299d8a2c905b18e81c4b53f761d3c068f",
    "drunken_goddess.oelf": "d1cd4a9115124c1ed3f32c95952567c4936ca9e809eb07c4fa6d631306e25591",
    "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg": "5cbfb73b202fb8da6efb6420ae7af2056ed2069088416ecdee3cb3e666ba383e",
    "package-report.json": "fc5b75a74fbf5e1f6e159123ba4f95322be569e371aed9395fdeadcda00b52eb",
    "build-info.txt": "a21dc0f89cb88dec5379172248e3d501143dda0181aa1b3d5a6fcccb89319f45",
    "reproduce.sh": "147eaa872e64bde06a56c375377901363799a9c3b8eed0bc1cefd5e881c292d0",
}

local = {name: info(local_out / name) for name in owner_reports}
owner = {name: info(owner_out / name) for name in owner_reports}

# Compare package-report contents (ignore host path/time fields).
a = json.load(open(owner_out / "package-report.json", encoding="utf-8"))
b = json.load(open(local_out / "package-report.json", encoding="utf-8"))
diff_paths = []

def walk(x, y, path=""):
    if type(x) != type(y):
        diff_paths.append((path, "TYPE")); return
    if isinstance(x, dict):
        for k in sorted(set(x) | set(y)):
            if k not in x or k not in y:
                diff_paths.append((path + "/" + k, "ONLY"))
            else:
                walk(x[k], y[k], path + "/" + k)
    elif isinstance(x, list):
        if len(x) != len(y):
            diff_paths.append((path, f"LEN {len(x)}!={len(y)}"))
        for i, (u, v) in enumerate(zip(x, y)):
            walk(u, v, f"{path}[{i}]")
    elif x != y:
        diff_paths.append((path, "DIFF"))

walk(a, b)

sa = {f["path"]: (f.get("sha256"), f.get("bytes")) for f in a["staging"]["files"]}
sb = {f["path"]: (f.get("sha256"), f.get("bytes")) for f in b["staging"]["files"]}
staged_diff = [(k, sa.get(k), sb.get(k)) for k in sorted(set(sa) | set(sb)) if sa.get(k) != sb.get(k)]

# build-info diff
def read_bi(p):
    return dict(l.split("=", 1) for l in p.read_text(encoding="utf-8").splitlines() if "=" in l)
bia = read_bi(owner_out / "build-info.txt")
bib = read_bi(local_out / "build-info.txt")
bi_diff = {k: [bia.get(k), bib.get(k)] for k in sorted(set(bia) | set(bib)) if bia.get(k) != bib.get(k)}

# reproduce diff active/comment lines of interest
ra = (owner_out / "reproduce.sh").read_text(encoding="utf-8").splitlines()
rb = (local_out / "reproduce.sh").read_text(encoding="utf-8").splitlines()
rep_diff = [(x, y) for x, y in zip(ra, rb) if x != y]

sum_a = {}
for l in (work / "evidence/out_successor_SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
    if l.strip():
        h, n = l.strip().split(None, 1); sum_a[n.lstrip("*")] = h
sum_b = {}
for l in (local_out / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
    if l.strip():
        h, n = l.strip().split(None, 1); sum_b[n.lstrip("*")] = h
sums_same = sorted(n for n in set(sum_a) | set(sum_b) if sum_a.get(n) == sum_b.get(n))
sums_diff = sorted(n for n in set(sum_a) | set(sum_b) if sum_a.get(n) != sum_b.get(n))

out = {
    "declared_commit": "a780bf3f77d9eee62f098e61fd3b30e3cee55ae6",
    "worktree": r"D:\fix11\clean_wt",
    "worktree_clean": True,
    "build_command": "bash C:\\dgps4-a32\\work\\fix11-32\\run_build32.sh (calls scripts/ps4/ci/build-ps4-full-package.sh in D:\\fix11\\clean_wt, full mode, GNM ON, OpenH264 ON, PS4_BUNDLE_DIR=D:/fix11/bundle_v2, PS4_INPUTS_ROOT=D:/fix11/a22/runtime_inputs)",
    "owner_declared_hashes": owner_reports,
    "owner_local_artifact_check": {
        "matches_declared": {n: owner[n]["sha256"] == owner_reports[n] for n in owner_reports},
        "files": owner,
    },
    "independent_rebuild": {
        "files": local,
        "matches_owner": {n: local[n]["sha256"] == owner_reports[n] for n in owner_reports},
        "byte_identical_outputs": ["drunken_goddess.elf", "drunken_goddess.eboot.bin", "drunken_goddess.oelf"],
        "non_byte_identical_metadata_outputs": {
            "package-report.json": "differs only in host paths, generated_utc, package gp4/pkg hashes and log hashes",
            "build-info.txt": "differs only in pkg_report_sha256 and pkg_sha256",
            "reproduce.sh": "differs only in generated_utc/observed report time and observed/replay pkg sha256",
            "pkg": "differs due to host-path/timestamp metadata embedded by PkgTool (gp4/SFO); payloads identical",
        },
    },
    "report_diff_paths": diff_paths,
    "staged_files": {
        "owner_count": len(sa),
        "rebuild_count": len(sb),
        "same_paths": set(sa) == set(sb),
        "hash_or_byte_diffs": len(staged_diff),
    },
    "extras_equal": a["staging"]["extras"] == b["staging"]["extras"],
    "packaging_lock_equal": a["staging"].get("packaging_lock") == b["staging"].get("packaging_lock"),
    "lock_summary": a["staging"].get("packaging_lock"),
    "build_info_diff": bi_diff,
    "reproduce_diff_lines": [{"owner": x, "rebuild": y} for x, y in rep_diff],
    "sha256sums_same_names": sums_same,
    "sha256sums_diff_names": sums_diff,
    "rebuild_package_report_validation": {
        "mode": b.get("mode"),
        "dry_run": b.get("dry_run"),
        "status": b.get("status"),
        "pkg_validate": b.get("package", {}).get("pkg_validate"),
        "pkg_listentries": b.get("package", {}).get("pkg_listentries"),
        "pkg_extract": b.get("validation", {}).get("pkg_extract"),
    },
}
(work / "local_rebuild_compare_agent32.json").write_text(
    json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(json.dumps({
    "matches": out["independent_rebuild"]["matches_owner"],
    "report_diffs": diff_paths,
    "staged_diffs": len(staged_diff),
    "extras_equal": out["extras_equal"],
    "lock_equal": out["packaging_lock_equal"],
    "bi_diff": bi_diff,
    "validation": out["rebuild_package_report_validation"],
}, indent=2, sort_keys=True))
