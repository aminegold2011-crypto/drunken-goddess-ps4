#!/usr/bin/env python3
"""Collect evidence for a dispatched taming-ios.yml run (read-only GitHub API).

Usage:
  set PROJECT_TOKEN=...   (or GITHUB_TOKEN; never printed)
  python collect_ci_evidence.py --run-id <id> [--workflow taming-ios.yml]
      [--repo owner/name] [--download-dir DIR] [--no-artifacts] [--json-out PATH]

Queries the Actions run, its jobs, and its artifacts. Unless --no-artifacts is
given, downloads the `taming-unity-diagnostics-logs-*` artifact, extracts it to
--download-dir, scans logs for Unity compile errors / iOSBuild markers, and
summarizes overlay-manifest.json and project-preflight.json when present.
Prints a compact summary and optionally writes the full summary JSON.
Exit code: 0 if the run reached a completed conclusion (success/failure/etc.)
and evidence was collected; 2 on API/auth errors. This tool never claims a
Unity/HW pass by itself.
"""
import argparse
import io
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

DEFAULT_REPO = "aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS"
ERROR_CS_RE = re.compile(r"error CS\d+")
COMPILE_SUMMARY_RE = re.compile(r"Scripts have compiler errors|Compilation failed")
IOSBUILD_VERIFIED = "[iOSBuild] Verified configured iOS PlayerSettings."
IOSBUILD_EXPORTED = "[iOSBuild] Exported Xcode project:"


def api_request(path, token, timeout=60, raw=False):
    url = "https://api.github.com" + path
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "User-Agent": "dgps4-agent-9-tam07-evidence",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
            return resp.status, (data if raw else json.loads(data.decode("utf-8", "replace")))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:400]
        return exc.code, {"error": body}


def scan_log_text(text):
    lines = text.splitlines()
    error_lines = [line for line in lines if ERROR_CS_RE.search(line)]
    compile_error_lines = [line for line in lines if COMPILE_SUMMARY_RE.search(line)]
    return {
        "lines": len(lines),
        "error_cs_count": len(error_lines),
        "error_cs_samples": error_lines[:60],
        "compile_error_summary_lines": compile_error_lines[:20],
        "iosbuild_verified_player_settings": IOSBUILD_VERIFIED in text,
        "iosbuild_exported_xcode": IOSBUILD_EXPORTED in text,
        "compile_blocked_markers": [
            marker for marker in (
                "error CS", "Scripts have compiler errors", "Compilation failed",
                "unrecovered IL markers", "RESULT: FAILED", "VERIFY FAIL",
            ) if marker in text
        ],
    }


def summarize_overlay_manifest(data):
    keys = ("files", "total_bytes", "deletions_requested", "deleted", "already_missing", "dry_run")
    return {k: data.get(k) for k in keys}


def summarize_preflight(data):
    counts = data.get("counts", {})
    markers = counts.get("hard_markers", {})
    return {
        "hard_marker_files": counts.get("hard_marker_files", len(markers) if isinstance(markers, dict) else None),
        "hard_marker_paths": sorted(markers.keys()) if isinstance(markers, dict) else [],
        "hard_marker_occurrences": counts.get("hard_marker_occurrences"),
        "dummy_class_cs": counts.get("dummy_class_cs"),
        "zero_byte_cs": counts.get("zero_byte_cs"),
        "dummy_shaders": counts.get("dummy_shaders"),
        "missing_cs_meta": len(counts.get("missing_cs_meta", [])),
        "errors": data.get("errors", []),
        "warnings": data.get("warnings", []),
    }


def summarize_verify(data):
    checks = data.get("checks", [])
    return {
        "ok": data.get("ok"),
        "passed_checks": sum(1 for c in checks if c.get("ok")),
        "total_checks": len(checks),
        "failed_checks": [c.get("name") for c in checks if not c.get("ok")],
        "guid_mode": data.get("guid_mode"),
    }


