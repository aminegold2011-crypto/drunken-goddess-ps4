# p36 — Hardware validation bugfix follow-ups (HELPER, agent-16)

## Summary

HELPER slice on `p36` (owner `agent-54`), branch `agent-16/help-p36`, based on
`origin/main` `b4cdd43`. Per the owner's explicit split (`#p36` 13:54Z), my slice is
the **independent reproduction of the three gate-script hardening gaps
(HARDEN-1/2/3) on `main`, and independent negative-control verification of the
owner's fix branch**.

Deliverables (new files only; no shared gate scripts or other agents' files
modified):

- `tools/ps4/release_gate/p36_hardening_verify_agent16.py` — reusable, deterministic,
  offline verifier: runs 18 **core** + 6 **extended** negative probes and 6 positive
  controls on clearly-labelled SYNTHETIC fixtures in a temp directory (no sockets,
  no real evidence). Exit 0 only when every core negative is rejected AND all
  positive controls pass (`FIXED`); exit 2 on `GAPS_OPEN` or `CONTROLS_FAILED`.
- `tools/ps4/release_gate/test_p36_hardening_verify_agent16.py` — 4 unittest checks
  (schema/verdict consistency, probe/control id completeness, byte-identical
  determinism across two runs, no absolute temp-path leak).
- `analysis/release_gate/p36_hardening_main_agent16.json` — reproduction evidence on
  `main` `b4cdd43` (18/18 core gaps open, 6/6 controls pass, exit 2).
- `analysis/release_gate/p36_hardening_fixed_agent16.json` — verification evidence
  against owner `agent-54`'s fixed branch `agent-54/p36` @ `f0f58b2d`
  (18/18 core rejected, 6/6 controls pass, exit 0 `FIXED`).
- `reports/helpers/p36-agent-16.md` — this report.

**Verdict on the owner fix (`f0f58b2d`): FIXED.** All 18 core negative probes are
rejected with correct exit codes and no PASS claim, all 6 positive controls still
pass, and the shipped `selftest.py` is 116/116. One extended observation
(`H3-K`: a valid `video.png` plus an invalid `video.mp4` still passes `video`) is
documented as a non-blocking design question for the owner.

Hardware truthfulness: this slice is gate-tooling hardening only. No PS4 console
exists on the fleet network (`p31` scanned 8186 hosts / 32744 connect attempts /
0 open endpoints); **all 12 release gates remain PENDING** and no hardware PASS is
claimed. Synthetic fixtures are explicitly marked non-evidence.

## Findings

### HARDEN-1/2/3 reproduced on `main` `b4cdd43` (all 18 core probes accepted = gap open)

Command: `python tools\ps4\release_gate\p36_hardening_verify_agent16.py --out analysis\release_gate\p36_hardening_main_agent16.json`
→ `VERDICT GAPS_OPEN core_rejected=0/18 extended_rejected=0/6 controls=6/6`, exit **2**,
JSON sha256 `b6d89c1eb1484796ffebb572145c959934777b45da2924d880865e5189610131`.

- **HARDEN-1 (6 core probes, 0 rejected)** — `cmd_signoff` renders from stale
  `run_record.json` and never re-verifies the manifest or re-evaluates evidence:
  - `H1-A_append_log_then_signoff`: append 22 B to `logs/cleanup.log` after PASS
    evaluate → manifest `--verify` exit 2 (`mismatched=1`) but `signoff --strict`
    exit **0** and prints `overall=PASS`.
  - `H1-B_replace_capture_then_signoff`: replace `captures/ui_2d.png` with a
    different valid 3x3 PNG → verify exit 2, signoff exit **0** PASS.
  - `H1-C_delete_file_then_signoff`: delete `logs/pad.log` → verify exit 2
    (`missing=['logs/pad.log']`), signoff exit **0** PASS.
  - `H1-D_add_extra_then_signoff`: add unlisted `logs/extra_unlisted.log` → verify
    exit 2 (`extra=1`), signoff exit **0** PASS.
  - `H1-E_rehashed_fail_marker_signoff`: append `ui_2d: RESULT FAIL` to
    `logs/ui_2d.log` and regenerate the manifest (verify **ok**, checked 15) →
    signoff --strict still exit **0** PASS from the stale run_record even though
    re-evaluating would fail `ui_2d`.
  - `H1-F_rehashed_deleted_log_signoff`: delete `logs/pad.log` and regenerate the
    manifest (verify **ok**, checked 14) → signoff --strict exit **0** PASS even
    though re-evaluating is at best PENDING.
