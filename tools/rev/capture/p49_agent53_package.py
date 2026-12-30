#!/usr/bin/env python3
"""Package and verify the agent-53 p49 capture evidence bundle (text-only).

Takes a raw p02 capture directory (``shots/*.png`` <= 1 MiB each, ``trace.jsonl``,
``env.json``, ``run_config.json``), the agent-53 plan log / incremental plan
files, and a curation selection, and writes a compact text-only evidence bundle:

    <bundle>/shots/<name>.png.b64      base64 (76-col wrapped) of the exact PNG bytes
    <bundle>/shots/<name>.png.sha256   "<sha256>  <name>.png"
    <bundle>/trace.jsonl               real p02 trace, LF-normalised
    <bundle>/plan_log.jsonl            real agent-53 plan log, LF-normalised
    <bundle>/plans.json                incremental plan files merged in execution order
    <bundle>/env.json, run_config.json LF-normalised copies of the run metadata
    <bundle>/shots.sha256              "<sha256>  shots/<source_shot>" for every raw shot
    <bundle>/manifest.json             hashes, counts, golden MAD table, file digests

No raw ``.png``/media file is ever written into the bundle (git delivery refuses
those suffixes); every PNG is reconstructed byte-exactly from the ``.b64`` file
and pinned by SHA-256 in ``.sha256`` + ``manifest.json``.

Golden matching uses p02 golden PNGs only at package time (``--golden-dir``) and
records the resulting MAD numbers; the bundle itself contains no golden images.
Pillow/numpy are optional: without them image luma/nonblack/golden fields are
``null`` but packaging and verification still work (stdlib only).

Usage:
  python tools/rev/capture/p49_agent53_package.py ^
      --out-dir C:\\dgps4-a53\\work\\p49\\out ^
      --plan-log C:\\dgps4-a53\\work\\p49\\plan_log.jsonl ^
      --plans-dir C:\\dgps4-a53\\work\\p49 ^
      --golden-dir C:\\dgps4-a53\\work\\p49\\p02\\analysis\\rev\\captures\\shots ^
      --bundle analysis\\rev\\captures\\p49_agent53
  python tools/rev/capture/p49_agent53_package.py --verify analysis\\rev\\captures\\p49_agent53
  python tools/rev/capture/p49_agent53_package.py --self-test
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import struct
import sys
import tempfile
import time
import zlib
from pathlib import Path

MAX_SHOT_BYTES = 1024 * 1024
SIG_W, SIG_H = 32, 18
SCHEMA = "p49_agent53.bundle/1"
FORBIDDEN_SUFFIXES = (
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".tga", ".bmp", ".dds",
    ".ttf", ".otf", ".ufont", ".wav", ".ogg", ".mp3", ".flac",
    ".mp4", ".bk2", ".usm", ".exe", ".dll", ".pdb", ".pak", ".ucas", ".utoc",
    ".zip", ".7z", ".rar", ".tar", ".gz",
)
NAME_RE = re.compile(r"^[a-z0-9_]+$")
DEFAULT_SELECTION = Path(__file__).resolve().parent / "p49_agent53_curation.json"


def utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def lf_bytes(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n")


def encode_json(obj) -> bytes:
    return (json.dumps(obj, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def png_info(b: bytes):
    if len(b) < 33 or not b.startswith(b"\x89PNG\r\n\x1a\n") or b[12:16] != b"IHDR":
        raise ValueError("not a PNG (bad signature/IHDR)")
    w, h = struct.unpack(">II", b[16:24])
    return w, h


def shot_key(p: Path):
    head = p.name.split("_", 1)[0]
    try:
        return (0, int(head), p.name)
    except ValueError:
        return (1, 0, p.name)


class GoldenRefs:
    """32x18 block-mean luma classifier (same math as p49_agent53_plan.py)."""

    def __init__(self, golden_dir):
        import numpy as np
        from PIL import Image
        self._np = np
        self._image = Image
        self.dir = Path(golden_dir)
        self.names = []
        sigs = []
        for f in sorted(self.dir.glob("*.png")):
            sig, _ = self._load_sig(f)
            self.names.append(f.name)
            sigs.append(sig)
        if not self.names:
            raise ValueError(f"no golden PNGs in {self.dir}")
        self._sigs = np.stack(sigs)

    def _load_sig(self, path):
        np = self._np
        a = np.asarray(self._image.open(path).convert("L"), dtype=np.float32)
        h, w = a.shape
        ys = np.linspace(0, h, SIG_H + 1).astype(int)
        xs = np.linspace(0, w, SIG_W + 1).astype(int)
        out = np.zeros((SIG_H, SIG_W), dtype=np.float32)
        for gy in range(SIG_H):
            for gx in range(SIG_W):
                out[gy, gx] = a[ys[gy]:ys[gy + 1], xs[gx]:xs[gx + 1]].mean()
        return out, a

    def classify(self, path, top=4):
        np = self._np
        s, a = self._load_sig(path)
        d = np.abs(self._sigs - s[None, :, :]).mean(axis=(1, 2)) / 255.0
        order = sorted(range(len(self.names)), key=lambda i: d[i])[:top]
        return ([{"ref": self.names[i], "mad": round(float(d[i]), 5)} for i in order],
                round(float(a.mean()), 3), round(float((a > 12).mean()), 4))


def image_stats(path):
    """Return (luma, nonblack) with Pillow+numpy; (None, None) if unavailable."""
    try:
        import numpy as np
        from PIL import Image
    except Exception:
        return None, None
    try:
        a = np.asarray(Image.open(path).convert("L"), dtype=np.float32)
        return round(float(a.mean()), 3), round(float((a > 12).mean()), 4)
    except Exception:
        return None, None


def load_curation(path) -> list:
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    entries = obj.get("entries")
    if not isinstance(entries, list) or not entries:
        raise ValueError("selection must be {\"entries\": [...]} with >= 1 entry")
    seen_names = set()
    seen_sources = set()
    for e in entries:
        name = e.get("name", "")
        src = e.get("source", "")
        if not NAME_RE.match(name):
            raise ValueError(f"invalid curated name {name!r} (use [a-z0-9_]+)")
        if not src or "/" in src or "\\" in src:
            raise ValueError(f"invalid source shot {src!r}")
        if name in seen_names:
            raise ValueError(f"duplicate curated name {name}")
        if src in seen_sources:
            raise ValueError(f"duplicate source shot {src}")
        seen_names.add(name)
        seen_sources.add(src)
    return entries


def package_bundle(out_dir, bundle_dir, selection_path, plan_log=None, plans_dir=None,
                   golden_dir=None) -> dict:
    out_dir = Path(out_dir)
    bundle = Path(bundle_dir)
    shots_dir = out_dir / "shots"
    source_shots = sorted(shots_dir.glob("*.png"), key=shot_key)
    if not source_shots:
        raise ValueError(f"no raw shots under {shots_dir}")
    entries = load_curation(selection_path)
    by_name = {p.name: p for p in source_shots}
    for e in entries:
        if e["source"] not in by_name:
            raise ValueError(f"selection references missing source shot: {e['source']}")

    golden = None
    if golden_dir:
        try:
            golden = GoldenRefs(golden_dir)
        except Exception as exc:
            raise ValueError(f"golden-dir requested but unusable: {exc}")

    bundle.mkdir(parents=True, exist_ok=True)
    (bundle / "shots").mkdir(parents=True, exist_ok=True)
    files = {}

    def write_file(rel, data: bytes):
        p = bundle / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        files[rel] = {"bytes": len(data), "sha256": sha256_bytes(data)}

    # --- raw shot inventory (all shots, hashes + stats + best golden) --------
    all_shots = []
    for p in source_shots:
        b = p.read_bytes()
        luma, nb = image_stats(p)
        best = None
        if golden is not None:
            top, luma_g, nb_g = golden.classify(p, top=1)
            luma, nb = luma_g, nb_g
            best = top[0]
        all_shots.append({"shot": p.name, "bytes": len(b), "sha256": sha256_bytes(b),
                          "mean_luma": luma, "nonblack_ratio": nb,
                          "best_ref": best["ref"] if best else None,
                          "best_mad": best["mad"] if best else None})
    write_file("shots.sha256",
               "".join(f"{s['sha256']}  shots/{s['shot']}\n" for s in all_shots).encode("utf-8"))

    # --- curated shots --------------------------------------------------------
    curated = []
    for i, e in enumerate(entries, 1):
        src = by_name[e["source"]]
        b = src.read_bytes()
        if len(b) > MAX_SHOT_BYTES:
            raise ValueError(f"{src.name}: {len(b)} bytes exceeds 1 MiB limit")
        w, h = png_info(b)
        sha = sha256_bytes(b)
        rel_b64 = f"shots/{e['name']}.png.b64"
        rel_sha = f"shots/{e['name']}.png.sha256"
        b64 = base64.encodebytes(b)
        write_file(rel_b64, b64)
        write_file(rel_sha, f"{sha}  {e['name']}.png\n".encode("utf-8"))
        luma, nb = image_stats(src)
        top = None
        if golden is not None:
            top, luma_g, nb_g = golden.classify(src, top=4)
            luma, nb = luma_g, nb_g
        curated.append({
            "index": i,
            "name": e["name"],
            "file": rel_b64,
            "sha256_file": rel_sha,
            "sha256": sha,
            "bytes": len(b),
            "width": w,
            "height": h,
            "mean_luma": luma,
            "nonblack_ratio": nb,
            "source_shot": src.name,
            "category": e.get("category", ""),
            "state": e.get("state", ""),
            "note": e.get("note", ""),
            "golden_top": top,
            "golden_best": top[0] if top else None,
        })

    # --- trace / plan log / env / config / plans ------------------------------
    trace_path = out_dir / "trace.jsonl"
    trace_raw = trace_path.read_bytes() if trace_path.exists() else b""
    trace_lf = lf_bytes(trace_raw)
    write_file("trace.jsonl", trace_lf)
    trace_recs = []
    counts = {}
    if trace_lf:
        for line in trace_lf.decode("utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            trace_recs.append(r)
            t = r.get("type", "?")
            counts[t] = counts.get(t, 0) + 1

    pl_info = None
    if plan_log and Path(plan_log).exists():
        pl_raw = Path(plan_log).read_bytes()
        pl_lf = lf_bytes(pl_raw)
        write_file("plan_log.jsonl", pl_lf)
        pl_info = {
            "raw_bytes": len(pl_raw), "raw_sha256": sha256_bytes(pl_raw),
            "lf_bytes": len(pl_lf), "lf_sha256": sha256_bytes(pl_lf),
            "records": len([l for l in pl_lf.split(b"\n") if l.strip()]),
        }

    env = {}
    env_path = out_dir / "env.json"
    if env_path.exists():
        env_raw = env_path.read_bytes()
        env = json.loads(env_raw.decode("utf-8"))
        write_file("env.json", lf_bytes(env_raw))
    rc_path = out_dir / "run_config.json"
    if rc_path.exists():
        write_file("run_config.json", lf_bytes(rc_path.read_bytes()))

    plans_meta = None
    if plans_dir:
        plan_files = sorted(Path(plans_dir).glob("plan*.json"),
                            key=lambda p: (p.stat().st_mtime, p.name))
        if plan_files:
            merged = []
            for order, pf in enumerate(plan_files, 1):
                merged.append({"order": order, "file": pf.name,
                               "steps": json.loads(pf.read_text(encoding="utf-8-sig"))})
            doc = {"schema": "p49_agent53.plans/1", "count": len(merged),
                   "steps_total": sum(len(m["steps"]) for m in merged), "plans": merged}
            write_file("plans.json", encode_json(doc))
            plans_meta = {"count": len(merged), "steps_total": doc["steps_total"]}

    env_keys = ("captured_utc", "host", "windows", "python", "user", "session_id",
                "screen", "exe", "exe_sha256", "exe_bytes", "game_args", "input_mode",
                "trace_schema", "max_shot_bytes")
    run_env = {k: env.get(k) for k in env_keys if k in env}
    run = {
        "agent": 53,
        "task": "p49",
        "role": "helper",
        "env": run_env,
        "source_trace": {
            "raw_bytes": len(trace_raw), "raw_sha256": sha256_bytes(trace_raw),
            "lf_bytes": len(trace_lf), "lf_sha256": sha256_bytes(trace_lf),
            "records": len(trace_recs), "record_types": counts,
            "first_ts_utc": trace_recs[0].get("ts_utc") if trace_recs else None,
            "last_ts_utc": trace_recs[-1].get("ts_utc") if trace_recs else None,
        },
        "plan_log": pl_info,
        "plans": plans_meta,
        "shots_total": len(all_shots),
        "shots_total_bytes": sum(s["bytes"] for s in all_shots),
        "shots_max_bytes": max(s["bytes"] for s in all_shots),
        "curated_count": len(curated),
    }
    selection_raw = Path(selection_path).read_bytes()
    manifest = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "task": "p49",
        "agent": 53,
        "role": "helper",
        "golden_refs": {
            "source": "origin/agent-6/p02 analysis/rev/captures/shots/*.png (32 golden 960x540 frames)",
            "count": len(golden.names) if golden else 0,
            "signature": "32x18 block-mean luma, MAD/255",
            "names": golden.names if golden else None,
        },
        "selection": {"file": "tools/rev/capture/p49_agent53_curation.json",
                      "sha256": sha256_bytes(selection_raw),
                      "entries": len(entries)},
        "run": run,
        "curated": curated,
        "all_shots": all_shots,
        "files": dict(sorted(files.items())),
    }
    write_file("manifest.json", encode_json(manifest))
    return manifest


def verify_bundle(bundle_dir, min_curated=6) -> list:
    bundle = Path(bundle_dir)
    errs = []
    mpath = bundle / "manifest.json"
    if not mpath.exists():
        return [f"missing {mpath}"]
    try:
        m = json.loads(mpath.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"manifest parse error: {exc}"]
    if m.get("schema") != SCHEMA:
        errs.append(f"unexpected schema {m.get('schema')!r}")
    for p in bundle.rglob("*"):
        if p.is_file() and p.suffix.lower() in FORBIDDEN_SUFFIXES:
            errs.append(f"forbidden raw asset in bundle: {p.relative_to(bundle)}")

    curated = m.get("curated", [])
    if len(curated) < min_curated:
        errs.append(f"only {len(curated)} curated shots (< {min_curated})")
    all_shots = {s["shot"]: s for s in m.get("all_shots", [])}
    names = set()
    sources = set()
    for c in curated:
        nm = c.get("name", "?")
        if nm in names:
            errs.append(f"duplicate curated name {nm}")
        names.add(nm)
        if c.get("source_shot") in sources:
            errs.append(f"duplicate curated source {c.get('source_shot')}")
        sources.add(c.get("source_shot"))
        bp = bundle / c["file"]
        sp = bundle / c["sha256_file"]
        if not bp.exists():
            errs.append(f"missing {c['file']}")
            continue
        try:
            b = base64.b64decode(bp.read_bytes(), validate=False)
        except Exception as exc:
            errs.append(f"{c['file']}: b64 decode failed: {exc}")
            continue
        if len(b) > MAX_SHOT_BYTES:
            errs.append(f"{c['file']}: decoded {len(b)} bytes > 1 MiB")
        if len(b) != c.get("bytes"):
            errs.append(f"{c['file']}: bytes {len(b)} != manifest {c.get('bytes')}")
        if sha256_bytes(b) != c.get("sha256"):
            errs.append(f"{c['file']}: sha256 mismatch")
        try:
            w, h = png_info(b)
            if (w, h) != (c.get("width"), c.get("height")):
                errs.append(f"{c['file']}: dims {(w, h)} != manifest {(c.get('width'), c.get('height'))}")
        except Exception as exc:
            errs.append(f"{c['file']}: {exc}")
        if not sp.exists():
            errs.append(f"missing {c['sha256_file']}")
        else:
            want = f"{c['sha256']}  {nm}.png\n".encode("utf-8")
            if sp.read_bytes() != want:
                errs.append(f"{c['sha256_file']}: sidecar content mismatch")
        src = all_shots.get(c.get("source_shot"))
        if src is None:
            errs.append(f"{nm}: source shot {c.get('source_shot')} missing from all_shots")
        else:
            if src["sha256"] != c.get("sha256") or src["bytes"] != c.get("bytes"):
                errs.append(f"{nm}: source shot hash/bytes mismatch")
        fh = m.get("files", {}).get(c["file"])
        raw_b64 = bp.read_bytes()
        if not fh or fh["sha256"] != sha256_bytes(raw_b64) or fh["bytes"] != len(raw_b64):
            errs.append(f"{nm}: files digest mismatch for {c['file']}")

    # files digest table
    listed = set()
    for rel, info in m.get("files", {}).items():
        p = bundle / rel
        listed.add(rel)
        if not p.exists():
            errs.append(f"files: missing {rel}")
            continue
        d = p.read_bytes()
        if len(d) != info["bytes"] or sha256_bytes(d) != info["sha256"]:
            errs.append(f"files: digest mismatch {rel}")
    for p in (bundle / "shots").glob("*") if (bundle / "shots").is_dir() else []:
        rel = f"shots/{p.name}"
        if p.is_file() and rel not in listed:
            errs.append(f"unlisted bundle shot file {rel}")
    for rel in ("trace.jsonl", "plan_log.jsonl"):
        p = bundle / rel
        if p.exists():
            if rel not in listed:
                errs.append(f"{rel} not listed in files")
            if b"\r" in p.read_bytes():
                errs.append(f"{rel} contains CR bytes")

    # trace checks
    tr = m.get("run", {}).get("source_trace", {})
    tp = bundle / "trace.jsonl"
    if not tp.exists():
        errs.append("missing trace.jsonl")
    else:
        tb = tp.read_bytes()
        if sha256_bytes(tb) != tr.get("lf_sha256") or len(tb) != tr.get("lf_bytes"):
            errs.append("trace.jsonl LF digest mismatch vs manifest.run.source_trace")
        lines = [l for l in tb.split(b"\n") if l.strip()]
        if len(lines) != tr.get("records"):
            errs.append(f"trace.jsonl records {len(lines)} != manifest {tr.get('records')}")

    # shots.sha256
    ss = bundle / "shots.sha256"
    if not ss.exists():
        errs.append("missing shots.sha256")
    else:
        lines = [l for l in ss.read_text(encoding="utf-8").splitlines() if l.strip()]
        if len(lines) != len(all_shots):
            errs.append(f"shots.sha256 has {len(lines)} lines != {len(all_shots)} all_shots")
        for line in lines:
            parts = line.split("  ", 1)
            if len(parts) != 2 or parts[1].split("/")[-1] not in all_shots or \
                    all_shots[parts[1].split("/")[-1]]["sha256"] != parts[0]:
                errs.append(f"shots.sha256 line mismatch: {line[:80]}")
                break
    return errs


# ---------------------------------------------------------------------------
# self-test
# ---------------------------------------------------------------------------
def _tiny_png(w, h, rgb):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))

    def chunk(typ, data):
        return struct.pack(">I", len(data)) + typ + data + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def self_test():
    with tempfile.TemporaryDirectory(prefix="p49a53_pkg_") as td:
        root = Path(td)
        out = root / "out"
        (out / "shots").mkdir(parents=True)
        (out / "shots" / "001_a.png").write_bytes(_tiny_png(16, 9, (10, 20, 30)))
        (out / "shots" / "002_b.png").write_bytes(_tiny_png(16, 9, (200, 100, 50)))
        (out / "shots" / "003_c.png").write_bytes(_tiny_png(16, 9, (255, 255, 255)))
        trace = [{"seq": i, "type": "shot" if i % 2 else "ctl_step",
                  "ts_utc": f"2026-12-30T00:00:0{i}Z"} for i in range(1, 5)]
        (out / "trace.jsonl").write_bytes(("\r\n".join(json.dumps(r) for r in trace) + "\r\n").encode())
        (out / "env.json").write_bytes((json.dumps({"captured_utc": "2026-12-30T00:00:00Z", "exe_sha256": "abc",
                                                    "host": "test"}) + "\r\n").encode())
        (out / "run_config.json").write_bytes(b"{\"mode\":\"Interactive\"}\r\n")
        plog = root / "plan_log.jsonl"
        plog.write_bytes(b'{"step":{"op":"sleep"},"result":{"ok":true}}\r\n')
        pdir = root / "plans"
        pdir.mkdir()
        (pdir / "plan1.json").write_text('[{"op":"sleep","ms":1}]', encoding="utf-8")
        (pdir / "plan2.json").write_text('[{"op":"exit"}]', encoding="utf-8")
        sel = root / "curation.json"
        sel.write_text(json.dumps({"entries": [
            {"name": "01_a", "source": "001_a.png", "category": "t", "state": "state A"},
            {"name": "02_c", "source": "003_c.png", "category": "t", "state": "state C"}]}), encoding="utf-8")
        bundle = root / "bundle"
        m = package_bundle(out, bundle, sel, plan_log=plog, plans_dir=pdir)
        assert m["run"]["shots_total"] == 3 and m["run"]["curated_count"] == 2, m["run"]
        assert m["run"]["source_trace"]["records"] == 4
        assert m["run"]["plans"] == {"count": 2, "steps_total": 2}
        assert not any(p.suffix == ".png" for p in bundle.rglob("*"))
        errs = verify_bundle(bundle, min_curated=2)
        assert not errs, errs

        # tamper detection: corrupt b64 payload byte -> verify must fail
        bp = bundle / "shots" / "01_a.png.b64"
        orig = bp.read_bytes()
        mutated = bytearray(orig)
        idx = 40 if mutated[40:41] not in b"\r\n" else 41
        mutated[idx] = ord("B") if mutated[idx] != ord("B") else ord("C")
        bp.write_bytes(bytes(mutated))
        e1 = verify_bundle(bundle, min_curated=2)
        assert e1 and any("sha256 mismatch" in x or "bytes" in x or "dims" in x or "PNG" in x
                          or "digest mismatch" in x for x in e1), e1
        bp.write_bytes(orig)
        assert not verify_bundle(bundle, min_curated=2)

        # missing source shot must fail packaging
        bad = root / "bad.json"
        bad.write_text(json.dumps({"entries": [{"name": "x", "source": "nope.png"}]}), encoding="utf-8")
        try:
            package_bundle(out, root / "b2", bad)
            raise AssertionError("missing source should fail")
        except ValueError as exc:
            assert "missing source shot" in str(exc)

        print(f"SELFTEST PASS p49_agent53_package.py curated=2 all_shots=3 files={len(m['files'])}")
        return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="p49 agent-53 text evidence bundler/verifier")
    ap.add_argument("--out-dir", help="p02 capture out dir (shots/, trace.jsonl, env.json)")
    ap.add_argument("--plan-log", help="agent-53 plan_log.jsonl")
    ap.add_argument("--plans-dir", help="dir with incremental plan*.json files")
    ap.add_argument("--golden-dir", help="dir with 32 p02 golden PNGs (package-time classification only)")
    ap.add_argument("--selection", default=str(DEFAULT_SELECTION), help="curation JSON")
    ap.add_argument("--bundle", help="target bundle dir")
    ap.add_argument("--verify", metavar="BUNDLE", help="verify an existing bundle")
    ap.add_argument("--min-curated", type=int, default=6)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if a.verify:
        errs = verify_bundle(a.verify, min_curated=a.min_curated)
        if errs:
            for e in errs:
                print("FAIL:", e)
            print(f"VERIFY FAIL {a.verify}: {len(errs)} error(s)")
            return 1
        m = json.loads((Path(a.verify) / "manifest.json").read_text(encoding="utf-8"))
        print(f"VERIFY PASS {a.verify}: curated={len(m['curated'])} all_shots={len(m['all_shots'])} "
              f"max_shot_bytes={m['run']['shots_max_bytes']} trace_records={m['run']['source_trace']['records']}")
        return 0
    if not (a.out_dir and a.bundle):
        ap.error("--out-dir and --bundle are required (or use --verify / --self-test)")
    m = package_bundle(a.out_dir, a.bundle, a.selection, plan_log=a.plan_log,
                       plans_dir=a.plans_dir, golden_dir=a.golden_dir)
    errs = verify_bundle(a.bundle)
    if errs:
        for e in errs:
            print("FAIL:", e)
        return 1
    b64_total = sum(v["bytes"] for k, v in m["files"].items() if k.endswith(".b64"))
    print(f"PACKAGE PASS {a.bundle}: curated={len(m['curated'])} all_shots={m['run']['shots_total']} "
          f"raw_total={m['run']['shots_total_bytes']} b64_bytes={b64_total} "
          f"max_shot_bytes={m['run']['shots_max_bytes']} trace_records={m['run']['source_trace']['records']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
