# fix12b helper agent-42 evidence

Independent verification of owner branch `agent-13/fix12b` @
`40c8da8bf3f1548e02076b4cd139afc46f1b2d5f` for the F3/F4/F5 battle session
lifecycle slice, plus the original-exe review of `BCS_GrowthScreenWidget`
`IsLevelUpOnly` / `ShowLevelUp` / `ShowGrowthScreen`.

- `owner_head_build_and_dup_test.json` — critical build break on pushed owner
  head (duplicate `DG_TEST`), compile reproduction, post-fix build/test/trace
  reproduction, fresh helper verification results, and the `IsLevelUpOnly`
  original-exe analysis (addresses, instructions, widget lookup semantics).
- `dup_guard_repo.json` / `dup_guard_owner_head.json` — output of
  `tools/gameplay/check_duplicate_dg_tests.py` on the fixed working tree
  (PASS) and on the unmodified owner-head copy (FAIL, 1 duplicate).
- `owner_head_dup_repro.txt` — GCC 14.2 compile error log (`-fsyntax-only`)
  for the unmodified `40c8da8b` copy of
  `tests/gameplay/test_story_script_runner.cpp`.

Reproduction (from `C:\dgps4-a42`, Linux CI uses the same paths relative to
repo root):

```powershell
# 1. Duplicate DG_TEST guard on the fixed tree
python repo\tools\gameplay\check_duplicate_dg_tests.py

# 2. Reproduce the owner-head compile error without touching the tree
git -C repo show 40c8da8b:tests/gameplay/test_story_script_runner.cpp |
  Set-Content work\owner_head_test_story_script_runner.cpp
# (the saved copy has the same two DG_TEST definitions at blob lines 559/604)
# compile with the Ninja flags for dg_gameplay_session_tests minus -o/-MD/-MF
# and -fsyntax-only, see report for the full argument list.

# 3. Build and verify the fixed tree
cmake --build work\build_a42b --config Release
ctest --test-dir work\build_a42b --output-on-failure -j 4
work\build_a42b\bin\dg_gameplay_session_tests.exe
work\build_a42b\bin\dg_gameplay_session_trace.exe full_round
```

Original-exe evidence (exe SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B):

```powershell
& "C:\Program Files\LLVM\bin\llvm-objdump.exe" -d --x86-asm-syntax=intel `
  --start-address=0x144d890b0 --stop-address=0x144d893ff `
  "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
& "C:\Program Files\LLVM\bin\llvm-objdump.exe" -d --x86-asm-syntax=intel `
  --start-address=0x144d86f30 --stop-address=0x144d87285 `
  "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
```

Raw disassembly stays outside the repo (`work/dis_showlevelup.txt`,
`work/dis_showgrowthscreen.txt`, `work/a42_dis_61c90.txt`,
`work/a42_dis_61f60.txt`) because it is derived from the original executable;
only addresses/instruction excerpts and conclusions are committed here.
