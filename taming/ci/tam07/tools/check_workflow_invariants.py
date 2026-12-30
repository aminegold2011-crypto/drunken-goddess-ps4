#!/usr/bin/env python3
"""Audit the Taming iOS workflow against the tam07 CI integration invariants.

Usage:
  python check_workflow_invariants.py --workflow PATH
      [--overlay-script PATH] [--deletions PATH] [--json-out PATH]

Requires PyYAML (`pip install pyyaml`). Exits 0 only when every requested
invariant passes; prints `[PASS]`/`[FAIL]` lines per check and a JSON summary.
"""
import argparse
import hashlib
import json
import os
import sys

import yaml

EXPECTED_EXPORT_RUN = "52770793666"
EXPECTED_OVERLAY_REVISION = "2"
EXPECTED_DELETIONS = {
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shader",
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shader.meta",
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shader",
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shader.meta",
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shader",
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shader.meta",
}
CACHE_KEY_PREFIX = "Library-Taming-iOS-${{ runner.arch }}-${{ env.EXPORT_RUN_ID }}-ov${{ env.OVERLAY_REVISION }}"


def sha256_file(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def trigger_block(doc):
    if "on" in doc:
        return doc["on"]
    if True in doc:  # PyYAML YAML 1.1 parses bare `on:` as boolean True
        return doc[True]
    return None


def find_step(steps, name):
    for index, step in enumerate(steps):
        if step.get("name") == name:
            return index, step
    return None, None


def run_checks(workflow_path, overlay_script=None, deletions_path=None):
    checks = []

    def add(check_id, ok, detail):
        checks.append({"id": check_id, "ok": bool(ok), "detail": detail})

    try:
        with open(workflow_path, "r", encoding="utf-8") as handle:
            text = handle.read()
        doc = yaml.safe_load(text)
    except Exception as exc:  # noqa: BLE001 - report parse errors as failed check
        add("yaml_parse", False, "cannot parse workflow: %s" % exc)
        return checks, None

    if not isinstance(doc, dict):
        add("yaml_parse", False, "workflow root is not a mapping")
        return checks, None
    add("yaml_parse", True, "parsed %s (%d bytes)" % (os.path.basename(workflow_path), len(text.encode("utf-8"))))

    trig = trigger_block(doc) or {}
    dispatch = trig.get("workflow_dispatch") if isinstance(trig, dict) else None
    inputs = (dispatch or {}).get("inputs", {}) if isinstance(dispatch, dict) else {}
    triggers = sorted(str(k) for k in trig.keys()) if isinstance(trig, dict) else []
    mode_options = (inputs.get("mode") or {}).get("options") if isinstance(inputs, dict) else None
    ok = (
        isinstance(dispatch, dict)
        and isinstance(inputs, dict)
        and mode_options == ["compile", "build"]
        and triggers == ["workflow_dispatch"]
    )
    add("workflow_dispatch_inputs", ok, "triggers=%s mode.options=%s" % (triggers, mode_options))

    job = (doc.get("jobs") or {}).get("build") or {}
    env = job.get("env") or {}
    steps = job.get("steps") or []
    export_default = (inputs.get("export_run_id") or {}).get("default") if isinstance(inputs, dict) else None
    export_env = str(env.get("EXPORT_RUN_ID", ""))
    ok = str(export_default) == EXPECTED_EXPORT_RUN and ("'%s'" % EXPECTED_EXPORT_RUN) in export_env
    add(
        "export_run_id_default",
        ok,
        "input default=%r env.EXPORT_RUN_ID=%r (expected %s for successful decompile run)" % (export_default, export_env, EXPECTED_EXPORT_RUN),
    )

    overlay_default = (inputs.get("overlay_revision") or {}).get("default") if isinstance(inputs, dict) else None
    overlay_env = str(env.get("OVERLAY_REVISION", ""))
    ok = (
        str(overlay_default) == EXPECTED_OVERLAY_REVISION
        and ("'%s'" % EXPECTED_OVERLAY_REVISION) in overlay_env
    )
    add(
        "overlay_revision_default",
        ok,
        "input default=%r env.OVERLAY_REVISION=%r (expected %s)" % (overlay_default, overlay_env, EXPECTED_OVERLAY_REVISION),
    )

    cache_idx, cache_step = find_step(steps, "Restore Unity project Library cache")
    if cache_step is None:
        add("library_cache_key_scoped", False, "Library cache restore step not found")
    else:
        w = cache_step.get("with") or {}
        key = str(w.get("key", "")).strip()
        restore_lines = [line.strip() for line in str(w.get("restore-keys", "")).splitlines() if line.strip()]
        key_ok = key.startswith(CACHE_KEY_PREFIX + "-") and "env.EXPORT_RUN_ID" in key and "env.OVERLAY_REVISION" in key
        fallbacks_ok = bool(restore_lines) and all(line.startswith(CACHE_KEY_PREFIX + "-") for line in restore_lines)
        bad_lines = [line for line in restore_lines if not line.startswith(CACHE_KEY_PREFIX + "-")]
        ok = key_ok and fallbacks_ok
        add(
            "library_cache_key_scoped",
            ok,
            "key=%r restore-keys=%d bad_fallbacks=%s" % (key, len(restore_lines), bad_lines),
        )

    overlay_idx, overlay_step = find_step(steps, "Apply Taming repair overlay")
    preflight_idx, preflight_step = find_step(steps, "Validate Taming project preflight")
    unity_idx, unity_step = find_step(steps, "Unity import project and compile scripts")
    if overlay_step is None or preflight_step is None or unity_step is None:
        add(
            "overlay_before_preflight_before_unity",
            False,
            "steps present: overlay=%s preflight=%s unity=%s" % (
                overlay_idx is not None, preflight_idx is not None, unity_idx is not None
            ),
        )
    else:
        overlay_run = str(overlay_step.get("run", ""))
        preflight_run = str(preflight_step.get("run", ""))
        ok = (
            overlay_idx < preflight_idx < unity_idx
            and "apply_taming_overlay.py" in overlay_run
            and "validate_taming_project.py" not in overlay_run
            and "validate_taming_project.py" in preflight_run
            and "--json-out project-preflight.json" in preflight_run
            and overlay_step.get("continue-on-error") is not True
            and preflight_step.get("continue-on-error") is not True
        )
        add(
            "overlay_before_preflight_before_unity",
            ok,
            "indices overlay=%s preflight=%s unity=%s; validate split out of overlay step" % (overlay_idx, preflight_idx, unity_idx),
        )

    if not overlay_script or not os.path.isfile(overlay_script):
        add("deletions_support", False, "overlay script missing or not supplied: %r" % overlay_script)
    else:
        with open(overlay_script, "r", encoding="utf-8") as handle:
            script = handle.read()
        required = [
            'DELETIONS_FILENAME = "deletions.json"',
            "def load_deletions(",
            "def plan_deletions(",
            '"deletions_requested"',
            '"already_missing"',
            "os.remove(",
        ]
        missing = [token for token in required if token not in script]
        add(
            "deletions_support",
            not missing,
            "overlay script %s missing tokens=%s" % (os.path.basename(overlay_script), missing),
        )

    if deletions_path is not None:
        try:
            with open(deletions_path, "r", encoding="utf-8") as handle:
                payload = json.load(handle)
            raw = payload.get("delete") if isinstance(payload, dict) else payload
            paths = set(raw) if isinstance(raw, list) else set()
            duplicates = len(raw) - len(paths) if isinstance(raw, list) else -1
            ok = paths == EXPECTED_DELETIONS and duplicates == 0
            missing = sorted(EXPECTED_DELETIONS - paths)
            extra = sorted(paths - EXPECTED_DELETIONS)
            detail = "paths=%d missing=%s extra=%s duplicates=%s" % (len(paths), missing, extra, duplicates)
        except Exception as exc:  # noqa: BLE001
            ok = False
            detail = "cannot parse deletions manifest: %s" % exc
        add("deletions_manifest_sample", ok, detail)

    diag_idx, diag_step = find_step(steps, "Upload Unity diagnostics logs")
    if diag_step is None:
        add("diagnostics_upload_complete", False, "diagnostics upload step not found")
    else:
        w = diag_step.get("with") or {}
        upload_path = str(w.get("path", ""))
        required_paths = [
            "unity-*.log",
            "prepare.log",
            "overlay.log",
            "overlay-manifest.json",
            "preflight.log",
            "project-preflight.json",
            "verify-ipa.log",
        ]
        missing = [item for item in required_paths if item not in upload_path]
        ok = diag_step.get("if") == "always()" and not missing and w.get("if-no-files-found") == "ignore"
        add(
            "diagnostics_upload_complete",
            ok,
            "if=%r if-no-files-found=%r missing_paths=%s" % (
                diag_step.get("if"), w.get("if-no-files-found"), missing
            ),
        )

    save_idx, save_step = find_step(steps, "Save Unity project Library cache")
    if save_step is None:
        add("library_cache_saved_on_success", False, "Library cache save step not found")
    else:
        cond = str(save_step.get("if", ""))
        w = save_step.get("with") or {}
        ok = (
            "steps.unity-import.outcome == 'success'" in cond
            and "steps.library-cache.outputs.cache-hit != 'true'" in cond
            and w.get("key") == "${{ steps.library-cache.outputs.cache-primary-key }}"
        )
        add("library_cache_saved_on_success", ok, "if=%r key=%r" % (cond, w.get("key")))

    if unity_step is None:
        add("unity_compile_log_gates", False, "Unity import step not found")
    else:
        unity_run = str(unity_step.get("run", ""))
        gates = [
            "error CS[0-9]+|Scripts have compiler errors",
            "[iOSBuild] Verified configured iOS PlayerSettings.",
            "Summarize Unity compile errors" in [s.get("name") for s in steps],
        ]
        add(
            "unity_compile_log_gates",
            all(gates),
            "compile-error grep=%s iOSBuild marker grep=%s summarize-step=%s" % tuple(gates),
        )

    meta = {
        "workflow_sha256": sha256_file(workflow_path),
        "overlay_script_sha256": sha256_file(overlay_script) if overlay_script and os.path.isfile(overlay_script) else None,
        "deletions_sha256": sha256_file(deletions_path) if deletions_path and os.path.isfile(deletions_path) else None,
    }
    return checks, meta


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--workflow", required=True)
    parser.add_argument("--overlay-script", default=None)
    parser.add_argument("--deletions", default=None)
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args(argv)
    checks, meta = run_checks(args.workflow, args.overlay_script, args.deletions)
    failed = [c for c in checks if not c["ok"]]
    for check in checks:
        print("[%s] %s: %s" % ("PASS" if check["ok"] else "FAIL", check["id"], check["detail"]))
    result = {
        "workflow": os.path.abspath(args.workflow),
        "checks": checks,
        "passed": len(checks) - len(failed),
        "failed": len(failed),
        "total": len(checks),
        "ok": not failed,
        "meta": meta,
    }
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(result, handle, indent=2, sort_keys=True)
            handle.write("\n")
    print("RESULT: %s (%d/%d checks passed)" % ("PASS" if not failed else "FAIL", len(checks) - len(failed), len(checks)))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
