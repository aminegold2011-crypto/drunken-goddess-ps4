#!/usr/bin/env python3
"""agent-56 tam24: cross-check latest peer helper candidates (agent-47 hardened 73-override
candidate @ aef5cfbe, agent-46 recommended 74-override delta @ 10e8dbf8) against this
helper's independently collected owner-branch inventory (71 + 2 helper-only)."""
import hashlib, json, pathlib, subprocess

REPO = r"C:\dgps4-a56\repo"
WORK = pathlib.Path(r"C:\dgps4-a56\work\tam24_agent56")


def git(*args):
    r = subprocess.run(["git", "-C", REPO] + list(args), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace"))
    return r.stdout


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    inv = json.loads((WORK / "wave3_inventory.json").read_text(encoding="utf-8"))
    mine = {r["overlay_path"]: r for r in inv["records"]}
    t13root = WORK / "inputs/tam13/taming/overrides/Assets/Scripts/Assembly-CSharp"
    t13 = {"Assets/Scripts/Assembly-CSharp/" + p.relative_to(t13root).as_posix(): sha(p.read_bytes())
           for p in t13root.rglob("*.cs")}

    out = {"schema": "tam24-agent56-helper-candidates/1"}
    # ---- agent-47 hardened 73-override candidate
    a47_tip = git("rev-parse", "origin/agent-47/help-tam24").decode().strip()
    a47 = json.loads(git("show", "origin/agent-47/help-tam24:taming/wave3/evidence/pushlist.json").decode("utf-8"))
    entries = a47["added"] + a47["modified"]

    def aft(e):
        return e.get("sha256") or e.get("after_sha256")

    a47map = {e["path"]: e for e in entries}
    replacements = []
    for ov, r in mine.items():
        e = a47map.get(ov)
        if e and aft(e) != r["sha256"]:
            replacements.append({
                "overlay_path": ov, "owner_branch_sha256": r["sha256"], "a47_candidate_sha256": aft(e),
                "owner_source": r["task"], "a47_source": e.get("source"), "bytes": e.get("bytes"),
            })
    missing_mine = [ov for ov in mine if ov not in a47map]
    t13_mismatch = [(ov, "missing") for ov, h in t13.items() if a47map.get(ov) is None or aft(a47map[ov]) != h]
    extra = [e["path"] for e in entries if e["path"] not in mine and e["path"] not in t13]
    bad_blob = []
    for e in entries:
        b = git("show", "origin/agent-47/help-tam24:taming/wave3/candidate/taming-overrides/" + e["path"])
        if sha(b) != aft(e) or len(b) != e["bytes"]:
            bad_blob.append(e["path"])
    names = git("ls-tree", "-r", "--name-only", "origin/agent-47/help-tam24", "--", "taming/wave3/candidate/taming-overrides").decode().splitlines()
    total_bytes = sum(len(git("show", "origin/agent-47/help-tam24:" + n)) for n in names)
    non_payload = sorted(n for n in names if n not in ("taming/wave3/candidate/taming-overrides/" + e["path"] for e in entries))
    out["agent47"] = {
        "branch_tip": a47_tip,
        "pushlist_declared": a47["summary"],
        "entries_count": len(entries),
        "entries_by_source": {s: sum(1 for e in entries if e.get("source") == s) for s in sorted({e.get("source") for e in entries})},
        "mine_73_missing_from_a47": missing_mine,
        "mine_73_matching_a47": len(mine) - len(replacements) - len(missing_mine),
        "owner_overrides_replaced_by_a47": replacements,
        "tam13_mismatches_vs_a47": t13_mismatch,
        "entries_not_in_mine_or_tam13": extra,
        "candidate_blob_hash_or_bytes_mismatches": bad_blob,
        "candidate_overlay_files": len(names),
        "candidate_overlay_bytes": total_bytes,
        "non_pushlist_payload_files": non_payload,
        "candidate_root_entries": git("ls-tree", "--name-only", "origin/agent-47/help-tam24", "--", "taming/wave3/candidate").decode().splitlines(),
        "has_workflow_in_candidate": any(".github" in n for n in names),
    }
    # ---- agent-46 recommended 74-override delta
    a46_tip = git("rev-parse", "origin/agent-46/help-tam24").decode().strip()
    rec_prefix = "taming/tam24/helpers/agent-46/recommended_overrides/"
    rec_files = git("ls-tree", "-r", "--name-only", "origin/agent-46/help-tam24", "--", "taming/tam24/helpers/agent-46/recommended_overrides").decode().splitlines()
    rec = []
    for p in rec_files:
        rel = p[len(rec_prefix):]
        b = git("show", "origin/agent-46/help-tam24:" + p)
        ov = "Assets/Scripts/Assembly-CSharp/" + rel
        in_a47 = a47map.get(ov)
        rec.append({
            "overlay_path": ov, "sha256": sha(b), "bytes": len(b),
            "matches_a47_candidate": bool(in_a47 and aft(in_a47) == sha(b)),
            "in_a47_candidate": ov in a47map,
            "owner_branch_sha256": mine.get(ov, {}).get("sha256"),
        })
    out["agent46"] = {
        "branch_tip": a46_tip,
        "recommended_overrides_dir": rec_prefix,
        "recommended_overrides": rec,
        "delta_vs_a47": [r["overlay_path"] for r in rec if not r["matches_a47_candidate"]],
    }
    # ---- agent-49 fix check (recomputed on branch)
    fx = git("show", "origin/agent-49/help-tam24:taming/tam24/helpers/agent-49/fixes/M1Massage.cs")
    out["agent49_m1_fix"] = {"branch_tip": git("rev-parse", "origin/agent-49/help-tam24").decode().strip(),
                             "sha256": sha(fx), "bytes": len(fx),
                             "equals_agent46_recommended_M1Massage": fx == git("show", "origin/agent-46/help-tam24:taming/tam24/helpers/agent-46/recommended_overrides/M1Massage.cs"),
                             "note": "agent-49 fleet-talk message quoted sha 629edad9...8f59 but actual committed blob at 3e88496d is 1d0a855d... (17,552 B, identical to a46 recommended M1Massage.cs); a47 candidate uses an equivalent explicit public M1Massage() ctor variant sha 8e0c1c6d... (17,488 B)."}
    (WORK / "helper_candidates_check.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: (v if k != "agent47" else {kk: vv for kk, vv in v.items() if kk != "owner_overrides_replaced_by_a47"}) for k, v in out.items()}, indent=1)[:4000])


if __name__ == "__main__":
    main()
