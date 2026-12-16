"""Derived views only. No extra network state."""

from random import Random

from .tour import EVENTS, POINTS, RIVALS

NAMES = ("You", *RIVALS)


def score(n):
    return "E" if n == 0 else f"{n:+d}"


def results(s):
    # Preserve even the unused player draw from 0.3.2 to keep RNG alignment.
    seed = f"{s.config['seed']}:{s.year}:{s.event}"
    rng = Random(seed)
    blocks = s.holes * s.rounds // 3
    shift = 1 - s.config["opponent_difficulty"]
    n = len(s.scores)
    rounds, totals = {}, {}
    bonus = dict(zip(s.standings(), (2, 1, 0), strict=False)) if s.event == 10 else {}
    for p in s.field:
        shots = [0] * (blocks * 3)
        offsets = Random(f"{seed}:timing:{p}")
        for i in range(blocks):
            change = rng.choice((-1, 0, 0, 0, 1)) + shift
            shots[3 * i + offsets.randrange(3)] = change
        visible = shots[:n] if p else s.scores
        rounds[p] = [score(sum(visible[j : j + s.holes])) if j < n else "-" for j in range(0, blocks * 3, s.holes)]
        totals[p] = sum(visible) - bonus.get(p, 0)
    order = sorted(s.field, key=lambda p: (totals[p], p))
    live = n == blocks * 3
    caption = f"Season {s.year}  /  {EVENTS[s.event][0]}  /  " + ("Final" if live else "Live")
    if bonus:
        caption += "  /  Total includes starting strokes"
    header = ["Pos", "Player", "Thru"] + [f"R{i + 1}" for i in range(s.rounds)]
    if bonus:
        header.append("Start")
    header.append("Total")
    rows = []
    for i, p in enumerate(order, 1):
        thru = str((n - 1) % s.holes + 1) if n else "-"
        rows.append(
            [str(i), NAMES[p], thru, *rounds[p]] + ([score(-bonus.get(p, 0))] if bonus else []) + [score(totals[p])]
        )
    return (caption, header, rows), order, totals


def cup(s, order, final=False):
    if s.slam:
        if s.cup_won and s.frozen_cup:
            return s.frozen_cup
        return (
            "Career Grand Slam  /  No Cup race",
            ["Event", "Title", "Status"],
            [[str(i + 1), EVENTS[i][0], "Won" if i in s.majors else "Open"] for i in range(4)],
        )
    live = bool(s.scores) and not final
    projected = s.points.copy()
    if live:
        for i, p in enumerate(order):
            projected[p] += POINTS[i] * (3 if s.event >= 8 else 1)
    ranked = sorted(s.field, key=lambda p: (-projected[p], p))
    cut = {8: 5, 9: 3, 10: 1}.get(s.event, 8)
    caption = f"Season {s.year}  /  "
    if s.event == 10:
        caption += "Final decided by adjusted score"
    else:
        caption += f"Top {cut} advance at cut"
    if live:
        caption += "  /  If play ended now"
    header = ["Rank", "Player", "Wins", "Points", "Proj.", "Status"]
    rows = []
    for i, p in enumerate(s.standings(), 1):
        rank = ranked.index(p) + 1
        status = "In" if rank <= cut else "Outside"
        if not s.completed and not live:
            status = "Pending"
        if s.event == 10:
            status = "Finalist"
            if final:
                status = "Champion" if p == order[0] else "Finalist"
            elif live and p == order[0]:
                status = "Leading"
        rows.append(
            [str(i), NAMES[p], str(s.wins[p]), str(s.points[p]), f"{rank} ({projected[p]})" if live else "-", status]
        )
    return caption, header, rows


def views(s):
    if s.done:
        return s.last_event, s.frozen_cup if s.frozen_cup else cup(s, [])
    current, order, _ = results(s)
    return current, cup(s, order)
