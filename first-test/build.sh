#!/usr/bin/env bash
# Linux. Build in an isolated copy. Signing is a separate step.
set -euo pipefail
unset RP2350_SIGNING_KEY_BASE64 ANDROID_KEYSTORE_BASE64 ANDROID_KEYSTORE_PASSWORD ANDROID_KEY_PASSWORD WINDOWS_CERT_BASE64 WINDOWS_CERT_PASSWORD GH_TOKEN
here=$(cd "$(dirname "$0")" && pwd)
archive="$here/../RP2350-USB-Codex.zip"
echo "2a4ced7b2d5a113ba807d37e01666045f8a185d037fc71c50ca6d36e13b79702  $archive" | sha256sum -c -
mkdir "$1"
cd "$1"
export GIT_CEILING_DIRECTORIES="$PWD" SOURCE_DATE_EPOCH=1798588800
unzip -q "$archive"
sha256sum -c MANIFEST.sha256
tar -xzf source.tar.gz
sdk=pico-fido/pico-keys-sdk
# Use the existing NULL-key backend for both the RP2350 and Linux smoke test.
# Keep the hardware board, flash layout and USB configuration intact.
sed -i 's@/otp/otp_rp2350.c@/otp/otp_rp2040.c@g; s@/otp/otp_linux.c@/otp/otp_rp2040.c@g' "$sdk/picokeys_sdk_import.cmake"
sed -i 's/^#if defined(PICO_RP2350) || defined(ESP_PLATFORM)$/#if defined(ESP_PLATFORM)/' "$sdk/src/rescue.c"
# Stop before storage initialization if this test image ever boots on a secured unit.
sed -i '/^#include "hardware\/structs\/ioqspi.h"/a\#include "hardware/structs/otp.h"' "$sdk/src/main.c"
sed -i '/^int main(void) {/a\#if defined(PICO_RP2350) \&\& PICO_RP2350\n    if (otp_hw->critical \& OTP_CRITICAL_SECURE_BOOT_ENABLE_BITS) {\n        for (;;) { tight_loop_contents(); }\n    }\n#endif' "$sdk/src/main.c"
sed -i 's/htonl(INADDR_ANY)/htonl(INADDR_LOOPBACK)/; s/0.0.0.0:%u/127.0.0.1:%u/' "$sdk/src/usb/emulation/emulation.c"
sed -i '/    project(pico_fido C CXX ASM)/a\    add_compile_options("-ffile-prefix-map=${CMAKE_CURRENT_SOURCE_DIR}/=pico-fido/")' pico-fido/CMakeLists.txt
export PICO_SDK_PATH="$PWD/sdk231"
cmake -S pico-fido -B build -G Ninja -DPICO_BOARD=rp2350_usb_rgb16 \
    -DPICO_SDK_PATH="$PICO_SDK_PATH" -DCMAKE_BUILD_TYPE=Release -DSECURE_BOOT_PKEY= \
    -Dpicotool_DIR="${picotool_DIR:-$(dirname "$(realpath "$(command -v picotool)")")}" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
cmake --build build --parallel "${JOBS:-3}" --target pico_fido
python3 check_image.py build
arm-none-eabi-nm build/pico_fido.elf > symbols.txt
grep -q 'otp_rp2040.c.o' build/pico_fido.elf.map
grep -q 'otp_hw->critical' "$sdk/src/main.c"
if grep -Eq 'otp_rp2350.c.o|otp_write_data|otp_migrate_chaff|otp_lock_page|rom_func_otp_access|cmd_secure' symbols.txt build/pico_fido.elf.map; then
    echo "Unexpected OTP backend or secure command" >&2
    exit 1
fi
