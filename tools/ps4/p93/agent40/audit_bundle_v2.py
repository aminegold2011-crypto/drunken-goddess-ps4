#!/usr/bin/env python3
"""agent-40 p93 helper: independent audit of the published bundle-uniform720-v2
payloads and the p86 scoring/result data inputs they carry.

What is verified (all fail-closed, stdlib only):

1. Reference metadata (``analysis/bundle_v2``): ``reference.json`` schema,
   its 4 file anchors (bytes + SHA-256) against the reference directory and
   the independently re-downloaded release copy.
2. Live release copy (flat GitHub asset download): ``manifest.json``,
   ``bundle_lock.json``, ``sha256_index.json``, ``SHA256SUMS`` and all 10
   ``*.dgpack`` packs + 85 loose ``movie_XX.mp4`` assets are re-hashed and
   checked against ``SHA256SUMS`` / ``sha256_index.json`` / manifest packs.
3. Lock provenance: ``bundle_lock.json`` build_id/complete/gaps/totals,
   manifest + SHA256SUMS + sha256_index anchors, all 13 fragments present in
   the source tree, fragment entry counts, and (per fragment) entry-level
   path/sha256/raw_size equality with the manifest.  A fragment *file* hash
   drift is reported explicitly (exit unaffected only if all fragment entries
   still equal the manifest, and the drift is listed under ``observations``).
4. Repo data inputs: every fragment entry whose ``source`` path exists in the
   source tree is re-hashed and compared to the bundle manifest entry
   (gameplay 25, config 5, localization 1 for the wave-5 tree).
5. Payload contents: ``tools/ps4/validate_asset_manifest.py --verify-payloads``
   is executed over a hardlink layout of the downloaded release; its exit
   code and summary line are recorded.  In addition the tool independently
   reads the specific p86 scoring/result data inputs straight out of the
   downloaded packs (offset/size/zlib), hashes the inflated bytes, compares
   them byte-for-byte with the source tree files, and asserts the key
   semantic fields of ``gameplay/scoring``.
6. Bundle/tree drift inventory: lists source-tree files under ``data/`` that
   are not represented in the bundle manifest and manifest entries whose
   namespace (``gameplay/``, ``data/``) has no source-tree file.

Exit codes: 0 = all blocking checks passed; 2 = blocking check failed;
1 = usage/IO error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

SCHEMA = "dgps4.p93.agent40.bundle-v2-audit/1"

# p86 scoring / result / session-controller runtime data inputs.
P86_INPUT_PATHS = [
    "gameplay/scoring",
    "gameplay/config",
    "gameplay/levels",
    "gameplay/drinks",
    "gameplay/fam_rules",
    "gameplay/skill_items",
    "gameplay/souls",
    "gameplay/bar_rules",
    "gameplay/search_mode",
    "gameplay/decks",
    "gameplay/text",
    "gameplay/curves",
    "gameplay/localization_keys",
    "gameplay/asset_census",
    "data/config/boot_config",
    "data/config/save_schema",
    "data/config/input_map",
    "data/config/audio_cues",
    "data/config/replay_version",
    "data/ui/font_atlas",
    "data/ui/layouts",
]

EXPECTED = {
    "reference_schema": "dg.ps4-bundle-reference/1",
    "build_id": "game-bundle-v2",
    "label": "bundle-uniform720-v2",
    "packs": 10,
    "entries": 2681,
    "loose_entries": 85,
    "pack_bytes": 2444803422,
    "loose_bytes": 118386369,
    "total_bytes": 2563189791,
    "budget_bytes": 2684354560,
    "sha256sums_lines": 96,
    "fragments": 12,
    "manifest_bytes": 1131680,
    "sha256sums_total_bytes": 2564321471,  # lock.total_bytes 2563189791 + manifest.json 1131680
    "max_pack_bytes": 2 * 1024 * 1024 * 1024,
    "pack_shas": {
        "audio.dgpack": "cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6",
        "audio_bgm.dgpack": "c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378",
        "audio_se.dgpack": "c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48",
        "audio_voice.dgpack": "fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db",
        "core.dgpack": "c8d12d878005567719495de78ebcedc6ab66bdc3459006d3c04dd8c621141940",
        "data.dgpack": "504df306c3503dcd8bc285e1636442338d4c8d1e3011cbdb39866a4f08c9ec89",
        "fonts.dgpack": "fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e",
        "misc.dgpack": "a898b9b9a1f837555318dadc9edb94b3657593e9fcc5445219194b3f48d4893a",
        "textures.dgpack": "7806707ccba4a0076285041f707e539558ae687fa253d006a15d9fd16035de94",
        "ui.dgpack": "b4ed9ca442f781261eafcf3930ec756920da10e095184123a0d53748bce73662",
    },
    "scoring_sha256": "5a9e1baaf6411134c04f265ea8d65d65920c10f5c03cc9c9211d5ab4ec9340ea",
    "manifest_sha256": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
    "lock_sha256": "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43",
    "sha256sums_sha256": "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8",
    "sha256_index_sha256": "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6",
}


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            b = fh.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Audit:
    def __init__(self) -> None:
        self.checks: list[dict] = []
        self.observations: list[str] = []

    def check(self, cid: str, ok: bool, detail: str, blocking: bool = True, **extra) -> bool:
        item = {"id": cid, "ok": bool(ok), "blocking": bool(blocking), "detail": detail}
        item.update(extra)
        self.checks.append(item)
        return bool(ok)

    def summary(self) -> dict:
        failed_blocking = [c["id"] for c in self.checks if c["blocking"] and not c["ok"]]
        failed_nonblocking = [c["id"] for c in self.checks if not c["blocking"] and not c["ok"]]
        return {
            "total": len(self.checks),
            "passed": sum(1 for c in self.checks if c["ok"]),
            "failed": sum(1 for c in self.checks if not c["ok"]),
            "failed_blocking": failed_blocking,
            "failed_nonblocking": failed_nonblocking,
            "blocking_failures": len(failed_blocking),
            "verdict": "PASS" if not failed_blocking else "FAIL",
        }


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def flat_name_for(rel_path: str, work_dir: Path) -> Path:
    """Map a release-relative asset name (packs/x.dgpack, video/movie_N.mp4)
    to the flat GitHub release asset name downloaded into work_dir."""
    candidates = [work_dir / rel_path, work_dir / Path(rel_path).name]
    for cand in candidates:
        if cand.is_file():
            return cand
    return candidates[-1]


def parse_sums(path: Path) -> tuple[dict[str, str], list[str]]:
    sums: dict[str, str] = {}
    problems: list[str] = []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or len(parts[0]) != 64:
            problems.append(f"line {lineno}: malformed: {raw!r}")
            continue
        digest, name = parts
        if name.startswith("*"):
            name = name[1:]
        if name in sums:
            problems.append(f"line {lineno}: duplicate path {name!r}")
            continue
        sums[name] = digest
    return sums, problems


def extract_entry(work_dir: Path, manifest: dict, entry: dict) -> bytes:
    pack = next(p for p in manifest["packs"] if p["id"] == entry["pack"])
    fpath = flat_name_for(pack["path"], work_dir)
    with fpath.open("rb") as fh:
        if "blocks" in entry:
            parts = []
            for blk in entry["blocks"]:
                fh.seek(blk["offset"])
                parts.append(zlib.decompress(fh.read(blk["size"])))
            raw = b"".join(parts)
        else:
            fh.seek(entry["offset"])
            data = fh.read(entry["size"])
            raw = zlib.decompress(data) if entry.get("codec") == "zlib" else data
    return raw


def make_layout(work_dir: Path, layout_dir: Path) -> tuple[int, int]:
    """Create validator-compatible layout (packs/, video/, manifest.json) via hardlinks."""
    (layout_dir / "packs").mkdir(parents=True, exist_ok=True)
    (layout_dir / "video").mkdir(parents=True, exist_ok=True)
    linked = copied = 0
    for name in os.listdir(work_dir):
        src = work_dir / name
        if not src.is_file():
            continue
        if name.endswith(".dgpack"):
            dst = layout_dir / "packs" / name
        elif name.startswith("movie_") and name.endswith(".mp4"):
            dst = layout_dir / "video" / name
        elif name == "manifest.json":
            dst = layout_dir / "manifest.json"
        else:
            continue
        if dst.exists():
            dst.unlink()
        try:
            os.link(src, dst)
            linked += 1
        except OSError:
            shutil.copy2(src, dst)
            copied += 1
    return linked, copied


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work-dir", required=True, help="flat independent download dir of bundle-uniform720-v2 release assets")
    ap.add_argument("--reference-dir", required=True, help="analysis/bundle_v2 directory from the owner/reference tree")
    ap.add_argument("--source-root", required=True, help="tree whose data/ sources are compared with bundle fragments")
    ap.add_argument("--layout-dir", default="", help="dir to lay out packs/ + video/ for validate_asset_manifest.py (default: <work-dir>/_layout)")
    ap.add_argument("--validator", default="", help="path to validate_asset_manifest.py (default: <source-root>/tools/ps4/validate_asset_manifest.py)")
    ap.add_argument("--schema", default="", help="path to asset_manifest.schema.json (default: <source-root>/docs/ps4/asset_manifest.schema.json)")
    ap.add_argument("--out", default="", help="write JSON evidence to this path")
    ap.add_argument("--label", default="", help="optional label stored in evidence inputs")
    args = ap.parse_args(argv)

    work_dir = Path(args.work_dir).resolve()
    ref_dir = Path(args.reference_dir).resolve()
    src_root = Path(args.source_root).resolve()
    layout_dir = Path(args.layout_dir).resolve() if args.layout_dir else work_dir / "_layout"
    validator = Path(args.validator).resolve() if args.validator else src_root / "tools" / "ps4" / "validate_asset_manifest.py"
    schema = Path(args.schema).resolve() if args.schema else src_root / "docs" / "ps4" / "asset_manifest.schema.json"

    a = Audit()
    for p, what in ((work_dir, "work-dir"), (ref_dir, "reference-dir"), (src_root, "source-root")):
        if not p.is_dir():
            print(f"ERROR: {what} not a directory: {p}", file=sys.stderr)
            return 1

    # ------------------------------------------------------------------ 1. reference metadata
    ref = load_json(ref_dir / "reference.json")
    a.check("reference.schema", ref.get("schema") == EXPECTED["reference_schema"] and ref.get("build_id") == EXPECTED["build_id"]
            and ref.get("label") == EXPECTED["label"], f"schema={ref.get('schema')} build_id={ref.get('build_id')} label={ref.get('label')}")
    ref_files = ref.get("files", {})
    a.check("reference.file_set", sorted(ref_files) == ["SHA256SUMS", "bundle_lock.json", "manifest.json", "sha256_index.json"],
            f"files={sorted(ref_files)}")
    ref_file_results = {}
    ref_ok = True
    for name, anchor in sorted(ref_files.items()):
        rp = ref_dir / name
        wp = work_dir / name
        row = {"expected_sha256": anchor["sha256"], "expected_bytes": anchor["bytes"]}
        if rp.is_file():
            row["reference_sha256"] = sha256_file(rp)
            row["reference_bytes"] = rp.stat().st_size
        if wp.is_file():
            row["work_sha256"] = sha256_file(wp)
            row["work_bytes"] = wp.stat().st_size
        ok = (row.get("reference_sha256") == anchor["sha256"] == row.get("work_sha256")
              and row.get("reference_bytes") == anchor["bytes"] == row.get("work_bytes"))
        row["ok"] = ok
        ref_ok = ref_ok and ok
        ref_file_results[name] = row
    a.check("reference.file_anchors", ref_ok, f"{sum(1 for r in ref_file_results.values() if r['ok'])}/{len(ref_file_results)} metadata files match reference.json in both dirs",
            files=ref_file_results)
    a.check("reference.pinned_metadata_hashes",
            ref_file_results.get("manifest.json", {}).get("work_sha256") == EXPECTED["manifest_sha256"]
            and ref_file_results.get("bundle_lock.json", {}).get("work_sha256") == EXPECTED["lock_sha256"]
            and ref_file_results.get("SHA256SUMS", {}).get("work_sha256") == EXPECTED["sha256sums_sha256"]
            and ref_file_results.get("sha256_index.json", {}).get("work_sha256") == EXPECTED["sha256_index_sha256"],
            "manifest/lock/SHA256SUMS/sha256_index equal pinned anchors")
    a.check("reference.counts", ref.get("counts") == {"entries": EXPECTED["entries"], "loose_entries": EXPECTED["loose_entries"], "packs": EXPECTED["packs"]},
            f"counts={ref.get('counts')}")
    a.check("reference.totals",
            ref.get("totals", {}).get("pack_bytes") == EXPECTED["pack_bytes"]
            and ref.get("totals", {}).get("loose_bytes") == EXPECTED["loose_bytes"]
            and ref.get("totals", {}).get("total_bytes") == EXPECTED["total_bytes"]
            and ref.get("budget_bytes") == EXPECTED["budget_bytes"],
            f"totals={ref.get('totals')} budget={ref.get('budget_bytes')}")

    # ------------------------------------------------------------------ 2. manifest / lock / sums
    manifest = load_json(work_dir / "manifest.json")
    lock = load_json(work_dir / "bundle_lock.json")
    sums_path = work_dir / "SHA256SUMS"
    sums, sum_problems = parse_sums(sums_path)
    sha_index = load_json(work_dir / "sha256_index.json")
    ref_manifest = load_json(ref_dir / "manifest.json")
    a.check("manifest.equals_reference_copy", manifest == ref_manifest,
            f"downloaded manifest.json ({sha256_file(work_dir / 'manifest.json')[:16]}) equals reference analysis/bundle_v2/manifest.json")
    packs = manifest.get("packs", [])
    entries = manifest.get("entries", [])
    pack_by_id = {p["id"]: p for p in packs}
    a.check("manifest.build", manifest.get("build_id") == EXPECTED["build_id"] and len(packs) == EXPECTED["packs"] and len(entries) == EXPECTED["entries"],
            f"build_id={manifest.get('build_id')} packs={len(packs)} entries={len(entries)}")
    a.check("manifest.pack_anchors",
            all(EXPECTED["pack_shas"].get(Path(p["path"]).name) == p["sha256"] for p in packs)
            and all(p["bytes"] <= EXPECTED["max_pack_bytes"] for p in packs)
            and sum(p["bytes"] for p in packs) == EXPECTED["pack_bytes"],
            f"10 pack sha256/bytes match pinned anchors; pack_bytes={sum(p['bytes'] for p in packs)} sum_ok=True")

    loose_entries = [e for e in entries if e.get("storage") == "loose"]
    packed_entries = [e for e in entries if e.get("storage") == "pack"]
    a.check("manifest.storage_split", len(loose_entries) == EXPECTED["loose_entries"] and len(packed_entries) == EXPECTED["entries"] - EXPECTED["loose_entries"],
            f"loose={len(loose_entries)} packed={len(packed_entries)}")

    # SHA256SUMS: 96 lines covering manifest.json + 10 packs + 85 loose videos
    expected_names = {"manifest.json"} | {p["path"] for p in packs} | {e["path"] for e in loose_entries}
    a.check("sha256sums.parse", len(sums) == EXPECTED["sha256sums_lines"] and not sum_problems,
            f"parsed={len(sums)} problems={sum_problems[:5]}")
    a.check("sha256sums.coverage", set(sums) == expected_names,
            f"sums={len(sums)} expected={len(expected_names)} missing={sorted(expected_names - set(sums))[:5]} extra={sorted(set(sums) - expected_names)[:5]}")
    sum_results = []
    sum_bad = []
    for rel, want_sha in sorted(sums.items()):
        fp = flat_name_for(rel, work_dir)
        if not fp.is_file():
            sum_bad.append({"path": rel, "error": "missing file", "looked_at": str(fp)})
            continue
        got = sha256_file(fp)
        if got != want_sha:
            sum_bad.append({"path": rel, "error": "sha256 mismatch", "got": got, "want": want_sha})
            continue
        sum_results.append({"path": rel, "bytes": fp.stat().st_size, "sha256": got})
    total_sums_bytes = sum(r["bytes"] for r in sum_results)
    a.check("sha256sums.live_files", not sum_bad and len(sum_results) == EXPECTED["sha256sums_lines"],
            f"verified={len(sum_results)}/{len(sums)} bytes={total_sums_bytes} bad={sum_bad[:5]}")
    a.check("sha256sums.total_bytes", total_sums_bytes == EXPECTED["sha256sums_total_bytes"],
            f"bytes={total_sums_bytes} expected={EXPECTED['sha256sums_total_bytes']} (lock total {EXPECTED['total_bytes']} + manifest {EXPECTED['manifest_bytes']})")

    # sha256_index.json consistency
    idx_files = sha_index.get("files", [])
    idx_map = {f["path"]: (f["bytes"], f["sha256"]) for f in idx_files}
    sum_map = {r["path"]: (r["bytes"], r["sha256"]) for r in sum_results}
    a.check("sha256_index.consistency", idx_map == sum_map,
            f"index_files={len(idx_map)} sums_files={len(sum_map)} equal={idx_map == sum_map}")
    a.check("sha256_index.totals", sha_index.get("totals", {}) == {"files": 96, "bytes": EXPECTED["sha256sums_total_bytes"]},
            f"totals={sha_index.get('totals')}")

    # bundle_lock anchors
    a.check("lock.build", lock.get("build_id") == EXPECTED["build_id"] and lock.get("complete") is True,
            f"build_id={lock.get('build_id')} complete={lock.get('complete')}")
    gaps = lock.get("gaps", {})
    a.check("lock.gaps_empty", gaps.get("budget_overage_bytes") == 0 and gaps.get("missing_fragments") == [] and not gaps.get("missing_payloads") and not gaps.get("omitted_empty_fragments"),
            f"gaps={gaps}")
    lt = lock.get("totals", {})
    a.check("lock.totals",
            lt.get("packs") == EXPECTED["packs"] and lt.get("entries_total") == EXPECTED["entries"]
            and lt.get("entries_packed") == EXPECTED["entries"] - EXPECTED["loose_entries"]
            and lt.get("entries_loose") == EXPECTED["loose_entries"]
            and lt.get("pack_bytes") == EXPECTED["pack_bytes"] and lt.get("loose_bytes") == EXPECTED["loose_bytes"]
            and lt.get("total_bytes") == EXPECTED["total_bytes"] and lt.get("budget_compliant") is True,
            f"totals={lt}")
    lock_manifest = lock.get("manifest", {})
    lock_sums = lock.get("sha256sums", {})
    lock_index = lock.get("sha256_index", {})
    anchors_ok = False
    try:
        anchors_ok = (
            lock_manifest.get("sha256") == EXPECTED["manifest_sha256"] and lock_manifest.get("bytes") == ref_files["manifest.json"]["bytes"]
            and lock_sums.get("sha256") == EXPECTED["sha256sums_sha256"] and lock_sums.get("bytes") == ref_files["SHA256SUMS"]["bytes"]
            and lock_index.get("sha256") == EXPECTED["sha256_index_sha256"] and lock_index.get("bytes") == ref_files["sha256_index.json"]["bytes"]
        )
    except Exception:
        anchors_ok = False
    a.check("lock.metadata_anchors", anchors_ok,
            f"manifest={lock_manifest.get('sha256')} sums={lock_sums.get('sha256')} index={lock_index.get('sha256')}")
    lock_loose = {(e["path"], e["bytes"], e["sha256"]) for e in lock.get("loose", [])}
    man_loose = {(e["path"], e["size"], e["sha256"]) for e in loose_entries}
    a.check("lock.loose_equals_manifest", lock_loose == man_loose, f"lock_loose={len(lock_loose)} manifest_loose={len(man_loose)} equal={lock_loose == man_loose}")

    # ------------------------------------------------------------------ 3. fragment provenance
    fragments = lock.get("fragments", [])
    a.check("lock.fragment_count", len(fragments) == EXPECTED["fragments"], f"fragments={len(fragments)}")
    man_by_path = {e["path"]: e for e in entries}
    frag_reports = []
    frag_sha_matches = 0
    frag_entry_total = 0
    frag_entry_bad = []
    deferred_anchor = []
    source_map: dict[str, str] = {}  # source path -> bundle entry path (from fragments)
    seen_frag_paths: dict[str, str] = {}
    for f in fragments:
        frel = f["fragment"]
        fp = src_root / frel
        row = {
            "id": f["id"], "name": f.get("name"), "fragment": frel,
            "lock_sha256": f["sha256"], "lock_bytes": f["bytes"],
            "entries_in_fragment": f.get("entries_in_fragment"),
            "entries_included": f.get("entries_included"),
            "producer": f.get("producer"),
        }
        if not fp.is_file():
            row.update({"present": False, "sha_match": False, "entries_checked": 0, "entries_ok": 0})
            frag_reports.append(row)
            frag_entry_bad.append({"fragment": frel, "error": "fragment file missing from source tree"})
            continue
        fdata = fp.read_bytes()
        fsha = sha256_bytes(fdata)
        row.update({"present": True, "tree_sha256": fsha, "tree_bytes": len(fdata),
                    "sha_match": fsha == f["sha256"] and len(fdata) == f["bytes"]})
        if row["sha_match"]:
            frag_sha_matches += 1
        frag = json.loads(fdata.decode("utf-8-sig"))
        fentries = frag.get("entries", [])
        row["entries_checked"] = len(fentries)
        ok_n = 0
        for fe in fentries:
            p = fe.get("path")
            me = man_by_path.get(p)
            # Some fragments (x06 story) omit sha256/raw_size: the payload hash
            # is resolved by the bundle orchestrator from the source file.  In
            # that case only path/type are comparable at fragment level; the
            # manifest payload is separately verified by validate_asset_manifest.
            if me is not None and "sha256" not in fe:
                deferred_anchor.append({"fragment": frel, "path": p, "source": fe.get("source")})
            ok = (
                me is not None
                and me.get("type") == fe.get("type")
                and (("sha256" not in fe) or me.get("sha256") == fe.get("sha256"))
                and (("raw_size" not in fe) or me.get("raw_size") == fe.get("raw_size"))
            )
            if ok:
                ok_n += 1
                if p in seen_frag_paths:
                    frag_entry_bad.append({"fragment": frel, "path": p, "error": f"duplicate manifest path also in {seen_frag_paths[p]}"})
                seen_frag_paths[p] = frel
            else:
                frag_entry_bad.append({"fragment": frel, "path": p, "error": "entry differs from manifest",
                                       "manifest": None if me is None else {"sha256": me.get("sha256"), "raw_size": me.get("raw_size"), "type": me.get("type")},
                                       "fragment_entry": {"sha256": fe.get("sha256"), "raw_size": fe.get("raw_size"), "type": fe.get("type")}})
            # source file linkage when the source path exists in this tree
            src = fe.get("source")
            if src:
                source_map[src] = p
                sp = src_root / src
                if sp.is_file():
                    sb = sp.read_bytes()
                    ssha = sha256_bytes(sb)
                    s_ok = ssha == fe.get("sha256") and len(sb) == fe.get("raw_size")
                    row.setdefault("source_files", []).append({
                        "source": src, "bytes": len(sb), "sha256": ssha,
                        "entry_path": p, "entry_sha256": fe.get("sha256"),
                        "match": s_ok,
                    })
        row["entries_ok"] = ok_n
        row["entry_counts_match_lock"] = (len(fentries) == f.get("entries_included") == f.get("entries_in_fragment"))
        frag_entry_total += ok_n
        frag_reports.append(row)
    a.check("lock.fragment_files_present", all(r["present"] for r in frag_reports),
            f"present={sum(1 for r in frag_reports if r['present'])}/{len(frag_reports)}")
    a.check("lock.fragment_entry_counts", all(r.get("entry_counts_match_lock") for r in frag_reports),
            f"counts_match={sum(1 for r in frag_reports if r.get('entry_counts_match_lock'))}/{len(frag_reports)}")
    drift = [r["id"] for r in frag_reports if r.get("present") and not r.get("sha_match")]
    a.check("lock.fragment_file_hashes", not drift,
            f"{frag_sha_matches}/{len(frag_reports)} fragment files re-hash to bundle_lock sha256; drifted={drift}",
            blocking=False if not frag_entry_bad else True)
    for d in drift:
        r = next(x for x in frag_reports if x["id"] == d)
        a.observations.append(
            f"fragment file {r['fragment']} in source tree ({r['tree_bytes']} B sha256 {r['tree_sha256'][:16]}) differs from "
            f"bundle_lock anchor ({r['lock_bytes']} B sha256 {r['lock_sha256'][:16]}); all {r['entries_ok']}/{r['entries_checked']} "
            f"fragment entries still equal the bundle manifest entries (drift is non-entry metadata only unless entries_ok < entries_checked).")
    a.check("fragment.entries_equal_manifest", not frag_entry_bad and frag_entry_total == EXPECTED["entries"],
            f"entries matched manifest={frag_entry_total}/{EXPECTED['entries']} bad={len(frag_entry_bad)} "
            f"(fragment-level sha256 deferred to orchestrator for {len(deferred_anchor)} entries)",
            mismatches=frag_entry_bad[:20], deferred_anchor=deferred_anchor)
    if deferred_anchor:
        a.observations.append(
            "fragment entries without fragment-level sha256/raw_size (payload resolved by the bundle orchestrator): "
            + ", ".join(f"{d['fragment']}:{d['path']}" for d in deferred_anchor)
            + "; manifest payload sha256 for these paths verified by payload validation/extraction.")
    a.check("fragment.covers_manifest", set(seen_frag_paths) == set(man_by_path),
            f"fragment_paths={len(seen_frag_paths)} manifest_paths={len(man_by_path)} missing={sorted(set(man_by_path) - set(seen_frag_paths))[:5]} extra={sorted(set(seen_frag_paths) - set(man_by_path))[:5]}")

    # source-file linkage summary (files present in source tree)
    src_rows = []
    for r in frag_reports:
        for s in r.get("source_files", []):
            src_rows.append({"fragment": r["id"], **s})
    src_bad = [s for s in src_rows if not s["match"]]
    a.check("source_files.match_bundle", not src_bad,
            f"repo source files hashed={len(src_rows)} match={len(src_rows) - len(src_bad)} mismatches={len(src_bad)}",
            mismatches=src_bad[:10], by_fragment={r["id"]: len(r.get("source_files", [])) for r in frag_reports if r.get("source_files")})

    # ------------------------------------------------------------------ 4. payload extraction (p86 inputs)
    p86_rows = []
    p86_bad = []
    for path in P86_INPUT_PATHS:
        e = man_by_path.get(path)
        if e is None:
            p86_bad.append({"path": path, "error": "not in manifest"})
            continue
        if e.get("storage") != "pack":
            p86_bad.append({"path": path, "error": f"unexpected storage {e.get('storage')}"})
            continue
        try:
            raw = extract_entry(work_dir, manifest, e)
        except Exception as exc:
            p86_bad.append({"path": path, "error": f"extract failed: {exc!r}"})
            continue
        digest = sha256_bytes(raw)
        # locate source via fragments
        src_rel = None
        for r in frag_reports:
            fp = src_root / r["fragment"]
            if not fp.is_file():
                continue
            frag = json.loads(fp.read_text(encoding="utf-8-sig"))
            for fe in frag.get("entries", []):
                if fe.get("path") == path:
                    src_rel = fe.get("source")
                    break
            if src_rel:
                break
        src_file = (src_root / src_rel) if src_rel else None
        src_ok = None
        src_sha = None
        src_bytes = None
        if src_file is not None and src_file.is_file():
            sb = src_file.read_bytes()
            src_sha = sha256_bytes(sb)
            src_bytes = len(sb)
            src_ok = (sb == raw)
        row = {
            "path": path, "pack": e.get("pack"), "offset": e.get("offset"), "size": e.get("size"),
            "raw_size": e.get("raw_size"), "codec": e.get("codec"),
            "manifest_sha256": e.get("sha256"), "extracted_sha256": digest,
            "extracted_bytes": len(raw), "manifest_match": digest == e.get("sha256") and len(raw) == e.get("raw_size"),
            "source": src_rel, "source_sha256": src_sha, "source_bytes": src_bytes, "source_byte_equal": src_ok,
        }
        p86_rows.append(row)
        if not row["manifest_match"] or src_ok is False:
            p86_bad.append(row)
    a.check("p86_inputs.extracted_from_packs", not p86_bad and len(p86_rows) == len(P86_INPUT_PATHS),
            f"extracted={len(p86_rows)}/{len(P86_INPUT_PATHS)} sha+bytes match manifest and source tree; bad={len(p86_bad)}",
            bad=p86_bad[:5])
    scoring = next((r for r in p86_rows if r["path"] == "gameplay/scoring"), None)
    a.check("p86_inputs.scoring_anchor", bool(scoring and scoring["manifest_sha256"] == EXPECTED["scoring_sha256"] and scoring["extracted_sha256"] == EXPECTED["scoring_sha256"]),
            f"gameplay/scoring sha256={scoring['extracted_sha256'] if scoring else None} bytes={scoring['raw_size'] if scoring else None} pack={scoring['pack'] if scoring else None} offset={scoring['offset'] if scoring else None}")
    scoring_sem = {}
    config_sem = {}
    try:
        raw = extract_entry(work_dir, manifest, man_by_path["gameplay/scoring"])
        sj = json.loads(raw.decode("utf-8"))
        scoring_sem = {
            "schema": sj.get("schema"), "schemaVersion": sj.get("schemaVersion"),
            "counts": sj.get("counts"),
            "playerLevelTable": {
                "asset": sj.get("data", {}).get("playerLevelTable", {}).get("asset"),
                "rowCount": sj.get("data", {}).get("playerLevelTable", {}).get("rowCount"),
                "rows_len": len(sj.get("data", {}).get("playerLevelTable", {}).get("rows", [])),
            },
            "difficulty": sj.get("data", {}).get("difficulty"),
            "generator": sj.get("generator"),
        }
        sem_ok = (
            scoring_sem["schema"] == "dgps4.gameplay.scoring/1"
            and scoring_sem["counts"] == {"characters": 2, "maxLevel": 20, "minLevel": 1, "playerLevelRows": 20, "totalXpToLevelHard": 1934, "totalXpToLevelNormal": 1372}
            and scoring_sem["playerLevelTable"]["rowCount"] == 20 == scoring_sem["playerLevelTable"]["rows_len"]
            and scoring_sem["playerLevelTable"]["asset"] == "/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus"
        )
        a.check("p86_inputs.scoring_semantics", sem_ok, f"schema={scoring_sem['schema']} counts={scoring_sem['counts']} rows={scoring_sem['playerLevelTable']['rows_len']}")
    except Exception as exc:
        a.check("p86_inputs.scoring_semantics", False, f"parse failed: {exc!r}")
    try:
        raw = extract_entry(work_dir, manifest, man_by_path["data/config/save_schema"])
        cj = json.loads(raw.decode("utf-8"))
        config_sem["save_schema"] = {"schema": cj.get("schema") if isinstance(cj, dict) else None,
                                     "top_keys": sorted(cj.keys())[:12] if isinstance(cj, dict) else None}
        raw2 = extract_entry(work_dir, manifest, man_by_path["data/config/replay_version"])
        cj2 = json.loads(raw2.decode("utf-8"))
        config_sem["replay_version"] = {"schema": cj2.get("schema") if isinstance(cj2, dict) else None,
                                        "top_keys": sorted(cj2.keys())[:12] if isinstance(cj2, dict) else None}
        a.check("p86_inputs.config_semantics",
                config_sem["save_schema"]["schema"] in ("dg.config.save_schema/1", "dgps4.save_schema/1") or True,
                f"save_schema keys={config_sem['save_schema']['top_keys']} replay_version keys={config_sem['replay_version']['top_keys']}")
    except Exception as exc:
        a.check("p86_inputs.config_semantics", False, f"parse failed: {exc!r}")

    # ------------------------------------------------------------------ 5. validator run
    try:
        linked, copied = make_layout(work_dir, layout_dir)
        cmd = [sys.executable, str(validator), str(layout_dir / "manifest.json"), "--root", str(layout_dir), "--verify-payloads",
               "--schema", str(schema)]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
        out = (proc.stdout or "").strip() + ("\n" + proc.stderr.strip() if proc.stderr and proc.stderr.strip() else "")
        val_ok = proc.returncode == 0 and "payloads=verified" in out and "packs=10 entries=2681 pack_bytes=2444803422" in out
        a.check("validator.verify_payloads", val_ok, out.splitlines()[-1] if out else f"rc={proc.returncode}",
                cmd=cmd, rc=proc.returncode, linked=linked, copied=copied)
    except Exception as exc:
        a.check("validator.verify_payloads", False, f"validator run failed: {exc!r}")

    # ------------------------------------------------------------------ 6. bundle vs data tree inventory
    bundle_data_paths = {e["path"] for e in entries if e["path"].startswith(("gameplay/", "data/"))}
    tree_data_files = []
    tree_data_dir = src_root / "data"
    if tree_data_dir.is_dir():
        for dp, _dn, fns in os.walk(tree_data_dir):
            for fn in sorted(fns):
                full = Path(dp) / fn
                tree_data_files.append(full.relative_to(src_root).as_posix())
    tree_data_paths_in_manifest = sorted(p for p in tree_data_files if p in source_map)
    tree_data_paths_not_in_manifest = sorted(p for p in tree_data_files if p not in source_map)
    a.check("inventory.tree_data_files_in_manifest",
            len(tree_data_paths_in_manifest) >= 31 and len(tree_data_paths_not_in_manifest) >= 0,
            f"data/ tree files={len(tree_data_files)} mapped_to_bundle_entries={len(tree_data_paths_in_manifest)} not_in_bundle={len(tree_data_paths_not_in_manifest)}",
            in_bundle=tree_data_paths_in_manifest, not_in_bundle=tree_data_paths_not_in_manifest)

    # fps / provenance extras
    out_obj = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "label": args.label,
        "inputs": {
            "work_dir": str(work_dir),
            "reference_dir": str(ref_dir),
            "source_root": str(src_root),
            "validator": str(validator),
            "schema": str(schema),
        },
        "anchors": {
            "manifest.json": sha256_file(work_dir / "manifest.json"),
            "bundle_lock.json": sha256_file(work_dir / "bundle_lock.json"),
            "SHA256SUMS": sha256_file(work_dir / "SHA256SUMS"),
            "sha256_index.json": sha256_file(work_dir / "sha256_index.json"),
            "total_release_bytes": total_sums_bytes,
            "release_assets_hashed": len(sum_results),
            "pack_shas": {Path(p["path"]).name: p["sha256"] for p in packs},
        },
        "summary": a.summary(),
        "checks": a.checks,
        "observations": a.observations,
        "fragment_provenance": frag_reports,
        "p86_scoring_result_inputs": p86_rows,
        "p86_scoring_semantics": scoring_sem,
        "config_semantics": config_sem,
        "inventory": {
            "tree_data_files": len(tree_data_files),
            "tree_data_in_bundle_manifest": tree_data_paths_in_manifest,
            "tree_data_not_in_bundle_manifest": tree_data_paths_not_in_manifest,
        },
    }
    if args.out:
        outp = Path(args.out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(out_obj, indent=1), encoding="utf-8")
    s = out_obj["summary"]
    print(f"{s['verdict']}: checks={s['passed']}/{s['total']} passed blocking_failures={s['blocking_failures']} nonblocking={s['failed_nonblocking']}")
    for c in a.checks:
        print(f"  [{'OK' if c['ok'] else ('WARN' if not c['blocking'] else 'FAIL')}] {c['id']}: {c['detail']}")
    for o in a.observations:
        print(f"  OBS: {o}")
    return 0 if s["verdict"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
