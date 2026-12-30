// ROLE 0: recovery (no application OTP writes), 1: sealed upgrade, 2: factory.
#include "role.h"
#include "pico/bootrom.h"
#include "boot/picoboot_constants.h"
#include <stdalign.h>

static bool matches(uint32_t start, unsigned count, uint32_t value) {
    for (unsigned i=0;i<count;++i) if (read_raw(start+i)!=value) return false;
    return true;
}
static void require_policy(bool ok) {
    if (!ok) { for (;;) { tight_loop_contents(); } }
}
#if ROLE != 0
#include "validate.inc"
extern char __flash_binary_end;
static bool authentic(void) {
    return validate_blocks((const uint8_t *)0x10000000u,(uintptr_t)&__flash_binary_end-0x10000000u);
}
static void program(uint16_t row, unsigned count, uint32_t before, uint32_t after) {
    bool allowed=false;
#if ROLE == 1
    allowed=row==0x48 && count==3 && before==0x800 && after==0xa00;
#elif ROLE == 2
    allowed=(row==0x4b && count==3 && !before && after==0xe01) ||
        (row==0x48 && count==3 && !before && after==0x200) ||
        ((row==0xf83 || row==0xf85) && count==1 && before==0x040404 && after==0x141414) ||
        (row==0x40 && count==8 && !before && after==0x75);
#endif
    require_policy(allowed && matches(row,count,before));
    uint32_t raw[8];
    for (unsigned i=0;i<count;++i) raw[i]=after;
    otp_cmd_t cmd={.flags=row|OTP_CMD_WRITE_BITS};
    require_policy(rom_func_otp_access((uint8_t *)raw,4*count,cmd)==BOOTROM_OK &&
                   matches(row,count,after));
}
static void restart_once(void) {
    rom_reboot(REBOOT2_FLAG_REBOOT_TYPE_NORMAL,100,0,0);
    for (;;) { tight_loop_contents(); }
}
#endif

#if ROLE == 2
#include "init_keys.inc"
static void factory_once(void) {
    require_policy(matches(0x40,20,0) && matches(0x80,64,0) &&
        matches(0xf82,1,0) && matches(0xf84,1,0) &&
        matches(0xf83,1,0x040404) && matches(0xf85,1,0x040404) &&
        matches(0xff4,2,0) && matches(0xe80,64,0) && matches(0xec0,64,0));
    require_policy(fresh_board() && authentic() && arm_detectors());
    fresh_keys();
    alignas(4) uint8_t digest[32];
    memcpy(digest,signer_digest,sizeof digest);
    otp_cmd_t cmd={.flags=0x80u|OTP_CMD_WRITE_BITS|OTP_CMD_ECC_BITS};
    require_policy(rom_func_otp_access(digest,32,cmd)==BOOTROM_OK &&
        memcmp(read_ecc(0x80),signer_digest,32)==0);
    program(0x4b,3,0,0xe01);
    program(0x48,3,0,0x200);
    program(0xf85,1,0x040404,0x141414);
    program(0xf83,1,0x040404,0x141414);
    require_policy(authentic());
    program(0x40,8,0,0x75);
    restart_once();
}
#endif

void otp_platform_init(const uint8_t **key1, const uint8_t **key2) {
#if ROLE == 2
    if (!otp_platform_is_secure_boot_enabled(NULL)) { factory_once(); }
#endif
    require_policy(otp_platform_is_secure_boot_locked() && matches(0x90,48,0) &&
        matches(0x4e,3,1) && matches(0x51,3,0) &&
        matches(0xff4,1,0) && matches(0xff5,1,0x3c3c3c) &&
        slot_ready(MKEK_ROW) && slot_ready(DEVK_ROW) && arm_detectors());
    otp_hw->sw_lock[58]=12;
#if ROLE == 1
    if (matches(0x48,3,0x800)) {
        require_policy(authentic());
        program(0x48,3,0x800,0xa00);
        restart_once();
    }
#endif
    require_policy(matches(0x48,3,0xa00)
#if ROLE == 0
        || matches(0x48,3,0x800)
#endif
    );
    *key1=read_ecc(MKEK_ROW);
    *key2=read_ecc(DEVK_ROW);
}
