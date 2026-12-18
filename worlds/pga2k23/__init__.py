from typing import ClassVar

from BaseClasses import Item, ItemClassification, Location, LocationProgressType, Region, Tutorial
from Options import OptionGroup
from worlds.AutoWorld import WebWorld, World
from worlds.LauncherComponents import Component, Type, components

from .options import Difficulty, Goal, GolfOptions, Holes, Length, PlayoffChecks, Rounds
from .tour import EVENTS, FILLER, GAME, ITEMS, LOCATIONS, PASS, PLAYOFFS, route


class GolfItem(Item):
    game = GAME


class GolfHole(Location):
    game = GAME


class GolfWeb(WebWorld):
    tutorials: list[Tutorial] = [  # noqa: RUF012 - AP discovers tutorials on the class
        Tutorial(
            "Multiworld Setup Guide",
            "Connect, play local rounds and recover scores.",
            "English",
            "setup_en.md",
            "setup/en",
            ["baileyfcross"],
        )
    ]
    bug_report_page = "https://github.com/baileyfcross/Archipelago/issues"
    option_groups: ClassVar[list[OptionGroup]] = [
        OptionGroup("Tour settings", [Goal, Length, Holes, Rounds, Difficulty, PlayoffChecks])
    ]
    options_presets: dict = {  # noqa: RUF012 - shared WebWorld metadata
        "Cup and Slam": {
            "goal": "complete_both",
            "season_length": "medium",
            "holes_per_round": "full_round",
            "rounds_per_tournament": 2,
            "opponent_difficulty": "normal",
            "playoff_checks": "filler_only",
        }
    }


class GolfWorld(World):
    """Win the FedEx Cup or complete the Career Grand Slam in local stroke play."""

    game = GAME
    web = GolfWeb()
    # The AP metaclass binds the options type from options_dataclass.
    options: GolfOptions  # pyright: ignore[reportIncompatibleVariableOverride]
    item_name_groups: ClassVar[dict] = {"Passes": {PASS}}
    location_name_groups: ClassVar[dict] = {
        event: {n for n in LOCATIONS if n.startswith(event + " - ")} for event, _ in EVENTS
    }
    options_dataclass = GolfOptions
    item_name_to_id = ITEMS
    location_name_to_id = LOCATIONS

    def generate_early(self):
        self.config = {
            k: getattr(self.options, k).value
            for k in ("goal", "season_length", "holes_per_round", "rounds_per_tournament", "opponent_difficulty")
        }
        self.config["seed"] = self.random.randrange(2**31)
        self.events = route(self.config["goal"], self.config["season_length"])

    def fill_slot_data(self):
        return dict(self.config, golf_version=4 if self.config["goal"] == 2 else 3)

    def create_regions(self):
        player = self.player
        menu = Region("Menu", player, self.multiworld)
        self.multiworld.regions.append(menu)
        filler_playoffs = self.options.playoff_checks == PlayoffChecks.option_filler_only
        for position, event in enumerate(self.events):
            event_name = EVENTS[event][0]
            region = Region(event_name, player, self.multiworld)
            self.multiworld.regions.append(region)
            # The n-th event in the schedule needs n Tour Passes. The first event is open.
            menu.connect(region, rule=lambda state, n=position: n == 0 or state.has(PASS, player, n))
            for hole in range(1, self.config["holes_per_round"] + 1):
                name = f"{event_name} - Hole {hole}"
                location = GolfHole(player, name, LOCATIONS[name], region)
                if filler_playoffs and event in PLAYOFFS:
                    # Playoff holes also need a high enough finish, which logic cannot see.
                    location.progress_type = LocationProgressType.EXCLUDED
                region.locations.append(location)

    def create_item(self, name):
        kind = ItemClassification.progression if name == PASS else ItemClassification.filler
        return GolfItem(name, kind, ITEMS[name], self.player)

    def get_filler_item_name(self):
        return FILLER

    def create_items(self):
        count = len(self.events) - 1
        pool = [PASS] * count + [FILLER] * (len(self.events) * self.config["holes_per_round"] - count)
        self.multiworld.itempool.extend(self.create_item(name) for name in pool)

    def set_rules(self):
        # The client verifies play after the final course becomes reachable.
        self.multiworld.completion_condition[self.player] = lambda state: state.has(
            PASS, self.player, len(self.events) - 1
        )


def launch_golf(*args):
    from worlds.LauncherComponents import launch_subprocess

    from .client import launch

    launch_subprocess(launch, name="PGATour2K23", args=args)


components.append(
    Component(
        "PGA TOUR 2K23 Client",
        component_type=Type.CLIENT,
        func=launch_golf,
        game_name=GAME,
        supports_uri=True,
        description="Report completed holes and track Tour Passes.",
    )
)
