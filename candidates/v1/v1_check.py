"""Read-only SL01 to V1 checks for the original 16 MiB test board. No OTP programming."""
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


def identify():
    report = tool("info", "-a")
    require(field(report, "type") in ("RP2350", "RP2350(64k)") and
            field(report, "revision") == "A4" and field(report, "package") == "QFN60",
            "Connect only the RP2350 A4 QFN60 board in BOOTSEL")
    chip = field(report, "chipid")
    boot = field(report, "boot_random")
    secure = field(report, "secure boot")
    require(re.fullmatch(r"(?:0x)?[0-9a-fA-F]{16}", chip) and int(chip, 16)
            and re.fullmatch(r"[0-9a-fA-F]{8}(?::[0-9a-fA-F]{8}){3}", boot), "Missing chip / boot ID")
    require(secure == "1", "Secure Boot is not active")
    debug = field(report, "debug enable")
    require(debug in ("0","1"), "Missing debug status")
    return sha(chip.encode()), sha(boot.encode()), int(debug)


BASE = (519680, "10da937bfe9bdaa4562db7cafcd5484716718393fa6950ccaab1e5ae28b10924")
FILES = {
    "Recovery": ("Recovery/PicoFIDO-8.4-RP2350-RGB22-Recovery-V1-signed.uf2", "a8e8171cb50bd1c297d2b903eb1359d1c5a4896cf28de5bdbe4e5a3bbad4a231"),
    "Upgrade": ("Upgrade/PicoFIDO-8.4-RP2350-RGB22-Upgrade-V1-signed.uf2", "33da5f911cb67a88c7c43b6996b34e2e5236eb7bea356a25fb0bfa95de3e1ab9"),
}

def package():
    require(re.search(r"\bv2\.3\.1\b", tool("version")), "Use picotool 2.3.1")
    images = {"SL01":BASE}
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
        require(app.count(digest)==1 and len(app)<=0x100000,role+" app mismatch")
        images[role]=(len(app),sha(app))
    print("Upgrade and Recovery: both signatures, signer and rollback version 1 OK.")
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
    require(mode in ("file","before","after","status"),"Use file, before, after or status")
    images, digest=package()
    if mode=="file":
        return
    dev=identify()
    require(dev[2]==0, "Global debug access not disabled")
    require(read_rows(CRIT)==[0x75]*8 and read_rows(FLAGS)==[0xe01]*3, "Unexpected critical or key flags")
    require(read_rows((0xf82,0xf83,0xf84,0xf85))==[0,0x141414,0,0x141414], "Unexpected page locks")
    require(read_rows(OTHER_KEYS)==[0]*48, "Other key slot in use")
    require(struct.pack("<16H", *read_rows(KEY,True))==digest,"BOOTKEY0 mismatch")
    flags=read_rows(BOOT_POLICY)
    version=read_rows(tuple(range(0x4e,0x54)))
    require(identify()==dev,"Device or session changed")
    print("Secure boot: 1 / BOOTKEY0 OK / debug: 0 / sealed.")
    print("BOOT_FLAGS0:",*(f"0x{v:06x}" for v in flags))
    print("Version rows:",*(f"0x{v:06x}" for v in version))
    name=app_name(images)
    require(identify()==dev,"Device or session changed")
    print("Flash application:", name)
    initial=flags==[0]*3 and version==[0]*6 and name=="SL01"
    complete=flags==[0xa00]*3 and version==[1]*3+[0]*3 and name=="Upgrade"
    if initial:
        require(mode!="after","V1 not installed")
        print("PRECHECK OK: sealed SL01, rollback counter empty.")
    elif complete:
        require(mode!="before","V1 already installed; do not repeat")
        print("V1 OK: Upgrade matches, rollback 1 and signed partition table required.")
    else:
        raise ValueError("Unexpected or intermediate state. Keep the output. Do not reflash")
    print("Read-only. No writes requested.")


if __name__=="__main__":
    try:
        require(len(sys.argv)<=2,"Too many arguments")
        main(sys.argv[1] if len(sys.argv)==2 else "status")
    except (ValueError, OSError, EOFError, subprocess.SubprocessError, KeyboardInterrupt, struct.error) as exc:
        sys.exit("STOP: "+str(exc)+". No device writes requested.")
