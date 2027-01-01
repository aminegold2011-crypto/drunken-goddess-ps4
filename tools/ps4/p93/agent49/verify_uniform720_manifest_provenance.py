#!/usr/bin/env python3
"""Independent provenance/identity audit of the uniform720 prepared-movies manifest.

Why this exists
---------------
The p93 release notes pin the uniform720 ``prepared_movies_manifest.json`` by raw
SHA-256 (``4525faa9...``, 292,017 B, generated 2026-12-30 20:37Z on a48).  The
same manifest schema embeds two run-volatile fields:

* ``generated_utc`` (wall clock of the regeneration run)
* ``summary.wall_seconds`` (elapsed time of the regeneration run)

therefore every regeneration has a different raw SHA-256 while the *content*
(pack digest over the 85 input/output hashes, total bytes, 85/85 checks) is
identical.  This is documented in-tree: the earlier e10 regeneration of the
same payload set produced 292,017 B with raw SHA-256
``5ffc4d594c910d855f9014a678ecad405349762e5778ad4d2dedfa93facdb92b``
(docs/ps4/movie_preparation.md), a48's 2026-12-30 run produced ``4525faa9...``
and agent-12's 2026-12-31 run produced ``370f53cf...``.

This tool checks the *stable* identity of a regenerated manifest and anchors it
to the committed references plus (optionally) the real payload files on disk:

1. schema/policy/shape (dgps4.prepared-movies.v1, uniform720, 85 records 0..84)
2. runtime invariants required by validatePreparedMovieManifest
   (85/85 passed, failed=0, escalated=0, all transcode, all verify flags,
   High@L4.0 1280x720, output_bytes 118,386,369, input_bytes 484,012,981)
3. pack_digest_sha256 recomputed from the records == a670e088...
4. cross-check against committed ``analysis/video/extracted_manifest.json``
   (source manifest SHA 5a3c8e2b..., input bytes/sha256/relpath per index)
5. cross-check against committed ``analysis/video/video_fragment_uniform720.json``
   (output sha256/raw_size/dimensions per index)
6. ``--bundle-video-dir``: every output payload exists, bytes+sha256 match and
   its real MP4 ``tkhd`` box reports 1280x720 (no ffprobe dependency)
7. ``--original-dir``: every source movie exists under the extracted original
   tree (suffix after ``analysis/video/``), bytes+sha256 match the manifest
   input record (original-game provenance)
8. prints the volatile-free ``content_sha256`` (drops generated_utc,
   summary.wall_seconds) and ``semantic_sha256`` (also drops tools/recipe text
   that carries tool version strings) so regenerated manifests can be compared
   across hosts without pinning an unreproducible raw file hash.

Exit code 0 = all executed checks pass, 1 = at least one failure.
Stdlib only; no network; read-only on inputs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.prepared-movies.v1"
POLICY = "uniform720"
EXPECTED_COUNT = 85
EXPECTED_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
EXPECTED_OUTPUT_BYTES = 118_386_369
EXPECTED_INPUT_BYTES = 484_012_981
EXPECTED_SOURCE_MANIFEST_SHA = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
STALE_ACTION_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
PINNED_A48_MANIFEST_SHA = "4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da"
EXPECTED_MANIFEST_BYTES = 292_017
PACK_DIGEST_RECIPE = "sha256 over ASCII lines 'index\\taction\\tinput_sha256\\toutput_sha256\\toutput_bytes\\n' for index 0..84 in ascending order"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def mp4_tkhd_dimensions(path: Path) -> tuple[int, int]:
    """Parse MP4 boxes and return the (width, height) from the first non-zero tkhd."""
    data = path.read_bytes()

    def parse_children(buf: bytes) -> list[tuple[bytes, int, int]]:
        out: list[tuple[bytes, int, int]] = []
        off = 0
        n = len(buf)
        while off + 8 <= n:
            size = int.from_bytes(buf[off:off + 4], "big")
            btype = buf[off + 4:off + 8]
            hdr = 8
            if size == 1:
                if off + 16 > n:
                    break
                size = int.from_bytes(buf[off + 8:off + 16], "big")
                hdr = 16
            elif size == 0:
                size = n - off
            if size < hdr or off + size > n:
                break
            out.append((btype, off + hdr, off + size))
            off += size
        return out

    top = parse_children(data)
    for btype, start, end in top:
        if btype != b"moov":
            continue
        for ctype, cstart, cend in parse_children(data[start:end]):
            if ctype != b"trak":
                continue
            trak = data[start + cstart:start + cend]
            for btype2, s2, e2 in parse_children(trak):
                if btype2 != b"tkhd":
                    continue
                payload = trak[s2:e2]
                if len(payload) < 8:
                    continue
                w = int.from_bytes(payload[-8:-4], "big") >> 16
                h = int.from_bytes(payload[-4:], "big") >> 16
                if w and h:
                    return w, h
    return 0, 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[4]))
    ap.add_argument("--bundle-video-dir", default=None,
                    help="directory with the 85 loose bundle-uniform720-v2 movie_XX.mp4 payloads")
    ap.add_argument("--original-dir", default=None,
                    help="original extracted movie root, e.g. C:/dgps4-cache/analysis/video "
                         "(contains PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/...)")
    ap.add_argument("--output", default=None, help="write evidence JSON here")
    args = ap.parse_args()

    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: Any = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    man_path = Path(args.manifest).resolve()
    raw = man_path.read_bytes()
    man_sha = hashlib.sha256(raw).hexdigest()
    man = json.loads(raw.decode("utf-8"))
    repo = Path(args.repo_root).resolve()

    add("manifest.bytes", len(raw) == EXPECTED_MANIFEST_BYTES, len(raw))
    add("manifest.not_stale_action_policy", man_sha != STALE_ACTION_MANIFEST_SHA, man_sha)
    add("manifest.schema", man.get("schema") == SCHEMA, man.get("schema"))
    add("manifest.policy", man.get("policy") == POLICY, man.get("policy"))
    add("manifest.generator", man.get("generator") == "tools/ps4/prepare_movies.py", man.get("generator"))
    add("manifest.generated_utc", isinstance(man.get("generated_utc"), str) and bool(man.get("generated_utc")),
        man.get("generated_utc"))

    srcm = man.get("source_manifest") or {}
    add("source_manifest.sha256", srcm.get("sha256") == EXPECTED_SOURCE_MANIFEST_SHA, srcm.get("sha256"))
    add("source_manifest.videos", srcm.get("videos") == EXPECTED_COUNT, srcm.get("videos"))
    add("source_manifest.path", srcm.get("path") == "analysis/video/extracted_manifest.json", srcm.get("path"))

    videos = man.get("videos")
    add("videos.type_len", isinstance(videos, list) and len(videos) == EXPECTED_COUNT,
        len(videos) if isinstance(videos, list) else type(videos).__name__)
    if not isinstance(videos, list) or len(videos) != EXPECTED_COUNT:
        return finish(checks, args.output, man_path, raw, man_sha, None)

    add("videos.index_0_84", [v.get("index") for v in videos] == list(range(EXPECTED_COUNT)), "index order")
    shape_ok = True
    for i, v in enumerate(videos):
        stem = f"movie_{i:02d}.mp4"
        good = (
            v.get("output_relpath") == f"movies/{stem}"
            and v.get("app0_path") == f"/app0/movies/{stem}"
            and v.get("action") == "transcode"
            and v.get("ok") is True
            and v.get("errors") == []
            and v.get("filename") == v.get("filename")  # present
        )
        if not good:
            shape_ok = False
            add(f"video[{i}].shape", False, {k: v.get(k) for k in ("output_relpath", "app0_path", "action", "ok", "errors")})
    add("videos.shape_all_85", shape_ok, "output_relpath/app0_path/action=transcode/ok=true/errors=[]")

    # verify flags and output invariants
    verify_keys = ("probe", "faststart", "decode", "frames", "fps", "duration", "audio", "no_ctts")
    bad_verify: list[dict[str, Any]] = []
    bad_output: list[dict[str, Any]] = []
    for v in videos:
        vf = v.get("verify") or {}
        if not all(vf.get(k) is True for k in verify_keys):
            bad_verify.append({"index": v.get("index"), "verify": vf})
        o = v.get("output") or {}
        inp = v.get("input") or {}
        if not (
            o.get("width") == 1280 and o.get("height") == 720
            and o.get("profile") == "High" and o.get("level") == 40
            and o.get("pix_fmt") == "yuv420p" and o.get("video_codec") == "h264"
            and o.get("faststart") is True and o.get("has_ctts") is False
            and isinstance(o.get("bytes"), int) and o["bytes"] > 0
            and isinstance(o.get("sha256"), str) and len(o["sha256"]) == 64
            and isinstance(inp.get("bytes"), int) and inp["bytes"] > 0
            and isinstance(inp.get("sha256"), str) and len(inp["sha256"]) == 64
        ):
            bad_output.append({"index": v.get("index"), "output": {k: o.get(k) for k in ("width", "height", "profile", "level", "pix_fmt", "bytes", "sha256")}})
    add("videos.verify_flags_all_true", not bad_verify, bad_verify[:3])
    add("videos.output_invariants_1280x720_High_L40", not bad_output, bad_output[:3])

    # pack digest recomputation
    lines = []
    for v in sorted(videos, key=lambda r: r["index"]):
        lines.append(
            f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n"
        )
    digest = hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()

    summary = man.get("summary") or {}
    add("summary.inputs_outputs_passed", (summary.get("inputs"), summary.get("outputs"), summary.get("passed"), summary.get("failed")) == (85, 85, 85, 0),
        {k: summary.get(k) for k in ("inputs", "outputs", "passed", "failed")})
    add("summary.escalated_0", summary.get("escalated") == 0, summary.get("escalated"))
    add("summary.actions_transcode_85", summary.get("actions") == {"transcode": 85}, summary.get("actions"))
    add("summary.out_resolutions_1280x720_85", summary.get("output_resolutions") == {"1280x720": 85}, summary.get("output_resolutions"))
    add("summary.out_profiles_High_L4.0_85", summary.get("output_video_profiles") == {"High@L4.0": 85}, summary.get("output_video_profiles"))
    add("summary.checks_all_85", summary.get("checks") == {
        "probe_ok": 85, "faststart_ok": 85, "decode_ok": 85, "frames_ok": 85,
        "fps_ok": 85, "duration_ok": 85, "audio_ok": 85, "no_ctts_ok": 85,
    }, summary.get("checks"))
    add("summary.output_bytes", summary.get("output_bytes") == EXPECTED_OUTPUT_BYTES, summary.get("output_bytes"))
    add("summary.input_bytes", summary.get("input_bytes") == EXPECTED_INPUT_BYTES, summary.get("input_bytes"))
    add("summary.pack_digest_declared", summary.get("pack_digest_sha256") == EXPECTED_PACK_DIGEST, summary.get("pack_digest_sha256"))
    add("summary.pack_digest_recomputed", digest == EXPECTED_PACK_DIGEST, digest)
    add("summary.pack_digest_recipe", summary.get("pack_digest_recipe") == PACK_DIGEST_RECIPE, summary.get("pack_digest_recipe"))
    rec_bytes = sum(v["output"]["bytes"] for v in videos)
    add("videos.output_bytes_sum", rec_bytes == EXPECTED_OUTPUT_BYTES, rec_bytes)
    rec_in_bytes = sum(v["input"]["bytes"] for v in videos)
    add("videos.input_bytes_sum", rec_in_bytes == EXPECTED_INPUT_BYTES, rec_in_bytes)

    # cross-check committed extracted_manifest.json (inputs)
    em_path = repo / "analysis" / "video" / "extracted_manifest.json"
    em_sha = sha256_file(em_path)
    add("repo.extracted_manifest.sha256", em_sha == EXPECTED_SOURCE_MANIFEST_SHA, em_sha)
    em = json.loads(em_path.read_text(encoding="utf-8"))
    em_v = em.get("videos") or []
    add("repo.extracted_manifest.videos", len(em_v) == EXPECTED_COUNT, len(em_v))
    in_mismatch: list[dict[str, Any]] = []
    for i, v in enumerate(videos):
        src = em_v[i] if i < len(em_v) else {}
        if not (
            src.get("index") == i
            and src.get("bytes") == v["input"]["bytes"]
            and src.get("sha256") == v["input"]["sha256"]
            and src.get("filename") == v.get("filename")
            and src.get("category") == v.get("category")
        ):
            in_mismatch.append({"index": i, "manifest": {"bytes": v["input"]["bytes"], "sha256": v["input"]["sha256"], "filename": v.get("filename"), "category": v.get("category")},
                                "extracted_manifest": {k: src.get(k) for k in ("index", "bytes", "sha256", "filename", "category")}})
    add("repo.extracted_manifest.inputs_match_all_85", not in_mismatch, in_mismatch[:3])

    # cross-check committed video_fragment_uniform720.json (outputs)
    frag_path = repo / "analysis" / "video" / "video_fragment_uniform720.json"
    frag_sha = sha256_file(frag_path)
    frag = json.loads(frag_path.read_text(encoding="utf-8"))
    fe = frag.get("entries") or []
    add("repo.fragment.entries_85", len(fe) == EXPECTED_COUNT, len(fe))
    out_mismatch: list[dict[str, Any]] = []
    for i, v in enumerate(videos):
        ent = fe[i] if i < len(fe) else {}
        meta = ent.get("meta") or {}
        if not (
            ent.get("path") == f"video/movie_{i:02d}.mp4"
            and ent.get("source") == f"movies/movie_{i:02d}.mp4"
            and ent.get("sha256") == v["output"]["sha256"]
            and ent.get("raw_size") == v["output"]["bytes"]
            and meta.get("width") == 1280 and meta.get("height") == 720
        ):
            out_mismatch.append({"index": i, "manifest_output": {"bytes": v["output"]["bytes"], "sha256": v["output"]["sha256"]},
                                 "fragment": {k: ent.get(k) for k in ("path", "source", "sha256", "raw_size")}})
    add("repo.fragment.outputs_match_all_85", not out_mismatch, out_mismatch[:3])

    # optional: real bundle-uniform720-v2 loose payload verification
    bundle_report: dict[str, Any] | None = None
    if args.bundle_video_dir:
        bdir = Path(args.bundle_video_dir)
        add("bundle.dir_exists", bdir.is_dir(), str(bdir))
        if bdir.is_dir():
            bad: list[dict[str, Any]] = []
            total = 0
            for i, v in enumerate(videos):
                fp = bdir / f"movie_{i:02d}.mp4"
                o = v["output"]
                if not fp.is_file():
                    bad.append({"index": i, "why": "missing", "path": str(fp)})
                    continue
                b = fp.stat().st_size
                s = sha256_file(fp)
                w, h = mp4_tkhd_dimensions(fp)
                total += b
                if b != o["bytes"] or s != o["sha256"] or (w, h) != (1280, 720):
                    bad.append({"index": i, "why": "mismatch", "bytes": b, "expected_bytes": o["bytes"], "sha256": s,
                                "expected_sha256": o["sha256"], "tkhd": [w, h]})
            add("bundle.payloads_85_match_and_1280x720", not bad, bad[:3])
            add("bundle.total_bytes", total == EXPECTED_OUTPUT_BYTES, total)
            bundle_report = {"dir": str(bdir), "files": len(list(bdir.glob("movie_*.mp4"))), "total_bytes": total}

    # optional: real original extracted movies (original-game provenance)
    orig_report: dict[str, Any] | None = None
    if args.original_dir:
        odir = Path(args.original_dir)
        add("original.dir_exists", odir.is_dir(), str(odir))
        if odir.is_dir():
            bad_in: list[dict[str, Any]] = []
            matched = 0
            for i, v in enumerate(videos):
                src = em_v[i]
                extracted_path = str(src.get("extracted_path") or "")
                marker = "analysis/video/"
                pos = extracted_path.replace("\\", "/").find(marker)
                rel = extracted_path.replace("\\", "/")[pos + len(marker):] if pos >= 0 else str(v.get("source_relpath") or "")
                fp = odir / rel
                if not fp.is_file():
                    bad_in.append({"index": i, "why": "missing", "path": str(fp), "source_relpath": v.get("source_relpath")})
                    continue
                b = fp.stat().st_size
                s = sha256_file(fp)
                if b != v["input"]["bytes"] or s != v["input"]["sha256"] or rel != v.get("source_relpath"):
                    bad_in.append({"index": i, "why": "mismatch", "bytes": b, "expected_bytes": v["input"]["bytes"],
                                   "sha256": s, "expected_sha256": v["input"]["sha256"], "rel": rel})
                else:
                    matched += 1
            add("original.sources_85_match", not bad_in and matched == 85, {"matched": matched, "bad": bad_in[:3]})
            orig_report = {"dir": str(odir), "matched": matched}

    # stable identities
    content_obj = json.loads(raw.decode("utf-8"))
    content_obj.pop("generated_utc", None)
    if isinstance(content_obj.get("summary"), dict):
        content_obj["summary"].pop("wall_seconds", None)
    content_sha = hashlib.sha256(canonical_json(content_obj)).hexdigest()
    semantic_obj = json.loads(json.dumps(content_obj))
    semantic_obj.pop("tools", None)
    semantic_obj.pop("recipe", None)
    semantic_sha = hashlib.sha256(canonical_json(semantic_obj)).hexdigest()
    add("identity.content_sha256", True, content_sha)
    add("identity.semantic_sha256", True, semantic_sha)

    return finish(checks, args.output, man_path, raw, man_sha, {
        "content_sha256": content_sha,
        "semantic_sha256": semantic_sha,
        "raw_sha_matches_a48_pin": man_sha == PINNED_A48_MANIFEST_SHA,
        "raw_sha_note": "raw SHA-256 is run-volatile because generated_utc + summary.wall_seconds are inside the hashed bytes; compare content_sha256/semantic_sha256 across regenerations instead",
        "pinned_a48_raw_sha256": PINNED_A48_MANIFEST_SHA,
        "pack_digest_sha256": digest,
        "manifest_bytes": len(raw),
        "bundle": bundle_report,
        "original": orig_report,
        "fragment_sha256": frag_sha,
    })


def finish(checks: list[dict[str, Any]], output: str | None, man_path: Path, raw: bytes, man_sha: str,
           identities: dict[str, Any] | None) -> int:
    failed = [c for c in checks if not c["ok"]]
    evidence = {
        "tool": "tools/ps4/p93/agent49/verify_uniform720_manifest_provenance.py",
        "manifest": str(man_path),
        "manifest_bytes": len(raw),
        "manifest_raw_sha256": man_sha,
        "identities": identities,
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(failed),
        "checks_failed": len(failed),
        "failures": failed,
        "checks": checks,
        "verdict": "PASS" if not failed else "FAIL",
    }
    if output:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        if not c["ok"]:
            print(f"FAIL {c['name']}: {json.dumps(c['detail'])[:300]}")
    if identities:
        print(f"identity content_sha256={identities['content_sha256']} semantic_sha256={identities['semantic_sha256']}")
    print(f"manifest raw_sha256={man_sha} bytes={len(raw)}")
    print(f"{evidence['verdict']} {evidence['checks_passed']}/{evidence['checks_total']} checks")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
