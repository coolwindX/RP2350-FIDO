// CPU-only harness. No ROM programming API is linked.
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <setjmp.h>
#define OTP_DATA_PAGE58_LOCK0_ROW 0xff4
#define OTP_DATA_PAGE58_LOCK1_ROW 0xff5
#define OTP_DATA_BOOT_FLAGS1_ROW 0x4b
#define OTP_DATA_BOOT_FLAGS1_R1_ROW 0x4c
#define OTP_DATA_BOOT_FLAGS1_R2_ROW 0x4d
#define OTP_DATA_BOOTKEY0_0_ROW 0x80
#define OTP_CRITICAL_SECURE_BOOT_ENABLE_BITS 1
#define PICOKEYS_WRONG_DATA (-1)
static uint32_t rows[4096];
static uint16_t decoded[4096];
#define OTP_DATA_RAW_BASE ((uintptr_t)rows)
#define OTP_DATA_BASE ((uintptr_t)decoded)
static struct { uint32_t critical, sw_lock[64]; } hw;
#define otp_hw (&hw)
static jmp_buf stopped;
#define tight_loop_contents() longjmp(stopped,1)
#include "signer_digest.h"
#include "otp_under_test.inc"
static bool boot(void) {
    const uint8_t *m = NULL, *d = NULL;
    if (setjmp(stopped)) return false;
    otp_platform_init(&m,&d);
    assert(m == (const uint8_t*)&decoded[0xe90]);
    assert(d == (const uint8_t*)&decoded[0xe80]);
    assert(hw.sw_lock[58] == 12);
    return true;
}
int main(void) {
    uint8_t slot;
    assert(!boot());
    rows[0xff5] = 0x3c3c3c;
    assert(!boot());
    for (int i=0; i<32; ++i) {
        rows[0xe80+i] = i+1;
        rows[0xea0+i] = (i+1)^0xffffff;
    }
    assert(!boot() && !otp_platform_is_secure_boot_enabled(&slot) && slot == 255);
    memcpy(&decoded[0x80],signer_digest,32);
    rows[0x4b]=rows[0x4c]=rows[0x4d]=1;
    assert(!boot() && !otp_platform_is_secure_boot_enabled(&slot) && slot == 255);
    hw.critical=1;
    assert(boot() && otp_platform_is_secure_boot_enabled(&slot) && slot==0);
    assert(!otp_platform_is_secure_boot_locked());
    assert(otp_platform_enable_secure_boot(0,true) != 0);
    decoded[0x80]^=1;
    assert(!boot() && otp_platform_is_secure_boot_enabled(&slot) && slot == 255);
    decoded[0x80]^=1;
    rows[0x4b]=rows[0x4c]=0x101;
    assert(!boot() && otp_platform_is_secure_boot_enabled(&slot) && slot == 255);
    rows[0x4b]=rows[0x4c]=rows[0x4d]=3;
    assert(!boot()); // No additional trusted key.
    rows[0x4b]=rows[0x4c]=rows[0x4d]=0xe01;
    assert(boot()); // Unused key slots invalidated.
    rows[0xff4]=1;
    assert(!boot());
    rows[0xff4]=0;
    rows[0xff5]=0x3c3c00;
    assert(!boot());
    rows[0xff5]=0x3c3c3c;
    assert(boot());
    rows[0xea0]^=1;
    assert(!boot());
    puts("Read-only OTP tests OK: blank, OTP01, staged, secure, wrong/invalid slot, incomplete");
}
