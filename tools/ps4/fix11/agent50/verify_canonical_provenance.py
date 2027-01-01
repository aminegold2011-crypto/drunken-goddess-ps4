#!/usr/bin/env python3
"""fix11 helper agent-50 H1: independent canonical release-provenance baseline.

Proves, from the repo object database and the canonical v2.1 artifact metadata
(work/official_meta + work/official_boot), what source the canonical PS4
package can and cannot be reproduced from:

  * lineage / ancestry of origin/main, tag ps4-fake-pkg-v2.1 (35e15dee),
    declared source 5ad3c14a, p95 candidates a520f1f1 / c3630011, p93 d8d0a25f;
  * RuntimeEngine / GLSL shader / package_full.py feature presence per ref;
  * byte-identity of the 321 canonical extra staged payloads against tracked
    blobs of every ref;
  * canonical metadata pins (SHA256SUMS, ELF, eboot, oelf, package-report,
    build-info, reproduce.sh) and the embedded build-host path in the eboot;
  * live CLI probe of package_full.py --extra-file-list per ref;
  * optional original-game file pins when C:/dgps4-cache/original exists.

Read-only: writes nothing except the requested --json-out file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HOST_RE = re.compile(rb"[A-Za-z]:/[ -~]{3,160}")
HOST_STR_RE = re.compile(r"[A-Za-z]:[/\\][ -~]{3,200}")
PIN_RE = re.compile(rb"([0-9a-f]{64}) \*(\S+)")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(repo: str, *args: str, binary: bool = False, check: bool = True):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if check and r.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} rc={r.returncode}: "
            f"{r.stderr.decode('utf-8', 'replace')[:400]}"
        )
    return (r.stdout if binary else r.stdout.decode("utf-8", "replace"))


def resolve(repo: str, ref: str):
    r = subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def is_ancestor(repo: str, a: str, b: str) -> bool:
    r = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", a, b], capture_output=True)
    return r.returncode == 0


def tree_entries(repo: str, ref: str):
    out = git(repo, "ls-tree", "-r", "-z", ref, binary=True)
    entries = {}
    for rec in out.split(b"\x00"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        mode, typ, oid = meta.split(b" ")
        if typ == b"blob":
            entries[path.decode("utf-8", "replace")] = oid.decode()
    return entries


def blob_contents(repo: str, oids):
    """Return {oid: bytes} using one git cat-file --batch process."""
    uniq = sorted(set(oids))
    if not uniq:
        return {}
    p = subprocess.run(["git", "-C", repo, "cat-file", "--batch"],
                       input=("\n".join(uniq) + "\n").encode(), capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"git cat-file --batch rc={p.returncode}")
    data = p.stdout
    out = {}
    pos = 0
    for _ in uniq:
        nl = data.index(b"\n", pos)
        header = data[pos:nl].split(b" ")
        if len(header) < 3 or header[1] == b"missing":
            pos = nl + 1
            continue
        oid = header[0].decode()
        size = int(header[2])
        body = data[nl + 1: nl + 1 + size]
        out[oid] = body
        pos = nl + 1 + size + 1
    return out


def scan_host_paths(data: bytes):
    hits = []
    for m in HOST_RE.finditer(data):
        try:
            s = m.group(0).decode("ascii")
        except UnicodeDecodeError:
            continue
        if "\\" in s:
            continue
        hits.append({"offset": m.start(), "text": s})
    return hits


def scan_text_host_tokens(text: str):
    toks = []
    for m in re.finditer(r"[A-Za-z]:[/\\][^\s'\"`,;)]+", text):
        toks.append(m.group(0))
    return toks


def analyze_ref(repo: str, ref: str, canonical_extras, canonical_manifest_sha: str):
    sha = resolve(repo, ref)
    info = {"ref": ref, "sha": sha}
    if not sha:
        info["missing"] = True
        return info
    info["subject"] = git(repo, "log", "-1", "--format=%s", sha).strip()
    info["commit_time"] = git(repo, "log", "-1", "--format=%cI", sha).strip()
    info["tree"] = git(repo, "rev-parse", f"{sha}^{{tree}}").strip()
    entries = tree_entries(repo, sha)
    info["file_count"] = len(entries)
    re_files = sorted(p for p in entries if "runtime_engine" in p.lower() and p.startswith("src/"))
    info["runtime_engine_src_files"] = re_files
    info["runtime_engine_test_files"] = sorted(p for p in entries if "runtime_engine" in p.lower() and p.startswith("tests/"))
    info["runtime_engine_mentions_src"] = 0
    src_ps4 = [p for p in entries if p.startswith("src/ps4_app/")]
    info["src_ps4_app_files"] = len(src_ps4)
    # fetch blobs of src/ps4_app + tests for RuntimeEngine mention count
    cand = [p for p in entries if p.startswith("src/") and p.endswith((".cpp", ".h", ".hpp", ".txt", ".cmake"))]
    contents = blob_contents(repo, [entries[p] for p in cand])
    mentions = 0
    for p in cand:
        b = contents.get(entries[p], b"")
        if b"RuntimeEngine" in b or b"runtime_engine" in b:
            mentions += 1
    info["src_files_referencing_runtime"] = mentions
    glsl = sorted(p for p in entries if p.startswith("src/render/ps4/shaders/") and p.endswith(".glsl"))
    info["glsl_shaders"] = len(glsl)
    info["glsl_files"] = glsl
    p92 = "reports/evidence/p92/shader-manifest.json"
    info["p92_shader_manifest"] = {
        "present": p92 in entries,
        "sha256": sha256_bytes(blob_contents(repo, [entries[p92]])[entries[p92]]) if p92 in entries else None,
    }
    pf_path = "scripts/ps4/package_full.py"
    if pf_path in entries:
        pf_b = blob_contents(repo, [entries[pf_path]])[entries[pf_path]]
        pf_t = pf_b.decode("utf-8", "replace")
        m = re.search(r"ALLOWED_EXTRA_STAGE_PREFIXES\s*=\s*\(([^)]*)\)", pf_t)
        info["package_full"] = {
            "blob_sha": entries[pf_path],
            "sha256": sha256_bytes(pf_b),
            "bytes": len(pf_b),
            "extra_file_list_flag": '"--extra-file-list"' in pf_t or "'--extra-file-list'" in pf_t,
            "packaging_lock_flag": "--packaging-lock" in pf_t,
            "allowed_extra_stage_prefixes": [s.strip().strip('",\'') for s in m.group(1).split(",") if s.strip()] if m else None,
        }
    else:
        info["package_full"] = None
    man_path = "movies/prepared_movies_manifest.json"
    if man_path in entries:
        mb = blob_contents(repo, [entries[man_path]])[entries[man_path]]
        info["tracked_prepared_movies_manifest"] = {
            "path": man_path, "bytes": len(mb), "sha256": sha256_bytes(mb),
            "matches_canonical_uniform720": sha256_bytes(mb) == canonical_manifest_sha,
        }
    # canonical extras matched against tracked blobs of this ref
    present = [e for e in canonical_extras if e["path"] in entries]
    need = [entries[e["path"]] for e in present]
    blobs = blob_contents(repo, need)
    same = diff = 0
    diff_list = []
    for e in present:
        got = sha256_bytes(blobs.get(entries[e["path"]], b""))
        if got == e["sha256"]:
            same += 1
        else:
            diff += 1
            diff_list.append({"path": e["path"], "canonical_sha256": e["sha256"], "ref_sha256": got})
    missing = [e["path"] for e in canonical_extras if e["path"] not in entries]
    info["canonical_extras_match"] = {
        "total": len(canonical_extras), "same": same, "diff": diff, "missing": len(missing),
        "diff_paths": diff_list,
        "missing_prefixes": prefix_counts(missing),
    }
    return info


def prefix_counts(paths):
    out = {}
    for p in paths:
        parts = p.split("/")
        key = "/".join(parts[:2]) if parts[0] in ("analysis", "data", "assets") else parts[0]
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items()))


def cli_probe(repo: str, ref: str, work: Path):
    pf = "scripts/ps4/package_full.py"
    data = git(repo, "show", f"{ref}:{pf}", binary=True, check=False)
    if not data:
        return {"ref": ref, "present": False}
    fd = Path(tempfile.mkdtemp(prefix="pfprobe_", dir=str(work)))
    arch = git(repo, "archive", ref, "scripts/ps4", binary=True)
    import io
    import tarfile
    with tarfile.open(fileobj=io.BytesIO(arch)) as tf:
        tf.extractall(fd)
    script = fd / "scripts" / "ps4" / "package_full.py"
    host = fd / "extra.txt"
    host.write_text("hello\n", encoding="utf-8")
    out = fd / "out"
    cmd = [sys.executable, str(script), "--mode", "fixture", "--out", str(out), "--extra-file-list", str(host)]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("OO_PS4_TOOLCHAIN", None)
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, env=env)
    tail = (r.stderr or r.stdout).strip().splitlines()[-3:]
    return {
        "ref": ref, "present": True, "rc": r.returncode,
        "unrecognized_extra_file_list": "unrecognized arguments: --extra-file-list" in (r.stderr or ""),
        "stderr_tail": [t[:200] for t in tail],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--canonical-meta", required=True)
    ap.add_argument("--official-boot", default="")
    ap.add_argument("--original-cache", default=r"C:\dgps4-cache\original")
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--work-dir", default="")
    ap.add_argument("--extra-ref", action="append", default=[], help="label=ref additional ref to analyze (e.g. owner=origin/agent-5/fix11)")
    args = ap.parse_args()
    repo = str(Path(args.repo).resolve())
    meta = Path(args.canonical_meta)
    boot = Path(args.official_boot) if args.official_boot else None
    work = Path(args.work_dir) if args.work_dir else Path(tempfile.mkdtemp(prefix="fix11a50_"))
    work.mkdir(parents=True, exist_ok=True)

    report = {"schema": "dg.ps4-fix11-agent50.canonical-provenance/1", "repo": repo, "checks": {}}
    fails = []
    checks = report["checks"]

    def chk(name, ok, detail=None):
        checks[name] = {"ok": bool(ok), **({"detail": detail} if detail is not None else {})}
        if not ok:
            fails.append(name)

    # ---- canonical metadata ----
    sums_path = meta / "SHA256SUMS.txt"
    pins = {}
    if sums_path.exists():
        for m in PIN_RE.finditer(sums_path.read_bytes()):
            pins[m.group(2).decode()] = m.group(1).decode()
    meta_files = {}
    for p in sorted(meta.iterdir()):
        if p.is_file() and p.name not in ("SHA256SUMS.txt",):
            meta_files[p.name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    report["canonical_meta_files"] = meta_files
    report["canonical_pins_declared"] = pins
    pin_status = {}
    for name, want in pins.items():
        p = meta / name
        if p.exists():
            got = meta_files.get(name, {}).get("sha256")
            pin_status[name] = {"present": True, "match": got == want, "declared": want, "actual": got}
        else:
            pin_status[name] = {"present": False, "match": None, "declared": want}
    report["canonical_pin_status"] = pin_status
    for name in ("drunken_goddess.elf", "drunken_goddess.eboot.bin", "drunken_goddess.oelf",
                 "package-report.json", "build-info.txt", "reproduce.sh", "pkg.gp4"):
        st = pin_status.get(name)
        chk(f"canonical_pin:{name}", bool(st and st["present"] and st["match"]),
            {"declared": pins.get(name), "actual": st.get("actual") if st else None})
    chk("canonical_pkg_absent_note", True, {"declared_pkg_present_on_disk": (meta / "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg").exists()})

    pr = json.loads((meta / "package-report.json").read_text(encoding="utf-8"))
    staging = pr["staging"]
    extras = staging["extras"]
    canonical_extras = [{"path": e["path"], "sha256": e["sha256"], "bytes": e["bytes"], "kind": e.get("kind")} for e in extras]
    report["canonical_staging"] = {
        "extras": len(extras),
        "extra_asset_total_bytes": pr.get("extra_asset_total_bytes"),
        "staged_file_count": staging.get("file_count"),
        "staged_methods": staging.get("methods"),
        "kinds": prefix_counts([e.get("kind", "?") for e in extras]) and None,
        "kind_counts": {k: sum(1 for e in extras if e.get("kind") == k) for k in sorted({e.get("kind") for e in extras})},
        "prefix_counts": prefix_counts([e["path"] for e in extras]),
        "extra_asset_file_count": pr.get("extra_asset_file_count"),
        "status": pr.get("status"),
        "mode": pr.get("mode"),
        "content_id": pr["metadata"]["content_id"],
    }
    def extra_sha(path):
        for e in extras:
            if e["path"] == path:
                return e["sha256"], e["bytes"]
        return None, None
    manifest_sha, manifest_bytes = extra_sha("assets/prepared_movies_manifest.json")
    report["canonical_staging"]["prepared_movies_manifest"] = {
        "path": "assets/prepared_movies_manifest.json", "sha256": manifest_sha, "bytes": manifest_bytes,
        "analysis_copy": extra_sha("analysis/video/prepared_movies_manifest.json"),
    }
    if boot and boot.exists():
        boot_hashes = {}
        for p in sorted(boot.iterdir()):
            if p.is_file():
                boot_hashes[p.name] = {"sha256": sha256_file(p), "bytes": p.stat().st_size}
        report["official_boot_hashes"] = boot_hashes
        chk("boot_pin:blueprint_probe", any(v["sha256"].startswith("f65d1295") for v in boot_hashes.values()))
        chk("boot_pin:title_json", any(v["sha256"].startswith("f393fbe3") for v in boot_hashes.values()))
        chk("boot_pin:video_inventory", any(v["sha256"].startswith("a706f8b9") for v in boot_hashes.values()))

    # ---- build-info / reproduce.sh / host path surface ----
    bi = (meta / "build-info.txt").read_text(encoding="utf-8", errors="replace")
    bi_kv = {}
    for line in bi.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            bi_kv[k] = v
    report["build_info"] = bi_kv
    rep = (meta / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
    rep_lines = rep.splitlines()
    rep_exec = [l for l in rep_lines if l.strip() and not l.lstrip().startswith("#")]
    rep_host = scan_text_host_tokens(rep)
    m_commit = re.search(r"repo_commit_at_build=['\"]?([0-9a-f]{7,40})", rep)
    report["reproduce_sh"] = {
        "lines": len(rep_lines),
        "executed_lines": len(rep_exec),
        "repo_commit_at_build": m_commit.group(1) if m_commit else bi_kv.get("repo_commit_at_build"),
        "host_path_tokens_total": len(rep_host),
        "host_path_token_examples": rep_host[:3],
        "ps4_extra_files_lines": sum(1 for l in rep_lines if "PS4_EXTRA_FILES=" in l and not l.lstrip().startswith("#")),
        "extra_file_at_build_comments": sum(1 for l in rep_lines if "extra_file_at_build" in l),
        "executed_lines_with_host_path": sum(1 for l in rep_exec if re.search(r"[A-Za-z]:[/\\]", l)),
    }
    host_text_files = {}
    for name in ("build-info.txt", "reproduce.sh", "package-report.json", "pkg-listentries.txt"):
        p = meta / name
        if p.exists():
            toks = scan_text_host_tokens(p.read_text(encoding="utf-8", errors="replace"))
            host_text_files[name] = {"tokens": len(toks), "examples": toks[:3]}
    report["canonical_meta_host_paths"] = host_text_files

    # eboot / oelf / elf host-path scan + embedded canonical path
    bin_scan = {}
    for name in ("drunken_goddess.elf", "drunken_goddess.eboot.bin", "drunken_goddess.oelf"):
        p = meta / name
        if p.exists():
            data = p.read_bytes()
            hits = scan_host_paths(data)
            bin_scan[name] = {"bytes": len(data), "host_path_hits": len(hits), "hits": hits[:5]}
    report["canonical_binary_host_paths"] = bin_scan
    eb = bin_scan.get("drunken_goddess.eboot.bin", {})
    chk("canonical_eboot_contains_host_path", eb.get("host_path_hits", 0) >= 1, eb.get("hits"))
    chk("canonical_elf_contains_no_host_path", bin_scan.get("drunken_goddess.elf", {}).get("host_path_hits") == 0,
        bin_scan.get("drunken_goddess.elf", {}).get("hits"))

    # ---- git refs ----
    refs = [
        ("origin_main", "origin/main"),
        ("tag_v2_1", "ps4-fake-pkg-v2.1"),
        ("tag_commit_35e15dee", "35e15dee"),
        ("declared_source_5ad", "5ad3c14a"),
        ("p95_owner_2c", "2c594d42"),
        ("p95_tip_a520", "a520f1f1"),
        ("a30_successor_c363", "c3630011"),
        ("p93_tip_d8", "origin/agent-51/p93"),
    ]
    for spec in args.extra_ref:
        label, ref = spec.split("=", 1)
        refs.append((label, ref))
    ref_info = {}
    for label, ref in refs:
        ref_info[label] = analyze_ref(repo, ref, canonical_extras, manifest_sha or "")
    report["refs"] = ref_info

    names = list(ref_info)
    resolved = {k: v.get("sha") for k, v in ref_info.items()}
    matrix = {}
    for a in names:
        row = {}
        for b in names:
            if resolved.get(a) and resolved.get(b):
                row[b] = is_ancestor(repo, resolved[a], resolved[b])
        matrix[a] = row
    report["ancestry_matrix"] = matrix
    report["merge_bases_with_main"] = {
        k: (git(repo, "merge-base", resolved["origin_main"], v["sha"]).strip()[:8] if v.get("sha") else None)
        for k, v in ref_info.items()
    }
    report["ahead_behind_vs_main"] = {}
    for k, v in ref_info.items():
        if v.get("sha"):
            out = git(repo, "rev-list", "--left-right", "--count", f"origin/main...{v['sha']}").split()
            report["ahead_behind_vs_main"][k] = {"behind_main": int(out[0]), "ahead_main": int(out[1])}

    main_info = ref_info["origin_main"]
    tag_info = ref_info["tag_v2_1"]
    src5 = ref_info["declared_source_5ad"]
    chk("main_lacks_RuntimeEngine", len(main_info.get("runtime_engine_src_files", [])) == 0, main_info.get("runtime_engine_src_files"))
    chk("tag_lacks_RuntimeEngine", len(tag_info.get("runtime_engine_src_files", [])) == 0, tag_info.get("runtime_engine_src_files"))
    chk("declared_source_has_RuntimeEngine", len(src5.get("runtime_engine_src_files", [])) >= 2, src5.get("runtime_engine_src_files"))
    chk("declared_source_not_ancestor_of_main", not matrix["declared_source_5ad"].get("origin_main"))
    chk("declared_source_not_ancestor_of_tag", not matrix["declared_source_5ad"].get("tag_v2_1"))
    chk("tag_not_ancestor_of_declared_source", not matrix["tag_v2_1"].get("declared_source_5ad"))
    chk("main_not_ancestor_of_any_candidate", all(not matrix["origin_main"].get(k) for k in names if k != "origin_main"))
    chk("main_and_tag_lack_p92_shaders", not main_info.get("p92_shader_manifest", {}).get("present") and main_info.get("glsl_shaders") == 9,
        {"main_glsl": main_info.get("glsl_shaders"), "tag_glsl": tag_info.get("glsl_shaders")})
    chk("main_lacks_extra_file_list", main_info.get("package_full", {}).get("extra_file_list_flag") is False)
    chk("declared_source_lacks_extra_file_list_and_analysis_prefix",
        src5.get("package_full", {}).get("extra_file_list_flag") is False
        and src5.get("package_full", {}).get("allowed_extra_stage_prefixes") == ["assets/", "movies/"])
    chk("c363_has_extra_file_list_and_analysis_data_prefix",
        ref_info["a30_successor_c363"]["package_full"]["extra_file_list_flag"] is True
        and ref_info["a30_successor_c363"]["package_full"]["allowed_extra_stage_prefixes"] == ["assets/", "movies/", "analysis/", "data/"])
    for k in ("origin_main", "tag_v2_1", "declared_source_5ad", "p95_tip_a520", "a30_successor_c363"):
        v = ref_info[k]
        report.setdefault("canonical_extras_match_summary", {})[k] = v.get("canonical_extras_match", {}).get("same")

    # ---- CLI probe ----
    report["package_full_cli_probe"] = {}
    for label, ref in refs:
        if ref_info[label].get("sha"):
            report["package_full_cli_probe"][label] = cli_probe(repo, ref_info[label]["sha"], work)
    chk("cli_probe_5ad_rejects_extra_file_list", report["package_full_cli_probe"]["declared_source_5ad"].get("rc") == 2
        and report["package_full_cli_probe"]["declared_source_5ad"].get("unrecognized_extra_file_list") is True)
    chk("cli_probe_c363_accepts_extra_file_list", report["package_full_cli_probe"]["a30_successor_c363"].get("unrecognized_extra_file_list") is False
        and report["package_full_cli_probe"]["a30_successor_c363"].get("rc") != 2)

    # ---- original game pins (optional) ----
    orig_dir = Path(args.original_cache)
    orig = {"cache_dir": str(orig_dir), "present": orig_dir.exists()}
    if orig_dir.exists():
        cands = {
            "exe": list(orig_dir.glob("**/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")),
            "pak": list(orig_dir.glob("**/PUKEY_GODDESS_SHOT_TRICK-Windows.pak")) or list(orig_dir.glob("**/*Windows.pak")),
        }
        for k, v in cands.items():
            if v:
                orig[k] = {"path": str(v[0]), "bytes": v[0].stat().st_size, "sha256": sha256_file(v[0])}
        orig["exe_pin_match"] = orig.get("exe", {}).get("sha256") == "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
        orig["pak_pin_match"] = orig.get("pak", {}).get("sha256") == "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"
        chk("original_exe_pin", bool(orig.get("exe_pin_match")))
        chk("original_pak_pin", bool(orig.get("pak_pin_match")))
    else:
        orig["note"] = "original cache absent; pins skipped"
        chk("original_cache_present", False, str(orig_dir))
    report["original_game"] = orig

    report["failed_checks"] = fails
    report["verdict"] = "PASS" if not fails else "MISMATCH"
    out = Path(args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, sort_keys=False), encoding="utf-8")
    print("verdict", report["verdict"], "failed", len(fails), fails[:12])
    for k, v in ref_info.items():
        m = v.get("canonical_extras_match", {})
        pf = v.get("package_full") or {}
        print(f"REF {k:22s} {str(v.get('sha'))[:8]} files={v.get('file_count')} re={len(v.get('runtime_engine_src_files', []))} "
              f"glsl={v.get('glsl_shaders')} efl={pf.get('extra_file_list_flag')} prefixes={pf.get('allowed_extra_stage_prefixes')} "
              f"extras_same={m.get('same')} diff={m.get('diff')} missing={m.get('missing')}")
    print("probe", {k: (v.get("rc"), v.get("unrecognized_extra_file_list")) for k, v in report["package_full_cli_probe"].items()})
    print("reproduce", {k: report["reproduce_sh"][k] for k in ("repo_commit_at_build", "host_path_tokens_total", "executed_lines_with_host_path", "extra_file_at_build_comments")})
    print("binary_host_paths", {k: v["host_path_hits"] for k, v in bin_scan.items()})
    print("wrote", out)


if __name__ == "__main__":
    main()
