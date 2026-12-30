#!/usr/bin/env python3
"""Agent-35 (helper p49): text-only evidence bundle builder + offline verifier.

The delivery policy forbids committing raw ``.png`` game frames.  Like the
other p49 helper bundles, this stores each curated real BitBlt screenshot as
exact base64 text (``shots/<seq>_<stage>.png.b64`` + ``.sha256`` sidecar), the
unmodified capture ``trace.jsonl`` / driver logs, a manifest, and the
compressed 4x4 block-luma signatures of the 32 p02 golden reference PNGs so
every score can be recomputed offline without any original PNG.

Everything here is pure Python stdlib and deterministic; ``verify`` re-decodes
every base64 frame, validates PNG chunk CRCs / dimensions / 1 MiB limit /
sha256 sidecars, recomputes the 4x4 block-luma signature, re-scores all 32
golden refs, checks the declared match threshold, cross-checks the capture
trace screenshot record, and rejects raw binary assets in the bundle.

Usage::

    python tools/rev/capture/p49_agent35_bundle.py build --raw <out> --bundle analysis/rev/captures/p49_agent35 \
        --refs <deps/p02/analysis/rev/captures/shots> --golden <deps/p02/analysis/rev/captures/golden_manifest.json>
    python tools/rev/capture/p49_agent35_bundle.py verify --bundle analysis/rev/captures/p49_agent35
"""
from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
import json
import shutil
import struct
import sys
import zlib
from pathlib import Path

SCHEMA = "dgps4.p49_agent35_bundle/1"
SIG_BLOCK = 4
DIFF_LUMA = 12
MAX_SHOT_BYTES = 1024 * 1024
FORBIDDEN_SUFFIXES = (
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".dds", ".exe", ".dll", ".pdb",
    ".pak", ".ucas", ".utoc", ".wav", ".wem", ".ogg", ".mp3", ".mp4", ".bk2", ".usm",
    ".ttf", ".otf", ".zip", ".7z", ".rar",
)

