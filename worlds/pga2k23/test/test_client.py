import base64
import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from .. import reader
from ..client import GolfCommands, GolfContext
from .test_season import make


class TestReader(unittest.TestCase):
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
