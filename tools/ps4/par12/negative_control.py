#!/usr/bin/env python3
"""P12-B stale-shader negative controls for scripts/ps4/opengnm/validate_sb.py.

Runs a matrix of positive/negative cases against a chosen ``validate_sb.py``
so before/after comparison of the hardened validator is reproducible:

* complete seven-shader base set (must pass);
* stale pre-p23 five-shader set without dg_scene3d pair (must fail);
* stale extra .sb blob left in the directory (must fail);
* PSSL header, GNM file header and OrbShdr corruption (must fail);
* truncated shader, wrong target, swapped stages, missing required shader.

Each case records the command, exit code, manifest entry count/hash and
whether the result matched the expectation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

ALL = [
    "clear.frag.sb",
    "dg_2d.vert.sb",
    "dg_2d.frag.sb",
    "tri_static.vert.sb",
    "tri_static.frag.sb",
    "dg_scene3d.vert.sb",
    "dg_scene3d.frag.sb",
]
OLD5 = ALL[:5]


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--validator", required=True)
    ap.add_argument("--sb-dir", required=True, help="Source directory of valid rebuilt .sb files")
    ap.add_argument("--out-dir", required=True, help="Scratch/output directory for case artifacts")
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args()

    validator = pathlib.Path(args.validator).resolve()
    src_sb = pathlib.Path(args.sb_dir).resolve()
    neg = pathlib.Path(args.out_dir).resolve()
    out_json = pathlib.Path(args.out_json).resolve()
    py = sys.executable

    if neg.exists():
        shutil.rmtree(neg)
    neg.mkdir(parents=True)

    def fresh_dir(name: str, files: list[str] | None = None) -> pathlib.Path:
        d = neg / name
        d.mkdir(parents=True)
        for f in files if files is not None else ALL:
            shutil.copyfile(src_sb / f, d / f)
        return d

    def flip_byte(name: str, dx: int, offset: int) -> pathlib.Path:
        d = fresh_dir(name)
        p = d / "clear.frag.sb"
        data = bytearray(p.read_bytes())
        data[offset] ^= dx
        p.write_bytes(bytes(data))
        return d

    def run_case(
        name: str,
        sb_dir: pathlib.Path,
        expect_rc: int,
        target: str = "base",
        extra: list[str] | None = None,
    ) -> dict:
        manifest = neg / f"{name}.manifest.json"
        cmd = [
            py,
            str(validator),
            "--sb-dir",
            str(sb_dir),
            "--target",
            target,
            "--manifest",
            str(manifest),
        ]
        if extra:
            cmd += extra
        proc = subprocess.run(cmd, capture_output=True, text=True)
        stdout = proc.stdout.strip().splitlines()
        stderr = proc.stderr.strip().splitlines()
        entry_count = None
        manifest_sha = None
        manifest_crlf = None
        if manifest.is_file():
            raw = manifest.read_bytes()
            manifest_sha = hashlib.sha256(raw).hexdigest()
            manifest_crlf = (
                raw.count(b"\r\n") > 0
                and raw.replace(b"\r\n", b"").count(b"\n") == 0
                and raw.replace(b"\r\n", b"").count(b"\r") == 0
            )
            try:
                entry_count = len(json.loads(raw.decode("utf-8")).get("shaders", []))
            except Exception:
                entry_count = "unparsable"
        return {
            "case": name,
            "expect_rc": expect_rc,
            "rc": proc.returncode,
            "pass": proc.returncode == expect_rc,
            "target": target,
            "extra": extra or [],
            "manifest_entries": entry_count,
            "manifest_sha256": manifest_sha,
            "manifest_crlf": manifest_crlf,
            "stdout_tail": stdout[-3:],
            "stderr_tail": stderr[-3:],
            "cmd": " ".join(cmd),
        }

    cases = []

    # 1. positive control: complete canonical 7-blob base set.
    cases.append(run_case("valid7_base", fresh_dir("valid7_base"), 0))

    # 2. stale pre-p23 5-blob set (no dg_scene3d pair).
    cases.append(run_case("stale5_base", fresh_dir("stale5_base", OLD5), 1))
    cases.append(
        run_case(
            "stale5_allow_missing",
            fresh_dir("stale5_allow_missing", OLD5),
            0,
            extra=["--allow-missing-required"],
        )
    )

    # 3. remove a shader that IS required.
    missing = fresh_dir("missing_clear", [f for f in ALL if f != "clear.frag.sb"])
    cases.append(run_case("missing_clear_base", missing, 1))

    # 4. corrupt one byte in the GCN code region of clear.frag.sb:
    #    layout: OrbShdr at 184 (0xb8), gcn_code_size=68, code bytes 116..184;
    #    flip byte at 0x78 (inside GCN code, covered by CRC).
    cases.append(run_case("corrupt_clear_gcn_byte_0x78", flip_byte("corrupt_clear", 0xFF, 0x78), 1))

    # 4b. corrupt one byte in the OrbShdr hash field (inside the CRC region).
    cases.append(run_case("corrupt_clear_orbshdr_hash", flip_byte("corrupt_clear_orbshdr", 0xFF, 0xC8), 1))

    # 4c. PSSL header corruption (bytes outside GCN CRC region).
    cases.append(run_case("pssl_shadertype_0x0c_flip", flip_byte("pssl_shadertype", 0x01, 0x0C), 1))
    cases.append(run_case("pssl_codesize_0x10_flip", flip_byte("pssl_codesize", 0x01, 0x10), 1))
    cases.append(run_case("pssl_header_byte_0x20_flip", flip_byte("pssl_header_byte", 0xFF, 0x20), 1))

    # 4d. GNM shader file header corruption (outside GCN CRC region).
    cases.append(run_case("gnm_header_verminor_0x2a_flip", flip_byte("gnm_header_verminor", 0x01, 0x2A), 1))
    cases.append(run_case("gnm_header_auxdata_0x2e_flip", flip_byte("gnm_header_auxdata", 0x01, 0x2E), 1))

    # 4e. OrbShdr version byte (inside CRC region, but check fires first).
    cases.append(run_case("orbshdr_version_0xbf_flip", flip_byte("orbshdr_version", 0x01, 0xBF), 1))

    # 5. truncate a shader.
    trunc = fresh_dir("truncate_clear")
    p = trunc / "clear.frag.sb"
    p.write_bytes(p.read_bytes()[:100])
    cases.append(run_case("truncate_clear", trunc, 1))

    # 6. wrong GPU target: base blobs validated as neo.
    cases.append(run_case("valid7_wrong_target_neo", fresh_dir("valid7_wrong_target_neo"), 1, target="neo"))

    # 7. stage swap: dg_2d.vert.sb holds the fragment blob and vice versa.
    swapped = fresh_dir("stage_swap")
    shutil.copyfile(src_sb / "dg_2d.frag.sb", swapped / "dg_2d.vert.sb")
    shutil.copyfile(src_sb / "dg_2d.vert.sb", swapped / "dg_2d.frag.sb")
    cases.append(run_case("stage_swap_dg2d", swapped, 1))

    # 8. stale extra blob present in the shader directory (valid CRC, not in set).
    extra_dir = fresh_dir("stale_extra_old_blob")
    (extra_dir / "old_blob.frag.sb").write_bytes((src_sb / "clear.frag.sb").read_bytes())
    cases.append(run_case("extra_stale_blob_present", extra_dir, 1))

    all_pass = all(c["pass"] for c in cases)
    out = {
        "schema": "par12-agent56-stale-shader-negative-control/2",
        "validator": str(validator),
        "validator_sha256": sha256_file(validator),
        "src_sb_dir": str(src_sb),
        "src_sb_sha256": {f: sha256_file(src_sb / f) for f in ALL},
        "cases": cases,
        "all_expectations_met": all_pass,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")
    for c in cases:
        last = (c["stderr_tail"] or c["stdout_tail"] or [""])[-1]
        print(
            f"{c['case']:30s} rc={c['rc']} expect={c['expect_rc']} "
            f"pass={c['pass']} entries={c['manifest_entries']} last={last[:110]}"
        )
    print(f"all_expectations_met={all_pass}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
