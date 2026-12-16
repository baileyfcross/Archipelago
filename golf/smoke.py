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
    ctx = GolfContext("127.0.0.1:38351", None)
    ctx.auth = "Golfer"
    ctx.server_task = asyncio.create_task(server_loop(ctx))
    gui = "--gui" in sys.argv
    if gui:
        ctx.run_gui()
    try:
        await wait_for(lambda: ctx.slot)
        assert len(ctx.missing_locations) == 27
        cmd = GolfCommands(ctx)
        assert not cmd("/finish")
        assert not cmd("/hole 2 1")
        for i in range(27):
            command = f"/hole {i // 9 + 1} {i % 9 + 1}"
            if gui:
                await wait_for(lambda: getattr(ctx.ui, "next_command", None) == command)
                ctx.ui.action.dispatch("on_release")
            else:
                assert cmd(command), command
            await wait_for(lambda: len(ctx.checked_locations) == i+1 and len(ctx.items_received) >= i+1)
            assert not cmd(command)
        if gui:
            await wait_for(lambda: ctx.ui.next_command == "/finish")
            ctx.ui.action.dispatch("on_release")
        else:
            assert cmd("/finish")
        await asyncio.sleep(.6)
        assert ctx.finished_game
        print("PASS: launcher registration, 27 server checks, item delivery and goal submission")
    finally:
        if gui:
            ctx.ui.stop()
        ctx.exit_event.set()
        await ctx.shutdown()


if __name__ == "__main__":
    asyncio.run(play())
