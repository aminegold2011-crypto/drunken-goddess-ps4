#!/usr/bin/env python3
"""agent-26 (helper p49): independent stdlib verifier for the committed text-only
bundle analysis/rev/captures/p49_agent26/.

It does not import the capture driver or the packer.  It re-decodes every
base64 PNG itself, validates PNG chunk CRCs and zlib image data, recomputes the
4x4 block-luma signature against the 32 embedded p02 golden reference
signatures, and cross-checks the trace, hashes, sizes, dimensions and curation
counts.

Usage
-----
  python tools/rev/capture/p49_agent26_verify.py --bundle analysis/rev/captures/p49_agent26
  python tools/rev/capture/p49_agent26_verify.py --bundle <dir> --write-verification
  python tools/rev/capture/p49_agent26_verify.py --bundle <dir> --extract <out_dir>
  python tools/rev/capture/p49_agent26_verify.py --self-test
"""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import struct
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path

MAX_SHOT_BYTES = 1048576
SIG_BLOCK = 4
SIG_DIFF_LUMA = 12
PNG_SIG = b"\x89PNG\r\n\x1a\n"
FORBIDDEN_SUFFIXES = (
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".sav", ".exe", ".dll",
    ".pdb", ".pak", ".ucas", ".utoc", ".wav", ".ogg", ".mp3", ".mp4", ".zip",
    ".7z", ".rar", ".tar", ".gz", ".ttf", ".otf", ".wem", ".bnk",
)
REQUIRED_STATES = (
    "title_main_menu_continue_lit",
    "post_round_pause_menu",
    "ingame_settings_general",
    "ingame_settings_language",
    "deception_cards",
    "to_title_confirm",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def decode_png_strict(data: bytes) -> tuple[int, int, bytes]:
    """Decode an 8-bit non-interlaced RGB/RGBA PNG, checking every chunk CRC."""
    if data[:8] != PNG_SIG:
        raise ValueError("bad PNG signature")
    pos = 8
    w = h = ct = None
    idat = bytearray()
    seen_iend = False
    first = True
    while pos < len(data):
        if pos + 12 > len(data):
            raise ValueError("truncated chunk header")
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        if len(body) != ln or pos + 12 + ln > len(data):
            raise ValueError("truncated chunk body")
        crc = struct.unpack(">I", data[pos + 8 + ln:pos + 12 + ln])[0]
        if zlib.crc32(typ + body) & 0xFFFFFFFF != crc:
            raise ValueError(f"bad CRC on chunk {typ!r}")
        pos += 12 + ln
        if first and typ != b"IHDR":
            raise ValueError("first chunk is not IHDR")
        first = False
        if typ == b"IHDR":
            if ln != 13:
                raise ValueError("bad IHDR length")
            w, h, bd, ct, cm, fm, im = struct.unpack(">IIBBBBB", body)
            if bd != 8 or cm != 0 or fm != 0 or im != 0 or ct not in (2, 6):
                raise ValueError(f"unsupported PNG format bd={bd} ct={ct} im={im}")
            if w != 960 or h != 540:
                raise ValueError(f"unexpected dimensions {w}x{h}")
        elif typ == b"IDAT":
            idat += body
        elif typ == b"IEND":
            if ln != 0:
                raise ValueError("non-empty IEND")
            seen_iend = True
            break
    if not seen_iend:
        raise ValueError("missing IEND")
    if pos != len(data):
        raise ValueError(f"{len(data) - pos} trailing bytes after IEND")
    if w is None or not idat:
        raise ValueError("missing IHDR/IDAT")
    raw = zlib.decompress(bytes(idat))
    bpp = 3 if ct == 2 else 4
    stride = w * bpp
    if len(raw) != h * (stride + 1):
        raise ValueError(f"bad decompressed size {len(raw)} != {h * (stride + 1)}")
    out = bytearray(w * h * 3)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        elif f != 0:
            raise ValueError(f"bad filter type {f}")
        prev = line
        if bpp == 3:
            out[y * w * 3:(y + 1) * w * 3] = line
        else:
            base = y * w * 3
            for x in range(w):
                o = x * 4
                out[base + x * 3] = line[o]
                out[base + x * 3 + 1] = line[o + 1]
                out[base + x * 3 + 2] = line[o + 2]
    return w, h, bytes(out)


def block_sig(rgb: bytes, w: int, h: int, bs: int = SIG_BLOCK) -> list[int]:
    bw, bh = w // bs, h // bs
    sig = [0] * (bw * bh)
    inv = 1.0 / (bs * bs)
    row = w * 3
    for by in range(bh):
        y0 = by * bs
        idx = by * bw
        for bx in range(bw):
            base = y0 * row + bx * bs * 3
            r = g = b = 0
            for dy in range(bs):
                o = base + dy * row
                for dx in range(bs):
                    q = o + dx * 3
                    r += rgb[q]
                    g += rgb[q + 1]
                    b += rgb[q + 2]
            sig[idx + bx] = int((0.299 * r + 0.587 * g + 0.114 * b) * inv)
    return sig


def sig_diff(a: list[int], b: list[int]) -> float:
    if len(a) != len(b) or not a:
        return 1.0
    changed = 0
    for x, y in zip(a, b):
        if abs(x - y) > SIG_DIFF_LUMA:
            changed += 1
    return changed / len(a)


def load_refs(bundle: Path) -> dict[str, list[int]]:
    obj = json.loads((bundle / "golden_refs_p02_4x4.json").read_text(encoding="utf-8"))
    out = {}
    for name, rec in obj["refs"].items():
        raw = zlib.decompress(base64.b64decode(rec["sig_zlib_b64"]))
        bw, bh = rec["sig_blocks"]
        if len(raw) != bw * bh:
            raise ValueError(f"ref {name}: sig length {len(raw)} != {bw}x{bh}")
        if hashlib.sha256(raw).hexdigest() != rec["sig_sha256"]:
            raise ValueError(f"ref {name}: sig sha mismatch")
        out[name] = list(raw)
    return out


def decode_b64_file(path: Path) -> bytes:
    txt = path.read_text(encoding="ascii")
    if "\r" in txt:
        raise ValueError(f"{path.name}: CRLF not allowed")
    if not txt.endswith("\n"):
        raise ValueError(f"{path.name}: missing trailing newline")
    lines = txt.split("\n")[:-1]
    if not lines:
        raise ValueError(f"{path.name}: empty")
    for i, line in enumerate(lines):
        if len(line) > 76:
            raise ValueError(f"{path.name}: line {i + 1} exceeds 76 cols")
        if i < len(lines) - 1 and len(line) != 76:
            raise ValueError(f"{path.name}: line {i + 1} not 76 cols")
    try:
        return base64.b64decode("".join(lines).encode("ascii"), validate=True)
    except binascii.Error as e:
        raise ValueError(f"{path.name}: invalid base64: {e}") from e


def verify_bundle(bundle: Path, extract_dir: Path | None = None) -> dict:
    checks: list[dict] = []
    errors: list[str] = []

    def check(name: str, ok: bool, detail: str) -> bool:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            errors.append(f"{name}: {detail}")
        return bool(ok)

    manifest_path = bundle / "manifest.json"
    if not check("manifest_present", manifest_path.exists(), str(manifest_path)):
        return {"schema": "dgps4.agent26.p49_verification/1", "generated_utc": utc_now(),
                "bundle": str(bundle), "ok": False, "checks": checks, "errors": errors}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    check("manifest_schema", manifest.get("schema") == "dgps4.agent26.p49_bundle/1",
          str(manifest.get("schema")))

    # file inventory: no raw/binary assets in the bundle
    all_files = sorted(p for p in bundle.rglob("*") if p.is_file())
    bad = [str(p.relative_to(bundle)) for p in all_files
           if p.name.lower().endswith(FORBIDDEN_SUFFIXES)]
    check("no_raw_or_binary_assets", not bad, "forbidden=" + ",".join(bad) if bad else f"files={len(all_files)}")
    allowed_ext = (".b64", ".sha256", ".json", ".jsonl", ".md")
    bad_ext = [str(p.relative_to(bundle)) for p in all_files
               if not p.name.lower().endswith(allowed_ext)]
    check("bundle_extensions_text_only", not bad_ext, "unexpected=" + ",".join(bad_ext) if bad_ext else "ok")

    # trace checks
    trace_path = bundle / "trace.jsonl"
    trace_records = []
    if check("trace_present", trace_path.exists(), "trace.jsonl"):
        raw_trace = trace_path.read_bytes()
        check("trace_sha256", sha256_bytes(raw_trace) == manifest["trace"]["sha256"],
              f"sha256={sha256_bytes(raw_trace)[:16]}...")
        trace_records = [json.loads(line) for line in raw_trace.decode("utf-8").splitlines() if line.strip()]
        check("trace_records_count", len(trace_records) == manifest["trace"]["records"],
              f"actual={len(trace_records)} manifest={manifest['trace']['records']}")
        seqs = [r.get("seq") for r in trace_records]
        n = len(seqs)
        contig = seqs == list(range(seqs[0], seqs[0] + n)) if seqs and all(isinstance(s, int) for s in seqs) else False
        check("trace_seq_contiguous", contig, f"first={seqs[0] if seqs else None} last={seqs[-1] if seqs else None} n={n}")
        sessions = [r for r in trace_records if r.get("type") == "session_start"]
        check("trace_session_start", len(sessions) >= 1, f"count={len(sessions)}")
        if sessions:
            check("trace_session_exe_sha",
                  all(s.get("exe_sha256") == manifest["constants"]["exe_sha256"] for s in sessions),
                  ",".join(sorted({str(s.get("exe_sha256")) for s in sessions})))
            check("trace_session_mode_interactive",
                  any(s.get("mode") == "interactive" for s in sessions),
                  ",".join(sorted({str(s.get("mode")) for s in sessions})))
        inputs = [r for r in trace_records if r.get("type") == "input"]
        modes = sorted({r.get("mode") for r in inputs})
        check("trace_inputs_sendinput_only", bool(inputs) and modes == ["sendinput"], f"inputs={len(inputs)} modes={modes}")
        hwnds = {r.get("hwnd") for r in inputs}
        check("trace_inputs_have_hwnd", all(isinstance(h, int) and h > 0 for h in hwnds), f"hwnds={sorted(hwnds)}")
        shot_recs = [r for r in trace_records if r.get("type") == "screenshot"]
        check("trace_has_screenshots", len(shot_recs) >= len(manifest["shots"]),
              f"trace_shots={len(shot_recs)} curated={len(manifest['shots'])}")
        all_inputs_sendinput = True
    else:
        shot_recs = []

    # golden refs
    refs = {}
    refs_path = bundle / "golden_refs_p02_4x4.json"
    if check("golden_refs_present", refs_path.exists(), "golden_refs_p02_4x4.json"):
        refs_obj = json.loads(refs_path.read_text(encoding="utf-8"))
        check("golden_refs_count", refs_obj.get("count") == 32 and len(refs_obj.get("refs", {})) == 32,
              f"count={refs_obj.get('count')} refs={len(refs_obj.get('refs', {}))}")
        check("golden_refs_sha256", sha256_bytes(refs_path.read_bytes()) == manifest["golden_refs"]["sha256"],
              refs_path.name)
        try:
            refs = load_refs(bundle)
            check("golden_refs_sigs_valid", len(refs) == 32, f"valid={len(refs)}")
        except Exception as e:  # noqa: BLE001
            check("golden_refs_sigs_valid", False, f"{type(e).__name__}: {e}")

    # per-shot verification
    shots_dir = bundle / "shots"
    shots = manifest.get("shots", [])
    shot_reports = []
    seen_sha = set()
    seen_names = set()
    verified_frames = 0
    for s in shots:
        name = s["name"]
        ok_name = name not in seen_names
        seen_names.add(name)
        b64_path = bundle / s["b64_file"]
        sha_path = bundle / s["sha_file"]
        errs_here: list[str] = []
        png = None
        if not ok_name:
            errs_here.append("duplicate name")
        if not b64_path.exists():
            errs_here.append("missing b64")
        if not sha_path.exists():
            errs_here.append("missing sha256 file")
        if not errs_here:
            try:
                png = decode_b64_file(b64_path)
            except Exception as e:  # noqa: BLE001
                errs_here.append(f"b64: {e}")
        if png is not None:
            sha = sha256_bytes(png)
            sha_txt = sha_path.read_text(encoding="ascii")
            if sha_txt != f"{sha}  {s['png_name']}\n":
                errs_here.append(f"sha file mismatch: {sha_txt!r}")
            if sha != s["sha256"]:
                errs_here.append("sha != manifest")
            if len(png) != s["bytes"]:
                errs_here.append(f"bytes {len(png)} != manifest {s['bytes']}")
            if len(png) > MAX_SHOT_BYTES:
                errs_here.append(f"{len(png)} > 1 MiB")
            if sha in seen_sha:
                errs_here.append("duplicate frame sha256")
            seen_sha.add(sha)
            tr = [r for r in shot_recs if r.get("png_sha256") == sha]
            if not tr:
                errs_here.append(f"no trace screenshot record with png_sha256={sha[:12]}")
            elif not any(r.get("tag") == s.get("trace_tag") for r in tr):
                errs_here.append(f"trace tag {s.get('trace_tag')!r} not found among {len(tr)} records")
            try:
                w, h, rgb = decode_png_strict(png)
                if (w, h) != (960, 540):
                    errs_here.append(f"dims {w}x{h}")
                if refs:
                    sig = block_sig(rgb, w, h)
                    ranked = sorted(((ref, sig_diff(sig, rsig)) for ref, rsig in refs.items()),
                                    key=lambda kv: (kv[1], kv[0]))
                    nearest, score = ranked[0]
                    score = round(score, 6)
                    if nearest != s["nearest"]:
                        errs_here.append(f"recomputed nearest {nearest} != manifest {s['nearest']}")
                    if abs(score - s["nearest_score"]) > 1e-9:
                        errs_here.append(f"recomputed score {score} != manifest {s['nearest_score']}")
                    top = s.get("top5") or []
                    if top and (top[0]["ref"] != nearest or abs(top[0]["score"] - score) > 1e-9):
                        errs_here.append("top5[0] inconsistent with recomputed nearest")
                    if s.get("match") is True:
                        if s.get("golden_reference") != nearest:
                            errs_here.append(f"match=True but golden_reference={s.get('golden_reference')} != nearest {nearest}")
                    if extract_dir is not None:
                        extract_dir.mkdir(parents=True, exist_ok=True)
                        (extract_dir / s["png_name"]).write_bytes(png)
                    verified_frames += 1
                else:
                    errs_here.append("no golden refs")
            except Exception as e:  # noqa: BLE001
                errs_here.append(f"png: {type(e).__name__}: {e}")
        check_ok = not errs_here
        if not check_ok:
            errors.append(f"shot {name}: " + "; ".join(errs_here))
        shot_reports.append({"name": name, "ok": check_ok, "errors": errs_here,
                             "nearest": s.get("nearest"), "nearest_score": s.get("nearest_score"),
                             "match": s.get("match"), "segments": s.get("segment")})
        if not check_ok:
            checks.append({"check": f"shot[{name}]", "ok": False, "detail": "; ".join(errs_here)})
    check("all_shots_verified", all(r["ok"] for r in shot_reports) and verified_frames == len(shots),
          f"verified={verified_frames}/{len(shots)}")
    check("curated_count_ge_6", len(shots) >= 6, f"curated={len(shots)}")
    states = sorted({s["state"] for s in shots})
    check("distinct_states_ge_6", len(states) >= 6, f"states={len(states)}")
    check("distinct_frames", len(seen_sha) == len(shots), f"distinct={len(seen_sha)}/{len(shots)}")
    check("manifest_counts_consistent",
          manifest.get("curated_count") == len(shots)
          and manifest.get("distinct_frame_sha256") == len(shots)
          and manifest.get("max_shot_bytes") == max((s["bytes"] for s in shots), default=0)
          and manifest.get("total_png_bytes") == sum(s["bytes"] for s in shots),
          f"curated_count={manifest.get('curated_count')}")
    missing_states = [st for st in REQUIRED_STATES if st not in states]
    check("required_states_covered", not missing_states,
          "missing=" + ",".join(missing_states) if missing_states else f"states={len(states)}")

    # companion text artifacts
    for fname, key in (("driver_log.jsonl", "driver_log"), ("driver_state.json", "driver_state")):
        p = bundle / fname
        if check(f"{key}_present", p.exists(), fname):
            want = manifest.get(key, {}).get("sha256")
            check(f"{key}_sha256", sha256_bytes(p.read_bytes()) == want, f"sha256={sha256_bytes(p.read_bytes())[:16]}...")
    if (bundle / "driver_state.json").exists():
        st = json.loads((bundle / "driver_state.json").read_text(encoding="utf-8"))
        check("driver_state_curated_matches_manifest", len(st.get("curated", [])) == len(shots),
              f"state_curated={len(st.get('curated', []))} manifest={len(shots)}")
        check("driver_state_status_ok", st.get("status") == "ok", f"status={st.get('status')} error={st.get('error')}")

    result = {
        "schema": "dgps4.agent26.p49_verification/1",
        "generated_utc": utc_now(),
        "bundle": str(bundle),
        "ok": not errors,
        "manifest_sha256": sha256_bytes(manifest_path.read_bytes()),
        "curated_count": len(shots),
        "distinct_states": len(states),
        "distinct_frame_sha256": len(seen_sha),
        "max_shot_bytes": max((s["bytes"] for s in shots), default=0),
        "total_png_bytes": sum(s["bytes"] for s in shots),
        "states": states,
        "errors": errors,
        "shots": shot_reports,
        "checks": checks,
    }
    return result


def self_test() -> int:
    # roundtrip a synthetic 960x540 RGB PNG with two distinct frames through the
    # strict decoder + 4x4 signature, and confirm tamper detection on CRC.
    def make_png(rgb: bytes, w: int, h: int) -> bytes:
        raw = bytearray()
        for y in range(h):
            raw.append(0)
            raw += rgb[y * w * 3:(y + 1) * w * 3]

        def chunk(tag: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
        return PNG_SIG + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")

    w, h = 960, 540
    rgb = bytearray(w * h * 3)
    for y in range(h):
        for x in range(w):
            o = (y * w + x) * 3
            rgb[o] = (x + y) & 255
            rgb[o + 1] = (x * 3) & 255
            rgb[o + 2] = (y * 2) & 255
    png = make_png(bytes(rgb), w, h)
    w2, h2, rgb2 = decode_png_strict(png)
    assert (w2, h2) == (w, h) and rgb2 == bytes(rgb)
    sig = block_sig(rgb2, w, h)
    assert len(sig) == 240 * 135 and sig_diff(sig, sig) == 0.0
    # CRC tamper detection
    bad = bytearray(png)
    bad[40] ^= 0xFF
    try:
        decode_png_strict(bytes(bad))
        raise AssertionError("tampered CRC was accepted")
    except ValueError:
        pass
    # base64 line-width rules
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "x.png.b64"
        s = base64.b64encode(png).decode("ascii")
        p.write_text("\n".join(s[i:i + 76] for i in range(0, len(s), 76)) + "\n", encoding="ascii", newline="\n")
        assert decode_b64_file(p) == png
    print(json.dumps({"self_test": "ok", "sig_blocks": len(sig), "png_bytes": len(png)}))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="independent verifier for agent-26 p49 text-only bundle")
    ap.add_argument("--bundle", help="bundle directory")
    ap.add_argument("--write-verification", action="store_true", help="write verification.json into bundle")
    ap.add_argument("--extract", help="optional directory to materialize decoded PNGs into (outside repo)")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if not args.bundle:
        ap.error("--bundle is required")
    bundle = Path(args.bundle).resolve()
    res = verify_bundle(bundle, Path(args.extract).resolve() if args.extract else None)
    if args.write_verification:
        (bundle / "verification.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
    summary = {k: res[k] for k in ("schema", "ok", "curated_count", "distinct_states",
                                   "distinct_frame_sha256", "max_shot_bytes", "total_png_bytes",
                                   "errors") if k in res}
    summary["checks_passed"] = sum(1 for c in res["checks"] if c["ok"])
    summary["checks_failed"] = sum(1 for c in res["checks"] if not c["ok"])
    print(json.dumps(summary, indent=1))
    if not res["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
