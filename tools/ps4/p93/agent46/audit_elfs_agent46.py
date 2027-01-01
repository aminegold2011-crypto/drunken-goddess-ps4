#!/usr/bin/env python3
"""agent-46 PS4 ELF byte audit for p93 (stdlib + optional readelf).

Checks each PS4 ELF for Windows host-path leaks, the compile-time default
shader directory token, dynamic NEEDED libraries, ELF header identity and
symbol/doc tokens; emits a JSON report and a printable-string set diff.

Usage:
  python audit_elfs_agent46.py --out audit.json \
      --elf be81fbd2=C:/path/be81fbd2.elf \
      --elf f5f288ed=C:/path/f5f288ed.elf \
      --elf p95p87=C:/path/a1b86d9f.elf \
      --diff p95_950c7ed0:p95p87_a1b86d9f \
      [--readelf C:/mingw64/bin/readelf.exe]
"""
import argparse
import hashlib
import json
import re
import subprocess
import time

HOST_TOKENS = [b"C:/", b"C:\\", b"D:/", b"Program Files", b"\\Users\\", b"/Users/",
               b"/c/", b"dgps4-a", b"/Git/", b"\\Git\\", b"AppData", b"OneDrive",
               b"TEST-INCOMPLETE", b"interim-"]
SYMBOL_TOKENS = ["p87_agent43", "CookedLevelCosts", "current_fam_alcohol_max",
                 "get_reroll_cost", "p16_agent37", "refresh_recovered_level_state",
                 "CalcVictoryCoinReward", "RecoveredGameLevel"]
PRINTABLE_RUN = re.compile(rb"[\x20-\x7e]{8,}")


def find_all(data, token):
    out, start = [], 0
    while True:
        i = data.find(token, start)
        if i < 0:
            return out
        out.append(i)
        start = i + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", action="append", default=[], metavar="NAME=PATH")
    ap.add_argument("--diff", action="append", default=[], metavar="NAME_A:NAME_B")
    ap.add_argument("--readelf", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    elfs = {}
    for item in args.elf:
        name, _, path = item.partition("=")
        elfs[name] = path
    if not elfs:
        ap.error("at least one --elf NAME=PATH is required")

    out = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "tool": "tools/ps4/p93/agent46/audit_elfs_agent46.py",
           "elfs": {}}
    strings = {}
    for name, path in elfs.items():
        b = open(path, "rb").read()
        e = {"path": path, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
        e["host_token_counts"] = {t.decode("utf-8", "replace"): len(find_all(b, t))
                                  for t in HOST_TOKENS}
        e["c_slash_offsets"] = [hex(x) for x in find_all(b, b"C:/")]
        e["c_slash_ctx"] = [repr(b[max(0, x - 24):x + 60]) for x in find_all(b, b"C:/")]
        e["standalone_slash_app0_assets_shaders"] = b.count(b"\x00/app0/assets/shaders\x00")
        e["app0_assets_shaders_any_count"] = b.count(b"/app0/assets/shaders")
        e["app0_assets_shaders_offsets"] = [hex(x) for x in find_all(b, b"/app0/assets/shaders")]
        e["app0_assets_shaders_ctx"] = [repr(b[x - 24:x + 44])
                                        for x in find_all(b, b"/app0/assets/shaders")]
        e["dg_ps4_shader_dir_macro"] = b.count(b"DG_PS4_SHADER_DIR")
        e["dgps4_schema_ids"] = sorted(set(
            m.group().decode("ascii", "replace")
            for m in re.finditer(rb"dgps4\.[a-z0-9_.\-]+", b)))
        e["symbol_token_counts"] = {t: b.count(t.encode()) for t in SYMBOL_TOKENS}
        if args.readelf:
            r = subprocess.run([args.readelf, "-dW", path], capture_output=True, text=True)
            e["needed"] = sorted(set(re.findall(r"Shared library: \[([^\]]+)\]", r.stdout)))
            h = subprocess.run([args.readelf, "-hW", path], capture_output=True, text=True)
            e["elf_header"] = {}
            for key in ("Class", "Machine", "Type", "Entry point address"):
                m = re.search(key + r":\s*(.*)", h.stdout)
                e["elf_header"][key] = m.group(1).strip() if m else None
        e["ok_clean_shader_default"] = (
            e["host_token_counts"]["C:/"] == 0 and
            e["host_token_counts"]["C:\\"] == 0 and
            e["host_token_counts"]["Program Files"] == 0 and
            e["standalone_slash_app0_assets_shaders"] == 1 and
            e["app0_assets_shaders_any_count"] == 1 and
            e["dg_ps4_shader_dir_macro"] == 1)
        out["elfs"][name] = e
        strings[name] = set(PRINTABLE_RUN.findall(b))
    out["string_diffs"] = {}
    for item in args.diff:
        a_name, _, b_name = item.partition(":")
        only_b = sorted(x.decode("ascii", "replace") for x in (strings[b_name] - strings[a_name]))
        only_a = sorted(x.decode("ascii", "replace") for x in (strings[a_name] - strings[b_name]))
        out["string_diffs"]["%s_vs_%s" % (a_name, b_name)] = {
            "only_in_%s_count" % b_name: len(only_b),
            "only_in_%s_count" % a_name: len(only_a),
            "only_in_%s_sample" % b_name: only_b[:80],
            "only_in_%s_sample" % a_name: only_a[:30],
        }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    for name, e in out["elfs"].items():
        print(name, e["bytes"], e["sha256"][:16],
              "clean=" + str(e["ok_clean_shader_default"]),
              "C:/=" + str(e["host_token_counts"]["C:/"]),
              "standalone=" + str(e["standalone_slash_app0_assets_shaders"]),
              "p87=" + str(e["symbol_token_counts"]["p87_agent43"]),
              "coin=" + str(e["symbol_token_counts"]["CalcVictoryCoinReward"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
