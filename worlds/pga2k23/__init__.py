from BaseClasses import Item, ItemClassification, Location, Region
from .options import GolfOptions
from worlds.AutoWorld import World
from .tour import GAME, PASS, FILLER, EVENTS, route, LOCATIONS, ITEMS


class GolfItem(Item):
    game = GAME


class GolfHole(Location):
    game = GAME


class GolfWorld(World):
    """Win the FedEx Cup or complete the Career Grand Slam in local stroke play."""
    game = GAME
    options_dataclass = GolfOptions
    item_name_to_id = ITEMS
    location_name_to_id = LOCATIONS

    def generate_early(self):
        self.config = {k: getattr(self.options, k).value for k in
                       ("goal", "season_length", "holes_per_round", "rounds_per_tournament", "opponent_difficulty")}
        self.config["seed"] = self.random.randrange(2**31)
        self.events = route(self.config["goal"], self.config["season_length"])

    def fill_slot_data(self):
        return dict(self.config, golf_version=4 if self.config["goal"] == 2 else 3)

    def create_regions(self):
        player = self.player
        menu = Region("Menu", player, self.multiworld)
        self.multiworld.regions.append(menu)
        for i, event in enumerate(self.events):
            course = EVENTS[event][0]
            region = Region(course, player, self.multiworld)
            self.multiworld.regions.append(region)
            menu.connect(region, rule=lambda state, n=i: n == 0 or state.has(PASS, player, n))
            for name, address in LOCATIONS.items():
                if name.startswith(course + " - ") and int(name.split()[-1]) <= self.config["holes_per_round"]:
                    region.locations.append(GolfHole(player, name, address, region))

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
        self.multiworld.completion_condition[self.player] = lambda state: state.has(PASS, self.player, len(self.events) - 1)


def launch_golf(*args):
    from .client import launch
    from worlds.LauncherComponents import launch_subprocess
    launch_subprocess(launch, name="PGATour2K23", args=args)


from worlds.LauncherComponents import Component, Type, components

components.append(Component("PGA TOUR 2K23 Client", component_type=Type.CLIENT,
                            func=launch_golf, game_name=GAME, supports_uri=True,
                            description="Report completed holes and track Tour Passes."))
