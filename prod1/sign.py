"""Offline signing only. Sign the partition table first and then the complete ARM image."""
import json, struct
import base64
import hashlib
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import sys
import tempfile

from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, utils

ROLES=("Recovery","Upgrade","Factory")
BASELINE="ea14e5f2d98e653576a686e120d86e309e6d2facf364a8f66d2a256c7a629d97"
ENV = {k: os.environ[k] for k in ("PATH", "LD_LIBRARY_PATH") if k in os.environ}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run(*args, fds=()):
    return subprocess.run(args, env=ENV, check=True, text=True, pass_fds=fds,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def layout(path):
    meta = run("picotool", "info", "-a", path)
    table = re.split(r"block type:\s+partition table", meta, 1)[1]
    return table.split("load map entry", 1)[0].split()


def sha(data):
    return hashlib.sha256(data).digest()


def verify(path, public, pos, baseline, role):
    info = run('picotool','info','-a',path)
    require('incorrect' not in info and 'rp2350_usb_rgb16' in info, 'Invalid metadata')
    require(layout(path)==layout(baseline),'Layout changed')
    parts=re.split(r'Metadata Block \d+',info)[1:]
    require(len(parts)==4,'Unexpected block loop')
    xy=public.public_bytes(ser.Encoding.X962,ser.PublicFormat.UncompressedPoint)[1:]
    blob=path.read_bytes()
    payload=b''.join(blob[i+32:i+288] for i in range(512,len(blob),512))
    require(payload.count(xy)==2 and payload.count(sha(xy))==(2 if role==2 else 1), 'Signer mismatch')
    require(payload[0x13c]==0x7e and payload[pos-16]==0x7e, 'Missing E13 workaround')
    require(struct.unpack_from('<I',payload,pos-8)[0]==20,'Broken PT link')
    for i,(kind,b) in enumerate(zip(['partition table','image def'],parts[2:])):
        def field(key):
            vals=re.findall(r'^\s*'+key+r':[ \t]*([^\n]+)',b,re.M)
            require(len(vals)==1,'Missing '+key)
            return vals[0].strip()
        require(field('block type')==kind and field('hash')=='verified' and
                field('signature')=='verified','Bad '+kind)
        require(bytes.fromhex(field('public key'))==xy, 'Wrong public key')
        off=pos+312*i
        require(int(field('address'),16)==0x10000000+off,'Block address')
        require(int(field('next block address'),16)==0x10000000+(0x138 if i else pos+312),'Next block')
        end=payload.index(xy,off)-4
        require((i or end==pos+132) and payload[end:end+4]==bytes.fromhex('09210001'),'Signature item')
        h=sha(payload[0 if i else pos:end])
        require(h==bytes.fromhex(field('hash value')),'Independent hash mismatch')
        sig=bytes.fromhex(field('signature value'))
        require(len(sig)==64,'Signature length')
        der=utils.encode_dss_signature(int.from_bytes(sig[:32],'big'),int.from_bytes(sig[32:],'big'))
        public.verify(der,h,ec.ECDSA(utils.Prehashed(hashes.SHA256())))
        if i:
            require(field('extra security')=='enabled' and field('version')=='8.4' and
                    field('rollback version')=='1' and
                    [int(r,16) for r in field('rollback rows').split()]==[0x4e,0x51],'Rollback metadata')
            require(struct.pack('<4I',0x02000448,0x80004,0x4e0001,0x51) in payload[off:end],
                    'Rollback words')
    require(bytes.fromhex('89fb94b706c936739b7e30526d968145') in payload, 'AAGUID')
    return blob


def main(root,output,baseline):
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    require('v2.3.1' in run('picotool','version'),'picotool version')
    pub=ser.load_pem_public_key(base64.b64decode(os.environ['RP2350_SIGNING_PUBLIC_KEY_BASE64']))
    xy=pub.public_bytes(ser.Encoding.X962,ser.PublicFormat.UncompressedPoint)[1:]
    require(isinstance(pub.curve,ec.SECP256K1) and sha(xy)==bytes.fromhex(os.environ['RP2350_SIGNING_PUBLIC_KEY_SHA256'].replace(':','')), 'Signer mismatch')
    require(sha(baseline.read_bytes()).hex()==BASELINE and bytes.fromhex(re.search(r'public key:\s+([0-9a-fA-F]+)',run('picotool','info','-a',baseline))[1])==xy,'Expected SL01')
    expected=Path(__file__).with_name('inputs.sha256').read_text().split()
    firmware=[(root/f'role{i}'/'pico_fido.bin').read_bytes() for i in range(3)]
    require([sha(b).hex() for b in firmware]==expected, 'Build mismatch')
    pem=base64.b64decode(os.environ['RP2350_SIGNING_KEY_BASE64'])
    k=ser.load_pem_private_key(pem,password=None)
    require(k.public_key().public_numbers()==pub.public_numbers(),'Signer mismatch')
    scalar=k.private_numbers().private_value.to_bytes(32,'big')
    output.mkdir()
    with tempfile.TemporaryDirectory(dir=root) as tmp,os.fdopen(os.memfd_create('sign'),'wb') as f:
        d=Path(tmp)
        link=d/'key.pem'
        f.write(pem)
        f.flush()
        link.symlink_to('/proc/self/fd/'+str(f.fileno()))
        pt=d/'table.bin'
        run('picotool','partition','create','--quiet',root/'pico-fido/pico-keys-sdk/config/rp2350/pt.json',pt,'--sign',link,fds=(f.fileno(),))
        table=pt.read_bytes()
        require(len(table)==312,'Unexpected PT size')
        for n,name in enumerate(ROLES):
            code=firmware[n]
            work=d/name
            work.mkdir()
            pos=len(code)-180
            require(code[pos:pos+132]==table[:132] and code[0x13c]==0x42 and code[pos-16]==0xfe and
                    struct.unpack_from('<i',code,len(code)-8)[0]+pos==0x138,'Unexpected unsigned layout')
            require(re.search(r'^'+format(0x10000000+pos,'08x')+r' . __flash_binary_end$',(root/f'role{n}/symbols.txt').read_text(),re.M),'Linker PT location')
            src=work/'input.bin'
            dest=work/'pico_fido.bin'
            uf2=work/'pico_fido.uf2'
            src.write_bytes(code[:pos]+table[:-8]+code[-8:])
            run('picotool','seal','--quiet','--hash','--sign',src,dest,link,work/'otp.json','--rollback','1',fds=(f.fileno(),))
            sealed=dest.read_bytes()
            prefix=bytearray(src.read_bytes())
            prefix[0x13c]=prefix[pos-16]=0x7e
            struct.pack_into('<I',prefix,pos+304,312)
            require(sealed[:len(prefix)]==prefix,'Unexpected image edit')
            run('picotool','uf2','convert','--quiet',dest,uf2,'--family','rp2350-arm-s','--platform','rp2350','--abs-block')
            shutil.copyfile(root/f'role{n}/pico_fido.elf.map',work/'pico_fido.elf.map')
            print(run(sys.executable,root/'check_image.py',work).strip())
            blob=verify(uf2,pub,pos,baseline,n)
            for idx in (4096,pos+32):
                bad=bytearray(blob)
                bad[(1+idx//256)*512+32+idx%256]^=1
                neg=work/'bad.uf2'
                neg.write_bytes(bad)
                info=run('picotool','info','-a',neg)
                require(len(re.findall(r'signature:\s+incorrect',info)) >= (2 if idx>4096 else 1),'Tamper detection')
            require(all(v not in data for data in (blob,sealed) for v in (scalar,scalar[::-1],pem,base64.b64encode(pem))),'Unexpected credential')
            out=output/name
            out.mkdir()
            (out/f'PicoFIDO-8.4-RP2350-RGB22-{name}-V1-signed.uf2').write_bytes(blob)
            print(name,'both signatures OK')
        link.unlink()

if __name__=='__main__':
    main(*(Path(s).resolve() for s in sys.argv[1:]))
