"""Synthetic checks for public daily receipts and their continuity."""
import datetime as dt
import json
import runpy
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = runpy.run_path(str(ROOT / "scripts/record_daily.py"))
record, store = MODULE["observation"], MODULE["store"]
A, B = "a" * 40, "b" * 40
DAY = dt.date(2026, 1, 15)


def event(**changes):
    raw = dict(schema="timelinexray/update-status/v1", branch="main",
               upstream=dict(repository=MODULE["REPO"],
                             url="https://github.com/xai-org/x-algorithm.git"),
               observed_at="2026-01-15T15:00:00Z", previous=A, head=A, accepted=A,
               outcome="no-change", observation_succeeded=True, quarantined=[],
               digest_summary=None, notes=["ignored payload"])
    return {**raw, **changes}


class Daily(unittest.TestCase):
    def test_unchanged_and_safe(self):
        row = record(event(), DAY)
        self.assertEqual(row["commits_since_previous"], 0)
        self.assertNotIn("ignored payload", json.dumps(row))

    def test_changed(self):
        digest = dict(old=A, new=B, items_by_class={"unknown": 4, "raw": "untrusted"},
                      range=dict(history_complete=True, relationship="ancestor", commits_in_range=2))
        e = event(head=B, accepted=B, outcome="updated", digest_summary=digest)
        row = record(e, DAY)
        self.assertEqual(row["classified_items"], {"unknown": 4})
        self.assertEqual(row["commits_since_previous"], 2)
        digest["range"]["history_complete"] = False
        with self.assertRaises(ValueError):
            record(e, DAY)

    def test_failed_stale_or_unsafe(self):
        for patch in [dict(observation_succeeded=False), dict(accepted=B), dict(head="bad"),
                      dict(quarantined=[B]), dict(observed_at="2026-01-14T15:00:00Z"),
                      dict(branch="other"), dict(outcome="error"), dict(head=B, accepted=B)]:
            with self.assertRaises(ValueError):
                record(event(**patch), DAY)

    def test_retries_and_lineage(self):
        with tempfile.TemporaryDirectory() as tmp:
            row = record(event(), DAY)
            self.assertEqual(store(tmp, row), store(tmp, row))
            with self.assertRaises(ValueError):
                store(tmp, dict(row, head=B))
            with self.assertRaises(ValueError):
                store(tmp, dict(row, day_utc="2026-01-16", previous=B))

    def test_published_series(self):
        prev = None
        for f in sorted((ROOT / "docs/daily").glob("*.json")):
            row = json.loads(f.read_text("utf-8"))
            self.assertEqual(dt.date.fromisoformat(f.stem).isoformat(), row["day_utc"])
            self.assertEqual(set(row), set(record(event(), DAY)))
            self.assertEqual(row["schema"], MODULE["KEY"])
            self.assertEqual(row["upstream"], MODULE["REPO"])
            for k in ("head", "previous"):
                self.assertRegex(row[k], r"^[0-9a-f]{40}$")
            self.assertEqual(row["source"], f"https://github.com/xai-org/x-algorithm/commit/{row['head']}")
            self.assertEqual(row["commits_since_previous"] == 0, row["previous"] == row["head"])
            self.assertTrue(set(row["classified_items"]).issubset(MODULE["CATEGORIES"]))
            if prev:
                self.assertEqual(prev, row["previous"])
            prev = row["head"]
