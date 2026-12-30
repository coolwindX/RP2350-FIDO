#!/usr/bin/env bash
# Standalone OTP control-flow checks, followed by the SDK Linux simulator.
set -euo pipefail
unset RP2350_SIGNING_KEY_BASE64 GH_TOKEN PICO_SDK_PATH ANDROID_KEYSTORE_BASE64 WINDOWS_CERT_BASE64
here=$(cd "$(dirname "$0")" && pwd)
cd "$1"
export GIT_CEILING_DIRECTORIES="$PWD"
sdk=pico-fido/pico-keys-sdk
sed '/^#include/d' "$sdk/src/otp/otp_rp2350.c" > otp_under_test.inc
cc -std=c11 -O2 -Wall -Werror -I. -I"$sdk/src/otp" "$here/test_otp.c" -o test_otp
./test_otp
# Keep mock OTP values and the loopback transport in the Linux-only copy.
if [[ ! -d host-src ]]; then
    cp -a pico-fido host-src
    sed -i 's@/otp/otp_linux.c@/otp/otp_emulation.c@g' host-src/pico-keys-sdk/picokeys_sdk_import.cmake
    sed -i 's/htonl(INADDR_ANY)/htonl(INADDR_LOOPBACK)/; s/0.0.0.0:%u/127.0.0.1:%u/' host-src/pico-keys-sdk/src/usb/emulation/emulation.c
fi
cmake -S host-src -B host -G Ninja -DENABLE_EMULATION=1 -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_FLAGS="-Wno-error=inline -D__FOR_CI"
cmake --build host --target pico_fido --parallel "${JOBS:-3}"
timeout 30 python3 "$here/smoke.py" host/pico_fido "${@:2}"
