"""Run only against the disposable room described in README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from smoke import GolfCommands, GolfContext, asyncio, server_loop, wait_for


async def run():
    players = []
    try:
        for name in ("Golfer", "Rival"):
            c = GolfContext("127.0.0.1:38363", None)
            players.append(c)
            c.auth = name
            c.server_task = asyncio.create_task(server_loop(c))
            await wait_for(lambda c=c: c.season)
        async with asyncio.timeout(90):
            while not all(p.finished_game for p in players):
                for p in players:
                    if p.can_score():
                        assert GolfCommands(p)("/score -1")
                    elif p.can_finish():
                        assert GolfCommands(p)("/finish")
                await asyncio.sleep(0.04)
        await asyncio.sleep(0.5)
        assert all(not p.missing_locations for p in players)
        assert any(i.player != p.slot for p in players for i in p.items_received)
        sys.stdout.write(f"PASS: paired goals and remote items {[len(p.checked_locations) for p in players]}\n")
    finally:
        for p in players:
            p.exit_event.set()
            await p.shutdown()


if __name__ == "__main__":
    asyncio.run(run())
