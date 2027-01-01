# Agent-54 independent verification evidence for `fix03` head `8a4bf131`

Target verified: `origin/agent-37/fix03` head
`8a4bf1317a0d870c5e085b37bda5af19b97a8685` (worktree checkout, clean).
Baseline for before/after comparison: `fa616d3c` (previous owner `fix03`
commit; merge-base with agent-60 corrected candidate is `fa616d3c`).
Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`.

All JSON/result files here contain only derived values (no original exe
bytes or game assets). `SHA256SUMS.txt` records raw-file sha256 hashes.

## Files

* `verify_anchors_a54.py` / `anchors_a54.json` - independent PE/Capstone
  verification of the 12 exe anchors plus `_finite` IAT import and
  disassembly-derived notes (12/12 `ok: true`, `all_checks_ok: true`).
* `par03_emu43.py` - agent-43 Unicorn emulator harness (unchanged copy from
  owner head `reports/evidence/fix03/par03_emu43.py`).
* `a54_probe43.py` - adapted agent-43 197-case probe. Identical to owner head
  `reports/evidence/fix03/par03_probe43_fix03b.py` except that `CAND` and the
  output path are overridable via `A54_CAND` / `A54_OUT` (owner's archived
  script hardcodes `C:\dgps4-a37\repo`, so it cannot be re-run on another
  RDP unmodified).
* `a54_owner_197.json` / `a54_base_197.json` - 197-case probe results on
  `8a4bf131` (197/197 MATCH) and `fa616d3c` (186 MATCH / 11 MISMATCH).
* `a54_owner_probe201.json` / `a54_base_probe201.json` - output of owner
  `reports/evidence/fix03/fix03_probe.py` with `--candidate` pointed at each
  worktree (201 total / 200 MATCH / 0 MISMATCH / 1 parameterized
  `demo_build_model_only` on head; 203 total / 191 MATCH / 11 MISMATCH /
  1 other on baseline, 203 because two `_result` subcases are added
  dynamically on mismatch).
* `a54_extra_m5_m6.py` - portable copy of owner `extra_m5_m6.py` with only
  its import changed to `a54_probe43`; `a54_extra_m5_m6_owner.json`
  (6/6 MATCH) and `a54_extra_m5_m6_base.json` (3/6, 3 MISMATCH).
* `edge_probe_a54.py` - agent-54 independent supplemental edge probe
  (`_finite` special floats, 28-bit/negative difficulty values, `is_special`
  low-byte values incl. negative/high bits, COIN_ZERO paths) over 96 cases;
  `a54_edge_owner.json` (96/96 MATCH) and `a54_edge_base.json`
  (71 MATCH / 25 MISMATCH).
* `cpp_probe_a54_output.txt` - output of recompiled owner
  `reports/evidence/fix03/cpp_probe_fix03.cpp` against the head C++ library;
  byte-identical (LF-normalized) to owner committed
  `cpp_probe_fix03_output.txt`.

## Reproduction (from a checkout of candidate head)

```powershell
# exe anchors
python reports\evidence\fix03\agent54\verify_anchors_a54.py

# 197-case adapted probe (run from this directory; A54_CAND points at candidate)
$env:A54_CAND = "C:\path\to\candidate\repo"
$env:A54_OUT  = "C:\temp\a54_owner_197.json"
python reports\evidence\fix03\agent54\a54_probe43.py

# portable extra M5/M6 probe
python reports\evidence\fix03\agent54\a54_extra_m5_m6.py

# independent edge probe (96 cases)
python reports\evidence\fix03\agent54\edge_probe_a54.py
```

`edge_probe_a54.py` keeps every `calc_drink_deck_bonus` component list at
<=3 distinct `alcohol` keys because the Unicorn TMap harness fails on the
4th distinct key (`TMap` grow hits an unhooked helper; harness limitation,
not a scoring-core mismatch). Four-component lists with 3 distinct keys
emulate correctly and are included.

## Key digests

* `a54_owner_197.json` LF-normalized sha256:
  `3c13b38ce56a3ba279166fe640acd5a9fa029b1602262213a5ad3ff9d2d96b3e`
  (equals owner committed `reports/evidence/fix03/par03_agent43_results_fix03b.json`).
* Canonical `results` array digest (sorted keys, compact JSON,
  CRLF-independent): owner `c612e0a16e6b7c1ef6f93c80227e1034d70c6136adb012c4674806ccd0f6497c`,
  baseline `eca52d034cada524ab7b9a695c4f8592cab133844d5f97bd3bb5a6afa9d7e639`
  (equals agent-43 committed baseline results).
* `a54_owner_probe201.json` LF-normalized sha256:
  `f3228698c0f79969c1f07111a002ae70ea7ea2a5b5d206d4b917dd5a42a14125`
  (equals owner committed `reports/evidence/fix03/fix03_probe_results.json`).
* `cpp_probe_a54_output.txt` LF-normalized sha256:
  `3d9de655a5e7a7d8c99f3aaf8a4b64cbb7ebd4cc88dc4f3f600dbdcfdcde01ec`.
