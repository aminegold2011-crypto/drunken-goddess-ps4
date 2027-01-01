#!/usr/bin/env python3
"""Independent payload verifier for an extracted final PKG v2.1 uroot (agent-17, p93).

Given the *extracted* uroot directory of the single-file PKG (PkgTool.Core
pkg_extract output, the directory that holds eboot.bin / analysis / assets /
data / movies), verify the shipped payload end to end:

  * eboot.bin: size/sha256, host-path token scan, exactly 1 NUL-terminated
    "/app0/assets/shaders" and 0 mangled "C:/Program Files/Git/app0/assets/shaders"
  * assets/prepared_movies_manifest.json, movies/prepared_movies_manifest.json,
    analysis/video/prepared_movies_manifest.json: exist, identical bytes, sha256
  * movies/movie_XX.mp4 (85): size + sha256 against every manifest output entry,
    mp4 tkhd width/height == 1280x720, total payload bytes, and recomputed
    manifest pack_digest (sha256 over sorted "index\\taction\\tinput_sha\\toutput_sha\\tbytes\\n")
  * assets/shaders/*.sb: 7 files with per-file sha256
  * analysis/ + data/ file inventory (path -> bytes/sha256) for staging closure

Usage:
  python verify_pkg_payload_agent17.py --uroot <extracted>/uroot --out <json>
Stdlib only. Exit 0 PASS, 2 FAIL, 1 IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p93.agent17-payload-verify/1"
HOST_TOKENS = ["C:/", "C:\\", "D:/", "Program Files", "\\Users\\", "/Users/",
               "dgps4-a", "/c/", "AppData", "OneDrive", "/Git/"]
SHADERS = ["clear.frag.sb", "dg_2d.frag.sb", "dg_2d.vert.sb", "dg_scene3d.frag.sb",
           "dg_scene3d.vert.sb", "tri_static.frag.sb", "tri_static.vert.sb"]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def tkhd_dims(data: bytes):
    """ISO BMFF tkhd width/height (16.16 fixed) from the first tkhd box."""
    i = data.find(b"tkhd")
    if i < 0:
        return None
    ver = data[i + 4]
    off = (i - 4) + (84 if ver == 0 else 96)
    if off + 8 > len(data):
        return None
    w = struct.unpack(">I", data[off:off + 4])[0] >> 16
    h = struct.unpack(">I", data[off + 4:off + 8])[0] >> 16
    return [w, h]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="agent-17 p93 extracted PKG payload verifier")
    ap.add_argument("--uroot", required=True, help="extracted uroot directory (contains eboot.bin, movies, ...)")
    ap.add_argument("--out", required=True, help="JSON evidence output path")
    args = ap.parse_args(argv)
    root = Path(args.uroot).resolve()
    try:
        if not (root / "eboot.bin").is_file():
            raise OSError(f"not a uroot (missing eboot.bin): {root}")
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 1

    ev = {"schema": SCHEMA, "root": str(root)}
    checks = {}

    # ---- analysis + data inventory ----------------------------------------
    analysis_data = {}
    for sub in ("analysis", "data"):
        base = root / sub
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_file():
                rel = p.relative_to(root).as_posix()
                analysis_data[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    ev["analysis_data"] = analysis_data
    ev["analysis_data_count"] = len(analysis_data)
    ev["analysis_data_bytes"] = sum(v["bytes"] for v in analysis_data.values())

    # ---- shaders -----------------------------------------------------------
    shaders = {}
    sdir = root / "assets" / "shaders"
    for name in SHADERS:
        p = sdir / name
        if p.is_file():
            shaders[name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
        else:
            shaders[name] = {"missing": True}
    extra_shaders = sorted(p.name for p in sdir.glob("*") if p.is_file() and p.name not in SHADERS) if sdir.is_dir() else []
    ev["shaders"] = shaders
    ev["shaders_extra"] = extra_shaders
    checks["shaders_7_present"] = all("missing" not in v for v in shaders.values()) and not extra_shaders

    # ---- movie manifest copies --------------------------------------------
    man_paths = [root / "movies" / "prepared_movies_manifest.json",
                 root / "assets" / "prepared_movies_manifest.json",
                 root / "analysis" / "video" / "prepared_movies_manifest.json"]
    copies = {}
    for p in man_paths:
        rel = p.relative_to(root).as_posix()
        if p.is_file():
            copies[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
        else:
            copies[rel] = {"missing": True}
    ev["manifest_copies"] = copies
    present = [v for v in copies.values() if "missing" not in v]
    checks["manifest_copies_3_identical"] = (
        len(present) == 3 and len({(v["bytes"], v["sha256"]) for v in present}) == 1)

    # ---- movies vs manifest ------------------------------------------------
    mp = root / "movies" / "prepared_movies_manifest.json"
    movies = {"count": 0, "payload_ok": 0, "bad": [], "dims": {}, "payload_bytes": 0}
    if mp.is_file():
        man = json.loads(mp.read_text(encoding="utf-8"))
        ev["manifest_summary"] = man.get("summary")
        ev["manifest_policy"] = man.get("policy")
        vids = man.get("videos", [])
        lines = []
        for v in sorted(vids, key=lambda r: r["index"]):
            rel = v.get("output_relpath") or ("movies/movie_%02d.mp4" % v["index"])
            fp = root / rel
            o = v["output"]
            if not fp.is_file():
                movies["bad"].append([v["index"], "missing", rel])
                continue
            b = fp.stat().st_size
            s = sha256_file(fp)
            if b == o["bytes"] and s == o["sha256"]:
                movies["payload_ok"] += 1
            else:
                movies["bad"].append([v["index"], "mismatch", b, o["bytes"], s[:16], o["sha256"][:16]])
            movies["payload_bytes"] += b
            with fp.open("rb") as f:
                head = f.read(65536)
            key = str(tuple(tkhd_dims(head)))
            movies["dims"][key] = movies["dims"].get(key, 0) + 1
            lines.append("%d\t%s\t%s\t%s\t%d\n" % (
                v["index"], v["action"], v["input"]["sha256"], o["sha256"], o["bytes"]))
        movies["count"] = len(vids)
        movies["pack_digest_recomputed"] = hashlib.sha256("".join(lines).encode()).hexdigest()
        movies["pack_digest_manifest"] = (man.get("summary") or {}).get("pack_digest_sha256")
        checks["movies_85_payload_ok"] = movies["payload_ok"] == 85 and not movies["bad"]
        checks["movies_85_1280x720"] = movies["dims"] == {"(1280, 720)": 85}
        checks["movies_pack_digest_match"] = (
            movies["pack_digest_recomputed"] == movies["pack_digest_manifest"])
    ev["movies"] = movies

    # ---- eboot -------------------------------------------------------------
    eb = (root / "eboot.bin").read_bytes()
    eboot = {
        "bytes": len(eb), "sha256": hashlib.sha256(eb).hexdigest(),
        "host_tokens": {t: eb.count(t.encode("latin1")) for t in HOST_TOKENS},
        "clean_shader_dir_nul": sum(1 for m in re.finditer(rb"/app0/assets/shaders\x00", eb)),
        "mangled_shader_dir": eb.count(b"C:/Program Files/Git/app0/assets/shaders"),
        "c_slash_paths": [eb[m.start():m.start() + 120].split(b"\x00")[0].decode("latin1", "replace")
                          for m in re.finditer(rb"C:/", eb)][:5],
        "trailing_program_files": [eb[max(0, m.start() - 20):m.start() + 60].decode("latin1", "replace")
                                   for m in re.finditer(rb"Program Files", eb)][:5],
    }
    ev["eboot"] = eboot
    host_nonself = {k: v for k, v in eboot["host_tokens"].items() if v}
    checks["eboot_no_windows_host_tokens"] = not (set(host_nonself) - {"C:/", "dgps4-a"})
    checks["eboot_shader_dir_clean"] = eboot["clean_shader_dir_nul"] == 1 and eboot["mangled_shader_dir"] == 0
    checks["eboot_fself_magic"] = eb[:4].hex() == "4f153d1d"

    ev["checks"] = checks
    ev["verdict"] = "PASS" if all(checks.values()) else "FAIL"
    Path(args.out).write_text(json.dumps(ev, indent=1) + "\n", encoding="utf-8")
    print(f"AGENT17_PAYLOAD_{ev['verdict']}: analysis+data={ev['analysis_data_count']} "
          f"movies={movies['payload_ok']}/{movies['count']} dims={movies['dims']} "
          f"pack_digest_match={checks.get('movies_pack_digest_match')} "
          f"shaders={sum(1 for v in shaders.values() if 'missing' not in v)}/7 "
          f"eboot={eboot['sha256'][:16]} clean_shader_nul={eboot['clean_shader_dir_nul']} "
          f"mangled={eboot['mangled_shader_dir']} host_tokens={host_nonself}")
    for k, v in checks.items():
        if not v:
            print(f"  FAIL {k}")
    return 0 if ev["verdict"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
