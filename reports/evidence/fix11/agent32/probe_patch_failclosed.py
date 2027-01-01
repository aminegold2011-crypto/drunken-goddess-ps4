"""Fail-closed probes for the proposed agent-32 fix11 patch (run in a patched worktree).

Verifies:
  1. write_reproduce rejects additive inputs when --packaging-lock is set.
  2. package_full plan_extra_files rejects additive --extra-file/--shader-dir/
     --extra-file-list together with --packaging-lock.
  3. verify_p30_release checks report/build-info lock consistency (unit tests).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(args: list[str], cwd: Path | None = None) -> dict:
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    return {
        "cmd": args,
        "rc": proc.returncode,
        "stdout": proc.stdout[-800:],
        "stderr": proc.stderr[-800:],
    }


def main() -> int:
    repo = Path(sys.argv[1]).resolve()
    out: dict = {"repo": str(repo), "probes": {}}

    # Python-level probes against the patched worktree.
    sys.path.insert(0, str(repo))
    sys.path.insert(0, str(repo / "scripts" / "ps4"))
    sys.path.insert(0, str(repo / "scripts" / "ps4" / "ci"))
    import package_full as pf
    import write_reproduce as wr

    lock = repo / "analysis" / "packaging" / "release_inputs.lock.json"
    tmp = Path(tempfile.mkdtemp(prefix="dgps4-a32-patch-"))
    extra = tmp / "extra.bin"
    extra.write_bytes(b"additive")
    out["probes"]["plan_extra_file_with_lock"] = {
        "lock_exists": lock.is_file(),
    }
    for name, extra_args in (
        ("extra_file", {"extra_file": [[str(extra), "assets/extra.bin"]]}),
        ("shader_dir", {"shader_dir": str(repo / "analysis" / "packaging" / "shaders" / "gnm")}),
        ("extra_file_list", {"extra_file_list": str(tmp / "list.tsv")}),
    ):
        args = argparse.Namespace(
            mode="full", bundle_dir=None, packaging_lock=str(lock),
            inputs_root=None, lock_repo_root=str(repo),
            shader_dir=None, extra_file=None, extra_file_list=None,
        )
        for k, v in extra_args.items():
            setattr(args, k, v)
        try:
            pf.plan_extra_files(args)
            out["probes"]["plan_extra_file_with_lock"][name] = {
                "rejected": False, "error": None}
        except pf.PackageError as exc:
            out["probes"]["plan_extra_file_with_lock"][name] = {
                "rejected": True, "error": str(exc)}

    wr_out = tmp / "reproduce.sh"
    wr_args = wr.build_parser().parse_args(
        [
            "--out", str(wr_out),
            "--repo-root", "/repo/root",
            "--mode", "full",
            "--content-id", "IV0000-DGOD00001_00-DRUNKENGODDESS00",
            "--title-id", "DGOD00001",
            "--title", "Drunken Goddess Reflux",
            "--version", "1.00",
            "--toolchain", "/opt/openorbis",
            "--packaging-lock", "analysis/packaging/release_inputs.lock.json",
            "--extra-file", str(extra), "assets/extra.bin",
        ]
    )
    try:
        wr.write_reproduce(wr_args)
        out["probes"]["write_reproduce_lock_additive"] = {
            "rejected": False, "error": None}
    except SystemExit as exc:
        out["probes"]["write_reproduce_lock_additive"] = {
            "rejected": True, "error": str(exc)}
    except Exception as exc:  # noqa: BLE001
        out["probes"]["write_reproduce_lock_additive"] = {
            "rejected": True, "error": f"{type(exc).__name__}: {exc}"}

    # Wrapper env guard probe via Git Bash (dry-run, additive env with lock).
    bash = r"C:\Program Files\Git\bin\bash.exe"
    wd = str(repo).replace("\\", "/")
    script = (
        f"cd '{wd}' && PS4_PACKAGE_MODE=full PS4_PACKAGE_DRY_RUN=1 "
        f"PS4_BUNDLE_DIR='D:/fix11/bundle_v2' "
        f"PS4_SHADER_DIR='analysis/packaging/shaders/gnm' "
        f"bash scripts/ps4/ci/build-ps4-full-package.sh"
    )
    out["probes"]["wrapper_shader_dir_with_lock"] = run([bash, "-c", script])
    script2 = (
        f"cd '{wd}' && PS4_PACKAGE_MODE=full PS4_PACKAGE_DRY_RUN=1 "
        f"PS4_BUNDLE_DIR='D:/fix11/bundle_v2' "
        f"PS4_PREPARED_MOVIES_MANIFEST='analysis/video/prepared_movies_manifest.json' "
        f"bash scripts/ps4/ci/build-ps4-full-package.sh"
    )
    out["probes"]["wrapper_prepared_manifest_with_lock"] = run([bash, "-c", script2])

    # Negative/positive: tamper report lock counts in a copied real-owner release
    # (handled by unit tests; record test command results separately).
    out_path = ROOT / "patch_probes.json"
    out_path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
