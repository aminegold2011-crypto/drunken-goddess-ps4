#!/usr/bin/env python3
"""p36 helper (agent-5): real-media robustness + residual fail-closed audit for
the PS4 device capture/manifest/signoff tooling (`scripts/ps4/device/*`).

This verifier complements `tools/ps4/release_gate/p36_hardening_verify_agent16.py`
(HARDEN-1/2/3 negatives). It answers three questions against ANY checkout via
`--repo-root` (never opens a socket, never claims hardware evidence):

  1. Do the structural capture validators accept real-world media produced by
     Pillow 13 and ffmpeg 9 (PNG RGB/RGBA/L/1-bit/palette/interlaced/16-bit,
     JPEG baseline/progressive/EXIF/CMYK/gray, MP4 H.264/MPEG-4/faststart, MOV,
     WebM VP8/VP9, MKV, and ffmpeg `-live`/pipe WebM/MKV with unknown Segment
     size)?  All 21 generated fixtures are embedded in
     `fixtures/p36_media_fixtures_agent5.b64` (zlib+base64, tiny 64px videos).
     A false reject here would block a real PS4 capture during the hardware run.

  2. How deep is the HARDEN-3 structural validation?  The audit probes residual
     fail-open cases:
       - WebM/MKV with an unknown-size Segment truncated after the Cluster id
         (ffmpeg `-f webm -live 1` / pipe output really uses an unknown-size
         Segment, and p36's pre-patch validator returned valid at the Cluster
         ID before reading its size; a 52-byte file or a 500-byte truncation of
         a 22 KB live recording was accepted);
       - MP4 with a 1-byte `moov` payload or an empty-payload `ftyp`;
       - PNG with an invalid row filter byte or palette type without PLTE;
       - JPEG with zero entropy-coded scan bytes.
     A companion proposal patch
     `tools/ps4/release_gate/patches/p36_agent5_media_hardening.patch` fixes
     these on top of `agent-54/p36` @ 3a01b23; applying it flips the probes to
     rejected while keeping selftest 116/116, probe_run 18/18 and all real
     media accepted.

  3. Observation (non-gating): H3-K policy - a valid `captures/video.png` plus
     an invalid `captures/video.mp4` still passes the `video` gate because any
     single valid matching capture satisfies the criterion.  Recorded only;
     p36 documented this as by-design and it does not affect the verdict.

Verdicts / exit codes:
  0  HARDENED          all controls pass and every extension probe is rejected
  2  EXTENSIONS_OPEN   controls pass, at least one residual fail-open accepted
  2  CONTROLS_FAILED   a positive control / shipped selftest regressed
  1  usage / I/O error

Usage:
  python tools/ps4/release_gate/p36_media_robustness_agent5.py \
      --repo-root C:\\path\\to\\checkout \
      --out analysis/ps4/p36/agent5_media_robustness.json
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import json
import os
import platform
import re
import struct
import subprocess
import sys
import tempfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dgps4.p36.media_robustness_agent5.v1"
VERIFIER_VERSION = "1.0"
HERE = Path(__file__).resolve().parent
FIXTURE_BUNDLE = HERE / "fixtures" / "p36_media_fixtures_agent5.b64"

SKELETON_TELEMETRY = "\n".join(
    [
        "klog noise line",
        "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 "
        "frames=0 mem_total_bytes=0 over_budget=0",
        "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 "
        "frames=0 mem_total_bytes=56623104 over_budget=0",
        "2026-12-29T12:00:00Z [INFO ] app: drunken_goddess 0.4.0 starting",
        "2026-12-29T12:00:00Z [INFO ] app: startup complete",
        "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=3 t_ms=95 delta_ms=53 "
        "frames=0 mem_total_bytes=56623104 over_budget=0",
    ]
) + "\n"

AGENT16_VALID_JPEG_HEX = (
    "ffd8ffe000104a46494600010100000100010000ffc0000b080001000101011100"
    "ffda0008010100003f001234ffd9"
)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_fixtures() -> dict[str, bytes]:
    raw = base64.b64decode("".join(FIXTURE_BUNDLE.read_text(encoding="ascii").split()))
    bundle = json.loads(zlib.decompress(raw).decode("utf-8"))
    return {name: base64.b64decode(data) for name, data in bundle.items()}


# --------------------------------------------------------------------------- synthetic fixtures
def png_chunk(tag: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def make_png_rgb(width: int = 2, height: int = 2) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x20\x40\x60" * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", zlib.compress(raw))
        + png_chunk(b"IEND", b"")
    )


def make_png_split_idat(width: int = 4, height: int = 4) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x10\x20\x30" * width for _ in range(height))
    compressed = zlib.compress(raw)
    parts = [compressed[:3], compressed[3:7], compressed[7:]]
    body = b"".join(png_chunk(b"IDAT", part) for part in parts if part)
    return b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + body + png_chunk(b"IEND", b"")


def make_png_invalid_filter() -> bytes:
    ihdr = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
    raw = bytes([0xFF, 0, 0, 0, 0, 0, 0, 0xFF, 0, 0, 0, 0, 0, 0])
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", zlib.compress(raw))
        + png_chunk(b"IEND", b"")
    )


def make_png_palette_missing_plte() -> bytes:
    ihdr = struct.pack(">IIBBBBB", 2, 2, 8, 3, 0, 0, 0)
    raw = bytes([0, 0, 0, 0, 0, 0])
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", zlib.compress(raw))
        + png_chunk(b"IEND", b"")
    )


def jpeg_seg(marker: int, payload: bytes) -> bytes:
    return bytes([0xFF, marker]) + struct.pack(">H", len(payload) + 2) + payload


def make_jpeg_min_valid() -> bytes:
    app0 = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof0 = b"\x08\x00\x01\x00\x01\x01\x01\x11\x00"
    sos = b"\x01\x01\x00\x00\x3f\x00"
    return (
        b"\xff\xd8"
        + app0
        + b"\xff\xc0" + struct.pack(">H", len(sof0) + 2) + sof0
        + b"\xff\xda" + struct.pack(">H", len(sos) + 2) + sos
        + b"\x12\x34\xff\xd9"
    )


def make_jpeg_empty_entropy() -> bytes:
    dqt = jpeg_seg(0xDB, bytes([0]) + bytes(64))
    sof0 = jpeg_seg(0xC0, bytes([8]) + struct.pack(">HH", 2, 2) + bytes([1, 1, 0x11, 0]))
    sos = jpeg_seg(0xDA, bytes([1, 1, 0x00, 0, 63, 0]))
    return b"\xff\xd8" + dqt + sof0 + sos + b"\xff\xd9"


def mp4_box(tag: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload) + 8) + tag + payload


def make_mp4_valid_mvhd() -> bytes:
    ftyp = mp4_box(b"ftyp", b"isom" + struct.pack(">I", 0x200) + b"isomiso2")
    moov = mp4_box(b"moov", mp4_box(b"mvhd", b"\x00" * 100))
    mdat = mp4_box(b"mdat", b"\x00" * 16)
    return ftyp + moov + mdat


def make_mp4_moov_1byte() -> bytes:
    ftyp = mp4_box(b"ftyp", b"isom\x00\x00\x00\x00")
    return ftyp + mp4_box(b"moov", b"\x00") + mp4_box(b"mdat", b"garbage")


def make_mp4_ftyp_empty_payload() -> bytes:
    ftyp = mp4_box(b"ftyp", b"")
    moov = mp4_box(b"moov", mp4_box(b"mvhd", b"\x00" * 100))
    return ftyp + moov + mp4_box(b"mdat", b"payload")


def ebml_header_end(data: bytes) -> int:
    first = data[4]
    length = 1
    mask = 0x80
    while length <= 8 and not (first & mask):
        mask >>= 1
        length += 1
    value = first & (mask - 1)
    for i in range(1, length):
        value = (value << 8) | data[4 + i]
    return 4 + length + value


def build_webm_probes(live_webm: bytes) -> dict[str, bytes]:
    header = live_webm[: ebml_header_end(live_webm)]
    unknown_segment = b"\x18\x53\x80\x67\x01\xff\xff\xff\xff\xff\xff\xff"
    cluster_id = b"\x1f\x43\xb6\x75"
    return {
        "ext_webm_live_truncated_500": live_webm[:500],
        "ext_webm_live_truncated_last_byte": live_webm[:-1],
        "ext_webm_live_cluster_id_only": header + unknown_segment + cluster_id,
        "ext_webm_live_cluster_size_overflow": (
            header + unknown_segment + cluster_id + b"\x41\x00" + b"\x00" * 5
        ),
        "ext_webm_unknown_size_cluster": (
            header
            + unknown_segment
            + cluster_id
            + b"\x01\xff\xff\xff\xff\xff\xff\xff"
            + b"\x00" * 8
        ),
        "guard_webm_unknown_segment_no_cluster": header + unknown_segment + b"\xec\x80",
        "guard_webm_magic_only": b"\x1a\x45\xdf\xa3" + b"\x00" * 16,
    }


# --------------------------------------------------------------------------- helpers
def load_modules(tree: Path):
    device_dir = tree / "scripts" / "ps4" / "device"
    device_run_path = device_dir / "device_run.py"
    if not device_run_path.is_file():
        raise FileNotFoundError(f"device_run.py not found under {device_dir}")
    if str(device_dir) not in sys.path:
        sys.path.insert(0, str(device_dir))
    spec = importlib.util.spec_from_file_location("device_run_under_test_agent5", device_run_path)
    device_run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(device_run)

    selftest_path = device_dir / "selftest.py"
    spec_st = importlib.util.spec_from_file_location("selftest_under_test_agent5", selftest_path)
    selftest = importlib.util.module_from_spec(spec_st)
    spec_st.loader.exec_module(selftest)
    return device_run, selftest, device_dir


def run_cmd(args: list[str], cwd: Path, timeout: float = 180.0) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    return subprocess.run(
        args,
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
    )


def evaluate_status(device_dir: Path, run_dir: Path, timeout: float = 120.0) -> tuple[int, dict, str]:
    proc = run_cmd(
        [sys.executable, str(device_dir / "device_run.py"), "evaluate", str(run_dir), "--json"],
        cwd=device_dir,
        timeout=timeout,
    )
    try:
        parsed = json.loads(proc.stdout)
    except json.JSONDecodeError:
        parsed = {}
    return proc.returncode, parsed, proc.stderr[:300]


def write_manifest(device_dir: Path, run_dir: Path, run_id: str) -> int:
    proc = run_cmd(
        [sys.executable, str(device_dir / "evidence_manifest.py"), str(run_dir), "--run-id", run_id],
        cwd=device_dir,
    )
    return proc.returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="p36 helper (agent-5) real-media robustness audit")
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[3]))
    parser.add_argument("--out", help="write JSON result to this path")
    parser.add_argument("--label", default="", help="optional label recorded in JSON")
    parser.add_argument("--skip-selftest", action="store_true", help="skip shipped selftest/probe_run controls")
    args = parser.parse_args(argv)

    tree = Path(args.repo_root).resolve()
    try:
        device_run, selftest, device_dir = load_modules(tree)
        fixtures = load_fixtures()
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    device_run_sha = sha256_file(device_dir / "device_run.py")
    selftest_sha = sha256_file(device_dir / "selftest.py")

    controls: list[dict] = []
    probes: list[dict] = []
    observations: list[dict] = []

    def add_control(name: str, ok: bool, detail: str) -> None:
        controls.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"{'PASS' if ok else 'FAIL'} [control] {name}: {detail}")

    def add_probe(name: str, ok: bool, detail: str, description: str) -> None:
        probes.append({"name": name, "rejected": bool(ok), "detail": detail, "description": description})
        print(f"{'PASS' if ok else 'FAIL'} [probe]   {name}: {detail}")

    with tempfile.TemporaryDirectory(prefix="dgps4-p36-agent5-") as tmp_name:
        tmp = Path(tmp_name)
        fixture_dir = tmp / "real_fixtures"
        fixture_dir.mkdir()

        # ------------------------------------------------------------ controls: shipped selftests
        if not args.skip_selftest:
            proc = run_cmd([sys.executable, str(device_dir / "selftest.py")], cwd=tree, timeout=240.0)
            match = re.search(r"SELFTEST (\d+)/(\d+) checks passed", proc.stdout)
            passed = int(match.group(1)) if match else -1
            total = int(match.group(2)) if match else -1
            add_control(
                "selftest_py",
                proc.returncode == 0 and passed == total and total >= 116,
                f"rc={proc.returncode} passed={passed} total={total} stderr={proc.stderr.strip()[:120]!r}",
            )
            proc = run_cmd(
                [sys.executable, str(device_dir / "probe_run.py"), "selftest", "--json"],
                cwd=tree,
                timeout=180.0,
            )
            try:
                probe_self = json.loads(proc.stdout)
            except json.JSONDecodeError:
                probe_self = {}
            summary = probe_self.get("summary", {})
            add_control(
                "probe_run_selftest",
                proc.returncode == 0
                and probe_self.get("ok") is True
                and probe_self.get("network_attempted") is False
                and summary.get("failed") == 0
                and summary.get("passed") == summary.get("checks")
                and summary.get("checks", 0) >= 18,
                f"rc={proc.returncode} summary={summary}",
            )

        # ------------------------------------------------------------ controls: real media positives
        real_failures: list[str] = []
        for name, payload in sorted(fixtures.items()):
            path = fixture_dir / name
            path.write_bytes(payload)
            ok, detail = device_run.capture_magic_status(path)
            if not ok:
                real_failures.append(f"{name}: {detail}")
        add_control(
            "real_media_positives_accepted",
            not real_failures,
            f"{len(fixtures) - len(real_failures)}/{len(fixtures)} accepted" + (f" failures={real_failures}" if real_failures else ""),
        )

        # ------------------------------------------------------------ controls: shipped fixture builders + fixed vectors
        synthetic_ok: list[str] = []
        synthetic_dir = tmp / "synthetic"
        synthetic_dir.mkdir()
        builders = {
            "selftest_make_png.png": selftest.make_png(),
            "selftest_make_jpeg.jpg": selftest.make_jpeg(),
            "selftest_make_mp4.mp4": selftest.make_mp4(),
            "selftest_make_webm.webm": selftest.make_webm(),
            "agent16_valid_47byte.jpg": bytes.fromhex(AGENT16_VALID_JPEG_HEX),
            "split_idat_valid.png": make_png_split_idat(),
            "valid_mvhd.mp4": make_mp4_valid_mvhd(),
        }
        builder_failures: list[str] = []
        for name, payload in builders.items():
            path = synthetic_dir / name
            path.write_bytes(payload)
            ok, detail = device_run.capture_magic_status(path)
            if ok:
                synthetic_ok.append(name)
            else:
                builder_failures.append(f"{name}: {detail}")
        add_control(
            "synthetic_fixture_builders_accepted",
            not builder_failures,
            f"{len(synthetic_ok)}/{len(builders)} accepted" + (f" failures={builder_failures}" if builder_failures else ""),
        )

        # ------------------------------------------------------------ controls: end-to-end valid run passes
        selftest_work = tmp / "e2e"
        selftest_work.mkdir()
        try:
            pass_run = selftest.write_passing_run(selftest_work, "run-valid", "agent5-e2e-valid", SKELETON_TELEMETRY)
            man_rc = write_manifest(device_dir, pass_run, "agent5-e2e-valid")
            rc, ev, err = evaluate_status(device_dir, pass_run)
            add_control(
                "e2e_valid_run_evaluate_pass",
                man_rc == 0 and rc == 0 and ev.get("overall") == "pass" and ev.get("summary", {}).get("pass") == 10,
                f"manifest_rc={man_rc} evaluate_rc={rc} overall={ev.get('overall')} summary={ev.get('summary')} err={err!r}",
            )
        except Exception as exc:  # noqa: BLE001
            add_control("e2e_valid_run_evaluate_pass", False, f"exception: {exc}")

        # ------------------------------------------------------------ extension probes: capture validators
        probe_files: list[tuple[str, str, bytes, str]] = []
        webm_probes = build_webm_probes(fixtures["real_live_unknown.webm"])
        probe_files.extend(
            [
                (
                    "ext_webm_live_truncated_500",
                    "video.webm",
                    webm_probes["ext_webm_live_truncated_500"],
                    "ffmpeg -live WebM (unknown-size Segment) truncated to 500 bytes must be rejected",
                ),
                (
                    "ext_webm_live_truncated_last_byte",
                    "video.webm",
                    webm_probes["ext_webm_live_truncated_last_byte"],
                    "live WebM truncated by one trailing byte must be rejected",
                ),
                (
                    "ext_webm_live_cluster_id_only",
                    "video.webm",
                    webm_probes["ext_webm_live_cluster_id_only"],
                    "EBML header + unknown-size Segment + 4-byte Cluster id (52B) must be rejected",
                ),
                (
                    "ext_webm_live_cluster_size_overflow",
                    "video.webm",
                    webm_probes["ext_webm_live_cluster_size_overflow"],
                    "Cluster declares 256-byte payload with only 5 bytes present must be rejected",
                ),
                (
                    "ext_webm_unknown_size_cluster",
                    "video.webm",
                    webm_probes["ext_webm_unknown_size_cluster"],
                    "unknown-size Cluster cannot be proven complete in a capture file (fail closed)",
                ),
                (
                    "guard_webm_unknown_segment_no_cluster",
                    "video.webm",
                    webm_probes["guard_webm_unknown_segment_no_cluster"],
                    "unknown-size Segment with only an empty Void and no Cluster must be rejected",
                ),
                (
                    "guard_webm_magic_only",
                    "video.webm",
                    webm_probes["guard_webm_magic_only"],
                    "EBML magic + zeros must be rejected",
                ),
                (
                    "ext_mp4_moov_1byte_payload",
                    "video.mp4",
                    make_mp4_moov_1byte(),
                    "ftyp + 1-byte garbage moov + mdat must be rejected (moov child/mvhd check)",
                ),
                (
                    "ext_mp4_ftyp_empty_payload",
                    "video.mp4",
                    make_mp4_ftyp_empty_payload(),
                    "ftyp with zero-length payload must be rejected",
                ),
                (
                    "ext_png_invalid_filter_byte",
                    "ui.png",
                    make_png_invalid_filter(),
                    "PNG row filter byte 0xFF must be rejected",
                ),
                (
                    "ext_png_palette_missing_plte",
                    "ui.png",
                    make_png_palette_missing_plte(),
                    "palette color type 3 without PLTE before IDAT must be rejected",
                ),
                (
                    "ext_jpeg_empty_entropy_scan",
                    "ui.jpg",
                    make_jpeg_empty_entropy(),
                    "JPEG SOI+DQT+SOF+SOS+EOI with zero entropy bytes must be rejected",
                ),
                (
                    "guard_png_9byte",
                    "ui.png",
                    b"\x89PNG\r\n\x1a\n\x00",
                    "9-byte truncated PNG must stay rejected (HARDEN-3 core)",
                ),
                (
                    "guard_mp4_ftyp_only",
                    "video.mp4",
                    struct.pack(">I", 24) + b"ftypisom\x00\x00\x02\x00isomiso2",
                    "24-byte ftyp-only MP4 must stay rejected (HARDEN-3 core)",
                ),
                (
                    "guard_jpeg_soi_eoi_only",
                    "ui.jpg",
                    b"\xff\xd8\xff\xd9",
                    "4-byte SOI+EOI JPEG must stay rejected (HARDEN-3 extended)",
                ),
                (
                    "guard_png_no_idat",
                    "ui.png",
                    b"\x89PNG\r\n\x1a\n"
                    + png_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
                    + png_chunk(b"IEND", b""),
                    "PNG without IDAT must stay rejected",
                ),
            ]
        )
        probe_dir = tmp / "probes"
        probe_dir.mkdir()
        for name, fname, payload, desc in probe_files:
            path = probe_dir / fname
            path.write_bytes(payload)
            accepted, detail = device_run.capture_magic_status(path)
            add_probe(name, not accepted, detail, desc)

        # ------------------------------------------------------------ end-to-end WebM truncation probe
        try:
            e2e_work = tmp / "e2e_webm"
            e2e_work.mkdir()
            run_dir = selftest.write_passing_run(e2e_work, "run-webm-trunc", "agent5-e2e-webm", SKELETON_TELEMETRY)
            (run_dir / "captures" / "video.png").unlink()
            (run_dir / "captures" / "video.webm").write_bytes(webm_probes["ext_webm_live_truncated_500"])
            man_rc = write_manifest(device_dir, run_dir, "agent5-e2e-webm")
            rc, ev, err = evaluate_status(device_dir, run_dir)
            video_status = ev.get("subsystems", {}).get("video", {}).get("status", "?")
            rejected_ok = rc == 2 and ev.get("overall") == "fail" and video_status == "fail"
            add_probe(
                "ext_e2e_webm_truncated_video_gate",
                rejected_ok,
                f"manifest_rc={man_rc} evaluate_rc={rc} overall={ev.get('overall')} video={video_status} reasons={ev.get('subsystems', {}).get('video', {}).get('reasons')}",
                "passing run with captures/video.webm replaced by 500B truncated live WebM must fail video gate (exit 2)",
            )
        except Exception as exc:  # noqa: BLE001
            add_probe("ext_e2e_webm_truncated_video_gate", False, f"exception: {exc}", "end-to-end truncated WebM probe")

        # ------------------------------------------------------------ observation: H3-K policy (non-gating)
        try:
            obs_work = tmp / "obs_h3k"
            obs_work.mkdir()
            run_dir = selftest.write_passing_run(obs_work, "run-h3k", "agent5-obs-h3k", SKELETON_TELEMETRY)
            (run_dir / "captures" / "video.mp4").write_bytes(
                struct.pack(">I", 24) + b"ftypisom\x00\x00\x02\x00isomiso2"
            )
            write_manifest(device_dir, run_dir, "agent5-obs-h3k")
            rc, ev, _ = evaluate_status(device_dir, run_dir)
            video = ev.get("subsystems", {}).get("video", {})
            observations.append(
                {
                    "name": "obs_h3k_invalid_mp4_next_to_valid_png",
                    "detail": (
                        f"evaluate_rc={rc} overall={ev.get('overall')} video={video.get('status')} "
                        f"evidence={video.get('evidence')} (any-valid-capture policy; non-gating)"
                    ),
                }
            )
            print(f"INFO [observation] obs_h3k_invalid_mp4_next_to_valid_png: {observations[-1]['detail']}")
        except Exception as exc:  # noqa: BLE001
            observations.append({"name": "obs_h3k_invalid_mp4_next_to_valid_png", "detail": f"exception: {exc}"})

    controls_failed = [c["name"] for c in controls if not c["ok"]]
    open_probes = [p["name"] for p in probes if not p["rejected"]]
    if controls_failed:
        verdict = "CONTROLS_FAILED"
        exit_code = 2
    elif open_probes:
        verdict = "EXTENSIONS_OPEN"
        exit_code = 2
    else:
        verdict = "HARDENED"
        exit_code = 0

    rejected_count = len(probes) - len(open_probes)
    print("")
    print(f"p36 media robustness (agent-5) label={args.label or '-'}")
    print(f"tree={tree} device_run_sha256={device_run_sha} selftest_sha256={selftest_sha}")
    print(f"controls={len(controls) - len(controls_failed)}/{len(controls)} pass")
    print(f"real_media_positives={len(fixtures)} fixture_bundle_sha256={sha256_file(FIXTURE_BUNDLE)}")
    print(f"probes_rejected={rejected_count}/{len(probes)} open={len(open_probes)}")
    if open_probes:
        print("open_probes: " + ", ".join(open_probes))
    if controls_failed:
        print("failed_controls: " + ", ".join(controls_failed))
    print(f"VERDICT {verdict} controls={len(controls) - len(controls_failed)}/{len(controls)} rejected={rejected_count}/{len(probes)} exit={exit_code}")

    if args.out:
        out_path = Path(args.out)
        if not out_path.is_absolute():
            out_path = tree / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        result = {
            "schema": SCHEMA,
            "verifier_version": VERIFIER_VERSION,
            "label": args.label,
            "generated_at": utc_now(),
            "repo_root": str(tree),
            "device_run_sha256": device_run_sha,
            "selftest_sha256": selftest_sha,
            "fixture_bundle_sha256": sha256_file(FIXTURE_BUNDLE),
            "fixture_count": len(fixtures),
            "verdict": verdict,
            "exit_code": exit_code,
            "summary": {
                "controls_total": len(controls),
                "controls_passed": len(controls) - len(controls_failed),
                "probes_total": len(probes),
                "probes_rejected": rejected_count,
                "probes_open": open_probes,
                "controls_failed": controls_failed,
            },
            "controls": controls,
            "probes": probes,
            "observations": observations,
            "environment": {
                "python": platform.python_version(),
                "platform": platform.platform(),
            },
        }
        out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"WROTE {out_path} sha256={sha256_file(out_path)}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
