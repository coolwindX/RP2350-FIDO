"""Offline signing only. SL01 only reads the OTP01 slots."""
import json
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

EXPECTED = "2ac4289e5dd92ac71b5e7575d0f6755ea6b6f2f07c0c80849a2d55e7d86e3e5b"
NAME = "PicoFIDO-8.4-RP2350-USB-RGB22-SL01-signed.uf2"
ENV = {k: os.environ[k] for k in ("PATH", "LD_LIBRARY_PATH") if k in os.environ}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run(*args, fds=()):
    return subprocess.run(args, env=ENV, check=True, text=True, pass_fds=fds,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def check_image(path, pub):
    info = run("picotool", "info", "-a", path)
    require("incorrect" not in info and "rollback" not in info.lower(), "Invalid metadata")
    require("rp2350_usb_rgb16" in info and "'rp2350-arm-s'" in info, "Board mismatch")
    for span in ("00000000->00100000", "00102000->00400000", "00100000->00102000"):
        require(span in info, "Partition mismatch")
    blocks = re.split(r"Metadata Block \d+", info)
    signed = [b for b in blocks[1:] if re.search(r"signature:\s+verified", b)]
    require(len(signed) == 1, "Expected one verified image")
    block = signed[0]
    for key, value in [("block type", "image def"), ("version", "8.4"), ("hash", "verified")]:
        require(re.search(rf"{key}:\s+{re.escape(value)}\s", block), "Bad " + key)

    def field(label):
        matches = re.findall(rf"{label}:\s+([0-9A-Fa-f]+)", block)
        require(len(matches) == 1, "Missing " + label)
        return bytes.fromhex(matches[0])

    xy = field("public key")
    require(xy == pub.public_bytes(ser.Encoding.X962, ser.PublicFormat.UncompressedPoint)[1:],
            "Unexpected signer")
    uf2 = path.read_bytes()
    payload = b"".join(uf2[i+32:i+288] for i in range(512, len(uf2), 512))
    # Single contiguous XIP range followed by the signed image definition.
    end = payload.index(xy) - 4
    require(hashlib.sha256(payload[:end]).digest() == field("hash value"), "Digest mismatch")
    sig = field("signature value")
    require(len(sig) == 64, "Bad signature length")
    der = utils.encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big"))
    pub.verify(der, field("hash value"), ec.ECDSA(utils.Prehashed(hashes.SHA256())))


def layout(path):
    meta = run("picotool", "info", "-a", path)
    table = re.split(r"block type:\s+partition table", meta, 1)[1]
    return table.split("load map entry", 1)[0].split()


def main(root, output, baseline):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    require("v2.3.1" in run("picotool", "version"), "Expected picotool 2.3.1")
    firmware = (root / "build/pico_fido.bin").read_bytes()
    require(hashlib.sha256(firmware).hexdigest() == EXPECTED, "Unexpected input BIN")
    pub = ser.load_pem_public_key(base64.b64decode(os.environ["RP2350_SIGNING_PUBLIC_KEY_BASE64"]))
    require(isinstance(pub.curve, ec.SECP256K1), "Expected secp256k1")
    xy = pub.public_bytes(ser.Encoding.X962, ser.PublicFormat.UncompressedPoint)[1:]
    fingerprint = os.environ["RP2350_SIGNING_PUBLIC_KEY_SHA256"].strip().replace(":", "").lower()
    require(hashlib.sha256(xy).hexdigest() == fingerprint, "Signer fingerprint mismatch")
    require(firmware.count(bytes.fromhex(fingerprint)) == 1, "Firmware digest mismatch")
    require(hashlib.sha256(baseline.read_bytes()).hexdigest() ==
            "d025e7f378cab3787ccea1fdc7f616e62d9c79421f7312bec921a8bbd5eca7f3",
            "Expected original SB02 UF2")
    check_image(baseline, pub)
    pem = base64.b64decode(os.environ["RP2350_SIGNING_KEY_BASE64"])
    key = ser.load_pem_private_key(pem, password=None)
    require(key.public_key().public_numbers() == pub.public_numbers(), "Key mismatch")
    output.mkdir()
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        work = Path(tmp)
        src, dest = work / "input.bin", work / "pico_fido.bin"
        uf2 = work / "pico_fido.uf2"
        src.write_bytes(firmware)
        with os.fdopen(os.memfd_create("sign"), "wb") as stream:
            stream.write(pem)
            stream.flush()
            link = work / "key.pem"
            link.symlink_to(f"/proc/self/fd/{stream.fileno()}")
            run("picotool", "seal", "--quiet", "--hash", "--sign", src, dest, link, work / "otp.json",
                fds=(stream.fileno(),))
            link.unlink()
        reference = json.loads((work / "otp.json").read_text())
        require(reference == {"bootkey0": list(bytes.fromhex(fingerprint)),
                              "boot_flags1": {"key_valid": 1}, "crit1": {"secure_boot_enable": 1}},
                "Unexpected OTP reference")
        run("picotool", "uf2", "convert", "--quiet", dest, uf2, "--family",
            "rp2350-arm-s", "--platform", "rp2350", "--abs-block")
        shutil.copyfile(root / "build/pico_fido.elf.map", work / "pico_fido.elf.map")
        print(run(sys.executable, root / "check_image.py", work).strip())
        signed = dest.read_bytes()
        # Only the partition table next-block link can change in the existing image.
        require(signed[:len(firmware)-8] == firmware[:-8] and
                signed[len(firmware)-4:len(firmware)] == firmware[-4:], "Payload changed")
        require(bytes.fromhex("89fb94b706c936739b7e30526d968145") in signed, "Unexpected AAGUID")
        check_image(uf2, pub)
        require(layout(uf2) == layout(baseline), "Partition layout or permissions changed")
        negative = work / "negative.uf2"
        modified = bytearray(uf2.read_bytes())
        modified[17 * 512 + 32] ^= 1
        negative.write_bytes(modified)
        info = run("picotool", "info", "-a", negative)
        require(re.search(r"signature:\s+incorrect", info) and re.search(r"hash:\s+incorrect", info),
                "Modified application was not rejected")
        blob = uf2.read_bytes()
        scalar = key.private_numbers().private_value.to_bytes(32, "big")
        # Mbed TLS contains PEM delimiter strings, even in the unsigned firmware.
        for data in (blob, dest.read_bytes()):
            require(all(v not in data for v in (scalar, scalar[::-1], pem, base64.b64encode(pem))),
                    "Unexpected key material")
            require(not re.search(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----\s+[a-zA-Z0-9+/=\s]{32,}", data),
                    "Unexpected PEM contents")
        (output / NAME).write_bytes(blob)
        # Pin this exact file in the field utility. Do not distribute the combined OTP JSON.
        template = Path(__file__).with_name("secure_lock.py.in").read_text()
        (output / "secure_lock.py").write_text(template.replace("@FIRMWARE@", NAME)
            .replace("@SHA256@", hashlib.sha256(blob).hexdigest())
            .replace("@DIGEST_PIN@", hashlib.sha256(bytes.fromhex(fingerprint)).hexdigest()))
        (output / "SHA256SUMS").write_text(hashlib.sha256(blob).hexdigest() + "  " + NAME + "\n")
        print("Signer matched. Image verified with picotool and cryptography.")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
