#!/usr/bin/env python3
"""Byte-level PS4 ELF final gate scan (agent-19 p93, URGENT crash fix P0).

Rejects the host-mangled shader dir bug (MSYS converting /app0/assets/shaders to
C:/Program Files/Git/app0/assets/shaders) and other Windows host-path leaks.

Checks:
  * ZERO host path tokens: C:/ C:\ D:/ "Program Files" "/Git/" "\\Users\\" /Users/ /c/ AppData OneDrive dgps4-a
  * EXACTLY ONE NUL-delimited "/app0/assets/shaders" C string (no other copy embedded in a mangled string)
  * ELF64 little-endian, e_machine EM_X86_64; sha256/size recorded
Exit 0 only if all PASS.
"""
from __future__ import annotations
import argparse, hashlib, json, struct, sys
from pathlib import Path

HOST_TOKENS = [b"C:/", b"C:\\", b"D:/", b"Program Files", b"/Git/", b"\\Users\\", b"/Users/", b"/c/", b"AppData", b"OneDrive", b"dgps4-a"]
SHADER = b"/app0/assets/shaders"


def scan(path: Path):
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    host_hits = {}
    for t in HOST_TOKENS:
        pos = []
        start = 0
        while True:
            i = data.find(t, start)
            if i < 0:
                break
            pos.append(i)
            start = i + 1
            if len(pos) >= 10:
                break
        if pos:
            host_hits[t.decode("latin1")] = pos
    # exact NUL-delimited occurrences of /app0/assets/shaders
    nul_hits = []
    start = 0
    while True:
        i = data.find(SHADER, start)
        if i < 0:
            break
        before = data[i - 1] if i > 0 else 0
        after_idx = i + len(SHADER)
        after = data[after_idx] if after_idx < len(data) else 0
        nul_hits.append({"offset": i, "before": before, "after": after, "nul_wrapped": before == 0 and after == 0})
        start = i + 1
    total_shader = len(nul_hits)
    clean_shader = [h for h in nul_hits if h["nul_wrapped"]]
    mangled = data.find(b"C:/Program Files/Git/app0/assets/shaders")
    elf_ok = len(data) >= 64 and data[:4] == b"\x7fELF" and data[4] == 2 and data[5] == 1
    e_machine = struct.unpack_from("<H", data, 18)[0] if elf_ok else None
    checks = {
        "elf64_le": elf_ok,
        "em_x86_64": e_machine == 62,
        "zero_host_tokens": len(host_hits) == 0,
        "no_mangled_shader": mangled < 0,
        "exactly_one_clean_shader_token": len(clean_shader) == 1 and total_shader == 1,
    }
    return {
        "schema": "p93_agent19_elf_token_scan_v1",
        "path": str(path),
        "bytes": len(data),
        "sha256": sha,
        "e_machine": e_machine,
        "host_token_hits": host_hits,
        "mangled_shader_offset": mangled if mangled >= 0 else None,
        "shader_occurrences_total": total_shader,
        "shader_occurrences": nul_hits,
        "clean_shader_offsets": [h["offset"] for h in clean_shader],
        "checks": checks,
        "result": "PASS" if all(checks.values()) else "FAIL",
    }


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = scan(Path(a.elf))
    txt = json.dumps(r, indent=2, sort_keys=True) + "\n"
    if a.out:
        Path(a.out).write_text(txt, encoding="utf-8")
    if a.json:
        print(txt, end="")
    else:
        print(f"ELF {a.elf}: bytes={r['bytes']} sha256={r['sha256']}")
        print(f"host_token_hits={r['host_token_hits']} shader_total={r['shader_occurrences_total']} clean_offsets={[hex(x) for x in r['clean_shader_offsets']]}")
        print("checks: " + " ".join(f"{k}={'PASS' if v else 'FAIL'}" for k, v in r["checks"].items()))
        print("RESULT:", r["result"])
    return 0 if r["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
