"""Build with Archipelago's own container version and ignore rules."""

import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, "Launcher.py", "Build APWorlds", "--", "PGA TOUR 2K23", "--skip_open_folder"],
        cwd=root,
        check=True,
    )
    with ZipFile(root / "build/apworlds/pga2k23.apworld") as archive:
        if archive.testzip() or "pga2k23/docs/setup_en.md" not in archive.namelist():
            raise RuntimeError("Incomplete world archive")
