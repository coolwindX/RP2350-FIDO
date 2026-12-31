"""Package freshly verified V1 images with matching offline checks. No signing keys needed."""
from hashlib import sha256
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "candidates" / "v1"


def manifest(files):
    return "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items()))


def bundle(signed, output, name, checker, guide, roles):
    template = TEMPLATES / checker
    checks = runpy.run_path(str(template))["FILES"]
    if set(checks) != set(roles):
        raise ValueError("Unexpected role list")
    script = template.read_text()
    files = {"README.md": guide.read_bytes(), "LICENSE": (ROOT / "LICENSE").read_bytes()}
    for role in roles:
        relative, old = checks[role]
        image = signed / relative
        if image.parent != signed / role or image.suffix != ".uf2" or script.count(old) != 1:
            raise ValueError("Unexpected image template")
        files[relative] = image.read_bytes()
        # ECDSA signatures may differ between builds. Preserve the signer pin.
        script = script.replace(old, sha256(files[relative]).hexdigest())
    files[checker] = script.encode()
    files["SHA256SUMS"] = manifest(files).encode()
    target = output / (name + ".zip")
    with ZipFile(target, "x", compression=ZIP_DEFLATED) as archive:
        for path, data in sorted(files.items()):
            archive.writestr(f"{name}/{path}", data)

    # Exercise the exact archived verifier without distributing an executable.
    with tempfile.TemporaryDirectory() as tmp, ZipFile(target) as archive:
        archive.extractall(tmp)
        folder = Path(tmp) / name
        subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=folder, check=True)
        (folder / "picotool").symlink_to(Path(shutil.which("picotool")).resolve())
        subprocess.run([sys.executable, "-I", checker, "file"], cwd=folder, check=True)
    return target


def main(signed, output):
    output.mkdir()
    assets = [
        bundle(signed, output, "PicoFIDO-V1", "v1_check.py",
               ROOT / "docs" / "upgrade.md", ("Upgrade", "Recovery")),
        bundle(signed, output, "PicoFIDO-Factory-V1", "factory_check.py",
               TEMPLATES / "FACTORY.md", ("Factory",)),
    ]
    (output / "SHA256SUMS").write_text(manifest({p.name: p.read_bytes() for p in assets}))


if __name__ == "__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
