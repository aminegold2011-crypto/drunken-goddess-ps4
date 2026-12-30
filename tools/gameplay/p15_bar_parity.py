#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""p15 recovered bar-rule / bar state-machine vector parity harness (p14).

Encodes the two committed p15 reference vector sets as ``dg-parity-trace-v1``
traces so the p14 golden corpus loader, replay runner and diff tool exercise
them end to end:

* p04: ``analysis/gameplay/bar_rule_vectors.json`` (472 cases, 66 model
  functions);
* p05: ``analysis/gameplay/bar_state_machine_recovered.json`` (46 trace
  vectors over 42 recovered transitions).

Provenance / honesty
--------------------
The reference values come from the recovered evidence dossiers (p04/p05),
not from a raw runtime capture of the shipping game.  ``dg-parity-golden-index``
only accepts ``source: "original" | "synthetic"``; because no raw capture
exists for these rule vectors they are emitted as ``source: "synthetic"`` with
explicit provenance ``synthetic-p04-recovered-vectors`` /
``synthetic-p05-recovered-vectors``.  They are therefore *not* eligible for
``--require-original`` and must never be cited as original captures.

The replay producer runs the committed Python recovered models
(``tools/gameplay/bar_rule_model.py`` and
``tools/gameplay/bar_state_machine/bar_state_machine_model.py``), not the C++
production runtime.  It is a vector-drift + p14 pipeline regression gate;
C++ production parity is enforced separately by ``dg_bar_rules_tests``
(``bar_rules_p04_vector_parity``) and the session-controller tests owned by
task p15.

Commands
--------
::

    python tools/gameplay/p15_bar_parity.py generate
    python tools/gameplay/p15_bar_parity.py generate --check
    python tools/gameplay/p15_bar_parity.py check
    python tools/gameplay/p15_bar_parity.py emit --kind p04 \
        --replay tools/parity/goldens/p15/replays/p04_bar_rules.replay.json \
        --out /tmp/p04.jsonl

The committed corpus lives in ``tools/parity/goldens/p15/`` with its own
manifest (``tools/parity/goldens/p15/manifest.json``) so the p14 seed corpus
index (6 synthetic fixtures) is untouched.  Gate it with::

    python tools/parity/run_parity.py gate \
        --manifest tools/parity/goldens/p15/manifest.json \
        --allow-coverage-gaps
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
GAMEPLAY_TOOLS = REPO_ROOT / "tools" / "gameplay"
if str(GAMEPLAY_TOOLS) not in sys.path:
    sys.path.insert(0, str(GAMEPLAY_TOOLS))

from tools.parity import diff as parity_diff  # noqa: E402
from tools.parity import goldens as parity_goldens  # noqa: E402
from tools.parity import runner as parity_runner  # noqa: E402
from tools.parity import schema as parity_schema  # noqa: E402
from tools.parity import run_parity as parity_cli  # noqa: E402

P04_VECTORS_REL = "analysis/gameplay/bar_rule_vectors.json"
P05_RECOVERED_REL = "analysis/gameplay/bar_state_machine_recovered.json"
P04_SCHEMA = "dgps4.rev.bar_rules_vectors.merged/1"
P05_SCHEMA = "dgps4.gameplay.bar_state_machine_recovered/1"

CORPUS_REL = "tools/parity/goldens/p15"
P04_SCENARIO = "p04_bar_rules"
P05_SCENARIO = "p05_bar_state_machine"
P04_PROVENANCE = "synthetic-p04-recovered-vectors"
P05_PROVENANCE = "synthetic-p05-recovered-vectors"
MODEL_PROVENANCE = "synthetic-p15-model-replay"
P04_GOLDEN_REL = "p04_bar_rules.jsonl"
P05_GOLDEN_REL = "p05_state_machine.jsonl"
P04_REPLAY_REL = "replays/p04_bar_rules.replay.json"
P05_REPLAY_REL = "replays/p05_state_machine.replay.json"
MANIFEST_REL = "manifest.json"

P04_SCREENS = ["bar_round"]
P05_SCREENS = ["boot", "title", "bar_round", "other"]
P05_FINAL_SCREEN = "other"
TICK_RATE = 60

