#!/usr/bin/env python3
"""fix10 helper agent-51: typed-loader mutation differential.

Runs the C++ typed BCS loaders (gd_* / sys_*) on every mutated live-capture
case from the agent-51 differential corpus, against:
  * the unmodified owner-snapshot probe (SaveDataVersion cap = 3), and
  * an analysis-only probe with kCurrentBcsSaveDataVersion raised to
    INT32_MAX (private copy under work/fix10_agent51/owner_snapshot_nocap;
    never committed, never applied to owner/repo sources),
and compares with the Python reference codec (tools/gameplay/bcs_save_codec.py)
with its own SaveDataVersion cap bypassed in-process to isolate downstream
typed behaviour.

Why: the shared SDV cap bug masks typed-loader divergences on live v19
GameData (both C++ and Python reject before decoding properties).  Raising
the cap in an analysis-only probe exposes real accept/reject and byte
differences.  Once the owner lifts the cap, run with --nocap-probe omitted
(the owner probe is used for both).

Case selection: ids containing live_SystemData.sav run sys_strict/sys_tolerant;
ids containing live_GameData_live.sav or live_GameData_live_run2.sav run
gd_strict/gd_tolerant.

Usage:
  python tools/rev/fix10_agent51_typed_check.py \
      --cases-json work/fix10_agent51/differential_owner_cases.json \
      --owner-probe work/fix10_agent51/probe_owner/codec_probe.exe \
      --nocap-probe work/fix10_agent51/probe_nocap/codec_probe.exe \
      --out work/fix10_agent51/typed_mutations_nocap.json
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_WORK = REPO.parent / "work" / "fix10_agent51"
sys.path.insert(0, str(REPO / "tools" / "gameplay"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bcs_save_codec as codec  # noqa: E402
import fix10_agent51_differential_fuzz as fuzz  # noqa: E402


def run_probe(probe: pathlib.Path, manifest: pathlib.Path) -> dict[str, dict]:
    proc = subprocess.run(
        [str(probe), str(manifest)], capture_output=True, timeout=180,
    )
    out: dict[str, dict] = {}
    text = proc.stdout.decode("utf-8", "replace")
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 9:
            continue
        out[parts[0]] = {
            "line": line, "status": parts[2], "code": parts[3], "len": int(parts[4]),
            "fnv": parts[5], "props": parts[6], "cls": parts[7], "detail": parts[8],
        }
    return out


def bypass_sdv_cap():
    def no_cap(schema, values):
        if schema.name not in ("BCS_SaveGame", "BCS_SystemSaveGame"):
            return
        v = values["SaveDataVersion"]
        if isinstance(v, bool) or not isinstance(v, int):
            raise codec._validation(f"{schema.name}.SaveDataVersion must be int")
        if v < 0:
            raise codec._validation(f"{schema.name}.SaveDataVersion {v} is negative")
    return no_cap


def classify_status_mismatch(m: dict) -> str:
    cpp = m["cpp"]
    py = m["py"]
    if cpp["status"] == "ERR" and "FString missing NUL" in cpp.get("detail", ""):
        return "cpp_reject_fstring_missing_nul"
    if py.get("code") == "KIND_MISMATCH":
        return "py_reject_typetree_mismatch"
    if py.get("code") == "PARSE_ERROR" and "tag" in py.get("detail", ""):
        return "py_reject_property_tag"
    return f"other:cpp={cpp['status']}:py={py.get('code')}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases-json", default=str(DEFAULT_WORK / "differential_owner_cases.json"))
    ap.add_argument("--owner-probe", default=str(DEFAULT_WORK / "probe_owner" / "codec_probe.exe"))
    ap.add_argument("--nocap-probe", default="",
                    help="analysis-only probe with SDV cap raised; defaults to --owner-probe")
    ap.add_argument("--out", default=str(DEFAULT_WORK / "typed_mutations_nocap.json"))
    ap.add_argument("--manifest", default=str(DEFAULT_WORK / "typed_mutations.tsv"))
    args = ap.parse_args()

    owner_probe = pathlib.Path(args.owner_probe)
    nocap_probe = pathlib.Path(args.nocap_probe) if args.nocap_probe else owner_probe
    cases = json.loads(pathlib.Path(args.cases_json).read_text(encoding="utf-8"))
    selected = []
    for c in cases:
        cid = c["id"]
        if "live_SystemData.sav" in cid:
            modes = ["sys_strict", "sys_tolerant"]
        elif "live_GameData_live.sav" in cid or "live_GameData_live_run2.sav" in cid:
            modes = ["gd_strict", "gd_tolerant"]
        else:
            continue
        selected.append((c, modes))

    manifest = pathlib.Path(args.manifest)
    manifest.parent.mkdir(parents=True, exist_ok=True)
    entries = []
    with manifest.open("w", encoding="utf-8", newline="\n") as f:
        for c, modes in selected:
            for mode in modes:
                mid = f"t{len(entries):05d}"
                f.write(f"{mid}\t{mode}\t{c['path']}\n")
                entries.append((mid, c, mode))

    t0 = time.time()
    owner = run_probe(owner_probe, manifest)
    nocap = owner if nocap_probe == owner_probe else run_probe(nocap_probe, manifest)

    orig_validate = codec._validate_save_data_version
    codec._validate_save_data_version = bypass_sdv_cap()
    py_results = {}
    try:
        for mid, c, mode in entries:
            data = pathlib.Path(c["path"]).read_bytes()
            py_results[mid] = fuzz.py_expect(mode, data)
    finally:
        codec._validate_save_data_version = orig_validate

    stats = {
        "entries": len(entries),
        "cases": len(selected),
        "owner_vs_nocap_status_diff": 0,
        "nocap_vs_py_status_mismatch": 0,
        "nocap_vs_py_bytes_mismatch": 0,
        "nocap_vs_py_code_diff": 0,
        "nocap_vs_py_agree_ok": 0,
        "nocap_vs_py_agree_err": 0,
    }
    status_diffs = []
    mismatches = []
    code_diffs = []
    status_causes: dict[str, dict[str, int]] = {}
    for mid, c, mode in entries:
        o = owner[mid]
        n = nocap[mid]
        p = py_results[mid]
        if o["status"] != n["status"]:
            stats["owner_vs_nocap_status_diff"] += 1
            if len(status_diffs) < 200:
                status_diffs.append({
                    "id": c["id"], "mode": mode,
                    "owner": {k: o[k] for k in ("status", "code", "len", "detail")},
                    "nocap": {k: n[k] for k in ("status", "code", "len", "detail")},
                })
        if n["status"] != p["status"]:
            stats["nocap_vs_py_status_mismatch"] += 1
            m = {"id": c["id"], "mode": mode, "kind": "STATUS",
                 "cpp": {k: n[k] for k in ("status", "code", "len", "detail")},
                 "py": {k: p.get(k, "") for k in ("status", "code", "len", "detail")}}
            cause = classify_status_mismatch(m)
            status_causes.setdefault(mode, {})[cause] = status_causes.setdefault(mode, {}).get(cause, 0) + 1
            if len(mismatches) < 200:
                mismatches.append(m)
        elif n["status"] == "OK" and (n["len"] != p["len"] or n["fnv"] != p["fnv"]):
            stats["nocap_vs_py_bytes_mismatch"] += 1
            if len(mismatches) < 200:
                mismatches.append({
                    "id": c["id"], "mode": mode, "kind": "BYTES",
                    "cpp": {k: n[k] for k in ("status", "code", "len", "fnv")},
                    "py": {k: p.get(k, "") for k in ("status", "code", "len", "fnv")},
                })
        elif n["status"] == "OK":
            stats["nocap_vs_py_agree_ok"] += 1
        else:
            stats["nocap_vs_py_agree_err"] += 1
            mapped = fuzz.CODE_MAP.get(n["code"], n["code"])
            if mapped != p.get("code"):
                stats["nocap_vs_py_code_diff"] += 1
                if len(code_diffs) < 200:
                    code_diffs.append({"id": c["id"], "mode": mode, "cpp_code": n["code"],
                                       "py_code": p.get("code"), "cpp_detail": n["detail"],
                                       "py_detail": p.get("detail", "")})

    summary = {
        "label": "typed-mutations-nocap-analysis",
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_seconds": round(time.time() - t0, 2),
        "cases_json": str(args.cases_json),
        "owner_probe": str(owner_probe),
        "owner_probe_sha256": __import__("hashlib").sha256(owner_probe.read_bytes()).hexdigest(),
        "nocap_probe": str(nocap_probe),
        "nocap_probe_sha256": __import__("hashlib").sha256(nocap_probe.read_bytes()).hexdigest(),
        "stats": stats,
        "status_mismatch_causes": status_causes,
        "owner_vs_nocap_status_diffs": status_diffs,
        "nocap_vs_py_mismatches": mismatches,
        "nocap_vs_py_code_diffs": code_diffs,
    }
    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(stats, indent=1))
    print("status_mismatch_causes:", json.dumps(status_causes, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
