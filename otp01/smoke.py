"""Run only against a fresh, local Pico FIDO Linux emulator. No USB access."""
import hashlib
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time

from fido2.hid import CtapHidDevice
from fido2.hid.base import HidDescriptor
from fido2.ctap2 import Ctap2
from fido2.ctap2.pin import ClientPin


class Loopback:
    def __init__(self, sock):
        self.sock = sock

    def write_packet(self, packet):
        self.sock.sendall(len(packet).to_bytes(2, 'big') + packet)

    def read_packet(self):
        size = int.from_bytes(self.sock.recv(2, socket.MSG_WAITALL), 'big')
        if size != 64:
            raise ValueError(f"Unexpected HID frame size {size}")
        return self.sock.recv(size, socket.MSG_WAITALL)

    def close(self):
        self.sock.close()


def exercise(ctap, pin, previous):
    rp = "test.example"
    client = ClientPin(ctap)
    if previous is None:
        print("GetInfo", ctap.info.versions, flush=True)
        assert ctap.info.options['clientPin'] is False
        client.set_pin(pin)
        assert ctap.get_info().options['clientPin']
        print("Set PIN OK", flush=True)
    else:
        assert ctap.info.options['clientPin']
    challenge = secrets.token_bytes(32)
    permission = ClientPin.PERMISSION
    token = client.get_pin_token(pin, permission.GET_ASSERTION if previous else permission.MAKE_CREDENTIAL, rp)
    auth = dict(pin_uv_protocol=client.protocol.VERSION,
                pin_uv_param=client.protocol.authenticate(token, challenge))
    if previous is None:
        result = ctap.make_credential(challenge, dict(id=rp, name="Test RP"),
            dict(id=secrets.token_bytes(16), name="test", displayName="Test"),
            [dict(type="public-key", alg=-7)], options={"rk": True}, **auth)
        credential = result.auth_data.credential_data
        assert credential and credential.public_key[3] == -7
        print("ES256 resident credential created", flush=True)
    else:
        result = ctap.get_assertion(rp, challenge, **auth)
        assert result.credential['id'] == previous.credential_id
        result.verify(challenge, previous.public_key)
        print("After restart: PIN, discovery and assertion signature OK", flush=True)
    assert result.auth_data.rp_id_hash == hashlib.sha256(rp.encode()).digest()
    assert result.auth_data.is_user_present() and result.auth_data.is_user_verified()
    return credential if previous is None else previous


def main(binary, test01=None):
    if not __debug__:
        raise RuntimeError("Run without -O")
    pin = secrets.token_hex(6)
    env = dict(PICOKEYS_EMULATION_DISABLE_CCID="1", PICO_HSM_CI_DEVICE_ID="1122334455667788")
    credential = None
    with tempfile.TemporaryDirectory() as work:
        for step, app in enumerate([test01, binary, binary, binary] if test01 else [binary, binary]):
            with subprocess.Popen([app], cwd=work, env=env, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.PIPE, text=True) as proc:
                try:
                    for line in proc.stderr:
                        if "HID server listening on 127.0.0.1:35962" in line:
                            break
                    else:
                        raise RuntimeError("Emulator did not start")
                    sock = socket.create_connection(("127.0.0.1", 35962), timeout=10)
                    sock.settimeout(None)
                    desc = HidDescriptor("loopback", 0x2e8a, 0x10fe, 64, 64, None, None)
                    with CtapHidDevice(desc, Loopback(sock)) as device:
                        ctap = Ctap2(device)
                        assert str(ctap.info.aaguid) == '89fb94b7-06c9-3673-9b7e-30526d968145'
                        if test01 and step == 1:
                            assert ctap.info.options['clientPin']
                            ctap.reset()
                            assert not ctap.get_info().options['clientPin']
                            credential = None
                            pin = secrets.token_hex(6)
                            print("Simulated TEST01 to OTP01: FIDO reset OK", flush=True)
                        else:
                            credential = exercise(ctap, pin, credential)
                        time.sleep(0.5)
                finally:
                    proc.kill()


if __name__ == "__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
