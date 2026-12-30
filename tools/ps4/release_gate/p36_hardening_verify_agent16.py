#!/usr/bin/env python3
"""p36 helper (agent-16): HARDEN-1/2/3 negative-control verifier for the PS4
device gate scripts (`scripts/ps4/device/{device_run,evidence_manifest,selftest}.py`).

Runs against ANY checkout via --repo-root (default: this repo) using only
SYNTHETIC fixtures in a temporary directory (never opens a socket, never touches
real evidence, never claims hardware evidence).  It answers two questions:

  1. Are the three gate-hardening gaps reported by p85 S3 (agent-26) and
     p36 helper (agent-16) still open in this tree?
       HARDEN-1  `signoff --strict` trusts a stale run_record.json after the
                 evidence tree is tampered (manifest verify fails, signoff 0).
       HARDEN-2  `evidence_manifest.py --verify` accepts manifest entries that
                 escape the run root (`../`, absolute paths, backslashes) and
                 hashes files outside the evidence directory.
       HARDEN-3  `device_run.py` capture validation is magic-only, so a 9-byte
                 truncated PNG (or ftyp-only / SOI-only JPEG/MP4) passes a gate.
  2. Did a fix break the normal path?  Positive controls run the shipped
     selftest.py / probe_run.py selftest and a full-startup synthetic 10/10 PASS
     run through manifest -> verify -> evaluate -> signoff --strict, plus valid
     PNG / JPEG / MP4 capture acceptance.

Verdict and exit codes:
  0  FIXED            every core negative probe is rejected (fail-closed) and
                      every positive control passes
  2  GAPS_OPEN        at least one core negative probe is still accepted
  2  CONTROLS_FAILED  a positive control regressed (fix broke normal behavior)
  1  usage / I/O error

Extended probes (duplicate manifest entry, PNG structural variants without
IDAT / with bad CRC, JPEG SOI+EOI-only, EBML header-only, invalid capture next
to a valid capture) are reported separately and do not by themselves change
the verdict; they show how deep the fix goes.

Usage:
  python tools/ps4/release_gate/p36_hardening_verify_agent16.py \
      --repo-root C:\\path\\to\\checkout \
      --out analysis/release_gate/p36_hardening_main_agent16.json
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

SCHEMA = "dgps4.p36.hardening_verify.v1"
VERIFIER_VERSION = "1.0"

# --------------------------------------------------------------------------- fixtures
# 2x2 RGB PNG built dependency-free (valid signature, IHDR, IDAT, IEND + CRCs).
def png_bytes(w: int = 2, h: int = 2, fill: int = 0x20) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + bytes([fill, (fill + 0x20) & 0xFF, (fill + 0x40) & 0xFF]) * w for _ in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


# 2x2 baseline JPEG generated once with Windows System.Drawing (664 bytes, SOI..EOI).
VALID_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwc"
    "KDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIy"
    "MjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAACAAIDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcI"
    "CQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRol"
    "JicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ip"
    "qrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAA"
    "AAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLR"
    "ChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaX"
    "mJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEA"
    "PwD1Twbo2lz+B/D802m2ckkmm27O7wKSxMakknHJooorzp/Ez1ofCj//2Q=="
)

# Minimal structurally valid ISO-BMFF MP4: ftyp(24) + moov(mvhd(108))(116) + mdat(12) = 152 bytes.
VALID_MP4 = base64.b64decode(
    "AAAAGGZ0eXBpc29tAAACAGlzb21pc28yAAAAdG1vb3YAAABsbXZoZAAAAAAAAAAAAAAAAAAAA+gAAAPoAAEAAAEAAAAAAAAA"
    "AAAAAAABAAAAAAAAAAAAAAAAAAAAAQAAAAAAAAAAAAAAAAAAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAIAAAAMbWRh"
    "dAAAAAA="
)

# ftyp-only 24-byte ISO-BMFF box: passes the old magic check, is not a playable/valid MP4.
MP4_FTYP_ONLY = struct.pack(">I", 24) + b"ftypisom" + b"\x00\x00\x02\x00" + b"isomiso2"
# Truncated ftyp box: declared size 24 but only 12 bytes present.
MP4_FTYP_TRUNCATED = struct.pack(">I", 24) + b"ftypisom"
# Truncated JPEG header (old p85 fixture accepted by magic-only validation).
JPEG_TRUNCATED = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 16
# Signature-only / truncated PNG payloads.
PNG_9BYTE = b"\x89PNG\r\n\x1a\n\x00"
PNG_SIG_ONLY = b"\x89PNG\r\n\x1a\n"
PNG_TRUNCATED_IHDR = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + b"\x00\x00\x00\x02\x00\x00\x00\x02"


def png_no_idat() -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)) + chunk(b"IEND", b"")


def png_bad_ihdr_crc() -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    good = png_bytes()
    # Rebuild with a deliberately wrong CRC on the IHDR chunk (bytes 8..33).
    ihdr_data = good[16:29]
    bad_ihdr = struct.pack(">I", 13) + b"IHDR" + ihdr_data + struct.pack(">I", 0xDEADBEEF)
    return b"\x89PNG\r\n\x1a\n" + bad_ihdr + good[33:]


FULL_TELEMETRY = "\n".join(
    [
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=package_ready seq=3 t_ms=103 delta_ms=61 frames=0 mem_total_bytes=58720256 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=title_ready seq=4 t_ms=615 delta_ms=512 frames=0 mem_total_bytes=192937984 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: FRAME_STATS frames=120 window=120 mean_ms=16.000 min_ms=16.000 p50_ms=16.000 p95_ms=16.667 p99_ms=16.667 max_ms=16.667 fps=60.00 over_budget=0 budget_ms=16.667",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=interactive_ready seq=5 t_ms=895 delta_ms=280 frames=120 mem_total_bytes=176160768 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=6 t_ms=955 delta_ms=60 frames=120 mem_total_bytes=176160768 over_budget=0",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MEMORY_TOTAL current_bytes=176160768 peak_bytes=192937984",
        "2026-12-30T13:00:00Z [INFO ] telemetry: MEMORY category=executable current_bytes=50331648 peak_bytes=50331648",
    ]
) + "\n"

FATAL_INJECTION = "2026-12-30T13:00:05Z [FATAL] crash: FATAL message=synthetic fatal-path fixture (NOT hardware evidence)\n"

BASE_LOGS = {
    "telemetry.log": FULL_TELEMETRY,
    "fatal_injection.log": FATAL_INJECTION,
    "firstlight.log": "first-light: RESULT PASS\nfirst-light: frame 3 presented 1280x720 rejected=0\n",
    "ui_2d.log": "ui_2d: RESULT PASS\n",
    "audio.log": "audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0\n",
    "video.log": "video: RESULT PASS\n",
    "pad.log": "pad: RESULT PASS\n",
    "saves.log": "saves: RESULT PASS\n",
    "console_commands.log": "console_commands: RESULT PASS\n",
    "cleanup.log": "cleanup: RESULT PASS\n",
}

CAPTURE_EXT = {".png", ".jpg", ".jpeg", ".mp4", ".webm", ".mkv", ".mov"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Verifier:
    def __init__(self, repo: Path, work: Path) -> None:
        self.repo = repo.resolve()
        self.work = work.resolve()
        self.device = self.repo / "scripts" / "ps4" / "device"
        self.probes: list[dict] = []
        self.controls: list[dict] = []
        self._runs = 0

    # ---- process helpers ---------------------------------------------------
    def norm(self, text: str) -> str:
        out = str(text)
        for root, token in ((self.work, "<WORK>"), (self.repo, "<REPO>")):
            raw = str(root)
            out = out.replace(raw.replace("\\", "\\\\"), token)  # JSON-escaped backslashes
            out = out.replace(raw.replace("\\", "/"), token)
            out = out.replace(raw, token)
        # Temp dir names (when --workdir is not given) must never leak into the JSON.
        out = re.sub(r"dgps4_p36_a16_[A-Za-z0-9_]+", "<WORK>", out)
        return out

    def run(self, argv: list[str], timeout: int = 120) -> subprocess.CompletedProcess:
        return subprocess.run(
            argv,
            cwd=str(self.repo),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )

    def script(self, name: str) -> str:
        return str(self.device / name)

    def tail(self, proc: subprocess.CompletedProcess, limit: int = 500) -> dict:
        return {
            "stdout_tail": self.norm(proc.stdout[-limit:]),
            "stderr_tail": self.norm(proc.stderr[-limit:]),
        }

    @staticmethod
    def load_json(text: str) -> dict:
        try:
            value = json.loads(text)
            return value if isinstance(value, dict) else {}
        except (ValueError, TypeError):
            return {}

    # ---- fixture helpers ---------------------------------------------------
    def fresh_run(self, name: str) -> Path:
        run = self.work / name
        proc = self.run(
            [
                sys.executable,
                self.script("device_run.py"),
                "init-run",
                str(run),
                "--run-id",
                f"synth-{name}",
                "--host",
                "192.0.2.10",
                "--full-startup",
                "--json",
            ]
        )
        if proc.returncode != 0:
            raise RuntimeError(f"init-run failed for {name}: {self.norm(proc.stderr)}")
        logs = run / "logs"
        caps = run / "captures"
        logs.mkdir(parents=True, exist_ok=True)
        caps.mkdir(parents=True, exist_ok=True)
        for fname, content in BASE_LOGS.items():
            (logs / fname).write_text(content, encoding="utf-8", newline="\n")
        (caps / "gnm_firstlight.png").write_bytes(png_bytes(2, 2, 0x20))
        (caps / "ui_2d.png").write_bytes(png_bytes(2, 2, 0x20))
        (caps / "video.png").write_bytes(png_bytes(2, 2, 0x20))
        (caps / "video.mp4").write_bytes(VALID_MP4)
        return run

    def create_manifest(self, run: Path) -> int:
        proc = self.run(
            [
                sys.executable,
                self.script("evidence_manifest.py"),
                str(run),
                "--run-id",
                run.name,
                "--note",
                "SYNTHETIC offline fixture for p36 hardening verifier - NOT hardware evidence",
            ]
        )
        return proc.returncode

    def verify(self, run: Path) -> tuple[int, dict, subprocess.CompletedProcess]:
        proc = self.run([sys.executable, self.script("evidence_manifest.py"), str(run), "--verify", "--json"])
        return proc.returncode, self.load_json(proc.stdout), proc

    def evaluate(self, run: Path, *, write: bool = False) -> tuple[int, dict, subprocess.CompletedProcess]:
        argv = [
            sys.executable,
            self.script("device_run.py"),
            "evaluate",
            str(run),
            "--full-startup",
            "--strict-frames",
            "--require-manifest",
            "--json",
        ]
        if not write:
            argv.append("--no-write")
        proc = self.run(argv)
        return proc.returncode, self.load_json(proc.stdout), proc

    def signoff(self, run: Path, out_name: str) -> tuple[int, str, subprocess.CompletedProcess]:
        out_path = run / out_name
        proc = self.run(
            [sys.executable, self.script("device_run.py"), "signoff", str(run), "--out", str(out_path), "--strict"]
        )
        md = out_path.read_text(encoding="utf-8", errors="replace") if out_path.is_file() else ""
        return proc.returncode, md, proc

    def prepare_passing_run(self, name: str) -> tuple[Path, bool, dict]:
        """Fresh synthetic full-startup 10/10 PASS run with a valid manifest + evaluated record."""
        run = self.fresh_run(name)
        man_rc = self.create_manifest(run)
        ver_rc, ver, _ = self.verify(run)
        ev_rc, ev, _ = self.evaluate(run, write=True)
        ok = (
            man_rc == 0
            and ver_rc == 0
            and ver.get("ok") is True
            and ev_rc == 0
            and ev.get("overall") == "pass"
            and ev.get("summary", {}).get("pass") == 10
        )
        info = {
            "manifest_create_rc": man_rc,
            "verify_rc": ver_rc,
            "verify_checked": ver.get("checked"),
            "evaluate_rc": ev_rc,
            "overall": ev.get("overall"),
            "summary": ev.get("summary"),
        }
        return run, ok, info

    def add_probe(
        self,
        pid: str,
        group: str,
        severity: str,
        description: str,
        observed: dict,
        *,
        gap_open: bool,
        fixed_ok: bool,
    ) -> None:
        entry = {
            "id": pid,
            "group": group,
            "severity": severity,
            "description": description,
            "observed": observed,
            "gap_open": bool(gap_open),
            "fixed_ok": bool(fixed_ok),
        }
        self.probes.append(entry)
        state = "REJECTED(fixed)" if fixed_ok else "ACCEPTED(gap open)"
        print(f"  {pid:<38} [{severity:<8}] {state}")

    def add_control(self, cid: str, description: str, ok: bool, observed: dict) -> None:
        self.controls.append({"id": cid, "description": description, "ok": bool(ok), "observed": observed})
        print(f"  {cid:<38} [control ] {'PASS' if ok else 'FAIL'}")

    # ---- groups ------------------------------------------------------------
    def run_controls(self) -> None:
        print("== positive controls ==")
        # C0: shipped selftest
        proc = self.run([sys.executable, self.script("selftest.py")])
        line = [ln for ln in proc.stdout.splitlines() if ln.startswith("SELFTEST ")]
        ok = proc.returncode == 0 and bool(line)
        if ok:
            parts = line[-1].replace("checks passed", "").strip().split(" ")[-1].split("/")
            ok = len(parts) == 2 and parts[0] == parts[1] and int(parts[0]) >= 90
        self.add_control(
            "C0_selftest",
            "scripts/ps4/device/selftest.py exits 0 with N/N >= 90",
            ok,
            {"exit": proc.returncode, "summary": line[-1] if line else "", **({} if ok else self.tail(proc))},
        )

        # C1: probe_run selftest
        proc = self.run([sys.executable, self.script("probe_run.py"), "selftest"])
        lines = [ln.strip() for ln in proc.stdout.splitlines() if "checks passed" in ln]
        ok = proc.returncode == 0 and any(ln.endswith("18/18 checks passed") for ln in lines)
        self.add_control(
            "C1_probe_run_selftest",
            "scripts/ps4/device/probe_run.py selftest exits 0 with 18/18 checks",
            ok,
            {"exit": proc.returncode, "summary": lines[-1] if lines else "", **({} if ok else self.tail(proc))},
        )

        # C2: full positive pipeline manifest -> verify -> evaluate -> signoff -> verify
        run = self.fresh_run("ctrl_pass_pipeline")
        man_rc = self.create_manifest(run)
        ver_rc, ver, _ = self.verify(run)
        ev_rc, ev, ev_proc = self.evaluate(run, write=True)
        so_rc, md, so_proc = self.signoff(run, "signoff.md")
        ver2_rc, ver2, _ = self.verify(run)
        ok = (
            man_rc == 0
            and ver_rc == 0
            and ver.get("ok") is True
            and ver.get("checked") == 14
            and ev_rc == 0
            and ev.get("overall") == "pass"
            and ev.get("summary", {}).get("pass") == 10
            and ev.get("manifest", {}).get("status") == "ok"
            and so_rc == 0
            and "Overall: **PASS**" in md
            and ver2_rc == 0
            and ver2.get("ok") is True
        )
        obs = {
            "manifest_create_rc": man_rc,
            "verify_rc": ver_rc,
            "verify_ok": ver.get("ok"),
            "verify_checked": ver.get("checked"),
            "evaluate_rc": ev_rc,
            "overall": ev.get("overall"),
            "summary": ev.get("summary"),
            "signoff_rc": so_rc,
            "signoff_overall_pass": "Overall: **PASS**" in md,
            "verify_after_signoff_rc": ver2_rc,
            "verify_after_signoff_ok": ver2.get("ok"),
        }
        if not ok:
            obs.update(self.tail(ev_proc))
            obs.update(self.tail(so_proc))
        self.add_control(
            "C2_full_pass_pipeline",
            "synthetic full-startup 10/10 PASS run: manifest(14) -> verify -> evaluate exit 0 -> signoff --strict exit 0 -> verify still ok",
            ok,
            obs,
        )

        # C3: valid JPEG capture accepted for ui_2d
        run = self.fresh_run("ctrl_valid_jpeg")
        (run / "captures" / "ui_2d.png").unlink()
        (run / "captures" / "ui_2d.jpg").write_bytes(VALID_JPEG)
        man_rc = self.create_manifest(run)
        ev_rc, ev, ev_proc = self.evaluate(run)
        ok = (
            man_rc == 0
            and ev_rc == 0
            and ev.get("overall") == "pass"
            and ev.get("subsystems", {}).get("ui_2d", {}).get("status") == "pass"
        )
        obs = {"manifest_create_rc": man_rc, "evaluate_rc": ev_rc, "overall": ev.get("overall"), "ui_2d": ev.get("subsystems", {}).get("ui_2d")}
        if not ok:
            obs.update(self.tail(ev_proc))
        self.add_control(
            "C3_valid_jpeg_capture_accepted",
            "664-byte valid 2x2 baseline JPEG accepted as captures/ui_2d.jpg (ui_2d=pass, overall=pass)",
            ok,
            obs,
        )

        # C4: valid MP4 capture accepted for video
        run = self.fresh_run("ctrl_valid_mp4")
        (run / "captures" / "video.png").unlink()
        man_rc = self.create_manifest(run)
        ev_rc, ev, ev_proc = self.evaluate(run)
        ok = (
            man_rc == 0
            and ev_rc == 0
            and ev.get("overall") == "pass"
            and ev.get("subsystems", {}).get("video", {}).get("status") == "pass"
        )
        obs = {"manifest_create_rc": man_rc, "evaluate_rc": ev_rc, "overall": ev.get("overall"), "video": ev.get("subsystems", {}).get("video")}
        if not ok:
            obs.update(self.tail(ev_proc))
        self.add_control(
            "C4_valid_mp4_capture_accepted",
            "152-byte structurally valid ftyp+moov(mvhd)+mdat MP4 accepted as captures/video.mp4 (video=pass, overall=pass)",
            ok,
            obs,
        )

        # C5: tamper -> re-evaluate (writes FAIL record) -> signoff --strict exits 2
        run, base_ok, base_info = self.prepare_passing_run("ctrl_reevaluate_after_tamper")
        with (run / "logs" / "cleanup.log").open("ab") as handle:
            handle.write(b"post-evaluate-tamper\n")
        ver_rc, ver, _ = self.verify(run)
        ev_rc, ev, _ = self.evaluate(run, write=True)
        so_rc, md, _ = self.signoff(run, "signoff_after_reeval.md")
        ok = (
            base_ok
            and ver_rc == 2
            and ev_rc == 2
            and ev.get("overall") == "fail"
            and so_rc == 2
            and "Overall: **PASS**" not in md
        )
        self.add_control(
            "C5_tamper_reevaluate_then_signoff_fails",
            "after tamper + evaluate (write) -> exit 2 overall=fail; signoff --strict exit 2 (no PASS claim)",
            ok,
            {"baseline": base_info, "verify_rc": ver_rc, "evaluate_rc": ev_rc, "overall": ev.get("overall"), "signoff_rc": so_rc},
        )

    # ---- HARDEN-1 ----------------------------------------------------------
    def harden1_probe(self, pid: str, desc: str, mutate, severity: str = "core") -> None:
        name = f"h1_{pid.lower()}"
        run, base_ok, base_info = self.prepare_passing_run(name)
        if not base_ok:
            self.add_probe(pid, "HARDEN-1", severity, desc, {"baseline": base_info, "error": "baseline pass run did not evaluate PASS"}, gap_open=True, fixed_ok=False)
            return
        mutation = mutate(run)
        ver_rc, ver, ver_proc = self.verify(run)
        so_rc, md, so_proc = self.signoff(run, "signoff_tampered.md")
        pass_claim = ("Overall: **PASS**" in md) or ("Overall: **PASS**" in so_proc.stdout) or ("overall=PASS" in so_proc.stdout)
        rejected = ver_rc != 0 and ver.get("ok") is not True and so_rc != 0 and not pass_claim
        gap_open = so_rc == 0 or pass_claim
        obs = {
            "mutation": mutation,
            "verify_rc": ver_rc,
            "verify_ok": ver.get("ok"),
            "verify_mismatched": len(ver.get("mismatched", [])),
            "verify_extra": len(ver.get("extra", [])),
            "verify_missing": len(ver.get("missing", [])),
            "signoff_rc": so_rc,
            "signoff_pass_claim": pass_claim,
            "signoff_stdout": self.norm(so_proc.stdout.strip())[-200:],
        }
        if not rejected:
            obs["verify_stdout_tail"] = self.norm(ver_proc.stdout[-300:])
            obs["signoff_stderr_tail"] = self.norm(so_proc.stderr[-300:])
        self.add_probe(pid, "HARDEN-1", severity, desc, obs, gap_open=gap_open, fixed_ok=rejected)

    def harden1_rehash_probe(self, pid: str, desc: str, mutate, severity: str = "core") -> None:
        name = f"h1_{pid.lower()}"
        run, base_ok, base_info = self.prepare_passing_run(name)
        if not base_ok:
            self.add_probe(pid, "HARDEN-1", severity, desc, {"baseline": base_info, "error": "baseline pass run did not evaluate PASS"}, gap_open=True, fixed_ok=False)
            return
        mutation = mutate(run)
        ver_rc, ver, _ = self.verify(run)
        so_rc, md, so_proc = self.signoff(run, "signoff_rehashed.md")
        pass_claim = ("Overall: **PASS**" in md) or ("Overall: **PASS**" in so_proc.stdout) or ("overall=PASS" in so_proc.stdout)
        rejected = ver_rc == 0 and ver.get("ok") is True and so_rc != 0 and not pass_claim
        gap_open = so_rc == 0 or pass_claim
        obs = {
            "mutation": mutation,
            "verify_rc": ver_rc,
            "verify_ok": ver.get("ok"),
            "verify_checked": ver.get("checked"),
            "signoff_rc": so_rc,
            "signoff_pass_claim": pass_claim,
            "signoff_stdout": self.norm(so_proc.stdout.strip())[-200:],
        }
        if not rejected:
            obs["signoff_stderr_tail"] = self.norm(so_proc.stderr[-300:])
        self.add_probe(pid, "HARDEN-1", severity, desc, obs, gap_open=gap_open, fixed_ok=rejected)

    def run_harden1(self) -> None:
        print("== HARDEN-1: stale run_record accepted by signoff --strict after post-evaluate tamper ==")

        def append_log(run: Path) -> str:
            with (run / "logs" / "cleanup.log").open("ab") as handle:
                handle.write(b"post-evaluate-tamper\n")
            return "append 22 bytes to logs/cleanup.log after PASS evaluate"

        def replace_capture(run: Path) -> str:
            (run / "captures" / "ui_2d.png").write_bytes(png_bytes(3, 3, 0x80))
            return "replace captures/ui_2d.png with a different valid 3x3 PNG after PASS evaluate"

        def delete_file(run: Path) -> str:
            (run / "logs" / "pad.log").unlink()
            return "delete logs/pad.log after PASS evaluate"

        def add_extra(run: Path) -> str:
            (run / "logs" / "extra_unlisted.log").write_text("extra unlisted evidence line\n", encoding="utf-8", newline="\n")
            return "add unlisted logs/extra_unlisted.log after PASS evaluate"

        self.harden1_probe(
            "H1-A_append_log_then_signoff",
            "append to logs/cleanup.log after PASS evaluate -> manifest verify exit 2, signoff --strict must exit nonzero without PASS",
            append_log,
        )
        self.harden1_probe(
            "H1-B_replace_capture_then_signoff",
            "replace captures/ui_2d.png with different valid PNG after PASS evaluate -> manifest verify exit 2, signoff --strict must exit nonzero",
            replace_capture,
        )
        self.harden1_probe(
            "H1-C_delete_file_then_signoff",
            "delete logs/pad.log after PASS evaluate -> manifest verify exit 2, signoff --strict must exit nonzero",
            delete_file,
        )
        self.harden1_probe(
            "H1-D_add_extra_then_signoff",
            "add unlisted logs/extra_unlisted.log after PASS evaluate -> manifest verify exit 2, signoff --strict must exit nonzero",
            add_extra,
        )

        # Rehashed-manifest variants: evidence is tampered into a FAILING state and the
        # manifest is regenerated, so manifest verify passes; only re-evaluating the
        # evidence inside signoff --strict can catch the stale PASS run_record.
        def rehash_fail_marker(run: Path) -> str:
            with (run / "logs" / "ui_2d.log").open("ab") as handle:
                handle.write(b"ui_2d: RESULT FAIL\n")
            self.create_manifest(run)
            return "append 'ui_2d: RESULT FAIL' to logs/ui_2d.log, then regenerate manifest (verify ok)"

        def rehash_delete_log(run: Path) -> str:
            (run / "logs" / "pad.log").unlink()
            self.create_manifest(run)
            return "delete logs/pad.log, then regenerate manifest (verify ok)"

        self.harden1_rehash_probe(
            "H1-E_rehashed_fail_marker_signoff",
            "append 'ui_2d: RESULT FAIL' + regenerate manifest (verify ok) after PASS evaluate -> signoff --strict must exit nonzero without PASS",
            rehash_fail_marker,
        )
        self.harden1_rehash_probe(
            "H1-F_rehashed_deleted_log_signoff",
            "delete logs/pad.log + regenerate manifest (verify ok) after PASS evaluate -> signoff --strict must exit nonzero without PASS",
            rehash_delete_log,
        )

    # ---- HARDEN-2 ----------------------------------------------------------
    def manifest_inject(self, run: Path, entries: list[dict]) -> None:
        mp = run / "evidence_manifest.json"
        manifest = json.loads(mp.read_text(encoding="utf-8"))
        manifest["files"].extend(entries)
        manifest["file_count"] = len(manifest["files"])
        mp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")

    def harden2_probe(self, pid: str, desc: str, entry_builder, severity: str = "core") -> None:
        name = f"h2_{pid.lower()}"
        run, base_ok, base_info = self.prepare_passing_run(name)
        if not base_ok:
            self.add_probe(pid, "HARDEN-2", severity, desc, {"baseline": base_info, "error": "baseline pass run did not evaluate PASS"}, gap_open=True, fixed_ok=False)
            return
        outside = run.parent / "outside_evidence_agent16.txt"
        outside.write_text("SYNTHETIC outside evidence file for HARDEN-2 probe\n", encoding="utf-8", newline="\n")
        entry = entry_builder(run, outside)
        self.manifest_inject(run, [entry])
        ver_rc, ver, ver_proc = self.verify(run)
        ev_rc, ev, ev_proc = self.evaluate(run, write=False)
        rejected = ver_rc != 0 and ver.get("ok") is not True and ev_rc != 0
        gap_open = ver_rc == 0 or ev_rc == 0
        obs = {
            "injected_path": self.norm(entry["path"]),
            "injected_bytes": entry["bytes"],
            "verify_rc": ver_rc,
            "verify_ok": ver.get("ok"),
            "verify_checked": ver.get("checked"),
            "verify_errors": [self.norm(e) for e in ver.get("errors", [])][:3],
            "evaluate_rc": ev_rc,
            "evaluate_overall": ev.get("overall"),
            "evaluate_manifest_status": ev.get("manifest", {}).get("status"),
        }
        if not rejected:
            obs["verify_stdout_tail"] = self.norm(ver_proc.stdout[-300:])
            obs["evaluate_stdout_tail"] = self.norm(ev_proc.stdout[-300:])
        self.add_probe(pid, "HARDEN-2", severity, desc, obs, gap_open=gap_open, fixed_ok=rejected)

    def run_harden2(self) -> None:
        print("== HARDEN-2: evidence manifest accepts entries outside the run root ==")

        def entry_for(path: str, outside: Path) -> dict:
            data = outside.read_bytes()
            return {"path": path, "bytes": len(data), "sha256": sha256_bytes(data)}

        self.harden2_probe(
            "H2-A_dotdot_parent",
            "manifest entry ../outside_evidence_agent16.txt -> verify must exit 2 (ok=false) and evaluate must exit 2",
            lambda run, outside: entry_for("../outside_evidence_agent16.txt", outside),
        )
        self.harden2_probe(
            "H2-B_dotdot_nested",
            "manifest entry logs/../../outside_evidence_agent16.txt -> verify must exit 2 and evaluate must exit 2",
            lambda run, outside: entry_for("logs/../../outside_evidence_agent16.txt", outside),
        )
        self.harden2_probe(
            "H2-C_absolute_posix",
            "manifest entry with absolute forward-slash path outside run root -> verify must exit 2 and evaluate must exit 2",
            lambda run, outside: entry_for(outside.resolve().as_posix(), outside),
        )
        self.harden2_probe(
            "H2-D_absolute_native",
            "manifest entry with absolute native path outside run root -> verify must exit 2 and evaluate must exit 2",
            lambda run, outside: entry_for(str(outside.resolve()), outside),
        )
        self.harden2_probe(
            "H2-E_backslash_traversal",
            "manifest entry ..\\\\outside_evidence_agent16.txt -> verify must exit 2 and evaluate must exit 2",
            lambda run, outside: entry_for("..\\outside_evidence_agent16.txt", outside),
        )
        # extended: duplicate path entry (not a containment escape, but non-canonical manifest)
        self.harden2_probe(
            "H2-F_duplicate_entry",
            "extended: duplicate manifest entry for logs/pad.log -> recommended reject (verify exit 2)",
            lambda run, outside: {
                "path": "logs/pad.log",
                "bytes": (run / "logs" / "pad.log").stat().st_size,
                "sha256": sha256_file(run / "logs" / "pad.log"),
            },
            severity="extended",
        )

    # ---- HARDEN-3 ----------------------------------------------------------
    def harden3_probe(
        self,
        pid: str,
        desc: str,
        subsystem: str,
        mutate_captures,
        severity: str = "core",
    ) -> None:
        name = f"h3_{pid.lower()}"
        run = self.fresh_run(name)
        mutation = mutate_captures(run)
        man_rc = self.create_manifest(run)
        ev_rc, ev, ev_proc = self.evaluate(run, write=False)
        sub = ev.get("subsystems", {}).get(subsystem, {})
        rejected = (
            man_rc == 0
            and ev_rc == 2
            and ev.get("overall") == "fail"
            and sub.get("status") == "fail"
        )
        gap_open = ev_rc == 0 and sub.get("status") == "pass"
        obs = {
            "mutation": mutation,
            "manifest_create_rc": man_rc,
            "evaluate_rc": ev_rc,
            "overall": ev.get("overall"),
            "subsystem": subsystem,
            "subsystem_status": sub.get("status"),
            "subsystem_reasons": sub.get("reasons"),
            "summary": ev.get("summary"),
        }
        if not rejected:
            obs["evaluate_stdout_tail"] = self.norm(ev_proc.stdout[-300:])
        self.add_probe(pid, "HARDEN-3", severity, desc, obs, gap_open=gap_open, fixed_ok=rejected)

    def run_harden3(self) -> None:
        print("== HARDEN-3: capture validation is magic-only (truncated captures pass) ==")

        def set_capture(remove: list[str], new_name: str, data: bytes):
            def mutate(run: Path) -> str:
                for name in remove:
                    target = run / "captures" / name
                    if target.exists():
                        target.unlink()
                (run / "captures" / new_name).write_bytes(data)
                return f"captures/{new_name} = {len(data)} bytes ({data[:8].hex()})"

            return mutate

        self.harden3_probe(
            "H3-A_png_9byte_ui2d",
            "9-byte PNG signature+0x00 as captures/ui_2d.png -> ui_2d must fail, evaluate exit 2",
            "ui_2d",
            set_capture(["ui_2d.png"], "ui_2d.png", PNG_9BYTE),
        )
        self.harden3_probe(
            "H3-B_png_truncated_ihdr_ui2d",
            "PNG signature + truncated IHDR chunk (declares 13 bytes, 10 present) as captures/ui_2d.png -> ui_2d must fail",
            "ui_2d",
            set_capture(["ui_2d.png"], "ui_2d.png", PNG_TRUNCATED_IHDR),
        )
        self.harden3_probe(
            "H3-C_png_signature_only_ui2d",
            "8-byte PNG signature only as captures/ui_2d.png -> ui_2d must fail",
            "ui_2d",
            set_capture(["ui_2d.png"], "ui_2d.png", PNG_SIG_ONLY),
        )
        self.harden3_probe(
            "H3-F_jpeg_truncated_ui2d",
            "28-byte truncated JPEG header (SOI+APP0, no SOF/SOS/EOI) as captures/ui_2d.jpg -> ui_2d must fail",
            "ui_2d",
            set_capture(["ui_2d.png"], "ui_2d.jpg", JPEG_TRUNCATED),
        )
        self.harden3_probe(
            "H3-H_mp4_ftyp_only_video",
            "24-byte ftyp-only box as captures/video.mp4 (video.png removed) -> video must fail",
            "video",
            set_capture(["video.png", "video.mp4"], "video.mp4", MP4_FTYP_ONLY),
        )
        self.harden3_probe(
            "H3-I_mp4_truncated_box_video",
            "12-byte truncated ftyp box (declares size 24) as captures/video.mp4 (video.png removed) -> video must fail",
            "video",
            set_capture(["video.png", "video.mp4"], "video.mp4", MP4_FTYP_TRUNCATED),
        )
        # extended structural variants
        self.harden3_probe(
            "H3-D_png_no_idat_ext",
            "extended: valid PNG signature+IHDR+IEND but no IDAT chunk as captures/ui_2d.png -> should fail",
            "ui_2d",
            set_capture(["ui_2d.png"], "ui_2d.png", png_no_idat()),
            severity="extended",
        )
        self.harden3_probe(
            "H3-E_png_bad_ihdr_crc_ext",
            "extended: PNG with valid IDAT/IEND but corrupted IHDR CRC as captures/ui_2d.png -> should fail",
            "ui_2d",
            set_capture(["ui_2d.png"], "ui_2d.png", png_bad_ihdr_crc()),
            severity="extended",
        )
        self.harden3_probe(
            "H3-G_jpeg_soi_eoi_only_ext",
            "extended: 4-byte JPEG SOI+EOI only as captures/ui_2d.jpg -> should fail",
            "ui_2d",
            set_capture(["ui_2d.png"], "ui_2d.jpg", b"\xff\xd8\xff\xd9"),
            severity="extended",
        )
        self.harden3_probe(
            "H3-J_webm_ebml_header_only_ext",
            "extended: 8-byte EBML header-only payload as captures/video.webm (video.png removed) -> should fail",
            "video",
            set_capture(["video.png", "video.mp4"], "video.webm", b"\x1a\x45\xdf\xa3\x01\x00\x00\x00"),
            severity="extended",
        )

        def invalid_mp4_next_to_valid_png(run: Path) -> str:
            (run / "captures" / "video.mp4").write_bytes(MP4_FTYP_ONLY)
            return "valid captures/video.png kept + captures/video.mp4 = 24-byte ftyp-only"

        self.harden3_probe(
            "H3-K_invalid_mp4_next_to_valid_png_ext",
            "extended: valid video.png alongside invalid ftyp-only video.mp4 -> invalid capture present should fail video gate",
            "video",
            invalid_mp4_next_to_valid_png,
            severity="extended",
        )
        self.harden3_probe(
            "H3-L_png_9byte_firstlight",
            "9-byte PNG signature+0x00 as captures/gnm_firstlight.png -> gnm_firstlight must fail",
            "gnm_firstlight",
            set_capture(["gnm_firstlight.png"], "gnm_firstlight.png", PNG_9BYTE),
        )

    # ---- summary -----------------------------------------------------------
    def run_all(self) -> dict:
        self.run_controls()
        self.run_harden1()
        self.run_harden2()
        self.run_harden3()

        def group_summary(group: str) -> dict:
            items = [p for p in self.probes if p["group"] == group]
            core = [p for p in items if p["severity"] == "core"]
            ext = [p for p in items if p["severity"] == "extended"]
            return {
                "core_total": len(core),
                "core_rejected": sum(1 for p in core if p["fixed_ok"]),
                "core_gap_open": sum(1 for p in core if p["gap_open"]),
                "extended_total": len(ext),
                "extended_rejected": sum(1 for p in ext if p["fixed_ok"]),
                "extended_gap_open": sum(1 for p in ext if p["gap_open"]),
            }

        hardening = {g: group_summary(g) for g in ("HARDEN-1", "HARDEN-2", "HARDEN-3")}
        core_total = sum(h["core_total"] for h in hardening.values())
        core_rejected = sum(h["core_rejected"] for h in hardening.values())
        core_open = sum(h["core_gap_open"] for h in hardening.values())
        ext_total = sum(h["extended_total"] for h in hardening.values())
        ext_rejected = sum(h["extended_rejected"] for h in hardening.values())
        ext_open = sum(h["extended_gap_open"] for h in hardening.values())
        controls_passed = sum(1 for c in self.controls if c["ok"])
        controls_total = len(self.controls)

        if controls_passed != controls_total:
            verdict = "CONTROLS_FAILED"
        elif core_open > 0:
            verdict = "GAPS_OPEN"
        else:
            verdict = "FIXED"

        scripts = {}
        for name in ("device_run.py", "evidence_manifest.py", "selftest.py", "telemetry_check.py", "probe_run.py"):
            path = self.device / name
            if path.is_file():
                scripts[name] = {"bytes": path.stat().st_size, "sha256": sha256_file(path)}

        head = None
        try:
            proc = subprocess.run(
                ["git", "-C", str(self.repo), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
            if proc.returncode == 0:
                head = proc.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            head = None

        return {
            "schema": SCHEMA,
            "verifier": "tools/ps4/release_gate/p36_hardening_verify_agent16.py",
            "verifier_version": VERIFIER_VERSION,
            "repo_head": head,
            "device_scripts": scripts,
            "platform": {"python": platform.python_version(), "system": platform.system()},
            "summary": {
                "verdict": verdict,
                "core_total": core_total,
                "core_rejected": core_rejected,
                "core_gap_open": core_open,
                "extended_total": ext_total,
                "extended_rejected": ext_rejected,
                "extended_gap_open": ext_open,
                "controls_total": controls_total,
                "controls_passed": controls_passed,
                "hardening": hardening,
                "open_core_probes": [p["id"] for p in self.probes if p["severity"] == "core" and not p["fixed_ok"]],
                "open_extended_probes": [p["id"] for p in self.probes if p["severity"] == "extended" and not p["fixed_ok"]],
            },
            "controls": self.controls,
            "probes": self.probes,
        }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="p36 agent-16 HARDEN-1/2/3 negative-control verifier (synthetic fixtures only)")
    parser.add_argument("--repo-root", help="checkout to verify (default: repo containing this script)")
    parser.add_argument("--out", help="write the deterministic JSON report to this file")
    parser.add_argument("--json", action="store_true", help="print the JSON report to stdout instead of the summary")
    parser.add_argument("--workdir", help="keep synthetic fixtures in this directory (default: temp dir, removed)")
    parser.add_argument("--allow-open-gaps", action="store_true", help="exit 0 even when GAPS_OPEN/CONTROLS_FAILED (baseline recording)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    here = Path(__file__).resolve()
    repo = Path(args.repo_root).resolve() if args.repo_root else here.parents[3]
    device = repo / "scripts" / "ps4" / "device"
    required = ("device_run.py", "evidence_manifest.py", "selftest.py", "telemetry_check.py", "probe_run.py")
    missing = [name for name in required if not (device / name).is_file()]
    if missing:
        print(f"ERROR: repo root {repo} missing scripts/ps4/device/{', '.join(missing)}", file=sys.stderr)
        return 1

    tmp_ctx = None
    if args.workdir:
        work = Path(args.workdir).resolve()
        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True, exist_ok=True)
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="dgps4_p36_a16_")
        work = Path(tmp_ctx.name)
    try:
        print(f"repo_root={repo}")
        verifier = Verifier(repo, work)
        report = verifier.run_all()
    except Exception as exc:  # noqa: BLE001 - report as usage/IO error, never crash silently
        print(f"ERROR: verifier failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()

    summary = report["summary"]
    print(
        f"VERDICT {summary['verdict']} core_rejected={summary['core_rejected']}/{summary['core_total']} "
        f"extended_rejected={summary['extended_rejected']}/{summary['extended_total']} "
        f"controls={summary['controls_passed']}/{summary['controls_total']}"
    )
    for group, stats in summary["hardening"].items():
        print(
            f"  {group}: core_rejected={stats['core_rejected']}/{stats['core_total']} "
            f"core_gap_open={stats['core_gap_open']} extended_rejected={stats['extended_rejected']}/{stats['extended_total']}"
        )
    if summary["open_core_probes"]:
        print("  open_core_probes: " + ", ".join(summary["open_core_probes"]))
    if summary["open_extended_probes"]:
        print("  open_extended_probes: " + ", ".join(summary["open_extended_probes"]))

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"WROTE {out_path} sha256={sha256_file(out_path)}")
    if args.json:
        print(json.dumps(report, indent=2))

    if args.allow_open_gaps:
        return 0
    return 0 if summary["verdict"] == "FIXED" else 2


if __name__ == "__main__":
    sys.exit(main())
