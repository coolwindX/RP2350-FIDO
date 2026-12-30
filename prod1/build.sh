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
cp "$here"/{policy.inc,validate.inc,init_keys.inc} "$sdk/src/otp/"
sed -i '/^void otp_platform_init(/,$d' "$sdk/src/otp/otp_rp2350.c"
echo '#include "policy.inc"' >> "$sdk/src/otp/otp_rp2350.c"
sed -i 's/resp->versionBuild = 3;.*/resp->versionBuild = 4;/' "$sdk/src/usb/hid/hid.c"
python3 "$here/signer.py" "$sdk/src/otp/signer_digest.h"
export PICO_SDK_PATH="$PWD/sdk231"
printf '#define ROLE 0\n' > "$sdk/src/otp/role.h"
cmake -S pico-fido -B build -G Ninja -DPICO_BOARD=rp2350_usb_rgb16 \
    -DPICO_SDK_PATH="$PICO_SDK_PATH" -DCMAKE_BUILD_TYPE=Release -DSECURE_BOOT_PKEY= \
    -Dpicotool_DIR="${picotool_DIR:-$(dirname "$(realpath "$(command -v picotool)")")}" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
for role in 0 1 2; do
    printf '#define ROLE %d\n' "$role" > "$sdk/src/otp/role.h"
    cmake --build build --parallel "${JOBS:-3}" --target pico_fido
    python3 check_image.py build
    arm-none-eabi-nm build/pico_fido.elf > symbols.txt
    grep -q ' T otp_platform_init$' symbols.txt
    if grep -Eq 'cmd_secure|otp_enable_secure_boot|otp_platform_enable_secure_boot|otp_migrate_key|rom_explicit_buy' symbols.txt; then exit 1; fi
    mkdir "role$role"
    cp build/pico_fido.{bin,elf.map} symbols.txt "role$role/"
    sha256sum "role$role/pico_fido.bin"
done