EXPECTED_P04_CASES = 472
EXPECTED_P04_FUNCTIONS = 66
EXPECTED_P05_VECTORS = 46
EXPECTED_P05_TRANSITIONS = 42

PRODUCER_SCRIPT_REL = "tools/gameplay/p15_bar_parity.py"
PRODUCER_INTERPRETERS = ("python", "python3", "python.exe", "python3.exe")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def replay_spec_text(spec: Dict[str, Any]) -> bytes:
    return (
        json.dumps(spec, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False)
        + "\n"
    ).encode("utf-8")


def _flatten(prefix: str, value: Any, out: Dict[str, Any]) -> None:
    """Flatten JSON output into p14 scalar-map event data (max 32 keys)."""
    if isinstance(value, dict):
        for key in sorted(value):
            child = f"{prefix}.{key}" if prefix else str(key)
            _flatten(child, value[key], out)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            child = f"{prefix}.{index}" if prefix else str(index)
            _flatten(child, item, out)
    else:
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"non-finite float output for {prefix!r}")
        if prefix:
            out[prefix] = value


def _load_p04(repo_root: Path) -> Tuple[Dict[str, Any], str]:
    path = repo_root / P04_VECTORS_REL
    raw = path.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    if data.get("schema") != P04_SCHEMA:
        raise ValueError(f"unexpected p04 vector schema: {data.get('schema')!r}")
    cases = data.get("cases", [])
    if len(cases) != EXPECTED_P04_CASES:
        raise ValueError(
            f"expected {EXPECTED_P04_CASES} p04 vector cases, found {len(cases)}"
        )
    functions = {case["fn"] for case in cases}
    if len(functions) != EXPECTED_P04_FUNCTIONS:
        raise ValueError(
            f"expected {EXPECTED_P04_FUNCTIONS} p04 model functions, found {len(functions)}"
        )
    return data, sha256_bytes(raw)


def _load_p05(repo_root: Path) -> Tuple[Dict[str, Any], str]:
    path = repo_root / P05_RECOVERED_REL
    raw = path.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    if data.get("schema") != P05_SCHEMA:
        raise ValueError(f"unexpected p05 recovered schema: {data.get('schema')!r}")
    vectors = data.get("trace_vectors", [])
    if len(vectors) != EXPECTED_P05_VECTORS:
        raise ValueError(
            f"expected {EXPECTED_P05_VECTORS} p05 trace vectors, found {len(vectors)}"
        )
    transitions = data.get("transitions", [])
    if len(transitions) != EXPECTED_P05_TRANSITIONS:
        raise ValueError(
            f"expected {EXPECTED_P05_TRANSITIONS} p05 transitions, found {len(transitions)}"
        )
    return data, sha256_bytes(raw)


def _p04_header(provenance: str, reference_sha: str, *, model_replay: bool) -> Dict[str, Any]:
    if model_replay:
        description = (
            "p15 helper model replay of the 472 recovered p04 bar-rule reference "
            "vectors (66 model functions) through the committed Python recovered "
            "model (tools/gameplay/bar_rule_model.py). This is NOT the C++ "
            "production runtime and NOT an original-game capture."
        )
        evidence = (
            f"source={P04_VECTORS_REL} sha256={reference_sha}; computed by "
            f"{PRODUCER_SCRIPT_REL} emit; C++ parity is enforced by dg_bar_rules_tests "
            "(bar_rules_p04_vector_parity)."
        )
    else:
        description = (
            "Recovered p04 bar-rule reference vectors (472 cases, 66 functions) "
            "encoded as dg-parity-trace-v1 events. Values are recovered from the "
            "shipping-executable evidence dossier, NOT a raw runtime capture; "
            "source=synthetic is the p14 schema category (no 'recovered' source), "
            "provenance distinguishes them from invented fixtures."
        )
        evidence = (
            f"source={P04_VECTORS_REL} sha256={reference_sha}; schema={P04_SCHEMA}; "
            "vector generation/verification: tools/gameplay/verify_bar_rules_recovered.py"
        )
    return {
        "type": "header",
        "schema": parity_schema.TRACE_SCHEMA,
        "scenario": P04_SCENARIO,
        "source": "synthetic",
        "provenance": provenance,
        "screens": list(P04_SCREENS),
        "tick_rate": TICK_RATE,
        "session": "p15.p04_bar_rules",
        "capture_tool": "p15_bar_parity.py",
        "description": description,
        "evidence": evidence,
    }


