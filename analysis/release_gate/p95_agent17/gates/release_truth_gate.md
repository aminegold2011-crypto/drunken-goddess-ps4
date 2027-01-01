# Wave-5 PS4 release truth gate report

- Generated (UTC): 2027-01-01T01:56:17Z
- Tree: `2c594d427ecd8ce812937b0572227aa940326d69` (dirty working tree)
- Sign-off doc: `docs/ps4/release_signoff.md` (sha256 `159693ab322f15ff3fa6571b83e141d89d787a3c4c1941cec834fd2db96a9696`)
- Verdict: **PENDING** (exit 3) - PENDING: 12 gate(s) documented PENDING, 0 verified PASS; truthful, not release-signed-off
- Release ready: no | verified PASS gates: 0/12 | truth errors: 0

## 12-gate sign-off truth check

| # | Gate | Doc status | Verified evidence | Result | Reasons |
| ---: | --- | --- | --- | --- | --- |
| 1 | `boot` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 2 | `gnm_firstlight` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 3 | `ui_2d` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 4 | `audio` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 5 | `video` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 6 | `pad` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 7 | `saves` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 8 | `telemetry_fatal` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 9 | `console_commands` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 10 | `cleanup` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 11 | `evidence_manifest` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |
| 12 | `evaluation` | PENDING | unverified | ok-pending | documented PENDING; no hardware run supplied |

## Verified run directory(s)

No evidence run directory supplied (truthfully PENDING; hardware evidence not verified).

## Hardware release sign-off record

Skipped: not required until all 12 gates claim PASS.

## Static device-marker coverage (source scan, NOT hardware evidence)

- runtime files scanned: 584 | probe files scanned: 5 | all full literals: True | all covered: True
- standalone `dg_ps4_probe` emits (not the release runtime ELF): audio.channels=full, audio.deviceErrors=full, audio.open=full, audio.running=full, audio.sampleRate=full, cleanup.pass=full, pad.pass=full, video.pass=full

| Requirement | Coverage | Locations |
| --- | --- | --- |
| milestone.process_start | full | `src/core/telemetry.cpp:100`, `src/core/telemetry.h:48`, `src/ps4_app/device_markers.cpp:398` |
| milestone.platform_ready | full | `src/core/telemetry.cpp:102`, `src/core/telemetry.h:48` |
| milestone.package_ready | full | `src/core/headless_host.h:32`, `src/core/telemetry.cpp:104` |
| milestone.title_ready | full | `src/core/headless_host.h:32`, `src/core/telemetry.cpp:106`, `src/gameplay/boot_sequence.cpp:1199` |
| milestone.interactive_ready | full | `src/core/headless_host.h:33`, `src/core/telemetry.cpp:108` |
| milestone.startup_complete | full | `src/core/telemetry.cpp:110`, `src/core/telemetry.h:48` |
| firstlight.pass | full | `src/render/ps4/ps4_firstlight_main.cpp:142` |
| firstlight.frame | full | `src/render/ps4/ps4_firstlight_main.cpp:119` |
| firstlight.rejected | full | `src/render/ps4/ps4_firstlight_main.cpp:120`, `src/render/ps4/ps4_firstlight_main.cpp:135`, `src/render/ps4/ps4_video_smoke_main.cpp:673` |
| ui_2d.pass | full | `src/ui/ps4/ps4_ui2d_main.cpp:315` |
| audio.open | full | `src/ps4_app/device_markers.cpp:99`, `src/ps4_app/device_markers.h:41` |
| audio.running | full | `src/ps4_app/device_markers.cpp:99`, `src/ps4_app/device_markers.h:41` |
| audio.sampleRate | full | `src/ps4_app/device_markers.h:41` |
| audio.channels | full | `src/ps4_app/device_markers.h:42` |
| audio.deviceErrors | full | `src/ps4_app/device_markers.h:42` |
| video.pass | full | `src/ps4_app/device_markers.h:76`, `src/render/ps4/ps4_video_smoke_main.cpp:1041` |
| pad.pass | full | `src/ps4_app/device_markers.h:61` |
| saves.pass | full | `src/ps4_app/device_markers.cpp:219`, `src/ps4_app/device_markers.h:94` |
| console_commands.pass | full | `src/ps4_app/device_markers.cpp:247`, `src/ps4_app/device_markers.h:111` |
| cleanup.pass | full | `src/ps4_app/device_markers.h:120` |

## Offline device workflow selftest

- rc=0 checks=116/116 ok=True

## Truthfulness errors

None.

## Advisories

None.