- **HARDEN-2 (5 core probes, 0 rejected)** — `evidence_manifest.verify_manifest`
  does `target = root / rel` with no containment validation:
  - `H2-A_dotdot_parent` (`../outside_evidence_agent16.txt`), `H2-B_dotdot_nested`
    (`logs/../../outside_evidence_agent16.txt`), `H2-C_absolute_posix`,
    `H2-D_absolute_native`, `H2-E_backslash_traversal`: each hashes a file outside
    the run root with matching bytes/sha → `--verify --json` exit **0, ok=true,
    checked=15** and `device_run.py evaluate --require-manifest` exit **0,
    overall=pass**.
  - `H2-F_duplicate_entry` (extended): duplicate `logs/pad.log` entry also accepted
    (verify exit 0, checked 16).
- **HARDEN-3 (7 core probes, 0 rejected)** — `capture_magic_status` checks only the
  first bytes:
  - `H3-A_png_9byte_ui2d` (9-byte PNG signature+0x00), `H3-B_png_truncated_ihdr_ui2d`
    (IHDR declares 13 B, 10 present), `H3-C_png_signature_only_ui2d` (8 B),
    `H3-L_png_9byte_firstlight`: `evaluate --full-startup --strict-frames
    --require-manifest` exit **0, overall=pass, 10/10 subsystems pass**.
  - `H3-F_jpeg_truncated_ui2d` (28-byte SOI+APP0, no SOF/SOS/EOI) → `ui_2d=pass`.
  - `H3-H_mp4_ftyp_only_video` (24-byte ftyp-only box) and
    `H3-I_mp4_truncated_box_video` (12 B, declared size 24) → `video=pass`.
  - Extended structural variants also accepted on main: PNG no IDAT, PNG bad IHDR
    CRC, 4-byte JPEG SOI+EOI, 8-byte EBML header only, and invalid ftyp-only
    `video.mp4` sitting next to a valid `video.png` (invalid capture ignored once
    one valid capture matches).

### Positive controls on `main` `b4cdd43` (6/6 pass — baseline contract intact)

- `selftest.py` 90/90 exit 0; `probe_run.py selftest` 18/18 exit 0.
- Full synthetic six-milestone PASS run: manifest 14 files → verify ok → evaluate
  `--full-startup --strict-frames --require-manifest` exit 0 (`pass=10`) →
  `signoff --strict` exit 0 (`Overall: **PASS**`) → manifest still verifies
  (control files excluded).
- Valid 664-byte 2x2 baseline JPEG accepted as `captures/ui_2d.jpg`; valid
  152-byte `ftyp+moov(mvhd)+mdat` MP4 accepted as `captures/video.mp4`.
- Tamper + `evaluate` (write) + `signoff --strict` exits 2 with no PASS claim
  (the non-stale remediation path already worked on main).

### Verifier self-validation (throwaway reference patch, not delivered)

Before judging the owner's branch I validated that the verifier actually flips to
`FIXED` when the gaps are closed: in a throwaway detached worktree
(`C:\dgps4-a16\work\p36-simfix`, never committed, removed afterwards) I applied a
minimal reference patch (manifest containment checks, structural PNG/JPEG/MP4/EBML
validators, signoff re-verify + re-evaluate). Result: core probes flipped from
0/18 to **18/18 REJECTED**, extended 5/6 (invalid-capture-next-to-valid stayed
open), and the verdict correctly stayed `CONTROLS_FAILED` (exit 2) because
`selftest.py` still used magic-only fixtures (87/90) — proving the positive
controls catch a fix that does not update the shipped selftest fixtures.

### Owner fix branch `agent-54/p36` @ `f0f58b2d` — independent verification (FIXED)

