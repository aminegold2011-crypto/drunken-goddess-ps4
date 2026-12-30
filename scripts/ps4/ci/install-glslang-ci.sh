#!/usr/bin/env bash
# Install or verify the pinned Khronos glslang Linux release used by CI to
# compile src/render/ps4/shaders/*.glsl to SPIR-V (and from there PSBC .sb).
#
# Defaults match .github/workflows/build-ps4.yml:
#   glslang 16.7.0, asset glslang-16.7.0-linux-x86_64-release.tar.gz
#   SHA-256 d0b5b4e5c49555481787cbe609dc1852e5b3c2c077d2ff2c1c1286f2d8697b9c
#   install root /opt/pacbrew/ps4/glslang-16.7.0
#
# Environment overrides:
#   GLSLANG_VERSION  release tag (default 16.7.0)
#   GLSLANG_SHA256   expected SHA-256 of the tarball
#   GLSLANG_URL      tarball URL
#   GLSLANG_TARBALL  optional local tarball (skips network; still verified)
#   GLSLANG_ROOT     install directory (marker placed inside it)
#
# GitHub Actions outputs (when GITHUB_OUTPUT is set):
#   reused=true|false, root=<install dir>
#
# The archive contains bin/glslang, bin/glslangValidator (symlink), include/
# and lib/; the CLI (bin/glslang) is what compile_shaders.py invokes.
set -euo pipefail

GLSLANG_VERSION="${GLSLANG_VERSION:-16.7.0}"
GLSLANG_SHA256="${GLSLANG_SHA256:-d0b5b4e5c49555481787cbe609dc1852e5b3c2c077d2ff2c1c1286f2d8697b9c}"
GLSLANG_ROOT="${GLSLANG_ROOT:-/opt/pacbrew/ps4/glslang-${GLSLANG_VERSION}}"
GLSLANG_URL="${GLSLANG_URL:-https://github.com/KhronosGroup/glslang/releases/download/${GLSLANG_VERSION}/glslang-${GLSLANG_VERSION}-linux-x86_64-release.tar.gz}"
GLSLANG_TARBALL="${GLSLANG_TARBALL:-}"
MARKER_NAME=".dgps4-glslang-ci"

log() { printf '[glslang-ci] %s\n' "$*"; }
die() {
    printf '[glslang-ci] ERROR: %s\n' "$*" >&2
    exit 1
}

sha256_of() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | awk '{print $1}'
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}'
    else
        die "neither sha256sum nor shasum is available"
    fi
}

marker_text() {
    printf 'glslang_version=%s\nglslang_sha256=%s\nglslang_source=%s\n' \
        "$GLSLANG_VERSION" "$GLSLANG_SHA256" "$GLSLANG_URL"
}

write_outputs() {
    if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
        {
            printf 'reused=%s\n' "$1"
            printf 'root=%s\n' "$GLSLANG_ROOT"
        } >> "$GITHUB_OUTPUT"
    fi
}

validate_tree() {
    local root
    root="$1"
    [[ -x "$root/bin/glslang" ]] || return 1
    [[ -x "$root/bin/glslangValidator" ]] || return 1
    "$root/bin/glslang" --version >/dev/null 2>&1 || return 1
    return 0
}

GLSLANG_ROOT="${GLSLANG_ROOT%/}"
[[ -n "$GLSLANG_ROOT" && "$GLSLANG_ROOT" != "/" ]] \
    || die "GLSLANG_ROOT must be a non-root directory (got '$GLSLANG_ROOT')"
[[ "$GLSLANG_SHA256" =~ ^[0-9a-f]{64}$ ]] \
    || die "GLSLANG_SHA256 must be 64 lowercase hex characters"

if [[ -f "$GLSLANG_ROOT/$MARKER_NAME" ]] \
    && [[ "$(cat "$GLSLANG_ROOT/$MARKER_NAME")" == "$(marker_text)" ]] \
    && validate_tree "$GLSLANG_ROOT"; then
    log "reusing verified glslang $GLSLANG_VERSION at $GLSLANG_ROOT (sha256 $GLSLANG_SHA256)"
    write_outputs "true"
    exit 0
fi

parent_dir="$(dirname "$GLSLANG_ROOT")"
mkdir -p "$parent_dir" 2>/dev/null \
    || die "cannot create $parent_dir (in CI chown $parent_dir to the runner user, or choose a writable GLSLANG_ROOT)"
staging_dir="$(mktemp -d "$parent_dir/.glslang-stage.XXXXXX")"
cleanup() { rm -rf "$staging_dir"; }
trap cleanup EXIT

archive="$staging_dir/glslang.tar.gz"
if [[ -n "$GLSLANG_TARBALL" ]]; then
    [[ -f "$GLSLANG_TARBALL" ]] || die "GLSLANG_TARBALL does not exist: $GLSLANG_TARBALL"
    log "using local tarball $GLSLANG_TARBALL"
    cp "$GLSLANG_TARBALL" "$archive"
else
    command -v curl >/dev/null 2>&1 \
        || die "curl is required to download glslang (install curl or set GLSLANG_TARBALL)"
    log "downloading $GLSLANG_URL"
    curl -fsSL --retry 3 --retry-delay 2 -o "$archive" "$GLSLANG_URL" \
        || die "failed to download $GLSLANG_URL"
fi

actual_sha="$(sha256_of "$archive")"
if [[ "$actual_sha" != "$GLSLANG_SHA256" ]]; then
    die "glslang tarball SHA-256 mismatch: expected $GLSLANG_SHA256, got $actual_sha"
fi
log "tarball sha256 verified: $actual_sha"

stage_root="$staging_dir/extract"
mkdir -p "$stage_root"
tar -xzf "$archive" -C "$stage_root" \
    || die "failed to extract glslang tarball"
chmod +x "$stage_root/bin/glslang" 2>/dev/null || true
# Some archive tools materialise the glslangValidator symlink as a plain copy;
# recreate the relative symlink when needed.
if [[ -e "$stage_root/bin/glslangValidator" && ! -L "$stage_root/bin/glslangValidator" ]]; then
    rm -f "$stage_root/bin/glslangValidator"
fi
if [[ ! -e "$stage_root/bin/glslangValidator" ]]; then
    ln -s glslang "$stage_root/bin/glslangValidator"
fi
validate_tree "$stage_root" || die "extracted glslang at $stage_root failed validation"
marker_text > "$stage_root/$MARKER_NAME"
version_output="$("$stage_root/bin/glslang" --version 2>&1 | head -n 2 | tr '\n' ';' || true)"
log "glslang CLI: $version_output"

rm -rf "$GLSLANG_ROOT"
mv "$stage_root" "$GLSLANG_ROOT"
log "installed glslang $GLSLANG_VERSION at $GLSLANG_ROOT"
write_outputs "false"
