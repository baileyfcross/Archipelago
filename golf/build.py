from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
root = Path(__file__).resolve().parents[1]
folder = root / "worlds" / "pga2k23"
with ZipFile(root / "pga2k23.apworld", "w", ZIP_DEFLATED) as archive:
    for path in sorted(folder.iterdir()):
        if path.suffix in (".py", ".json"):
            archive.write(path, path.relative_to(folder.parent))