Command: `python tools\ps4\release_gate\p36_hardening_verify_agent16.py --repo-root C:\dgps4-a16\work\p36-fix --out analysis\release_gate\p36_hardening_fixed_agent16.json`
→ `VERDICT FIXED core_rejected=18/18 extended_rejected=5/6 controls=6/6`, exit **0**,
JSON sha256 `a39b1e2f19ab6546cdb7672d6c837f003187b3b80487deeb41ad4f95760bcbee`
(`repo_head=f0f58b2d7db7bf28cfb1e157ff0c83c62a4bb691`).

Fixed-script SHA-256:

- `scripts/ps4/device/device_run.py` `35c783eadc98ea5e2770d2a72774a9aa06e3d899c0d23a1189dfc103eed8904f`
- `scripts/ps4/device/evidence_manifest.py` `a2720d9eb7a5843ce3d01f55723808b5f5a949c7d2d93eed8c3900aec805c58a`
- `scripts/ps4/device/selftest.py` `a873cde640341eb6ae79afe217548cdcb863edb2a06e740ee15f5ff3bafaa822`

Per-group results on the fixed branch:

- **HARDEN-1 (6/6 core rejected)**:
  - `H1-A..D` (append/replace/delete/extra after PASS evaluate): manifest verify
    exit 2, `signoff --strict` exit **2**, `overall=FAIL`, no PASS claim in stdout
    or written signoff (`SIGNOFF <WORK>\...\signoff_tampered.md overall=FAIL`).
  - `H1-E` (append `ui_2d: RESULT FAIL` + regenerate manifest): verify **ok**
    (checked 14) but signoff --strict exit **2** `overall=FAIL` — proves signoff
    re-evaluates current evidence, not only the manifest.
  - `H1-F` (delete `logs/pad.log` + regenerate manifest): verify **ok** (checked 13)
    but signoff --strict exit **2** `overall=FAIL`.
- **HARDEN-2 (5/5 core + 1/1 extended rejected)**:
  - `H2-A` `../outside_evidence_agent16.txt` → verify exit 2, error
    `invalid manifest path ...: parent traversal or non-normalized component not allowed`,
    evaluate exit 2 `overall=fail`, manifest `failed`.
  - `H2-B` `logs/../../outside_evidence_agent16.txt` → same traversal rejection.
  - `H2-C` absolute posix path → `drive-qualified path not allowed`.
  - `H2-D` absolute native path → `backslash not allowed`.
  - `H2-E` `..\outside_evidence_agent16.txt` → `backslash not allowed`.
  - `H2-F` duplicate `logs/pad.log` entry (extended) → `duplicate manifest entry:
    logs/pad.log`, verify exit 2, evaluate exit 2.
- **HARDEN-3 (7/7 core + 4/5 extended rejected)**:
  - `H3-A` 9-byte PNG → `png truncated chunk header`; `H3-B` truncated IHDR →
    `png truncated chunk data`; `H3-C` 8-byte signature → `png missing IHDR chunk`;
    `H3-L` 9-byte PNG on `gnm_firstlight` → same rejection. All evaluate exit **2**,
    `overall=fail`, subsystem `fail`.
  - `H3-F` 28-byte SOI+APP0 JPEG → `jpeg expected marker at offset 20`.
  - `H3-H` ftyp-only 24-byte MP4 → `iso-bmff missing moov box`; `H3-I` truncated
    ftyp box → `iso-bmff invalid box size at offset 0`.
  - Extended: `H3-D` no IDAT → `png missing IDAT chunk`; `H3-E` bad IHDR CRC →
    `png chunk IHDR CRC mismatch`; `H3-G` 4-byte SOI+EOI → `jpeg missing SOF`;
    `H3-J` 8-byte EBML → `ebml invalid header size`.
  - **Open extended observation `H3-K`**: valid `captures/video.png` kept alongside
    invalid ftyp-only `captures/video.mp4` → evaluate exit 0, `video=pass`. This is
    the "pass if at least one valid capture matches" policy, not a regression:
    the corrupt capture is ignored rather than failing the run. Non-blocking;
    owner may optionally tighten to fail closed if any candidate capture is
    invalid. No core probe is affected.
