"""Sanity checks for this board and the stock 8.4 partition layout. Does not read USB."""
import sys, struct, hashlib, re
from pathlib import Path
path = Path(sys.argv[1])
uf2 = (path/'pico_fido.uf2').read_bytes()
binary = (path/'pico_fido.bin').read_bytes()
linkmap = (path/'pico_fido.elf.map').read_text()
if not re.search(r'^FLASH\s+0x0*10000000\s+0x0*1000000\s', linkmap, re.M):
    raise ValueError('Unexpected flash size')
if not len(uf2) or len(uf2) % 512: raise ValueError('Bad UF2 length')
img=bytearray()
for i in range(0,len(uf2),512):
    a,b,flags,address,length,index,total,family=struct.unpack_from('<8I',uf2,i)
    if (a,b,struct.unpack_from('<I',uf2,i+508)[0])!=(0x0a324655,0x9e5d5157,0x0ab16f30):
        raise ValueError('Invalid block magic')
    data=uf2[i+32:i+32+length]
    if i==0 and (flags,address,length,index,total,family)==(0xa000,0x10ffff00,256,0,2,0xe48bff57):
        if data!=b'\xef'*256: raise ValueError('Unexpected RP2350 errata block')
        continue
    if (flags,address,length,index,total,family)!=(0x2000,0x10000000+len(img),256,len(img)//256,len(uf2)//512-1,0xe48bff59):
        raise ValueError('Unexpected UF2 layout or family')
    img.extend(data)
if len(img)>1024*1024 or not binary or img != binary.ljust(len(img),b'\x00'):
    raise ValueError('Payload mismatch or image larger than firmware partition')
print('OK: 16 MiB link map, RP2350 ARM-S, UF2 payload matches BIN,',len(img)//256,'application blocks')
print('SHA256',hashlib.sha256(uf2).hexdigest())
