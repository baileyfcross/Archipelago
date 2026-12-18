"""For a fresh disposable solo room only. Sends all checks and victory."""

import asyncio
import sys
from pathlib import Path
from typing import Protocol, cast

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from worlds.LauncherComponents import Type, components
from worlds.pga2k23.client import GolfCommands, GolfContext, server_loop


class Control(Protocol):
    disabled: bool
    text: str

    def dispatch(self, event: str) -> None: ...


class GolfUI(Protocol):
    score: Control
    action: Control

    def stop(self) -> None: ...


async def wait_for(test):
    async with asyncio.timeout(15):
        while not test():
            await asyncio.sleep(0.03)


async def play():
    assert any(c.display_name == "PGA TOUR 2K23 Client" and c.type == Type.CLIENT and c.func for c in components)
    address = "127.0.0.1:" + sys.argv[1]

    async def connect():
        ctx = GolfContext(address, None)
        ctx.auth = "Golfer"
        ctx.server_task = asyncio.create_task(server_loop(ctx))
        await wait_for(lambda: ctx.season)
        assert ctx.season is not None
        return ctx

    ctx = await connect()
    assert not ctx.history and not GolfCommands(ctx)("/finish")
    assert not GolfCommands(ctx)("/score nope")
    assert GolfCommands(ctx)("/score -1")
    await wait_for(lambda: len(ctx.checked_locations) == 1)
    ctx.exit_event.set()
    await ctx.shutdown()
    ctx = await connect()
    assert ctx.season is not None
    assert ctx.history == [-1] and ctx.season.hole == 2
    gui = "--gui" in sys.argv
    if gui:
        ctx.run_gui()
    ui = cast(GolfUI, ctx.ui)
    try:
        cmd = GolfCommands(ctx)
        for _ in range(900):
            if ctx.season.done:
                break
            await wait_for(ctx.can_score)
            count = len(ctx.history)
            if gui:
                await wait_for(lambda: hasattr(ui, "action") and not ui.action.disabled)
                ui.score.text = "-1"
                ui.action.dispatch("on_release")
                assert not ui.score.text
            else:
                assert cmd("/score -1")
            await wait_for(lambda count=count: len(ctx.history) > count)
            assert not ctx.season.done or not ctx.missing_locations or len(ctx.missing_locations) == 1
        await wait_for(ctx.can_finish)
        assert len(ctx.checked_locations) == len(ctx.server_locations)
        if gui:
            ui.action.dispatch("on_release")
        else:
            assert cmd("/finish")
        await asyncio.sleep(0.5)
        assert ctx.finished_game
        sys.stdout.write(f"PASS: {ctx.season.label()} {len(ctx.checked_locations)} checks and resume\n")
    finally:
        if gui:
            ui.stop()
        ctx.exit_event.set()
        await ctx.shutdown()


if __name__ == "__main__":
    asyncio.run(play())
