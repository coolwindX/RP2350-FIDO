"""Build the RP2350 USB enclosure and verify the resulting CAD and print files."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "parameters.json")
    parser.add_argument("--output", type=Path, default=ROOT / "output")
    parser.add_argument(
        "--validate", action="store_true", help="run checks without rendering previews"
    )
    parser.add_argument(
        "--coupons",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="include print-fit coupons (default: yes)",
    )
    args = parser.parse_args()
    from enclosure import assembly, config, export, validate

    c = config.load(args.config)
    print("Building board, shells, caps and gauges", flush=True)
    model = assembly.build(c, args.coupons)
    print("Checking solids, assembled clearances, closure and button motion", flush=True)
    results = validate.validate(model)
    args.output.mkdir(exist_ok=True, parents=True)
    # Publish files only after verification so a failed run cannot yield a partial kit.
    with TemporaryDirectory(dir=args.output) as tmp:
        folder = Path(tmp)
        print("Checking STEP and STL round trips", flush=True)
        export.export(model, folder, results)
        if not args.validate:
            from enclosure.render import render

            render(model, folder / "preview")
        raw = args.config.read_bytes()
        (folder / "parameters.json").write_bytes(raw)
        export.reports(folder, results, json.loads(raw))
        for path in folder.rglob("*"):
            if path.is_file():
                dest = args.output / path.relative_to(folder)
                dest.parent.mkdir(exist_ok=True, parents=True)
                path.replace(dest)
    print("Verified:", args.output.resolve())


if __name__ == "__main__":
    main()
