// Bound to our SDK 2.3.1 flash layout. Check both P-256k1 signatures before provisioning.
#include "mbedtls/sha256.h"
#include "mbedtls/ecdsa.h"

static bool auth_bytes(const uint8_t *base, size_t size, const uint8_t *xy) {
    uint8_t h[32], point[65] = {4};
    memcpy(point + 1, xy, 64);
    if (mbedtls_sha256(xy,64,h,0) || memcmp(h,signer_digest,32) ||
        mbedtls_sha256(base,size,h,0) || memcmp(h,xy+132,32)) { return false; }
    mbedtls_ecp_group g;
    mbedtls_ecp_point q;
    mbedtls_mpi r,s;
    mbedtls_ecp_group_init(&g);
    mbedtls_ecp_point_init(&q);
    mbedtls_mpi_init(&r);
    mbedtls_mpi_init(&s);
    bool ok = mbedtls_ecp_group_load(&g,MBEDTLS_ECP_DP_SECP256K1)==0 &&
        mbedtls_ecp_point_read_binary(&g,&q,point,sizeof point)==0 &&
        mbedtls_ecp_check_pubkey(&g,&q)==0 &&
        mbedtls_mpi_read_binary(&r,xy+64,32)==0 &&
        mbedtls_mpi_read_binary(&s,xy+96,32)==0 &&
        mbedtls_ecdsa_verify(&g,h,32,&q,&r,&s)==0;
    mbedtls_mpi_free(&r);
    mbedtls_mpi_free(&s);
    mbedtls_ecp_point_free(&q);
    mbedtls_ecp_group_free(&g);
    return ok;
}

static bool validate_blocks(const uint8_t *flash, size_t pos) {
    if (pos < 4096 || pos > 0x100000-1024 || (pos & 3)) return false;
    const uint32_t *pt = (const uint32_t *)(uintptr_t)(flash+pos);
    const uint32_t *im = pt+78;
    if (pt[0]!=0xffffded3 || pt[1]!=0x03001c0a || pt[33]!=0x01002109 ||
        pt[76]!=312 || pt[77]!=0xab123579 || im[0]!=0xffffded3 ||
        (im[1]&0xff)!=0x42 || !auth_bytes(flash+pos,132,(const uint8_t *)(pt+34))) return false;
    bool rollback=false;
    for (size_t n=1;n<48;) {
        uint32_t tag=im[n];
        if (tag==0x02000448 && im[n+1]==0x80004 && im[n+2]==0x4e0001 && im[n+3]==0x51) rollback=true;
        if (tag==0x01002109) {
            const uint8_t *xy = (const uint8_t *)(im+n+1);
            return rollback && im[n+44]==0xab123579 &&
                (uint32_t)(pos+312+im[n+43])==0x138 &&
                auth_bytes(flash,(size_t)(xy-flash)-4,xy);
        }
        size_t count=(tag>>8)&((tag&0x80)?0xffff:0xff);
        if (!count) return false;
        n+=count;
    }
    return false;
}
