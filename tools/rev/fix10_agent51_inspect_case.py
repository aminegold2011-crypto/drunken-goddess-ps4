#!/usr/bin/env python3
"""fix10 helper agent-51: dump C++ vs Python outputs for named corpus cases.

Requires the corpus from fix10_agent51_differential_fuzz.py
(<work>/differential_owner_cases.json) and a built codec probe.

Usage:
  python tools/rev/fix10_agent51_inspect_case.py ini_apply \
      ini_bcs_bad_intpoint ini_bcs_empty_name --probe work/fix10_agent51/probe_owner/codec_probe.exe
  python tools/rev/fix10_agent51_inspect_case.py gd_tolerant \
      flip_live_GameData_live.sav__off2150 --probe ...
"""
from __future__ import annotations

import argparse
import difflib
import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_WORK = REPO.parent / "work" / "fix10_agent51"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "tools" / "gameplay"))
import bcs_save_codec as codec  # noqa: E402
import fix10_agent51_differential_fuzz as F  # noqa: E402


def py_result(mode: str, data: bytes):
    """Returns (status, code, bytes_or_None, detail)."""
    try:
        policy = codec.ORIGINAL_TOLERANT_POLICY if mode.endswith("tolerant") else codec.DEFAULT_POLICY
        if mode.startswith("gvas_"):
            doc = codec.parse_gvas(data, policy)
            return "OK", "OK", codec.serialize_gvas(doc), ""
        if mode.startswith(("gd_", "sys_", "set_")):
            doc = codec.parse_gvas(data, policy)
            expected = F.MODE_CLASS[mode]
            if doc.header.class_name.text != expected:
                return "ERR", "KIND_MISMATCH", None, "class mismatch"
            tf = codec.load_typed(data, policy)
            return "OK", "OK", codec.save_typed(tf), ""
        if mode == "ini_parse":
            doc = codec.IniDocument.parse(data)
            return "OK", "OK", doc.serialize(), ""
        if mode == "ini_apply":
            doc = codec.IniDocument.parse(data)
            values, unknown = codec.settings_from_ini(doc)
            codec.apply_settings_to_ini(doc, values)
            return "OK", "OK", doc.serialize(), ""
    except codec.CodecError as exc:
        return "ERR", exc.code, None, exc.message
    raise ValueError(mode)


def cpp_run(probe: pathlib.Path, case_path: pathlib.Path, mode: str, outdir: pathlib.Path):
    outdir.mkdir(parents=True, exist_ok=True)
    manifest = outdir / "one.tsv"
    manifest.write_text(f"x1\t{mode}\t{case_path}\n", encoding="utf-8")
    proc = subprocess.run(
        [str(probe), str(manifest), "0", str(outdir)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    parts = proc.stdout.rstrip("\r\n").split("\t")
    if len(parts) < 8:
        return {"status": "BAD", "code": "", "detail": proc.stdout + proc.stderr}, None
    res = {"status": parts[2], "code": parts[3], "len": int(parts[4]), "fnv": parts[5],
           "props": parts[6], "cls": parts[7], "detail": parts[8] if len(parts) > 8 else ""}
    outfile = outdir / ("x1__" + mode + ".bin")
    out = outfile.read_bytes() if outfile.exists() else None
    return res, out


def describe_diff(a: bytes, b: bytes, label_a="cpp", label_b="py"):
    if a == b:
        return "identical"
    n = min(len(a), len(b))
    first = next((i for i in range(n) if a[i] != b[i]), n)
    ctx0 = max(0, first - 12)
    return (
        f"len {label_a}={len(a)} {label_b}={len(b)} first_diff={first}; "
        f"{label_a}[{ctx0}:{first+16}]={a[ctx0:first+16].hex()} "
        f"{label_b}[{ctx0}:{first+16}]={b[ctx0:first+16].hex()}"
    )


def text_diff(a: bytes, b: bytes, label_a="cpp", label_b="py"):
    la = a.decode("utf-8", "replace").splitlines(keepends=True)
    lb = b.decode("utf-8", "replace").splitlines(keepends=True)
    out = []
    for line in difflib.unified_diff(la, lb, fromfile=label_a, tofile=label_b, n=1):
        out.append(line.rstrip("\r\n"))
    return "\n".join(out[:80])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode")
    ap.add_argument("case_ids", nargs="+")
    ap.add_argument("--probe", default=str(DEFAULT_WORK / "probe_owner" / "codec_probe.exe"))
    ap.add_argument("--cases-json", default=str(DEFAULT_WORK / "differential_owner_cases.json"))
    ap.add_argument("--out-dir", default=str(DEFAULT_WORK / "inspect"))
    args = ap.parse_args()

    probe = pathlib.Path(args.probe)
    cases = {c["id"]: c for c in json.loads(pathlib.Path(args.cases_json).read_text(encoding="utf-8"))}
    inspect_dir = pathlib.Path(args.out_dir)
    for cid in args.case_ids:
        cid_resolved = cid
        c = cases.get(cid_resolved)
        if c is None:
            matches = [k for k in cases if k.startswith(cid)]
            if len(matches) != 1:
                print(f"!! case not found: {cid} (matches={matches[:5]})")
                continue
            cid_resolved = matches[0]
            c = cases[cid_resolved]
        path = pathlib.Path(c["path"])
        data = path.read_bytes()
        pstat, pcode, pout, pdetail = py_result(args.mode, data)
        cpp_dir = inspect_dir / f"{cid_resolved}__{args.mode}__cpp"
        cres, cout = cpp_run(probe, path, args.mode, cpp_dir)
        print("=" * 100)
        print(f"CASE {cid_resolved} mode={args.mode} bytes={len(data)} sha256={c['sha256'][:16]}")
        print(f"  CPP: {cres.get('status')} {cres.get('code')} len={cres.get('len','')} "
              f"fnv={cres.get('fnv','')} detail={cres.get('detail','')[:160]}")
        print(f"  PY : {pstat} {pcode} len={len(pout) if pout is not None else 0} detail={pdetail[:160]}")
        if cout is not None and pout is not None:
            if args.mode.startswith("ini_"):
                print(text_diff(cout, pout, "cpp", "py") or "  (bytes identical, hash differed?)")
            else:
                print("  " + describe_diff(cout, pout))
            inspect_dir.mkdir(parents=True, exist_ok=True)
            (inspect_dir / f"{cid_resolved}__{args.mode}__cpp.bin").write_bytes(cout)
            (inspect_dir / f"{cid_resolved}__{args.mode}__py.bin").write_bytes(pout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
