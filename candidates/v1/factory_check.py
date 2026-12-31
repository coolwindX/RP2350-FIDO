"""Read-only Factory V1 checks, dedicated unused 16 MiB test boards only. No OTP programming."""
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / ("picotool.exe" if sys.platform == "win32" else "picotool")
DIGEST_PIN = "bd84324b9f4fc8c7c1ec9ca2f28a658c2e58ae510aff07c4a91c5209b4d14f0d"
CRIT = tuple(range(0x40, 0x48))
FLAGS = tuple(range(0x4b, 0x4e))
KEY = tuple(range(0x80, 0x90))
BOOT_POLICY = tuple(range(0x48, 0x4b))
OTHER_KEYS = tuple(range(0x90, 0xc0))


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tool(*args):
    require(args[:2] in (("otp","get"),("info","-a"),("save","-r")) or args==("version",),
            "Read-only command filter")
    p = subprocess.run([str(TOOL), *map(str, args)], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=90)
    out = p.stdout.decode("utf-8", "replace").replace("\r", "")
    if p.returncode:
        label = " ".join(map(str, args[:2]))
        code = p.returncode
        if code >= 2**31:
            code -= 2**32
        if args[:2] == ("otp", "get"):
            selectors = args[6:]
            label += " " + selectors[0]
            if len(selectors) > 1:
                label += ".." + selectors[-1]
        # Never echo row values, hashes, IDs or the full picotool transcript.
        causes = ("permission failure", "communication with", "no accessible",
                  "unable to connect", "invalid address", "invalid state",
                  "invalid transfer length", "invalid arg", "unknown cmd",
                  "access denied", "unknown error", "unexpected argument")
        reason = next((c for c in causes if c in out.lower()), "unclassified failure")
        raise ValueError(f"picotool {label} failed (exit {code}, {reason})")
    return out


def field(report, name):
    values = re.findall(r"(?im)^[ \t]*" + re.escape(name) + r":[ \t]*([^\n]+)", report)
    require(len(values) == 1, "Missing or ambiguous field: " + name)
    return values[0].strip()


def read_rows(rows, ecc=False):
    # picotool 2.3.1 parses arguments after -n as selectors, including "-c" and "1".
    out = tool("otp", "get", "-c", "1", "-e" if ecc else "-r", "-n", *map(hex, rows))
    require(not re.search(r"WARNING|INVALID ECC|ERROR:", out, re.I), "OTP read or ECC warning")
    result = {}
    for part in re.split(r"(?m)^\s*ROW 0x", out)[1:]:
        match = re.match(r"([0-9a-fA-F]+)\b", part)
        vals = re.findall(r"\bVALUE\s+0x([0-9a-fA-F]+)\b", part)
        require(match and len(vals) == 1, "Cannot parse OTP row")
        row = int(match.group(1), 16)
        require(row not in result, "Duplicate OTP row")
        result[row] = int(vals[0], 16)
    require(set(result) == set(rows), "OTP read incomplete")
    return [result[r] for r in rows]


def identify(fresh):
    report = tool("info", "-a")
    require(field(report, "type") in ("RP2350", "RP2350(64k)") and
            field(report, "revision") == "A4" and field(report, "package") == "QFN60",
            "Connect only the RP2350 A4 QFN60 board in BOOTSEL")
    chip = field(report, "chipid")
    boot = field(report, "boot_random")
    secure = field(report, "secure boot")
    require(re.fullmatch(r"(?:0x)?[0-9a-fA-F]{16}", chip) and int(chip, 16)
            and re.fullmatch(r"[0-9a-fA-F]{8}(?::[0-9a-fA-F]{8}){3}", boot), "Missing chip / boot ID")
    require(secure==("0" if fresh else "1"), "Not the requested board state")
    if fresh:
        require(field(report, "flash size")=="16384K" and field(report,"current cpu").upper()=="ARM",
                "Expected ARM and 16 MiB flash")
    debug = field(report, "debug enable")
    require(debug in ("0","1"), "Missing debug status")
    return sha(chip.encode()), sha(boot.encode()), int(debug)


FILES = {
    "Factory": ("Factory/PicoFIDO-8.4-RP2350-RGB22-Factory-V1-signed.uf2", "b6f67fbf47c2b707ff3c492de97d4673d50a3b80bc8a207830d1cfb0e3ab5706"),
}