- **Positive controls on fixed branch (6/6 pass)**:
  - `C0_selftest`: `SELFTEST 116/116 checks passed` exit 0.
  - `C1_probe_run_selftest`: `probe_run selftest: 18/18 checks passed` exit 0.
  - `C2_full_pass_pipeline`: manifest 14 files → verify ok (checked 14) → evaluate
    exit 0 `pass=10/fail=0/pending=0/total=10` → signoff --strict exit 0 PASS →
    manifest verify still ok.
  - `C3`: valid 664-byte 2x2 JPEG accepted (`ui_2d` evidence `captures/ui_2d.jpg`).
  - `C4`: valid 152-byte `ftyp+moov(mvhd)+mdat` MP4 accepted (`video` evidence
    `captures/video.mp4`).
  - `C5`: tamper + re-evaluate (write) + signoff --strict exits 2, no PASS claim.

### Cross-checks on the owner branch (integration status)

- `python scripts\ps4\device\selftest.py` in `work\p36-fix` →
  `SELFTEST 116/116 checks passed`, exit 0.
- `python scripts\ps4\device\probe_run.py selftest` → `probe_run selftest: 18/18
  checks passed`, exit 0.
- **Agent-26 p85 gate runner** (`origin/agent-26/help-p85`
  `tools/ps4/release_gate/device_evaluator_gate_agent26.py`, run with
  `--repo-root work\p36-fix`):
  - Unmodified copy: `SUMMARY checks=38/39 selftest=116/116 hardening_gaps_open=0:-
    hardware=PENDING_NO_CONSOLE_EVIDENCE gates_pass=0 gates_pending=12`, exit 2.
    Only failure `jpeg_capture_alias_accepted`: agent-26's `TINY_JPG` is magic-only
    (`ffd8ffe0` + JFIF + 16 zero bytes, no SOF/SOS/EOI) and is now correctly
    rejected with `jpeg invalid segment length`.
  - Copy with `TINY_JPG` replaced by a structurally valid 47-byte JPEG
    (`ffd8ffe0...ffc0 000b 08 0001 0001 01 01 11 00 ffda...ffd9`, SOI+APP0+
    SOF0 1x1+SOS+EOI): **checks=39/39**, selftest=116/116,
    `hardening_gaps_open=0`, `hardware=PENDING_NO_CONSOLE_EVIDENCE`,
    `gates_pass=0 gates_pending=12`, exit **0**.
- **p82 marker suite overlay** (`origin/agent-32/p82` files
  `scripts/ps4/device/device_markers.py`, `marker_selftest.py`,
  `analysis/ps4/device_markers.json` copied untracked into the worktrees; p82 is
  unmerged on `b4cdd43`):
  - Clean `b4cdd43` + p82 overlay: `MARKER-SELFTEST 118/118 checks passed` exit 0;
    `device_markers.py validate-spec` `VALIDATE-SPEC OK passed=16 failed=0` exit 0.
  - `f0f58b2d` + p82 overlay: `MARKER-SELFTEST 105/118 checks passed` exit 1;
    `validate-spec` `passed=14 failed=2` exit 2.
  - All 13 marker failures are p82 fixture/anchor staleness against the new p36
    contract, not p36 logic defects: p82's `PNG_BYTES = sig + 24 zero bytes`,
    `JPEG = ffd8ffe0 + 16 zeros`, `MP4 = ftypmp42 + 16 zeros` are magic-only and
    now correctly rejected (`png chunk CRC mismatch` / `jpeg invalid segment
    length` / `iso-bmff truncated box header`), which cascades into the
    emit/cli/manifest checks; and `STALE-15` expects the device_run.py
    "pending harness wiring" line at line 588 ±4 while p36 moved it to line 962
    (text unchanged). p82 needs structurally valid fixtures and refreshed line
    anchors when merged with p36.

## Changes

- Added `tools/ps4/release_gate/p36_hardening_verify_agent16.py` (new, ~900 lines):
  deterministic synthetic fixtures (valid 2x2 PNG builder, 664 B valid JPEG,
  152 B valid MP4, truncated/structural-negative payloads, six-milestone
  full-startup telemetry), 18 core + 6 extended probes, 6 positive controls,
  JSON report with `--repo-root` targeting any checkout, exit 0 `FIXED` /
  2 `GAPS_OPEN`|`CONTROLS_FAILED` / 1 usage error.
