"""scripts/decks.py 변환 로직 (네트워크 없이)"""
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import decks as D  # noqa: E402


def raw(i, t, likes, today=0, name=None):
    sl = [{"id": 1, "name": "A", "style": "x"}, {"id": 2, "name": "B", "style": "x"}]
    return {"id": i, "name": name or f"덱{i}", "type": t, "author": {"guest": True, "name": "익명"},
            "likes": likes, "likes_today": today, "body": "긴 설명", "tags": ["x"],
            "order": [{"name": "B"}, {"name": "A"}], "slots": sl, "tr": [0, 6],
            "ult": {"name": "R"}}


class Decks(unittest.TestCase):
    def test_slim_drops_body_and_maps_breakthrough(self):
        d = D.slim(raw(1, "aoe", 5), "popular")
        self.assertNotIn("body", d)
        self.assertEqual(d["brk"], {"B": 6})
        self.assertEqual(d["order"], ["B", "A"])
        self.assertNotIn("today", d)

    def test_pick_top3_per_type(self):
        items = [D.slim(raw(i, "single", i), "popular") for i in range(5)] + [D.slim(raw(9, "pvp", 1), "popular")]
        got = D.pick(items, "popular")
        self.assertEqual([x["id"] for x in got["single"]], [4, 3, 2])
        self.assertEqual(len(got["pvp"]), 1)
        self.assertEqual(got["aoe"], [])

    def test_today_skips_zero_and_sorts_by_today(self):
        items = [D.slim(raw(1, "aoe", 100, 0), "today"), D.slim(raw(2, "aoe", 3, 2), "today"), D.slim(raw(3, "aoe", 50, 1), "today")]
        got = D.pick(items, "today")
        self.assertEqual([x["id"] for x in got["aoe"]], [2, 3])

    def test_merge_rolls_yesterday(self):
        old = {"today": {"date": "2026-12-08", "items": {"aoe": [1]}}, "yesterday": None}
        now = datetime(2026, 12, 9, 6, 0, tzinfo=D.KST)
        m = D.merge(old, [D.slim(raw(1, "aoe", 5), "popular")], [], now)
        self.assertEqual(m["yesterday"]["date"], "2026-12-08")
        self.assertEqual(m["today"]["date"], "2026-12-09")
        m2 = D.merge(m, [D.slim(raw(1, "aoe", 5), "popular")], [], now)
        self.assertEqual(m2["yesterday"]["date"], "2026-12-08", "같은 날 재실행은 어제 유지")


if __name__ == "__main__":
    unittest.main()
