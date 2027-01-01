#!/usr/bin/env bash
# agent-12 fix10 helper: rebuild pinned OpenGNM deps (psbc + libopengnm.a for Orbis)
set -u
ROOT=/c/dgps4-a12
WORK=$ROOT/work/gnm_deps
REPO=$ROOT/repo
TC=C:/dgps4-a12/work/openorbis/OpenOrbis/PS4Toolchain
mkdir -p "$WORK"
cd "$ROOT/repo" || exit 1
python -m pip install --quiet pyyaml mako 2>&1 | tail -2
echo "pip=$?"
python "$REPO/scripts/ps4/opengnm/build_psbc.py" \
  --work-dir "C:/dgps4-a12/work/gnm_deps/psbc-work" \
  --out-dir "C:/dgps4-a12/work/gnm_deps/psbc-dist" \
  --jobs 8 --cc gcc --cxx g++ --ld g++ --ar ar > "$WORK/psbc-build.log" 2>&1
echo "psbc=$?"
tail -3 "$WORK/psbc-build.log"
python "$REPO/scripts/ps4/opengnm/build_opengnm_ps4.py" \
  --opengnm-dir "C:/dgps4-a12/work/gnm_deps/psbc-work/opengnm" \
  --toolchain "$TC" \
  --out-dir "C:/dgps4-a12/work/gnm_deps/opengnm-ps4" \
  --cc "C:/Program Files/LLVM/bin/clang.exe" \
  --ar "C:/Program Files/LLVM/bin/llvm-ar.exe" \
  --jobs 8 > "$WORK/opengnm-ps4-build.log" 2>&1
echo "opengnm=$?"
tail -3 "$WORK/opengnm-ps4-build.log"
ls -la "$WORK/psbc-dist" "$WORK/opengnm-ps4" 2>&1
