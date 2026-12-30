"""RP2350 USB A4 / SL01. Default check is read-only. lock and seal are irreversible. Requires picotool 2.3.1."""
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / ("picotool.exe" if sys.platform == "win32" else "picotool")
FW = ROOT / "PicoFIDO-8.4-RP2350-USB-RGB22-SL01-signed.uf2"
FILE_HASH = "ea14e5f2d98e653576a686e120d86e309e6d2facf364a8f66d2a256c7a629d97"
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


def package():
    require(re.search(r"\bv2\.3\.1\b", tool("version")), "Use picotool 2.3.1")
    uf2 = FW.read_bytes()
    require(sha(uf2) == FILE_HASH, "Wrong UF2 checksum")
    meta = tool("info", "-a", FW)
    parts = re.split(r"Metadata Block \d+", meta)
    signed = [b for b in parts[1:] if re.search(r"signature:\s+verified", b)]
    require(len(signed) == 1 and "incorrect" not in meta and "rollback" not in meta.lower(),
            "Expected a single verified image with no rollback version")
    block = signed[0]
    require(field(block, "block type") == "image def" and field(block, "hash") == "verified"
            and field(block, "extra security") == "enabled", "Bad signed block")
    xy = bytes.fromhex(field(block, "public key"))
    digest = hashlib.sha256(xy).digest()
    require(len(xy) == 64 and sha(digest) == DIGEST_PIN, "Unexpected signing key")
    # The first UF2 block is an RP2350-E10 errata record, not application data.
    app = b"".join(uf2[i+32:i+288] for i in range(512, len(uf2), 512))
    require(app.count(digest) == 1 and len(app) <= 0x100000, "Firmware digest mismatch")
    return app, digest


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


# Each transition is exactly one picotool invocation and must be verified before the next.
# The target is the entire raw word, including bits already programmed.
OPEN = 0x040404
RO = 0x141414
LOCK_ROWS = (0xf82, 0xf83, 0xf84, 0xf85)
#                             BOOT_FLAGS1, CRIT1, page 1, page 2
STATES = {
    "trial":                    (1,     1,    OPEN, OPEN),
    "slots-only":               (0xe01, 1,    OPEN, OPEN),
    "hardened":                 (0xe01, 0x75, OPEN, OPEN),
    "page2-only":               (0xe01, 0x75, OPEN, RO),
    "sealed":                   (0xe01, 0x75, RO,   RO),
}
STEPS = {
    "trial":      (0x4b, (0xe01,)*3, "slots-only"),
    "slots-only": (0x40, (0x75,)*8,  "hardened"),
    "hardened":   (0xf85, (RO,),     "page2-only"),
    "page2-only": (0xf83, (RO,),     "sealed"),
}
STAMP = ROOT / ".sl01-hardened"
FINAL = ROOT / ".sl01-sealed"


def policy(digest):
    require(read_rows(BOOT_POLICY) == [0]*3, "Unexpected BOOT_FLAGS0")
    require(read_rows(OTHER_KEYS) == [0]*48, "Other boot key slots are not empty")
    require(struct.pack("<16H", *read_rows(KEY, True)) == digest, "BOOTKEY0 mismatch")
    f, c = read_rows(FLAGS), read_rows(CRIT)
    require(len(set(f)) == 1 and len(set(c)) == 1, "Inconsistent redundant OTP rows")
    p10, p11, p20, p21 = read_rows(LOCK_ROWS)
    require(p10 == p20 == 0, "Unexpected access key policy")
    for name, target in STATES.items():
        if (f[0], c[0], p11, p21) == target:
            return name
    raise ValueError("Unrecognized OTP policy or incomplete page protection")


def snapshot(app, digest):
    dev = identify()
    stage = policy(digest)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "application.bin"
        tool("save", "-r", "0x10000000", hex(0x10000000 + len(app)), path)
        require(path.read_bytes() == app, "Flash application does not match signed SL01")
    require(identify() == dev, "Device or boot session changed")
    return dev, stage


def record(path, dev):
    with path.open("x", encoding="ascii") as out:
        out.write(" ".join((FILE_HASH, dev[0], dev[1])))


def confirm_restart(path, dev):
    require(path.is_file(), "Missing local stage receipt")
    fields = path.read_text(encoding="ascii").split()
    require(len(fields) == 3 and fields[:2] == [FILE_HASH, dev[0]], "Receipt mismatch")
    require(fields[2] != dev[1], "Disconnect power, test normal login and return to BOOTSEL")


