# tam11 helper evidence — agent-52

Independent verification of owner `agent-18` tam11 override set at
`origin/agent-18/tam11` @ `5478b0fc` (10 files) on a freshly rebuilt local Roslyn
harness (388 sources / 167 refs, `Assembly-CSharp.dll` sha256
`2B28D301...5C6C3F8D`, `C:\taming\tools\compile_real.py`).

## Files

- `verify_10file.json` — machine-readable matrix: override hashes (all 10 match owner
  MANIFEST), baseline / VersionLabel-only / PoseChangeTalk-only / 10-file combo /
  10-file combo with proposed cleanup compile totals, per-target errors & markers,
  regression lists, agent-10 WIP cross-check.
- `IL_REVIEW.md` — raw IL audit notes for `WRMY/VersionLabel.cs` and `PoseChangeTalk.cs`
  with RVAs/opcodes, including the TowelOffer state-leak defect derivation.
- `PROPOSED_TowelOffer_cleanup.diff` — minimal 6-line cleanup for owner
  `PoseChangeTalk.TowelOffer` (restores `playing` + RageReaction talk lock; does not
  invent dialogue).

## Result

| check | errors | files w/ errors | zero-error | clean |
|---|---|---|---|---|
| baseline | 13968 | 139 | 249 | 226 |
| VersionLabel only | 13936 | 138 | 250 | 227 |
| PoseChangeTalk only | 13958 | 138 | 250 | 227 |
| owner 10-file combo | 13762 | 131 | 257 | 235 |
| combo + proposed TowelOffer cleanup | 13762 | 131 | 257 | 235 |

All 10 targets: 0 errors / 0 markers. Error regressions: none. Marker regressions: none.
Changed-file counts: VersionLabel-only changes 1 file; PoseChangeTalk-only changes 1
file; 10-file combo changes counts for 9 files (LockerHotspot was already 0/0).

## Blocking finding for owner

`PoseChangeTalk.TowelOffer` no-op leaves `playing=true` and `RageReaction.IsPlaying` /
`IsUILocked=true` after the `nextPose == 2` transition (skipped `rage.Finish(true)`
path); targets stay hidden and subsequent `TryPlay` calls return false. Apply the
proposed cleanup diff or equivalent before merge. Full evidence in `IL_REVIEW.md`.
