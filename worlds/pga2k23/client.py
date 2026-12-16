import asyncio
from CommonClient import CommonContext, ClientCommandProcessor, get_base_parser, server_loop
from NetUtils import ClientStatus
from .tour import GAME, PASS, ITEMS, LOCATIONS, schedule


class GolfCommands(ClientCommandProcessor):
    def _cmd_card(self) -> bool:
        """Show the next hole and pass count."""
        ctx = self.ctx
        if not ctx.slot or ctx.server_locations != set(LOCATIONS.values()):
            self.output("Connect to a matching golf slot first.")
            return False
        passes = sum(item.item == ITEMS[PASS] for item in ctx.items_received)
        name, address = schedule(passes, ctx.checked_locations)
        suffix = "" if address else (" (locked)" if ctx.missing_locations else " - use /finish")
        self.output(f"{len(ctx.checked_locations)}/27 | Passes {passes}/2 | {name}{suffix}")
        return True

    def _cmd_hole(self, course: str, hole: str) -> bool:
        """Report one completed hole, e.g. /hole 1 3 for Deere Run hole 3."""
        ctx = self.ctx
        if not self._cmd_card():
            return False
        passes = sum(item.item == ITEMS[PASS] for item in ctx.items_received)
        name, address = schedule(passes, ctx.checked_locations)
        if not address or course not in ("1", "2", "3") or hole not in tuple("123456789"):
            return False
        if name != list(LOCATIONS)[(int(course) - 1) * 9 + int(hole) - 1]:
            self.output("Report the next hole shown on the card.")
            return False
        asyncio.create_task(ctx.check_locations([address]))
        return True

    def _cmd_finish(self) -> bool:
        """Declare victory after all 27 checks have been acknowledged."""
        ctx = self.ctx
        if not self._cmd_card() or ctx.missing_locations or sum(
                item.item == ITEMS[PASS] for item in ctx.items_received) < 2:
            return False
        asyncio.create_task(ctx.send_msgs([{"cmd": "StatusUpdate",
                                           "status": ClientStatus.CLIENT_GOAL}]))
        ctx.finished_game = True
        self.output("Tour complete! Goal submitted.")
        return True


class GolfContext(CommonContext):
    game = GAME
    items_handling = 7
    command_processor = GolfCommands
    def make_gui(self):
        from kvui import GameManager
        from kivy.uix.button import Button
        from kivy.metrics import dp

        class GolfManager(GameManager):
            base_title = "PGA TOUR 2K23 Client"

            def build(self):
                layout = super().build()
                self.action = Button(text="Connect to your golf slot", disabled=True,
                                     size_hint_y=None, height=dp(48))
                self.action.bind(on_release=self.report)
                self.grid.add_widget(self.action, index=1)
                return layout

            def report(self, button):
                command = self.next_command
                button.disabled = True
                if command:
                    self.commandprocessor(command)

            def update_texts(self, dt):
                super().update_texts(dt)
                ctx = self.ctx
                self.next_command = None
                label = "Connect to your golf slot"
                if ctx.slot and ctx.server_locations == set(LOCATIONS.values()):
                    passes = sum(item.item == ITEMS[PASS] for item in ctx.items_received)
                    name, address = schedule(passes, ctx.checked_locations)
                    label = f"{len(ctx.checked_locations)}/27   |   Passes {passes}/2   |   "
                    if ctx.finished_game and not ctx.missing_locations:
                        label += "Tour complete"
                    elif not ctx.missing_locations and passes >= 2:
                        label += "Submit victory"
                        self.next_command = "/finish"
                    elif address in getattr(ctx, "pending_locations", ()):
                        label += "Waiting for server"
                    elif address:
                        label += "Report " + name
                        i = list(LOCATIONS).index(name)
                        self.next_command = f"/hole {i // 9 + 1} {i % 9 + 1}"
                    else:
                        label += "Waiting for Tour Pass"
                self.action.text = label
                self.action.disabled = not self.next_command

        return GolfManager


    async def server_auth(self, password_requested=False):
        if password_requested and not self.password:
            await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect()


async def main(args):
    ctx = GolfContext(args.connect, args.password)
    ctx.auth = args.name
    ctx.server_task = asyncio.create_task(server_loop(ctx))
    if not getattr(args, "nogui", False):
        ctx.run_gui()
    ctx.run_cli()
    await ctx.exit_event.wait()
    await ctx.shutdown()


def launch(*args):
    from CommonClient import handle_url_arg
    import Utils
    Utils.init_logging("PGA2K23Client")
    parser = get_base_parser(description="PGA TOUR 2K23 Client")
    parser.add_argument("--name")
    parser.add_argument("url", nargs="?")
    asyncio.run(main(handle_url_arg(parser.parse_args(args), parser)))
