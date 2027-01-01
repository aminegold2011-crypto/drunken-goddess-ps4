#!/usr/bin/env python3
"""Unit tests for tools/ci/release_truth_gate.py (stdlib only).

The tests exercise the real scripts/ps4/device/{device_run,evidence_manifest}.py
against synthetic evidence trees in temporary directories. No hardware, no
network access; raw evidence never touches the repository.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import release_truth_gate as rtg  # noqa: E402

DEVICE_DIR = REPO_ROOT / "scripts" / "ps4" / "device"

TELEMETRY_SKELETON = "\n".join(
    [
        "klog noise line",
        "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0",
        "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0",
        "2026-12-29T12:00:00Z [INFO ] app: drunken_goddess starting",
        "2026-12-29T12:00:00Z [INFO ] app: startup complete",
        "2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=3 t_ms=95 delta_ms=53 frames=0 mem_total_bytes=56623104 over_budget=0",
    ]
) + "\n"

GATE_LABELS = [
    "boot",
    "gnm_firstlight",
    "ui_2d",
    "audio",
    "video",
    "pad",
    "saves",
    "telemetry_fatal",
    "console_commands",
    "cleanup",
    "evidence_manifest",
    "evaluation",
]

FULL_MARKER_RUNTIME_SOURCE = r"""
#include <cstdio>
int main() {
  std::puts("MILESTONE name=process_start");
  std::puts("MILESTONE name=platform_ready");
  std::puts("MILESTONE name=package_ready");
  std::puts("MILESTONE name=title_ready");
  std::puts("MILESTONE name=interactive_ready");
  std::puts("MILESTONE name=startup_complete");
  std::puts("first-light: frame 0 presented rejected=0");
  std::puts("first-light: RESULT PASS");
  std::puts("ui_2d: RESULT PASS");
  std::puts("audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0");
  std::puts("video: RESULT PASS");
  std::puts("pad: RESULT PASS");
  std::puts("saves: RESULT PASS");
  std::puts("console_commands: RESULT PASS");
  std::puts("cleanup: RESULT PASS");
  return 0;
}
"""

FULL_MARKER_PROBE_SOURCE = r"""
#include <cstdio>
int main() {
  std::puts("audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0");
  std::puts("video: RESULT PASS");
  std::puts("pad: RESULT PASS");
  std::puts("cleanup: RESULT PASS");
  return 0;
}
"""


def run_tool(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(DEVICE_DIR / script), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )


def build_passing_run(root: Path, run_id: str = "synthetic-pass") -> Path:
    """Create a complete synthetic PASS evidence tree via the real tools."""
    run_dir = root / run_id
    proc = run_tool("device_run.py", "init-run", str(run_dir), "--run-id", run_id, "--host", "127.0.0.1")
    if proc.returncode != 0:
        raise RuntimeError(f"init-run failed: {proc.stderr}")
    (run_dir / "logs" / "telemetry.log").write_text(TELEMETRY_SKELETON, encoding="utf-8")
    (run_dir / "logs" / "firstlight.log").write_text(
        "\n".join(
            [
                "first-light: backend=ps4 1920x1080 frames=2",
                "first-light: frame 0 presented (frame_index=0 draw_calls=1 triangles=1 rejected=0)",
                "first-light: frame 1 presented (frame_index=1 draw_calls=1 triangles=1 rejected=0)",
                "first-light: RESULT PASS",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    # Structurally valid 2x2 RGB PNG (hardened p36/HARDEN-3 capture validation).
    import struct as _struct
    import zlib as _zlib

    def _chunk(tag: bytes, payload: bytes) -> bytes:
        crc = _zlib.crc32(tag + payload) & 0xFFFFFFFF
        return _struct.pack(">I", len(payload)) + tag + payload + _struct.pack(">I", crc)

    _ihdr = _struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
    _raw = b"".join(b"\x00" + b"\x20\x40\x60" * 2 for _ in range(2))
    png_bytes = (
        b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", _ihdr)
        + _chunk(b"IDAT", _zlib.compress(_raw)) + _chunk(b"IEND", b"")
    )
    for name in ("gnm_firstlight.png", "ui_2d.png", "video.png"):
        (run_dir / "captures" / name).write_bytes(png_bytes)
    (run_dir / "logs" / "ui2d.log").write_text("ui_2d: RESULT PASS\n", encoding="utf-8")
    (run_dir / "logs" / "audio.log").write_text(
        "2026-12-29T12:00:00Z [INFO ] audio: ps4_audio open=true running=true sampleRate=48000 channels=2 deviceErrors=0\n",
        encoding="utf-8",
    )
    (run_dir / "logs" / "video.log").write_text("video: RESULT PASS 720p\n", encoding="utf-8")
    (run_dir / "logs" / "pad.log").write_text("pad: RESULT PASS Cross=Confirm Circle=Cancel\n", encoding="utf-8")
    (run_dir / "logs" / "saves.log").write_text("saves: RESULT PASS roundtrip ok\n", encoding="utf-8")
    (run_dir / "logs" / "fatal_injection.log").write_text(
        "2026-12-29T12:00:00Z [FATAL] crash: FATAL message=simulated fatal: demo crash path\n",
        encoding="utf-8",
    )
    (run_dir / "logs" / "console_commands.log").write_text("console_commands: RESULT PASS\n", encoding="utf-8")
    (run_dir / "logs" / "cleanup.log").write_text("cleanup: RESULT PASS\n", encoding="utf-8")
    proc = run_tool("evidence_manifest.py", str(run_dir), "--run-id", run_id)
    if proc.returncode != 0:
        raise RuntimeError(f"manifest creation failed: {proc.stderr}")
    return run_dir


def build_signoff(
    statuses: list[str],
    cells: list[str] | None = None,
    hw: dict[str, str] | None = None,
) -> str:
    """Render a synthetic release_signoff.md with the 12-gate table."""
    assert len(statuses) == 12
    cells = cells or ["-"] * 12
    lines = [
        "# Synthetic PS4 hardware release sign-off",
        "",
        "| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for idx, (label, status, cell) in enumerate(zip(GATE_LABELS, statuses, cells), start=1):
        lines.append(f"| {idx} | `{label}` | {status} | evidence | {cell} |")
    lines += [
        "",
        "## Hardware release sign-off record (fill on completion)",
        "",
        "| Field | Value |",
        "| --- | --- |",
    ]
    values = {
        "Run ID": "<run-id>",
        "Date (UTC)": "<YYYY-MM-DDTHH:MM:SSZ>",
        "Console model / firmware": "<CUH-xxxx / exact FW>",
        "GoldHEN build / exploit entry": "<version / entry>",
        "Artifact `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256": "<64 hex>",
        "Artifact `drunken_goddess.elf` SHA-256 (if used)": "<64 hex>",
        "Evidence manifest SHA-256": "<64 hex>",
        "Startup profile": "`skeleton` / `full-startup`",
        "`device_run.py evaluate` overall": "`<PASS>` (exit 0)",
        "`device_run.py signoff --strict`": "`<exit 0>`",
        "Open risks / follow-ups": "<list>",
        "Signed off by": "<operator / integrator>",
    }
    if hw:
        values.update(hw)
    for field, value in values.items():
        lines.append(f"| {field} | {value} |")
    lines.append("")
    return "\n".join(lines)


def filled_hw(run_dir: Path, manifest_sha: str, run_id: str = "synthetic-pass") -> dict[str, str]:
    return {
        "Run ID": run_id,
        "Date (UTC)": "2026-12-30T14:00:00Z",
        "Console model / firmware": "CUH-1216A / 11.00",
        "GoldHEN build / exploit entry": "GoldHEN 2.4b18.6 / webkit host",
        "Artifact `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256": "a" * 64,
        "Artifact `drunken_goddess.elf` SHA-256 (if used)": "not used",
        "Evidence manifest SHA-256": manifest_sha,
        "Startup profile": "`skeleton`",
        "`device_run.py evaluate` overall": "`PASS` (exit 0)",
        "`device_run.py signoff --strict`": "`exit 0`",
        "Open risks / follow-ups": "None",
        "Signed off by": "synthetic unit test",
    }


class ParserTests(unittest.TestCase):
    def test_real_release_signoff_doc_parses(self):
        text = (REPO_ROOT / "docs" / "ps4" / "release_signoff.md").read_text(encoding="utf-8")
        parsed = rtg.parse_signoff_doc(text)
        self.assertEqual(parsed["errors"], [])
        self.assertEqual([row["gate"] for row in parsed["rows"]], list(range(1, 13)))
        self.assertEqual([row["key"] for row in parsed["rows"]], GATE_LABELS)
        for row in parsed["rows"]:
            self.assertIn(row["status"], ("PASS", "PENDING", "FAIL"))
        self.assertEqual(sum(parsed["counts"].values()), 12)
        self.assertTrue(parsed["hardware_record"])
        keys = " ".join(parsed["hardware_record"]).lower()
        self.assertIn("evidence manifest sha-256", keys)
        self.assertIn("signed off by", keys)

    def test_malformed_rows_rejected(self):
        text = build_signoff(["PENDING"] * 12)
        # Missing one row -> explicit missing-gate error.
        lines = [ln for ln in text.splitlines() if not ln.startswith("| 7 |")]
        parsed = rtg.parse_signoff_doc("\n".join(lines) + "\n")
        self.assertTrue(any("missing gate rows: 7" in err for err in parsed["errors"]), parsed["errors"])
        # Duplicate row -> explicit duplicate-gate error.
        dup = text.replace("| 6 | `pad` | PENDING |", "| 6 | `pad` | PENDING |\n| 6 | `pad` | PENDING |")
        parsed = rtg.parse_signoff_doc(dup)
        self.assertTrue(any("duplicate gate row: 6" in err for err in parsed["errors"]), parsed["errors"])
        # Invalid status token.
        bad = build_signoff(["DONE"] + ["PENDING"] * 11)
        parsed = rtg.parse_signoff_doc(bad)
        self.assertTrue(any("invalid status" in err for err in parsed["errors"]), parsed["errors"])
        # Wrong label for gate 3.
        wrong = text.replace("| 3 | `ui_2d` |", "| 3 | `something_else` |")
        parsed = rtg.parse_signoff_doc(wrong)
        self.assertTrue(any("gate 3 label" in err for err in parsed["errors"]), parsed["errors"])
        # Header-only/missing table.
        parsed = rtg.parse_signoff_doc("# nothing here\n")
        self.assertTrue(any("gate table not found" in err for err in parsed["errors"]), parsed["errors"])


class MarkerScanTests(unittest.TestCase):
    def test_full_markers_required_and_probe_reported_separately(self):
        with tempfile.TemporaryDirectory(prefix="dg_rtg_src_") as tmp:
            root = Path(tmp)
            src = root / "src"
            (src / "runtime").mkdir(parents=True)
            (src / "probe").mkdir(parents=True)
            (src / "tests").mkdir(parents=True)
            (src / "runtime" / "main.cpp").write_text(FULL_MARKER_RUNTIME_SOURCE, encoding="utf-8")
            (src / "probe" / "probe_core.cpp").write_text(FULL_MARKER_PROBE_SOURCE, encoding="utf-8")
            (src / "tests" / "test_markers.cpp").write_text(FULL_MARKER_RUNTIME_SOURCE, encoding="utf-8")
            result = rtg.scan_markers(root, src)
            self.assertTrue(result["all_full"], result["missing_full"])
            self.assertTrue(result["all_covered"], result["missing_prefix"])
            self.assertEqual(result["files_scanned"], 1)
            self.assertIn("probe_emits", result)
            self.assertEqual(result["probe_emits"].get("audio.open"), "full")
            self.assertEqual(result["probe_emits"].get("pad.pass"), "full")
            self.assertNotIn("ui_2d.pass", result["probe_emits"])

    def test_missing_runtime_marker_and_fake_only_emitters(self):
        with tempfile.TemporaryDirectory(prefix="dg_rtg_src_") as tmp:
            root = Path(tmp)
            src = root / "src"
            (src / "runtime").mkdir(parents=True)
            (src / "probe").mkdir(parents=True)
            partial = FULL_MARKER_RUNTIME_SOURCE.replace('std::puts("saves: RESULT PASS");', "")
            (src / "runtime" / "main.cpp").write_text(partial, encoding="utf-8")
            (src / "probe" / "probe_core.cpp").write_text(FULL_MARKER_PROBE_SOURCE, encoding="utf-8")
            # A fake file that emits the missing marker must not count.
            (src / "runtime" / "saves_fake.cpp").write_text(
                'void f(){ std::puts("saves: RESULT PASS"); }\n', encoding="utf-8"
            )
            result = rtg.scan_markers(root, src)
            self.assertFalse(result["all_full"])
            self.assertFalse(result["all_covered"])
            self.assertEqual(result["missing_prefix"], ["saves.pass"])
            self.assertIn("saves.pass", result["missing_full"])
            # A format-string emitter counts as prefix coverage only.
            (src / "runtime" / "main.cpp").write_text(
                FULL_MARKER_RUNTIME_SOURCE.replace(
                    'std::puts("saves: RESULT PASS");',
                    'std::printf("saves: RESULT %s\\n", ok ? "PASS" : "FAIL");',
                ),
                encoding="utf-8",
            )
            result = rtg.scan_markers(root, src)
            self.assertTrue(result["all_covered"], result["missing_prefix"])
            self.assertFalse(result["all_full"])
            self.assertEqual(result["missing_full"], ["saves.pass"])


class GateTruthTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="dg_rtg_gate_")
        self.tmp = Path(self._tmp.name)
        self.pass_run = build_passing_run(self.tmp)
        self.manifest_sha = rtg.sha256_file(self.pass_run / "evidence_manifest.json")
        self.device_doc = self.tmp / "device_testing.md"
        self.device_doc.write_text("# test device doc\n", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def _write_doc(self, text: str) -> Path:
        path = self.tmp / "release_signoff.md"
        path.write_text(text, encoding="utf-8")
        return path

    def _evaluate(self, doc: Path, **kwargs):
        return rtg.evaluate_gate(
            REPO_ROOT,
            signoff_path=doc,
            device_testing_path=self.device_doc,
            skip_marker_scan=True,
            **kwargs,
        )

    def test_all_pass_with_verified_evidence_and_complete_record(self):
        doc = self._write_doc(
            build_signoff(
                ["PASS"] * 12,
                [f"run: `{self.pass_run.name}` sha256 `{self.manifest_sha}`"] * 12,
                filled_hw(self.pass_run, self.manifest_sha),
            )
        )
        report = self._evaluate(doc, run_dir=self.pass_run)
        self.assertEqual(report["truth_errors"], [], report["truth_errors"])
        self.assertEqual(report["verdict"]["status"], "pass")
        self.assertEqual(report["verdict"]["exit_code"], 0)
        self.assertTrue(report["verdict"]["release_signed_off"])
        self.assertEqual(report["verdict"]["verified_passes"], 12)
        self.assertTrue(report["hardware_record"]["ok"], report["hardware_record"])
        # Evidence tree was not mutated by the audit.
        self.assertTrue((self.pass_run / "run_record.json").is_file())

    def test_forged_pass_without_run_is_rejected(self):
        statuses = ["PASS"] + ["PENDING"] * 11
        doc = self._write_doc(build_signoff(statuses))
        report = self._evaluate(doc)
        self.assertEqual(report["verdict"]["status"], "fail")
        self.assertEqual(report["verdict"]["exit_code"], 2)
        self.assertTrue(any("pass-claim-unverified" in g["result"] for g in report["gates"]))
        self.assertTrue(any("gate 1 (boot)" in e for e in report["truth_errors"]))

    def test_pass_claim_with_wrong_hash_is_rejected(self):
        cells = ["-"] * 12
        cells[0] = "sha256 `" + "0" * 64 + "`"
        statuses = ["PASS"] + ["PENDING"] * 11
        doc = self._write_doc(
            build_signoff(statuses, cells, filled_hw(self.pass_run, self.manifest_sha))
        )
        report = self._evaluate(doc, run_dir=self.pass_run)
        self.assertEqual(report["verdict"]["status"], "fail")
        gate1 = report["gates"][0]
        self.assertEqual(gate1["result"], "pass-claim-mismatch")
        self.assertTrue(any("does not match evidence_manifest.json" in r for r in gate1["reasons"]))

    def test_all_pass_with_missing_hardware_record_fails(self):
        doc = self._write_doc(
            build_signoff(
                ["PASS"] * 12,
                [self.manifest_sha] * 12,
                # no hw override -> placeholders remain
            )
        )
        report = self._evaluate(doc)
        self.assertEqual(report["verdict"]["status"], "fail")
        self.assertFalse(report["hardware_record"]["ok"])
        self.assertTrue(
            any("placeholder" in err for err in report["hardware_record"]["errors"]),
            report["hardware_record"]["errors"],
        )

    def test_pending_doc_but_verified_evidence_passes_is_flagged_stale(self):
        doc = self._write_doc(build_signoff(["PENDING"] * 12))
        report = self._evaluate(doc, run_dir=self.pass_run)
        self.assertEqual(report["verdict"]["status"], "fail")
        self.assertTrue(
            all(g["result"] == "pending-but-evidence-passes" for g in report["gates"]),
            [g["result"] for g in report["gates"]],
        )

    def test_truthfully_pending_doc_returns_exit3(self):
        doc = self._write_doc(build_signoff(["PENDING"] * 12))
        report = self._evaluate(doc)
        self.assertEqual(report["verdict"]["status"], "pending")
        self.assertEqual(report["verdict"]["exit_code"], 3)
        self.assertEqual(report["truth_errors"], [])
        self.assertTrue(all(g["result"] == "ok-pending" for g in report["gates"]))

    def test_tampered_evidence_fails_manifest_and_gate_claims(self):
        (self.pass_run / "logs" / "pad.log").write_text(
            "pad: RESULT PASS\nTAMPERED\n", encoding="utf-8"
        )
        doc = self._write_doc(
            build_signoff(
                ["PASS"] + ["PENDING"] * 11,
                [self.manifest_sha] + ["-"] * 11,
                filled_hw(self.pass_run, self.manifest_sha),
            )
        )
        report = self._evaluate(doc, run_dir=self.pass_run)
        self.assertEqual(report["verdict"]["status"], "fail")
        self.assertFalse(report["run_dir"]["manifest_verify"]["ok"])
        self.assertEqual(len(report["run_dir"]["manifest_verify"]["mismatched"]), 1)
        self.assertTrue(
            any("manifest verification failed" in g["reasons"][-1] for g in report["gates"] if g["doc_status"] == "PASS")
            or any("evidence manifest" in e for e in report["truth_errors"]),
            report["truth_errors"],
        )

    def test_stale_clean_room_wording_is_flagged_when_gates_pass(self):
        device = self.tmp / "device_stale.md"
        device.write_text("The old clean-room PS4 port is documented here.\n", encoding="utf-8")
        doc = self._write_doc(
            build_signoff(
                ["PASS"] * 12,
                [self.manifest_sha] * 12,
                filled_hw(self.pass_run, self.manifest_sha),
            )
        )
        report = rtg.evaluate_gate(
            REPO_ROOT,
            signoff_path=doc,
            device_testing_path=device,
            skip_marker_scan=True,
            run_dir=self.pass_run,
        )
        self.assertEqual(report["verdict"]["status"], "pass")
        self.assertTrue(any("clean-room" in a for a in report["advisories"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
