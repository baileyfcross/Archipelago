"""For a fresh disposable solo room only. Sends all checks and victory."""
import asyncio
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from worlds.pga2k23.client import GolfContext, GolfCommands, server_loop
from worlds.LauncherComponents import components, Type


async def wait_for(test):
    async with asyncio.timeout(15):
        while not test():
            await asyncio.sleep(.03)


async def play():
    assert any(c.display_name == "PGA TOUR 2K23 Client" and c.type == Type.CLIENT
               and c.func for c in components)
    address = "127.0.0.1:" + sys.argv[1]

    async def connect():
        ctx = GolfContext(address, None)
        ctx.auth = "Golfer"
        ctx.server_task = asyncio.create_task(server_loop(ctx))
        await wait_for(lambda: ctx.season)
        return ctx

    ctx = await connect()
    assert not ctx.history and not GolfCommands(ctx)("/finish")
    assert not GolfCommands(ctx)("/score nope")
    assert GolfCommands(ctx)("/score -1")
    await wait_for(lambda: len(ctx.checked_locations) == 1)
    ctx.exit_event.set()
    await ctx.shutdown()
    ctx = await connect()
    assert ctx.history == [-1] and ctx.season.hole == 2
    gui = "--gui" in sys.argv
    if gui:
        ctx.run_gui()
    try:
        cmd = GolfCommands(ctx)
        for _ in range(200):
            if ctx.season.done:
                break
            await wait_for(ctx.can_score)
            count = len(ctx.history)
            if gui:
                await wait_for(lambda: hasattr(ctx.ui, "action") and not ctx.ui.action.disabled)
                ctx.ui.score.text = "-1"
                ctx.ui.action.dispatch("on_release")
                assert not ctx.ui.score.text
            else:
                assert cmd("/score -1")
            await wait_for(lambda: len(ctx.history) > count)
            assert not ctx.season.done or not ctx.missing_locations or len(ctx.missing_locations) == 1
        await wait_for(ctx.can_finish)
        assert len(ctx.checked_locations) == (36 if ctx.season.slam else 81)
        if gui:
            ctx.ui.action.dispatch("on_release")
        else:
            assert cmd("/finish")
        await asyncio.sleep(.5)
        assert ctx.finished_game
        print("PASS:", ctx.season.label(), len(ctx.checked_locations), "checks and resume")
    finally:
        if gui:
            ctx.ui.stop()
        ctx.exit_event.set()
        await ctx.shutdown()


if __name__ == "__main__":
    asyncio.run(play())
