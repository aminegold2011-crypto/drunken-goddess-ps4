#!/usr/bin/env python3
"""Run tools/rdp/doctor.ps1 across fleet RDP agents over SSH and aggregate.

Uses the fleet SSH config (Tailscale mesh, key configured under
C:\\ProgramData\\opencode\\fleet; never reads or prints keys). For each agent it
copies doctor.ps1 to the agent's temp directory with scp, runs it with Windows
PowerShell, parses the JSON report, and aggregates a compact per-agent inventory
plus a tool coverage matrix.

Usage:
  python tools/rdp/peer_inventory.py --agents 1-60 --concurrency 10 \
      --output docs/rdp/samples/fleet_inventory_2026-12-30.json \
      --markdown docs/rdp/fleet_inventory_2026-12-30.md

Exit code 0 when all requested agents returned a valid report, 1 otherwise.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DOCTOR = ROOT / "tools" / "rdp" / "doctor.ps1"
REMOTE_WIN = r"C:\Users\RDP\AppData\Local\Temp\dgps4_doctor.ps1"
REMOTE_SCP = "C:/Users/RDP/AppData/Local/Temp/dgps4_doctor.ps1"
SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "LogLevel=ERROR"]


def parse_agents(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    seen: set[int] = set()
    uniq = []
    for n in out:
        if n not in seen:
            seen.add(n)
            uniq.append(n)
    return uniq


def run_cmd(args: list[str], timeout: int) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(args, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "", f"timeout after {timeout}s"
    except FileNotFoundError as exc:
        return 127, "", str(exc)
    out = proc.stdout.decode("utf-8-sig", errors="replace")
    err = proc.stderr.decode("utf-8-sig", errors="replace")
    return proc.returncode, out, err


def query_agent(agent: int, doctor: Path, timeout: int) -> dict:
    name = f"agent-{agent}"
    last_err = ""
    for attempt in (1, 2, 3):
        rc, _, err = run_cmd(
            ["scp", "-q"] + SSH_OPTS + [str(doctor), f"{name}:{REMOTE_SCP}"],
            timeout=min(timeout, 60),
        )
        if rc != 0:
            last_err = f"scp rc={rc}: {err.strip()[:200]}"
            if attempt < 3:
                time.sleep(2.0 * attempt)
            continue
        remote_cmd = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File {REMOTE_WIN} "
            f"-Format Json -Agent {name}"
        )
        rc, out, err = run_cmd(["ssh"] + SSH_OPTS + [name, remote_cmd], timeout=timeout)
        if rc != 0:
            last_err = f"ssh rc={rc}: {err.strip()[:200]}"
            if attempt < 3:
                time.sleep(2.0 * attempt)
            continue
        try:
            rep = json.loads(out)
            if rep.get("schema") != "dgps4.rdp_tool_doctor.v1":
                last_err = f"unexpected schema {rep.get('schema')!r}"
                continue
            tools = rep.get("tools", [])
            versions = {}
            found_map = {}
            for t in tools:
                if t.get("found"):
                    versions[t["name"]] = t.get("version")
                    found_map[t["name"]] = True
                else:
                    found_map[t["name"]] = False
            return {
                "status": "ok",
                "agent": name,
                "host": rep.get("host"),
                "os": rep.get("platform", {}).get("os"),
                "powershell": rep.get("platform", {}).get("powershell"),
                "powershell_edition": rep.get("platform", {}).get("powershell_edition"),
                "summary": rep.get("summary", {}),
                "required_missing": rep.get("summary", {}).get("required_missing", []),
                "optional_missing": rep.get("summary", {}).get("optional_missing", []),
                "versions": versions,
                "found": found_map,
                "warnings": rep.get("warnings", []),
                "tool_meta": {
                    t["name"]: {"required": bool(t.get("required")), "category": t.get("category")}
                    for t in tools
                },
            }
        except Exception as exc:  # noqa: BLE001
            last_err = f"invalid JSON: {exc}; head={out[:120]!r}; stderr={err.strip()[:120]}"
            if attempt < 3:
                time.sleep(2.0 * attempt)
    return {"status": "error", "agent": name, "error": last_err}


def build_inventory(agents: list[int], results: dict[int, dict], doctor: Path) -> dict:
    doctor_sha = hashlib.sha256(doctor.read_bytes()).hexdigest()
    ok_agents = [n for n in agents if results[n].get("status") == "ok"]
    err_agents = [n for n in agents if results[n].get("status") != "ok"]
    meta: dict[str, dict] = {}
    for n in ok_agents:
        for tname, m in results[n].get("tool_meta", {}).items():
            if tname not in meta:
                meta[tname] = {"required": m["required"], "category": m["category"], "present_on": [], "missing_on": []}
    for n in ok_agents:
        r = results[n]
        for tname in meta:
            if r["found"].get(tname):
                meta[tname]["present_on"].append(n)
            else:
                meta[tname]["missing_on"].append(n)
    tools_matrix = {}
    for tname, m in meta.items():
        tools_matrix[tname] = {
            "required": m["required"],
            "category": m["category"],
            "present_count": len(m["present_on"]),
            "ok_agent_count": len(ok_agents),
            "missing_count": len(m["missing_on"]),
            "present_on": m["present_on"],
            "missing_on": m["missing_on"],
        }
    agents_out = {}
    for n in agents:
        r = results[n]
        if r.get("status") == "ok":
            agents_out[r["agent"]] = {
                "status": "ok",
                "host": r.get("host"),
                "os": r.get("os"),
                "powershell": r.get("powershell"),
                "powershell_edition": r.get("powershell_edition"),
                "required_found": r["summary"].get("required_found"),
                "required_total": r["summary"].get("required_total"),
                "required_missing": r["required_missing"],
                "optional_missing": r["optional_missing"],
                "versions": r["versions"],
                "warnings": r["warnings"],
            }
        else:
            agents_out[r["agent"]] = {"status": "error", "error": r.get("error", "unknown")}
    return {
        "schema": "dgps4.rdp_fleet_inventory.v1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "doctor_path": "tools/rdp/doctor.ps1",
        "doctor_sha256": doctor_sha,
        "doctor_schema": "dgps4.rdp_tool_doctor.v1",
        "agents_requested": agents,
        "agents_ok": len(ok_agents),
        "agents_error": len(err_agents),
        "tools": tools_matrix,
        "agents": agents_out,
    }


def merge_inventory(old: dict, new: dict, doctor: Path) -> dict:
    """Merge a partial rerun into an existing compact inventory and recompute matrix."""
    agents = dict(old.get("agents", {}))
    for name, entry in new.get("agents", {}).items():
        # Keep a previous good report if the rerun failed.
        if entry.get("status") != "ok" and agents.get(name, {}).get("status") == "ok":
            continue
        agents[name] = entry
    tool_meta: dict[str, dict] = {}
    for tname, t in old.get("tools", {}).items():
        tool_meta[tname] = {"required": t.get("required", False), "category": t.get("category", "")}
    for tname, t in new.get("tools", {}).items():
        if tname not in tool_meta:
            tool_meta[tname] = {"required": t.get("required", False), "category": t.get("category", "")}

    def agent_num(name: str) -> int:
        try:
            return int(name.rsplit("-", 1)[1])
        except Exception:  # noqa: BLE001
            return 0

    order = sorted(agents.keys(), key=agent_num)
    ok_names = [n for n in order if agents[n].get("status") == "ok"]
    err_names = [n for n in order if agents[n].get("status") != "ok"]
    tools_matrix = {}
    for tname in sorted(tool_meta.keys()):
        req = bool(tool_meta[tname]["required"])
        present = [agent_num(n) for n in ok_names if tname in agents[n].get("versions", {})]
        missing = [agent_num(n) for n in ok_names if tname not in agents[n].get("versions", {})]
        tools_matrix[tname] = {
            "required": req,
            "category": tool_meta[tname]["category"],
            "present_count": len(present),
            "ok_agent_count": len(ok_names),
            "missing_count": len(missing),
            "present_on": present,
            "missing_on": missing,
        }
    return {
        "schema": new.get("schema", "dgps4.rdp_fleet_inventory.v1"),
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "doctor_path": new.get("doctor_path", "tools/rdp/doctor.ps1"),
        "doctor_sha256": hashlib.sha256(doctor.read_bytes()).hexdigest(),
        "doctor_schema": new.get("doctor_schema", "dgps4.rdp_tool_doctor.v1"),
        "agents_requested": [agent_num(n) for n in order],
        "agents_ok": len(ok_names),
        "agents_error": len(err_names),
        "tools": tools_matrix,
        "agents": {n: agents[n] for n in order},
    }


def ranges(nums: list[int]) -> str:
    if not nums:
        return "-"
    nums = sorted(nums)
    parts = []
    start = prev = nums[0]
    for n in nums[1:]:
        if n == prev + 1:
            prev = n
            continue
        parts.append(str(start) if start == prev else f"{start}-{prev}")
        start = prev = n
    parts.append(str(start) if start == prev else f"{start}-{prev}")
    return ",".join(parts)


def build_markdown(inv: dict) -> str:
    tools = inv["tools"]
    agents = inv["agents"]
    lines = []
    lines.append("# Fleet RDP tool inventory (snapshot)")
    lines.append("")
    lines.append(f"- Generated (UTC): `{inv['generated_at_utc']}`")
    lines.append(f"- Doctor: `{inv['doctor_path']}` sha256 `{inv['doctor_sha256']}` (schema `{inv['doctor_schema']}`)")
    lines.append(f"- Agents requested: {len(inv['agents_requested'])}; reports OK: {inv['agents_ok']}; errors: {inv['agents_error']}")
    lines.append("- Data: `docs/rdp/samples/fleet_inventory_2026-12-30.json`; generated by `tools/rdp/peer_inventory.py`; no secrets stored.")
    lines.append("")
    lines.append("## Tool coverage")
    lines.append("")
    lines.append("| Tool | Req | Found/OK agents | Missing agents |")
    lines.append("| --- | :---: | ---: | --- |")
    for tname in ["git", "python", "node", "npm", "java", "ghidra", "rea", "radare2",
                  "llvm-objdump", "dotnet", "ffmpeg", "7zip", "cmake", "clang", "cl",
                  "winget", "choco", "scoop", "ffprobe", "x64dbg", "windbg"]:
        if tname not in tools:
            continue
        t = tools[tname]
        req = "yes" if t["required"] else "no"
        miss = ranges(t["missing_on"])
        if len(miss) > 220:
            miss = f"{t['missing_count']} agents ({miss[:200]}...)"
        lines.append(f"| {tname} | {req} | {t['present_count']}/{t['ok_agent_count']} | {miss} |")
    lines.append("")
    lines.append("Other tools:")
    lines.append("")
    lines.append("| Tool | Req | Found/OK agents | Missing agents |")
    lines.append("| --- | :---: | ---: | --- |")
    listed = {"git", "python", "node", "npm", "java", "ghidra", "rea", "radare2",
              "llvm-objdump", "dotnet", "ffmpeg", "7zip", "cmake", "clang", "cl",
              "winget", "choco", "scoop", "ffprobe", "x64dbg", "windbg"}
    for tname, t in tools.items():
        if tname in listed:
            continue
        req = "yes" if t["required"] else "no"
        lines.append(f"| {tname} | {req} | {t['present_count']}/{t['ok_agent_count']} | {ranges(t['missing_on'])} |")
    lines.append("")
    lines.append("## Per-agent summary")
    lines.append("")
    lines.append("| Agent | Req found | Missing required | Ghidra | Java (PATH) | ffmpeg | x64dbg | r2 | Warnings |")
    lines.append("| --- | ---: | --- | --- | --- | --- | --- | --- | ---: |")
    for n in inv["agents_requested"]:
        name = f"agent-{n}"
        a = agents.get(name, {})
        if a.get("status") != "ok":
            err = str(a.get("error", "error")).replace("|", "/")[:90]
            lines.append(f"| {name} | ERR | {err} | - | - | - | - | - | - |")
            continue
        v = a.get("versions", {})
        def mark(t: str) -> str:
            val = v.get(t)
            if not val:
                return "MISSING"
            return str(val).replace("|", "/")[:42]
        miss_req = ", ".join(a.get("required_missing", [])) or "-"
        lines.append(
            f"| {name} | {a.get('required_found')}/{a.get('required_total')} | {miss_req} | "
            f"{mark('ghidra')} | {mark('java')} | {mark('ffmpeg')} | {mark('x64dbg')} | "
            f"{mark('radare2')} | {len(a.get('warnings', []))} |"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--agents", default="1-60", help="agent numbers/ranges, e.g. 1-60 or 1,7,44")
    ap.add_argument("--concurrency", type=int, default=10)
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--doctor", default=str(DEFAULT_DOCTOR))
    ap.add_argument("--output", default="")
    ap.add_argument("--markdown", default="")
    ap.add_argument("--merge-into", default="", help="existing inventory JSON to merge this partial rerun into")
    args = ap.parse_args()
    doctor = Path(args.doctor).resolve()
    if not doctor.exists():
        print(f"doctor script not found: {doctor}", file=sys.stderr)
        return 2
    agents = parse_agents(args.agents)
    print(f"querying {len(agents)} agents with concurrency {args.concurrency} ...", flush=True)
    t0 = time.time()
    results: dict[int, dict] = {}
    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        futs = {pool.submit(query_agent, n, doctor, args.timeout): n for n in agents}
        for fut in concurrent.futures.as_completed(futs):
            n = futs[fut]
            try:
                r = fut.result()
            except Exception as exc:  # noqa: BLE001
                r = {"status": "error", "agent": f"agent-{n}", "error": f"worker exception: {exc}"}
            results[n] = r
            done += 1
            if done % 10 == 0 or done == len(agents):
                ok = sum(1 for x in results.values() if x.get("status") == "ok")
                print(f"  {done}/{len(agents)} done ({ok} ok, {done - ok} errors) elapsed {time.time() - t0:.1f}s", flush=True)
    inv = build_inventory(agents, results, doctor)
    if args.merge_into:
        old = json.loads(Path(args.merge_into).read_text(encoding="utf-8-sig"))
        inv = merge_inventory(old, inv, doctor)
    text = json.dumps(inv, indent=1, ensure_ascii=False) + "\n"
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out} ({len(text)} bytes)")
    if args.markdown:
        md = Path(args.markdown)
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text(build_markdown(inv), encoding="utf-8")
        print(f"wrote {md}")
    if not args.output:
        sys.stdout.write(text)
    print(f"summary: ok={inv['agents_ok']} error={inv['agents_error']} elapsed={time.time() - t0:.1f}s")
    return 0 if inv["agents_error"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
