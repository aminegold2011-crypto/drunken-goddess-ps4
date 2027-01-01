#!/usr/bin/env python3
"""p95 helper agent-16: independent original-game media comparison for the
canonical final single-file package payload.

Compares (1) the original UE5 cache exe/pak hashes, (2) the 85 original movie
files extracted straight from the original .pak with the uniform720 manifest
input hashes, (3) the uniform720 output hashes/totals + pack digest, and
(4) the extracted canonical package payload (movies + 3 manifest copies + boot
pins + eboot) hashed on the remote agent-30 extract.

No game bytes are committed; only this script and its JSON result.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

PIN = {
    "exe_sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
    "exe_bytes": 151393064,
    "pak_sha256": "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb",
    "pak_bytes": 592471391,
    "manifest_sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    "manifest_bytes": 292017,
    "extracted_manifest_sha256": "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b",
    "input_bytes": 484012981,
    "output_bytes": 118386369,
    "pack_digest": "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
    "eboot_sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
    "boot_pins": {
        "analysis/gameplay/blueprint_probe.json": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
        "analysis/gameplay/extracted/event_scripts/title.json": "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
        "analysis/video/video_inventory.json": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    },
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--original-root", required=True)
    ap.add_argument("--orig-video-dir", required=True)
    ap.add_argument("--candidate-root", required=True)
    ap.add_argument("--uniform-manifest", required=True)
    ap.add_argument("--extract-hashes", required=True, help="remote hash JSON of canonical extract")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    checks: list[dict] = []

    def ck(name: str, ok: bool, detail: str = "") -> bool:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:240]})
        return bool(ok)

    orig = Path(a.original_root)
    game = orig / "PUKEY_GODDESS_SHOT_TRICK"
    exe = game / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    pak = game / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    ck("original.exe.bytes", exe.stat().st_size == PIN["exe_bytes"], f"{exe.stat().st_size}")
    ck("original.exe.sha256", sha256_file(exe) == PIN["exe_sha256"], sha256_file(exe))
    ck("original.pak.bytes", pak.stat().st_size == PIN["pak_bytes"], f"{pak.stat().st_size}")
    ck("original.pak.sha256", sha256_file(pak) == PIN["pak_sha256"], sha256_file(pak))

    em = Path(a.candidate_root) / "analysis" / "video" / "extracted_manifest.json"
    ck("candidate.extracted_manifest.sha256", sha256_file(em) == PIN["extracted_manifest_sha256"], sha256_file(em))

    um_path = Path(a.uniform_manifest)
    ck("uniform_manifest.sha256", sha256_file(um_path) == PIN["manifest_sha256"], sha256_file(um_path))
    ck("uniform_manifest.bytes", um_path.stat().st_size == PIN["manifest_bytes"], f"{um_path.stat().st_size}")
    um = json.loads(um_path.read_text(encoding="utf-8"))
    ck("uniform.policy", um.get("policy") == "uniform720", str(um.get("policy")))
    ck("uniform.source_manifest.sha", (um.get("source_manifest") or {}).get("sha256") == PIN["extracted_manifest_sha256"], str((um.get("source_manifest") or {}).get("sha256")))
    vids = um.get("videos") or []
    ck("uniform.videos.count", len(vids) == 85, str(len(vids)))

    ovd = Path(a.orig_video_dir)
    in_bytes = 0
    in_ok = 0
    out_ok = 0
    out_bytes = 0
    res720 = 0
    digest_lines = []
    for v in vids:
        rel = v.get("source_relpath")
        p = ovd / rel
        inp = v.get("input") or {}
        outp = v.get("output") or {}
        if p.is_file():
            b = p.stat().st_size
            s = sha256_file(p)
            in_bytes += b
            if b == inp.get("bytes") and s == inp.get("sha256"):
                in_ok += 1
        ob = outp.get("bytes") or 0
        out_bytes += ob
        if outp.get("width") == 1280 and outp.get("height") == 720:
            res720 += 1
        if v.get("verify", {}).get("decode") is True and not (v.get("errors") or []):
            out_ok += 1
        digest_lines.append(f"{v.get('index')}\t{v.get('action')}\t{inp.get('sha256')}\t{outp.get('sha256')}\t{ob}\n")
    ck("original.extracted_videos.85", in_ok == 85, f"{in_ok}/85")
    ck("original.extracted_input_bytes", in_bytes == PIN["input_bytes"], f"{in_bytes}")
    ck("uniform.outputs.85_1280x720", res720 == 85 and len(vids) == 85, f"{res720}/85")
    ck("uniform.output_bytes", out_bytes == PIN["output_bytes"], f"{out_bytes}")
    ck("uniform.outputs.verified85", out_ok == 85, f"{out_ok}/85")
    pd = hashlib.sha256("".join(digest_lines).encode("ascii")).hexdigest()
    ck("uniform.pack_digest", pd == PIN["pack_digest"], pd)
    ck("uniform.summary.pack_digest", (um.get("summary") or {}).get("pack_digest_sha256") == PIN["pack_digest"], str((um.get("summary") or {}).get("pack_digest_sha256")))
    ck("uniform.summary.input_bytes", (um.get("summary") or {}).get("input_bytes") == PIN["input_bytes"], str((um.get("summary") or {}).get("input_bytes")))
    ck("uniform.summary.output_bytes", (um.get("summary") or {}).get("output_bytes") == PIN["output_bytes"], str((um.get("summary") or {}).get("output_bytes")))

    # canonical package payload hashes captured on agent-30 extract
    ex = json.loads(Path(a.extract_hashes).read_text(encoding="utf-8"))
    movies = ex.get("movies") or {}
    ck("payload.movies.count", len(movies) == 85, str(len(movies)))
    pay_ok = 0
    for v in vids:
        bn = Path(v.get("output_relpath", "")).name
        m = movies.get(bn) or {}
        if m.get("sha256") == (v.get("output") or {}).get("sha256") and m.get("bytes") == (v.get("output") or {}).get("bytes"):
            pay_ok += 1
    ck("payload.movies.match_uniform_outputs", pay_ok == 85, f"{pay_ok}/85")
    files = ex.get("files") or {}
    for rel in ("analysis/video/prepared_movies_manifest.json", "assets/prepared_movies_manifest.json", "movies/prepared_movies_manifest.json"):
        f = files.get(rel) or {}
        ck(f"payload.manifest.{rel}", f.get("sha256") == PIN["manifest_sha256"] and f.get("bytes") == PIN["manifest_bytes"], f.get("sha256", "missing"))
    for rel, want in PIN["boot_pins"].items():
        f = files.get(rel) or {}
        ck(f"payload.boot_pin.{rel}", f.get("sha256") == want, f.get("sha256", "missing"))
    ck("payload.eboot.sha256", (files.get("eboot.bin") or {}).get("sha256") == PIN["eboot_sha256"], str((files.get("eboot.bin") or {}).get("sha256")))

    failed = [c for c in checks if not c["ok"]]
    res = {
        "schema": "dgps4.p95.agent16.original-media-compare/1",
        "ok": not failed,
        "total": len(checks),
        "passed": len(checks) - len(failed),
        "failed": len(failed),
        "failed_checks": failed,
        "stats": {"original_input_bytes": in_bytes, "payload_output_bytes": out_bytes, "pack_digest": pd},
        "checks": checks,
    }
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"[p95-a16-original-compare] {'PASS' if res['ok'] else 'FAIL'} checks={res['passed']}/{res['total']} failed={res['failed']}")
    for c in failed:
        print("  FAIL", c["name"], c["detail"])
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
