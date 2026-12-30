"""Emit only the verified public OTP digest, never private material."""
from pathlib import Path
import base64, os, sys, hashlib
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec

def digest():
    pub = ser.load_pem_public_key(base64.b64decode(os.environ['RP2350_SIGNING_PUBLIC_KEY_BASE64']))
    raw = pub.public_bytes(ser.Encoding.X962,ser.PublicFormat.UncompressedPoint)
    fp = hashlib.sha256(raw[1:]).digest()
    if not isinstance(pub.curve,ec.SECP256K1) or fp != bytes.fromhex(os.environ['RP2350_SIGNING_PUBLIC_KEY_SHA256'].replace(':','')):
        raise ValueError("Public key fingerprint mismatch")
    return fp

if __name__ == "__main__":
    Path(sys.argv[1]).write_text("static const uint8_t signer_digest[32] = {" + ", ".join(map(str,digest())) + "};\n")
