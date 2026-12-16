import asyncio
import logging
from CommonClient import CommonContext, ClientCommandProcessor, get_base_parser, server_loop
from NetUtils import ClientStatus
from .tour import GAME, PASS, ITEMS, EVENTS, Season, code


class GolfCommands(ClientCommandProcessor):
    def _cmd_card(self):
        """Show current event and standings."""
        if self.ctx.season:
            self.output(self.ctx.season.label())
            self.output(self.ctx.season.board())
            self.output(self.ctx.season.last)
        self.output(self.ctx.status())
        return True

    def _cmd_schedule(self):
        """List events and suggested local courses."""
        if self.ctx.season:
            for i, event in enumerate(self.ctx.season.events):
                self.output(f"{i} passes: " + " / ".join(EVENTS[event]))
        return True

    def _cmd_score(self, value: str):
        """Enter strokes relative to par for this hole, e.g. /score -1 for birdie."""
        try:
            delta = int(value)
        except ValueError:
            delta = 100
        if not -5 <= delta <= 99:
            self.output("Enter an integer from -5 to +99 relative to par.")
            return False
        if not self.ctx.can_score():
            self.output(self.ctx.status())
            return False
        self.ctx.busy = True
        asyncio.create_task(self.ctx.send_msgs([{
            "cmd": "Set", "key": self.ctx.key, "default": [], "want_reply": True,
            "operations": [{"operation": "replace", "value": self.ctx.history + [delta]}]}]))
        return True

    def _cmd_finish(self):
        """Report a completed goal once all checks are acknowledged."""
        ctx = self.ctx
        if not ctx.can_finish():
            self.output(ctx.status())
            return False
        ctx.finished_game = True
        asyncio.create_task(ctx.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}]))
        return True


class GolfContext(CommonContext):
    game = GAME
    items_handling = 7
    command_processor = GolfCommands
    season = None
    busy = False
    key = None
    message = "Connect to your 0.3.1 golf slot"

    @property
    def passes(self):
        return sum(item.item == ITEMS[PASS] for item in self.items_received)

    def can_score(self):
        s = self.season
        return bool(self.slot and s and not self.busy and not s.done
                    and self.passes >= s.index and s.checked <= self.checked_locations)

    def can_finish(self):
        return bool(self.slot and self.season and self.season.done and not self.busy
                    and not self.missing_locations and not self.finished_game
                    and self.passes >= len(self.season.events)-1)

    def status(self):
        s = self.season
        if not self.slot or not s:
            return self.message
        prefix = f"Checks {len(self.checked_locations)}/{len(self.server_locations)} | Passes {self.passes}/{len(s.events)-1} | "
        if self.busy or s.checked - self.checked_locations:
            return prefix + "Saving"
        if self.finished_game:
            return prefix + "Victory submitted"
        if self.can_finish():
            return prefix + "Submit victory"
        if self.can_score():
            return prefix + "Record score"
        return prefix + "Waiting for Tour Pass"

    async def connection_closed(self):
        self.season = self.key = None
        self.busy = False
        self.message = "Disconnected"
        await super().connection_closed()

    def on_package(self, cmd, args):
        if cmd == "Connected":
            self.season = self.key = None
            self.busy = False
            self.config = args.get("slot_data", {})
            if self.config.get("golf_version") not in (3, 4):
                self.message = "Requires a new seed generated with PGA 0.3.1"
                return
            self.key = f"PGA3_{self.team}_{self.slot}"
            self.message = "Loading scorecard"
            asyncio.create_task(self.send_msgs([{"cmd":"Get", "keys":[self.key]}]))
        elif self.key and ((cmd == "Retrieved" and self.key in args["keys"]) or
                           (cmd == "SetReply" and self.key == args["key"])):
            values = self.stored_data[self.key]
            if values is None:
                values = []
            try:
                if not isinstance(values, list):
                    raise ValueError
                s = Season(self.config)
                expected = {code(e, h) for e in s.events for h in range(1, s.holes+1)}
                if self.server_locations != expected:
                    raise ValueError
                for delta in values:
                    s.record(delta)
            except (ValueError, TypeError, KeyError, IndexError):
                self.season = None
                self.message = "Incompatible saved scorecard. Contact the host."
                return
            if s.last and (not self.season or self.season.last != s.last):
                logging.getLogger("Client").info(s.last)
            self.season, self.history, self.busy = s, values, False
            if s.checked - self.checked_locations:
                asyncio.create_task(self.check_locations(s.checked - self.checked_locations))

    def make_gui(self):
        from kvui import GameManager
        from kivy.uix.button import Button
        from kivy.uix.label import Label
        from kivy.uix.textinput import TextInput
        from kivy.uix.boxlayout import BoxLayout
        from kivy.metrics import dp

        class GolfManager(GameManager):
            base_title = "PGA TOUR 2K23 Client"

            def build(self):
                layout = super().build()
                self.card = Label(size_hint_y=None, height=dp(84), halign="center", font_size=dp(15))
                self.grid.add_widget(self.card, index=1)
                row = BoxLayout(size_hint_y=None, height=dp(44))
                self.score = TextInput(hint_text="vs par: -1, 0, +1", multiline=False,
                                       size_hint_x=None, width=dp(155))
                row.add_widget(self.score)
                self.action = Button(disabled=True, font_size=dp(14))
                self.action.bind(on_release=self.report)
                row.add_widget(self.action)
                for title, command in (("Standings", "/card"), ("Schedule", "/schedule")):
                    b = Button(text=title, size_hint_x=None, width=dp(92), font_size=dp(14))
                    b.bind(on_release=lambda _, c=command: self.commandprocessor(c))
                    row.add_widget(b)
                self.grid.add_widget(row, index=1)
                return layout

            def report(self, button):
                ctx = self.ctx
                if ctx.can_finish():
                    self.commandprocessor("/finish")
                elif ctx.can_score() and self.score.text.strip():
                    if self.commandprocessor("/score " + self.score.text.strip()):
                        self.score.text = ""

            def update_texts(self, dt):
                super().update_texts(dt)
                ctx = self.ctx
                s = ctx.season
                self.card.text = s.label() + "\n" + s.last if s else "Enter each hole relative to par: birdie -1, par 0, bogey +1"
                self.action.text = ctx.status()
                self.action.disabled = not (ctx.can_finish() or ctx.can_score())
                self.score.disabled = not ctx.can_score()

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
