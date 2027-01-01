#!/usr/bin/env python3
"""par09 row P09-A verifier (agent-30): uniform720 prepared-movies manifest
regeneration vs candidate manifest, candidate bundle payloads and original
media inventory.

This is derived-evidence tooling only: it never writes game media and only
reads small JSON/text manifests plus hashes of prepared/original movie files.

What it checks
--------------
1. Regenerated manifest (output of tools/ps4/prepare_movies.py --policy
   uniform720) summary: 85 inputs/outputs/passed/failed=0, actions=transcode*85,
   1280x720 x85, High@L4.0 x85, pack_digest recomputed from the per-video
   records equals the declared digest a670e088...
2. Candidate manifest (uniform720, 370f53cf...) per-video records vs the
   regenerated manifest: every field of all 85 video entries equal; top-level
   differences are listed explicitly (run metadata only).
3. Regenerated outputs on disk: sha256 + bytes vs candidate manifest, bundle v2
   SHA256SUMS video/movie_XX.mp4 entries, and committed fragment entries.
4. Original inventory: committed extracted_manifest.json (5a3c8e2b...) vs
   regenerated manifest inputs (sha256/bytes/filename/source path/category) and
   optional freshly extracted originals + video_inventory.json (a706f8b9...).
5. Canonical PKG payload hashes collected from extracted canonical PKG trees
   (`HASH<TAB>movies|assets\\video<TAB>movie_XX.mp4<TAB>bytes<TAB>sha256`,
   `MANIFEST<TAB>rel<TAB>bytes<TAB>sha256`, `PKG<TAB>bytes<TAB>sha256`):
   every movie payload in both /app0/movies and /app0/assets/video (if present)
   must match the regenerated/candidate output sha256+bytes, and all manifest
   copies must be the candidate manifest file.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

EXPECTED_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
EXPECTED_CANDIDATE_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
EXPECTED_SOURCE_MANIFEST_SHA = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
EXPECTED_GENERATOR_SHA = "dc8ee9de3dc7c2e888833d5f585b51fd32377cf8444a009d07df5b978ddd3f65"
N = 85


def deep_diff(a, b, path=""):
    """Return [(json_pointer_path, a_value, b_value)] for all semantic diffs."""
    out = []
    if type(a) is not type(b):
        return [(path, a, b)]
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append((path + "/" + k, "<absent>", b[k]))
            elif k not in b:
                out.append((path + "/" + k, a[k], "<absent>"))
            else:
                out += deep_diff(a[k], b[k], path + "/" + k)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append((path, f"len={len(a)}", f"len={len(b)}"))
        for i, (x, y) in enumerate(zip(a, b)):
            out += deep_diff(x, y, path + f"[{i}]")
    elif a != b:
        out.append((path, a, b))
    return out


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(4 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def pack_digest(videos: list[dict]) -> str:
    lines = []
    for v in sorted(videos, key=lambda x: x["index"]):
        lines.append(
            f'{v["index"]}\t{v["action"]}\t{v["input"]["sha256"]}\t'
            f'{v["output"]["sha256"]}\t{v["output"]["bytes"]}\n'
        )
    return hashlib.sha256("".join(lines).encode("ascii")).hexdigest()


def parse_canonical_hash_file(path: Path) -> dict:
    out = {"movies": {}, "assets_video": {}, "manifests": {}, "pkg": None, "other": []}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.rstrip("\n").split("\t")
        if not parts or not parts[0]:
            continue
        kind = parts[0]
        if kind == "HASH" and len(parts) == 5:
            sub = parts[1].replace("\\", "/").strip("/")
            name, nbytes, digest = parts[2], int(parts[3]), parts[4].lower()
            if sub == "movies":
                out["movies"][name] = {"bytes": nbytes, "sha256": digest}
            elif sub in ("assets/video", "video"):
                out["assets_video"][name] = {"bytes": nbytes, "sha256": digest}
            else:
                out["other"].append(line)
        elif kind == "MANIFEST" and len(parts) == 4:
            out["manifests"][parts[1]] = {"bytes": int(parts[2]), "sha256": parts[3].lower()}
        elif kind == "PKG" and len(parts) == 3:
            out["pkg"] = {"bytes": int(parts[1]), "sha256": parts[2].lower()}
        else:
            out["other"].append(line)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--regen-manifest", required=True)
    ap.add_argument("--regen-out-dir", required=True, help="prepared output root containing movies/movie_XX.mp4")
    ap.add_argument("--candidate-manifest", required=True)
    ap.add_argument("--extracted-manifest", required=True)
    ap.add_argument("--fresh-extracted-manifest", default=None)
    ap.add_argument("--extracted-root", default=None, help="if set, re-hash extracted original movies on disk")
    ap.add_argument("--bundle-sums", default=None, help="bundle v2 SHA256SUMS text file")
    ap.add_argument("--fragment", default=None, help="committed analysis/video/video_fragment_uniform720.json")
    ap.add_argument("--video-inventory", default=None, help="analysis/video/video_inventory.json (boot pin a706f8b9)")
    ap.add_argument("--canonical-hashes", nargs="*", default=[], help="peer canonical extract hash listings")
    ap.add_argument("--gen-manifest", default=None,
                    help="manifest emitted by gen_uniform720_manifest.py over the freshly prepared payloads")
    ap.add_argument("--generator-script", default=None,
                    help="gen_uniform720_manifest.py copy (expected sha dc8ee9de...)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    regen_p = Path(args.regen_manifest)
    cand_p = Path(args.candidate_manifest)
    R = json.loads(regen_p.read_text(encoding="utf-8"))
    C = json.loads(cand_p.read_text(encoding="utf-8"))
    E = json.loads(Path(args.extracted_manifest).read_text(encoding="utf-8"))
    res: dict = {"row": "P09-A", "tool": "tools/ps4/par09/agent30/verify_p09a_manifest.py"}

    # --- manifests pins -----------------------------------------------------
    res["manifests"] = {
        "regenerated": {"path": str(regen_p), "bytes": regen_p.stat().st_size, "sha256": sha256_file(regen_p)},
        "candidate": {"path": str(cand_p), "bytes": cand_p.stat().st_size, "sha256": sha256_file(cand_p),
                      "sha_matches_pin_370f53cf": sha256_file(cand_p) == EXPECTED_CANDIDATE_MANIFEST_SHA},
        "extracted_committed": {"bytes": Path(args.extracted_manifest).stat().st_size,
                                "sha256": sha256_file(Path(args.extracted_manifest)),
                                "sha_matches_pin_5a3c8e2b": sha256_file(Path(args.extracted_manifest)) == EXPECTED_SOURCE_MANIFEST_SHA},
    }
    if args.fresh_extracted_manifest:
        fe = Path(args.fresh_extracted_manifest)
        E2 = json.loads(fe.read_text(encoding="utf-8"))
        a = dict(E2); b = dict(E)
        a.pop("generated_utc", None); b.pop("generated_utc", None)
        res["fresh_extracted_manifest"] = {
            "bytes": fe.stat().st_size, "sha256": sha256_file(fe),
            "video_level_diffs": sum(1 for x, y in zip(E2["videos"], E["videos"]) if x != y),
            "equal_except_generated_utc": a == b,
        }

    # --- regenerated summary + digests --------------------------------------
    def summary_view(m):
        keys = ("inputs", "outputs", "passed", "failed", "actions", "escalated", "input_audio_tracks",
                "input_bytes", "output_bytes", "output_ratio", "input_duration_seconds",
                "output_duration_seconds", "output_resolutions", "output_video_profiles",
                "checks", "pack_digest_sha256", "wall_seconds")
        return {k: m["summary"].get(k) for k in keys}

    rs, cs = summary_view(R), summary_view(C)
    digest_r = pack_digest(R["videos"]); digest_c = pack_digest(C["videos"])
    res["regenerated"] = {
        "policy": R.get("policy"), "schema": R.get("schema"), "summary": rs,
        "recomputed_pack_digest": digest_r,
        "pack_digest_matches_pin": digest_r == EXPECTED_PACK_DIGEST == rs["pack_digest_sha256"],
        "core_pass": (rs["inputs"] == 85 and rs["outputs"] == 85 and rs["passed"] == 85 and rs["failed"] == 0
                      and rs["actions"] == {"transcode": 85}
                      and rs["output_resolutions"] == {"1280x720": 85}
                      and rs["output_video_profiles"] == {"High@L4.0": 85}
                      and rs["input_bytes"] == 484012981 and rs["output_bytes"] == 118386369
                      and digest_r == EXPECTED_PACK_DIGEST),
    }
    res["candidate_summary"] = {"policy": C.get("policy"), "summary": cs, "recomputed_pack_digest": digest_c,
                                "pack_digest_matches_pin": digest_c == EXPECTED_PACK_DIGEST}

    # --- per-video equivalence ---------------------------------------------
    rv = {v["index"]: v for v in R["videos"]}; cv = {v["index"]: v for v in C["videos"]}
    video_field_diffs = {}
    mism = {"input_sha": [], "input_bytes": [], "output_sha": [], "output_bytes": [], "filename": [], "source_relpath": [], "category": []}
    for i in range(N):
        r, c = rv.get(i), cv.get(i)
        if r is None or c is None:
            mism["filename"].append(i); continue
        if r["input"]["sha256"] != c["input"]["sha256"]: mism["input_sha"].append(i)
        if r["input"]["bytes"] != c["input"]["bytes"]: mism["input_bytes"].append(i)
        if r["output"]["sha256"] != c["output"]["sha256"]: mism["output_sha"].append(i)
        if r["output"]["bytes"] != c["output"]["bytes"]: mism["output_bytes"].append(i)
        if r["filename"] != c["filename"]: mism["filename"].append(i)
        if r["source_relpath"] != c["source_relpath"]: mism["source_relpath"].append(i)
        if r.get("category") != c.get("category"): mism["category"].append(i)
        for k in sorted(set(r) & set(c)):
            if r[k] != c[k]:
                video_field_diffs.setdefault(k, []).append(i)
    candidate_only_keys = sorted({k for v in C["videos"] for k in v} - {k for v in R["videos"] for k in v})
    regen_only_keys = sorted({k for v in R["videos"] for k in v} - {k for v in C["videos"] for k in v})
    res["regen_vs_candidate"] = {
        "counts": {"regen": len(R["videos"]), "candidate": len(C["videos"])},
        "key_output_mismatches": mism,
        "video_entry_field_diffs": {k: {"count": len(v), "indices_sample": v[:5]} for k, v in video_field_diffs.items()},
        "video_entry_keys_only_candidate": candidate_only_keys,
        "video_entry_keys_only_regen": regen_only_keys,
        "all_85_video_entries_identical": (not video_field_diffs and not candidate_only_keys and not regen_only_keys
                                           and len(R["videos"]) == 85 and len(C["videos"]) == 85),
    }
    top_diffs = {}
    for k in sorted(set(R) | set(C)):
        if k == "videos":
            continue
        if R.get(k) != C.get(k):
            if k == "recipe":
                rk, ck = set(R[k]), set(C[k])
                top_diffs[k] = {
                    "keys_only_candidate": {x: C[k][x] for x in sorted(ck - rk)},
                    "keys_only_regen": sorted(rk - ck),
                    "keys_differing": [x for x in sorted(rk & ck) if R[k][x] != C[k][x]],
                }
            else:
                top_diffs[k] = {"regen": R.get(k), "candidate": C.get(k)}
    res["regen_vs_candidate"]["top_level_diffs"] = top_diffs

    # --- canonical generator (gen_uniform720_manifest.py) run --------------
    if args.gen_manifest:
        gp = Path(args.gen_manifest)
        gb = gp.read_bytes()
        G = json.loads(gb.decode("utf-8"))
        gdiffs = deep_diff(G, C)
        Gp = copy.deepcopy(G)
        Gp["generated_utc"] = C["generated_utc"]
        Gp["summary"]["wall_seconds"] = C["summary"]["wall_seconds"]
        pinned_raw = (json.dumps(Gp, indent=2) + "\n").encode("utf-8").replace(b"\n", b"\r\n")
        pinned_sha = hashlib.sha256(pinned_raw).hexdigest()
        res["generator_manifest"] = {
            "path": str(gp), "bytes": len(gb), "sha256": hashlib.sha256(gb).hexdigest(),
            "crlf_pairs": gb.count(b"\r\n"),
            "semantic_diffs_vs_candidate": [{"path": p, "gen": a, "candidate": b} for p, a, b in gdiffs],
            "diffs_only_run_metadata": all(p in ("/generated_utc", "/summary/wall_seconds") for p, _, _ in gdiffs),
            "pinned_run_metadata": {"generated_utc": C["generated_utc"], "wall_seconds": C["summary"]["wall_seconds"]},
            "pinned_sha256": pinned_sha, "pinned_bytes": len(pinned_raw),
            "pinned_bytes_equal_candidate": pinned_raw == cand_p.read_bytes(),
            "pinned_sha_equals_candidate": pinned_sha == EXPECTED_CANDIDATE_MANIFEST_SHA,
        }
        if args.generator_script:
            sp = Path(args.generator_script)
            ssha = sha256_file(sp)
            res["generator_manifest"]["generator_script"] = {
                "path": str(sp), "bytes": sp.stat().st_size, "sha256": ssha,
                "sha_matches_agent48_pin_dc8ee9de": ssha == EXPECTED_GENERATOR_SHA,
            }

    # --- regenerated outputs on disk ---------------------------------------
    out_movies = Path(args.regen_out_dir) / "movies"
    disk_match_cand = 0; total_bytes = 0; bad = []
    for i in range(N):
        p = out_movies / f"movie_{i:02d}.mp4"
        if not p.exists():
            bad.append({"index": i, "error": "missing"}); continue
        b = p.read_bytes(); h = hashlib.sha256(b).hexdigest(); total_bytes += len(b)
        c = cv[i]["output"] if i in cv else None
        if c and h == c["sha256"] and len(b) == c["bytes"]:
            disk_match_cand += 1
        else:
            bad.append({"index": i, "disk_sha256": h, "disk_bytes": len(b),
                        "candidate": c})
    res["regenerated_outputs_on_disk"] = {
        "files_expected": N, "total_bytes": total_bytes, "match_candidate_manifest": disk_match_cand, "bad": bad,
    }
    # --- bundle v2 SHA256SUMS ----------------------------------------------
    if args.bundle_sums:
        bundle = {}
        for line in Path(args.bundle_sums).read_text().splitlines():
            if line.strip():
                h, p = line.split(None, 1)
                bundle[p.strip()] = h.lower()
        matched = sum(1 for i in range(N) if bundle.get(f"video/movie_{i:02d}.mp4") == cv[i]["output"]["sha256"])
        res["bundle_v2"] = {
            "loose_video_entries": sum(1 for k in bundle if k.startswith("video/")),
            "matched_candidate_manifest_outputs": matched,
            "matched_regenerated_disk_outputs": sum(
                1 for i in range(N)
                if bundle.get(f"video/movie_{i:02d}.mp4")
                and (out_movies / f"movie_{i:02d}.mp4").exists()
                and bundle[f"video/movie_{i:02d}.mp4"] == sha256_file(out_movies / f"movie_{i:02d}.mp4")
            ),
        }
    # --- committed fragment entries ----------------------------------------
    if args.fragment:
        frag = json.loads(Path(args.fragment).read_text(encoding="utf-8"))
        entries = frag.get("entries", [])
        ent_ok = 0
        for i in range(N):
            e = next((x for x in entries if x.get("path") == f"video/movie_{i:02d}.mp4"), None)
            if e and e.get("sha256") == cv[i]["output"]["sha256"] and e.get("raw_size") == cv[i]["output"]["bytes"]:
                ent_ok += 1
        res["fragment_uniform720"] = {
            "entries": len(entries),
            "entries_matching_candidate_output_sha_bytes": ent_ok,
        }

    # --- original inventory -------------------------------------------------
    ev = {v["index"]: v for v in E["videos"]}
    inv_bad = []
    for i in range(N):
        e, r = ev.get(i), rv.get(i)
        if e is None or r is None:
            inv_bad.append({"index": i, "error": "missing"}); continue
        for fld, ef in (("filename", "filename"), ("source_relpath", "pak_path"), ("category", "category")):
            if e.get(ef) != r.get(fld):
                inv_bad.append({"index": i, "field": fld, "extracted": e.get(ef), "regen": r.get(fld)})
        if e["sha256"] != r["input"]["sha256"]:
            inv_bad.append({"index": i, "field": "input_sha"})
        if e["bytes"] != r["input"]["bytes"]:
            inv_bad.append({"index": i, "field": "input_bytes"})
    res["original_inventory"] = {
        "extracted_entries": len(E["videos"]), "regen_entries": len(R["videos"]),
        "mismatches": len(inv_bad), "mismatch_rows": inv_bad[:10],
        "summary": E.get("summary"),
        "categories": dict(sorted(Counter(v["category"] for v in R["videos"]).items())),
    }
    if args.video_inventory:
        vi_p = Path(args.video_inventory)
        VI = json.loads(vi_p.read_text(encoding="utf-8"))
        vi_by_pak = {m["pak_path_relative_to_mount"]: m for m in VI["movies"]}
        vi_bad = []
        for i in range(N):
            r = rv[i]; m = vi_by_pak.get(r["source_relpath"])
            if not m:
                vi_bad.append({"index": i, "error": "missing_in_video_inventory"}); continue
            if m.get("sha256") != r["input"]["sha256"]:
                vi_bad.append({"index": i, "field": "sha256"})
            if m.get("category") != r["category"]:
                vi_bad.append({"index": i, "field": "category"})
        res["video_inventory_a11"] = {
            "bytes": vi_p.stat().st_size, "sha256": sha256_file(vi_p), "movies": len(VI["movies"]),
            "mismatches": len(vi_bad), "mismatch_rows": vi_bad[:10],
            "reference_scan": VI.get("reference_scan"),
        }
    if args.extracted_root:
        root = Path(args.extracted_root)
        obad = []; ocount = 0; obytes = 0
        for i in range(N):
            e = ev[i]
            p = Path(e["extracted_path"]) if e.get("extracted_path") and Path(e["extracted_path"]).exists() else root / e["pak_path"]
            if not p.exists():
                obad.append({"index": i, "error": "missing", "path": str(p)}); continue
            b = p.read_bytes(); h = hashlib.sha256(b).hexdigest(); ocount += 1; obytes += len(b)
            if h != e["sha256"] or len(b) != e["bytes"]:
                obad.append({"index": i, "sha256": h, "bytes": len(b)})
        res["original_extracted_disk"] = {"files": ocount, "total_bytes": obytes, "mismatches": len(obad), "bad": obad}

    # --- canonical PKG extract payload hashes ------------------------------
    if args.canonical_hashes:
        sources = {}
        all_ok = True
        for hp in args.canonical_hashes:
            parsed = parse_canonical_hash_file(Path(hp))
            src = {"file": str(hp)}
            for sub in ("movies", "assets_video"):
                d = parsed[sub]
                if not d:
                    src[sub] = {"files": 0}
                    continue
                ok = 0; badrows = []; tot = 0
                for i in range(N):
                    name = f"movie_{i:02d}.mp4"; rec = d.get(name)
                    exp = cv[i]["output"]
                    if rec and rec["sha256"] == exp["sha256"] and rec["bytes"] == exp["bytes"]:
                        ok += 1; tot += rec["bytes"]
                    else:
                        badrows.append({"name": name, "found": rec})
                src[sub] = {"files": len(d), "matched_candidate_manifest": ok, "total_bytes": tot,
                            "bad": badrows[:5]}
                if ok != N or len(d) < N:
                    all_ok = False
            m_ok = all(v["sha256"] == EXPECTED_CANDIDATE_MANIFEST_SHA and v["bytes"] == 292017
                       for v in parsed["manifests"].values()) and len(parsed["manifests"]) > 0
            src["manifests"] = parsed["manifests"]; src["manifests_all_370f53cf"] = m_ok
            if not m_ok:
                all_ok = False
            if parsed["pkg"]:
                src["pkg"] = parsed["pkg"]
            sources[str(hp)] = src
        res["canonical_pkg_payload_hashes"] = {"sources": sources, "all_matched": all_ok}

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")

    # short summary to stdout
    verdict = {
        "regen_core_pass": res["regenerated"]["core_pass"],
        "regen_entries_identical_to_candidate": res["regen_vs_candidate"]["all_85_video_entries_identical"],
        "disk_outputs_match_candidate": res["regenerated_outputs_on_disk"]["match_candidate_manifest"],
        "bundle_v2_matched": res.get("bundle_v2", {}).get("matched_candidate_manifest_outputs"),
        "fragment_matched": res.get("fragment_uniform720", {}).get("entries_matching_candidate_output_sha_bytes"),
        "original_inventory_mismatches": res["original_inventory"]["mismatches"],
        "canonical_all_matched": res.get("canonical_pkg_payload_hashes", {}).get("all_matched"),
        "generator_only_run_metadata": res.get("generator_manifest", {}).get("diffs_only_run_metadata"),
        "generator_pinned_bytes_equal_candidate": res.get("generator_manifest", {}).get("pinned_bytes_equal_candidate"),
    }
    print(json.dumps({"out": str(args.out), "verdict": verdict}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
