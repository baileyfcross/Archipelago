from BaseClasses import Item, ItemClassification, Location, Region
from Options import PerGameCommonOptions
from worlds.AutoWorld import World
from .tour import GAME, PASS, FILLER, COURSES, LOCATIONS, ITEMS


class GolfItem(Item):
    game = GAME


class GolfHole(Location):
    game = GAME


class GolfWorld(World):
    """Play three front nines and collect two Tour Passes to reach the finale."""
    game = GAME
    options_dataclass = PerGameCommonOptions
    item_name_to_id = ITEMS
    location_name_to_id = LOCATIONS

    def create_regions(self):
        player = self.player
        menu = Region("Menu", player, self.multiworld)
        self.multiworld.regions.append(menu)
        for i, course in enumerate(COURSES):
            region = Region(course, player, self.multiworld)
            self.multiworld.regions.append(region)
            menu.connect(region, rule=lambda state, n=i: n == 0 or state.has(PASS, player, n))
            for name, address in LOCATIONS.items():
                if name.startswith(course + " - "):
                    region.locations.append(GolfHole(player, name, address, region))

    def create_item(self, name):
        kind = ItemClassification.progression if name == PASS else ItemClassification.filler
        return GolfItem(name, kind, ITEMS[name], self.player)

    def get_filler_item_name(self):
        return FILLER

    def create_items(self):
        pool = [PASS] * 2 + [FILLER] * (len(LOCATIONS) - 2)
        self.multiworld.itempool.extend(self.create_item(name) for name in pool)

    def set_rules(self):
        # The client verifies play after the final course becomes reachable.
        self.multiworld.completion_condition[self.player] = lambda state: state.has(PASS, self.player, 2)


def launch_golf(*args):
    from .client import launch
    from worlds.LauncherComponents import launch_subprocess
    launch_subprocess(launch, name="PGATour2K23", args=args)


from worlds.LauncherComponents import Component, Type, components

components.append(Component("PGA TOUR 2K23 Client", component_type=Type.CLIENT,
                            func=launch_golf, game_name=GAME, supports_uri=True,
                            description="Report completed holes and track Tour Passes."))
