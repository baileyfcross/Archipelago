"""Pure Python season tests. No Archipelago installation required."""
import unittest
from pathlib import Path
from runpy import run_path

Season = run_path(str(Path(__file__).resolve().parents[1] / "worlds/pga2k23/tour.py"))["Season"]


def make(goal=0, length=0, holes=9, rounds=1, difficulty=1):
    return Season(dict(goal=goal, season_length=length, holes_per_round=holes,
                       rounds_per_tournament=rounds, opponent_difficulty=difficulty, seed=777))


def play(s, delta):
    for _ in range(s.holes * s.rounds):
        s.record(delta)


class TestSeason(unittest.TestCase):
    def test_slam(self):
        s = make(1)
        for score in (-1, 4, -1, -1):
            play(s, score)
        self.assertEqual((s.year, s.event, s.majors), (2, 1, {0, 2, 3}))
        self.assertFalse(s.done)
        play(s, -1)
        self.assertTrue(s.done)
        self.assertEqual(len(s.checked), 36)
        with self.assertRaises(ValueError):
            s.record(0)

    def test_cut(self):
        s = make()
        for _ in range(4):
            play(s, 3)
        self.assertEqual(s.year, 2)
        self.assertFalse(s.done)
        self.assertEqual(len(s.checked), 36)
        for _ in range(6):
            play(s, -1)
        self.assertEqual(len(s.field), 3)
        play(s, 5)
        self.assertFalse(s.done)
        self.assertEqual(s.year, 3)
        for _ in range(7):
            play(s, -1)
        self.assertTrue(s.done)
        self.assertEqual(len(s.checked), 63)

    def test_settings(self):
        for length in range(3):
            for holes in (9, 18):
                for rounds in range(1, 5):
                    for difficulty in range(3):
                        s = make(0, length, holes, rounds, difficulty)
                        for _ in range(7 + length*2):
                            play(s, -1)
                        self.assertTrue(s.done)
                        self.assertEqual(len(s.checked), holes * (7 + length*2))

    def test_repeatable(self):
        a, b = make(), make()
        for value in (-6, 100, 1.5):
            with self.assertRaises(ValueError):
                a.record(value)
        play(a, 0)
        play(b, 0)
        self.assertEqual(a.board(), b.board())
        self.assertEqual(a.last, b.last)


if __name__ == "__main__":
    unittest.main()
