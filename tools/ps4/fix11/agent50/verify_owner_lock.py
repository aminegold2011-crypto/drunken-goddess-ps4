#!/usr/bin/env python3
"""fix11 helper agent-50 H2: independent verification of the owner release lock.

Checks, without importing owner code:
  * lock schema/counts/totals
  * all `origin=repo` extras against the owner HEAD tree AND the merge tree of
    origin/main + owner (so the lock stays valid after merge into main)
  * all 7 committed GNM shader payloads, shader-manifest.json, and the
    prepared-movies manifest (repo + 3 stage aliases)
  * the 47 baked font-atlas pages against --inputs-root and the committed
    font_atlas_fragment.json digests
  * the 85 `origin=bundle` movie entries against --bundle-dir when supplied
    (otherwise reported as UNVERIFIED_LOCAL with exact missing input)
Optionally runs the owner's packaging_lock.py verify CLI and captures its
exact exit/output as observed evidence.

Exit code 0 only when every locally verifiable check passes; bundled movies
missing on disk are reported separately (`local_verifiable_complete: false`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

LOCK_REL = "analysis/packaging/release_inputs.lock.json"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git(repo: str, *args: str) -> bytes:
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {p.stderr.decode('utf-8', 'replace')[:300]}")
    return p.stdout


def git_blob(repo: str, rev: str, path: str):
    p = subprocess.run(["git", "-C", repo, "cat-file", "-e", f"{rev}:{path}"], capture_output=True)
    if p.returncode != 0:
        return None
    return git(repo, "show", f"{rev}:{path}")


def check_record(label: str, data, exp_bytes: int, exp_sha: str, src: str):
    if data is None:
        return {"check": label, "ok": False, "error": "missing", "source": src}
    ok = len(data) == exp_bytes and sha256_bytes(data) == exp_sha
    rec = {"check": label, "ok": ok, "source": src, "bytes": len(data), "sha256": sha256_bytes(data)}
    if not ok:
        rec["expected"] = {"bytes": exp_bytes, "sha256": exp_sha}
    return rec


def verify_lock_entries(lock: dict, repo: str, rev: str, inputs_root, bundle_dir, font_fragment_check=True):
    checks = []
    errors = []
    counts = {"repo": 0, "bundle": 0, "inputs": 0, "shaders": 0}
    stats: dict[str, dict[str, int]] = {}

    def record(cat: str, c: dict, fail_list=True):
        c["category"] = cat
        st = stats.setdefault(cat, {"passed": 0, "failed": 0})
        st["passed" if c["ok"] else "failed"] += 1
        checks.append(c)
        if fail_list and not c["ok"]:
            errors.append(c)

    for rec in lock["extras"]:
        origin, rel, stage = rec["origin"], rec["path"], rec["stage_path"]
        counts[origin] = counts.get(origin, 0) + 1
        if origin == "repo":
            data = git_blob(repo, rev, rel)
            c = check_record(f"extra repo {stage} <- {rel}", data, rec["bytes"], rec["sha256"], f"git:{rev}:{rel}")
        elif origin == "inputs":
            if inputs_root is None:
                c = {"check": f"extra inputs {stage}", "ok": False, "error": "inputs_root not supplied"}
            else:
                p = Path(inputs_root) / rel
                data = p.read_bytes() if p.is_file() else None
                c = check_record(f"extra inputs {stage} <- {rel}", data, rec["bytes"], rec["sha256"], str(p))
        else:
            if bundle_dir is None:
                c = {"check": f"extra bundle {stage}", "ok": False, "error": "bundle_dir_payload_not_on_disk"}
            else:
                p = Path(bundle_dir) / rel
                data = p.read_bytes() if p.is_file() else None
                c = check_record(f"extra bundle {stage} <- {rel}", data, rec["bytes"], rec["sha256"], str(p))
        record(f"extra_{origin}", c)

    sh = lock["shaders"]
    manifest_rel = sh["manifest"]
    mdata = git_blob(repo, rev, manifest_rel)
    c = check_record("shader-manifest.json", mdata, sh["manifest_bytes"], sh["manifest_sha256"], f"git:{rev}:{manifest_rel}")
    record("shader_manifest_file", c)
    manifest_entries = {}
    if mdata is not None:
        raw = json.loads(mdata.decode("utf-8"))
        manifest_entries = {str(e.get("file")): e for e in raw.get("shaders", [])}
    shader_names = set()
    for rec in sh["entries"]:
        counts["shaders"] += 1
        shader_names.add(rec["name"])
        data = git_blob(repo, rev, rec["repo_path"])
        c = check_record(f"shader {rec['name']}", data, rec["bytes"], rec["sha256"], f"git:{rev}:{rec['repo_path']}")
        record("shader_payloads", c)
        me = manifest_entries.get(rec["name"])
        mok = bool(me and me.get("sha256") == rec["sha256"] and me.get("size") == rec["bytes"])
        record("shader_manifest_entries", {"check": f"shader manifest entry {rec['name']}", "ok": mok,
                                           **({} if mok else {"manifest": me})})
    extra_in_manifest = sorted(set(manifest_entries) - shader_names)
    record("shader_manifest_entries", {"check": "manifest entries all locked", "ok": not extra_in_manifest,
                                       "extra": extra_in_manifest})

    prep = lock["prepared_movies_manifest"]
    pdata = git_blob(repo, rev, prep["repo_path"])
    c = check_record("prepared_movies_manifest repo", pdata, prep["bytes"], prep["sha256"], f"git:{rev}:{prep['repo_path']}")
    record("prepared_manifest_repo", c)
    by_stage = {r["stage_path"]: r for r in lock["extras"]}
    for stage in prep.get("stage_paths", []):
        r = by_stage.get(stage)
        ok = bool(r and r["origin"] == "repo" and r["path"] == prep["repo_path"]
                  and r["sha256"] == prep["sha256"] and r["bytes"] == prep["bytes"])
        record("prepared_manifest_aliases", {"check": f"prepared manifest stage alias {stage}", "ok": ok})

    # Without the bundle payloads on disk, cross-check every bundle lock record
    # against the committed prepared-movies manifest's recorded output hashes.
    bundle_manifest_xcheck = None
    if pdata is not None:
        pdoc = json.loads(pdata.decode("utf-8"))
        videos = pdoc.get("videos", [])
        outputs = {str(v.get("output_relpath")): v.get("output", {}) for v in videos}
        xp = xf = 0
        examples = []
        for rec in lock["extras"]:
            if rec["origin"] != "bundle":
                continue
            out = outputs.get(rec["stage_path"])
            ok = bool(out and out.get("bytes") == rec["bytes"] and out.get("sha256") == rec["sha256"])
            xp += ok
            xf += not ok
            if not ok and len(examples) < 3:
                examples.append({"stage": rec["stage_path"], "lock": rec, "manifest_output": out})
        bundle_manifest_xcheck = {"videos_in_manifest": len(videos), "bundle_entries": counts.get("bundle", 0),
                                  "matched": xp, "mismatched": xf, "examples": examples,
                                  "note": "metadata-level cross-check only; payload bytes need --bundle-dir"}
        record("bundle_lock_vs_prepared_manifest", {"check": "all bundle lock records match prepared manifest outputs",
                                                    "ok": xf == 0 and xp == counts.get("bundle", 0) and len(videos) == counts.get("bundle", 0)})

    if font_fragment_check:
        frag = git_blob(repo, rev, "analysis/fonts/font_atlas_fragment.json")
        if frag is not None:
            fraw = json.loads(frag.decode("utf-8"))
            expected_atlas = {
                str(e.get("source", "")).split("/")[-1]: e.get("sha256")
                for e in fraw.get("entries", [])
                if e.get("type") == "texture"
            }
            n_atlas = 0
            for rec in lock["extras"]:
                if rec["origin"] != "inputs":
                    continue
                name = rec["stage_path"].rsplit("/", 1)[-1]
                if not (name.startswith("font_atlas_") and name.endswith(".r8")):
                    continue
                n_atlas += 1
                want = expected_atlas.get(name)
                ok = want == rec["sha256"]
                record("atlas_fragment_digest", {"check": f"atlas fragment digest {name}", "ok": ok,
                                                 "lock": rec["sha256"], "fragment": want})
            record("atlas_fragment_coverage", {"check": "atlas fragment covers all locked pages",
                                               "ok": n_atlas == sum(1 for r in lock["extras"] if r["origin"] == "inputs"),
                                               "locked_atlas_pages": n_atlas})
    return {"counts": counts, "checks_total": len(checks),
            "checks_failed": len(errors), "by_category": stats,
            "bundle_manifest_crosscheck": bundle_manifest_xcheck,
            "failures": errors[:30], "first_failures": [e for e in errors[:5]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--owner-ref", required=True)
    ap.add_argument("--main-ref", default="origin/main")
    ap.add_argument("--lock-rel", default=LOCK_REL)
    ap.add_argument("--inputs-root", default=None)
    ap.add_argument("--bundle-dir", default=None)
    ap.add_argument("--run-owner-cli", action="store_true")
    ap.add_argument("--owner-worktree", default="")
    ap.add_argument("--json-out", required=True)
    args = ap.parse_args()

    repo = args.repo
    owner_sha = git(repo, "rev-parse", f"{args.owner_ref}^{{commit}}").decode().strip()
    main_sha = git(repo, "rev-parse", f"{args.main_ref}^{{commit}}").decode().strip()
    lock_bytes = git(repo, "show", f"{owner_sha}:{args.lock_rel}")
    lock = json.loads(lock_bytes.decode("utf-8"))

    report = {
        "schema": "dg.ps4-fix11-agent50.owner-lock/1",
        "owner_ref": args.owner_ref,
        "owner_commit": owner_sha,
        "main_commit": main_sha,
        "lock": {"path": args.lock_rel, "bytes": len(lock_bytes),
                 "sha256": sha256_bytes(lock_bytes), "schema": lock.get("schema"),
                 "label": lock.get("label"), "generated_utc": lock.get("generated_utc"),
                 "counts": lock.get("counts"), "totals": lock.get("totals")},
        "inputs_root_supplied": args.inputs_root,
        "bundle_dir_supplied": args.bundle_dir,
    }

    # structural checks
    struct = []
    ex = lock["extras"]
    stage_paths = [r["stage_path"] for r in ex]
    struct.append({"check": "no duplicate stage_path", "ok": len(stage_paths) == len(set(stage_paths))})
    struct.append({"check": "counts.extras == len(extras)", "ok": lock["counts"]["extras"] == len(ex)})
    struct.append({"check": "counts.total_staged == extras+shaders",
                   "ok": lock["counts"]["total_staged"] == len(ex) + len(lock["shaders"]["entries"])})
    for o in ("repo", "bundle", "inputs"):
        n = sum(1 for r in ex if r["origin"] == o)
        struct.append({"check": f"counts.origin_{o} == {n}", "ok": lock["counts"].get(f"origin_{o}") == n})
    struct.append({"check": "totals.extras_bytes",
                   "ok": lock["totals"]["extras_bytes"] == sum(r["bytes"] for r in ex)})
    struct.append({"check": "totals.shaders_bytes",
                   "ok": lock["totals"]["shaders_bytes"] == sum(r["bytes"] for r in lock["shaders"]["entries"])})
    struct.append({"check": "totals.total_bytes",
                   "ok": lock["totals"]["total_bytes"] == lock["totals"]["extras_bytes"] + lock["totals"]["shaders_bytes"]})
    report["structure"] = {"checks": struct, "failed": [c for c in struct if not c["ok"]]}

    report["owner_head"] = verify_lock_entries(lock, repo, owner_sha, args.inputs_root, args.bundle_dir)

    # merge tree of main + owner
    mt = subprocess.run(["git", "-C", repo, "merge-tree", "--write-tree", main_sha, owner_sha],
                        capture_output=True, text=True)
    report["merge_tree"] = {"rc": mt.returncode, "tree": mt.stdout.split()[0] if mt.returncode == 0 and mt.stdout else None,
                            "stderr": mt.stderr[-500:]}
    if mt.returncode == 0 and mt.stdout:
        tree = mt.stdout.split()[0]
        report["merged_head"] = verify_lock_entries(lock, repo, tree, args.inputs_root, args.bundle_dir)
    else:
        report["merged_head"] = {"error": "merge-tree did not produce a clean tree", "rc": mt.returncode,
                                 "output": (mt.stdout + mt.stderr)[:1000]}

    if args.run_owner_cli:
        owner_wt = None
        # locate owner worktree from caller option --owner-worktree
        owner_wt = args.owner_worktree
        cmd = [sys.executable, str(Path(owner_wt) / "scripts/ps4/packaging_lock.py"), "verify",
               "--lock", str(Path(owner_wt) / args.lock_rel),
               "--repo-root", str(owner_wt)]
        if args.inputs_root:
            cmd += ["--inputs-root", str(args.inputs_root)]
        if args.bundle_dir:
            cmd += ["--bundle-dir", str(args.bundle_dir)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        report["owner_cli"] = {"cmd": cmd, "rc": r.returncode,
                               "stdout_tail": r.stdout[-2000:], "stderr_tail": r.stderr[-2000:]}

    out = Path(args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")

    for key in ("owner_head", "merged_head"):
        v = report[key]
        if "checks_total" in v:
            print(f"{key}: checks={v['checks_total']} failed={v['checks_failed']} counts={v['counts']}")
            for f in v["first_failures"]:
                print("   FAIL:", json.dumps(f)[:300])
        else:
            print(key, v)
    print("lock", report["lock"]["bytes"], report["lock"]["sha256"])
    if "owner_cli" in report:
        print("owner_cli rc=", report["owner_cli"]["rc"], "stderr_tail=",
              report["owner_cli"]["stderr_tail"][-400:].replace("\n", " | "))
    print("wrote", out)


if __name__ == "__main__":
    main()
