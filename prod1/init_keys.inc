// Factory only. Caller has checked that the complete key and lock rows are blank.
#include "hardware/flash.h"
#include "random.h"
#include "mbedtls/platform_util.h"
static bool fresh_board(void) {
    if (rp2350_rom_version()!=4 || read_ecc(OTP_DATA_NUM_GPIOS_ROW)[0]!=30) return false;
    uint8_t cmd[4]={0x9f,0,0,0}, id[4];
    flash_do_cmd(cmd,id,sizeof cmd);
    if (id[3]!=0x18) return false;
    const volatile uint32_t *p=(const volatile uint32_t *)0x10100000u;
    for (unsigned i=0;i<0x300000/4;i++) if (p[i]!=0xffffffffu) return false;
    return true;
}

static bool store_secret(uint16_t start, uint8_t *secret) {
    if ((start!=DEVK_ROW && start!=MKEK_ROW) || !matches(start,16,0) ||
        !matches(start+32,16,0)) return false;
    uint8_t nz=0;
    for (unsigned i=0;i<32;i++) nz|=secret[i];
    otp_cmd_t cmd={.flags=start|OTP_CMD_ECC_BITS|OTP_CMD_WRITE_BITS};
    if (!nz || rom_func_otp_access(secret,32,cmd)!=BOOTROM_OK ||
        memcmp(read_ecc(start),secret,32)) return false;
    uint32_t complement[16];
    for (unsigned i=0;i<16;i++) complement[i]=read_raw(start+i)^0xffffffu;
    cmd.flags=(start+32u)|OTP_CMD_WRITE_BITS;
    bool ok=rom_func_otp_access((uint8_t *)complement,sizeof complement,cmd)==BOOTROM_OK;
    mbedtls_platform_zeroize(complement,sizeof complement);
    return ok && slot_ready(start);
}
static void fresh_keys(void) {
    uint32_t lock=0x3c3c3c;
    otp_cmd_t cmd={.flags=OTP_DATA_PAGE58_LOCK1_ROW|OTP_CMD_WRITE_BITS};
    require_policy(rom_func_otp_access((uint8_t *)&lock,4,cmd)==BOOTROM_OK &&
                   read_raw(OTP_DATA_PAGE58_LOCK1_ROW)==0x3c3c3c);
    otp_hw->sw_lock[58]=12;
    alignas(4) uint8_t mkek[32]={0}, devk[MBEDTLS_ECP_MAX_BYTES]={0};
    mbedtls_ecdsa_context ctx;
    mbedtls_ecdsa_init(&ctx);
    size_t len=0;
    bool ok = random_fill_buffer(BYTE_ARRAY(mkek,32))==0 &&
        mbedtls_ecdsa_genkey(&ctx,MBEDTLS_ECP_DP_SECP256K1,random_fill_iterator,NULL)==0 &&
        mbedtls_ecp_write_key_ext(&ctx,&len,devk,sizeof devk)==0 && len==32 &&
        memcmp(mkek,devk,32)!=0 && store_secret(MKEK_ROW,mkek) && store_secret(DEVK_ROW,devk);
    mbedtls_ecdsa_free(&ctx);
    mbedtls_platform_zeroize(mkek,sizeof mkek);
    mbedtls_platform_zeroize(devk,sizeof devk);
    require_policy(ok);
}
