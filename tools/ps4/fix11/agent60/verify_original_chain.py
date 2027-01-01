#!/usr/bin/env python3
"""fix11 helper agent-60 (H3): original-game input provenance cross-check.

Verifies the committed packaging-input manifests against the original game
cache (C:\\dgps4-cache\\original) and the canonical PKG extraction:

  1. original exe / pak hashes match committed manifest source pins;
  2. 85 original MP4 payloads re-carved directly from the original .pak match
     analysis/video/extracted_manifest.json (sha256 5a3c8e2b...) byte-for-byte
     (sha256/size/offset, no overlaps, total 484,012,981 B);
  3. uniform720 prepared_movies_manifest.json (370f53cf...) source_manifest pin
     is 5a3c8e2b, its 85 input sha256s equal the original carves, and its 85
     outputs equal the extracted PKG movie payloads (movies/ + assets/video/);
  4. 7 shader .sb payloads in the extracted PKG equal the committed p92
     shader-manifest pins;
  5. 47 font-atlas .r8 pages in the extracted PKG equal the committed
     analysis/fonts/font_atlas_manifest.json pins, and the font inventory
     entries (source payload sha256) equal the original extraction manifest
     entries for the same original paths;
  6. every staged analysis/ + data/ file in the extracted PKG is compared to
     the git blob at a candidate commit (param --git-ref) to expose
     uncommitted/stale packaging inputs.

No files are modified. Output: JSON report (--out) + short stdout summary.
Exit code 0 only when every check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob(repo: str, ref: str, relpath: str):
    p = subprocess.run(["git", "cat-file", "blob", f"{ref}:{relpath}"],
                       cwd=repo, capture_output=True)
    if p.returncode != 0:
        return None
    return p.stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--original-root", default=r"C:\dgps4-cache\original")
    ap.add_argument("--candidate-tree", required=True,
                    help="worktree of the candidate commit (for committed manifests)")
    ap.add_argument("--git-ref", default="HEAD",
                    help="candidate commit used for committed-input comparison")
    ap.add_argument("--extract-root", required=True,
                    help="extracted canonical PKG uroot directory")
    ap.add_argument("--uniform-manifest", required=True,
                    help="path to the uniform720 prepared_movies_manifest.json to verify")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    repo = os.path.abspath(args.candidate_tree)
    ext = os.path.abspath(args.extract_root)
    res = {"schema": "dgps4.fix11.agent60.original_chain.v1", "checks": {}}
    ok_all = True

    def check(name, ok, **kw):
        nonlocal ok_all
        res["checks"][name] = {"ok": bool(ok), **kw}
        if not ok:
            ok_all = False
        print(("PASS " if ok else "FAIL ") + name + " " +
              json.dumps({k: v for k, v in kw.items() if not isinstance(v, (list, dict))})[:200])

    # 1. original exe / pak
    exe = os.path.join(args.original_root, "PUKEY_GODDESS_SHOT_TRICK", "Binaries",
                       "Win64", "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    pak = os.path.join(args.original_root, "PUKEY_GODDESS_SHOT_TRICK", "Content",
                       "Paks", "PUKEY_GODDESS_SHOT_TRICK-Windows.pak")
    exe_sha, exe_size = sha256_file(exe), os.path.getsize(exe)
    pak_sha, pak_size = sha256_file(pak), os.path.getsize(pak)
    # committed pins: extraction manifest source.pak + analysis/video/extracted_manifest.json
    em_path = os.path.join(repo, "analysis", "video", "extracted_manifest.json")
    em_sha = sha256_file(em_path)
    em = json.load(open(em_path, encoding="utf-8"))
    src_pak = em["source"]["pak"]
    check("original_exe_hash", exe_sha == "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
          and exe_size == 151393064, sha256=exe_sha, bytes=exe_size,
          pinned="9c657b78... / 151393064 B (original exe cite)")
    check("original_pak_matches_committed_source",
          pak_sha == src_pak["sha256"] and pak_size == src_pak["bytes"],
          sha256=pak_sha, bytes=pak_size, pinned=src_pak["sha256"])
    check("extracted_manifest_sha", em_sha == "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b",
          sha256=em_sha, bytes=os.path.getsize(em_path))

    # 2. re-carve 85 original movies directly from original .pak
    vids = em["videos"]
    ok = 0
    bad = []
    total = 0
    spans = []
    with open(pak, "rb") as f:
        for v in vids:
            pe = v["pak_entry"]
            off, sz = pe["payload_offset"], pe["payload_size"]
            f.seek(off)
            data = f.read(sz)
            h = hashlib.sha256(data).hexdigest()
            total += len(data)
            spans.append((off, off + sz))
            if h == v["sha256"] and sz == v["bytes"]:
                ok += 1
            else:
                bad.append({"file": v["filename"], "got": h, "want": v["sha256"]})
    spans.sort()
    overlaps = sum(1 for a, b in zip(spans, spans[1:]) if b[0] < a[1])
    check("original_mp4_carve_85", ok == 85 and not bad and overlaps == 0
          and total == em["extraction"]["total_bytes"],
          manifest_videos=len(vids), matched=ok, mismatched=len(bad),
          total_bytes=total, expected_total=em["extraction"]["total_bytes"],
          overlaps=overlaps, bad=bad[:10])

    # 3. uniform720 prepared manifest vs original carves + PKG payloads
    um_path = os.path.abspath(args.uniform_manifest)
    um_sha = sha256_file(um_path)
    um = json.load(open(um_path, encoding="utf-8"))
    orig_by_sha = {}
    for v in vids:
        orig_by_sha[v["sha256"]] = v
    um_vids = um["videos"]
    src_match = 0
    src_bad = []
    out_ok = 0
    out_bad = []
    out_total = 0
    for v in um_vids:
        inp, out = v["input"], v["output"]
        if inp["sha256"] in orig_by_sha and inp["bytes"] == orig_by_sha[inp["sha256"]]["bytes"]:
            src_match += 1
        else:
            src_bad.append(v["filename"])
        rel = v["output_relpath"].replace("\\", "/")
        # expected e.g. movies/movie_00.mp4 ; check both /movies/ and /assets/video/
        name = os.path.basename(rel)
        for sub in ("movies", "assets/video"):
            p = os.path.join(ext, sub.replace("/", os.sep), name)
            if not os.path.isfile(p):
                out_bad.append({"file": f"{sub}/{name}", "err": "missing"})
                continue
            got = sha256_file(p)
            if got == out["sha256"] and os.path.getsize(p) == out["bytes"]:
                if sub == "movies":
                    out_ok += 1
                    out_total += os.path.getsize(p)
            else:
                out_bad.append({"file": f"{sub}/{name}", "got": got, "want": out["sha256"]})
    check("uniform720_manifest_pin",
          um_sha == "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
          and um.get("source_manifest", {}).get("sha256") == em_sha,
          sha256=um_sha, bytes=os.path.getsize(um_path),
          source_manifest_sha=um.get("source_manifest", {}).get("sha256"),
          policy=um.get("policy"), actions=um.get("summary", {}).get("actions"),
          pack_digest=um.get("summary", {}).get("pack_digest_sha256"))
    check("uniform720_inputs_equal_original_carves",
          src_match == len(um_vids) and not src_bad,
          inputs=len(um_vids), matched=src_match, bad=src_bad[:10])
    check("pkg_movies_equal_uniform720_outputs",
          out_ok == len(um_vids) and not out_bad and out_total == um["summary"]["output_bytes"],
          outputs=len(um_vids), matched=out_ok, total_bytes=out_total,
          expected_total=um["summary"]["output_bytes"], bad=out_bad[:10])

    # manifest copies inside PKG
    copies = {}
    for rel in ("movies/prepared_movies_manifest.json", "assets/prepared_movies_manifest.json",
                "analysis/video/prepared_movies_manifest.json"):
        p = os.path.join(ext, rel.replace("/", os.sep))
        copies[rel] = sha256_file(p) if os.path.isfile(p) else "ABSENT"
    check("pkg_manifest_copies_370f53cf",
          all(v == um_sha for v in copies.values() if v != "ABSENT") and
          any(v == um_sha for v in copies.values()),
          copies=copies)

    # 4. shaders: committed p92 shader-manifest pins vs PKG payloads
    sm_rel = "reports/evidence/p92/shader-manifest.json"
    sm_bytes = git_blob(repo, args.git_ref, sm_rel)
    sm = json.loads(sm_bytes)
    sh_ok = 0
    sh_bad = []
    for s in sm["shaders"]:
        p = os.path.join(ext, "assets", "shaders", s["file"])
        if not os.path.isfile(p):
            sh_bad.append({"file": s["file"], "err": "missing"})
            continue
        got, sz = sha256_file(p), os.path.getsize(p)
        if got == s["sha256"] and sz == s["size"]:
            sh_ok += 1
        else:
            sh_bad.append({"file": s["file"], "got": got, "want": s["sha256"]})
    check("pkg_shaders_equal_p92_manifest", sh_ok == len(sm["shaders"]) == 7 and not sh_bad,
          matched=sh_ok, total=len(sm["shaders"]), bad=sh_bad,
          manifest_git_sha256=hashlib.sha256(sm_bytes).hexdigest(),
          manifest_bytes=len(sm_bytes))

    # 5. font atlas pages + font inventory source provenance
    fa_path = os.path.join(repo, "analysis", "fonts", "font_atlas_manifest.json")
    fa = json.load(open(fa_path, encoding="utf-8"))
    fa_ok = 0
    fa_bad = []
    fa_total = 0
    for pg in fa["pages"]:
        p = os.path.join(ext, "analysis", "fonts", "atlas", pg["file"])
        if not os.path.isfile(p):
            fa_bad.append({"file": pg["file"], "err": "missing"})
            continue
        got, sz = sha256_file(p), os.path.getsize(p)
        if got == pg["sha256"] and sz == pg["bytes"]:
            fa_ok += 1
            fa_total += sz
        else:
            fa_bad.append({"file": pg["file"], "got": got, "want": pg["sha256"]})
    check("pkg_font_pages_equal_manifest",
          fa_ok == fa["page_count"] == 47 and not fa_bad and fa_total == fa["total_page_bytes"],
          matched=fa_ok, total=fa["page_count"], total_bytes=fa_total,
          expected_total=fa["total_page_bytes"], bad=fa_bad[:10],
          manifest_sha256=sha256_file(fa_path))

    # font inventory entries vs original extraction manifest (path -> sha256)
    ex_path_sha = {}
    for part in ("manifest.part-000.jsonl", "manifest.part-001.jsonl", "manifest.part-002.jsonl"):
        for line in open(os.path.join(repo, "analysis", "extraction", part), encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            o = json.loads(line)
            ex_path_sha[o["path"]] = (o["sha256"], o["size"])
    fi = json.load(open(os.path.join(repo, "analysis", "fonts", "font_inventory.json"), encoding="utf-8"))
    fi_ok = 0
    fi_bad = []
    for e in fi["fonts"] + fi.get("font_related_non_font", []):
        cpath = e.get("container_path")
        sha = e.get("sha256")
        if isinstance(sha, dict):
            sha = sha.get("extracted_payload")
        if cpath in ex_path_sha and sha:
            if ex_path_sha[cpath][0] == sha:
                fi_ok += 1
            else:
                fi_bad.append({"path": cpath, "inventory": sha, "extraction": ex_path_sha[cpath][0]})
    total_fi = len([e for e in fi["fonts"] + fi.get("font_related_non_font", [])
                    if e.get("container_path") in ex_path_sha and e.get("sha256")])
    check("font_inventory_matches_original_extraction", fi_ok == total_fi and not fi_bad and total_fi > 0,
          matched=fi_ok, comparable=total_fi, bad=fi_bad[:10])

    # 6. staged analysis/ + data/ files vs committed git blobs at git-ref
    staged = []
    for top in ("analysis", "data"):
        base = os.path.join(ext, top)
        if not os.path.isdir(base):
            continue
        for dp, _dn, fn in os.walk(base):
            for f in fn:
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, ext).replace("\\", "/")
                staged.append(rel)
    staged.sort()
    identical = 0
    absent = []
    absent_generated = []
    stale = []
    for rel in staged:
        blob = git_blob(repo, args.git_ref, rel)
        disk = open(os.path.join(ext, rel.replace("/", os.sep)), "rb").read()
        if blob is None:
            # generated font-atlas pages are rebuilt locally from
            # analysis/fonts/font_atlas_manifest.json and are intentionally
            # not tracked in git (verified in check pkg_font_pages_equal_manifest)
            if rel.startswith("analysis/fonts/atlas/") and rel.endswith(".r8"):
                absent_generated.append(rel)
            else:
                absent.append(rel)
        elif blob == disk:
            identical += 1
        else:
            stale.append({"path": rel, "staged_sha256": hashlib.sha256(disk).hexdigest(),
                          "git_sha256": hashlib.sha256(blob).hexdigest(),
                          "staged_bytes": len(disk), "git_bytes": len(blob)})
    res["staged_analysis_data"] = {
        "git_ref": args.git_ref, "staged_total": len(staged),
        "identical_to_git": identical,
        "absent_from_git_generated_font_pages": len(absent_generated),
        "absent_from_git": absent,
        "stale_vs_git": stale,
    }
    check("staged_analysis_data_committed_at_ref",
          not stale and not absent,
          staged=len(staged), identical=identical,
          absent_unexpected=len(absent), absent_generated_font_pages=len(absent_generated),
          stale=len(stale),
          absent_sample=absent[:10], stale_sample=stale[:10])

    res["ok"] = ok_all
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=2, sort_keys=True)
    print("OVERALL", "PASS" if ok_all else "FAIL", "->", args.out)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