# Calibrated match thresholds per golden reference (same as the p49 helper runs).
THRESHOLDS = {
    "162_search_bar_choose5.png": 0.15,
    "157_search_talk_c4.png": 0.10,
    "152_search_talk_d1.png": 0.15,
    "127_ingame_pause4.png": 0.12,
    "129_ingame_settings2.png": 0.12,
    "012_settings_language.png": 0.12,
    "139_title_after_save_b.png": 0.15,
    "142_continue_load3.png": 0.15,
    "149_explore_w3.png": 0.15,
    "137_to_title_dlg_b.png": 0.06,
    "144_deception_click_b.png": 0.06,
    "118_after_fade.png": 0.06,
    "121_after_level_ok2.png": 0.06,
}
DEFAULT_THRESHOLD = 0.20


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def sha256_bytes(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# PNG chunk validation + stdlib 8-bit RGB decoder + 4x4 block-luma signature.
# ---------------------------------------------------------------------------
def png_parse(blob: bytes) -> dict:
    """Validate PNG signature, chunk bounds and CRC32; return IHDR + chunk list."""
    if blob[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG (bad signature)")
    pos = 8
    chunks = []
    ihdr = None
    saw_iend = False
    while pos < len(blob):
        if pos + 12 > len(blob):
            raise ValueError("truncated PNG chunk header")
        ln = struct.unpack(">I", blob[pos:pos + 4])[0]
        typ = blob[pos + 4:pos + 8]
        if pos + 12 + ln > len(blob):
            raise ValueError("truncated PNG chunk data")
        data = blob[pos + 8:pos + 8 + ln]
        crc_stored = struct.unpack(">I", blob[pos + 8 + ln:pos + 12 + ln])[0]
        crc_calc = zlib.crc32(typ + data) & 0xFFFFFFFF
        if crc_stored != crc_calc:
            raise ValueError(f"PNG chunk {typ!r} CRC mismatch")
        chunks.append({"type": typ.decode("latin1"), "len": ln})
        if typ == b"IHDR":
            if ln != 13:
                raise ValueError("bad IHDR length")
            w, h, bd, ct, cm, fm, im = struct.unpack(">IIBBBBB", data)
            ihdr = {"width": w, "height": h, "bit_depth": bd, "color_type": ct,
                    "compression": cm, "filter": fm, "interlace": im}
        pos += 12 + ln
        if typ == b"IEND":
            saw_iend = True
            break
    if ihdr is None:
        raise ValueError("missing IHDR")
    if not saw_iend:
        raise ValueError("missing IEND")
    if pos != len(blob):
        raise ValueError("trailing bytes after IEND")
    return {"ihdr": ihdr, "chunks": chunks, "chunk_count": len(chunks)}


def png_decode_rgb8(blob: bytes) -> tuple[int, int, list[bytes]]:
    """Decode an 8-bit RGB non-interlaced PNG into rows (all 5 PNG filters)."""
    parsed = png_parse(blob)
    ihdr = parsed["ihdr"]
    if ihdr["bit_depth"] != 8 or ihdr["color_type"] != 2 or ihdr["interlace"] != 0:
        raise ValueError(f"unsupported PNG format {ihdr}")
    w, h = ihdr["width"], ihdr["height"]
    pos = 8
    idat = bytearray()
    while pos < len(blob):
        ln = struct.unpack(">I", blob[pos:pos + 4])[0]
        typ = blob[pos + 4:pos + 8]
        if typ == b"IDAT":
            idat += blob[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IEND":
            break
    stride = w * 3
    raw = zlib.decompress(bytes(idat))
    if len(raw) != (stride + 1) * h:
        raise ValueError(f"decompressed IDAT size {len(raw)} != {(stride + 1) * h}")
    rows: list[bytes] = []
    prev = bytearray(stride)
    p = 0
    for _y in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(3, stride):
                line[i] = (line[i] + line[i - 3]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - 3] if i >= 3 else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - 3] if i >= 3 else 0
                b = prev[i]
                c = prev[i - 3] if i >= 3 else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        elif f != 0:
            raise ValueError(f"bad PNG filter {f}")
        rows.append(bytes(line))
        prev = line
    return w, h, rows


def png_signature(blob: bytes) -> list[int]:
    w, h, rows = png_decode_rgb8(blob)
    bs = SIG_BLOCK
    bw, bh = w // bs, h // bs
    sig: list[int] = []
    inv = 1.0 / (bs * bs)
    for by in range(bh):
        block = rows[by * bs:(by + 1) * bs]
        for bx in range(bw):
            r = g = b = 0
            base = bx * bs * 3
            for row in block:
                for dx in range(bs):
                    o = base + dx * 3
                    r += row[o]
                    g += row[o + 1]
                    b += row[o + 2]
            sig.append(int((0.299 * r + 0.587 * g + 0.114 * b) * inv))
    return sig


def sig_diff(a: list[int], b: list[int]) -> float:
    if len(a) != len(b) or not a:
        return 1.0
    changed = sum(1 for x, y in zip(a, b) if abs(x - y) > DIFF_LUMA)
    return changed / len(a)


def encode_sig(sig: list[int]) -> str:
    return base64.b64encode(zlib.compress(bytes(sig), 9)).decode("ascii")


def decode_sig(text: str) -> list[int]:
    return list(zlib.decompress(base64.b64decode(text.encode("ascii"))))


def threshold_for(ref: str) -> float:
    return THRESHOLDS.get(ref, DEFAULT_THRESHOLD)


def load_ref_bank(refs_dir: Path) -> dict:
    refs = {}
    for p in sorted(refs_dir.glob("*.png")):
        blob = p.read_bytes()
        sig = png_signature(blob)
        refs[p.name] = {"sha256": sha256_bytes(blob), "bytes": len(blob), "sig": sig}
    return refs


def classify(sig: list[int], refs: dict) -> list[tuple[float, str]]:
    ranked = [(round(sig_diff(sig, meta["sig"]), 4), name) for name, meta in refs.items()]
    ranked.sort()
    return ranked


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def wrap76(text: str) -> str:
    return "\n".join(text[i:i + 76] for i in range(0, len(text), 76)) + "\n"


def build_bundle(raw: Path, bundle: Path, refs_dir: Path, golden_manifest: Path) -> dict:
    raw = raw.resolve()
    bundle = bundle.resolve()
    if bundle.exists():
        shutil.rmtree(bundle)
    (bundle / "shots").mkdir(parents=True)
    state = json.loads((raw / "driver_state.json").read_text(encoding="utf-8"))
    refs = load_ref_bank(refs_dir)
    if len(refs) != 32:
        raise RuntimeError(f"expected 32 golden refs in {refs_dir}, got {len(refs)}")
    golden_blob = golden_manifest.read_bytes()
    golden = json.loads(golden_blob.decode("utf-8"))
    raw_trace_by_file: dict[str, dict] = {}
    raw_trace_path = raw / "trace.jsonl"
    if raw_trace_path.exists():
        for line in raw_trace_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("type") == "screenshot" and rec.get("file"):
                raw_trace_by_file[rec["file"]] = rec

    stages = state.get("stages", {})
    curated = []
    skipped = []
    seen_sha = set()
    for name, entry in stages.items():
        ref = entry.get("golden_ref")
        if ref is None and name == "search_bar_result_missed":
            # honest no-match evidence: keep the closest live frame and score it
            # against the target golden ref even though it did not match.
            ref = "162_search_bar_choose5.png"
        if ref is None:
            continue
        raw_file = raw / entry["file"]
        if not raw_file.exists():
            skipped.append({"stage": name, "reason": "raw shot missing", "file": entry["file"]})
            continue
        blob = raw_file.read_bytes()
        sha = sha256_bytes(blob)
        if len(blob) > MAX_SHOT_BYTES:
            raise RuntimeError(f"{name}: screenshot {len(blob)} B exceeds 1 MiB")
        if sha in seen_sha:
            skipped.append({"stage": name, "reason": "duplicate frame sha256", "sha256": sha})
            continue
        seen_sha.add(sha)
        if sha != entry.get("sha256"):
            raise RuntimeError(f"{name}: raw shot sha {sha} != driver_state sha {entry.get('sha256')}")
        parsed = png_parse(blob)
        w, h = parsed["ihdr"]["width"], parsed["ihdr"]["height"]
        if (w, h) != (960, 540):
            raise RuntimeError(f"{name}: unexpected dims {(w, h)}")
        sig = png_signature(blob)
        ranked = classify(sig, refs)
        nearest, nearest_score = ranked[0][1], ranked[0][0]
        declared_score = round(sig_diff(sig, refs[ref]["sig"]), 4) if ref in refs else None
        thr = threshold_for(ref)
        match = bool(declared_score is not None and declared_score <= thr)
        decoded_name = f"{entry['trace_seq']:03d}_{name}.png"
        b64_name = decoded_name + ".b64"
        b64_text = wrap76(base64.b64encode(blob).decode("ascii"))
        (bundle / "shots" / b64_name).write_text(b64_text, encoding="utf-8", newline="\n")
        (bundle / "shots" / (decoded_name + ".sha256")).write_text(f"{sha}  {decoded_name}\n", encoding="utf-8", newline="\n")
        curated.append({
            "stage": name,
            "segment": entry.get("segment"),
            "state": entry.get("state"),
            "note": entry.get("note"),
            "golden_ref": ref,
            "threshold": thr,
            "declared_score": declared_score,
            "match": match,
            "nearest_ref": nearest,
            "nearest_score": nearest_score,
            "top5": [[n, s] for s, n in ranked[:5]],
            "trace_seq": entry["trace_seq"],
            "trace_record_seq": (raw_trace_by_file.get(entry["file"]) or {}).get("seq"),
            "raw_file": entry["file"],
            "file": f"shots/{b64_name}",
            "decoded_name": decoded_name,
            "sidecar": f"shots/{decoded_name}.sha256",
            "b64_sha256": sha256_bytes(b64_text.encode("utf-8")),
            "bytes": len(blob),
            "sha256": sha,
            "width": w,
            "height": h,
            "png_chunk_count": parsed["chunk_count"],
            "d162": (round(sig_diff(sig, refs["162_search_bar_choose5.png"]["sig"]), 4)
                     if "162_search_bar_choose5.png" in refs else None),
            "driver_d162": entry.get("d162"),
            "driver_score": entry.get("score"),
            "driver_match": entry.get("match"),
            "probes": entry.get("probes"),
        })

    # copy trace + logs + env unchanged
    for name in ("trace.jsonl", "driver_log.jsonl", "driver_state.json", "env.json"):
        src = raw / name
        if src.exists():
            shutil.copyfile(src, bundle / name)
    trace_blob = (bundle / "trace.jsonl").read_bytes() if (bundle / "trace.jsonl").exists() else b""
    trace_records = [json.loads(line) for line in trace_blob.decode("utf-8").splitlines() if line.strip()]
    type_counts: dict[str, int] = {}
    for r in trace_records:
        type_counts[r.get("type", "?")] = type_counts.get(r.get("type", "?"), 0) + 1

    # compressed golden ref signatures (offline scoring)
    refs_used = {
        "schema": "dgps4.p49_agent35_refs/1",
        "source": "p02 golden references (analysis/rev/captures/shots/*.png) from pinned agent-6/p02",
        "golden_manifest_sha256": sha256_bytes(golden_blob),
        "encoding": "zlib-compressed 4x4 block-luma signature bytes (1 byte per 4x4 block, luma 0..255), base64",
        "refs": {
            name: {"sha256": meta["sha256"], "bytes": meta["bytes"], "sig_z64": encode_sig(meta["sig"])}
            for name, meta in sorted(refs.items())
        },
    }
    (bundle / "golden_refs_used.json").write_text(json.dumps(refs_used, indent=1) + "\n", encoding="utf-8")

    env = json.loads((bundle / "env.json").read_text(encoding="utf-8")) if (bundle / "env.json").exists() else {}
    manifest = {
        "schema": SCHEMA,
        "task": "p49",
        "helper": "agent-35",
        "created_utc": utc_now(),
        "description": "Agent-35 p49 helper slice: seeded post-round -> search branch dense capture on the original "
                       "shipping exe under D3D11 WARP; text-only compact evidence bundle.",
        "shot_encoding": {
            "file_pattern": "shots/<trace_seq>_<stage>.png.b64",
            "encoding": "standard base64 (RFC 4648) of the exact PNG bytes, 76-column lines, LF terminated",
            "sidecar": "shots/<trace_seq>_<stage>.png.sha256 is sha256sum-compatible for the decoded PNG",
            "decode": "python -c \"import base64,sys,pathlib; pathlib.Path(sys.argv[1]).write_bytes(base64.b64decode(''.join(open(sys.argv[2]).read().split())))\" out.png shots/<name>.png.b64",
            "reason": "fleet delivery policy forbids committing raw .png frames; base64 preserves exact bytes",
        },
        "session": {
            "host": env.get("host"),
            "user": env.get("user"),
            "windows": env.get("windows") or env.get("platform"),
            "session_id": env.get("session_id"),
            "screen": env.get("screen"),
            "python": env.get("python"),
            "exe": env.get("exe") or env.get("exe_path"),
            "exe_sha256": env.get("exe_sha256"),
            "exe_bytes": env.get("exe_bytes"),
            "game_args": env.get("game_args") or env.get("args"),
            "input_mode": env.get("input_mode"),
        },
        "driver": {
            "script": "tools/rev/capture/p49_agent35_search.py",
            "prepare_script": "tools/rev/capture/p49_agent35_prepare.py",
            "bundle_script": "tools/rev/capture/p49_agent35_bundle.py",
        },
        "golden_manifest": {"source": golden_manifest.name, "sha256": sha256_bytes(golden_blob),
                            "raw_shot_count": golden.get("raw_shot_count"),
                            "curated_shot_count": golden.get("curated_shot_count")},
        "trace": {
            "file": "trace.jsonl",
            "sha256": sha256_bytes(trace_blob),
            "bytes": len(trace_blob),
            "records": len(trace_records),
            "type_counts": type_counts,
        },
        "curated_count": len(curated),
        "curated_matched": sum(1 for c in curated if c["match"]),
        "curated": curated,
        "skipped_stages": skipped,
        "all_stages": {
            name: {k: v for k, v in entry.items() if k in
                   ("stage", "segment", "state", "golden_ref", "match", "score", "trace_seq", "file",
                    "d162", "tag", "nearest", "nearest_score")}
            for name, entry in stages.items()
        },
        "driver_events": {
            "status": state.get("status"),
            "updated_utc": state.get("updated_utc"),
            "event_count": state.get("events"),
        },
    }
    (bundle / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")

    # README
    lines = [
        "# Agent-35 / p49 helper — seeded post-round -> search-branch capture bundle",
        "",
        "Text-only derived evidence for the **original shipping exe** "
        "`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (sha256 "
        f"`{manifest['session'].get('exe_sha256')}`) launched fresh under D3D11 WARP at 960x540.",
        "Driver: `tools/rev/capture/p49_agent35_search.py` (deps materialized by "
        "`tools/rev/capture/p49_agent35_prepare.py`).",
        "",
        "## Curated screens",
        "",
        "| trace_seq | stage | golden ref | declared score | threshold | match | nearest | d162 |",
        "| ---: | --- | --- | ---: | ---: | --- | --- | ---: |",
    ]
    for c in curated:
        lines.append(
            f"| {c['trace_seq']} | {c['stage']} | {c['golden_ref']} | {c['declared_score']} | "
            f"{c['threshold']} | {'YES' if c['match'] else 'no'} | {c['nearest_ref']} ({c['nearest_score']}) | {c['d162']} |"
        )
    lines += [
        "",
        f"Curated screens: {len(curated)} (matched {manifest['curated_matched']}); "
        f"all <= 1 MiB, 960x540. Trace: {len(trace_records)} records, sha256 `{manifest['trace']['sha256']}`.",
        "",
        "## Verify offline",
        "",
        "```bash",
        "python tools/rev/capture/p49_agent35_bundle.py verify --bundle analysis/rev/captures/p49_agent35",
        "```",
        "",
        "The verifier re-decodes every `.b64`, validates PNG CRCs, dims, sha256 sidecars and the 1 MiB limit, "
        "recomputes 4x4 block-luma signatures against the embedded 32 golden ref signatures, and cross-checks "
        "each trace screenshot record.",
        "",
    ]
    (bundle / "README.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")

    result = verify_bundle(bundle)
    (bundle / "verification.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    if not result["ok"]:
        raise RuntimeError(f"bundle failed self-verification: {result['errors']}")
    return {"ok": True, "bundle": str(bundle), "curated": len(curated),
            "matched": manifest["curated_matched"], "errors": result["errors"]}


# ---------------------------------------------------------------------------
# Verify
# ---------------------------------------------------------------------------
def verify_bundle(bundle: Path) -> dict:
    bundle = bundle.resolve()
    errors: list[str] = []
    warnings: list[str] = []
    if not (bundle / "manifest.json").exists():
        return {"ok": False, "errors": ["missing manifest.json"], "warnings": []}
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema") != SCHEMA:
        errors.append(f"unexpected schema {manifest.get('schema')!r}")
    refs_doc = json.loads((bundle / "golden_refs_used.json").read_text(encoding="utf-8"))
    refs = {name: {"sig": decode_sig(meta["sig_z64"])} for name, meta in refs_doc["refs"].items()}
    if len(refs) != 32:
        errors.append(f"golden_refs_used has {len(refs)} refs, expected 32")
    # no raw/binary assets in bundle
    for p in bundle.rglob("*"):
        if not p.is_file():
            continue
        low = p.name.lower()
        if low.endswith(FORBIDDEN_SUFFIXES):
            errors.append(f"forbidden raw/binary asset in bundle: {p.relative_to(bundle)}")
        if p.stat().st_size > 20 * 1024 * 1024:
            errors.append(f"file exceeds 20 MiB delivery limit: {p.relative_to(bundle)}")
    # trace
    tpath = bundle / "trace.jsonl"
    trace = {}
    if not tpath.exists():
        errors.append("missing trace.jsonl")
    else:
        tbytes = tpath.read_bytes()
        tsha = sha256_bytes(tbytes)
        if tsha != manifest["trace"]["sha256"]:
            errors.append(f"trace sha256 {tsha} != manifest {manifest['trace']['sha256']}")
        if len(tbytes) != manifest["trace"]["bytes"]:
            errors.append(f"trace bytes {len(tbytes)} != manifest {manifest['trace']['bytes']}")
        records = [json.loads(line) for line in tbytes.decode("utf-8").splitlines() if line.strip()]
        if len(records) != manifest["trace"]["records"]:
            errors.append(f"trace records {len(records)} != manifest {manifest['trace']['records']}")
        for r in records:
            if r.get("type") == "screenshot" and r.get("file"):
                trace[r["file"]] = r
    # curated
    seen_sha = set()
    decoded_bytes = 0
    max_decoded = 0
    for i, c in enumerate(manifest.get("curated", [])):
        label = c.get("stage", f"curated[{i}]")
        b64_path = bundle / c["file"]
        if not b64_path.exists():
            errors.append(f"{label}: missing {c['file']}")
            continue
        b64_text = b64_path.read_text(encoding="utf-8")
        if sha256_bytes(b64_text.encode("utf-8")) != c.get("b64_sha256"):
            errors.append(f"{label}: b64 file sha mismatch")
        try:
            compact = "".join(b64_text.split())
            blob = base64.b64decode(compact.encode("ascii"), validate=True)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{label}: base64 decode failed: {e}")
            continue
        sha = sha256_bytes(blob)
        if sha != c.get("sha256"):
            errors.append(f"{label}: decoded sha {sha} != manifest {c.get('sha256')}")
        if len(blob) != c.get("bytes"):
            errors.append(f"{label}: decoded bytes {len(blob)} != manifest {c.get('bytes')}")
        if len(blob) > MAX_SHOT_BYTES:
            errors.append(f"{label}: decoded PNG {len(blob)} B exceeds 1 MiB")
        decoded_bytes += len(blob)
        max_decoded = max(max_decoded, len(blob))
        if sha in seen_sha:
            errors.append(f"{label}: duplicate frame sha256 in curated set")
        seen_sha.add(sha)
        sidecar = bundle / c.get("sidecar", "")
        if not sidecar.exists():
            errors.append(f"{label}: missing sidecar {c.get('sidecar')}")
        else:
            stext = sidecar.read_text(encoding="utf-8").strip().split()
            if len(stext) < 1 or stext[0] != sha:
                errors.append(f"{label}: sidecar sha mismatch")
        try:
            parsed = png_parse(blob)
            w = parsed["ihdr"]["width"]
            h = parsed["ihdr"]["height"]
            if (w, h) != (c.get("width"), c.get("height")):
                errors.append(f"{label}: PNG dims {(w, h)} != manifest {(c.get('width'), c.get('height'))}")
            if (w, h) != (960, 540):
                errors.append(f"{label}: PNG dims {(w, h)} != 960x540")
            sig = png_signature(blob)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{label}: PNG invalid: {e}")
            continue
        ranked = classify(sig, refs)
        nearest, nearest_score = ranked[0][1], ranked[0][0]
        if nearest != c.get("nearest_ref") or abs(nearest_score - float(c.get("nearest_score", -1))) > 1e-9:
            errors.append(f"{label}: nearest recomputed {nearest}/{nearest_score} != manifest "
                          f"{c.get('nearest_ref')}/{c.get('nearest_score')}")
        ref = c.get("golden_ref")
        if ref not in refs:
            errors.append(f"{label}: declared golden_ref {ref!r} not in golden_refs_used")
            continue
        dscore = round(sig_diff(sig, refs[ref]["sig"]), 4)
        if abs(dscore - float(c.get("declared_score", -1))) > 1e-9:
            errors.append(f"{label}: declared score {dscore} != manifest {c.get('declared_score')}")
        thr = float(c.get("threshold", threshold_for(ref)))
        if abs(thr - threshold_for(ref)) > 1e-9:
            errors.append(f"{label}: threshold {thr} != calibrated {threshold_for(ref)}")
        match = dscore <= thr
        if bool(c.get("match")) != match:
            errors.append(f"{label}: match flag {c.get('match')} != recomputed {match}")
        if "162_search_bar_choose5.png" in refs:
            d162 = round(sig_diff(sig, refs["162_search_bar_choose5.png"]["sig"]), 4)
            if abs(d162 - float(c.get("d162", -1))) > 1e-9:
                errors.append(f"{label}: d162 recomputed {d162} != manifest {c.get('d162')}")
        # trace cross-check (trace 'seq' is the global record number; the shot
        # number in the filename matches the driver's trace_seq)
        seq = c.get("trace_seq")
        raw_file = c.get("raw_file") or ""
        rec = trace.get(raw_file)
        if rec is None:
            errors.append(f"{label}: no trace screenshot record with file={raw_file!r}")
        else:
            if rec.get("png_sha256") not in (None, sha):
                errors.append(f"{label}: trace screenshot sha {rec.get('png_sha256')} != {sha}")
            if not Path(raw_file).name.startswith(f"{int(seq):03d}_"):
                errors.append(f"{label}: trace file {raw_file!r} does not start with shot number {seq}")
            if c.get("trace_record_seq") is not None and c.get("trace_record_seq") != rec.get("seq"):
                errors.append(f"{label}: trace_record_seq {c.get('trace_record_seq')} != trace seq {rec.get('seq')}")
    if manifest.get("curated_count") != len(manifest.get("curated", [])):
        errors.append("curated_count mismatch")
    return {
        "ok": not errors,
        "schema": SCHEMA,
        "errors": errors,
        "warnings": warnings,
        "curated": len(manifest.get("curated", [])),
        "matched": sum(1 for c in manifest.get("curated", []) if c.get("match")),
        "distinct_frames": len(seen_sha),
        "decoded_png_bytes": decoded_bytes,
        "max_decoded_png_bytes": max_decoded,
        "trace_records": manifest.get("trace", {}).get("records"),
        "trace_sha256": manifest.get("trace", {}).get("sha256"),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="agent-35 p49 text-only bundle builder/verifier")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--raw", required=True)
    b.add_argument("--bundle", required=True)
    b.add_argument("--refs", required=True)
    b.add_argument("--golden", required=True)
    v = sub.add_parser("verify")
    v.add_argument("--bundle", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        try:
            res = build_bundle(Path(a.raw), Path(a.bundle), Path(a.refs), Path(a.golden))
        except Exception as e:  # noqa: BLE001
            print(json.dumps({"ok": False, "error": str(e)}))
            return 1
        print(json.dumps(res))
        return 0
    res = verify_bundle(Path(a.bundle))
    print(json.dumps(res))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