def _p05_header(provenance: str, reference_sha: str, *, model_replay: bool) -> Dict[str, Any]:
    if model_replay:
        description = (
            "p15 helper model replay of the 46 recovered p05 bar state-machine "
            "trace vectors (42 transitions) through the committed Python trace "
            "simulator (bar_state_machine_model.py). This is NOT the C++ session "
            "controller and NOT an original-game capture."
        )
        evidence = (
            f"source={P05_RECOVERED_REL} sha256={reference_sha}; computed by "
            f"{PRODUCER_SCRIPT_REL} emit; production parity is enforced by the p15 "
            "session-controller tests."
        )
    else:
        description = (
            "Recovered p05 bar state-machine trace vectors (46 vectors covering "
            "42 transitions incl. T29 blocked) encoded as dg-parity-trace-v1 events. "
            "Values are recovered from Kismet/native evidence in "
            "bar_state_machine_recovered.json, NOT a raw runtime capture; "
            "source=synthetic is the p14 schema category, provenance distinguishes "
            "them from invented fixtures."
        )
        evidence = (
            f"source={P05_RECOVERED_REL} sha256={reference_sha}; schema={P05_SCHEMA}; "
            "vector validation: tools/gameplay/bar_state_machine/validate_bar_state_machine.py"
        )
    return {
        "type": "header",
        "schema": parity_schema.TRACE_SCHEMA,
        "scenario": P05_SCENARIO,
        "source": "synthetic",
        "provenance": provenance,
        "screens": list(P05_SCREENS),
        "tick_rate": TICK_RATE,
        "session": "p15.p05_bar_state_machine",
        "capture_tool": "p15_bar_parity.py",
        "description": description,
        "evidence": evidence,
    }


def _eval_p04(fn: str, args: List[Any]) -> Any:
    import bar_rule_model  # type: ignore  # noqa: PLC0415

    func = getattr(bar_rule_model, fn, None)
    if func is None:
        raise ValueError(f"p04 model has no function {fn!r}")
    return func(*args)


def _p04_event_data(case: Dict[str, Any], result: Any) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "fn": case["fn"],
        "args_json": canonical_json(case["args"]),
    }
    _flatten("result", result, data)
    return data


def build_p04_records(repo_root: Path, *, model_replay: bool) -> List[Dict[str, Any]]:
    data, reference_sha = _load_p04(repo_root)
    provenance = MODEL_PROVENANCE if model_replay else P04_PROVENANCE
    records: List[Dict[str, Any]] = [
        _p04_header(provenance, reference_sha, model_replay=model_replay)
    ]
    functions = set()
    for index, case in enumerate(data["cases"]):
        functions.add(case["fn"])
        if model_replay:
            result = _eval_p04(case["fn"], case["args"])
        else:
            result = case["expect"]
        records.append(
            {
                "type": "event",
                "tick": index,
                "name": "p04." + case["id"],
                "data": _p04_event_data(case, result),
            }
        )
    records.append(
        {
            "type": "summary",
            "tick": len(data["cases"]),
            "result": "ok",
            "final_screen": P04_SCREENS[0],
            "counters": {
                "cases": EXPECTED_P04_CASES,
                "functions": len(functions),
                "reference_sha256": reference_sha,
            },
        }
    )
    _validate_records(records, "p04 model replay" if model_replay else "p04 golden")
    return records


