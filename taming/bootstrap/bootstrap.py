#!/usr/bin/env python3
"""Reproducible bootstrap for the Taming Massage Parlor Unity project (tam01).

Steps (all pinned by manifest.json next to this script):
  1. Download the public GitHub Actions artifacts taming-unity-export (id 18239028385)
     and taming-scripts (id 18239772951) with PROJECT_TOKEN (in-memory header only).
  2. Verify outer + inner zip SHA-256/size and extract them under <workdir>.
  3. Fetch the public CI repo at commit c0f9f1e38e36bbff98a52f58dc1d636683dffc9c
     and verify SHA-256 of prepare_project.py, iOSBuild.cs, apply_assetripper_overrides.py
     and the taming workflows.
  4. Run scripts/taming/prepare_project.py <inner export zip> <workdir>/UnityProject
     (extracts taming/ExportedProject, drops 3 duplicate/conflicting files, patches
     Editor enabled 0->1 in 24 plugin .dll.meta, installs Assets/Editor/iOSBuild.cs,
     validates 331 scripts / 24 plugin DLLs / 9 scenes / Unity 6000.0.85f1).
  5. Extract the taming-scripts inner zip for diffing and run inventory.py against the
     prepared project, checking expected_inventory.json (exact counts and file lists).

Outputs stay outside git under <workdir>; only text scripts/manifests/docs are
committed under taming/bootstrap/.  The script never prints or persists the token.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from urllib.parse import urljoin, urlparse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_WORKDIR = os.environ.get("TAMING_WORKDIR") or (r"C:\taming" if os.name == "nt" else os.path.expanduser("~/taming"))


def log(msg):
    print("[bootstrap] " + msg, flush=True)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_file(path, sha256, size=None):
    if not os.path.isfile(path):
        return False
    if size is not None and os.path.getsize(path) != size:
        return False
    return sha256_file(path) == sha256


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open_github(url, token, timeout=180):
    """Open a GitHub API URL, following redirects manually and dropping the
    Authorization header when the redirect target is a different host (blob
    storage), so the token is only ever sent to api.github.com."""
    api_headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "User-Agent": "dgps4-tam01-bootstrap",
    }
    req = urllib.request.Request(url, headers=api_headers)
    opener = urllib.request.build_opener(_NoRedirect())
    for _ in range(8):
        try:
            return opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as exc:
            if exc.code not in (301, 302, 303, 307, 308):
                raise RuntimeError("GitHub request failed: HTTP %s %s for %s" % (exc.code, exc.reason, url))
            location = exc.headers.get("Location")
            if not location:
                raise RuntimeError("GitHub redirect without Location for %s" % url)
            location = urljoin(req.full_url, location)
            same_host = urlparse(location).netloc == urlparse(req.full_url).netloc
            if same_host:
                req = urllib.request.Request(location, headers=api_headers)
            else:
                req = urllib.request.Request(location, headers={
                    "User-Agent": "dgps4-tam01-bootstrap",
                    "Accept": "*/*",
                })
    raise RuntimeError("too many redirects for %s" % url)


def download_to(url, dest, token):
    tmp = dest + ".download"
    log("downloading %s" % os.path.basename(dest))
    size = 0
    try:
        with _open_github(url, token) as resp, open(tmp, "wb") as out:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                out.write(chunk)
                size += len(chunk)
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return size


def safe_extract(zip_path, dest):
    """Extract a zip into dest, rejecting path traversal / absolute paths."""
    os.makedirs(dest, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError("corrupt zip member %s in %s" % (bad, zip_path))
        for info in zf.infolist():
            name = info.filename
            parts = name.replace("\\", "/").split("/")
            if not name or name.startswith("/") or ".." in parts or ":" in parts[0]:
                raise RuntimeError("unsafe zip member path: %r" % name)
            target = os.path.join(dest, *parts)
            if info.is_dir():
                os.makedirs(target, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


def marker_file(workdir, name):
    return os.path.join(workdir, ".bootstrap_markers", name + ".json")


def ensure_outer_artifact(workdir, key, art, token, offline):
    outer_path = os.path.join(workdir, art["outer_zip_name"])
    if verify_file(outer_path, art["outer_sha256"], art["outer_bytes"]):
        log("cached %s verified (bytes=%d sha256=%s)" % (
            art["outer_zip_name"], art["outer_bytes"], art["outer_sha256"]))
    else:
        if offline:
            raise RuntimeError("offline mode: artifact %s is missing or failed pin verification" % outer_path)
        if not token:
            raise RuntimeError(
                "PROJECT_TOKEN is required to download %s (export PROJECT_TOKEN in the environment; it is never printed or stored)"
                % art["outer_zip_name"])
        download_to(art["api_url"], outer_path, token)
        if not verify_file(outer_path, art["outer_sha256"], art["outer_bytes"]):
            bad_sha = sha256_file(outer_path)
            bad_size = os.path.getsize(outer_path)
            os.remove(outer_path)
            raise RuntimeError("downloaded %s failed pin verification: got sha256=%s bytes=%d, expected sha256=%s bytes=%d" % (
                art["outer_zip_name"], bad_sha, bad_size, art["outer_sha256"], art["outer_bytes"]))
        log("downloaded %s verified (bytes=%d sha256=%s)" % (
            art["outer_zip_name"], art["outer_bytes"], art["outer_sha256"]))

    extract_dir = os.path.join(workdir, "export" if key == "taming-unity-export" else "scripts")
    marker_path = marker_file(workdir, key + "-outer")
    inner_path = os.path.join(extract_dir, art["inner_member"])
    reuse = False
    if os.path.isfile(marker_path) and os.path.isfile(inner_path):
        try:
            reuse = read_json(marker_path).get("outer_sha256") == art["outer_sha256"]
        except (ValueError, OSError):
            reuse = False
    if reuse:
        log("cached extraction %s" % extract_dir)
    else:
        if os.path.isdir(extract_dir):
            shutil.rmtree(extract_dir)
        safe_extract(outer_path, extract_dir)
        write_json(marker_path, {"outer_zip": art["outer_zip_name"], "outer_sha256": art["outer_sha256"]})
        log("extracted %s -> %s" % (art["outer_zip_name"], extract_dir))
    if not verify_file(inner_path, art["inner_sha256"], art["inner_bytes"]):
        raise RuntimeError("inner zip %s failed pin verification (expected bytes=%d sha256=%s)" % (
            inner_path, art["inner_bytes"], art["inner_sha256"]))
    log("verified inner %s (bytes=%d sha256=%s)" % (art["inner_member"], art["inner_bytes"], art["inner_sha256"]))
    return inner_path


def extract_scripts_artifact(workdir, inner_scripts_zip, art):
    dest = os.path.join(workdir, "scripts-extracted")
    marker_path = marker_file(workdir, "taming-scripts-inner")
    reuse = False
    if os.path.isfile(marker_path) and os.path.isdir(dest):
        try:
            reuse = read_json(marker_path).get("inner_sha256") == art["inner_sha256"]
        except (ValueError, OSError):
            reuse = False
    if reuse:
        log("cached scripts extraction %s" % dest)
    else:
        if os.path.isdir(dest):
            shutil.rmtree(dest)
        safe_extract(inner_scripts_zip, dest)
        write_json(marker_path, {"inner_zip": art["inner_member"], "inner_sha256": art["inner_sha256"]})
        log("extracted %s -> %s" % (art["inner_member"], dest))
    count = sum(len(files) for _r, _d, files in os.walk(dest))
    log("scripts-artifact extracted file count: %d" % count)
    return dest


def ensure_ci_repo(workdir, ci, offline):
    dest = os.path.join(workdir, "ci-repo")
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"

    def verify_pinned_files():
        for rel, expected in ci["pinned_files_sha256"].items():
            path = os.path.join(dest, rel.replace("/", os.sep))
            if not verify_file(path, expected):
                return False
        return True

    if verify_pinned_files():
        log("cached ci-repo verified (commit %s)" % ci["commit"])
        return os.path.join(dest, "scripts", "taming", "prepare_project.py")
    if offline:
        raise RuntimeError("offline mode: ci-repo at %s is missing or does not match pinned commit/files" % dest)
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    log("fetching public CI repo %s @ %s" % (ci["url"], ci["commit"]))
    try:
        subprocess.run(["git", "init", "-q", dest], check=True, env=env)
        subprocess.run(["git", "-C", dest, "remote", "add", "origin", ci["url"]], check=True, env=env)
        subprocess.run(["git", "-C", dest, "fetch", "--depth", "1", "origin", ci["commit"]], check=True, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        subprocess.run(["git", "-C", dest, "checkout", "--force", "-q", "FETCH_HEAD"], check=True, env=env)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("failed to fetch public CI repo at %s: %s" % (ci["commit"], exc))
    if not verify_pinned_files():
        raise RuntimeError("ci-repo file hashes do not match manifest pins")
    log("ci-repo verified (commit %s, %d pinned files)" % (ci["commit"], len(ci["pinned_files_sha256"])))
    return os.path.join(dest, "scripts", "taming", "prepare_project.py")


def run_prepare(prepare_py, inner_export_zip, workdir, expected_prepare, ci):
    project = os.path.join(workdir, "UnityProject")
    log("running prepare_project.py -> %s" % project)
    proc = subprocess.run(
        [sys.executable, prepare_py, inner_export_zip, project],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = proc.stdout + proc.stderr
    log_path = os.path.join(workdir, "prepare.log")
    with open(log_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    for line in out.strip().splitlines():
        log("  prepare_project: " + line)
    if proc.returncode != 0:
        raise RuntimeError("prepare_project.py failed with exit code %d (log: %s)" % (proc.returncode, log_path))

    m1 = re.search(r"Prepared UnityProject: (\d+) scripts, (\d+) plugin DLLs, (\d+) scenes, Unity (\S+)", out)
    m2 = re.search(r"prepare_project OK: extracted=(\d+) dropped=(\d+) plugin_metas_patched=(\d+) library_preserved=(\w+)", out)
    if not m1 or not m2:
        raise RuntimeError("could not parse prepare_project.py output (log: %s)" % log_path)
    got = {
        "scripts": int(m1.group(1)),
        "plugin_dlls": int(m1.group(2)),
        "scenes": int(m1.group(3)),
        "unity_version": m1.group(4),
        "extracted": int(m2.group(1)),
        "dropped": int(m2.group(2)),
        "plugin_metas_patched": int(m2.group(3)),
        "library_preserved": m2.group(4).lower() == "true",
    }
    for key in ("scripts", "plugin_dlls", "scenes", "unity_version", "extracted", "dropped", "plugin_metas_patched"):
        if got[key] != expected_prepare[key]:
            raise RuntimeError("prepare_project mismatch for %s: got %r, expected %r" % (key, got[key], expected_prepare[key]))
    log("prepare_project output verified: %s" % json.dumps(got, sort_keys=True))

    # Verify installed editor script and plugin meta patch post-conditions.
    iosbuild = os.path.join(project, "Assets", "Editor", "iOSBuild.cs")
    expected_iosbuild = ci["pinned_files_sha256"]["scripts/taming/iOSBuild.cs"]
    if not verify_file(iosbuild, expected_iosbuild):
        raise RuntimeError("installed Assets/Editor/iOSBuild.cs does not match pinned iOSBuild.cs")
    disabled = []
    plugins_dir = os.path.join(project, "Assets", "Plugins")
    patched = 0
    for root, _dirs, files in os.walk(plugins_dir):
        for name in sorted(files):
            if not name.endswith(".dll.meta"):
                continue
            path = os.path.join(root, name)
            with open(path, encoding="utf-8", errors="replace") as f:
                txt = f.read()
            if re.search(r"\n    Editor:\n      enabled: 0\n", txt):
                disabled.append(os.path.relpath(path, project))
            elif re.search(r"\n    Editor:\n      enabled: 1\n", txt):
                patched += 1
    if disabled:
        raise RuntimeError("plugin metas still Editor-disabled: %s" % disabled)
    if patched != expected_prepare["plugin_metas_patched"] or patched != expected_prepare["plugin_dlls"]:
        raise RuntimeError("unexpected Editor-enabled plugin meta count: %d (expected %d)" % (
            patched, expected_prepare["plugin_metas_patched"]))
    log("post-conditions verified: iOSBuild.cs hash matches, %d plugin metas Editor-enabled, 0 Editor-disabled" % patched)
    return project


def run_inventory(project, workdir, export_log, expected_path, roslyn_json=None):
    inventory_py = os.path.join(SCRIPT_DIR, "inventory.py")
    out_path = os.path.join(workdir, "inventory.json")
    cmd = [sys.executable, inventory_py, project, "--out", out_path, "--check", expected_path]
    if export_log and os.path.isfile(export_log):
        cmd += ["--export-log", export_log]
    if roslyn_json:
        cmd += ["--roslyn-json", roslyn_json]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = proc.stdout + proc.stderr
    log_path = os.path.join(workdir, "inventory.log")
    with open(log_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    for line in out.strip().splitlines():
        print(line, flush=True)
    if proc.returncode != 0:
        raise RuntimeError("inventory check failed with exit code %d (log: %s)" % (proc.returncode, log_path))
    log("inventory written to %s and verified against %s" % (out_path, os.path.basename(expected_path)))
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", default=DEFAULT_WORKDIR, help="workspace for artifacts/UnityProject (default: %(default)s)")
    ap.add_argument("--offline", action="store_true", help="use only cached artifacts/ci-repo under --workdir; no network calls")
    ap.add_argument("--inventory-only", action="store_true", help="only run inventory.py --check against an existing <workdir>/UnityProject")
    ap.add_argument("--roslyn-json", default=None, help="optional Roslyn syntax JSON to embed in inventory.json")
    args = ap.parse_args(argv)

    manifest = read_json(os.path.join(SCRIPT_DIR, "manifest.json"))
    expected_path = os.path.join(SCRIPT_DIR, "expected_inventory.json")
    workdir = os.path.abspath(args.workdir)
    os.makedirs(workdir, exist_ok=True)
    log("workdir=%s manifest=%s" % (workdir, os.path.join(SCRIPT_DIR, "manifest.json")))

    if args.inventory_only:
        project = os.path.join(workdir, "UnityProject")
        if not os.path.isdir(project):
            raise RuntimeError("--inventory-only: %s is missing (run bootstrap first)" % project)
        export_log = os.path.join(workdir, "export", "export.log")
        run_inventory(project, workdir, export_log, expected_path, args.roslyn_json)
        log("DONE (inventory-only)")
        return 0

    token_env = manifest["github"]["token_env"]
    token = os.environ.get(token_env, "")
    arts = manifest["artifacts"]
    inner_export = ensure_outer_artifact(workdir, "taming-unity-export", arts["taming-unity-export"], token, args.offline)
    inner_scripts = ensure_outer_artifact(workdir, "taming-scripts", arts["taming-scripts"], token, args.offline)
    scripts_extracted = extract_scripts_artifact(workdir, inner_scripts, arts["taming-scripts"])
    expected_files = manifest["expected_prepare"]["scripts_artifact_extracted_files"]
    counted = sum(len(files) for _r, _d, files in os.walk(scripts_extracted))
    if counted != expected_files:
        raise RuntimeError("scripts-extracted file count %d != expected %d" % (counted, expected_files))
    prepare_py = ensure_ci_repo(workdir, manifest["ci_repo"], args.offline)
    expected_prepare = manifest["expected_prepare"]
    if sha256_file(prepare_py) != manifest["ci_repo"]["pinned_files_sha256"]["scripts/taming/prepare_project.py"]:
        raise RuntimeError("prepare_project.py hash changed after verification")
    project = run_prepare(prepare_py, inner_export, workdir, expected_prepare, manifest["ci_repo"])
    export_log = os.path.join(workdir, "export", "export.log")
    run_inventory(project, workdir, export_log, expected_path, args.roslyn_json)
    log("DONE")
    log("  UnityProject: %s" % project)
    log("  inventory:    %s (verified against %s)" % (os.path.join(workdir, "inventory.json"), os.path.basename(expected_path)))
    log("  next: read taming/tam01/BLOCKERS.md and reports/taming/tam01.md")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # clean error line without dumping locals/token
        print("ERROR: %s" % exc, file=sys.stderr)
        sys.exit(1)
