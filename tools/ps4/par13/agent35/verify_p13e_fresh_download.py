#!/usr/bin/env python3
"""par13 P13-E (agent-35, round 2): fresh download, mirror byte-identity and
release-asset liveness audit against the pinned original game pins.

What it does (all real network transfers, sanitized evidence only):
  1. Fetches gofile's current /js/wt.obf.js (records sha256) and runs
     p13e_gofile_bridge.js (Node) to mint a guest account and resolve the five
     relevant share codes: official final mIkbc6ge, mirrors shdjU7So (agent-25)
     and bIQhZEZ8 (agent-38), interim TEST-ONLY izfkEH6A, withdrawn 3riUYlij.
  2. Downloads each PKG with Range resume and the guest accountToken cookie,
     computing sha256/md5/bytes/magic, and checks against the declared pins.
     Mirrors are verified byte-identical to the official final download.
  3. Fresh-downloads all GitHub release ps4-fake-pkg-v2.1 assets, checks the
     GitHub API sha256 digests, SHA256SUMS.txt entries, release-manifest.json
     entries, and compares committed p93 evidence copies (CRLF-normalized).
  4. Re-hashes the original shipping exe/pak from C:\\dgps4-cache\\original and
     checks the tracked p95 video_inventory source-pak pin.
  5. Checks git provenance: declared build source 5ad3c14a vs tag 35e15dee,
     p93/p95 heads.
  6. Optionally reruns verify_p30_release.py artifact mode on the curated
     6-file staging dir (expected PASS 160/160) and the as-downloaded 9-file
     dir (expected FAIL 159/160, 3 extras).
  7. Writes sanitized per-step JSON + p13e_summary.json and prints a summary.
     The guest token and signed download URLs are written only to the scratch
     work dir and never copied into the evidence dir.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
HERE = os.path.dirname(os.path.abspath(__file__))
BRIDGE = os.path.join(HERE, "p13e_gofile_bridge.js")
WT_URL = "https://gofile.io/js/wt.obf.js"
GITHUB_RELEASE_API = "https://api.github.com/repos/aminegold2011-crypto/drunken-goddess-ps4/releases/tags/ps4-fake-pkg-v2.1"
CANONICAL_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
CANONICAL_BYTES = 2784952320
CANONICAL_MD5 = "2ff15c6578807a96f54cb398f18ca41a"
EXPECTED = {
    "mIkbc6ge": {"role": "official final single-file PKG", "sha256": CANONICAL_SHA, "bytes": CANONICAL_BYTES, "md5": CANONICAL_MD5},
    "shdjU7So": {"role": "mirror agent-25", "sha256": CANONICAL_SHA, "bytes": CANONICAL_BYTES, "md5": CANONICAL_MD5},
    "bIQhZEZ8": {"role": "mirror agent-38", "sha256": CANONICAL_SHA, "bytes": CANONICAL_BYTES, "md5": CANONICAL_MD5},
    "izfkEH6A": {"role": "interim TEST-ONLY crash package", "sha256": "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191",
                 "bytes": 2783248384, "md5": "b969116a7c79717b5c768f4bb501d628"},
    "3riUYlij": {"role": "withdrawn earlier upload (rejected bad-ELF)", "sha256": "14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82",
                 "bytes": 2784821248, "md5": "068c5fb7a6d4ea13e96bf32caa93220a", "rejected": True},
}
ORIGINAL_PINS = {
    "exe": {"rel": r"PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "bytes": 151393064, "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"},
    "pak": {"rel": r"PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
            "bytes": 592471391, "sha256": "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"},
}
COMMITTED_P93_EVIDENCE = {
    "final_delivery.json": "reports/evidence/p93/final_delivery.json",
    "live_release_verification_v21.json": "reports/evidence/p93/live_release_verification_v21.json",
    "verify_p30_release_v21_artifact.json": "reports/evidence/p93/verify_p30_release_v21_artifact.json",
}


def sha256_file(path, md5=False):
    h = hashlib.sha256()
    hm = hashlib.md5() if md5 else None
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
            if hm:
                hm.update(b)
    return h.hexdigest(), (hm.hexdigest() if hm else None)


def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


def run(cmd, cwd=None, timeout=900):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def fetch_wt(work_dir):
    dst = os.path.join(work_dir, "wt.obf.js")
    req = urllib.request.Request(WT_URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r, open(dst, "wb") as f:
        f.write(r.read())
    sha, _ = sha256_file(dst)
    return dst, {"url": WT_URL, "bytes": os.path.getsize(dst), "sha256": sha}


def download_pkg(rt, out_path, expected, max_retries=4):
    link = rt["file"]["link"]
    token = rt["token"]
    size = int(expected["bytes"])
    attempts = []
    t0 = time.time()
    for attempt in range(1, max_retries + 1):
        existing = os.path.getsize(out_path) if os.path.exists(out_path) else 0
        if existing >= size:
            break
        headers = {"User-Agent": UA, "Cookie": "accountToken=" + token}
        if existing > 0:
            headers["Range"] = f"bytes={existing}-"
        req = urllib.request.Request(link, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                status = r.status
                info = {"attempt": attempt, "http_status": status, "server": r.headers.get("Server"),
                        "content_range": r.headers.get("Content-Range"), "content_length": r.headers.get("Content-Length")}
                if existing > 0 and status != 206:
                    mode, existing = "wb", 0
                else:
                    mode = "ab"
                with open(out_path, mode) as f:
                    got = existing
                    while True:
                        ch = r.read(1 << 20)
                        if not ch:
                            break
                        f.write(ch)
                        got += len(ch)
                info["resumed_from"] = existing
                info["bytes_after"] = got
                info["elapsed_s"] = round(time.time() - t0, 2)
                attempts.append(info)
                if got >= size:
                    break
        except Exception as e:  # noqa: BLE001
            attempts.append({"attempt": attempt, "error": repr(e)[:200], "elapsed_s": round(time.time() - t0, 2)})
            time.sleep(2 * attempt)
    return attempts, round(time.time() - t0, 2)


def fetch_github_release(work_dir):
    req = urllib.request.Request(GITHUB_RELEASE_API, headers={"User-Agent": "par13e-agent35", "Accept": "application/vnd.github+json"})
    rel = json.load(urllib.request.urlopen(req, timeout=40))
    out_dir = os.path.join(work_dir, "gh_v21")
    os.makedirs(out_dir, exist_ok=True)
    res = {k: rel.get(k) for k in ("tag_name", "target_commitish", "id", "created_at", "published_at", "updated_at", "html_url")}
    res["assets_count"] = len(rel.get("assets", []))
    res["assets"] = []
    for a in rel.get("assets", []):
        name = a["name"]
        dst = os.path.join(out_dir, name)
        r = urllib.request.Request(a["browser_download_url"], headers={"User-Agent": "par13e-agent35"})
        with urllib.request.urlopen(r, timeout=120) as resp, open(dst, "wb") as f:
            while True:
                b = resp.read(1 << 20)
                if not b:
                    break
                f.write(b)
        sha, _ = sha256_file(dst)
        api_digest = a.get("digest") or ""
        res["assets"].append({
            "name": name, "bytes": os.path.getsize(dst), "sha256": sha,
            "api_size": a.get("size"), "api_digest": api_digest,
            "digest_matches": api_digest == "sha256:" + sha,
            "size_matches_api": os.path.getsize(dst) == a.get("size"),
            "updated_at": a.get("updated_at"),
        })
    return res, out_dir


def release_consistency(gh_dir, pkg_path, repo, pkg_name):
    out = {}
    sums = []
    for line in open(os.path.join(gh_dir, "SHA256SUMS.txt"), encoding="utf-8", errors="replace").read().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([0-9a-f]{64})\s+\*?(.+)$", line)
        if not m:
            sums.append({"raw": line, "parsed": False})
            continue
        h, name = m.group(1), m.group(2).strip()
        p = pkg_path if name == pkg_name else os.path.join(gh_dir, name)
        if os.path.exists(p):
            obs, _ = sha256_file(p)
            sums.append({"entry": name, "listed_sha256": h, "observed_sha256": obs, "bytes": os.path.getsize(p), "match": obs == h})
        else:
            sums.append({"entry": name, "listed_sha256": h, "missing": True})
    out["sha256sums"] = sums
    out["sha256sums_all_match"] = all(s.get("match") for s in sums)

    man = json.load(open(os.path.join(gh_dir, "release-manifest.json"), encoding="utf-8"))
    mcheck = []
    for f in man.get("files", []):
        p = os.path.join(gh_dir, f["name"])
        obs, _ = sha256_file(p)
        mcheck.append({"name": f["name"], "manifest_sha256": f["sha256"], "observed_sha256": obs,
                       "manifest_bytes": f["bytes"], "observed_bytes": os.path.getsize(p),
                       "match": obs == f["sha256"] and os.path.getsize(p) == f["bytes"]})
    out["release_manifest_files"] = mcheck
    out["release_manifest_all_match"] = all(m["match"] for m in mcheck)
    pkg_sha, _ = sha256_file(pkg_path)
    out["release_manifest_pkg"] = {
        "manifest_sha256": (man.get("package") or {}).get("sha256"),
        "manifest_bytes": (man.get("package") or {}).get("bytes"),
        "observed_pkg_sha256": pkg_sha,
        "observed_pkg_bytes": os.path.getsize(pkg_path),
        "match": (man.get("package") or {}).get("sha256") == pkg_sha and (man.get("package") or {}).get("bytes") == os.path.getsize(pkg_path),
    }
    assets = sorted(os.listdir(gh_dir))
    listed = {m["name"] for m in man.get("files", [])}
    out["release_assets"] = assets
    out["assets_not_in_manifest_files"] = [a for a in assets if a not in listed]

    cmp = []
    for name, rel in COMMITTED_P93_EVIDENCE.items():
        p = subprocess.run(["git", "-C", repo, "show", f"origin/agent-51/p93:{rel}"], capture_output=True)
        if p.returncode != 0:
            cmp.append({"name": name, "error": p.stderr.decode("utf-8", "replace")[:200]})
            continue
        blob = p.stdout
        fresh = open(os.path.join(gh_dir, name), "rb").read()
        cmp.append({
            "name": name, "committed_bytes": len(blob), "fresh_bytes": len(fresh),
            "committed_sha256": hashlib.sha256(blob).hexdigest(), "fresh_sha256": hashlib.sha256(fresh).hexdigest(),
            "committed_crlf": blob.count(b"\r\n"), "fresh_crlf": fresh.count(b"\r\n"),
            "normalized_equal": blob.replace(b"\r\n", b"\n") == fresh.replace(b"\r\n", b"\n"),
        })
    out["committed_p93_vs_fresh"] = cmp
    return out


def original_pins(original_dir, repo):
    out = {"original_dir": original_dir, "files": {}}
    for key, pin in ORIGINAL_PINS.items():
        p = os.path.join(original_dir, pin["rel"])
        if not os.path.exists(p):
            out["files"][key] = {"path": p, "present": False}
            continue
        sha, _ = sha256_file(p)
        out["files"][key] = {"path": p, "present": True, "bytes": os.path.getsize(p), "sha256": sha,
                             "expected_bytes": pin["bytes"], "expected_sha256": pin["sha256"],
                             "match": sha == pin["sha256"] and os.path.getsize(p) == pin["bytes"]}
    try:
        p = subprocess.run(["git", "-C", repo, "show", "origin/agent-2/p95:analysis/video/video_inventory.json"], capture_output=True, check=True)
        inv = json.loads(p.stdout.decode("utf-8"))
        src_pak = (inv.get("source") or {}).get("pak") or {}
        inv_sha = hashlib.sha256(p.stdout).hexdigest()
        blob = p.stdout
        # committed file sha is over LF-normalized blob as stored in git
        out["p95_video_inventory"] = {
            "git_sha256": inv_sha, "bytes": len(blob),
            "declared_pin_in_p95_readme": "a706f8b9",
            "pin_prefix_matches": inv_sha.startswith("a706f8b9"),
            "source_pak": {k: src_pak.get(k) for k in ("path", "bytes", "sha256", "size") if k in src_pak},
            "source_pak_sha_matches_original": pin_sha_in(src_pak, ORIGINAL_PINS["pak"]["sha256"]),
            "movie_count": (inv.get("summary") or {}).get("movie_count"),
            "total_bytes": (inv.get("summary") or {}).get("total_bytes"),
        }
    except Exception as e:  # noqa: BLE001
        out["p95_video_inventory"] = {"error": repr(e)[:200]}
    return out


def pin_sha_in(src_pak, sha):
    s = json.dumps(src_pak).lower()
    return sha in s


def git_provenance(repo):
    out = {}

    def rc(args):
        p = subprocess.run(["git", "-C", repo] + args, capture_output=True, text=True)
        return p.returncode, (p.stdout + p.stderr).strip()[:300]

    for label, a, b in [
        ("5ad3c14a_is_ancestor_of_tag_35e15dee", "5ad3c14af19980e608cbaf7f840f82773c52d967", "35e15deebadc136b9ad76ed51be3d407c6d2afa2"),
        ("5ad3c14a_is_ancestor_of_p93_d8d0a25f", "5ad3c14af19980e608cbaf7f840f82773c52d967", "origin/agent-51/p93"),
        ("tag_35e15dee_is_ancestor_of_p93", "35e15deebadc136b9ad76ed51be3d407c6d2afa2", "origin/agent-51/p93"),
        ("tag_35e15dee_is_ancestor_of_p95", "35e15deebadc136b9ad76ed51be3d407c6d2afa2", "origin/agent-2/p95"),
    ]:
        c, _ = rc(["merge-base", "--is-ancestor", a, b])
        out[label] = (c == 0)
    c, txt = rc(["log", "-1", "--format=%H %s", "35e15deebadc136b9ad76ed51be3d407c6d2afa2"])
    out["tag_35e15dee_commit"] = txt
    return out


def verify_p30(work_dir, gh_dir, pkg_path, p95_wt, pkg_name, ev_dir):
    out = {}
    if not p95_wt or not os.path.isdir(p95_wt):
        return {"skipped": "no --p95-worktree"}
    curated = os.path.join(work_dir, "curated_stage")
    asdl = os.path.join(work_dir, "asdl_stage")
    for d in (curated, asdl):
        if os.path.isdir(d):
            shutil.rmtree(d)
        os.makedirs(d)
        os.link(pkg_path, os.path.join(d, pkg_name))
    for f in ("package-report.json", "build-info.txt", "reproduce.sh", "release-manifest.json", "SHA256SUMS.txt"):
        shutil.copy2(os.path.join(gh_dir, f), os.path.join(curated, f))
    for f in os.listdir(gh_dir):
        shutil.copy2(os.path.join(gh_dir, f), os.path.join(asdl, f))
    common = ["--reference-dir", "analysis/bundle_v2", "--expected-sha256", CANONICAL_SHA,
              "--expected-bytes", str(CANONICAL_BYTES), "--expected-label", "bundle-uniform720-v2",
              "--expected-bundle-packs", "10", "--expected-bundle-entries", "2681", "--expected-bundle-loose", "85",
              "--expected-bundle-pack-bytes", "2444803422", "--expected-bundle-loose-bytes", "118386369",
              "--expected-bundle-total-bytes", "2563189791"]
    for label, d in (("curated_6_files", curated), ("as_downloaded_9_files", asdl)):
        jout = os.path.join(work_dir, f"verify_p30_{label}.json")
        cmd = [sys.executable, os.path.join("tools", "ps4", "release_gate", "verify_p30_release.py"),
               "--release-dir", d, "--full-pkg", os.path.join(d, pkg_name)] + common + ["--json-out", jout]
        rc, so, se = run(cmd, cwd=p95_wt, timeout=600)
        combined = (so + "\n" + se).strip()
        tail = combined[-400:]
        ev_json = os.path.join(ev_dir, f"verify_p30_{label}.json")
        if os.path.exists(jout):
            shutil.copy2(jout, ev_json)
        out[label] = {"rc": rc, "tail": tail, "files": len(os.listdir(d)),
                      "evidence_json": os.path.basename(ev_json) if os.path.exists(ev_json) else None}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--evidence-dir", required=True)
    ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE)))))
    ap.add_argument("--original-dir", default=r"C:\dgps4-cache\original")
    ap.add_argument("--p95-worktree", default=None)
    ap.add_argument("--node", default="node")
    ap.add_argument("--keep-pkg", action="store_true")
    args = ap.parse_args()
    work, ev = args.work_dir, args.evidence_dir
    os.makedirs(work, exist_ok=True)
    os.makedirs(ev, exist_ok=True)
    checks = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail)[:400]})
        print(("PASS " if ok else "FAIL ") + name + (" :: " + str(detail)[:160] if detail else ""), flush=True)

    # 1. wt.obf.js + metadata
    wt_path, wt_info = fetch_wt(work)
    dump(os.path.join(ev, "gofile_wt_script.json"), wt_info)
    runtime_path = os.path.join(work, "gofile_runtime.json")
    meta_path = os.path.join(ev, "gofile_metadata.json")
    codes = list(EXPECTED.keys())
    rc, so, se = run([args.node, BRIDGE, wt_path, runtime_path, meta_path] + codes, timeout=180)
    print(so.strip())
    check("gofile_bridge_rc0", rc == 0, se[-200:])
    meta = json.load(open(meta_path, encoding="utf-8"))
    runtime = json.load(open(runtime_path, encoding="utf-8"))
    for c in codes:
        e = EXPECTED[c]
        md = meta["codes"][c]
        ch = (md.get("children") or [{}])[0]
        rt = runtime.get(c, {}).get("file") or {}
        check(f"metadata_{c}_resolves", md.get("api_status") == "ok" and rt.get("size") == e["bytes"] and ch.get("size") == e["bytes"],
              f"size={ch.get('size')} md5={ch.get('md5')} child_id={ch.get('id')} host={ch.get('link_host')}")
        check(f"metadata_{c}_md5_advertised", ch.get("md5") == e["md5"], f"md5={ch.get('md5')}")

    # 2. full downloads
    dl_dir = os.path.join(work, "dl")
    os.makedirs(dl_dir, exist_ok=True)
    sums = []
    pkg_path = None
    for c in codes:
        e = EXPECTED[c]
        rt = runtime.get(c, {})
        target = os.path.join(dl_dir, f"{c}_{rt['file']['name']}")
        for _ in range(10):
            if not os.path.exists(target):
                break
            try:
                os.remove(target)
            except OSError:
                time.sleep(1.0)
        if os.path.exists(target):
            raise RuntimeError(f"stale target could not be removed: {target}")
        print(f"[{c}] downloading {rt['file']['name']} ({e['bytes']} B)", flush=True)
        attempts, elapsed = download_pkg(rt, target, e)
        sha, md5 = sha256_file(target, md5=True)
        with open(target, "rb") as f:
            magic = f.read(4).hex()
        summary = {
            "code": c, "share_url": f"https://gofile.io/d/{c}", "role": e["role"],
            "folder_id": meta["codes"][c].get("folder_id"),
            "file_id": rt["file"]["id"], "name": rt["file"]["name"],
            "advertised": {"bytes": rt["file"]["size"], "md5": rt["file"]["md5"]},
            "observed": {"bytes": os.path.getsize(target), "sha256": sha, "md5": md5, "magic_hex": magic},
            "expected": {"sha256": e["sha256"], "bytes": e["bytes"], "md5": e["md5"]},
            "checks": {
                "bytes_eq_expected": os.path.getsize(target) == e["bytes"],
                "md5_eq_expected": md5 == e["md5"],
                "md5_eq_advertised": md5 == rt["file"]["md5"],
                "sha256_eq_expected": sha == e["sha256"],
                "magic_ps4_pkg_7f434e54": magic == "7f434e54",
            },
            "elapsed_s": elapsed, "http": attempts,
            "downloaded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        is_canonical = e["sha256"] == CANONICAL_SHA
        summary["fresh_transfer"] = {
            "http_attempts": len(attempts),
            "bytes_after": attempts[-1].get("bytes_after") if attempts else 0,
            "fresh_download_confirmed": bool(attempts) and attempts[-1].get("bytes_after") == os.path.getsize(target),
        }
        summary["is_canonical_release_sha256"] = sha == CANONICAL_SHA
        if e.get("rejected"):
            summary["verdict"] = "REJECTED_ARTIFACT_STILL_LIVE" if sha == e["sha256"] and not is_canonical else "VERDICT_INCONSISTENT"
        elif is_canonical:
            summary["verdict"] = "PASS" if all(summary["checks"].values()) and sha == CANONICAL_SHA else "MISMATCH"
        else:
            # interim TEST-ONLY crash package: must match the user-reported interim
            # hash exactly and must NOT be the canonical final release.
            summary["verdict"] = "PASS_INTERIM_MATCH_NON_RELEASE" if all(summary["checks"].values()) and not is_canonical else "MISMATCH"
        dump(os.path.join(ev, f"download_{c}.json"), summary)
        sums.append(summary)
        print(f"[{c}] {summary['verdict']} bytes={os.path.getsize(target)} sha256={sha} md5={md5} magic={magic} elapsed={elapsed}s", flush=True)
        check(f"download_{c}_sha256", sha == e["sha256"], sha)
        check(f"download_{c}_bytes_md5_magic", os.path.getsize(target) == e["bytes"] and md5 == e["md5"] and magic == "7f434e54",
              f"bytes={os.path.getsize(target)} md5={md5}")
        check(f"download_{c}_fresh_transfer", bool(attempts) and attempts[-1].get("bytes_after") == e["bytes"],
              f"http_attempts={len(attempts)} bytes_after={attempts[-1].get('bytes_after') if attempts else None} elapsed_s={elapsed}")
        if c == "mIkbc6ge":
            pkg_path = target

    # mirror byte identity + declared relation
    by_code = {s["code"]: s for s in sums}
    for m in ("shdjU7So", "bIQhZEZ8"):
        check(f"mirror_{m}_byte_identical_to_official", by_code[m]["observed"]["sha256"] == by_code["mIkbc6ge"]["observed"]["sha256"],
              by_code[m]["observed"]["sha256"])
    check("official_final_sha256_canonical", by_code["mIkbc6ge"]["observed"]["sha256"] == CANONICAL_SHA, by_code["mIkbc6ge"]["observed"]["sha256"])
    check("interim_sha256_matches_user_crash_report", by_code["izfkEH6A"]["observed"]["sha256"] == EXPECTED["izfkEH6A"]["sha256"],
          by_code["izfkEH6A"]["observed"]["sha256"])
    check("withdrawn_link_still_live_serving_rejected_artifact",
          by_code["3riUYlij"]["observed"]["sha256"] == EXPECTED["3riUYlij"]["sha256"] and by_code["3riUYlij"]["observed"]["sha256"] != CANONICAL_SHA,
          f"sha256={by_code['3riUYlij']['observed']['sha256']} bytes={by_code['3riUYlij']['observed']['bytes']}")

    # 3. GitHub release assets fresh
    gh, gh_dir = fetch_github_release(work)
    dump(os.path.join(ev, "gh_release_fresh.json"), gh)
    check("gh_release_assets_all_digests_match", len(gh["assets"]) > 0 and all(a["digest_matches"] for a in gh["assets"]),
          f"assets={gh['assets_count']} updated={gh['updated_at']}")
    cons = release_consistency(gh_dir, pkg_path, args.repo, "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")
    dump(os.path.join(ev, "release_consistency.json"), cons)
    check("sha256sums_all_match_fresh_artifacts", cons["sha256sums_all_match"], f"entries={len([s for s in cons['sha256sums'] if 'entry' in s])}")
    check("release_manifest_files_match_fresh", cons["release_manifest_all_match"] and cons["release_manifest_pkg"]["match"], "")
    check("as_downloaded_assets_not_all_in_manifest", len(cons["assets_not_in_manifest_files"]) == 5, ",".join(cons["assets_not_in_manifest_files"]))
    check("committed_p93_evidence_normalized_equal_fresh", all(c.get("normalized_equal") for c in cons["committed_p93_vs_fresh"]),
          ";".join(f"{c['name']}:{c.get('committed_bytes')}/{c.get('fresh_bytes')} crlf={c.get('committed_crlf')}/{c.get('fresh_crlf')}" for c in cons["committed_p93_vs_fresh"]))

    # build-info / reproduce claims (M4, M7)
    bi_txt = open(os.path.join(gh_dir, "build-info.txt"), encoding="utf-8", errors="replace").read()
    kv = dict(line.split("=", 1) for line in bi_txt.splitlines() if "=" in line)
    kv = {k.strip(): v.strip() for k, v in kv.items()}
    rp_txt = open(os.path.join(gh_dir, "reproduce.sh"), encoding="utf-8", errors="replace").read()
    meta_claims = {
        "build_info_pkg_report_sha256_field": kv.get("pkg_report_sha256"),
        "package_report_sha256_fresh": cons["release_manifest_files"][0]["observed_sha256"],
        "pkg_report_field_equals_pkg_sha_not_package_report_sha": kv.get("pkg_report_sha256") == CANONICAL_SHA and kv.get("pkg_report_sha256") != cons["release_manifest_files"][0]["observed_sha256"],
        "reproduce_host_path_dgps4_a30_occurrences": len(re.findall(r"dgps4-a30", rp_txt)),
        "reproduce_repo_commit_at_build": (re.search(r"repo_commit_at_build=['\"]?([0-9a-f]{40})", rp_txt) or [None, None])[1],
        "reproduce_PS4_PACKAGE_MODE": (re.search(r"PS4_PACKAGE_MODE=['\"]?([a-z]+)", rp_txt) or [None, None])[1],
        "reproduce_PS4_SPLIT_RELEASE": (re.search(r"PS4_SPLIT_RELEASE=['\"]?([01])", rp_txt) or [None, None])[1],
        "reproduce_extra_file_entries": len(re.findall(r"extra_file_at_build=", rp_txt)),
        "reproduce_git_mangled_path_refs": len(re.findall(r"C:/Program Files/Git", rp_txt)),
    }
    dump(os.path.join(ev, "release_meta_claims.json"), meta_claims)
    check("build_info_pkg_report_sha256_mislabeled_M4", meta_claims["pkg_report_field_equals_pkg_sha_not_package_report_sha"], meta_claims["build_info_pkg_report_sha256_field"])
    check("reproduce_host_path_leak_M7", meta_claims["reproduce_host_path_dgps4_a30_occurrences"] > 0 and meta_claims["reproduce_repo_commit_at_build"] == "5ad3c14af19980e608cbaf7f840f82773c52d967",
          f"dgps4-a30={meta_claims['reproduce_host_path_dgps4_a30_occurrences']} commit={meta_claims['reproduce_repo_commit_at_build']}")

    # 4. original pins
    op = original_pins(args.original_dir, args.repo)
    dump(os.path.join(ev, "original_pins_fresh.json"), op)
    check("original_exe_pin_matches_fresh_cache", op["files"].get("exe", {}).get("match") is True, op["files"].get("exe", {}).get("sha256"))
    check("original_pak_pin_matches_fresh_cache", op["files"].get("pak", {}).get("match") is True, op["files"].get("pak", {}).get("sha256"))
    vi = op.get("p95_video_inventory", {})
    check("tracked_p95_video_inventory_sha_and_pak_pin", vi.get("pin_prefix_matches") is True and vi.get("source_pak_sha_matches_original") is True,
          f"sha={vi.get('git_sha256')} pak_match={vi.get('source_pak_sha_matches_original')} movies={vi.get('movie_count')} bytes={vi.get('total_bytes')}")

    # 5. git provenance
    gp = git_provenance(args.repo)
    dump(os.path.join(ev, "git_provenance.json"), gp)
    check("declared_source_5ad3c14a_absent_from_tag_M7", gp.get("5ad3c14a_is_ancestor_of_tag_35e15dee") is False and gp.get("5ad3c14a_is_ancestor_of_p93_d8d0a25f") is False,
          f"tag_has_source={gp.get('5ad3c14a_is_ancestor_of_tag_35e15dee')} p93_has_source={gp.get('5ad3c14a_is_ancestor_of_p93_d8d0a25f')}")

    # 6. verify_p30 artifact mode
    vp = verify_p30(work, gh_dir, pkg_path, args.p95_worktree, "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg", ev)
    dump(os.path.join(ev, "verify_p30_release_rerun.json"), vp)
    if "skipped" not in vp:
        check("verify_p30_curated_6_files_PASS_160", vp["curated_6_files"]["rc"] == 0 and "checks=160/160" in vp["curated_6_files"]["tail"], vp["curated_6_files"]["tail"].replace("\n", " | "))
        check("verify_p30_as_downloaded_9_files_FAIL_159", vp["as_downloaded_9_files"]["rc"] == 1 and "checks=159/160" in vp["as_downloaded_9_files"]["tail"], vp["as_downloaded_9_files"]["tail"].replace("\n", " | "))

    # 7. summary
    summary = {
        "schema": "dgps4.par13.agent35.p13e-fresh-download/1",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "pins": {"candidate_p95": "a520f1f1", "p93": "d8d0a25f", "final_pkg_sha256": CANONICAL_SHA, "final_pkg_bytes": CANONICAL_BYTES,
                 "mirrors": ["https://gofile.io/d/shdjU7So", "https://gofile.io/d/bIQhZEZ8"],
                 "wt_script_sha256": wt_info["sha256"]},
        "downloads": [{k: s[k] for k in ("code", "role", "share_url", "file_id", "name", "observed", "expected", "verdict", "elapsed_s")} for s in sums],
        "checks": checks,
        "checks_total": len(checks),
        "checks_passed": sum(1 for c in checks if c["ok"]),
        "verdict": "PASS" if all(c["ok"] for c in checks) else "FAIL",
        "notes": [
            "withdrawn 3riUYlij is still live and serves the rejected bad-ELF PKG sha256 14681c9e... (matches p95 README/p93 retraction hash)",
            "as-downloaded GitHub release dir = 8 API assets + Gofile-hosted PKG = 9 files; verify_p30 expects curated 6 files and flags 3 extras",
        ],
    }
    dump(os.path.join(ev, "p13e_summary.json"), summary)
    print(f"\nP13E_SUMMARY verdict={summary['verdict']} checks={summary['checks_passed']}/{summary['checks_total']}")
    if not args.keep_pkg:
        def safe_remove(p):
            for i in range(6):
                if not os.path.exists(p):
                    return True
                try:
                    os.remove(p)
                    return True
                except OSError:
                    time.sleep(1.0)
            print(f"WARN cleanup left {p} (locked by another process)")
            return False
        for d in ("curated_stage", "asdl_stage"):
            p = os.path.join(work, d)
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
        for s in sums:
            safe_remove(os.path.join(dl_dir, f"{s['code']}_{s['name']}"))
    return 0 if summary["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
