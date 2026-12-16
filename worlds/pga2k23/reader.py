"""Local, read-only PGA 2K23 scorecard reader."""

import base64
import json
import os
import re
import zlib
from pathlib import Path


def unpack(data):
    decoder = zlib.decompressobj(31)
    raw = decoder.decompress(data, 16 * 1024 * 1024)
    if not decoder.eof or decoder.unused_data:
        raise ValueError("Incomplete or oversized save")
    return json.loads(raw.decode("utf-16-le").lstrip("\ufeff"))


def profile(suffix=""):
    root = Path.home() / "Documents"
    if os.name == "nt":
        import ctypes

        buf = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:
            root = Path(buf.value)
    folder = root / "My Games" / "PGA TOUR 2K23" / "Common"
    files = [p for p in folder.glob("Profiles*.data") if p.stem.endswith(suffix)]
    if not files:
        raise ValueError("No matching PGA TOUR 2K23 profile in Documents.")
    return max(files, key=lambda p: p.stat().st_mtime_ns)


def read(path):
    with path.open("rb") as f:
        outer = unpack(f.read(8 * 1024 * 1024))
    card = unpack(base64.b64decode(outer["binaryData"]["CourseScorecard"], validate=True))
    rows = card["holes"]
    if len(rows) not in (9, 18) or not isinstance(card["courseName"], str):
        raise ValueError("Unsupported scorecard")
    values = []
    for row in rows:
        if row["complete"] is not True or row["IsComplete"] is not True:
            break
        par, strokes = row["par"], row["score"]
        if (
            type(par) is not int
            or type(strokes) is not int
            or not 3 <= par <= 6
            or not 1 <= strokes <= 99
            or row.get("bestGuessScore")
        ):
            raise ValueError("Uncertain hole result")
        values.append(strokes - par)
    if not card["courseId"] or card["windSeed"] is None:
        raise ValueError("Missing round identity")
    return (card["courseId"], card["windSeed"]), card["courseName"], tuple(values)


def matches(name, course):
    def norm(value):
        return re.sub("[^a-z0-9]", "", value.lower().replace("country club", "cc"))

    return norm(name) == norm(course)


def progress(s):
    return (s.year, s.event, len(s.scores) // s.holes), tuple(s.scores[len(s.scores) // s.holes * s.holes :])
