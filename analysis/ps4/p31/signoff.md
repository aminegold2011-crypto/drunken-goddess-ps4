# PS4 device test release sign-off - run `p31-20261230`

- Host: `(not set)`
- Created: 2026-12-30T13:44:42Z
- Evaluated: 2026-12-30T13:45:58Z
- Startup profile: full-startup
- Overall: **PENDING**

| Item | Status | Evidence / notes |
| --- | --- | --- |
| `boot` | PENDING | no telemetry.log or klog.log evidence yet |
| `gnm_firstlight` | PENDING | no first-light log marker or capture yet (PSBC shaders + on-console run pending) |
| `ui_2d` | PENDING | no UI 2D device evidence yet (harness wiring pending) |
| `audio` | PENDING | no audio telemetry keys yet (device audio harness pending) |
| `video` | PENDING | no video device evidence yet (on-device decoder/VideoOut check pending) |
| `pad` | PENDING | no DS4 mapping evidence yet (input wiring/on-console check pending) |
| `saves` | PENDING | no save/load evidence yet (PS4 save path check pending) |
| `telemetry_fatal` | PENDING | no telemetry.log or klog.log evidence yet |
| `console_commands` | PENDING | no on-console CLI evidence yet (console run pending) |
| `cleanup` | PENDING | no cleanup record yet (run not executed on hardware) |
| Evidence manifest | OK | checked=3 sha256=8dc8e561a61d7d87c1ccfa9709f1d0fcc7f388d08e2c8cc8929d9af535b10776 |

Summary: pass=0 fail=0 pending=10 total=10.

Status is PASS only for subsystems with verified on-console evidence; PENDING items are not signed off.
Hardware items must be executed on a real PS4 test kit before release approval.
