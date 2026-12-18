from __future__ import annotations

import asyncio
import logging

from CommonClient import ClientCommandProcessor, CommonContext, get_base_parser, server_loop
from NetUtils import ClientStatus
from Utils import async_start

from . import reader
from .tour import EVENTS, GAME, ITEMS, PASS, Season, code


class GolfCommands(ClientCommandProcessor):
    ctx: GolfContext

    def _cmd_watch(self, suffix: str = ""):
        """Preview the newest local scorecard. Optionally specify last digits of profile."""
        ctx = self.ctx
        self._cmd_unwatch()
        if not ctx.can_score():
            self.output(ctx.status())
            return False
        try:
            path = reader.profile(suffix)
            data = reader.read(path)
        except Exception:
            self.output("No readable scorecard. Start local play and try /watch again.")
            return False
        _identity, name, values = data
        s = ctx.season
        assert s is not None
        stamp, prior = reader.progress(s)
        self.output(f"{name} | Profile ...{path.stem[-4:]} | Completed: {len(values)} | Scores vs par: {values}")
        if not reader.matches(name, EVENTS[s.event][1]):
            self.output("Different course than scheduled. Use manual scoring.")
            return False
        if values[: len(prior)] != prior or len(values) > s.holes:
            self.output("This card conflicts with your round. Use manual scoring.")
            return False
        ctx.preview = (path, data, stamp, len(ctx.history))
        if values != prior:
            self.output(
                f"{s.label()} | Missing scores: {values[len(prior) :]}. "
                "Verify this is the same round, then /catchup to submit."
            )
        else:
            self.output("Confirm this is your active round with /auto before completing the next hole.")
        return True

    def _cmd_catchup(self):
        """Submit only the missing holes reviewed with /watch."""
        ctx = self.ctx
        if not ctx.preview or not ctx.can_score() or not ctx.season:
            self.output("Run /watch when ready to score.")
            return False
        path, data, stamp, start = ctx.preview
        ctx.preview = None
        current, prior = reader.progress(ctx.season)
        try:
            unchanged = reader.read(path) == data
        except Exception:
            unchanged = False
        values = data[2]
        if (
            not unchanged
            or current != stamp
            or start != len(ctx.history)
            or values[: len(prior)] != prior
            or not len(prior) < len(values) <= ctx.season.holes
        ):
            self.output("No confirmed missing scores. Run /watch again.")
            return False
        ctx.submit(list(values[len(prior) :]))
        return True

    def _cmd_auto(self):
        """Enable automatic scoring for the previewed round only."""
        ctx = self.ctx
        if not ctx.preview or not ctx.can_score():
            self.output("Run /watch first.")
            return False
        if not ctx.season or reader.progress(ctx.season) != (ctx.preview[2], ctx.preview[1][2]):
            self.output("Review missing holes with /watch and /catchup first.")
            return False
        args = ctx.preview
        ctx.preview = None
        ctx.watcher = asyncio.create_task(self.monitor(*args))
        self.output("Auto scoring active for this round. /unwatch stops it.")
        return True

    def _cmd_unwatch(self):
        """Stop automatic scoring and return to manual entry."""
        ctx = self.ctx
        ctx.preview = None
        if ctx.watcher:
            ctx.watcher.cancel()
            ctx.watcher = None
            self.output("Auto scoring stopped.")
        return True

    async def monitor(self, path, initial, stamp, start):
        ctx = self.ctx
        previous = None
        failures = 0
        waiting_for_scores = False
        try:
            while ctx.slot and not ctx.exit_event.is_set():
                await asyncio.sleep(1)
                if not ctx.season or ctx.season.done or reader.progress(ctx.season)[0] != stamp:
                    self.output("Round ended. Run /watch at the next tee.")
                    return
                if not ctx.can_score():
                    continue
                try:
                    data = await asyncio.to_thread(reader.read, path)
                    failures = 0
                except Exception:
                    previous = None
                    failures += 1
                    if failures < 6:
                        continue
                    self.output("Scorecard unavailable. Auto scoring stopped.")
                    return
                season = ctx.season
                if not season or season.done or reader.progress(season)[0] != stamp:
                    self.output("Round ended. Run /watch at the next tee.")
                    return
                if not ctx.can_score():
                    continue
                if data != previous:
                    previous = data
                    continue
                _, prior = reader.progress(season)
                values = data[2]
                if data[:2] != initial[:2]:
                    self.output("The game saved a different course or round. Auto scoring stopped. Run /watch.")
                    return
                if len(ctx.history) != start:
                    self.output("The room score history changed. Auto scoring stopped. Run /card and /watch.")
                    return
                if len(values) > season.holes:
                    self.output("The game saved more holes than this round allows. Auto scoring stopped.")
                    return
                overlap = min(len(values), len(prior))
                if values[:overlap] != prior[:overlap]:
                    self.output("A saved hole score differs from the room. Auto scoring stopped. Run /card and /watch.")
                    return
                if len(values) < len(prior):
                    # A stroke-limit score inferred from the round total can disappear
                    # while the next hole is in progress. Wait for a complete prefix.
                    if not waiting_for_scores:
                        self.output(
                            "Waiting for the game to confirm earlier holes. Auto scoring will resume when they match."
                        )
                    waiting_for_scores = True
                    continue
                waiting_for_scores = False
                if len(values) > len(prior):
                    delta = values[len(prior)]
                    if not self._cmd_score(str(delta)):
                        return
                    start += 1
                    self.output(f"Auto: hole {len(prior) + 1}, {delta:+d} vs par")
        finally:
            if ctx.watcher is asyncio.current_task():
                ctx.watcher = None

    def show_table(self, data):
        if not data:
            self.output("No results available yet.")
            return False
        title, header, rows = data
        self.output(title)
        for line in [header, *rows]:
            self.output("  |  ".join(line))
        return True

    def _cmd_tournament(self):
        """Live event leaderboard."""
        from .boards import views

        return self.show_table(self.ctx.season and views(self.ctx.season)[0])

    def _cmd_cup(self):
        """Current FedEx Cup points and projected cut."""
        from .boards import views

        return self.show_table(self.ctx.season and views(self.ctx.season)[1])

    def _cmd_results(self):
        """Last completed event, including round totals."""
        return self.show_table(self.ctx.season and self.ctx.season.last_event)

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
        if self.ctx.watcher and self.ctx.watcher is not asyncio.current_task():
            self.output("Stop automatic scoring with /unwatch first.")
            return False
        self.ctx.submit([delta])
        return True

    def _cmd_finish(self):
        """Report a completed goal once all checks are acknowledged."""
        ctx = self.ctx
        if not ctx.can_finish():
            if ctx.season and not ctx.season.done and not ctx.missing_locations:
                self.output("All checks are complete. Finish your configured golf goal before submitting victory.")
            else:
                self.output(ctx.status())
            return False
        ctx.finished_game = True
        async_start(ctx.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}]))
        return True


