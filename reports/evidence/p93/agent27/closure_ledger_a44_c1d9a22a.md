# p93 agent-27 blocker evidence closure ledger

- generated_utc: `2027-01-01T00:45:31Z`
- artifact_verdict: `PASS`
- overall: `CANDIDATE_VERIFIED_PENDING_RELEASE_CLOSURE`
- closed: CR-1, CR-2, CR-3, REL-1, REL-2
- open: CR-4, REL-3, REL-4, REL-5, GAP-1, GAP-2

| Row | Area | Status | Blocker | Residual |
|---|---|---|---|---|
| CR-1 | crash | **CLOSED** | Interim PS4 crash cause 1: 3 boot-required /app0 inputs missing (Boot.umap -> CS_Title_NewGame -> MediaPlaybackFailed logo) |  |
| CR-2 | crash | **CLOSED** | Interim crash cause 2: stale action-policy prepared_movies_manifest (1df0c144, 19/85 policy mismatch) instead of uniform720 |  |
| CR-3 | crash | **CLOSED** | Interim crash cause 3: MSYS-mangled shader default path in ELF (be81fbd2 'C:/Program Files/Git/app0/assets/shaders') |  |
| CR-4 | console | **OPEN** | Physical PS4 console boot/crash verification of the final package | no committed PASS verification artifact referencing the canonical artifact with console/hardware in path |
| REL-1 | release | **CLOSED** | Canonical artifact truth (PKG/ELF/eboot bytes+hashes, build-info, package-report, SHA256SUMS) |  |
| REL-2 | release | **CLOSED** | reproduce.sh build provenance: 40-hex repo_commit_at_build == canonical source commit |  |
| REL-3 | release | **OPEN** | Owner committed release evidence refreshed to canonical artifact (no stale be81fbd2 / split 50899a05 PASS artifacts) | committed owner evidence still pins stale bad-ELF/split artifact or lacks canonical evidence |
| REL-4 | release | **OPEN** | Live fresh-download verification of the published canonical PKG link (committed machine-readable PASS JSON referencing canonical PKG) | no committed PASS live/download verification JSON referencing the canonical PKG at audit time |
| REL-5 | release | **OPEN** | ps4-fake-pkg-v2.1 tag + owner p93 report/evidence on main refreshed to canonical artifact | release tag ps4-fake-pkg-v2.1 absent and/or reports/tasks/p93.md on origin/main does not cite the canonical artifact |
| GAP-1 | gap | **OPEN** | PS4 video decode hook unavailable (DG_VIDEO_ENABLE_OPENH264=OFF; null decode-hook factory) | non-crash console gap: boot/title does not hit the video decode hook path (agent-9 review); PS4 movie/cut-in playback not functional in this ELF |
| GAP-2 | gap | **OPEN** | p16 post-closure search rules absent from canonical source tree (search_native_rules.{h,cpp}, U10 CanAdvanceChallenge fix) | canonical source is missing p16 search-rule fix merged on agent-28/help-p16 @ b713d4ef |
