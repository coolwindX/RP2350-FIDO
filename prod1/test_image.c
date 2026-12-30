// Exercise the actual device verifier against signed XIP payloads off-device.
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include "signer_digest.h"
#include "validate.inc"
static uint32_t buf[0x40000];
int main(void) {
    uint8_t *p=(uint8_t*)buf;
    size_t n=fread(p,1,sizeof buf,stdin);
    size_t pos=0x138u+buf[(0x138+20)/4]+20u;
    assert(n>=pos+312+200 && validate_blocks(p,pos));
    p[5000]^=1;
    assert(!validate_blocks(p,pos));
    p[5000]^=1;
    p[pos+24]^=1;
    assert(!validate_blocks(p,pos));
    puts("On-device verifier logic: both signatures accepted, both tamper cases rejected.");
}
