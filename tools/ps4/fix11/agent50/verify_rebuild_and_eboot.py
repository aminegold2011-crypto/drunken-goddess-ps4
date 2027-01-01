#!/usr/bin/env python3
"""fix11 helper agent-50 H1b: independent clean-archive PS4 ELF rebuild + create-fself probe.

1. Extracts each declared git commit with `git archive` into a fresh dir (no
   working-tree contamination), configures CMake with the pinned OpenOrbis
   v0.5.4 toolchain + pinned OpenGNM 4b295ca5 libopengnm.a, builds target
   `drunken_goddess` (DG_RENDER_PS4_GNM=ON) and hashes the resulting ELF.
2. Runs the toolchain `create-fself.exe` for the rebuilt ELF and the canonical
   ELF with (a) a bare relative `-in=drunken_goddess.elf` from the ELF
   directory, (b) an absolute `-in=<host path>` (shows the embedded host path),
   and (c) the exact canonical author-host `-in=C:/dgps4-a30/.../drunken_goddess.elf`
   to reproduce the published eboot/oelf hashes byte-for-byte.
Read-only on the repo; writes only under --out-dir and --json-out.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

HOST_RE = re.compile(rb"[A-Za-z]:/[ -~]{3,160}")
STEP_RE = re.compile(r"^\[(\d+)/(\d+)\]")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_host(data: bytes):
    out = []
    for m in HOST_RE.finditer(data):
        try:
            out.append({"offset": m.start(), "text": m.group(0).decode("ascii")})
        except UnicodeDecodeError:
            pass
    return out


def file_info(p: Path, host_scan=True):
    info = {"path": str(p), "bytes": p.stat().st_size, "sha256": sha256_file(p)}
    if host_scan:
        data = p.read_bytes()
        hits = scan_host(data)
        info["host_path_hits"] = len(hits)
        info["host_path_matches"] = hits[:5]
    return info


def run(cmd, cwd=None, env=None, timeout=1800):
    t0 = time.time()
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, errors="replace")
    return {"cmd": cmd if isinstance(cmd, list) else str(cmd), "rc": r.returncode,
            "seconds": round(time.time() - t0, 1), "stdout_tail": r.stdout[-1500:],
            "stderr_tail": r.stderr[-1500:]}


def extract_archive(repo: str, ref: str, dest: Path):
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(["git", "-C", repo, "archive", "--format=tar", ref], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"git archive {ref} failed: {p.stderr.decode('utf-8', 'replace')[:300]}")
    with tarfile.open(fileobj=io.BytesIO(p.stdout)) as tf:
        tf.extractall(dest)
    n = sum(1 for _ in dest.rglob("*") if _.is_file())
    return n, len(p.stdout)


def create_fself(exe: Path, cwd: Path, in_arg: str, out_arg: str, eboot_arg: str, env, pre_copy: Path | None = None):
    if cwd.exists():
        shutil.rmtree(cwd)
    cwd.mkdir(parents=True, exist_ok=True)
    if pre_copy is not None:
        shutil.copy2(pre_copy, cwd / pre_copy.name)
    cmd = [str(exe), f"-in={in_arg}", f"-out={out_arg}", f"-eboot={eboot_arg}", "--paid", "0x3800000000000011"]
    r = run(cmd, cwd=str(cwd), env=env, timeout=300)
    out_p = (cwd / out_arg) if not os.path.isabs(out_arg) else Path(out_arg)
    eb_p = (cwd / eboot_arg) if not os.path.isabs(eboot_arg) else Path(eboot_arg)
    res = {"run": r, "out_exists": out_p.exists(), "eboot_exists": eb_p.exists()}
    if out_p.exists():
        res["oelf"] = file_info(out_p)
    if eb_p.exists():
        res["eboot"] = file_info(eb_p, host_scan=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--toolchain-root", required=True)
    ap.add_argument("--opengnm-include", required=True)
    ap.add_argument("--libopengnm", required=True)
    ap.add_argument("--canonical-elf", required=True)
    ap.add_argument("--canonical-eboot", required=True)
    ap.add_argument("--canonical-oelf", required=True)
    ap.add_argument("--canonical-host-path", default="C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf")
    ap.add_argument("--commit", action="append", default=[], help="label=ref")
    ap.add_argument("--expect", action="append", default=[], help="label=sha256")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--only-canonical-eboot", action="store_true")
    args = ap.parse_args()

    repo = str(Path(args.repo).resolve())
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    tc = Path(args.toolchain_root).resolve()
    cf_exe = tc / "bin" / "windows" / "create-fself.exe"
    canon_elf = Path(args.canonical_elf).resolve()
    canon_eboot = Path(args.canonical_eboot).resolve()
    canon_oelf = Path(args.canonical_oelf).resolve()
    env = dict(os.environ)
    env["OO_PS4_TOOLCHAIN"] = str(tc)
    expects = dict(x.split("=", 1) for x in args.expect)

    report = {
        "schema": "dg.ps4-fix11-agent50.rebuild-eboot/1",
        "toolchain": {
            "toolchain_root": str(tc),
            "create_fself_sha256": sha256_file(cf_exe) if cf_exe.exists() else None,
            "libopengnm": str(Path(args.libopengnm).resolve()),
            "libopengnm_bytes": Path(args.libopengnm).stat().st_size if Path(args.libopengnm).exists() else None,
            "libopengnm_sha256": sha256_file(Path(args.libopengnm)) if Path(args.libopengnm).exists() else None,
            "opengnm_include": str(Path(args.opengnm_include).resolve()),
        },
        "canonical": {
            "elf": file_info(canon_elf),
            "eboot": file_info(canon_eboot, host_scan=True),
            "oelf": file_info(canon_oelf, host_scan=True),
        },
        "rebuilds": {},
        "eboot_experiment": {},
    }

    def cmake_build(label, ref):
        src = out / f"src_{label}"
        bld = out / f"build_{label}"
        n_files, tar_bytes = extract_archive(repo, ref, src)
        if bld.exists():
            shutil.rmtree(bld)
        resolved = subprocess.run(["git", "-C", repo, "rev-parse", f"{ref}^{{commit}}"],
                                  capture_output=True, text=True).stdout.strip()
        cfg = run(["cmake", "-G", "Ninja", "-S", str(src), "-B", str(bld),
                   "-DCMAKE_TOOLCHAIN_FILE=cmake/toolchains/ps4.cmake",
                   f"-DPS4_TOOLCHAIN={tc.as_posix()}",
                   "-DCMAKE_BUILD_TYPE=Release", "-DDG_TARGET_PS4=ON",
                   "-DDG_RENDER_PS4_GNM=ON",
                   f"-DDG_OPENGNM_LIBRARY={Path(args.libopengnm).resolve().as_posix()}",
                   f"-DDG_OPENGNM_INCLUDE_DIR={Path(args.opengnm_include).resolve().as_posix()}",
                   f"-DDG_OPENORBIS_INCLUDE_DIR={(tc / 'include').as_posix()}",
                   "-DDG_PS4_SHADER_DIR=/app0/assets/shaders",
                   "-DDG_BUILD_TESTS=OFF"], timeout=600)
        entry = {"label": label, "ref": ref, "resolved": resolved, "src_files": n_files,
                 "archive_bytes": tar_bytes, "configure": cfg}
        if cfg["rc"] != 0:
            report["rebuilds"][label] = entry
            return None
        steps = None
        t0 = time.time()
        p = subprocess.Popen(["cmake", "--build", str(bld), "--target", "drunken_goddess", "--", "-j", "4"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        tail = []
        for line in p.stdout:
            line = line.rstrip()
            m = STEP_RE.match(line)
            if m:
                steps = f"{m.group(1)}/{m.group(2)}"
            tail.append(line)
            tail = tail[-40:]
        rc = p.wait()
        entry["build"] = {"rc": rc, "seconds": round(time.time() - t0, 1), "last_step": steps,
                          "stdout_tail": tail[-12:]}
        cand = None
        for name in ("bin/drunken_goddess", "bin/drunken_goddess.elf"):
            q = bld / name
            if q.exists() and q.stat().st_size > 0:
                cand = q
                break
        if rc == 0 and cand is not None:
            work = out / f"elf_{label}"
            if work.exists():
                shutil.rmtree(work)
            work.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cand, work / "drunken_goddess.elf")
            entry["elf"] = file_info(work / "drunken_goddess.elf", host_scan=True)
            exp = expects.get(label) or expects.get(ref)
            entry["elf"]["expected_sha256"] = exp
            entry["elf"]["matches_expected"] = (exp is None) or (entry["elf"]["sha256"] == exp)
            report["rebuilds"][label] = entry
            return work / "drunken_goddess.elf"
        report["rebuilds"][label] = entry
        return None

    def eboot_probe(tag: str, elf_dir: Path, elf_name="drunken_goddess.elf"):
        # (a) bare relative -in from ELF dir, twice (determinism)
        rel_runs = []
        for i in range(2):
            cdir = out / f"eboot_{tag}_rel{i}"
            # Relative -in is resolved from the tool's cwd: stage the ELF in the
            # fresh probe dir so the argument string stays bare/relative.
            res = create_fself(cf_exe, cdir, elf_name, "drunken_goddess.oelf", "drunken_goddess.eboot.bin", env,
                               pre_copy=elf_dir / elf_name)
            rel_runs.append(res)
        rel = {"runs": rel_runs, "deterministic": None}
        if rel_runs[0].get("eboot") and rel_runs[1].get("eboot"):
            rel["deterministic"] = (rel_runs[0]["eboot"]["sha256"] == rel_runs[1]["eboot"]["sha256"]
                                    and rel_runs[0]["oelf"]["sha256"] == rel_runs[1]["oelf"]["sha256"])
            rel["eboot"] = {k: v for k, v in rel_runs[0]["eboot"].items() if k != "path"}
            rel["oelf"] = {k: v for k, v in rel_runs[0]["oelf"].items() if k != "path"}
            rel["run_cmd"] = rel_runs[0]["run"]["cmd"]
        # (b) absolute -in
        cdir = out / f"eboot_{tag}_abs"
        abs_in = (elf_dir / elf_name).resolve().as_posix()
        absr = create_fself(cf_exe, cdir, abs_in, "drunken_goddess.oelf", "drunken_goddess.eboot.bin", env)
        absr["in_arg"] = abs_in
        return {"relative_in": rel, "absolute_in": absr}

    built = {}
    if not args.skip_build and not args.only_canonical_eboot:
        for spec in args.commit:
            label, ref = spec.split("=", 1)
            built[label] = cmake_build(label, ref)

    exp = report["eboot_experiment"]
    for label, elf_path in built.items():
        if elf_path is None:
            continue
        exp[label] = eboot_probe(f"rebuilt_{label}", elf_path.parent)
        exp[label]["elf_sha256"] = sha256_file(elf_path)

    # canonical ELF experiments
    cwork = out / "elf_canonical"
    cwork.mkdir(parents=True, exist_ok=True)
    c_elf_copy = cwork / "drunken_goddess.elf"
    if not c_elf_copy.exists() or sha256_file(c_elf_copy) != sha256_file(canon_elf):
        shutil.copy2(canon_elf, c_elf_copy)
    exp["canonical_elf"] = eboot_probe("canonical", cwork)

    # canonical author-host path reproduction: stage canonical ELF at the exact
    # author-host path the original create-fself invocation used, then wrap it.
    host_path = Path(args.canonical_host_path)
    host_parent = host_path.parent
    host_parent.mkdir(parents=True, exist_ok=True)
    if not host_path.exists() or sha256_file(host_path) != sha256_file(canon_elf):
        shutil.copy2(canon_elf, host_path)
    cr = create_fself(cf_exe, out / "eboot_canon_hostpath", args.canonical_host_path,
                      (out / "eboot_canon_hostpath" / "canon_from_hostpath.oelf").as_posix(),
                      (out / "eboot_canon_hostpath" / "canon_from_hostpath.eboot.bin").as_posix(), env)
    cr["matches_canonical_eboot"] = bool(cr.get("eboot") and cr["eboot"]["sha256"] == sha256_file(canon_eboot))
    cr["matches_canonical_oelf"] = bool(cr.get("oelf") and cr["oelf"]["sha256"] == sha256_file(canon_oelf))
    exp["canonical_host_path_repro"] = cr

    # byte-level relation canonical eboot vs path-free canonical eboot
    rel_eb = exp["canonical_elf"].get("relative_in", {})
    if rel_eb.get("eboot") and canon_eboot.exists():
        c = canon_eboot.read_bytes()
        relp = out / "eboot_canonical_rel0" / "drunken_goddess.eboot.bin"
        if relp.exists():
            r = relp.read_bytes()
            first = next((i for i, (a, b) in enumerate(zip(c, r)) if a != b), min(len(c), len(r)))
            exp["canonical_eboot_diff"] = {
                "canonical_bytes": len(c), "path_free_bytes": len(r), "delta_bytes": len(c) - len(r),
                "first_diff_offset": first,
                "canonical_host_path_hits": scan_host(c)[:3],
                "path_free_host_path_hits": scan_host(r)[:3],
            }

    Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json_out).write_text(json.dumps(report, indent=1), encoding="utf-8")

    for label, e in report["rebuilds"].items():
        elf = e.get("elf")
        b = e.get("build", {})
        print(f"REBUILD {label} {str(e.get('resolved'))[:10]} files={e.get('src_files')} "
              f"cfg_rc={e.get('configure',{}).get('rc')} build_rc={b.get('rc')} step={b.get('last_step')} "
              f"elf={(elf or {}).get('bytes')} {str((elf or {}).get('sha256'))[:16]} "
              f"match_expected={(elf or {}).get('matches_expected')} host_tokens={(elf or {}).get('host_path_hits')}")
    for tag, v in exp.items():
        if tag == "canonical_host_path_repro":
            print(f"HOSTPATH repro eboot_match={v.get('matches_canonical_eboot')} oelf_match={v.get('matches_canonical_oelf')} "
                  f"eboot={v.get('eboot',{}).get('sha256','')[:16]} host_hits={v.get('eboot',{}).get('host_path_hits')}")
            continue
        if tag == "canonical_eboot_diff":
            print("DIFF", {k: v[k] for k in ("canonical_bytes", "path_free_bytes", "delta_bytes", "first_diff_offset")})
            continue
        rel = v.get("relative_in", {})
        print(f"EBOOT {tag} elf={str(v.get('elf_sha256'))[:16]} rel_eboot={rel.get('eboot',{}).get('sha256','')[:16]} "
              f"bytes={rel.get('eboot',{}).get('bytes')} host_hits={rel.get('eboot',{}).get('host_path_hits')} "
              f"oelf={rel.get('oelf',{}).get('sha256','')[:16]} deterministic={rel.get('deterministic')} "
              f"abs_host_hits={v.get('absolute_in',{}).get('eboot',{}).get('host_path_hits')}")
    print("wrote", args.json_out)


if __name__ == "__main__":
    main()
