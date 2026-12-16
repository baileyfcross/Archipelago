import unittest

from BaseClasses import CollectionState
from test.general import setup_multiworld

from .. import GolfWorld
from ..tour import PASS, Season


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
