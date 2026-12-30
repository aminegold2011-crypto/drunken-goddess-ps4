#!/usr/bin/env python3
"""Deterministic build-path verifier for p92 helper agent-38.

Checks the GNM-ON and GNM-OFF build-path artifacts produced by
scripts/ps4/ci/build-ps4-runtime.sh:
  * static: bash -n on the PS4 CI scripts, validate-workflow.py, the 7-shader
    GNM set in gnm_prepare.sh + compile_shaders.py + GLSL sources;
  * GNM-ON: build-info.txt, shader-manifest.json (7 .sb), SHA256SUMS.txt,
    pkg_validate (28 OK / 0 FAIL), DT_NEEDED + 14 sceGnm imports, header;
  * GNM-OFF: build-info.txt switch (render_ps4_gnm=OFF / nullptr-hook), no
    opengnm/Ps4GnmBackend/Ps4GnmDevice symbols, no shader staging.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

EXPECTED_SHADERS = [
    "clear.frag.sb",
    "dg_2d.vert.sb",
    "dg_2d.frag.sb",
    "tri_static.vert.sb",
    "tri_static.frag.sb",
    "dg_scene3d.vert.sb",
    "dg_scene3d.frag.sb",
]
EXPECTED_GLSL = [s[:-3] + ".glsl" for s in EXPECTED_SHADERS]
NEEDED_ON = [
    "libkernel.so", "libSceAudioOut.so", "libScePad.so",
    "libSceUserService.so", "libSceVideoOut.so", "libSceGnmDriver.so",
]
MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_kv(p: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def find_bash() -> str | None:
    for c in (shutil.which("bash"),
              r"C:\Program Files\Git\bin\bash.exe",
              "/bin/bash"):
        if c and Path(c).exists():
            return c
    return None


def find_llvm_nm() -> str | None:
    for c in (shutil.which("llvm-nm"), shutil.which("llvm-nm.exe"),
              r"C:\Program Files\LLVM\bin\llvm-nm.exe"):
        if c and Path(c).exists():
            return c
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--gnm-on", required=True)
    ap.add_argument("--gnm-off", required=True)
    ap.add_argument("--gnm-log", required=True)
    ap.add_argument("--gnm-off-log", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", default=None)
    args = ap.parse_args()

    repo = Path(args.repo_root).resolve()
    on = Path(args.gnm_on).resolve()
    off = Path(args.gnm_off).resolve()
    on_log = Path(args.gnm_log).resolve()
    off_log = Path(args.gnm_off_log).resolve()
    checks: list[dict] = []
    observations: list[str] = []

    def check(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "passed": bool(ok), "detail": detail})

    # ---------- static build path ----------
    bash = find_bash()
    scripts = [repo / "scripts/ps4/ci/gnm_prepare.sh",
               repo / "scripts/ps4/ci/build-ps4-runtime.sh",
               repo / "scripts/ps4/ci/build-ps4-full-package.sh"]
    if bash and all(s.is_file() for s in scripts):
        rel = [str(s).replace("\\", "/") for s in scripts]
        # Git Bash needs /c/... paths on Windows
        if os.name == "nt":
            rel = ["/" + r[0].lower() + r[2:] for r in rel]
        r = subprocess.run([bash, "-n"] + rel, capture_output=True, text=True)
        check("static_bash_syntax", r.returncode == 0,
              f"bash -n 3 CI scripts rc={r.returncode} stderr={r.stderr.strip()[:120]}")
    else:
        check("static_bash_syntax", False, "bash or scripts missing")

    wf = subprocess.run(
        [sys.executable, str(repo / "scripts/ps4/ci/validate-workflow.py"),
         "--root", str(repo)], capture_output=True, text=True)
    wf_txt = (wf.stdout + wf.stderr).strip()
    check("static_validate_workflow",
          wf.returncode == 0 and "OK" in wf_txt and "0 error" in wf_txt,
          f"rc={wf.returncode} {wf_txt.splitlines()[-1] if wf_txt else ''}")

    gnm_prep = (repo / "scripts/ps4/ci/gnm_prepare.sh").read_text(encoding="utf-8", errors="replace")
    m = re.search(r"GNM_SHADER_SET=\(([^)]*)\)", gnm_prep)
    set_shaders = m.group(1).split() if m else []
    check("static_gnm_shader_set_7",
          sorted(set_shaders) == sorted(EXPECTED_SHADERS),
          f"GNM_SHADER_SET count={len(set_shaders)} "
          f"missing={[s for s in EXPECTED_SHADERS if s not in set_shaders]}")

    cs = (repo / "src/render/ps4/scripts/compile_shaders.py").read_text(encoding="utf-8", errors="replace")
    missing_cs = [s[:-3] for s in EXPECTED_SHADERS if f'"{s[:-3]}"' not in cs]
    missing_glsl = [g for g in EXPECTED_GLSL if not (repo / "src/render/ps4/shaders" / g).is_file()]
    check("static_compile_shaders_7",
          not missing_cs and not missing_glsl,
          f"compile_shaders entries={len(EXPECTED_SHADERS) - len(missing_cs)}/7 "
          f"glsl_sources={len(EXPECTED_GLSL) - len(missing_glsl)}/7"
          + (f" missing={missing_cs + missing_glsl}" if (missing_cs or missing_glsl) else ""))

    brt = (repo / "scripts/ps4/ci/build-ps4-runtime.sh").read_text(encoding="utf-8", errors="replace")
    switch_ok = ("-DDG_RENDER_PS4_GNM=$RENDER_GNM" in brt
                 and 'RENDER_GNM="${PS4_RENDER_PS4_GNM:-ON}"' in brt
                 and 'RENDER_GNM" == ON' in brt
                 and "GNM renderer disabled (DG_RENDER_PS4_GNM=OFF): using nullptr GCM hook stub" in brt)
    check("static_gnm_switch", switch_ok,
          "build-ps4-runtime.sh PS4_RENDER_PS4_GNM default ON, OFF branch -> nullptr GCM hook stub, "
          "-DDG_RENDER_PS4_GNM=$RENDER_GNM")

    # ---------- GNM-ON artifacts ----------
    on_info_p = on / "build-info.txt"
    on_info = parse_kv(on_info_p) if on_info_p.is_file() else {}
    on_elf = on / "drunken_goddess.elf"
    on_elf_ok = on_elf.is_file()
    on_elf_sha = sha256_file(on_elf) if on_elf_ok else ""
    check("gnm_on_build_info",
          on_info.get("render_ps4_gnm") == "ON"
          and on_info.get("gnm_backend") == "opengnm"
          and on_info.get("shader_sb_count") == "7"
          and on_info.get("shaders_console_path") == "/app0/assets/shaders"
          and on_info.get("packaging") == "ok"
          and on_info.get("pkg_validate_ok_checks") == "28"
          and on_elf_ok
          and on_info.get("elf_sha256") == on_elf_sha
          and on_info.get("elf_bytes") == str(on_elf.stat().st_size if on_elf_ok else -1),
          f"render_ps4_gnm={on_info.get('render_ps4_gnm')} gnm_backend={on_info.get('gnm_backend')} "
          f"shader_sb_count={on_info.get('shader_sb_count')} elf_bytes={on_info.get('elf_bytes')} "
          f"elf_sha256={on_elf_sha[:16]}...")

    man_p = on / "shader-manifest.json"
    man_ok = False
    man_detail = "shader-manifest.json missing"
    if man_p.is_file():
        man = json.loads(man_p.read_text(encoding="utf-8"))
        man_sha = sha256_file(man_p)
        entries = man.get("shaders", [])
        files = sorted(e.get("file", "") for e in entries)
        bad = []
        for e in entries:
            p = on / "app0/assets/shaders" / e["file"]
            if not p.is_file():
                bad.append(f"{e['file']}:missing")
                continue
            if sha256_file(p) != e["sha256"]:
                bad.append(f"{e['file']}:sha")
            if p.stat().st_size != e["size"]:
                bad.append(f"{e['file']}:size")
        staged = sorted(p.name for p in (on / "app0/assets/shaders").glob("*.sb"))
        man_ok = (len(entries) == 7 and files == sorted(EXPECTED_SHADERS)
                  and not bad and staged == sorted(EXPECTED_SHADERS)
                  and man_sha == MANIFEST_SHA
                  and on_info.get("shader_manifest_sha256") == man_sha)
        man_detail = (f"entries={len(entries)} staged={len(staged)} target={man.get('target')} "
                      f"manifest_sha256={man_sha[:16]}... matching_sha={not bad}")
    check("gnm_on_shader_manifest", man_ok, man_detail)

    sums_p = on / "SHA256SUMS.txt"
    sums_bad = []
    sums_n = 0
    listed = set()
    if sums_p.is_file():
        for line in sums_p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or " *" not in line:
                continue
            h, name = line.split(" *", 1)
            listed.add(name)
            p = on / name
            sums_n += 1
            if not p.is_file() or sha256_file(p) != h:
                sums_bad.append(name)
    needed_listed = ["drunken_goddess.elf", "drunken_goddess.oelf",
                     "drunken_goddess.eboot.bin", "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
                     "shader-manifest.json"] + [f"app0/assets/shaders/{s}" for s in EXPECTED_SHADERS]
    missing_listed = [n for n in needed_listed if n not in listed]
    check("gnm_on_sha256sums",
          sums_p.is_file() and not sums_bad and not missing_listed and sums_n >= 20,
          f"entries={sums_n} bad={sums_bad} missing_required={missing_listed}")

    on_txt = on_log.read_text(encoding="utf-8", errors="replace") if on_log.is_file() else ""
    on_ok = len(re.findall(r"^\[OK\]", on_txt, re.M))
    on_fail = len(re.findall(r"^\[FAIL\]", on_txt, re.M))
    check("gnm_on_pkg_validate", on_ok == 28 and on_fail == 0,
          f"pkg_validate [OK]={on_ok} [FAIL]={on_fail} in gnm-build.log")

    imp = on / "drunken_goddess.imports.txt"
    hdr = on / "drunken_goddess.readelf-header.txt"
    imp_txt = imp.read_text(encoding="utf-8", errors="replace") if imp.is_file() else ""
    hdr_txt = hdr.read_text(encoding="utf-8", errors="replace") if hdr.is_file() else ""
    needed_txt = ""
    if "== dynamic ==" in imp_txt:
        needed_txt = imp_txt.split("== dynamic ==", 1)[1].split("==", 1)[0]
    missing_needed = [n for n in NEEDED_ON if f"[{n}]" not in needed_txt]
    gnm_imports = len(re.findall(r"^sceGnm", imp_txt, re.M))
    check("gnm_on_elf_imports_header",
          not missing_needed and gnm_imports == 14
          and "DYN (Position-Independent Executable file)" in hdr_txt
          and "Advanced Micro Devices X86-64" in hdr_txt
          and "genuine" not in imp_txt,
          f"NEEDED missing={missing_needed} sceGnm_imports={gnm_imports} "
          f"e_type={'DYN' if 'DYN' in hdr_txt else '?'} machine={'x86-64' if 'X86-64' in hdr_txt else '?'}")

    # ---------- GNM-OFF switch build ----------
    off_info_p = off / "build-info.txt"
    off_info = parse_kv(off_info_p) if off_info_p.is_file() else {}
    off_elf = off / "drunken_goddess.elf"
    off_elf_ok = off_elf.is_file()
    off_elf_sha = sha256_file(off_elf) if off_elf_ok else ""
    check("gnm_off_build_info",
          off_info.get("render_ps4_gnm") == "OFF"
          and off_info.get("gnm_backend") == "nullptr-hook"
          and "shader_sb_count" not in off_info
          and "shaders_console_path" not in off_info
          and off_info.get("packaging") == "ok"
          and off_info.get("pkg_validate_ok_checks") == "28"
          and off_elf_ok
          and off_info.get("elf_sha256") == off_elf_sha
          and off_elf_sha != on_elf_sha,
          f"render_ps4_gnm={off_info.get('render_ps4_gnm')} gnm_backend={off_info.get('gnm_backend')} "
          f"elf_bytes={off_info.get('elf_bytes')} elf_sha256={off_elf_sha[:16]}...")

    nm = find_llvm_nm()
    off_gnm_syms = None
    if nm and off_elf_ok:
        out = subprocess.check_output([nm, "--defined-only", "--demangle", str(off_elf)],
                                      text=True, errors="replace")
        pat = re.compile(r"Ps4GnmBackend|Ps4GnmDevice|opengnm", re.I)
        off_gnm_syms = [ln for ln in out.splitlines() if pat.search(ln)]
    check("gnm_off_no_gnm_backend_symbols",
          off_gnm_syms is not None and len(off_gnm_syms) == 0,
          f"opengnm/Ps4GnmBackend/Ps4GnmDevice symbols in OFF ELF={len(off_gnm_syms or [])}")

    off_shader_dir = off / "app0"
    off_imp = off / "drunken_goddess.imports.txt"
    off_imp_txt = off_imp.read_text(encoding="utf-8", errors="replace") if off_imp.is_file() else ""
    off_gnm_imports = len(re.findall(r"^sceGnm", off_imp_txt, re.M))
    check("gnm_off_no_shader_staging",
          not off_shader_dir.exists() and off_gnm_imports <= 1,
          f"app0_dir_exists={off_shader_dir.exists()} OFF sceGnm_imports={off_gnm_imports}")

    off_txt = off_log.read_text(encoding="utf-8", errors="replace") if off_log.is_file() else ""
    off_ok = len(re.findall(r"^\[OK\]", off_txt, re.M))
    off_fail = len(re.findall(r"^\[FAIL\]", off_txt, re.M))
    check("gnm_off_pkg_validate", off_ok == 28 and off_fail == 0,
          f"pkg_validate [OK]={off_ok} [FAIL]={off_fail} in gnm-off-build.log")

    # ---------- observations ----------
    if on_info:
        observations.append(
            "GNM-ON toolchain: " + ", ".join(
                f"{k}={on_info.get(k)}" for k in
                ("compiler", "linker", "cmake", "openorbis_version", "openorbis_sha256")
                if k in on_info))
        observations.append(
            f"psbc_sha256={on_info.get('psbc_sha256')} libopengnm_sha256={on_info.get('libopengnm_sha256')} "
            f"shader_manifest_sha256={on_info.get('shader_manifest_sha256')}")
        observations.append(
            "OELF/eboot/PKG hashes are non-deterministic across hosts; ELF hash is deterministic.")
    if "reusing checkout at pinned 28697f00" in on_txt:
        observations.append("opengnm-psbc pinned 28697f00..., opengnm pinned 4b295ca5..., "
                            "SPIRV-Headers ce4f29cd..., Vulkan-Headers b32b336a...")
    for bad in ("openorbis_version=unknown",):
        if bad in on_txt or on_info.get("openorbis_version") == "unknown":
            observations.append(
                "Toolchain copy lacks .dgps4-openorbis-ci marker: build-info reports "
                "openorbis_version=unknown/openorbis_sha256=unknown (same as a54); "
                "PS4Toolchain binaries are the copied v0.5.4 tree.")

    passed = sum(1 for c in checks if c["passed"])
    total = len(checks)
    result = {
        "tool": "tools/ps4/p92/agent38/verify_build_paths.py",
        "repo_root": str(repo),
        "gnm_on_dir": str(on),
        "gnm_off_dir": str(off),
        "gnm_on_elf_sha256": on_elf_sha,
        "gnm_on_elf_bytes": on_elf.stat().st_size if on_elf_ok else None,
        "gnm_off_elf_sha256": off_elf_sha,
        "gnm_off_elf_bytes": off_elf.stat().st_size if off_elf_ok else None,
        "passed": passed == total,
        "checks_passed": passed,
        "checks_total": total,
        "checks": checks,
        "observations": observations,
    }
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(f"[{'PASS' if c['passed'] else 'FAIL'}] {c['id']}: {c['detail']}")
    for o in observations:
        print(f"[NOTE] {o}")
    print(f"summary: {passed}/{total} build-path checks passed")
    if args.md:
        lines = [
            "# p92 build-path verification (agent-38)",
            "",
            f"- Result: **{passed}/{total} checks passed**",
            f"- GNM-ON ELF: {result['gnm_on_elf_bytes']:,} bytes `{on_elf_sha}`",
            f"- GNM-OFF ELF: {result['gnm_off_elf_bytes'] or 0:,} bytes `{off_elf_sha}`",
            "",
            "| Check | Result | Detail |",
            "|---|---|---|",
        ]
        for c in checks:
            lines.append(f"| `{c['id']}` | {'PASS' if c['passed'] else 'FAIL'} | {c['detail'].replace('|', '/')} |")
        lines += ["", "## Observations", ""] + [f"- {o}" for o in observations] + [""]
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text("\n".join(lines), encoding="utf-8")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