def _p05_event_data(vector: Dict[str, Any], computed: Optional[Any]) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "state": vector["state"],
        "inputs_json": canonical_json(vector["inputs"]),
    }
    if computed is None:
        next_state = vector["expected_next"]
        transition_ids = list(vector.get("transition_ids", []))
        trace = list(vector.get("trace", []))
        outcome = vector.get("outcome") or ""
        blocker_id = vector.get("blocker_id") or ""
        resume = vector.get("expected_resume") or ""
    else:
        next_state = computed.next
        transition_ids = list(computed.transition_ids)
        trace = list(computed.trace)
        outcome = computed.outcome or ""
        blocker_id = computed.blocker_id or ""
        resume = computed.resume or ""
    data["next"] = next_state
    data["outcome"] = outcome
    data["blocker_id"] = blocker_id
    data["resume"] = resume
    _flatten("transition", transition_ids, data)
    _flatten("trace", trace, data)
    return data


def build_p05_records(repo_root: Path, *, model_replay: bool) -> List[Dict[str, Any]]:
    data, reference_sha = _load_p05(repo_root)
    provenance = MODEL_PROVENANCE if model_replay else P05_PROVENANCE
    records: List[Dict[str, Any]] = [
        _p05_header(provenance, reference_sha, model_replay=model_replay)
    ]
    machine = None
    if model_replay:
        from bar_state_machine.bar_state_machine_model import RecoveredMachine  # noqa: PLC0415

        machine = RecoveredMachine(data)
    vectors = data["trace_vectors"]
    for index, vector in enumerate(vectors):
        computed = (
            machine.step(vector["state"], vector.get("inputs", {}))
            if machine is not None
            else None
        )
        records.append(
            {
                "type": "event",
                "tick": index,
                "name": "p05." + vector["id"],
                "data": _p05_event_data(vector, computed),
            }
        )
    blocked = sum(1 for vector in vectors if vector.get("outcome") == "blocked")
    records.append(
        {
            "type": "summary",
            "tick": len(vectors),
            "result": "ok",
            "final_screen": P05_FINAL_SCREEN,
            "counters": {
                "vectors": EXPECTED_P05_VECTORS,
                "transitions": EXPECTED_P05_TRANSITIONS,
                "blocked": blocked,
                "reference_sha256": reference_sha,
            },
        }
    )
    _validate_records(records, "p05 model replay" if model_replay else "p05 golden")
    return records


def _validate_records(records: List[Dict[str, Any]], origin: str) -> None:
    errors = parity_schema.validate_trace(records)
    if errors:
        raise ValueError(f"{origin}: invalid trace: {errors[0]}")


