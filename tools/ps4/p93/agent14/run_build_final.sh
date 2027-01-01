#!/usr/bin/env bash
# Exact command used by agent-14 for the fixed-ELF single-file v2.1 PKG build
# (final_out3).  Host paths are a14-local (C:/dgps4-a14/...); adapt paths when
# running on another RDP.  Requires the tree at work/p93/src_final to carry:
#   - origin/agent-51/help-p92@ef7b95f4 + the 5 p28 GNM source files (see the
#     p93 build to reproduce be81fbd2 / f5f288ed), plus
#   - a30.patch (extra_file_list / analysis/ + data/ staging) and
#     patch_buildinfo.py (extra_file_count from staging.extra_asset_file_count,
#     prepared_movies_manifest_sha256 from staged manifest).
#
# Inputs:
#   PS4_ELF=F5F288ED... (fixed clean-shader-dir ELF built from the same p92
#     tree with MSYS2_ARG_CONV_EXCL=* ; see build_elf_clean.sh)
#   PS4_BUNDLE_DIR=bundle_uniform720 (bundle-uniform720-v2, manifest e74af7a2...)
#   PS4_SHADER_DIR=shader_build/sb (7 .sb shaders, manifest 8cfd506e...)
#   PS4_PREPARED_MOVIES_MANIFEST=uniform720/prepared_movies_manifest.uniform720.json
#     (292,017 B sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f)
#   PS4_EXTRA_FILE_LIST=extra_files_313.tsv (313 HOST<TAB>STAGE_REL lines)
# Output (final_out3):
#   IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg  2,784,821,248 B
#   sha256 3cdf79617d25a2f960d1e42796fdcca5feacee533e43753ae51cc642956f98cf
#   elf f5f288ed... , eboot 09f24398... , oelf 1782b8aa...
set -uo pipefail
export PATH="/c/Program Files/LLVM/bin:/c/hostedtoolcache/windows/Python/3.12.10/x64:$PATH"
export PS4_PACKAGE_MODE=full
export PS4_PACKAGE_DRY_RUN=0
export PS4_BUNDLE_DIR="C:/dgps4-a14/work/p93/bundle_uniform720"
export PS4_ELF="C:/dgps4-a14/work/p93/fixed_elf_input/f5f288ed.elf"
export PS4_REFERENCE_DIR="C:/dgps4-a14/work/p93/ref_bundle_v2/analysis/bundle_v2"
export PS4_SHADER_DIR="C:/dgps4-a14/work/p93/shader_build/sb"
export PS4_PREPARED_MOVIES_MANIFEST="C:/dgps4-a14/work/p93/uniform720/prepared_movies_manifest.uniform720.json"
export PS4_EXTRA_FILE_LIST="C:/dgps4-a14/work/p93/extra_files_313.tsv"
export PS4_SPLIT_RELEASE=0
export PS4_OUT_DIR="C:/dgps4-a14/work/p93/final_out3"
export PS4_BUILD_ROOT="C:/dgps4-a14/work/p93/final_build3"
export PS4_PACKAGE_KEEP_EXTRACT=1
export OO_PS4_TOOLCHAIN="C:/dgps4-a14/work/p93/tools/OpenOrbis/PS4Toolchain"
export PS4_RENDER_PS4_GNM=ON
export PS4_CONTENT_ID="IV0000-DGOD00001_00-DRUNKENGODDESS00"
export PS4_TITLE_ID="DGOD00001"
export PS4_TITLE="Drunken Goddess Reflux"
export PS4_VERSION="1.00"
bash "C:/dgps4-a14/work/p93/src_final/scripts/ps4/ci/build-ps4-full-package.sh"
rc=$?
echo "BUILD_RC=$rc"
exit $rc