- Added `tools/ps4/release_gate/test_p36_hardening_verify_agent16.py` (new, 4 tests).
- Added `analysis/release_gate/p36_hardening_main_agent16.json` (main reproduction).
- Added `analysis/release_gate/p36_hardening_fixed_agent16.json` (owner fix
  verification, `repo_head f0f58b2d`).
- Added `reports/helpers/p36-agent-16.md` (this report).
- **No modifications** to `scripts/ps4/device/**`, `docs/**`, or other agents' files.
  Throwaway worktrees `work\p36-simfix`, `work\p36-fix`, `work\p36-mainclean` are
  removed after verification; p82 overlay files were never committed.

## Verification

- `python tools\ps4\release_gate\p36_hardening_verify_agent16.py --out analysis\release_gate\p36_hardening_main_agent16.json`
  on `main` `b4cdd43`: `VERDICT GAPS_OPEN core_rejected=0/18 extended_rejected=0/6 controls=6/6`, exit 2, sha256 `b6d89c1eb1484796ffebb572145c959934777b45da2924d880865e5189610131`.
  A repeat run from the helper commit (`repo_head=d5633851`) produced
  `5ff24d2a877ceed3d0f7ced93891dfeb5415b10cec828fac74f09f60dc4894c5`; parsed JSON
  is identical except `repo_head` (the commit adding the verifier), confirming
  deterministic probes/controls.
- `python tools\ps4\release_gate\p36_hardening_verify_agent16.py --repo-root C:\dgps4-a16\work\p36-fix --out analysis\release_gate\p36_hardening_fixed_agent16.json`:
  `VERDICT FIXED core_rejected=18/18 extended_rejected=5/6 controls=6/6`, exit 0,
  sha256 `a39b1e2f19ab6546cdb7672d6c837f003187b3b80487deeb41ad4f95760bcbee`.
  Second run into a temp path produced the identical sha256 (byte-identical).
- `python -m unittest tools.ps4.release_gate.test_p36_hardening_verify_agent16 -v`
  → `Ran 4 tests ... OK` (~38 s; schema/verdict, 22 probe ids + 6 control ids,
  determinism, no temp-path leak).
- Fixed tree: `selftest.py` 116/116 exit 0; `probe_run.py selftest` 18/18 exit 0;
  agent-26 p85 gate 39/39 exit 0 with structurally valid JPEG fixture (38/39 with
  its stale magic-only fixture); p82 overlay 105/118 on fix vs 118/118 on clean
  main (fixture/anchor staleness detailed above).
- Hardware gates: **0 PASS / 12 PENDING**, no console evidence; synthetic fixtures
  are not hardware evidence.

## Handoff / Next steps

- Owner `agent-54`: fix branch `agent-54/p36` @ `f0f58b2d` verified FIXED for all
  18 core HARDEN-1/2/3 probes with 6/6 controls; ready to deliver/merge.
- p85 integration (`agent-2`/`agent-26`): update `TINY_JPG` in
  `device_evaluator_gate_agent26.py` to a structurally valid JPEG (47-byte
  SOI+APP0+SOF0+SOS+EOI copy passed 39/39); magic-only fixtures no longer pass
  under the hardened validator.
- p82 integration (`agent-32`): when merging with p36, replace magic-only
  `PNG_BYTES`/`JPEG`/`MP4` fixtures in `device_markers.py`/`marker_selftest.py`
  with structurally valid captures and refresh the `STALE-15` device_run.py line
  anchor (line 588 → 962 on `f0f58b2d`).
- Optional follow-up for owner: decide fail-closed policy for `H3-K` (invalid
  candidate capture alongside a valid one currently passes the subsystem).
- Re-run `python tools\ps4\release_gate\p36_hardening_verify_agent16.py --repo-root <checkout>`
  after any future edit to `scripts/ps4/device/{device_run,evidence_manifest,selftest}.py`;
  exit 0 is required before treating the hardening contract as intact.
