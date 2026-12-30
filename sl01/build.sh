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
patch --batch --fuzz=0 -d "$sdk/src" -p1 < "$here/board.patch"
sed -i '/    project(pico_fido C CXX ASM)/a\    add_compile_options("-ffile-prefix-map=${CMAKE_CURRENT_SOURCE_DIR}/=pico-fido/")' pico-fido/CMakeLists.txt
python3 "$here/signer.py" "$sdk/src/otp/signer_digest.h"
export PICO_SDK_PATH="$PWD/sdk231"
cmake -S pico-fido -B build -G Ninja -DPICO_BOARD=rp2350_usb_rgb16 \
    -DPICO_SDK_PATH="$PICO_SDK_PATH" -DCMAKE_BUILD_TYPE=Release -DSECURE_BOOT_PKEY= \
    -Dpicotool_DIR="${picotool_DIR:-$(dirname "$(realpath "$(command -v picotool)")")}" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
cmake --build build --parallel "${JOBS:-3}" --target pico_fido
python3 check_image.py build
arm-none-eabi-nm build/pico_fido.elf > symbols.txt
grep -q 'otp_rp2350.c.o' build/pico_fido.elf.map
grep -q ' T otp_platform_init$' symbols.txt
if grep -Eq 'cmd_secure|otp_enable_secure_boot|otp_platform_enable_secure_boot|otp_migrate_key|rom_explicit_buy' symbols.txt ||
   grep -Eq 'OTP_CMD_WRITE_BITS|rom_func_otp_access|otp_write_data|otp_chaff' "$sdk/src/otp/otp_rp2350.c" ||
   grep -q 'otp_rp2040.c.o' build/pico_fido.elf.map; then
    echo "Unexpected OTP or boot path" >&2
    exit 1
fi
sha256sum build/pico_fido.bin
