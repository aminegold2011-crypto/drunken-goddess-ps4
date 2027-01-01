#!/usr/bin/env python3
"""agent-28 tam10 independent verification: owner branch manifest hashes + compile logs."""
import hashlib, json, os, subprocess, sys
from pathlib import Path

REPO = Path(r"C:\dgps4-a28\repo")
BRANCH = "origin/agent-9/tam10"
OUT = Path(sys.argv[1])

def git_show(path):
    return subprocess.check_output(["git", "-C", str(REPO), "show", f"{BRANCH}:{path}"])

def git_ls(prefix):
    out = subprocess.check_output(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", BRANCH, prefix])
    return [l for l in out.decode().splitlines() if l.strip()]

def sha(b):
    return hashlib.sha256(b).hexdigest()

manifest = json.loads(git_show("taming/tam10/MANIFEST.json").decode("utf-8"))
ovr_prefix = "taming/overrides/Assets/Scripts/Assembly-CSharp/"
branch_ovrs = git_ls(ovr_prefix)
ovr_files = []
all_match = True
for o in manifest["overrides"]:
    p = o["path"]
    b = git_show(p)
    h = sha(b)
    rec = {
        "path": p,
        "manifest_sha256": o["sha256"],
        "branch_sha256": h,
        "sha_match": h == o["sha256"],
        "manifest_bytes": o["bytes"],
        "branch_bytes": len(b),
        "bytes_match": len(b) == o["bytes"],
        "manifest_lines": o["lines"],
        "branch_lines": len(b.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").splitlines()),
    }
    rec["lines_match"] = rec["branch_lines"] == o["lines"]
    # also compare against the locally extracted overlay tree C:\taming\final
    rel = p[len(ovr_prefix):]
    local = Path(r"C:\taming\final") / rel
    if local.exists():
        lb = local.read_bytes()
        rec["local_final_sha256"] = sha(lb)
        rec["local_final_match"] = sha(lb) == h
    else:
        rec["local_final_match"] = False
    all_match = all_match and rec["sha_match"] and rec["bytes_match"] and rec.get("local_final_match", False)
    ovr_files.append(rec)

extra_on_branch = sorted(set(branch_ovrs) - {o["path"] for o in manifest["overrides"]})

# Compile summaries from my independent runs
def load_log(name):
    return json.loads((Path(r"C:\taming\logs") / name).read_text(encoding="utf-8"))

base = load_log("base.json")
final = load_log("final.json")

targets = [o["source_path"] for o in manifest["overrides"]]
# source_path is basename; per_file keys are prefixed by tree dir? inspect
def norm_keys(d):
    return d

def find_key(d, name):
    hits = [k for k in d if k.replace("\\", "/").split("/")[-1] == name]
    return hits

target_status = []
for o in manifest["overrides"]:
    base_name = o["source_path"].split("/")[-1]
    fe_b = find_key(base["per_file_errors"], base_name)
    fe_a = find_key(final["per_file_errors"], base_name)
    mk_b = find_key(base["per_file_markers"], base_name)
    mk_a = find_key(final["per_file_markers"], base_name)
    rec = {
        "file": o["source_path"],
        "before_error_keys": fe_b,
        "before_errors": sum(base["per_file_errors"][k] for k in fe_b),
        "before_markers": sum(base["per_file_markers"][k] for k in mk_b),
        "after_error_keys": fe_a,
        "after_errors": sum(final["per_file_errors"][k] for k in fe_a),
        "after_markers": sum(final["per_file_markers"][k] for k in mk_a),
        "manifest_before": o.get("before"),
        "manifest_after": o.get("after"),
    }
    target_status.append(rec)

# regression: compare all files other than targets
def strip_dir(d):
    out = {}
    for k, v in d.items():
        k2 = k.replace("\\", "/")
        if k2.startswith("base/") or k2.startswith("final/"):
            k2 = k2.split("/", 1)[1]
        out[k2] = v
    return out

b_err, f_err = strip_dir(base["per_file_errors"]), strip_dir(final["per_file_errors"])
b_mk, f_mk = strip_dir(base["per_file_markers"]), strip_dir(final["per_file_markers"])
target_rel = [o["source_path"] for o in manifest["overrides"]]
all_rels = sorted(set(b_err) | set(f_err) | set(b_mk) | set(f_mk))
diffs = []
for rel in all_rels:
    if rel in target_rel:
        continue
    if b_err.get(rel, 0) != f_err.get(rel, 0) or b_mk.get(rel, 0) != f_mk.get(rel, 0):
        diffs.append({"file": rel, "before_err": b_err.get(rel, 0), "after_err": f_err.get(rel, 0),
                      "before_markers": b_mk.get(rel, 0), "after_markers": f_mk.get(rel, 0)})

owner_verify = json.loads(git_show("taming/tam10/evidence/verify.json").decode("utf-8"))
owner_after = json.loads(git_show("taming/tam10/evidence/compile_after.json").decode("utf-8"))
owner_before = json.loads(git_show("taming/tam10/evidence/compile_before.json").decode("utf-8"))

def markers_total(j):
    return sum(j["per_file_markers"].values())

out = {
    "agent": 28,
    "task": "tam10",
    "owner_branch": BRANCH,
    "owner_head": subprocess.check_output(["git", "-C", str(REPO), "rev-parse", BRANCH]).decode().strip(),
    "manifest": {
        "override_count": len(manifest["overrides"]),
        "branch_override_files": len(branch_ovrs),
        "extra_override_files_on_branch": extra_on_branch,
        "all_hashes_bytes_lines_and_local_final_match": bool(all_match),
        "overrides": ovr_files,
    },
    "compile": {
        "my_runs": {
            "base": {k: base[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
            "base_markers_total": markers_total(base),
            "final": {k: final[k] for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
            "final_markers_total": markers_total(final),
        },
        "owner_verify": {
            "baseline": owner_verify["baseline"],
            "after": owner_verify["after"],
            "totals": owner_verify["totals"],
            "regression_check": owner_verify["regression_check"],
        },
        "owner_compile_before_totals": {k: owner_before.get(k) for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
        "owner_compile_after_totals": {k: owner_after.get(k) for k in ("rc", "sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
        "matches_owner": (
            base["errors"] == owner_verify["baseline"]["errors"]
            and final["errors"] == owner_verify["after"]["errors"]
            and base["files_with_errors"] == owner_verify["baseline"]["files_with_errors"]
            and final["files_with_errors"] == owner_verify["after"]["files_with_errors"]
            and markers_total(base) == owner_verify["baseline"]["markers_total"]
            and markers_total(final) == owner_verify["after"]["markers_total"]
        ),
        "targets_zero_after": all(t["after_errors"] == 0 and t["after_markers"] == 0 for t in target_status),
        "targets": target_status,
        "other_files_compared": len(all_rels) - len(target_rel),
        "other_file_diffs": diffs,
    },
}
Path(OUT).write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps({
    "all_match": all_match,
    "override_count": len(manifest["overrides"]),
    "extra_on_branch": extra_on_branch,
    "my_base": out["compile"]["my_runs"]["base"],
    "my_base_markers": out["compile"]["my_runs"]["base_markers_total"],
    "my_final": out["compile"]["my_runs"]["final"],
    "my_final_markers": out["compile"]["my_runs"]["final_markers_total"],
    "matches_owner": out["compile"]["matches_owner"],
    "targets_zero_after": out["compile"]["targets_zero_after"],
    "other_file_diffs": len(diffs),
}, indent=1))
for t in target_status:
    print(t["file"], t["before_errors"], t["before_markers"], "->", t["after_errors"], t["after_markers"], "manifest", t["manifest_before"], t["manifest_after"])
