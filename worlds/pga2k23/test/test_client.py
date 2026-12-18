import base64
import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

from NetUtils import ClientStatus

from .. import client, reader
from ..client import GolfCommands, GolfContext
from ..tour import EVENTS
from .test_season import make


class TestReader(unittest.TestCase):
    def test_bmw_course_name(self):
        course = dict(EVENTS)["BMW Championship"]
        self.assertEqual(course, "Wilmington CC South")
        self.assertTrue(reader.matches("Wilmington CC South", course))
        self.assertTrue(reader.matches("Wilmington Country Club South", course))
        self.assertTrue(reader.matches("Wilmington CC", course))
        self.assertFalse(reader.matches("Wilmington CC North", course))

    def test_stroke_limit_uses_saved_score_or_round_total(self):
        par_hole = {"complete": True, "IsComplete": True, "par": 5, "score": 5, "shots": []}
        capped = {"complete": False, "IsComplete": False, "par": 3, "score": 10, "exceededLimit": True}
        unplayed = {**par_hole, "complete": False, "IsComplete": False, "score": 0}
        rows = [par_hole, capped, par_hole, unplayed]
        card = {"score": 20, "shotInProgress": False}
        self.assertEqual(reader.score_values(card, rows), (0, 7, 0))
        capped["score"] = 0
        self.assertEqual(reader.score_values(card, rows), (0, 7, 0))
        self.assertEqual(reader.score_values({**card, "score": 10}, rows), (0,))
        self.assertEqual(reader.score_values({**card, "shotInProgress": True}, rows), (0,))
        self.assertEqual(reader.score_values(card, [par_hole, capped, capped, par_hole]), (0,))
        self.assertEqual(reader.score_values(card, [par_hole, capped, unplayed]), (0,))
        self.assertEqual(reader.score_values({**card, "complete": True, "score": 15}, [par_hole, capped]), (0, 7))
        capped["exceededLimit"] = False
        self.assertEqual(reader.score_values(card, rows), (0,))

    def test_partial_card(self):
        def pack(data):
            return gzip.compress(json.dumps(data).encode("utf-16-le"))

        with TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.data"
            hole = {"complete": True, "IsComplete": True, "score": 4, "par": 5}
            card = {
                "courseName": "TPC Summerlin",
                "courseId": "a",
                "windSeed": 1,
                "holes": [hole, {**hole, "IsComplete": False}] + [hole] * 7,
            }
            save = pack({"binaryData": {"CourseScorecard": base64.b64encode(pack(card)).decode()}})
            path.write_bytes(save)
            self.assertEqual(reader.read(path)[2], (-1,))
            path.write_bytes(save[:-1])
            with self.assertRaises(ValueError):
                reader.read(path)
            self.assertFalse(reader.matches("TPC Summerlin II", "TPC Summerlin"))


class TestScores(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        c = self.client = GolfContext(None, None)
        c.slot = 1
        c.key = "PGA3_0_1"
        c.history = []
        c.season = make(length=1)
        c.timeout_seconds = 0.05
        self.commands = GolfCommands(c)

    async def asyncTearDown(self):
        self.client.exit_event.set()
        await self.client.shutdown()

    async def test_preview(self):
        cmd = self.commands
        card = (("course", 3), "TPC Summerlin", (-1, 0))
        with (
            patch.object(reader, "profile", return_value=Path("Profiles1234.data")),
            patch.object(reader, "read", return_value=card) as read,
            patch.object(self.client, "submit") as submit,
        ):
            self.assertTrue(cmd("/watch"))
            self.assertFalse(cmd("/auto"))
            read.return_value = (("course", 4), *card[1:])
            self.assertFalse(cmd("/catchup"))
            submit.assert_not_called()
            self.assertTrue(cmd("/watch"))
            self.assertTrue(cmd("/catchup"))
            self.assertFalse(cmd("/catchup"))
            submit.assert_called_once_with([-1, 0])
            read.return_value = (*card[:2], (0,) * 10)
            self.assertFalse(cmd("/watch"))

    async def test_auto_waits_when_stroke_limit_temporarily_disappears(self):
        c = self.client
        assert c.season is not None
        c.season.record(7)
        c.checked_locations = c.season.checked.copy()
        c.history = [7]
        stamp, prior = reader.progress(c.season)
        initial = (("course", 3), "TPC Summerlin", prior)
        partial = (*initial[:2], ())
        restored = (*initial[:2], (7, 0))
        changed_round = (("course", 4), initial[1], restored[2])
        with (
            patch.object(client.asyncio, "sleep", new_callable=AsyncMock),
            patch.object(
                client.asyncio,
                "to_thread",
                side_effect=[
                    partial,
                    partial,
                    restored,
                    restored,
                    changed_round,
                    changed_round,
                ],
            ) as read,
            patch.object(self.commands, "_cmd_score", return_value=True) as score,
            patch.object(self.commands, "output") as output,
        ):

            def accept(delta):
                self.assertEqual(read.await_count, 4)
                assert c.season is not None
                c.season.record(int(delta))
                c.history.append(int(delta))
                c.checked_locations = c.season.checked.copy()
                return True

            score.side_effect = accept
            await self.commands.monitor(Path("Profiles1234.data"), initial, stamp, 1)
            score.assert_called_once_with("0")
            output.assert_any_call("The game saved a different course or round. Auto scoring stopped. Run /watch.")

    async def test_submit_goal_without_tour_passes(self):
        c = self.client
        season = c.season = make(goal=2, length=1, rounds=2)
        c.server_locations = {
            client.code(event, hole) for event in season.events for hole in range(1, season.holes + 1)
        }
        c.checked_locations = c.server_locations.copy()
        c.missing_locations = set()
        self.assertEqual(c.passes, 0)
        self.assertFalse(self.commands("/finish"))
        for _ in range(len(season.events) * season.holes * season.rounds):
            season.record(-1)
        self.assertTrue(season.done)
        self.assertEqual(season.checked, c.server_locations)
        missing = next(iter(c.server_locations))
        c.missing_locations.add(missing)
        c.checked_locations.remove(missing)
        self.assertFalse(self.commands("/finish"))
        c.missing_locations.clear()
        c.checked_locations.add(missing)
        with patch.object(c, "send_msgs", new_callable=AsyncMock) as send:
            self.assertTrue(self.commands("/finish"))
            self.assertFalse(self.commands("/finish"))
            await client.asyncio.sleep(0)
            send.assert_awaited_once_with([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])

    async def test_lost_reply_and_stale_writer(self):
        c = self.client
        remote = []
        requests = []

        async def server(messages):
            msg = messages[0]
            requests.append(msg["cmd"])
            if msg["cmd"] == "Set":
                remote.extend(msg["operations"][0]["value"])
                return
            c.history = remote.copy()
            assert c.response
            c.response.set()

        with patch.object(c, "send_msgs", server):
            self.assertTrue(self.commands("/score -1"))
            self.assertFalse(self.commands("/score -1"))
            assert c.writer
            await c.writer
            self.assertEqual(requests, ["Get", "Set", "Get"])
            self.assertEqual(c.history, [-1])
            remote.append(1)
            c.submit([0])
            assert c.writer
            await c.writer
            self.assertEqual(remote, [-1, 1])
            self.assertEqual(requests.count("Set"), 1)
            self.assertFalse(c.busy)

    async def test_corrupt_history(self):
        c = self.client
        c.stored_data["PGA3_0_1"] = "invalid"
        c.on_package("Retrieved", {"keys": {"PGA3_0_1": "invalid"}})
        self.assertFalse(c.can_score())
