// Host-only simulation of the SDK's OTP calls. No cryptography or hardware.
#include <assert.h>
#include <stdint.h>
#include <stdalign.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <setjmp.h>

typedef struct { const uint8_t *data; size_t len; } const_byte_array_t;
typedef struct { uint8_t *data; size_t len; } byte_array_t;
typedef struct { uint32_t flags; } otp_cmd_t;
#define CONST_BYTE_ARRAY(d,n) ((const_byte_array_t){d,n})
#define BYTE_ARRAY(d,n) ((byte_array_t){d,n})
#define OTP_CMD_ECC_BITS 0x20000
#define OTP_CMD_WRITE_BITS 0x10000
#define OTP_DATA_PAGE58_LOCK0_ROW 0xff4
#define OTP_DATA_PAGE58_LOCK1_ROW 0xff5
#define OTP_CRITICAL_SECURE_BOOT_ENABLE_BITS 1
#define BOOTROM_OK 0
#define BOOTROM_ERROR_INVALID_STATE (-12)
#define PICOKEYS_WRONG_DATA (-1)
static uint32_t rows[4096];
static uint16_t decoded[4096];
#define OTP_DATA_RAW_BASE ((uintptr_t)rows)
#define OTP_DATA_BASE ((uintptr_t)decoded)
static struct { uint32_t critical, sw_lock[64]; } hw;
#define otp_hw (&hw)
static jmp_buf stopped;
#define tight_loop_contents() longjmp(stopped,1)
static unsigned writes, fail_at;
static const unsigned sequence[] = {0xff5,0xe90,0xeb0,0xe80,0xea0};
static int rom_func_otp_access(uint8_t *data, uint16_t size, otp_cmd_t cmd) {
    uint32_t row = cmd.flags & 0xffff;
    assert(cmd.flags & OTP_CMD_WRITE_BITS);
    assert(writes < 5 && row == sequence[writes]);
    if (++writes == fail_at) return -12;
    bool ecc = (cmd.flags & OTP_CMD_ECC_BITS) != 0;
    assert(size == (row == 0xff5 ? 4 : ecc ? 32 : 64));
    for (unsigned i = 0; i < size; i += ecc ? 2 : 4, ++row) {
        uint32_t word = 0;
        memcpy(&word, data+i, ecc ? 2 : 4);
        assert(rows[row] == 0);
        rows[row] = word & 0xffffff;
        if (ecc) decoded[row] = word;
    }
    return 0;
}
// Test sentinels only. No key generation in this harness.
static int random_fill_buffer(byte_array_t a) { memset(a.data,0x4a,a.len); return 0; }
typedef int mbedtls_ecdsa_context;
#define MBEDTLS_ECP_MAX_BYTES 66
#define mbedtls_ecdsa_init(c) (*(c)=0)
#define mbedtls_ecdsa_genkey(c,g,r,x) (*(c)=0)
#define mbedtls_ecdsa_free(c) ((void)(c))
#define mbedtls_platform_zeroize(d,n) memset(d,0,n)
#define mbedtls_ecp_write_key_ext(c,n,d,l) (*(n)=32,memset(d,0xbc,32),0)
#define printf(...) ((void)0)
#include "otp_under_test.inc"

static bool boot(void) {
    const uint8_t *m = NULL, *d = NULL;
    if (setjmp(stopped)) return false;
    otp_platform_init(&m,&d);
    assert(m && d && *m == 0x4a && *d == 0xbc && hw.sw_lock[58] == 12);
    return true;
}
static void blank(void) {
    memset(rows,0,sizeof rows);
    memset(decoded,0,sizeof decoded);
    memset(&hw,0,sizeof hw);
    writes = fail_at = 0;
}
int main(void) {
    blank();
    assert(boot() && writes == 5 && rows[0xff5] == 0x3c3c3c);
    hw.sw_lock[58] = 0;
    assert(boot() && writes == 5);
    rows[0xea2] ^= 1;
    assert(!boot() && writes == 5);
    blank();
    hw.critical = 1;
    assert(!boot() && !writes);
    assert(otp_platform_enable_secure_boot(0,true) != 0 && !writes);
    for (unsigned row = 0; row < 4096; ++row) {
        if (row == 0xe80 || row == 0xe90) continue;
        assert(otp_write_data(row, CONST_BYTE_ARRAY(NULL,32)) != 0);
    }
    const unsigned occupied[] = {0xed0,0xef0,0xe80,0xebf,0xff4,0xff5};
    for (unsigned i=0;i<sizeof occupied/sizeof *occupied;i++) {
        blank();
        rows[occupied[i]]=1;
        assert(!boot() && !writes);
    }
    for (unsigned i=1;i<=5;i++) {
        blank();
        fail_at=i;
        assert(!boot() && writes==i);
    }
    puts("OTP control flow OK: new, repeat, secure, occupied, incomplete, five simulated write failures");
}
