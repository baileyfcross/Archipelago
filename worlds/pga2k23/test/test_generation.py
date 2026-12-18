import unittest

from BaseClasses import CollectionState, LocationProgressType
from Fill import distribute_items_restrictive
from test.general import setup_multiworld

from .. import GolfWorld
from ..tour import EVENTS, PASS, PLAYOFFS, Season


class TestGolf(unittest.TestCase):
    def test_both_goals(self):
        multi = setup_multiworld(
            GolfWorld,
            seed=314,
            options={"goal": 2, "season_length": 1, "holes_per_round": 18, "rounds_per_tournament": 2},
        )
        world = multi.worlds[1]
        state = CollectionState(multi)
        for passes in range(9):
            self.assertEqual(len(multi.get_reachable_locations(state, 1)), (passes + 1) * 18)
            self.assertEqual(multi.completion_condition[1](state), passes == 8)
            if passes < 8:
                state.collect(world.create_item(PASS), True)
        season = Season(world.fill_slot_data())
        self.assertFalse(season.done)
        for _ in range(324):
            season.record(-1)
        self.assertTrue(season.done)
        self.assertEqual(season.checked, {loc.address for loc in multi.get_locations()})


class TestPlayoffChecks(unittest.TestCase):
    def options(self, playoff_checks, goal=0):
        return {"goal": goal, "season_length": 1, "holes_per_round": 9, "playoff_checks": playoff_checks}

    def test_playoff_holes_excluded_by_default(self):
        multi = setup_multiworld(GolfWorld, seed=2, options=self.options("filler_only"))
        excluded = {loc.name for loc in multi.get_locations() if loc.progress_type == LocationProgressType.EXCLUDED}
        playoff = {f"{EVENTS[e][0]} - Hole {h}" for e in PLAYOFFS for h in range(1, 10)}
        self.assertEqual(excluded, playoff)

    def test_playoff_holes_hold_only_filler_after_fill(self):
        for seed in range(10):
            multi = setup_multiworld(GolfWorld, seed=seed, options=self.options("filler_only", goal=2))
            distribute_items_restrictive(multi)
            for loc in multi.get_locations():
                if loc.progress_type == LocationProgressType.EXCLUDED:
                    self.assertFalse(loc.item.advancement, f"{loc.name} holds {loc.item.name}")
            self.assertTrue(multi.can_beat_game(multi.state))

    def test_any_item_keeps_playoffs_open(self):
        multi = setup_multiworld(GolfWorld, seed=2, options=self.options("any_item"))
        self.assertFalse([loc for loc in multi.get_locations() if loc.progress_type == LocationProgressType.EXCLUDED])

    def test_slam_has_no_playoff_holes(self):
        multi = setup_multiworld(GolfWorld, seed=2, options=self.options("filler_only", goal=1))
        self.assertEqual(len(multi.get_locations()), 36)
        self.assertFalse([loc for loc in multi.get_locations() if loc.progress_type == LocationProgressType.EXCLUDED])