def advance(app, digest, dev, stage):
    row, words, following = STEPS[stage]
    require(snapshot(app, digest) == (dev, stage), "State changed before write")
    start = STATES[stage]
    old = start[{0x4b:0, 0x40:1, 0xf83:2, 0xf85:3}[row]]
    require(all(w != old and w & old == old for w in words), "Invalid OTP transition")
    with tempfile.TemporaryDirectory() as d:
        target = Path(d) / "raw.bin"
        target.write_bytes(struct.pack("<" + "I"*len(words), *words))
        require(identify() == dev, "Device changed")
        print("Writing and verifying", hex(row), "through", hex(row+len(words)-1), flush=True)
        result = tool("otp", "load", "-r", "-s", hex(row), target)
    require("Verified OK" in result and not re.search("mismatch|warning|error:",result,re.I),
            "Programming result unclear")
    require(policy(digest) == following, "Post-write policy mismatch")
    # Debug status can change at reset. Board and session must still match.
    require(identify()[:2] == dev[:2], "Device changed after write")
    return following


def main(mode):
    require(mode in ("file","check","lock","seal"), "Use file, check, lock or seal")
    app, digest = package()
    print("SL01 signed file and signer OK.")
    if mode == "file":
        return
    dev, stage = snapshot(app,digest)
    print("SL01 flash matches. Secure boot: 1 / BOOTKEY0 OK.")
    print("OTP phase:", stage, "/ debug enable:", dev[2])
    require(stage not in ("slots-only","page2-only"), "Intermediate OTP state. Do not retry")
    if stage == "trial":
        require(dev[2]==1, "Unexpected debug state")
    else:
        require(dev[2]==0, "Global debug disable not yet active. Power-cycle and recheck")
    if mode == "check":
        if stage == "sealed":
            if FINAL.exists():
                confirm_restart(FINAL,dev)
                print("Secure Lock OTP policy verified after restart.")
            else:
                print("Sealed OTP values match. Restart not independently confirmed.")
        if stage == "hardened":
            if STAMP.exists():
                confirm_restart(STAMP,dev)
            print("OTP pages 1 and 2 not yet sealed.")
        print("Read-only check complete. No writes requested.")
        return
    require(not FINAL.exists(), "Already sealed or conflicting receipt")
    if mode == "lock":
        require(stage == "trial" and not STAMP.exists(), "Expected trial state and fresh directory")
        print("IRREVERSIBLE: invalidate slots 1-3, disable all debug, permanently enable")
        print("maximum glitch sensitivity. Unstable power may prevent even recovery boot.")
        require(input("Only after verified key backup, stable SL01 tests and old passkey login, type BACKUP AND TESTS OK: ").strip()
                == "BACKUP AND TESTS OK", "Cancelled")
        require(input("Type LOCK KEY0 ONLY: ").strip() == "LOCK KEY0 ONLY", "Cancelled")
        stage = advance(app,digest,dev,stage)
        require(stage == "slots-only", "Unexpected key state")
        require(advance(app,digest,dev,stage) == "hardened", "Unexpected critical state")
        record(STAMP,dev)
        print("Hardening verified. Power-cycle, test the original passkey and run check.")
    else:
        require(stage == "hardened", "Expected hardened status")
        confirm_restart(STAMP,dev)
        print("IRREVERSIBLE: block BOOTSEL writes to OTP pages 2 then 1.")
        print("Future boot policy changes via BOOTSEL will be unavailable.")
        require(input("After successful post-lock login type LOGIN OK: ").strip() == "LOGIN OK", "Cancelled")
        require(input("Type SEAL PAGES 2 AND 1: ").strip() == "SEAL PAGES 2 AND 1", "Cancelled")
        stage = advance(app,digest,dev,stage)
        require(stage == "page2-only", "Page 2 not verified")
        require(advance(app,digest,dev,stage) == "sealed", "Final policy not verified")
        record(FINAL,dev)
        print("Page protection verified. Power-cycle, test login and run check.")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv)==2 else "check"
    try:
        require(len(sys.argv)<=2, "Too many arguments")
        main(mode)
    except (ValueError, OSError, EOFError, subprocess.SubprocessError, KeyboardInterrupt) as e:
        caution = "Do not repeat writes. Inspect with check." if mode in ("lock","seal") else "No writes requested."
        sys.exit(f"STOP: {e}. {caution}")
