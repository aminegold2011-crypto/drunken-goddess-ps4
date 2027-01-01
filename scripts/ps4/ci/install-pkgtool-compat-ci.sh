#!/usr/bin/env bash
# Install the libssl1.1 compatibility libraries required by OpenOrbis
# PkgTool.Core on Ubuntu 22.04+/24.04 (libssl3-only) CI runners.
#
# Why: OpenOrbis v0.5.4 Linux PkgTool.Core is a self-contained .NET Core 3.0
# application. Its OpenSSL crypto shim only dlopen()s libssl.so.1.1 /
# libcrypto.so.1.1 (the .NET Core 3.0 runtime predates OpenSSL 3/libssl3), so
# `pkg_build` fails on modern Ubuntu with "No usable version of libssl was
# found" unless a libssl1.1 is discoverable. This is the workaround documented
# in OpenOrbis-PS4-Toolchain issue #257: extract the Ubuntu 18.04 (bionic)
# libssl1.1 security-stable package into a private directory (never replacing
# the system libssl3) and pass that directory as LD_LIBRARY_PATH to
# build_pkg.py via PS4_COMPAT_LIBDIR.
#
# Environment:
#   LIBSSL11_DEB_URL   pinned .deb URL (default matches build-ps4.yml)
#   LIBSSL11_DEB_SHA256 pinned SHA-256 of the .deb
#   LIBSSL11_DEB       optional local .deb path (skips network; still verified)
#   LIBSSL11_ROOT      extraction root (default /opt/pacbrew/ps4/libssl1.1)
#
# Requires: curl (unless LIBSSL11_DEB is set), sha256sum, dpkg-deb (Linux).
set -euo pipefail

LIBSSL11_DEB_URL="${LIBSSL11_DEB_URL:-https://archive.ubuntu.com/ubuntu/pool/main/o/openssl/libssl1.1_1.1.0g-2ubuntu4_amd64.deb}"
LIBSSL11_DEB_SHA256="${LIBSSL11_DEB_SHA256:-82e424d50e144320319414a1964d3a980abde4bc39fc7d8c2885819328cb5cb4}"
LIBSSL11_DEB="${LIBSSL11_DEB:-}"
LIBSSL11_ROOT="${LIBSSL11_ROOT:-/opt/pacbrew/ps4/libssl1.1}"
LIBSSL11_ROOT="${LIBSSL11_ROOT%/}"

log() { printf '[pkgtool-compat] %s\n' "$*"; }
die() {
    printf '[pkgtool-compat] ERROR: %s\n' "$*" >&2
    exit 1
}

[[ -n "$LIBSSL11_ROOT" && "$LIBSSL11_ROOT" != "/" ]] \
    || die "LIBSSL11_ROOT must be a non-root directory (got '$LIBSSL11_ROOT')"
[[ "$LIBSSL11_DEB_SHA256" =~ ^[0-9a-f]{64}$ ]] \
    || die "LIBSSL11_DEB_SHA256 must be 64 lowercase hex chars"
for tool in sha256sum dpkg-deb; do
    command -v "$tool" >/dev/null 2>&1 \
        || die "required tool not found: $tool (run this script on Linux with dpkg-deb installed)"
done

libdir="$LIBSSL11_ROOT/usr/lib/x86_64-linux-gnu"
if [[ -s "$libdir/libssl.so.1.1" && -s "$libdir/libcrypto.so.1.1" ]]; then
    log "reusing $libdir"
    exit 0
fi

tmpdir="$(mktemp -d)"
cleanup() { rm -rf "$tmpdir"; }
trap cleanup EXIT

archive="$tmpdir/libssl1.1.deb"
if [[ -n "$LIBSSL11_DEB" ]]; then
    [[ -f "$LIBSSL11_DEB" ]] || die "LIBSSL11_DEB does not exist: $LIBSSL11_DEB"
    log "using local deb $LIBSSL11_DEB"
    cp "$LIBSSL11_DEB" "$archive"
else
    command -v curl >/dev/null 2>&1 || die "curl is required unless LIBSSL11_DEB is set"
    log "downloading $LIBSSL11_DEB_URL"
    curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 20 --max-time 120 \
        -o "$archive" "$LIBSSL11_DEB_URL" \
        || die "download failed for $LIBSSL11_DEB_URL"
fi

actual_sha="$(sha256sum "$archive" | awk '{print $1}')"
[[ "$actual_sha" == "$LIBSSL11_DEB_SHA256" ]] \
    || die "SHA-256 mismatch for libssl1.1 deb: expected $LIBSSL11_DEB_SHA256, got $actual_sha"
log "verified SHA-256 $actual_sha"

mkdir -p "$tmpdir/extract"
dpkg-deb -x "$archive" "$tmpdir/extract" \
    || die "dpkg-deb failed to extract $archive"
for name in libssl.so.1.1 libcrypto.so.1.1; do
    [[ -s "$tmpdir/extract/usr/lib/x86_64-linux-gnu/$name" ]] \
        || die "unexpected libssl1.1 deb layout: missing $name"
done

mkdir -p "$(dirname "$LIBSSL11_ROOT")"
rm -rf "$LIBSSL11_ROOT"
mv "$tmpdir/extract" "$LIBSSL11_ROOT"
rm -rf "$tmpdir"
trap - EXIT

for name in libssl.so.1.1 libcrypto.so.1.1; do
    [[ -s "$libdir/$name" ]] || die "post-install check failed: missing $libdir/$name"
done
log "installed libssl.so.1.1 + libcrypto.so.1.1 into $libdir"
log "set PS4_COMPAT_LIBDIR=$libdir for scripts/ps4/ci/build-ps4-runtime.sh"
