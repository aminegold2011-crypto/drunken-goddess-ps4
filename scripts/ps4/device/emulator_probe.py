#!/usr/bin/env python3
"""Host probe and timeout-bounded runner for PS4 emulator feasibility tests.

Subcommands:
  host      Inspect this machine (OS, CPU/RAM, GPU adapters, Vulkan ICDs,
            optional `vulkaninfo --summary`) and classify emulator suitability.
  run       Run an emulator executable under a timeout, keep raw stdout/stderr
            files with SHA-256 hashes, scan for boot/crash markers/imports and
            write <label>.result.json.  Host feasibility evidence only: never
            writes console pass markers or hardware evidence.
  selftest  Offline self-test using synthetic child processes (no emulator,
            no network, no console).

Exit codes:
  host:      0 probe completed (classification may be software_only /
             vulkan_unavailable); 2 explicit --vulkaninfo path missing/unusable
  run:       0 probe recorded (even if the emulator crashed or timed out);
             2 emulator executable missing or failed to launch; 1 usage/IO
  selftest:  0 all checks passed; 1 a check failed

The honest scope: emulator runs are host-side feasibility evidence only.  They
are never a substitute for PS4 hardware evidence collected by hw_run.py /
device_run.py and must not be committed as console pass evidence.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_HOST = "dgps4.emulator_host_probe.v1"
SCHEMA_RUN = "dgps4.emulator_run_probe.v1"
SCHEMA_SELFTEST = "dgps4.emulator_probe_selftest.v1"

DEFAULT_MARKERS: tuple[tuple[str, str], ...] = (
    ("process_start", r"MILESTONE\s+name=process_start\b"),
    ("platform_ready", r"MILESTONE\s+name=platform_ready\b"),
    ("package_ready", r"MILESTONE\s+name=package_ready\b"),
    ("title_ready", r"MILESTONE\s+name=title_ready\b"),
    ("interactive_ready", r"MILESTONE\s+name=interactive_ready\b"),
    ("startup_complete", r"MILESTONE\s+name=startup_complete\b"),
    ("frame_stats", r"FRAME_STATS\b"),
    ("first_light_result", r"first-light:\s*RESULT\s+(?:PASS|FAIL)"),
    ("ui_2d_result", r"ui_2d:\s*RESULT\s+(?:PASS|FAIL)"),
    ("audio_result", r"audio:\s*RESULT\s+(?:PASS|FAIL)"),
    ("pad_result", r"pad:\s*RESULT\s+(?:PASS|FAIL)"),
    ("video_result", r"video:\s*RESULT\s+(?:PASS|FAIL)"),
    ("saves_result", r"saves?:\s*RESULT\s+(?:PASS|FAIL)"),
    ("console_commands_result", r"console_commands:\s*RESULT\s+(?:PASS|FAIL)"),
    ("cleanup_result", r"cleanup:\s*RESULT\s+(?:PASS|FAIL)"),
    ("probe_result", r"probe:\s*RESULT\s+(?:PASS|FAIL)"),
)

RE_UNIMPLEMENTED_IMPORT = re.compile(r"nop nid:([^\s:]+):([0-9A-Fa-f]+):([^\s\r\n]+)")
RE_INSTANCE_VERSION = re.compile(r"Vulkan Instance Version:\s*(\S+)")
RE_GPU_HEADER = re.compile(r"^\s*GPU(\d+):\s*$")
RE_KV = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$")
FRAME_LINE_LIMIT = 360


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def read_text_limited(path: Path, limit: int = 8 * 1024 * 1024) -> str:
    with path.open("rb") as handle:
        raw = handle.read(limit)
    return raw.decode("utf-8", "replace")


def parse_vulkaninfo_summary(text: str) -> dict[str, Any]:
    """Extract instance version and physical devices from `vulkaninfo --summary`."""
    instance = ""
    match = RE_INSTANCE_VERSION.search(text)
    if match:
        instance = match.group(1)
    devices: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in text.splitlines():
        header = RE_GPU_HEADER.match(line)
        if header:
            current = {"gpu_index": header.group(1)}
            devices.append(current)
            continue
        if current is not None:
            if not line.strip():
                current = None
                continue
            kv = RE_KV.match(line)
            if kv:
                current[kv.group(1)] = kv.group(2).strip()
    gpu_kind = "no_vulkan_device"
    if devices:
        def is_hardware(dev: dict[str, str]) -> bool:
            dtype = (dev.get("deviceType") or "").upper()
            if "CPU" in dtype:
                return False
            return any(tag in dtype for tag in ("GPU", "ACCELERATOR"))

        gpu_kind = "hardware_gpu" if any(is_hardware(d) for d in devices) else "software_cpu"
    suitability = {
        "hardware_gpu": "hardware_gpu",
        "software_cpu": "software_only",
        "no_vulkan_device": "no_vulkan_device",
    }[gpu_kind]
    return {
        "instance_version": instance,
        "devices": devices,
        "gpu_kind": gpu_kind,
        "suitability": suitability,
    }


def _windows_memory_gb() -> float | None:
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return round(stat.ullTotalPhys / (1024 ** 3), 2)
    except Exception:
        return None
    return None


def _windows_gpu_adapters() -> list[dict[str, str]]:
    script = (
        "Get-CimInstance Win32_VideoController | "
        "Select-Object Name,DriverVersion,AdapterRAM | ConvertTo-Json -Compress"
    )
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        data = [data]
    adapters: list[dict[str, str]] = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                adapters.append(
                    {
                        "name": str(item.get("Name", "")),
                        "driver_version": str(item.get("DriverVersion", "")),
                        "adapter_ram": str(item.get("AdapterRAM", "")),
                    }
                )
    return adapters


def _windows_vulkan_icds() -> list[str]:
    try:
        import winreg  # type: ignore

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Khronos\Vulkan\Drivers") as key:
            values: list[str] = []
            index = 0
            while True:
                try:
                    name, value, _kind = winreg.EnumValue(key, index)
                except OSError:
                    break
                values.append(f"{name}={value}")
                index += 1
            return sorted(values)
    except Exception:
        return []


def _linux_memory_gb() -> float | None:
    try:
        text = Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace")
        match = re.search(r"^MemTotal:\s+(\d+)\s+kB", text, re.MULTILINE)
        if match:
            return round(int(match.group(1)) / (1024 * 1024), 2)
    except OSError:
        return None
    return None


def _linux_vulkan_icds() -> list[str]:
    found: list[str] = []
    for base in ("/usr/share/vulkan/icd.d", "/etc/vulkan/icd.d"):
        path = Path(base)
        if path.is_dir():
            for entry in sorted(path.glob("*.json")):
                found.append(str(entry))
    return found


def _cpu_model() -> str:
    if sys.platform.startswith("linux"):
        try:
            text = Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace")
            match = re.search(r"^model name\s*:\s*(.+)$", text, re.MULTILINE)
            if match:
                return match.group(1).strip()
        except OSError:
            pass
    env = os.environ.get("PROCESSOR_IDENTIFIER", "")
    return platform.processor() or env or ""


def run_vulkaninfo(vulkaninfo: str, timeout: float = 30.0) -> dict[str, Any]:
    record: dict[str, Any] = {
        "path": vulkaninfo,
        "ok": False,
        "exit_code": None,
        "duration_s": None,
        "error": "",
        "stdout_bytes": 0,
        "stdout_sha256": "",
        "stdout": "",
    }
    try:
        started = time.monotonic()
        proc = subprocess.run(
            [vulkaninfo, "--summary"],
            capture_output=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
        record["duration_s"] = round(time.monotonic() - started, 2)
    except FileNotFoundError:
        record["error"] = "vulkaninfo executable not found"
        return record
    except PermissionError as exc:
        record["error"] = f"vulkaninfo not executable: {exc}"
        return record
    except subprocess.TimeoutExpired:
        record["error"] = f"vulkaninfo timed out after {timeout}s"
        return record
    except OSError as exc:
        record["error"] = str(exc)
        return record
    record["exit_code"] = proc.returncode
    record["stdout_bytes"] = len(proc.stdout)
    record["stdout_sha256"] = hashlib.sha256(proc.stdout).hexdigest()
    text = proc.stdout.decode("utf-8", "replace")
    record["stdout"] = text
    record["ok"] = proc.returncode == 0 and "Vulkan Instance Version:" in text
    if proc.returncode != 0:
        tail = text.strip().splitlines()[-3:] if text.strip() else []
        err = proc.stderr.decode("utf-8", "replace").strip().splitlines()[-3:]
        record["error"] = " | ".join(tail + err)[:500] or f"vulkaninfo exited {proc.returncode}"
    return record


def collect_host_info(
    vulkaninfo_path: str = "",
    use_powershell: bool = True,
) -> dict[str, Any]:
    """Collect local host facts.  No network sockets are opened."""
    info: dict[str, Any] = {
        "schema": SCHEMA_HOST,
        "collected_utc": utc_now(),
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "cpu": {
            "logical_count": os.cpu_count() or 0,
            "model": _cpu_model(),
        },
        "memory_gb": None,
        "gpu_adapters": [],
        "vulkan_icds": [],
        "display_env": {
            "DISPLAY": os.environ.get("DISPLAY", ""),
            "WAYLAND_DISPLAY": os.environ.get("WAYLAND_DISPLAY", ""),
            "SESSIONNAME": os.environ.get("SESSIONNAME", ""),
        },
        "vulkaninfo": None,
        "vulkan": {
            "instance_version": "",
            "devices": [],
            "gpu_kind": "vulkan_unavailable",
            "suitability": "vulkan_unavailable",
        },
        "linux_runtime_hints": {
            "wsl": False,
            "docker": shutil.which("docker") is not None,
            "xvfb_run": shutil.which("xvfb-run") is not None,
            "vulkaninfo": shutil.which("vulkaninfo") is not None,
        },
    }
    if os.name == "nt":
        info["memory_gb"] = _windows_memory_gb()
        if use_powershell:
            info["gpu_adapters"] = _windows_gpu_adapters()
        info["vulkan_icds"] = _windows_vulkan_icds()
    else:
        info["memory_gb"] = _linux_memory_gb()
        info["vulkan_icds"] = _linux_vulkan_icds()

    chosen = vulkaninfo_path.strip()
    if not chosen:
        chosen = shutil.which("vulkaninfo") or ""
    if chosen:
        vk = run_vulkaninfo(chosen)
        summary_text = vk.pop("stdout", "")
        info["vulkaninfo"] = vk
        if vk["ok"]:
            parsed = parse_vulkaninfo_summary(summary_text)
            info["vulkan"] = parsed
            info["vulkan"]["device_count"] = len(parsed["devices"])
        else:
            info["vulkan"] = {
                "instance_version": "",
                "devices": [],
                "gpu_kind": "vulkan_unavailable",
                "suitability": "vulkan_unavailable",
                "error": vk.get("error", ""),
            }
    else:
        info["vulkan"]["error"] = "no vulkaninfo executable found in PATH (pass --vulkaninfo PATH)"
    return info


def _compile_markers(extra: list[str]) -> list[tuple[str, re.Pattern[str]]]:
    compiled: list[tuple[str, re.Pattern[str]]] = []
    for name, pattern in DEFAULT_MARKERS:
        compiled.append((name, re.compile(pattern)))
    for spec in extra:
        if "=" not in spec:
            raise ValueError(f"--marker must be NAME=REGEX: {spec!r}")
        name, pattern = spec.split("=", 1)
        if not name or not pattern:
            raise ValueError(f"--marker must be NAME=REGEX: {spec!r}")
        compiled.append((name, re.compile(pattern)))
    return compiled


def analyze_emulator_output(
    stdout_text: str,
    stderr_text: str,
    exit_code: int | None,
    timed_out: bool,
    compiled_markers: list[tuple[str, re.Pattern[str]]],
) -> dict[str, Any]:
    """Classify an emulator run from captured output.  Descriptive only."""
    combined = stdout_text + "\n" + stderr_text
    imports: list[str] = []
    for lib, nid, name in RE_UNIMPLEMENTED_IMPORT.findall(combined):
        entry = f"{lib}:{nid}:{name}"
        if entry not in imports and len(imports) < 20:
            imports.append(entry)
    frame_count = len(re.findall(r"FRAME_STATS\b", combined))
    signals: dict[str, Any] = {
        "unimplemented_imports": imports,
        "assertion_failed": ("Assertion Failed" in combined or "Assertion failed" in combined),
        "swapchain_failure": (
            "Swapchain presentation failed" in combined
            or "ErrorMemoryMapFailed" in combined
            or "vk_swapchain" in combined
        ),
        "interactive_ready": "MILESTONE name=interactive_ready" in combined,
        "startup_complete": "MILESTONE name=startup_complete" in combined,
        "frame_stats_count": frame_count,
        "audio_device_unavailable": "paDeviceUnavailable" in combined,
        "permission_denied": ("EACCES" in combined or "0x8002000D" in combined),
        "critical_log_lines": combined.count("<Critical>"),
    }
    markers: dict[str, dict[str, Any]] = {}
    pass_marker_seen = False
    for name, regex in compiled_markers:
        matches = list(regex.finditer(combined))
        entry: dict[str, Any] = {"count": len(matches), "first": ""}
        if matches:
            line_start = combined.rfind("\n", 0, matches[0].start()) + 1
            line_end = combined.find("\n", matches[0].end())
            if line_end < 0:
                line_end = len(combined)
            entry["first"] = combined[line_start:line_end][:FRAME_LINE_LIMIT]
            if name.endswith("_result") and "RESULT PASS" in entry["first"]:
                pass_marker_seen = True
        markers[name] = entry

    if timed_out:
        if signals["interactive_ready"] and frame_count > 0:
            classification = "booted_interactive_timeout"
        elif imports:
            classification = "blocked_unimplemented_import_hang"
        else:
            classification = "timeout_no_boot_evidence"
    elif exit_code == 0:
        if pass_marker_seen:
            classification = "exited_ok_with_markers"
        elif signals["swapchain_failure"] or signals["assertion_failed"]:
            # Some emulators catch assertion failures and exit 0; do not call
            # that a clean exit.
            classification = "crash_assertion"
        else:
            classification = "exited_ok"
    else:
        if signals["swapchain_failure"] or signals["assertion_failed"]:
            classification = "crash_assertion"
        elif imports:
            classification = "blocked_unimplemented_import_exit"
        else:
            classification = "nonzero_exit"
    return {
        "classification": classification,
        "signals": signals,
        "markers": markers,
        "pass_marker_seen": pass_marker_seen,
    }


def exit_code_hex(code: int | None) -> str:
    if code is None:
        return ""
    return f"0x{code & 0xFFFFFFFF:08X}"


def run_emulator_probe(
    exe: Path,
    emu_args: list[str],
    cwd: Path | None,
    timeout: float,
    out_dir: Path,
    label: str,
    extra_env: dict[str, str] | None = None,
    extra_markers: list[str] | None = None,
    kill_grace: float = 2.0,
) -> dict[str, Any]:
    if not re.match(r"^[A-Za-z0-9._-]+$", label):
        raise ValueError("label must match [A-Za-z0-9._-]+")
    if not exe.is_file():
        raise FileNotFoundError(f"emulator executable not found: {exe}")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    compiled = _compile_markers(extra_markers or [])
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{label}.out"
    err_path = out_dir / f"{label}.err"
    result_path = out_dir / f"{label}.result.json"
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    argv = [str(exe)] + list(emu_args)
    record: dict[str, Any] = {
        "schema": SCHEMA_RUN,
        "label": label,
        "started_utc": utc_now(),
        "argv": argv,
        "cwd": str(cwd) if cwd else "",
        "timeout_s": timeout,
        "kill_grace_s": kill_grace,
        "exe_sha256": sha256_file(exe),
        "stdout_path": str(out_path),
        "stderr_path": str(err_path),
        "result_path": str(result_path),
        "evidence_scope": "host_emulator_feasibility_only",
        "hardware_evidence": False,
        "note": (
            "Host emulator probe only. Not a PS4 hardware pass and not console "
            "evidence; do not copy classification/markers into a device run."
        ),
    }
    started = time.monotonic()
    timed_out = False
    launch_error = ""
    exit_code: int | None = None
    forced_terminate = False
    forced_kill = False
    with out_path.open("wb") as out_handle, err_path.open("wb") as err_handle:
        try:
            proc = subprocess.Popen(
                argv,
                cwd=str(cwd) if cwd else None,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out_handle,
                stderr=err_handle,
            )
        except OSError as exc:
            launch_error = str(exc)
            record["launch_error"] = launch_error
        else:
            try:
                exit_code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                proc.terminate()
                forced_terminate = True
                try:
                    exit_code = proc.wait(timeout=kill_grace)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    forced_kill = True
                    exit_code = proc.wait()
    record["duration_s"] = round(time.monotonic() - started, 2)
    record["timed_out"] = timed_out
    record["forced_terminate"] = forced_terminate
    record["forced_kill"] = forced_kill
    record["exit_code"] = exit_code
    record["exit_hex"] = exit_code_hex(exit_code)
    record["stdout_bytes"] = out_path.stat().st_size if out_path.exists() else 0
    record["stderr_bytes"] = err_path.stat().st_size if err_path.exists() else 0
    record["stdout_sha256"] = sha256_file(out_path) if out_path.exists() else ""
    record["stderr_sha256"] = sha256_file(err_path) if err_path.exists() else ""
    if launch_error:
        record["classification"] = "launch_failed"
        record["signals"] = {"launch_error": launch_error}
        record["markers"] = {}
        record["pass_marker_seen"] = False
    else:
        out_text = read_text_limited(out_path)
        err_text = read_text_limited(err_path)
        analysis = analyze_emulator_output(out_text, err_text, exit_code, timed_out, compiled)
        record.update(analysis)
    record["finished_utc"] = utc_now()
    result_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def _host_to_text(info: dict[str, Any]) -> str:
    lines = [
        f"HOST {info['platform']['platform']}",
        f"CPU {info['cpu']['logical_count']} logical: {info['cpu']['model']}",
        f"MEMORY_GB {info['memory_gb']}",
    ]
    for adapter in info.get("gpu_adapters", []):
        lines.append(f"GPU_ADAPTER {adapter.get('name', '')} driver={adapter.get('driver_version', '')}")
    vk = info.get("vulkan", {})
    lines.append(f"VULKAN_INSTANCE {vk.get('instance_version', '') or 'unknown'}")
    for dev in vk.get("devices", []):
        lines.append(
            f"VULKAN_DEVICE {dev.get('deviceName', '')} type={dev.get('deviceType', '')} "
            f"driver={dev.get('driverName', '')} api={dev.get('apiVersion', '')}"
        )
    lines.append(f"VULKAN_GPU_KIND {vk.get('gpu_kind', '')} suitability={vk.get('suitability', '')}")
    for icd in info.get("vulkan_icds", []):
        lines.append(f"VULKAN_ICD {icd}")
    if vk.get("error"):
        lines.append(f"VULKAN_ERROR {vk['error']}")
    return "\n".join(lines)


def _host_command(args: argparse.Namespace) -> int:
    explicit = Path(args.vulkaninfo) if args.vulkaninfo else None
    if explicit is not None and not explicit.is_file():
        print(f"ERROR: --vulkaninfo not found: {explicit}", file=sys.stderr)
        return 2
    info = collect_host_info(args.vulkaninfo, use_powershell=not args.no_powershell)
    if explicit is not None and info.get("vulkaninfo") and not info["vulkaninfo"].get("ok"):
        # An explicit binary that cannot produce a summary is a usage/setup error.
        print(
            f"ERROR: vulkaninfo failed ({info['vulkaninfo'].get('error', 'unknown error')})",
            file=sys.stderr,
        )
        return 2
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(info, indent=2))
    else:
        print(_host_to_text(info))
    return 0


def _parse_env_pairs(pairs: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for pair in pairs:
        if "=" not in pair:
            raise ValueError(f"--env must be NAME=VALUE: {pair!r}")
        name, value = pair.split("=", 1)
        if not name:
            raise ValueError(f"--env must be NAME=VALUE: {pair!r}")
        result[name] = value
    return result


def _run_command(args: argparse.Namespace) -> int:
    if args.timeout <= 0:
        print("ERROR: --timeout must be positive", file=sys.stderr)
        return 1
    if args.kill_grace < 0:
        print("ERROR: --kill-grace must be >= 0", file=sys.stderr)
        return 1
    try:
        extra_env = _parse_env_pairs(args.env)
        _compile_markers(args.marker)
    except (ValueError, re.error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if not re.match(r"^[A-Za-z0-9._-]+$", args.label):
        print("ERROR: --label must match [A-Za-z0-9._-]+", file=sys.stderr)
        return 1
    exe = Path(args.exe)
    if not exe.is_file():
        print(f"ERROR: emulator executable not found: {exe}", file=sys.stderr)
        return 2
    cwd = Path(args.cwd) if args.cwd else None
    if cwd is not None and not cwd.is_dir():
        print(f"ERROR: --cwd is not a directory: {cwd}", file=sys.stderr)
        return 1
    emu_args = list(args.emu_args or [])
    if emu_args and emu_args[0] == "--":
        emu_args = emu_args[1:]
    out_dir = Path(args.out_dir)
    argv = [str(exe.resolve())] + emu_args
    plan = {
        "dry_run": True,
        "execute": False,
        "label": args.label,
        "argv": argv,
        "cwd": str(cwd) if cwd else "",
        "timeout_s": args.timeout,
        "out_dir": str(out_dir),
        "planned_files": [
            str(out_dir / f"{args.label}.out"),
            str(out_dir / f"{args.label}.err"),
            str(out_dir / f"{args.label}.result.json"),
        ],
        "hardware_evidence": False,
    }
    if args.dry_run:
        if args.json:
            print(json.dumps(plan, indent=2))
        else:
            print("DRY-RUN: would run " + " ".join(argv))
            print(f"  timeout={args.timeout}s out_dir={out_dir} (no process started, no files written)")
        return 0
    try:
        record = run_emulator_probe(
            exe=exe.resolve(),
            emu_args=emu_args,
            cwd=cwd.resolve() if cwd else None,
            timeout=args.timeout,
            out_dir=out_dir,
            label=args.label,
            extra_env=extra_env,
            extra_markers=args.marker,
            kill_grace=args.kill_grace,
        )
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except (ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if record.get("classification") == "launch_failed":
        if args.json:
            print(json.dumps(record, indent=2))
        else:
            print(f"LAUNCH_FAILED {record.get('launch_error', '')}")
        return 2
    if args.json:
        print(json.dumps(record, indent=2))
    else:
        print(f"EMULATOR_PROBE {record['label']} classification={record['classification']}")
        print(
            f"  exit={record['exit_hex']} timed_out={record['timed_out']} "
            f"duration={record['duration_s']}s stdout={record['stdout_bytes']}B "
            f"stderr={record['stderr_bytes']}B"
        )
        print(f"  result={record['result_path']}")
    return 0


def selftest(json_output: bool = False) -> int:
    results: list[tuple[str, bool, str]] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        results.append((name, bool(condition), detail))

    script = str(Path(__file__).resolve())

    def invoke_run(label: str, code: str, timeout: float = 3.0, extra: list[str] | None = None) -> tuple[int, dict[str, Any], str]:
        with tempfile.TemporaryDirectory(prefix="emu_probe_") as tmp:
            out_dir = Path(tmp) / "out"
            cmd = [
                sys.executable,
                script,
                "run",
                "--exe",
                sys.executable,
                "--cwd",
                tmp,
                "--out-dir",
                str(out_dir),
                "--label",
                label,
                "--timeout",
                str(timeout),
                "--json",
            ]
            if extra:
                cmd.extend(extra)
            cmd.extend(["--", "-c", code])
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            try:
                data = json.loads(proc.stdout)
            except json.JSONDecodeError:
                data = {}
            return proc.returncode, data, proc.stderr

    # 1. Usage-like clean exit
    rc, data, err = invoke_run("usage_ok", "print('usage: fake emulator [-h]')")
    check("run:usage_exit0", rc == 0 and data.get("exit_code") == 0 and data.get("timed_out") is False, err)
    check("run:usage_class", data.get("classification") == "exited_ok", str(data.get("classification")))
    check("run:hardware_flag_false", data.get("hardware_evidence") is False, "")

    # 2. Unimplemented import hang
    code = (
        "import time\n"
        "print('nop nid:libkernel:25A86C9E1E0A2A48:madvise', flush=True)\n"
        "time.sleep(10)\n"
    )
    rc, data, err = invoke_run("blocked_import", code, timeout=1.0)
    sig = data.get("signals", {})
    check(
        "run:blocked_import",
        rc == 0
        and data.get("timed_out") is True
        and data.get("classification") == "blocked_unimplemented_import_hang"
        and "libkernel:25A86C9E1E0A2A48:madvise" in sig.get("unimplemented_imports", []),
        err + str(sig),
    )
    check("run:forced_terminate_flag", data.get("forced_terminate") is True, str(data.get("forced_terminate")))

    # 3. Assertion / swapchain crash
    code = (
        "import sys\n"
        "print('[Debug] <Critical> (PresentThread) vk_swapchain.cpp:144 Present: "
        "Assertion Failed! Swapchain presentation failed: ErrorMemoryMapFailed', file=sys.stderr)\n"
        "sys.exit(3)\n"
    )
    rc, data, err = invoke_run("crash_assert", code, timeout=3.0)
    sig = data.get("signals", {})
    check(
        "run:crash_assert",
        rc == 0
        and data.get("exit_code") == 3
        and data.get("classification") == "crash_assertion"
        and sig.get("assertion_failed") is True
        and sig.get("swapchain_failure") is True,
        err + str(sig),
    )

    # 3b. Same assertion path but launcher maps it to exit code 0
    rc, data, err = invoke_run("crash_assert_exit0", code.replace("sys.exit(3)", "sys.exit(0)"), timeout=3.0)
    check(
        "run:crash_assert_exit0",
        rc == 0
        and data.get("exit_code") == 0
        and data.get("classification") == "crash_assertion",
        err + str(data.get("classification")),
    )

    # 4. Interactive boot under timeout
    code = (
        "import time\n"
        "print('MILESTONE name=interactive_ready seq=5 t_ms=12062 delta_ms=0 frames=0 over_budget=0', flush=True)\n"
        "for i in range(3):\n"
        "    print(f'FRAME_STATS frames={300*(i+1)} window=240 mean_ms=2.8', flush=True)\n"
        "time.sleep(10)\n"
    )
    rc, data, err = invoke_run("interactive", code, timeout=1.0)
    sig = data.get("signals", {})
    markers = data.get("markers", {})
    check(
        "run:interactive_boot",
        rc == 0
        and data.get("classification") == "booted_interactive_timeout"
        and sig.get("interactive_ready") is True
        and sig.get("frame_stats_count") == 3
        and markers.get("frame_stats", {}).get("count") == 3,
        err + str(sig),
    )

    # 5. Custom marker + pass marker detection on clean exit
    code = "print('first-light: RESULT PASS')\n"
    rc, data, err = invoke_run("marker_pass", code, extra=["--marker", "custom=first-light:"])
    check(
        "run:marker_pass",
        rc == 0
        and data.get("classification") == "exited_ok_with_markers"
        and data.get("pass_marker_seen") is True
        and data.get("markers", {}).get("custom", {}).get("count") == 1,
        err + str(data.get("classification")),
    )

    # 6. Dry-run writes nothing
    with tempfile.TemporaryDirectory(prefix="emu_probe_dry_") as tmp:
        out_dir = Path(tmp) / "out"
        proc = subprocess.run(
            [
                sys.executable,
                script,
                "run",
                "--dry-run",
                "--json",
                "--exe",
                sys.executable,
                "--out-dir",
                str(out_dir),
                "--label",
                "dry",
                "--timeout",
                "1",
                "--",
                "-c",
                "print('never runs')",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        try:
            plan = json.loads(proc.stdout)
        except json.JSONDecodeError:
            plan = {}
        check(
            "run:dry_run_no_files",
            proc.returncode == 0 and plan.get("dry_run") is True and not out_dir.exists(),
            proc.stderr,
        )

    # 7. Missing executable returns 2
    proc = subprocess.run(
        [
            sys.executable,
            script,
            "run",
            "--exe",
            str(Path(tempfile.gettempdir()) / "definitely_missing_emulator.exe"),
            "--out-dir",
            str(Path(tempfile.gettempdir()) / "emu_probe_unused"),
            "--label",
            "missing",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )
    check("run:missing_exe_exit2", proc.returncode == 2, proc.stderr)

    # 8. vulkaninfo summary parser: software CPU device
    sample_sw = (
        "==========\nVULKANINFO\n==========\n\n"
        "Vulkan Instance Version: 1.4.370\n\n"
        "Devices:\n========\nGPU0:\n"
        "\tapiVersion         = 1.4.363\n"
        "\tdeviceType         = PHYSICAL_DEVICE_TYPE_CPU\n"
        "\tdeviceName         = llvmpipe (LLVM 23.1.8, 256 bits)\n"
        "\tdriverName         = llvmpipe\n"
    )
    parsed_sw = parse_vulkaninfo_summary(sample_sw)
    check(
        "parse:vulkan_software",
        parsed_sw["instance_version"] == "1.4.370"
        and len(parsed_sw["devices"]) == 1
        and parsed_sw["devices"][0]["deviceName"].startswith("llvmpipe")
        and parsed_sw["gpu_kind"] == "software_cpu"
        and parsed_sw["suitability"] == "software_only",
        str(parsed_sw),
    )
    sample_hw = (
        "Vulkan Instance Version: 1.3.280\nGPU0:\n"
        "\tapiVersion = 1.3.280\n"
        "\tdeviceType = PHYSICAL_DEVICE_TYPE_DISCRETE_GPU\n"
        "\tdeviceName = Fake GPU\n"
    )
    parsed_hw = parse_vulkaninfo_summary(sample_hw)
    check(
        "parse:vulkan_hardware",
        parsed_hw["gpu_kind"] == "hardware_gpu" and parsed_hw["suitability"] == "hardware_gpu",
        str(parsed_hw),
    )
    parsed_none = parse_vulkaninfo_summary("no vulkan here\n")
    check(
        "parse:vulkan_none",
        parsed_none["gpu_kind"] == "no_vulkan_device" and parsed_none["devices"] == [],
        str(parsed_none),
    )

    # 9. Host probe without external tools or PowerShell
    info = collect_host_info("", use_powershell=False)
    check(
        "host:collect_shape",
        info.get("schema") == SCHEMA_HOST
        and bool(info.get("platform", {}).get("system"))
        and bool(info.get("cpu", {}).get("logical_count"))
        and "suitability" in info.get("vulkan", {}),
        str(info.get("vulkan", {})),
    )

    # 10. Static ASCII check
    try:
        Path(__file__).read_text(encoding="ascii")
        ascii_ok = True
    except UnicodeDecodeError:
        ascii_ok = False
    check("static:ascii", ascii_ok, "")

    failed = [name for name, ok, _ in results if not ok]
    passed = len(results) - len(failed)
    if json_output:
        print(
            json.dumps(
                {
                    "schema": SCHEMA_SELFTEST,
                    "passed": passed,
                    "total": len(results),
                    "failed": failed,
                    "checks": [
                        {"name": name, "ok": ok, "detail": detail} for name, ok, detail in results
                    ],
                },
                indent=2,
            )
        )
    else:
        for name, ok, detail in results:
            if not ok:
                print(f"FAIL {name} {detail}")
        print(f"SELFTEST {passed}/{len(results)} checks passed")
        if failed:
            print("FAILED: " + ", ".join(failed))
    return 0 if not failed else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Host probe and timeout-bounded runner for PS4 emulator feasibility tests."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_host = sub.add_parser("host", help="inspect host GPU/Vulkan and emulator suitability")
    p_host.add_argument("--vulkaninfo", default="", help="path to vulkaninfo executable (default: PATH)")
    p_host.add_argument("--no-powershell", action="store_true", help="skip Win32_VideoController query")
    p_host.add_argument("--out", default="", help="write JSON report to this path")
    p_host.add_argument("--json", action="store_true", help="emit JSON on stdout")
    p_host.set_defaults(func=_host_command)

    p_run = sub.add_parser("run", help="run an emulator exe under a timeout and classify output")
    p_run.add_argument("--exe", required=True, help="emulator executable path")
    p_run.add_argument("--cwd", default="", help="working directory for the emulator")
    p_run.add_argument("--out-dir", required=True, help="directory for .out/.err/.result.json")
    p_run.add_argument("--label", required=True, help="run label ([A-Za-z0-9._-]+)")
    p_run.add_argument("--timeout", type=float, default=25.0, help="hard timeout in seconds (default 25)")
    p_run.add_argument("--kill-grace", type=float, default=2.0, help="seconds between terminate and kill")
    p_run.add_argument("--env", action="append", default=[], help="extra env NAME=VALUE (repeatable)")
    p_run.add_argument("--marker", action="append", default=[], help="extra marker NAME=REGEX (repeatable)")
    p_run.add_argument("--dry-run", action="store_true", help="print plan; start no process, write no files")
    p_run.add_argument("--json", action="store_true", help="emit JSON on stdout")
    p_run.add_argument("emu_args", nargs=argparse.REMAINDER, help="emulator arguments (use -- before them)")
    p_run.set_defaults(func=_run_command)

    p_self = sub.add_parser("selftest", help="offline self-test with synthetic child processes")
    p_self.add_argument("--json", action="store_true", help="emit JSON on stdout")
    p_self.set_defaults(func=lambda args: selftest(json_output=args.json))

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
