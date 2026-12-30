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
#define OTP_DATA_CRIT1_ROW 0x40
#define OTP_DATA_PAGE1_LOCK0_ROW 0xf82
#define OTP_DATA_PAGE1_LOCK1_ROW 0xf83
#define OTP_DATA_PAGE2_LOCK0_ROW 0xf84
#define OTP_DATA_PAGE2_LOCK1_ROW 0xf85
#define OTP_CRITICAL_GLITCH_DETECTOR_ENABLE_BITS 0x10
#define OTP_CRITICAL_GLITCH_DETECTOR_SENS_BITS 0x60
#define GLITCH_DETECTOR_SENSITIVITY_DEFAULT_VALUE_NO 0xdeu
#define GLITCH_DETECTOR_SENSITIVITY_DEFAULT_LSB 24
#define GLITCH_DETECTOR_ARM_VALUE_YES 0
#define GLITCH_DETECTOR_DISARM_VALUE_NO 0
static struct { uint32_t arm, disarm, sensitivity, lock, trig_status; } gd;
#define glitch_detector_hw (&gd)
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
    gd.arm=0x5bad;
    assert(boot() && gd.sensitivity == 0xde0000ffu && gd.arm == 0 && gd.lock == 1);
    gd.trig_status=1;
    assert(!boot());
    gd.trig_status=0;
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
    memset(&gd,0,sizeof gd);
    hw.critical=0x75;
    assert(boot() && gd.sensitivity==0 && gd.lock==1);
    for (int i=0; i<8; ++i) rows[0x40+i]=0x75;
    assert(!otp_platform_is_secure_boot_locked());
    rows[0xf83]=rows[0xf85]=0x141414;
    assert(otp_platform_is_secure_boot_locked());
    for (int i=0; i<8; ++i) {
        rows[0x40+i]^=4;
        assert(!otp_platform_is_secure_boot_locked());
        rows[0x40+i]^=4;
    }
    rows[0x4d]=1;
    assert(!otp_platform_is_secure_boot_locked());
    rows[0xea0]^=1;
    assert(!boot());
    puts("Read-only OTP tests OK: blank, OTP01, staged, secure, wrong/invalid slot, incomplete");
}
