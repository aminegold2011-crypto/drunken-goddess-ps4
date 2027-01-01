#!/usr/bin/env bash
set -u
B=/c/dgps4-a12/work/fix05_agent12/gnm_build
REPO=/c/dgps4-a12/work/fix05_p95_wt
mkdir -p "$B/shaders/spv" "$B/shaders/sb" "$B/opengnm-ps4"
cd "$REPO" || exit 9

python src/render/ps4/scripts/compile_shaders.py \
  --require-psbc --ps4-target base \
  --glslang /c/dgps4-a12/work/fix05_agent12/glslang/x/bin/glslang.exe \
  --psbc /c/dgps4-a12/work/fix05_agent12/psbc-dist/opengnm-psbc.exe \
  --spirv-out "C:/dgps4-a12/work/fix05_agent12/gnm_build/shaders/spv" \
  --sb-out "C:/dgps4-a12/work/fix05_agent12/gnm_build/shaders/sb" \
  > "$B/shader-compile.log" 2>&1
echo "SHADER_COMPILE=$?"

python scripts/ps4/opengnm/validate_sb.py \
  --sb-dir "C:/dgps4-a12/work/fix05_agent12/gnm_build/shaders/sb" \
  --target base \
  --manifest "C:/dgps4-a12/work/fix05_agent12/gnm_build/shader-manifest.json" \
  > "$B/shader-validate.log" 2>&1
echo "SHADER_VALIDATE=$?"

python scripts/ps4/opengnm/build_opengnm_ps4.py \
  --opengnm-dir "C:/dgps4-a12/work/fix05_agent12/psbc-work/opengnm" \
  --toolchain "C:/dgps4-a12/work/openorbis/OpenOrbis/PS4Toolchain" \
  --out-dir "C:/dgps4-a12/work/fix05_agent12/gnm_build/opengnm-ps4" \
  --cc "C:/Program Files/LLVM/bin/clang.exe" \
  --ar "C:/Program Files/LLVM/bin/llvm-ar.exe" \
  --jobs 8 \
  > "$B/opengnm-ps4-build.log" 2>&1
echo "OPENGNM_BUILD=$?"

ls -la "$B/opengnm-ps4/libopengnm.a" "$B/shaders/sb" 2>&1
tail -2 "$B/shader-compile.log"
tail -2 "$B/shader-validate.log"
tail -2 "$B/opengnm-ps4-build.log"
