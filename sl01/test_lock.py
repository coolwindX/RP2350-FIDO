"""Synthetic OTP only. picotool is used only with local files."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
from unittest.mock import patch

if not __debug__:
    raise RuntimeError("Do not use -O")
spec = importlib.util.spec_from_file_location('sl', Path(sys.argv[1])/'secure_lock.py')
sl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sl)
sl.TOOL = Path(sys.argv[2]).resolve()
real = sl.tool
app, digest = sl.package()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    sl.STAMP, sl.FINAL = root/'hard', root/'seal'
    f, b = root/'reference.json', root/'reference.bin'
    def reference(locked):
        words = dict(lock_ns=1, lock_bl=locked, r1=4+locked*16, r2=4+locked*16)
        f.write_text(json.dumps(dict(bootkey0=list(digest),
            crit1=dict(secure_boot_enable=1,debug_disable=locked,glitch_detector_enable=locked,
                       glitch_detector_sens=3*locked),
            boot_flags1=dict(key_valid=1,key_invalid=14*locked),
            page1_lock1=words,page2_lock1=words)))
        if b.exists():
            b.unlink()
        real('otp','dump','-r','--output',b,f)
        return list(struct.unpack('<4096I', b.read_bytes()))
    otp, goal = reference(0), reference(1)
    assert otp[0xf83]==otp[0xf85]==0x040404
    assert goal[0xf83]==goal[0xf85]==0x141414
    secure,debug,chip,session = 1,1,42,1
    readback = app
    calls = []
    inject = False
    def fake(*args):
        if args in [('version',),('info','-a',sl.FW)]:
            return real(*args)
        if args == ('info','-a'):
            return f"""type: RP2350
revision: A4
package: QFN60
chipid: 0x{chip:016x}
boot_random: 01020304:55555555:aaabbbcc:{session:08x}
secure boot: {secure}
debug enable: {debug}
secure debug enable: 1
"""
        if args[0]=='save':
            assert args[1:4]==('-r','0x10000000',hex(0x10000000+len(app)))
            args[4].write_bytes(readback)
            return ''
        if args[:2]==('otp','get'):
            assert args[2:4]==('-c','1') and args[5]=='-n'
            nums=[int(r,16) for r in args[6:]]
            for r in nums:
                assert 0x40<=r<=0x4d or 0x80<=r<0xc0 or 0xf82<=r<=0xf85
                assert args[4]==('-e' if 0x80<=r<0x90 else '-r')
            mask=65535 if args[4]=='-e' else 0xffffff
            return ''.join(f'ROW 0x{r:04x}\n    VALUE 0x{otp[r]&mask:06x}\n' for r in nums)
        assert args[:4]==('otp','load','-r','-s')
        row=int(args[4],16)
        count={0x4b:3,0x40:8,0xf85:1,0xf83:1}[row]
        data=args[5].read_bytes()
        assert data==struct.pack('<'+'I'*count,*goal[row:row+count])
        calls.append(row)
        if inject:
            otp[row]=goal[row]
            return "Mismatch"
        otp[row:row+count]=goal[row:row+count]
        return "  Verified OK\n"
    sl.tool=fake
    def reject(mode,extra=0):
        before=len(calls)
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                sl.main(mode)
            except ValueError:
                assert len(calls)==before+extra
                return
        raise AssertionError('Unexpected acceptance')
    sl.main('check')
    reject('seal')
    reject('enable')
    for row in (0x40,0x48,0x4c,0x80,0x90,0xf82,0xf83,0xf85):
        otp[row]^=1
        reject('lock')
        otp[row]^=1
    readback=app[:-1]
    reject('lock')
    readback=app
    secure=0
    reject('lock')
    secure=1
    with patch('builtins.input',return_value='NO'):
        reject('lock')
    lock_input=['BACKUP AND TESTS OK','LOCK KEY0 ONLY']
    with patch('builtins.input',side_effect=lock_input):
        inject=True
        reject('lock',1)
        reject('lock')
        reject('seal')
        assert not sl.STAMP.exists()
        inject=False
        calls.clear()
        otp[0x4b]=1
    def swap(prompt):
        global chip
        if 'LOCK KEY0' in prompt:
            chip+=1
            return lock_input[1]
        return lock_input[0]
    with patch('builtins.input',side_effect=swap):
        reject('lock')
    chip-=1
    with patch('builtins.input',side_effect=lock_input):
        sl.main('lock')
    assert calls==[0x4b,0x40] and sl.STAMP.exists()
    reject('seal')
    debug=0
    reject('seal')
    session+=1
    chip+=1
    reject('seal')
    chip-=1
    sl.main('check')
    reject('lock')
    with patch('builtins.input',side_effect=['LOGIN OK','NO']):
        reject('seal')
    with patch('builtins.input',side_effect=['LOGIN OK','SEAL PAGES 2 AND 1']):
        sl.main('seal')
    assert calls==[0x4b,0x40,0xf85,0xf83] and otp==goal and sl.FINAL.exists()
    reject('check')
    session+=1
    sl.main('check')
    reject('seal')
    reject('lock')
    print("All simulated paths passed. Raw OTP matches picotool 2.3.1 reference.")
