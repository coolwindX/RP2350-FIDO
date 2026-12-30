"""Offline only: compare staged operations with picotool's synthetic OTP map."""
import importlib.util
from pathlib import Path
from unittest.mock import patch
import json
import struct
import subprocess
import sys
import tempfile

spec = importlib.util.spec_from_file_location('sb', Path(sys.argv[1]) / 'provision.py')
sb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sb)
sb.TOOL = Path(sys.argv[2]).resolve()
real = sb.tool
app, digest = sb.package()
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    sb.STAMP = root / '.sb01-staged'
    ref, image = root / 'otp.json', root / 'ref.bin'
    ref.write_text(json.dumps(dict(bootkey0=list(digest), boot_flags1=dict(key_valid=1),
                                   crit1=dict(secure_boot_enable=1))))
    real("otp", "dump", "-r", "--output", image, ref)
    expected = list(struct.unpack("<4096I", image.read_bytes()))
    otp = [0]*4096
    for row in (0xf83, 0xf85):
        expected[row] = otp[row] = 0x040404
    expected[0xff5] = otp[0xff5] = 0x3c3c3c
    calls = []
    secure, session, chip = 0, 1, 99
    readback = app
    protected = False
    denied = b"ERROR: The RP2350 device returned an error: permission failure\r\n"
    def replay(args, text=denied, status=0xffffff9d):
        with patch('subprocess.run', return_value=subprocess.CompletedProcess(args, status, text)):
            return real(*args)

    def simulate(*args):
        if args in [('version',),('info','-a',sb.FW)]:
            return real(*args)
        if args == ('info','-a'):
            return f"""type: RP2350
 revision: A4
 package: QFN60
 chipid: 0x{chip:016x}
 current cpu: ARM
 boot_random: 01234567:12345678:00000000:{session:08x}
 flash size: 16384K
 secure boot: {secure}
"""
        if args[0] == 'save':
            assert args[1:4] == ('-r', '0x10000000', hex(0x10000000+len(app)))
            args[-1].write_bytes(readback)
            return ''
        if args[:2] == ('otp', 'get'):
            assert args[2:4] == ('-c','1') and args[4] in ('-r','-e') and args[5] == '-n'
            mask = 65535 if args[4]=='-e' else 0xffffff
            if protected and args[6:] in (('0xff4',),('0xff5',)):
                return replay(args)
            numbers = [int(n,0) for n in args[6:]]
            assert not any(0xe80 <= n < 0xec0 for n in numbers)
            return ''.join(f'ROW 0x{r:04x}: OTP_DATA_TEST\n\n    VALUE 0x{otp[r]&mask:06x}\n\n' for r in numbers)
        assert args[:2] == ('otp','load')
        start = int(args[4],0)
        assert args[3]=='-s'
        data = args[5].read_bytes()
        calls.append(start)
        if start == 128:
            assert data == digest and args[2]=='-e'
            assert struct.pack('<16H',*(v&65535 for v in expected[128:144])) == data
            otp[128:144]=expected[128:144]
        else:
            assert start in (64,75) and args[2]=='-r'
            n = 8 if start==64 else 3
            assert struct.pack('<'+'I'*n,*expected[start:start+n]) == data
            otp[start:start+n] = expected[start:start+n]
        return '  Verified OK\n'
    sb.tool = simulate
    def reject(mode):
        before = len(calls)
        try:
            sb.main(mode)
        except ValueError:
            assert len(calls)==before
            return
        raise AssertionError('Expected rejection')
    sb.main('check')
    reject('enable')
    for row in (0xf82, 0xf83, 0xf84, 0xf85):
        for wrong in ([1] if row % 2 == 0 else [0, 0x040400, 0x141414, 0x050505, 0x0c0c0c]):
            otp[row] = wrong
            reject('check')
            reject('stage')
            otp[row] = expected[row]
    readback = app[:-1]
    reject('stage')
    readback = app
    otp[0x90] = 1
    reject('stage')
    otp[0x90] = 0
    with patch('builtins.input',return_value='NO'):
        reject('stage')
    with patch('builtins.input',return_value='STAGE'):
        sb.main('stage')
    assert calls == [128,75]
    reject('enable')
    session += 1
    chip += 1
    reject('enable')
    chip -= 1
    otp[128] ^= 1
    reject('enable')
    otp[128] ^= 1
    otp[0x40]=1
    reject('enable')
    otp[0x40]=0
    with patch('builtins.input',return_value='ENABLE ARM ONLY'):
        sb.main('enable')
    assert calls == [128,75,64] and otp==expected
    secure=1
    sb.main('check')
    sb.main('enable')
    assert len(calls)==3
    # Explicit page-58 denial, and only that denial, allows a separate login check.
    otp = [0]*4096
    otp[0xf83] = otp[0xf85] = 0x040404
    otp[0xff5] = 0x3c3c3c
    secure = 0
    calls.clear()
    otp[0xff5] = 0
    reject('check')
    otp[0xff5] = 0x3c3c3c
    protected = True
    sb.main('check')
    assert not calls
    with patch('builtins.input',return_value='STAGE'):
        reject('stage')
    with patch('builtins.input',side_effect=['LOGIN OK','STAGE']):
        sb.main('stage')
    assert calls == [128,75]
    session += 1
    with patch('builtins.input',side_effect=['LOGIN OK','ENABLE ARM ONLY']):
        sb.main('enable')
    assert calls == [128,75,64] and otp==expected
    secure=1
    sb.main('check')
    for row, msg in [('0x4b',denied), ('0xff5',b'ERROR: Communication with RP2350 device failed'),
                     ('0xff5',b'ROW 0x0001: OTP_DATA_CHIPID1\n VALUE 0x1111\n'+denied)]:
        try:
            replay(('otp','get','-c','1','-r','-n',row),msg)
        except sb.Page58Denied:
            raise AssertionError('Unexpected exemption')
        except ValueError as e:
            assert row in str(e) and '1111' not in str(e)
        else:
            raise AssertionError('Read errors must stop')
    print('All simulated paths passed. Final rows match picotool reference.')
