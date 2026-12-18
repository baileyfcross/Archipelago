GAME = "PGA TOUR 2K23"
PASS = "Progressive Tour Pass"
FILLER = "Souvenir Golf Ball"
BASE = 22371000  # provisional IDs for private seeds
ITEMS = {PASS: BASE, FILLER: BASE + 1}
# Persistent IDs follow event identity, independent of schedule and ordering.
EVENTS = (
    ("Masters", "TPC Deere Run"),
    ("PGA Championship", "TPC Scottsdale"),
    ("U.S. Open", "TPC Boston"),
    ("The Open", "The Renaissance Club"),
    ("Season Opener", "TPC Summerlin"),
    ("Players", "TPC Sawgrass"),
    ("Coastal Classic", "TPC River Highlands"),
    ("Desert Classic", "TPC San Antonio"),
    ("FedEx St. Jude", "TPC Southwind"),
    ("BMW Championship", "Wilmington CC South"),
    ("TOUR Championship", "East Lake"),
)
RIVALS = (
    "A. Brooks",
    "B. Patel",
    "C. Park",
    "D. Silva",
    "E. Torres",
    "F. Kim",
    "G. Evans",
    "H. Reed",
    "I. Moore",
    "J. Lee",
    "K. Hill",
)
# FedEx St. Jude, BMW Championship and TOUR Championship. Reaching them depends on making each cut.
PLAYOFFS = frozenset({8, 9, 10})
POINTS = (500, 300, 190, 135, 110, 100, 90, 85, 80, 75, 70, 65)


def code(event, hole):
    return BASE + 1000 + 20 * event + hole


LOCATIONS = {f"{name} - Hole {h}": code(e, h) for e, (name, _) in enumerate(EVENTS) for h in range(1, 19)}


def route(goal, length):
    if goal == 1:
        return [0, 1, 2, 3]
    return [[0, 1, 2, 3], [4, 0, 5, 1, 2, 3], [4, 0, 5, 1, 6, 2, 7, 3]][length] + [8, 9, 10]


class Season:
    def __init__(self, config):
        self.config = config
        self.events = route(config["goal"], config["season_length"])
        self.holes = config["holes_per_round"]
        self.rounds = config["rounds_per_tournament"]
        self.slam = config["goal"] == 1
        self.both = config["goal"] == 2
        self.cup_won = False
        self.year = 0
        self.majors = set()
        self.checked = set()
        self.done = False
        self.last = ""
        self.frozen_cup = self.last_event = None
        self.new_year()

    def new_year(self):
        self.year += 1
        self.completed = 0
        self.wins = [0] * 12
        self.points = [0] * 12
        self.field = list(range(12))
        self.index = 0
        self.scores = []
        if self.slam:
            while self.events[self.index] >= 4 or self.events[self.index] in self.majors:
                self.index += 1

    @property
    def event(self):
        return self.events[self.index]

    @property
    def hole(self):
        return len(self.scores) % self.holes + 1

    def standings(self):
        return sorted(self.field, key=lambda p: (-self.points[p], p))

    def board(self):
        if self.slam:
            return " | ".join(f"{EVENTS[e][0]}: {'won' if e in self.majors else 'open'}" for e in range(4))
        return "   ".join(
            f"{rank}. {('You', *RIVALS)[p]} {self.points[p]}" for rank, p in enumerate(self.standings(), 1)
        )

    def label(self):
        title = "Career Grand Slam" if self.slam else "FedEx Cup"
        if self.both:
            title = "Cup + Slam" if not self.cup_won else "Cup won | Slam"
            if self.done:
                return "FedEx Cup and Career Grand Slam won"
        if self.done:
            return title + " won"
        name, course = EVENTS[self.event]
        return (
            f"{title}  |  Season {self.year}  |  {name} · {course}\n"
            f"Round {len(self.scores) // self.holes + 1}/{self.rounds}   Hole {self.hole}/{self.holes}"
            f"   Event {sum(self.scores):+d}   Majors {len(self.majors)}/4"
        )

    def record(self, delta):
        if self.done or type(delta) is not int or not -5 <= delta <= 99:
            raise ValueError("Invalid score or finished season")
        e = self.event
        self.checked.add(code(e, self.hole))
        self.scores.append(delta)
        if len(self.scores) < self.holes * self.rounds:
            return
        from .boards import cup, results

        total = sum(self.scores)
        self.last_event, order, scores = results(self)
        self.completed += 1
        self.wins[order[0]] += 1
        rank = order.index(0)
        for i, p in enumerate(order):
            self.points[p] += POINTS[i] * (3 if e >= 8 else 1)
        if e == 10:
            self.frozen_cup = cup(self, order, True)
        if e < 4 and rank == 0:
            self.majors.add(e)
        self.last = (
            f"{EVENTS[e][0]} {total:+d} | Place {rank + 1}/{len(order)} | "
            f"Best rival {min(scores[p] for p in order if p):+d}"
        )
        if e == 10:
            self.last += f" | Adjusted {scores[0]:+d}"
        self.scores = []
        if e == 10 and rank == 0:
            self.cup_won = True
            if self.both and len(self.majors) < 4:
                self.last += " | Cup won"
                self.slam = True
                self.new_year()
                return
        if (self.slam and len(self.majors) == 4) or (e == 10 and rank == 0):
            self.done = True
            return
        if not self.slam and e in (3, 8, 9):
            cut = {3: 8, 8: 5, 9: 3}[e]
            self.field = self.standings()[:cut]
            self.last += f" | Top {cut} advance"
            if 0 not in self.field:
                self.last += " | Missed cut"
                self.new_year()
                return
        if self.slam or e == 10:
            remaining = [
                i
                for i in range(self.index + 1, len(self.events))
                if self.events[i] < 4 and self.events[i] not in self.majors
            ]
            if not remaining:
                self.new_year()
                return
            self.index = remaining[0]
        else:
            self.index += 1
