"""Pure Python season tests. No Archipelago installation required."""

import sys
import types
import unittest
from pathlib import Path

pkg = types.ModuleType("offline_golf")
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "worlds" / "pga2k23")]
sys.modules[pkg.__name__] = pkg

if __name__ == "__main__":
    unittest.main(module="offline_golf.test.test_season")
