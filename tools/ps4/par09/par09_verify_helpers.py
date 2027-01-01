#!/usr/bin/env python3
"""par09 helper-claim cross-checks (agent-30 P09-A and agent-28 P09-D).

Reads the helper branches via `git show` and independently reproduces their
key claims locally against our own regenerated payloads / canonical extract:
  * agent-30 canonical generator run on our fresh uniform720 payloads:
    semantic diff vs candidate manifest 370f53cf, pinned run-metadata bytes;
  * bundle-v2 SHA256SUMS (origin/agent-30/help-p95) 85 loose video entries
    vs candidate manifest outputs; tracked video fragment entries;
  * agent-28 evidence summaries (9/9 positive, 22/22 controls), tracked
    manifest staleness on origin/main and p95, build_movie_pack.py --verify-only
    layout failure reproduction;
  * successor eboot pin comparison (cand961 vs helper successor 284a21a2).

Outputs a small JSON evidence record; large artifacts stay in work/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

FFMPEG = r"C:\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe"
FFPROBE = r"C:\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe"


def git_show(repo: Path, ref: str, path: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repo), "show", f"{ref}:{path}"],
                                   stderr=subprocess.DEVNULL)


def git_show_text(repo: Path, ref: str, path: str) -> str:
    return git_show(repo, ref, path).decode("utf-8", "replace")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def semantic_diff(a, b, prefix="") -> list[dict]:
    diffs: list[dict] = []
    if type(a) is not type(b):
        return [{"path": prefix or "/", "a": a, "b": b}]
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            p = f"{prefix}/{k}"
            if k not in a:
                diffs.append({"path": p, "a": "<missing>", "b": b[k]})
            elif k not in b:
                diffs.append({"path": p, "a": a[k], "b": "<missing>"})
            else:
                diffs.extend(semantic_diff(a[k], b[k], p))
    elif isinstance(a, list):
        if len(a) != len(b):
            return [{"path": prefix or "/", "a_len": len(a), "b_len": len(b)}]
        for i, (x, y) in enumerate(zip(a, b)):
            diffs.extend(semantic_diff(x, y, f"{prefix}/{i}"))
    elif a != b:
        diffs.append({"path": prefix or "/", "a": a, "b": b})
    return diffs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--candidate-manifest",
                    default=r"C:\dgps4-a4\work\p93_a4\canon_extract\uroot\movies\prepared_movies_manifest.json")
    ap.add_argument("--gen-script", default=r"C:\dgps4-a4\work\par09\a30_gen_check.py")
    ap.add_argument("--payload-dir",
                    default=r"C:\dgps4-cache\analysis\video_prepared_720_par09\movies")
    ap.add_argument("--out", default=r"reports\evidence\par09\par09_helper_verification.json")
    ap.add_argument("--work-dir", default=r"C:\dgps4-a4\work\par09")
    args = ap.parse_args(argv)
    repo = Path(args.repo)
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    cand_bytes = Path(args.candidate_manifest).read_bytes()
    cand = json.loads(cand_bytes.decode("utf-8"))
    cand_sha = sha256_bytes(cand_bytes)
    cand_payloads = {v["index"]: v["output"] for v in cand["videos"]}

    # --- agent-30: canonical generator claim on our freshly regenerated payloads ---
    gen_script = Path(args.gen_script)
    gen_out = work / "par09_a30_gen_check.json"
    gen_bytes = gen_out.read_bytes()
    gen = json.loads(gen_bytes.decode("utf-8"))
    gen_diffs = semantic_diff(gen, cand)
    gen_diff_paths = [d["path"] for d in gen_diffs]
    pinned = json.loads(gen_bytes.decode("utf-8"))
    for d in gen_diffs:
        if d["path"] == "/summary/wall_seconds":
            pinned["summary"]["wall_seconds"] = cand["summary"]["wall_seconds"]
        elif d["path"] == "/generated_utc":
            pinned["generated_utc"] = cand["generated_utc"]
    pinned_path = work / "par09_a30_gen_check_pinned.json"
    pinned_path.write_text(json.dumps(pinned, indent=2) + "\n", encoding="utf-8")
    pin_bytes = pinned_path.read_bytes()
    gen_claims = {
        "generator_script": str(gen_script),
        "generator_script_sha256": sha256_bytes(gen_script.read_bytes()),
        "run_manifest": str(gen_out),
        "run_bytes": len(gen_bytes),
        "run_sha256": sha256_bytes(gen_bytes),
        "run_summary": {k: gen["summary"].get(k) for k in
                        ("inputs", "outputs", "passed", "failed", "actions", "escalated",
                         "input_bytes", "output_bytes", "pack_digest_sha256", "wall_seconds")},
        "semantic_diff_vs_candidate": gen_diffs,
        "semantic_diff_paths": gen_diff_paths,
        "diff_only_run_metadata": sorted(gen_diff_paths) == ["/generated_utc", "/summary/wall_seconds"],
        "pinned_bytes": len(pin_bytes),
        "pinned_sha256": sha256_bytes(pin_bytes),
        "pinned_equals_candidate_bytes": pin_bytes == cand_bytes,
        "candidate_bytes": len(cand_bytes),
        "candidate_sha256": cand_sha,
        "candidate_pack_digest": cand["summary"]["pack_digest_sha256"],
        "payload_dir_files": len(list(Path(args.payload_dir).glob("*.mp4"))),
    }

    # --- agent-30: bundle v2 SHA256SUMS + tracked fragment vs candidate outputs ---
    bundle_err = None
    try:
        sums = git_show_text(repo, "origin/agent-30/help-p95", "analysis/bundle_v2/SHA256SUMS")
        ent = {}
        for ln in sums.splitlines():
            m = re.match(r"^([0-9a-f]{64})  (.+)$", ln.strip())
            if m:
                ent[m.group(2)] = m.group(1)
        vids = {k: v for k, v in ent.items() if k.startswith("video/")}
        bad = []
        for idx, out in cand_payloads.items():
            key = f"video/movie_{idx:02d}.mp4"
            if vids.get(key) != out["sha256"]:
                bad.append({"entry": key, "bundle": vids.get(key), "manifest": out["sha256"]})
        bundle_check = {"ref": "origin/agent-30/help-p95", "path": "analysis/bundle_v2/SHA256SUMS",
                        "entries_total": len(ent), "loose_video_entries": len(vids),
                        "matched_candidate_outputs": len(cand_payloads) - len(bad),
                        "bad": bad[:10],
                        "manifest_json_sha256": ent.get("manifest.json")}
    except Exception as exc:  # noqa: BLE001
        bundle_check = {"error": f"{type(exc).__name__}: {exc}"}
        bundle_err = str(exc)

    frag = json.loads((repo / "analysis" / "video" / "video_fragment_uniform720.json")
                      .read_text(encoding="utf-8"))
    frag_entries = frag.get("entries") if isinstance(frag, dict) else frag
    frag_bad = []
    frag_ok = 0
    if isinstance(frag_entries, list):
        by_out = {}
        for e in frag_entries:
            if isinstance(e, dict):
                p = e.get("path") or e.get("output_relpath") or e.get("relpath") or e.get("name")
                by_out[p] = e
        for v in cand["videos"]:
            e = by_out.get("video/movie_%02d.mp4" % v["index"]) or by_out.get(v["output_relpath"])
            ok = (isinstance(e, dict) and e.get("sha256") == v["output"]["sha256"]
                  and (e.get("raw_size") if "raw_size" in e else e.get("bytes")) == v["output"]["bytes"])
            if ok:
                frag_ok += 1
            else:
                frag_bad.append({"index": v["index"], "entry": e})
    fragment_check = {
        "path": "analysis/video/video_fragment_uniform720.json",
        "sha256": sha256_bytes((repo / "analysis" / "video" / "video_fragment_uniform720.json").read_bytes()),
        "entries": len(frag_entries) if isinstance(frag_entries, list) else None,
        "entry_keys_sample": sorted(frag_entries[0].keys()) if isinstance(frag_entries, list) and frag_entries else [],
        "matched_candidate_outputs": frag_ok, "bad": frag_bad[:5],
    }

    # --- agent-28: evidence summaries + tracked manifest staleness + layout error ---
    a28_pos = json.loads(git_show(repo, "origin/agent-28/help-par09",
                                  "reports/evidence/par09/agent28/verify_pos_c1d9a22a.json"))
    a28_ctl = json.loads(git_show(repo, "origin/agent-28/help-par09",
                                  "reports/evidence/par09/agent28/controls_p09d.json"))
    a28 = {
        "branch": "origin/agent-28/help-par09",
        "head": subprocess.check_output(["git", "-C", str(repo), "rev-parse",
                                         "origin/agent-28/help-par09"]).decode().strip(),
        "report_sha256": sha256_bytes(git_show(repo, "origin/agent-28/help-par09",
                                               "reports/helpers/par09-agent-28.md")),
        "verify_pos_verdict": a28_pos.get("verdict"),
        "verify_pos_summary": a28_pos.get("summary"),
        "controls_summary": a28_ctl.get("summary"),
        "controls_total": a28_ctl.get("controls_total"),
        "controls_detected_ok": a28_ctl.get("controls_detected_ok"),
        "source_tree_canary_ok": a28_ctl.get("source_tree_canary_ok"),
        "controls_verdict": a28_ctl.get("verdict"),
    }
    a30_head = subprocess.check_output(["git", "-C", str(repo), "rev-parse",
                                        "origin/agent-30/help-par09"]).decode().strip()
    a30_ev = json.loads(git_show(repo, "origin/agent-30/help-par09",
                                 "reports/evidence/par09/agent30/p09a_evidence.json"))
    a30 = {
        "branch": "origin/agent-30/help-par09",
        "head": a30_head,
        "report_sha256": sha256_bytes(git_show(repo, "origin/agent-30/help-par09",
                                               "reports/helpers/par09-agent-30.md")),
        "evidence_sha256": sha256_bytes(git_show(repo, "origin/agent-30/help-par09",
                                                 "reports/evidence/par09/agent30/p09a_evidence.json")),
        "regen_vs_candidate": a30_ev.get("regen_vs_candidate", {}).get("all_85_video_entries_identical"),
        "generator_pinned_sha256": a30_ev.get("generator_manifest", {}).get("pinned_sha256"),
        "canonical_generator_script_sha256": a30_ev.get("generator_manifest", {}).get("generator_script", {}).get("sha256"),
        "evidence_candidate_summary_pack_digest": a30_ev.get("candidate_summary", {}).get("recomputed_pack_digest"),
    }

    refs = {}
    for ref in ("origin/main", "origin/agent-2/p95", "origin/agent-30/help-p95"):
        try:
            blobs = []
            for p in ("analysis/video/prepared_movies_manifest.json",
                      "tools/ps4/build_movie_pack.py"):
                b = git_show(repo, ref, p)
                blobs.append({"path": p, "bytes": len(b), "sha256": sha256_bytes(b)})
            refs[ref] = {"head": subprocess.check_output(
                ["git", "-C", str(repo), "rev-parse", ref]).decode().strip(), "files": blobs}
        except Exception as exc:  # noqa: BLE001
            refs[ref] = {"error": f"{type(exc).__name__}: {exc}"}

    # Reproduce agent-28's build_movie_pack.py --verify-only layout failure.
    layout_log = work / "par09_build_movie_pack_verify_staged.txt"
    uroot = r"C:\dgps4-a4\work\p93_a4\canon_extract\uroot"
    layout_cmd = [sys.executable, str(repo / "tools" / "ps4" / "build_movie_pack.py"),
                  "--verify-only", "--policy", "uniform720",
                  "--manifest", uroot + r"\movies\prepared_movies_manifest.json",
                  "--out-dir", uroot,
                  "--fragment", str(repo / "analysis" / "video" / "video_fragment_uniform720.json"),
                  "--source-manifest", str(repo / "analysis" / "video" / "extracted_manifest.json"),
                  "--source-dir", r"C:\dgps4-cache\analysis\video",
                  "--ffmpeg", FFMPEG, "--ffprobe", FFPROBE]
    proc = subprocess.run(layout_cmd, capture_output=True, text=True, timeout=600)
    layout_text = (proc.stdout + proc.stderr).strip()
    layout_log.write_text(f"CMD: {' '.join(layout_cmd)}\nRC: {proc.returncode}\n{layout_text}\n",
                          encoding="utf-8")
    layout_check = {
        "cmd": layout_cmd, "rc": proc.returncode,
        "output_tail": layout_text.splitlines()[-4:],
        "log": str(layout_log),
        "reproduces_agent28_mismatch_m2": proc.returncode == 1
        and "unexpected files" in layout_text and "prepared_movies_manifest.json" in layout_text,
    }

    # Our own stale-manifest negative control result (par09_row_d.json).
    row_d = json.loads((repo / "reports" / "evidence" / "par09" / "par09_row_d.json")
                       .read_text(encoding="utf-8"))
    neg = row_d.get("negative_control", {})
    neg_check = {
        "evidence": "reports/evidence/par09/par09_row_d.json",
        "stale_manifest_sha256": neg.get("manifest_sha256"),
        "validator_stage_ok": neg.get("validator_stage_ok"),
        "rejected": neg.get("rejected"),
        "failures": neg.get("failures"),
    }

    # Successor eboot pin comparison: cand961 (agent-45 build) vs 284a21a2 (agent-30 p95 helper).
    cand961_info = {}
    try:
        txt = Path(r"C:\dgps4-a4\work\p93_a4\cand961\build-info.txt").read_text(encoding="utf-8", errors="replace")
        for ln in txt.splitlines():
            if "=" in ln:
                k, v = ln.split("=", 1)
                if k in ("elf_sha256", "elf_bytes", "eboot_sha256", "eboot_bytes",
                         "pkg_sha256", "pkg_bytes", "prepared_movies_manifest_sha256"):
                    cand961_info[k] = v.strip()
    except Exception as exc:  # noqa: BLE001
        cand961_info["error"] = str(exc)
    a28_succ_bi = git_show_text(repo, "origin/agent-28/help-par09",
                                "reports/evidence/par09/agent28/successor_build-info.txt")
    succ_pins = {}
    for ln in a28_succ_bi.splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            if k in ("elf_sha256", "elf_bytes", "eboot_sha256", "eboot_bytes",
                     "pkg_sha256", "pkg_bytes", "prepared_movies_manifest_sha256",
                     "bundle_manifest_sha256"):
                succ_pins[k] = v.strip()
    a28_succ = git_show_text(repo, "origin/agent-28/help-par09",
                             "reports/evidence/par09/agent28/successor_SHA256SUMS.txt")
    hdr = re.search(r"full_package=\S+ bytes=(\d+) sha256=([0-9a-f]{64})", a28_succ)
    eboot_cmp = {
        "cand961_build_info": cand961_info,
        "cand961_pkg_pin_metadata_only": "961a4c822037266951eb0a55c4e098f60b12cf0ae59056e44214eb7c55c4cbbb",
        "agent28_successor_284a21a2_header": {"bytes": int(hdr.group(1)), "sha256": hdr.group(2)} if hdr else None,
        "agent28_successor_build_info_pins": succ_pins,
        "same_elf_sha256": cand961_info.get("elf_sha256") == succ_pins.get("elf_sha256"),
        "eboot_hashes_differ": cand961_info.get("eboot_sha256") != succ_pins.get("eboot_sha256"),
        "pkg_hashes_differ": cand961_info.get("pkg_sha256") != succ_pins.get("pkg_sha256"),
        "interpretation": "Two distinct OpenH264-ON successor PKG builds over the same ELF 881542f9: "
                          "cand961 (agent-45 path p93_a19_oh264_pkg, PKG pin 961a4c82, eboot 18424a6a 7,382,464 B) "
                          "and p95 helper successor 284a21a2 (agent-30, eboot d2c4e5d8 7,382,448 B). Neither PKG "
                          "binary is staged locally; PKG hashes are metadata/SHA256SUMS pins only.",
    }

    out = {
        "schema": "dgps4.par09.helper-verification.v1",
        "tool": "tools/ps4/par09/par09_verify_helpers.py",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "agent30_P09A": {"claims": a30, "local_reproduction": gen_claims,
                         "bundle_v2": bundle_check, "fragment": fragment_check},
        "agent28_P09D": {"claims": a28, "refs": refs,
                         "build_movie_pack_layout_reproduction": layout_check,
                         "owner_stale_negative_control": neg_check},
        "successor_eboot_pin_comparison": eboot_cmp,
        "wall_seconds": round(time.time() - t0, 2),
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"helper verification written {out_path} ({out_path.stat().st_size} B)")
    print("agent30 generator diff paths:", gen_diff_paths,
          "pinned==candidate:", gen_claims["pinned_equals_candidate_bytes"],
          "pinned sha:", gen_claims["pinned_sha256"])
    print("bundle v2:", {k: bundle_check.get(k) for k in
                         ("entries_total", "loose_video_entries", "matched_candidate_outputs", "manifest_json_sha256")})
    print("fragment:", {k: fragment_check.get(k) for k in
                        ("sha256", "entries", "matched_candidate_outputs")},
          "keys:", fragment_check.get("entry_keys_sample"))
    print("agent28 pos:", a28["verify_pos_verdict"], a28["verify_pos_summary"],
          "controls:", a28["controls_total"], a28["controls_detected_ok"],
          "canary:", a28["source_tree_canary_ok"])
    print("layout reproduction rc:", layout_check["rc"], layout_check["output_tail"])
    print("refs:", {k: [(f["path"], f["bytes"], f["sha256"][:12]) for f in v.get("files", [])]
                    for k, v in refs.items()})
    print("owner stale neg:", neg_check)
    print("successor same ELF:", eboot_cmp["same_elf_sha256"],
          "eboot differ:", eboot_cmp["eboot_hashes_differ"],
          "cand961:", {k: cand961_info.get(k) for k in ("pkg_sha256", "pkg_bytes", "eboot_sha256", "eboot_bytes")},
          "successor:", succ_pins, eboot_cmp["agent28_successor_284a21a2_header"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
