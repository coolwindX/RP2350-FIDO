"""Real offline picotool, synthetic OTP reads. No device operations."""
from pathlib import Path
import importlib.util
import sys
import struct
import contextlib, io
spec = importlib.util.spec_from_file_location('verify', Path(sys.argv[1])/'verify.py')
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
v.TOOL = Path(sys.argv[2]).resolve()
real = v.tool
digest = v.package()
otp = [0]*4096
otp[0xf83] = otp[0xf85] = 0x040404
otp[0x40:0x48] = [1]*8
otp[0x4b:0x4e] = [1]*3
otp[0x80:0x90] = struct.unpack('<16H', digest)
secure = 1
def mock(*args):
    if args in (('version',),('info','-a',v.FW)):
        return real(*args)
    if args == ('info','-a'):
        return f"""type: RP2350
revision: A4
package: QFN60
chipid: 0000000000000001
boot_random: 01234567:01234567:01234567:01234567
secure boot: {secure}
"""
    assert args[:4] == ('otp','get','-c','1') and args[5]=='-n'
    rows = [int(s,16) for s in args[6:]]
    for row in rows:
        assert 0x40 <= row <= 0x4d or 0x80 <= row < 0xc0 or 0xf82 <= row <= 0xf85
        assert args[4] == ('-e' if row in v.KEY else '-r')
    return ''.join(f'ROW 0x{r:04x}\n    VALUE 0x{otp[r]:06x}\n' for r in rows)
v.tool = mock
def reject(mode='check'):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            v.main(mode)
    except ValueError:
        return
    raise AssertionError('Unexpected acceptance')
v.main('check')
for row in (0x40,0x47,0x48,0x4b,0x80,0x90,0xf82,0xf85):
    otp[row] ^= 1
    reject()
    otp[row] ^= 1
for mode in ('stage', 'enable', 'lock'):
    reject(mode)
secure = 0
reject()
print('Pre-lock verifier tests passed.')
