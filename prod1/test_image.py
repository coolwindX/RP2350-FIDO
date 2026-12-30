import sys,subprocess as sp
from pathlib import Path
p=Path(sys.argv[1]).resolve()
d=Path(sys.argv[2]).resolve()
src=Path(__file__).resolve().parent
sdk=p/'host-src/pico-keys-sdk'
sp.run(['cc','-std=c11','-O2','-DENABLE_EMULATION',f'-DMBEDTLS_CONFIG_FILE="{sdk}/config/mbedtls_config.h"',
        '-I'+str(sdk/'third-party/mbedtls/include'),'-I'+str(p/'pico-fido/pico-keys-sdk/src/otp'),
        src/'test_image.c',p/'host/libmbedtls.a','-o',p/'test_image'],check=True)
paths=list(d.glob('*/*.uf2'))
assert len(paths)==3
for path in paths:
    data=path.read_bytes()
    app=b''.join(data[i+32:i+288] for i in range(512,len(data),512))
    sp.run([p/'test_image'],input=app,check=True)