def package():
    require(re.search(r"\bv2\.3\.1\b", tool("version")), "Use picotool 2.3.1")
    images = {}
    for role, (filename, checksum) in FILES.items():
        path = ROOT / filename
        blob = path.read_bytes()
        require(sha(blob) == checksum, role+" UF2 checksum mismatch")
        info = tool("info", "-a", path)
        blocks = re.split(r"Metadata Block \d+",info)[1:]
        require(len(blocks)==4 and "incorrect" not in info.lower(), role+" bad metadata")
        for block, kind in zip(blocks, ("ignored","ignored","partition table","image def")):
            require(field(block, "block type")==kind, role+" wrong metadata type")
        for block in blocks[2:]:
            require(field(block,"signature")=="verified" and field(block,"hash")=="verified",
                    role+" signature check failed")
            xy=bytes.fromhex(field(block,"public key"))
            digest=hashlib.sha256(xy).digest()
            require(len(xy)==64 and sha(digest)==DIGEST_PIN, role+" unexpected signer")
        image=blocks[-1]
        require(field(image,"extra security")=="enabled" and field(image,"rollback version")=="1"
                and [int(v,16) for v in field(image,"rollback rows").split()]==[0x4e,0x51],
                role+" unexpected boot policy")
        app=b"".join(blob[i+32:i+288] for i in range(512,len(blob),512))
        require(app.count(digest)==2 and len(app)<=0x100000,role+" app mismatch")
        images[role]=(len(app),sha(app))
    print("Factory: both signatures, signer and rollback version 1 OK.")
    return images, digest


def app_name(images):
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"app.bin"
        size=max(length for length,_ in images.values())
        tool("save","-r","0x10000000",hex(0x10000000+size),path)
        data=path.read_bytes()
        require(len(data)==size, "Incomplete Flash readback")
        found=[k for k,(n,check) in images.items() if sha(data[:n])==check]
        return found[0] if len(found)==1 else "unknown"


def main(mode):
    require(mode in ("file","before","after"), "Use file, before or after")
    images, digest=package()
    if mode=="file":
        return
    fresh=mode=="before"
    dev=identify(fresh)
    if fresh:
        require(dev[2]==1, "Unexpected debug policy")
        require(read_rows((0x18,),True)==[30],"Expected 30 GPIOs")
        require(read_rows(tuple(range(0x40,0x54)))==[0]*20, "Boot policy not blank")
        require(read_rows(tuple(range(0x80,0xc0)))==[0]*64, "Boot keys not blank")
        require(read_rows((0xf82,0xf83,0xf84,0xf85))==[0,0x040404,0,0x040404], "Unexpected page locks")
        require(read_rows((0xff4,0xff5))==[0,0], "Page 58 already protected")
        require(identify(True)==dev, "Device changed")
        print("Factory external checks OK. Internal blank checks still required by firmware.")
        print("First Factory boot automatically and permanently provisions OTP.")
    else:
        require(dev[2]==0 and read_rows(CRIT)==[0x75]*8, "Unexpected debug or critical state")
        require(read_rows(FLAGS)==[0xe01]*3 and read_rows(OTHER_KEYS)==[0]*48, "Unexpected key policy")
        require(struct.pack("<16H", *read_rows(KEY,True))==digest,"BOOTKEY0 mismatch")
        require(read_rows((0xf82,0xf83,0xf84,0xf85))==[0,0x141414,0,0x141414], "Seal mismatch")
        require(read_rows(BOOT_POLICY)==[0xa00]*3, "Boot policy incomplete")
        require(read_rows(tuple(range(0x4e,0x54)))==[1]*3+[0]*3, "Version mismatch")
        require(app_name(images)=="Factory", "Factory application mismatch")
        require(identify(False)==dev, "Device changed")
        print("Factory V1 application and boot policy match. Confirm FIDO registration and login separately.")
    print("Read-only. No writes requested.")


if __name__=="__main__":
    try:
        require(len(sys.argv)<=2,"Too many arguments")
        main(sys.argv[1] if len(sys.argv)==2 else "file")
    except (ValueError, OSError, EOFError, subprocess.SubprocessError, KeyboardInterrupt, struct.error) as exc:
        sys.exit("STOP: "+str(exc)+". No device writes requested.")
