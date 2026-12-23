"""Recompute decisions from pins including missing paths, sign flips and no-change days."""

from __future__ import annotations

import json
import runpy
import tempfile
import unittest
from pathlib import Path

from timelinexray.analysis.answer import ask
from timelinexray.analysis.changes import compare, describe
from timelinexray.analysis.insights import interpret
from timelinexray.analysis.source import HOME_PARAMS, SCORER, Source
from timelinexray.analysis.score import score
from timelinexray.errors import InvalidInput
from tests.diff_support import set_branch
from tests.support import REPO_ROOT, run_cli
from tests.test_analysis import _tree
from tests.test_update import _Upstream

DAILY = runpy.run_path(str(REPO_ROOT / "scripts" / "daily_brief.py"))


class ReadingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.up = _Upstream()
        cls.addClassCleanup(cls.up.cleanup)
        first = cls.up.commit(_tree(), [])
        set_branch(cls.up.git_dir, "main", first)
        cls.up.update()
        cls.base = Source(cls.up.store)
        second = cls.up.commit(_tree("-1.25"), [first])
        set_branch(cls.up.git_dir, "main", second)
        cls.up.update()
        cls.changed = Source(cls.up.store)
        cls.automatic = cls.up.status()["analysis"]

    def pin(self, data):
        commit = self.up.commit(data, [self.changed.commit])
        set_branch(self.up.git_dir, "main", commit)
        self.up.store.pin(commit, self.base.pin.upstream_url, allowlist=self.up.allowlist)
        return Source(self.up.store, commit)

    def test_update_interprets_a_reversal_and_withdraws_the_bonus(self):
        info = self.automatic["interpretation"]
        self.assertEqual(info["terms"]["share"]["movement"], "sign reversed to negative")
        self.assertIn("share", info["directions"]["negative"])
        self.assertNotIn("share", info["directions"]["positive"])
        self.assertNotIn("positive share term", str(info["experiments"]))
        self.assertIn("sign reversed", describe(self.automatic))
        self.assertEqual(score(self.base, signals=["useful"])["score"], 6)
        self.assertEqual(score(self.changed, signals=["useful"])["score"], 5)
        self.assertEqual(compare(self.base, self.changed), self.automatic)

    def test_zero_is_different_from_missing_or_conflicting(self):
        zero = self.pin(_tree("0.0"))
        info = interpret(zero, self.changed)
        self.assertIn("share", info["directions"]["zero"])
        self.assertIn("now zero", info["terms"]["share"]["movement"])
        for key in (HOME_PARAMS, SCORER):
            files = _tree("0.0")
            files[key] = b"// missing\n"
            lost = interpret(self.pin(files), zero)
            self.assertIn("share", lost["directions"]["unresolved"])
            self.assertNotIn("share", lost["terms"])
            self.assertIn("no longer verifies", str(lost["movements"]))

    def test_stronger_and_weaker_penalties_are_distinct(self):
        for value, word in (("-2.0", "stronger penalty"), ("-0.1", "weaker penalty")):
            info = interpret(self.pin(_tree(value)), self.changed)
            self.assertEqual(info["terms"]["share"]["movement"], word)
        for value, word in (("4.0", "stronger positive"), ("1.0", "weaker positive")):
            info = interpret(self.pin(_tree(value)), self.base)
            self.assertIn(word, info["terms"]["share"]["movement"])

    def test_question_and_cli_use_the_same_source(self):
        for question in ("What does the algorithm reward or penalize?", "Neye puan veriyor?"):
            result = ask(self.changed, question)
            self.assertIn("Subtracts", result["answer"])
            self.assertTrue(result["evidence"])
            self.assertEqual(result["evidence_class"], "PARAM_DEFAULT")
        result = ask(self.changed, "How many views will my post get if the model rewards it?")
        self.assertEqual(result["status"], "NOT_FOUND")
        self.assertEqual(ask(self.changed, "dormant in-network terms")["status"], "NOT_FOUND")
        code, out, err = run_cli(["brief", "--no-memory", "--json", "--store", str(self.up.store.root)])
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["data"]["interpretation"], self.automatic["interpretation"])

    def test_no_change_day_does_not_replay_yesterdays_changes(self):
        delta = compare(self.changed, self.changed)
        self.assertFalse(delta["interpretation"]["movements"])
        message = DAILY["markdown"]("2000-01-01", delta)
        self.assertIn("No new upstream commit", message)
        self.assertNotIn("sign reversed", message)
        self.assertIn("Negative", message)

    def test_daily_record_cannot_supply_the_interpretation_or_redirect_fetch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "2000-01-01.json"
            record = dict(schema="timelinexray/daily/v1", day_utc=path.stem, branch="main",
                          head=self.changed.commit, previous=self.base.commit, upstream="xai-org/x-algorithm",
                          commits_since_previous=1, source=DAILY["UPSTREAM"] + self.changed.commit,
                          interpretation="untrusted-marker")
            path.write_text(json.dumps(record))
            self.assertEqual(DAILY["pins"](path), (self.base.commit, self.changed.commit))
            with self.assertRaises(ValueError):
                DAILY["replay"](path, self.up.store)
            for field, value in (("branch", "other"), ("day_utc", "1999-01-01"), ("previous", "unverified"),
                                 ("commits_since_previous", 0), ("source", "https://example.invalid")):
                path.write_text(json.dumps({**record, field: value}))
                with self.assertRaises(ValueError):
                    DAILY["pins"](path)

    def test_missing_question_cannot_trigger_a_brief(self):
        with self.assertRaises(InvalidInput):
            ask(self.base, "")
