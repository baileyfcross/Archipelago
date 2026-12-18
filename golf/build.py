"""Build with Archipelago's own container version and ignore rules."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", type=Path, help="Also copy the APWorld and sample YAML into this folder.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, "Launcher.py", "Build APWorlds", "--", "PGA TOUR 2K23", "--skip_open_folder"],
        cwd=root,
        check=True,
    )
    built = root / "build/apworlds/pga2k23.apworld"
    expected = json.loads((root / "worlds/pga2k23/archipelago.json").read_text(encoding="utf-8"))["world_version"]
    with ZipFile(built) as archive:
        if archive.testzip() or "pga2k23/docs/setup_en.md" not in archive.namelist():
            raise RuntimeError("Incomplete world archive")
        actual = json.loads(archive.read("pga2k23/archipelago.json"))["world_version"]
    if actual != expected:
        raise RuntimeError(f"Built world_version {actual} does not match source {expected}")
    if args.release:
        args.release.mkdir(parents=True, exist_ok=True)
        shutil.copy2(built, args.release / built.name)
        shutil.copy2(root / "golf/Players/Golfer.yaml", args.release / "Golfer.yaml")
        sys.stdout.write(f"Copied PGA TOUR 2K23 {actual} to {args.release.resolve()}\n")
