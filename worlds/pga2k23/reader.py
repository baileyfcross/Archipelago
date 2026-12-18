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
    values = score_values(card, rows)
    if not card["courseId"] or card["windSeed"] is None:
        raise ValueError("Missing round identity")
    return (card["courseId"], card["windSeed"]), card["courseName"], values


def score_values(card, rows):
    completed = [row["complete"] is True and row["IsComplete"] is True for row in rows]
    # After the game advances, an exceeded-limit hole may precede a completed hole
    # even if its own completion flags are unset.
    last_completed = max((i for i, done in enumerate(completed) if done), default=-1)
    scores: list[tuple[int, int | None]] = []
    for index, row in enumerate(rows):
        exceeded_limit = row.get("exceededLimit") is True
        if not completed[index] and not (exceeded_limit and (index < last_completed or card.get("complete") is True)):
            break
        par, strokes = row["par"], row.get("score")
        if type(par) is not int or not 3 <= par <= 6:
            raise ValueError("Uncertain hole result")
        if type(strokes) is not int or not 1 <= strokes <= 99 or row.get("bestGuessScore"):
            if not exceeded_limit:
                raise ValueError("Uncertain hole result")
            strokes = None
        scores.append((par, strokes))

    missing = [index for index, (_, strokes) in enumerate(scores) if strokes is None]
    if missing:
        first = missing[0]
        total = card.get("score")
        trailing = rows[len(scores) :]
        # The round total resolves a single missing penalty only when it
        # covers precisely these holes and contains no strokes from a live hole.
        if (
            len(missing) != 1
            or type(total) is not int
            or type(card.get("shotInProgress")) is not bool
            or card["shotInProgress"]
            or last_completed >= len(scores)
            or any(row.get("score") != 0 or row.get("shots") != [] or row.get("exceededLimit") for row in trailing)
        ):
            scores = scores[:first]
        else:
            penalty = total - sum(strokes for _, strokes in scores if strokes is not None)
            par = scores[first][0]
            if par < penalty <= 99:
                scores[first] = (par, penalty)
            else:
                scores = scores[:first]
    return tuple(strokes - par for par, strokes in scores if strokes is not None)


def matches(name, course):
    def norm(value):
        return re.sub("[^a-z0-9]", "", value.lower().replace("country club", "cc"))

    scheduled = norm(course)
    actual = norm(name)
    # Accept the abbreviated Wilmington label while keeping North distinct.
    return actual == scheduled or (scheduled == "wilmingtonccsouth" and actual == "wilmingtoncc")


def progress(s):
    return (s.year, s.event, len(s.scores) // s.holes), tuple(s.scores[len(s.scores) // s.holes * s.holes :])
