#!/usr/bin/env bash
# Expand into a new build directory. Caller keeps its own working directory.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
(cd "$repo/vendor" && sha256sum -c SHA256SUMS)
mkdir -- "${1:?Specify a new build directory}"
cd -- "$1"
tar -xzf "$repo/vendor/sources.tar.gz"
cp "$repo/board/rp2350_usb_rgb16.h" sdk231/src/boards/include/boards/
cp "$repo/board/pt.json" pico-fido/pico-keys-sdk/config/rp2350/
cp "$repo/tools/check_image.py" .
