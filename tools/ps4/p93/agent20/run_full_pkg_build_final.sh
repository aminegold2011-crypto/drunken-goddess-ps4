#!/usr/bin/env bash
# agent-20 p93 helper: final clean-worktree single-file PKG rebuild at the
# declared D:/dg30_p95_successor/out path (so create-fself SELF metadata and
# repo_commit_at_build are produced by the unmodified committed build script).
set -eo pipefail
ROOT=/c/dgps4-a20/work/succ
export OO_PS4_TOOLCHAIN='C:/dgps4-a20/work/p93/openorbis/OpenOrbis/PS4Toolchain'
export PYTHON='C:/hostedtoolcache/windows/Python/3.12.10/x64/python.exe'
export PS4_PACKAGE_MODE='full'
export PS4_PACKAGE_DRY_RUN='0'
export PS4_CONTENT_ID='IV0000-DGOD00001_00-DRUNKENGODDESS00'
export PS4_TITLE_ID='DGOD00001'
export PS4_TITLE='Drunken Goddess Reflux'
export PS4_VERSION='1.00'
export PS4_SPLIT_RELEASE='0'
export PS4_SPLIT_CHUNK_BYTES='1992294400'
export PS4_OUT_DIR='D:/dg30_p95_successor/out'
export PS4_BUILD_ROOT='D:/dg30_p95_successor/build'
export PS4_BUNDLE_DIR='C:/dgps4-a20/work/succ/bundle_ready'
export PS4_REFERENCE_DIR='C:/dgps4-a20/work/succ/tree/analysis/bundle_v2'
export PS4_SHADER_DIR='C:/dgps4-a20/work/succ/shaders'
export PS4_PREPARED_MOVIES_MANIFEST='C:/dgps4-a20/work/succ/tree/analysis/video/prepared_movies_manifest.json'
export PS4_EXTRA_FILE_LIST='C:/dgps4-a20/work/succ/extras_local.tsv'
export PS4_ELF='C:/dgps4-a20/work/succ/out/drunken_goddess.elf'
export PS4_PACKAGE_KEEP_EXTRACT='1'
export PS4_RENDER_PS4_GNM='ON'
export PYTHONUTF8=1
export DOTNET_ROLL_FORWARD='Major'
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1'
"$ROOT/tree/scripts/ps4/ci/build-ps4-full-package.sh"
echo PKG_BUILD_D2_SCRIPT_DONE
