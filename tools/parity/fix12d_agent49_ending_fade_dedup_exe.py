#!/usr/bin/env python3
"""fix12d helper agent-49: original-exe audit for the ending fade / dedup slice.

Independently checks the original shipping executable (never committed) and
the committed decoded story bundle for the two defects fixed by agent-49 r4
(cherry-picked onto the fix12d base):

  A. ShowEnding and HideEnding carry independent FadeSeconds properties:
     - BCS_ChobiCommand_ShowEnding ctor 0x144d86520 defaults FadeSeconds at
       +0xd8 to 0.5f (0x3f000000) and Wait +0xdc to 0; Execute 0x144d86610
       loads [rbx+0xd8] before calling the apply helper 0x144d99e70.
     - BCS_ChobiCommand_HideEnding ctor 0x144d7ef80 zeroes the qword at
       +0x98 (FadeSeconds + KeepBackSeconds) and sets Wait +0xa0 to 1;
       Execute 0x144d7f010 loads [rbx+0x98] (xmm1) and [rbx+0x9c] (xmm2)
       before calling 0x144d99770.
     - Every decoded ShowEnding / HideEnding export in
       analysis/gameplay/story_bundle.json serializes its own FadeSeconds /
       KeepBackSeconds fields (ShowEnding x11, HideEnding x11).

  B. AchieveEnding deduplicates ending records when appending:
     - Wrapper 0x144d72190 reads EndingID [rsi+0x98], rejects <= 0, scans
       0x38-byte entries matching byte[+0x18]==0 and dword[+0x20]==EndingID,
       and calls impl 0x144e051a0 only when such an entry is present.
     - Impl 0x144e051a0 guards edx==0, then for both ending-id arrays
       ([save+0x158] and [save+0x168]) scans the existing int32 entries,
       skips the append when the id is already present (je target) and only
       stores the id (mov [rax+rcx*4], edi) when absent.

Exit codes: 0 = all checks passed, 1 = at least one check failed,
2 = skipped (original exe or capstone/pefile missing).

Usage:
  python tools/parity/fix12d_agent49_ending_fade_dedup_exe.py
  python tools/parity/fix12d_agent49_ending_fade_dedup_exe.py --exe <exe> --json out.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
BUNDLE_PATH = ROOT / "analysis" / "gameplay" / "story_bundle.json"
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class ExeImage:
    def __init__(self, path: Path):
        import pefile  # noqa: F401

        self.pe = pefile.PE(str(path), fast_load=True)
        self.base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.sections = []
        for s in self.pe.sections:
            va = self.base + int(s.VirtualAddress)
            self.sections.append((va, va + int(s.Misc_VirtualSize), int(s.PointerToRawData)))

    def read(self, va: int, size: int) -> bytes:
        rva = va - self.base
        return self.pe.get_data(rva, size)

    def in_exec(self, va: int) -> bool:
        for start, end, _ in self.sections:
            if start <= va < end and self.pe.get_data(va - self.base, 1):
                break
        # Use PE section characteristics for the real answer.
        rva = va - self.base
        for s in self.pe.sections:
            lo = int(s.VirtualAddress)
            if lo <= rva < lo + max(int(s.Misc_VirtualSize), int(s.SizeOfRawData)):
                return bool(int(s.Characteristics) & 0x20000000)
        return False

    def iter_exec_ranges(self):
        for s in self.pe.sections:
            if int(s.Characteristics) & 0x20000000:
                yield (self.base + int(s.VirtualAddress),
                       self.base + int(s.VirtualAddress) + int(s.Misc_VirtualSize))

    def disasm(self, va: int, size: int):
        from capstone import CS_ARCH_X86, CS_MODE_64, Cs

        md = Cs(CS_ARCH_X86, CS_MODE_64)
        out = []
        for insn in md.disasm(self.read(va, size), va):
            out.append({
                "addr": "0x%x" % insn.address,
                "mnemonic": insn.mnemonic,
                "op_str": insn.op_str,
                "text": "%s %s" % (insn.mnemonic, insn.op_str),
            })
        return out


def find_insn(insns, mnemonic, op_str, start=0):
    for idx in range(start, len(insns)):
        i = insns[idx]
        if i["mnemonic"] == mnemonic and i["op_str"] == op_str:
            return idx, i
    return None, None


def add_check(checks, name, ok, detail=None):
    rec = {"check": name, "ok": bool(ok)}
    if detail is not None:
        rec["detail"] = detail
    checks.append(rec)


def scan_callers(img: ExeImage, target_va: int):
    callers = []
    for lo, hi in img.iter_exec_ranges():
        data = img.read(lo, hi - lo)
        for off in range(0, max(0, len(data) - 5)):
            if data[off] != 0xE8:
                continue
            rel = struct.unpack_from("<i", data, off + 1)[0]
            if lo + off + 5 + rel == target_va:
                callers.append("0x%x" % (lo + off))
    return callers


def bundle_fade_audit(checks):
    if not BUNDLE_PATH.is_file():
        add_check(checks, "story_bundle_present", False, str(BUNDLE_PATH))
        return {"present": False}
    doc = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    shows, hides = [], []
    for asset in doc.get("assets", []):
        for exp in asset.get("exports", []):
            cls = exp.get("class_name", "")
            if cls not in ("BCS_ChobiCommand_ShowEnding", "BCS_ChobiCommand_HideEnding"):
                continue
            props = {p["name"]: p.get("value") for p in exp.get("properties", [])}
            rec = {"script": asset.get("basename"), "export_index": exp.get("export_index"),
                   "properties": sorted(props)}
            if cls.endswith("ShowEnding"):
                rec["FadeSeconds"] = props.get("FadeSeconds")
                shows.append(rec)
            else:
                rec["FadeSeconds"] = props.get("FadeSeconds")
                rec["KeepBackSeconds"] = props.get("KeepBackSeconds")
                hides.append(rec)
    show_has_fade = all(r.get("FadeSeconds") is not None for r in shows)
    hide_has_fade = all(r.get("FadeSeconds") is not None for r in hides)
    hide_has_keep = all(r.get("KeepBackSeconds") is not None for r in hides)
    show_values = sorted({round(float(r["FadeSeconds"]), 6) for r in shows})
    hide_values = sorted({round(float(r["FadeSeconds"]), 6) for r in hides})
    keep_values = sorted({round(float(r["KeepBackSeconds"]), 6) for r in hides})
    add_check(checks, "bundle_show_ending_exports_x11", len(shows) == 11, {"count": len(shows)})
    add_check(checks, "bundle_hide_ending_exports_x11", len(hides) == 11, {"count": len(hides)})
    add_check(checks, "bundle_show_ending_fadeseconds_present_all", show_has_fade,
              {"distinct": show_values})
    add_check(checks, "bundle_hide_ending_fadeseconds_keepback_present_all",
              hide_has_fade and hide_has_keep,
              {"fade_distinct": hide_values, "keep_back_distinct": keep_values})
    return {"present": True, "show_count": len(shows), "hide_count": len(hides),
            "show_fade_distinct": show_values, "hide_fade_distinct": hide_values,
            "hide_keep_back_distinct": keep_values, "shows": shows, "hides": hides}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--skip-callers", action="store_true",
                    help="skip the E8 caller scan (faster)")
    args = ap.parse_args(argv)

    exe_path = Path(args.exe)
    if not exe_path.is_file():
        print("SKIP: original exe not found at %s (nothing was verified)" % exe_path)
        return 2
    try:
        import capstone  # noqa: F401
        import pefile  # noqa: F401
    except ImportError as exc:
        print("SKIP: missing python dependency (%s); pip install pefile capstone" % exc)
        return 2

    digest = sha256_file(exe_path)
    size = exe_path.stat().st_size
    img = ExeImage(exe_path)
    checks = []
    add_check(checks, "exe_identity_matches",
              digest == EXPECTED_SHA256 and size == EXPECTED_SIZE,
              {"sha256": digest, "size": size})

    # ---- A. ShowEnding / HideEnding separate FadeSeconds properties --------
    show_ctor = img.disasm(0x144d86520, 0x98)
    idx, i = find_insn(show_ctor, "mov", "dword ptr [rbx + 0xd8], 0x3f000000")
    add_check(checks, "show_ending_ctor_fadeseconds_default_0.5_at_0xd8",
              i is not None, {"insn": i})
    _, i2 = find_insn(show_ctor, "mov", "byte ptr [rbx + 0xdc], 0")
    add_check(checks, "show_ending_ctor_wait_default_false_at_0xdc",
              i2 is not None, {"insn": i2})

    show_exec = img.disasm(0x144d86610, 0x340)
    fi, fade_load = find_insn(show_exec, "movss", "xmm0, dword ptr [rbx + 0xd8]")
    ci, show_call = None, None
    if fi is not None:
        ci, show_call = find_insn(show_exec, "call", "0x144d99e70", start=fi)
    add_check(checks, "show_ending_execute_loads_fadeseconds_0xd8_before_apply",
              fade_load is not None and show_call is not None,
              {"load": fade_load, "apply_call": show_call})

    hide_ctor = img.disasm(0x144d7ef80, 0x40)
    _, i3 = find_insn(hide_ctor, "mov", "qword ptr [rbx + 0x98], rax")
    zero_idx, xor_eax = find_insn(hide_ctor, "xor", "eax, eax")
    add_check(checks, "hide_ending_ctor_zeroes_fade_and_keepback_at_0x98",
              i3 is not None and xor_eax is not None and zero_idx < find_insn(
                  hide_ctor, "mov", "qword ptr [rbx + 0x98], rax")[0],
              {"xor": xor_eax, "store": i3})
    _, i4 = find_insn(hide_ctor, "mov", "byte ptr [rbx + 0xa0], 1")
    add_check(checks, "hide_ending_ctor_wait_default_true_at_0xa0",
              i4 is not None, {"insn": i4})

    hide_exec = img.disasm(0x144d7f010, 0x1d0)
    k_idx, keep_load = find_insn(hide_exec, "movss", "xmm2, dword ptr [rbx + 0x9c]")
    f_idx, hide_fade_load = find_insn(hide_exec, "movss", "xmm1, dword ptr [rbx + 0x98]")
    h_idx, hide_call = find_insn(hide_exec, "call", "0x144d99770")
    add_check(checks, "hide_ending_execute_loads_keepback_0x9c_fade_0x98_before_apply",
              None not in (keep_load, hide_fade_load, hide_call) and
              k_idx < h_idx and f_idx < h_idx,
              {"keep_back_load": keep_load, "fade_load": hide_fade_load,
               "apply_call": hide_call})

    bundle_info = bundle_fade_audit(checks)

    # ---- B. AchieveEnding dedup ---------------------------------------------
    ach_wrap = img.disasm(0x144d72190, 0x220)
    patterns = [
        ("wrapper_reads_ending_id_0x98", "mov", "edi, dword ptr [rsi + 0x98]"),
        ("wrapper_rejects_nonpositive", "jle", "0x144d7235d"),
        ("wrapper_entry_stride_0x38", "imul", "rdx, rax, 0x38"),
        ("wrapper_scans_entry_flag_0x18", "cmp", "byte ptr [rcx + 0x18], bl"),
        ("wrapper_scans_entry_id_0x20", "cmp", "dword ptr [rcx + 0x20], edi"),
        ("wrapper_calls_achieve_impl", "call", "0x144e051a0"),
    ]
    for name, mn, op in patterns:
        _, hit = find_insn(ach_wrap, mn, op)
        add_check(checks, name, hit is not None, {"insn": hit})

    ach_impl = img.disasm(0x144e051a0, 0x1e8)
    _, zero_test = find_insn(ach_impl, "test", "edx, edx")
    _, zero_guard = find_insn(ach_impl, "je", "0x144e05387")
    run_cmp_idx, run_cmp = find_insn(ach_impl, "cmp", "dword ptr [rcx], edi")
    run_skip = None
    if run_cmp_idx is not None:
        _, run_skip = find_insn(ach_impl, "je", "0x144e052ee", start=run_cmp_idx + 1)
    run_append_idx, run_append = find_insn(ach_impl, "mov", "dword ptr [rax + rcx*4], edi")
    add_check(checks, "impl_zero_ending_guard", zero_test is not None and zero_guard is not None,
              {"test": zero_test, "branch": zero_guard})
    add_check(checks, "impl_first_ending_array_dedups_before_append",
              None not in (run_cmp, run_skip, run_append) and
              ach_impl.index(run_cmp) < ach_impl.index(run_skip) < ach_impl.index(run_append),
              {"cmp": run_cmp, "skip_branch": run_skip, "append": run_append})

    _, persisted_cmp = find_insn(ach_impl, "cmp", "dword ptr [rdx], edi")
    _, persisted_skip = find_insn(ach_impl, "je", "0x144e05369")
    append_hits = [x for x in ach_impl if x["mnemonic"] == "mov" and
                   x["op_str"] == "dword ptr [rax + rcx*4], edi"]
    add_check(checks, "impl_persisted_ending_array_dedups_before_append",
              None not in (persisted_cmp, persisted_skip) and len(append_hits) >= 2 and
              ach_impl.index(persisted_cmp) < ach_impl.index(persisted_skip) and
              any(ach_impl.index(persisted_skip) < ach_impl.index(x) for x in append_hits
                  if x is not run_append),
              {"cmp": persisted_cmp, "skip_branch": persisted_skip,
               "append_count": len(append_hits)})
    _, finish_call = find_insn(ach_impl, "call", "0x14211c740")
    add_check(checks, "impl_final_notify_uses_deduped_id", finish_call is not None,
              {"call": finish_call})

    callers = []
    if not args.skip_callers:
        callers = scan_callers(img, 0x144e051a0)
        add_check(checks, "achieve_impl_e8_callers",
                  sorted(callers) == ["0x144d1abde", "0x144d72391"],
                  {"callers": sorted(callers)})

    failures = [c for c in checks if not c["ok"]]
    result = {
        "schema": "dgps4.fix12d.agent49.ending_fade_dedup_exe/1",
        "tool": "tools/parity/fix12d_agent49_ending_fade_dedup_exe.py",
        "exe": {"path": str(exe_path), "sha256": digest, "size": size},
        "checks": checks,
        "failures": failures,
        "passed": len(checks) - len(failures),
        "total": len(checks),
        "bundle": bundle_info,
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("exe: %s sha256=%s size=%d" % (exe_path, digest, size))
    print("checks: %d/%d passed, %d failed" % (len(checks) - len(failures), len(checks), len(failures)))
    for c in failures:
        print("  FAIL %s: %s" % (c["check"], json.dumps(c.get("detail"))))
    print("RESULT:", "PASS" if not failures else "FAIL")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
