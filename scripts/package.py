"""Package only verified print/CAD outputs and their source, never the firmware bundle."""

import argparse
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from enclosure import VERSION


def package(folder, destination):
    data = json.loads((folder / "reports/validation.json").read_text(encoding="utf-8"))
    if data["version"] != VERSION or data["parameters"] != json.loads(
        (ROOT / "parameters.json").read_text(encoding="utf8")
    ):
        raise ValueError("Build the matching default configuration first")
    files = ["parameters.json", "reports/validation.json", "reports/validation.md"]
    files.extend(f"step/{key}.step" for key in data["step"])
    if "rail_socket" not in data["mesh"]:
        raise ValueError("A full build with coupons is required")
    for key in data["mesh"]:
        path = "stl/coupons" if key.startswith(("rail_", "guide_")) else "stl"
        files.append(f"{path}/{key}.stl")
    for name in (
        "assembled_front",
        "assembled_back",
        "assembled_isometric",
        "exploded_view",
        "cross_section",
        "button_detail",
        "pcb_reference",
    ):
        files.append(f"preview/{name}.png")
    destination.mkdir(parents=True, exist_ok=True)
    name = f"RP2350-USB-Enclosure-v{VERSION}"
    archive = destination / (name + ".zip")
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as z:
        for item in files:
            z.write(folder / item, f"{name}/output/{item}")
        for pattern in (
            "README.md",
            "parameters.json",
            "requirements.txt",
            "pyproject.toml",
            ".github/workflows/enclosure.yml",
            "src/enclosure/*.py",
            "scripts/*.py",
            "tests/*.py",
            "docs/*.md",
            "docs/images/*.png",
            "references/*.png",
            "references/*.md",
        ):
            for path in sorted(ROOT.glob(pattern)):
                z.write(path, f"{name}/{path.relative_to(ROOT).as_posix()}")
    with ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError("ZIP integrity check failed")
    print(archive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "output")
    parser.add_argument("--dest", type=Path, default=ROOT / "output")
    args = parser.parse_args()
    package(args.output, args.dest)