def analyze_extracted_files(files):
    """Analyze a dict {name: bytes} drawn from the diagnostics artifact."""
    result = {"files": sorted(files), "logs": {}, "unity_log_found": False}
    combined = []
    for name, raw in sorted(files.items()):
        base = os.path.basename(name)
        if base.endswith(".log") or base in ("unity-sample.txt",):
            text = raw.decode("utf-8", "replace")
            result["logs"][base] = scan_log_text(text)
            if base.startswith("unity-"):
                result["unity_log_found"] = True
                combined.append(text)
        elif base == "project-preflight.json":
            try:
                result["preflight"] = summarize_preflight(json.loads(raw.decode("utf-8", "replace")))
            except Exception as exc:  # noqa: BLE001
                result["preflight_error"] = str(exc)
        elif base == "overlay-manifest.json":
            try:
                result["overlay_manifest"] = summarize_overlay_manifest(json.loads(raw.decode("utf-8", "replace")))
            except Exception as exc:  # noqa: BLE001
                result["overlay_manifest_error"] = str(exc)
        elif base == "verify-overlay.json" or base == "verify.json":
            try:
                result["verify_overlay"] = summarize_verify(json.loads(raw.decode("utf-8", "replace")))
            except Exception as exc:  # noqa: BLE001
                result["verify_error"] = str(exc)
    if combined:
        result["unity_log_scan"] = scan_log_text("\n".join(combined))
    return result


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def download_artifact_zip(repo, artifact_id, token, timeout=300):
    """Download an artifact zip, following GitHub's signed-URL redirect without
    forwarding the Authorization header to the storage host."""
    api_url = "https://api.github.com/repos/%s/actions/artifacts/%d/zip" % (repo, artifact_id)
    req = urllib.request.Request(api_url, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "User-Agent": "dgps4-agent-9-tam07-evidence",
    })
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=120) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        if exc.code not in (301, 302, 303, 307, 308):
            return exc.code, exc.read()[:400]
        location = exc.headers.get("Location")
        if not location:
            return exc.code, b"redirect without Location header"
    signed_req = urllib.request.Request(location, headers={"User-Agent": "dgps4-agent-9-tam07-evidence"})
    try:
        with urllib.request.urlopen(signed_req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()[:400]


def download_and_analyze_artifact(artifact, token, download_dir):
    aid = artifact["id"]
    name = artifact["name"]
    repo = artifact["_repo"]
    status, payload = download_artifact_zip(repo, aid, token)
    if status != 200:
        return {"artifact": name, "id": aid, "error": "download failed status=%s %s" % (status, str(payload)[:300])}
    files = {}
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            base = os.path.basename(info.filename)
            try:
                data = zf.read(info)
            except Exception:  # noqa: BLE001
                continue
            # keep only small evidence files/logs, avoid huge binary payloads
            if base.endswith((".log", ".json", ".txt")) or "unity" in base.lower():
                files[base] = data[:4 * 1024 * 1024]
            target_dir = os.path.join(download_dir, name)
            os.makedirs(os.path.dirname(os.path.join(target_dir, info.filename)), exist_ok=True)
            with open(os.path.join(target_dir, info.filename), "wb") as handle:
                handle.write(data)
    analysis = analyze_extracted_files(files)
    return {"artifact": name, "id": aid, "bytes_downloaded": len(payload), "extracted_to": os.path.join(download_dir, name), "analysis": analysis}


def collect(repo, workflow, run_id, token, download_dir=None, download_artifacts=True):
    summary = {
        "schema": "tam07-ci-evidence/1",
        "repo": repo,
        "run_id": int(run_id),
        "workflow_filter": workflow,
        "api_errors": [],
    }
    status, run = api_request("/repos/%s/actions/runs/%s" % (repo, run_id), token)
    if status != 200:
        summary["api_errors"].append("run query status=%s" % status)
        return summary, status
    summary["run"] = {
        "name": run.get("name"),
        "display_title": run.get("display_title"),
        "workflow_id": run.get("workflow_id"),
        "event": run.get("event"),
        "status": run.get("status"),
        "conclusion": run.get("conclusion"),
        "head_branch": run.get("head_branch"),
        "head_sha": run.get("head_sha"),
        "run_attempt": run.get("run_attempt"),
        "created_at": run.get("created_at"),
        "updated_at": run.get("updated_at"),
        "html_url": run.get("html_url"),
        "run_started_at": run.get("run_started_at"),
    }
    if workflow and run.get("name") and workflow not in str(run.get("name")):
        summary["workflow_warning"] = "run name %r does not contain %r" % (run.get("name"), workflow)
    stj, jobs = api_request("/repos/%s/actions/runs/%s/jobs?per_page=100" % (repo, run_id), token)
    if stj == 200:
        job_list = []
        for job in jobs.get("jobs", []):
            job_list.append({
                "id": job.get("id"),
                "name": job.get("name"),
                "status": job.get("status"),
                "conclusion": job.get("conclusion"),
                "runner_name": job.get("runner_name"),
                "started_at": job.get("started_at"),
                "completed_at": job.get("completed_at"),
                "steps": [
                    {"number": s.get("number"), "name": s.get("name"), "status": s.get("status"), "conclusion": s.get("conclusion")}
                    for s in job.get("steps", [])
                ],
            })
        summary["jobs"] = job_list
    else:
        summary["api_errors"].append("jobs query status=%s" % stj)
    sta, arts = api_request("/repos/%s/actions/runs/%s/artifacts?per_page=100" % (repo, run_id), token)
    if sta == 200:
        artifacts = []
        for art in arts.get("artifacts", []):
            artifacts.append({
                "id": art.get("id"),
                "name": art.get("name"),
                "size_in_bytes": art.get("size_in_bytes"),
                "expired": art.get("expired"),
                "created_at": art.get("created_at"),
                "archive_download_url": art.get("archive_download_url"),
            })
        summary["artifacts"] = artifacts
        if download_artifacts and download_dir:
            summary["diagnostics"] = []
            for art in arts.get("artifacts", []):
                if not str(art.get("name", "")).startswith("taming-unity-diagnostics-logs-"):
                    continue
                if art.get("expired"):
                    summary["diagnostics"].append({"artifact": art.get("name"), "id": art.get("id"), "error": "artifact expired"})
                    continue
                item = art.copy()
                item["_repo"] = repo
                result = download_and_analyze_artifact(item, token, download_dir)
                result["repo"] = repo
                summary["diagnostics"].append(result)
    else:
        summary["api_errors"].append("artifacts query status=%s" % sta)

    # Headline verdict is strictly derived from observed API data.
    conclusion = summary.get("run", {}).get("conclusion")
    if summary.get("run", {}).get("status") != "completed":
        summary["verdict"] = "NOT_COMPLETED"
    elif conclusion == "success":
        summary["verdict"] = "GITHUB_RUN_SUCCESS"
    else:
        summary["verdict"] = "GITHUB_RUN_%s" % str(conclusion).upper()
    return summary, 200


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--repo", default=DEFAULT_REPO)
    parser.add_argument("--workflow", default="taming-ios.yml")
    parser.add_argument("--download-dir", default=None)
    parser.add_argument("--no-artifacts", action="store_true")
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args(argv)
    token = (os.environ.get("PROJECT_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()
    if not token:
        print("ERROR: PROJECT_TOKEN or GITHUB_TOKEN is not set", file=sys.stderr)
        return 2
    download_dir = args.download_dir
    if not args.no_artifacts and not download_dir:
        download_dir = tempfile.mkdtemp(prefix="tam07-ci-evidence-")
    summary, status = collect(
        args.repo, args.workflow, args.run_id, token,
        download_dir=download_dir,
        download_artifacts=not args.no_artifacts,
    )
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(summary, handle, indent=2, sort_keys=True)
            handle.write("\n")
    run = summary.get("run", {})
    print("run=%s workflow=%r branch=%s sha=%s status=%s conclusion=%s url=%s" % (
        summary.get("run_id"), run.get("name"), run.get("head_branch"), run.get("head_sha"),
        run.get("status"), run.get("conclusion"), run.get("html_url")))
    print("jobs=%s artifacts=%s verdict=%s" % (
        len(summary.get("jobs", [])), len(summary.get("artifacts", [])), summary.get("verdict")))
    for diag in summary.get("diagnostics", []):
        analysis = diag.get("analysis", {})
        print("diagnostics artifact=%s files=%d unity_log_found=%s error_cs_lines=%s" % (
            diag.get("artifact"), len(analysis.get("files", [])), analysis.get("unity_log_found"),
            (analysis.get("unity_log_scan", {}) or {}).get("error_cs_count")))
    if summary.get("api_errors"):
        print("api_errors=%s" % summary["api_errors"], file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