class GolfContext(CommonContext):
    game = GAME
    items_handling = 7
    command_processor = GolfCommands
    watcher: asyncio.Task | None = None
    preview: tuple | None = None
    season: Season | None = None
    history: list[int]
    writer: asyncio.Task | None = None
    response: asyncio.Event | None = None
    expected_reply = ""
    timeout_seconds: float = 8
    busy = False
    key = None
    message = "Connect to your golf slot"

    @property
    def passes(self):
        return sum(item.item == ITEMS[PASS] for item in self.items_received)

    def can_score(self):
        s = self.season
        return bool(
            self.slot
            and s
            and not self.busy
            and not s.done
            and self.passes >= s.index
            and s.checked <= self.checked_locations
        )

    def can_finish(self):
        return bool(
            self.slot
            and self.season
            and self.season.done
            and not self.busy
            and not self.missing_locations
            and not self.finished_game
        )

    def status(self):
        s = self.season
        if not self.slot or not s:
            return self.message
        prefix = f"Checks {len(self.checked_locations)}/{len(self.server_locations)} | "
        prefix += f"Passes {self.passes}/{len(s.events) - 1} | "
        if self.busy or s.checked - self.checked_locations:
            return prefix + "Saving"
        if self.finished_game:
            return prefix + "Victory submitted"
        if self.can_finish():
            return prefix + "Submit victory"
        if s.done:
            return prefix + "Waiting for remaining checks"
        if self.can_score():
            return prefix + ("Auto active" if self.watcher else "Record score")
        return prefix + "Waiting for Tour Pass"

    def submit(self, scores: list[int]):
        self.busy = True
        self.preview = None
        self.writer = asyncio.create_task(self.save(self.history.copy(), scores))

    async def exchange(self, request, reply):
        self.expected_reply = reply
        self.response = asyncio.Event()
        async with asyncio.timeout(self.timeout_seconds):
            await self.send_msgs([request])
            await self.response.wait()

    async def save(self, prior, scores):
        get = {"cmd": "Get", "keys": [self.key]}
        try:
            await self.exchange(get, "Retrieved")
            if not self.season or self.history != prior:
                GolfCommands(self)._cmd_unwatch()
                logging.getLogger("Client").warning("Room history changed. Check /card before scoring.")
                return
            target = prior + scores
            try:
                await self.exchange(
                    {
                        "cmd": "Set",
                        "key": self.key,
                        "default": [],
                        "want_reply": True,
                        "operations": [{"operation": "replace", "value": target}],
                    },
                    "SetReply",
                )
            except TimeoutError:
                # A lost reply may still mean the server committed the scores.
                await self.exchange(get, "Retrieved")
            if self.history != target:
                GolfCommands(self)._cmd_unwatch()
                logging.getLogger("Client").warning("Save differs. Check /card before scoring.")
        except Exception:
            GolfCommands(self)._cmd_unwatch()
            self.season = self.key = None
            self.message = "Save unconfirmed. Reconnect and check /card."
            logging.getLogger("Client").exception(self.message)
        finally:
            if self.writer is asyncio.current_task():
                self.busy = False
                self.writer = self.response = None

    def reset_session(self):
        GolfCommands(self)._cmd_unwatch()
        if self.writer:
            self.writer.cancel()
        self.writer = self.response = None
        self.season = self.key = None
        self.busy = False

    async def connection_closed(self):
        self.reset_session()
        self.message = "Disconnected"
        await super().connection_closed()

    def on_package(self, cmd, args):
        if cmd == "Connected":
            self.reset_session()
            self.config = args.get("slot_data", {})
            if self.config.get("golf_version") not in (3, 4):
                self.message = "Requires compatible slot data from PGA 0.3.1 or later"
                return
            self.key = f"PGA3_{self.team}_{self.slot}"
            self.message = "Loading scorecard"
            async_start(self.send_msgs([{"cmd": "Get", "keys": [self.key]}]))
        elif self.key and (
            (cmd == "Retrieved" and self.key in args["keys"]) or (cmd == "SetReply" and self.key == args["key"])
        ):
            if self.response and cmd == self.expected_reply:
                self.response.set()
            values = self.stored_data[self.key]
            if values is None:
                values = []
            try:
                if not isinstance(values, list):
                    raise ValueError
                s = Season(self.config)
                expected = {code(e, h) for e in s.events for h in range(1, s.holes + 1)}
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
            self.season, self.history = s, values
            if s.checked - self.checked_locations:
                async_start(self.check_locations(s.checked - self.checked_locations))

    def make_gui(self):
        from kvui import GameManager  # isort: skip

        from kivy.metrics import dp
        from kivy.uix.boxlayout import BoxLayout
        from kivy.uix.button import Button
        from kivy.uix.label import Label
        from kivy.uix.textinput import TextInput

        class GolfManager(GameManager):
            ctx: GolfContext
            base_title = "PGA TOUR 2K23 Client"

            def build(self):
                from typing import cast

                from .panel import Table, Widget, widget

                layout = super().build()
                self.log_tab = cast(Widget, self.screens.current_tab)
                self.previous_season = None
                self.event_view, self.cup_view = Table(), Table()
                self.event_tab = self.add_client_tab("Tournament", self.event_view)
                self.cup_tab = self.add_client_tab("FedEx Cup", self.cup_view)
                self.card = Label(size_hint_y=None, height=dp(84), halign="center", font_size=dp(15))
                cast(Widget, self.grid).add_widget(self.card, index=1)
                row = widget(BoxLayout, size_hint_y=None, height=dp(44))
                self.score = widget(
                    TextInput, hint_text="vs par: -1, 0, +1", multiline=False, size_hint_x=None, width=dp(155)
                )
                row.add_widget(self.score)
                self.action = widget(Button, disabled=True, font_size=dp(14))
                self.action.bind(on_release=self.report)
                row.add_widget(self.action)
                for title, command in (("Results", "/results"), ("Schedule", "/schedule")):
                    b = widget(Button, text=title, size_hint_x=None, width=dp(92), font_size=dp(14))
                    b.bind(on_release=lambda _, c=command: self.show_log(c))
                    row.add_widget(b)
                cast(Widget, self.grid).add_widget(row, index=1)
                return layout

            def show_log(self, command):
                self.log_tab.dispatch("on_release")
                self.commandprocessor(command)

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
                if s is not self.previous_season:
                    from .boards import views

                    empty = ("Connect to a golf slot", [], [])
                    event, cup = views(s) if s else (empty, empty)
                    self.event_view.show(event)
                    self.cup_view.show(cup)
                    self.previous_season = s
                self.card.text = (
                    s.label() + "\n" + s.last if s else "Enter each hole relative to par: birdie -1, par 0, bogey +1"
                )
                self.action.text = ctx.status()
                self.action.disabled = not (ctx.can_finish() or ctx.can_score())
                self.score.disabled = not ctx.can_score() or bool(ctx.watcher)
                if ctx.watcher and not ctx.can_finish():
                    self.action.disabled = True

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
    import Utils
    from CommonClient import handle_url_arg

    Utils.init_logging("PGA2K23Client")
    parser = get_base_parser(description="PGA TOUR 2K23 Client")
    parser.add_argument("--name")
    parser.add_argument("url", nargs="?")
    asyncio.run(main(handle_url_arg(parser.parse_args(args), parser)))