def _replay_spec(kind: str, golden_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    if kind == "p04":
        scenario, screens, session, ticks = (
            P04_SCENARIO,
            P04_SCREENS,
            "p15.p04_bar_rules",
            len(golden_records) - 1,
        )
        description = (
            "p15 helper model replay for the 472 recovered p04 bar-rule vectors; "
            "command producer runs the committed Python recovered model and emits "
            "dg-parity-trace-v1 JSONL for diffing against the recovered golden trace."
        )
    else:
        scenario, screens, session, ticks = (
            P05_SCENARIO,
            P05_SCREENS,
            "p15.p05_bar_state_machine",
            len(golden_records) - 1,
        )
        description = (
            "p15 helper model replay for the 46 recovered p05 state-machine trace "
            "vectors; command producer runs the committed Python trace simulator "
            "and emits dg-parity-trace-v1 JSONL for diffing against the recovered "
            "golden trace."
        )
    return {
        "schema": parity_schema.REPLAY_SCHEMA,
        "id": f"p15.{scenario}",
        "scenario": scenario,
        "producer": "command",
        "tick_rate": TICK_RATE,
        "ticks": ticks,
        "screens": list(screens),
        "session": session,
        "description": description,
        "argv": [
            "python3",
            PRODUCER_SCRIPT_REL,
            "emit",
            "--kind",
            kind,
            "--replay",
            "{replay}",
            "--out",
            "{out}",
            "--repo",
            "{repo}",
        ],
    }


def build_corpus(repo_root: Path) -> Dict[str, bytes]:
    """Return the deterministic p15 parity corpus: repo-relative path -> bytes."""
    files: Dict[str, bytes] = {}

    p04_records = build_p04_records(repo_root, model_replay=False)
    p04_text = parity_schema.canonical_trace_text(p04_records).encode("utf-8")
    files[P04_GOLDEN_REL] = p04_text

    p05_records = build_p05_records(repo_root, model_replay=False)
    p05_text = parity_schema.canonical_trace_text(p05_records).encode("utf-8")
    files[P05_GOLDEN_REL] = p05_text

    files[P04_REPLAY_REL] = replay_spec_text(_replay_spec("p04", p04_records))
    files[P05_REPLAY_REL] = replay_spec_text(_replay_spec("p05", p05_records))

    entries = [
        {
            "id": "p15.p04_bar_rules",
            "scenario": P04_SCENARIO,
            "path": P04_GOLDEN_REL,
            "source": "synthetic",
            "provenance": P04_PROVENANCE,
            "screens": list(P04_SCREENS),
            "sha256": sha256_bytes(p04_text),
            "bytes": len(p04_text),
            "records": len(p04_records),
            "tolerance_profile": "numeric",
            "tolerance": {"profile": "numeric", "float_abs": 1e-6, "float_rel": 1e-6},
            "gate": True,
            "replay": P04_REPLAY_REL,
            "description": (
                "Recovered p04 bar-rule reference vectors (472 cases / 66 functions) "
                "encoded as dg-parity-trace-v1 events: golden expect values vs Python "
                "recovered model replay. Numeric profile (1e-6) is justified because "
                "committed vector floats are display-rounded (e.g. V022 0.8571429 vs "
                "float32 0.8571428657, delta 3.4e-8; W061 0.3 vs 0.3000000119, delta "
                "1.2e-8); ints/bools/strings/null remain exact. NOT raw captures."
            ),
            "added_by": "agent-26/p15-helper",
        },
        {
            "id": "p15.p05_state_machine",
            "scenario": P05_SCENARIO,
            "path": P05_GOLDEN_REL,
            "source": "synthetic",
            "provenance": P05_PROVENANCE,
            "screens": list(P05_SCREENS),
            "sha256": sha256_bytes(p05_text),
            "bytes": len(p05_text),
            "records": len(p05_records),
            "tolerance_profile": "exact",
            "gate": True,
            "replay": P05_REPLAY_REL,
            "description": (
                "Recovered p05 bar state-machine trace vectors (46 vectors / 42 "
                "transitions incl. T29 blocked) encoded as dg-parity-trace-v1 events: "
                "golden expected_next/transition/trace/outcome/blocker_id/resume vs "
                "Python recovered simulator replay. Exact profile. NOT raw captures."
            ),
            "added_by": "agent-26/p15-helper",
        },
    ]
    manifest = {
        "schema": parity_schema.GOLDEN_INDEX_SCHEMA,
        "version": parity_schema.GOLDEN_INDEX_VERSION,
        "description": (
            "p15 helper parity corpus (separate from the p14 seed manifest): "
            "recovered p04 bar-rule vectors (472) + p05 state-machine trace vectors "
            "(46) encoded as dg-parity-trace-v1. source=synthetic is the schema "
            "category for recovered reference vectors (not raw captures, not "
            "invented fixtures); provenance synthetic-p04/p05-recovered-vectors. "
            "Gate with --allow-coverage-gaps (bar gameplay screens only)."
        ),
        "entries": entries,
    }
    files[MANIFEST_REL] = parity_goldens.canonical_manifest_text(manifest).encode("utf-8")
    return files


def corpus_dir(repo_root: Path) -> Path:
    return repo_root / CORPUS_REL


def compare_corpus(repo_root: Path) -> Tuple[Dict[str, bytes], List[str]]:
    """Compare committed corpus bytes against a fresh in-memory generation."""
    expected = build_corpus(repo_root)
    base = corpus_dir(repo_root)
    drift: List[str] = []
    for rel, data in sorted(expected.items()):
        path = base / rel
        if not path.is_file():
            drift.append(f"missing {rel}")
            continue
        actual = path.read_bytes()
        if actual != data:
            drift.append(
                f"drift {rel}: committed sha256={sha256_bytes(actual)} "
                f"expected sha256={sha256_bytes(data)}"
            )
    expected_set = {Path(rel).as_posix() for rel in expected}
    if base.is_dir():
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(base).as_posix()
            if rel not in expected_set:
                drift.append(f"unexpected file {rel}")
    else:
        drift.append(f"missing corpus directory {CORPUS_REL}")
    return expected, drift


def write_corpus(repo_root: Path) -> Dict[str, bytes]:
    files = build_corpus(repo_root)
    base = corpus_dir(repo_root)
    for rel, data in sorted(files.items()):
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    # Validate the manifest with the p14 loader against the files just written.
    manifest_path = base / MANIFEST_REL
    manifest = parity_goldens.load_manifest(manifest_path)
    if len(manifest["entries"]) != 2:
        raise ValueError("p15 manifest must contain exactly 2 entries")
    return files


def emit_trace(kind: str, replay_path: Path, repo_root: Path) -> List[Dict[str, Any]]:
    spec = parity_runner.load_replay_spec(replay_path)
    if spec.get("producer") != "command":
        raise ValueError(f"unexpected replay producer {spec.get('producer')!r}")
    if kind == "p04":
        if spec["scenario"] != P04_SCENARIO:
            raise ValueError(
                f"replay scenario {spec['scenario']!r} does not match p04 ({P04_SCENARIO})"
            )
        records = build_p04_records(repo_root, model_replay=True)
        expected_screens = P04_SCREENS
    elif kind == "p05":
        if spec["scenario"] != P05_SCENARIO:
            raise ValueError(
                f"replay scenario {spec['scenario']!r} does not match p05 ({P05_SCENARIO})"
            )
        records = build_p05_records(repo_root, model_replay=True)
        expected_screens = P05_SCREENS
    else:
        raise ValueError(f"unknown kind {kind!r} (expected p04 or p05)")
    # Keep the envelope aligned with the replay spec so p14's header comparison
    # (schema/scenario/screens/tick_rate) matches the golden trace.
    header = records[0]
    header["scenario"] = spec["scenario"]
    header["screens"] = list(spec["screens"])
    header["tick_rate"] = spec["tick_rate"]
    header["session"] = spec.get("session", spec["id"])
    if list(spec["screens"]) != list(expected_screens):
        raise ValueError("replay spec screens differ from the p15 golden envelope")
    _validate_records(records, f"p15 {kind} emit")
    return records


def _run_gate_portable(repo_root: Path) -> Dict[str, Any]:
    """Run the p14 gate on a temp copy whose command argv uses sys.executable.

    The committed replay specs name ``python3`` for cross-platform CI usage;
    inside this check we substitute the interpreter actually running us so the
    gate works even on hosts that only expose ``python``/``python.exe``.
    """
    source_dir = corpus_dir(repo_root)
    with tempfile.TemporaryDirectory(prefix="p15-parity-") as tmp:
        work = Path(tmp) / "p15"
        shutil.copytree(source_dir, work)
        for replay_file in sorted((work / "replays").glob("*.replay.json")):
            spec = json.loads(replay_file.read_text(encoding="utf-8"))
            argv = list(spec.get("argv", []))
            if argv and argv[0] in PRODUCER_INTERPRETERS:
                argv[0] = sys.executable
            spec["argv"] = argv
            replay_file.write_bytes(replay_spec_text(spec))
        return parity_cli._run_gate(
            work / MANIFEST_REL,
            repo_root.resolve(),
            allow_coverage_gaps=True,
        )


def run_check(repo_root: Path) -> Dict[str, Any]:
    repo_root = Path(repo_root)
    _expected, drift = compare_corpus(repo_root)
    manifest_path = corpus_dir(repo_root) / MANIFEST_REL
    manifest_ok = False
    manifest_error: Optional[str] = None
    try:
        manifest = parity_goldens.load_manifest(manifest_path)
        manifest_ok = len(manifest["entries"]) == 2
        if not manifest_ok:
            manifest_error = f"expected 2 entries, found {len(manifest['entries'])}"
    except parity_goldens.GoldenError as exc:
        manifest_error = str(exc)

    gate_report: Optional[Dict[str, Any]] = None
    gate_error: Optional[str] = None
    if manifest_ok:
        try:
            gate_report = _run_gate_portable(repo_root)
        except Exception as exc:  # noqa: BLE001 - report deterministic error text
            gate_error = f"{type(exc).__name__}: {exc}"
    else:
        gate_error = "manifest invalid"

    compared = 0
    mismatches = 0
    if gate_report is not None:
        for entry in gate_report.get("entries", []):
            diff_info = entry.get("diff") or {}
            counts = diff_info.get("counts") or {}
            compared += int(counts.get("compared_record_pairs", 0))
            mismatches += int(counts.get("mismatches", 0))
    gate_pass = bool(gate_report and gate_report.get("pass"))
    ok = not drift and manifest_ok and gate_pass and mismatches == 0
    return {
        "ok": ok,
        "drift": drift,
        "manifest_ok": manifest_ok,
        "manifest_error": manifest_error,
        "gate_pass": gate_pass,
        "gate_error": gate_error,
        "entries": len(gate_report.get("entries", [])) if gate_report else 0,
        "gate_entries_passed": (
            int(gate_report.get("gate_entries_passed", 0)) if gate_report else 0
        ),
        "compared_records": compared,
        "mismatches": mismatches,
        "gate": gate_report,
    }


def cmd_generate(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo).resolve()
    if args.check:
        _expected, drift = compare_corpus(repo_root)
        for item in drift:
            print("DRIFT", item)
        if drift:
            print(f"p15 parity corpus DRIFT files={len(drift)}")
            return 1
        print(f"p15 parity corpus up to date: {CORPUS_REL}")
        return 0
    files = write_corpus(repo_root)
    print(f"wrote p15 parity corpus files={len(files)} dir={CORPUS_REL}")
    for rel in sorted(files):
        print(f"  {rel} bytes={len(files[rel])} sha256={sha256_bytes(files[rel])}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo).resolve()
    result = run_check(repo_root)
    for item in result["drift"]:
        print("DRIFT", item)
    if result["manifest_error"]:
        print("MANIFEST ERROR", result["manifest_error"])
    if result["gate_error"]:
        print("GATE ERROR", result["gate_error"])
    status = "PASS" if result["ok"] else "FAIL"
    print(
        f"p15 bar parity check: {status} drift={'ok' if not result['drift'] else 'fail'} "
        f"manifest={'ok' if result['manifest_ok'] else 'fail'} "
        f"gate={'PASS' if result['gate_pass'] else 'FAIL'} "
        f"entries={result['entries']} passed={result['gate_entries_passed']} "
        f"compared={result['compared_records']} mismatches={result['mismatches']}"
    )
    return 0 if result["ok"] else 1


def cmd_emit(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo).resolve()
    replay_path = Path(args.replay)
    try:
        records = emit_trace(args.kind, replay_path, repo_root)
    except Exception as exc:  # noqa: BLE001 - surface concise error for p14 runner
        print(f"p15 parity emit error: {exc}", file=sys.stderr)
        return 1
    digest = parity_schema.write_trace_file(Path(args.out), records)
    print(
        f"emitted p15 {args.kind} trace records={len(records)} sha256={digest}"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_gen = sub.add_parser(
        "generate", help="write (or --check) the deterministic p15 parity corpus"
    )
    p_gen.add_argument("--repo", default=str(REPO_ROOT))
    p_gen.add_argument(
        "--check", action="store_true", help="compare bytes against committed corpus"
    )
    p_gen.set_defaults(func=cmd_generate)

    p_check = sub.add_parser(
        "check", help="drift check + manifest validation + portable p14 gate"
    )
    p_check.add_argument("--repo", default=str(REPO_ROOT))
    p_check.set_defaults(func=cmd_check)

    p_emit = sub.add_parser("emit", help="p14 command producer (dg-parity-trace-v1)")
    p_emit.add_argument("--kind", required=True, choices=("p04", "p05"))
    p_emit.add_argument("--replay", required=True)
    p_emit.add_argument("--out", required=True)
    p_emit.add_argument("--repo", default=str(REPO_ROOT))
    p_emit.set_defaults(func=cmd_emit)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
