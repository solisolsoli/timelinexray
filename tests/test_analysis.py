"""Public-code analysis over synthetic commits, plus CLI and real MCP protocol checks."""

from __future__ import annotations

import io
import json
import unittest
from unittest.mock import patch

from timelinexray.analysis.answer import ask
from timelinexray.analysis.memory import remember
from timelinexray.analysis.rules import verified
from timelinexray.analysis.score import score, text_cues
from timelinexray.analysis.source import (
    BINDING, HOME_BINDING, HOME_PARAMS, PARAMS, SCORER, WEIGHTS, Source,
)
from timelinexray.digest.update import state_path
from timelinexray.errors import InvalidInput, Refused
from timelinexray.mcp.guard import StoreGuard
from timelinexray.mcp.server import Server
from tests.diff_support import set_branch
from tests.mcp_support import call
from tests.support import run_cli
from tests.test_update import _Upstream


def _tree(value: str = "2.0") -> dict[str, bytes]:
    symbols = {"favorite": "1.0", "share": value, "quote": "1.5", "not_interested": "-0.2",
               "report": "-5.0", "mute_author": "-0.7", "retweet": "0.4"}
    declarations = "".join(f'param!({WEIGHTS[k]}, f64, "fixture_{k}", {v});\n'
                           for k, v in symbols.items()).encode()
    bindings = "".join(f"{k}: params.get({WEIGHTS[k]}),\n" for k in symbols).encode()
    terms = "".join(f"apply(scores.{k}_score, weights.{k}),\n" for k in symbols)
    scoring = ("fn apply(score: Option<f64>, weight: f64) -> f64 {\n"
               "    score.unwrap_or(0.0) * weight\n}\n" + terms).encode()
    return {PARAMS: declarations, HOME_PARAMS: declarations, BINDING: bindings,
            HOME_BINDING: bindings, SCORER: scoring}


class AnalysisTest(unittest.TestCase):
    def setUp(self) -> None:
        self.up = _Upstream()
        self.addCleanup(self.up.cleanup)
        self.store = self.up.store
        self.guides = self.store.root / "analysis-memory"
        self.pin = self.up.commit(_tree(), [])
        set_branch(self.up.git_dir, "main", self.pin)
        self.assertEqual(self.up.update().outcome, "baseline")
        self.source = Source(self.store)

    def advance(self, files):
        new = self.up.commit(files, [self.pin])
        set_branch(self.up.git_dir, "main", new)
        self.assertEqual(self.up.update().outcome, "updated")
        return Source(self.store)

    def invoke(self, name, **args):
        server = Server(StoreGuard(self.store.root), log=io.StringIO())
        raw = server.handle_line(json.dumps(call(name, args)).encode())
        return json.loads(raw)["result"]["structuredContent"]

    def test_defaults_require_declarations_and_scoring(self):
        reply = ask(self.source, "ShareWeight")
        self.assertIn("positive public default (2.0)", reply["answer"])
        self.assertEqual(reply["evidence_class"], "PARAM_DEFAULT")
        self.assertEqual(len(reply["evidence"]), 6)
        for span in reply["evidence"]:
            read = self.store.read_span(self.pin, span["path"], span["start_line"], span["end_line"])
            self.assertEqual(read.sha256, span["span_sha256"])
            self.assertIsNone(span["url"])
        self.assertIn("negative public default", ask(self.source, "not interested")["answer"])
        self.assertEqual(ask(self.source, "VideoOpenWeight")["status"], "NOT_FOUND")

    def test_conflicting_component_or_disconnected_term_withholds_bonus(self):
        data = _tree()
        data[HOME_PARAMS] = _tree("3.0")[PARAMS]
        data[SCORER] = data[SCORER].replace(b"apply(scores.quote", b"// apply(scores.quote")
        new = self.advance(data)
        for key in ("share", "quote"):
            self.assertIsNone(new.weight(key))
        self.assertEqual(score(new, signals=["useful", "original_angle"])["score"], 5)
        self.assertEqual(ask(new, "ShareWeight change")["status"], "NOT_FOUND")
        self.assertIn("ShareWeight trace needs review", self.up.status()["analysis"]["weight_changes"])

    def test_updated_no_change_and_negative_direction(self):
        before = score(self.source, signals=["useful"])
        self.assertEqual(before["score"], 6)
        self.assertEqual(ask(self.source, "What changed?")["status"], "NOT_FOUND")
        updated = self.advance(_tree("-0.5"))
        self.assertEqual(self.up.status()["analysis"]["weight_changes"], ["ShareWeight 2.0 → -0.5"])
        self.assertEqual(score(updated, signals=["useful"])["score"], 5)
        self.assertEqual(self.up.update().outcome, "no-change")
        self.assertNotIn("analysis", self.up.status())
        result = ask(Source(self.store), "ShareWeight change")
        self.assertEqual(result["previous"], self.pin)
        self.assertIn("2.0 → -0.5", result["answer"])
        self.assertEqual({s["commit"] for s in result["evidence"]}, {self.pin, updated.commit})
        self.assertEqual(ask(Source(self.store, self.pin), "What changed?")["status"], "NOT_FOUND")

    def test_quarantine_keeps_last_clean_comparison(self):
        accepted = self.advance(_tree("3.0"))
        alternate = self.up.commit(_tree("8.0"), [self.pin])
        set_branch(self.up.git_dir, "main", alternate)
        self.assertEqual(self.up.update().exit_code, 1)
        with self.assertRaises(Refused):
            Source(self.store, alternate)
        chosen = Source(self.store)
        self.assertEqual(chosen.commit, accepted.commit)
        self.assertIn("prior accepted", chosen.notice)
        self.assertEqual(chosen.previous().commit, self.pin)
        self.assertNotIn("analysis", self.up.status())

    def test_changed_rule_withdrawn_even_when_anchor_survives(self):
        # Simulate one reviewed chain, then change a condition on an adjacent line.
        from hashlib import sha256
        from timelinexray.analysis.rules import PROOFS, Rule
        data = _tree()
        data["rule.rs"] = b"// moved\ncheck label\nif enabled\n"
        source = self.advance(data)
        proof = ("rule.rs", "check label", 0, 2, sha256(b"check label\nif enabled\n").hexdigest())
        with (patch.dict(PROOFS, {"sample": proof}),
              patch("timelinexray.analysis.rules.RULES", (Rule("home", "verified", ("sample",)),))):
            self.assertEqual(verified(source, {"home"})["home"][0], "verified")
            data["rule.rs"] = b"check label\nif disabled\n"
            self.pin = source.commit
            after = self.advance(data)
            self.assertFalse(verified(after, {"home"}))
            self.assertEqual(self.up.status()["analysis"]["review"], ["home"])

    def test_abstains_on_live_account_and_missing_rules(self):
        for q in ("How many impressions?", "Am I shadowbanned?", "Will this get likes?",
                  "How does sensitive content work?", "unknownword"):
            with self.subTest(q=q):
                self.assertEqual(ask(self.source, q)["status"], "NOT_FOUND")
        with self.assertRaises(InvalidInput):
            ask(self.source, "  ")

    def test_effect_vs_new_version(self):
        for question in ("How does nudity change visibility?", "Ciplaklik onerilerde neyi degistirir?"):
            self.assertEqual(ask(self.source, question)["topic"], "visibility")
        for question in ("Did nudity detection change?", "Son guncellemede ne degisti?",
                         "What changed?", "ShareWeight change"):
            self.assertEqual(ask(self.source, question)["topic"], "changes")

    def test_editorial_guidance_follows_current_direction(self):
        for q in ("What kinds of posts work?", "Neler daha iyi tutar?", "What should I post?"):
            answer = ask(self.source, q)
            self.assertEqual(answer["evidence_class"], "INFERENCE")
            self.assertIn("pass on", answer["answer"])
        new = self.advance(_tree("-0.5"))
        self.assertNotIn("pass on", ask(new, "What should I post?")["answer"])
        self.assertIn("Cut repeated", ask(new, "What to avoid?")["answer"])
        self.assertEqual(ask(new, "What works? How many views?")["status"], "NOT_FOUND")

    def test_text_only_does_not_claim_visual_evidence(self):
        cues = text_cues("Before and after 15 years in the same room. What changed?")
        self.assertTrue({"specific_detail", "conversation", "contrast"} <= cues)
        self.assertIn("steps", text_cues("First open the drawer then select a blank card."))
        self.assertNotIn("reaction_bait", text_cues("Avoid like and share requests"))
        self.assertNotIn("conversation", text_cues("Why?"))
        self.assertEqual(score(self.source, text="Red, blood, graphic violence and nudity")["score"], 5)
        self.assertLess(score(self.source, text="Like and repost")["score"], 5)

    def test_different_evidence_same_group_counts_once(self):
        item = score(self.source, signals=["useful", "useful", "emotional_pull", "audience_fit"])
        self.assertEqual(item["score"], 6.5)
        self.assertEqual(len(item["factors"]), 2)
        self.assertEqual(item, score(self.source, signals=["audience_fit", "emotional_pull", "useful"]))
        self.assertEqual(score(self.source, text="Like and repost", signals=["misleading"])["score"], 2)
        self.assertEqual(score(self.source, signals=["unclear", "misleading", "explicit"],
                               reviewed=True, media="photo")["score"], 0)

    def test_media_without_complete_observations_abstains(self):
        for media in ("photo", "video", "carousel", "quote_video", "card_video"):
            for reviewed in (True, False):
                result = score(self.source, text="A red field", media=media, reviewed=reviewed,
                               observations=["uncertain"] if reviewed else [])
                self.assertIsNone(result["score"])
                self.assertEqual(result["verdict"], "needs_context")
        for args in ({"signals": ["nudity"]}, {"media": "photo", "signals": ["rewatch"]},
                     {"signals": ["absent"]}, {"signals": ["unclear", "clear_focus"]},
                     {"media": "photo", "reviewed": True, "observations": ["none_seen", "graphic_injury"]}):
            with self.assertRaises(InvalidInput):
                score(self.source, **args)

    def test_risks_applied_to_potential_once(self):
        seen = ["none_seen", "intimate_framing", "exposed_intimate_area", "graphic_injury", "sexual_activity"]
        results = [score(self.source, media="photo", reviewed=True, observations=[name],
                         signals=["useful", "original_angle"]) for name in seen]
        self.assertEqual([r["score"] for r in results], [7, 6, 4, 3, 2])
        self.assertTrue(all(r["potential"] == 7 for r in results))
        self.assertEqual(results[-1]["factors"][0]["origin"], "visual observation")
        self.assertEqual(results[-1]["factors"][0]["basis"], "editorial")
        self.assertEqual(score(self.source, media="video", reviewed=True, observations=seen[1:],
                               signals=["useful", "original_angle"])["score"], 2)

    def test_source_absent_or_ambiguous(self):
        data = _tree()
        data[SCORER] += data[SCORER]
        new = self.advance(data)
        self.assertIsNone(score(new, signals=["useful"])["score"])
        state_path(self.store).unlink()
        with self.assertRaises(InvalidInput):
            Source(self.store)

    def test_cli_privacy_and_guide_history(self):
        args = ["--store", str(self.store.root)]
        self.assertEqual(run_cli(["score", "draft-marker", *args, "--no-memory"])[0], 0)
        self.assertFalse(self.guides.exists())
        for cmd in (["score", "draft-marker"], ["ask", "ShareWeight question-marker"], ["memory"]):
            status, out, err = run_cli([*cmd, *args, "--json"])
            self.assertEqual(status, 0, err)
            self.assertEqual(json.loads(out)["warnings"], [])
        guide = (self.guides / "AGENTS.md").read_bytes()
        self.assertEqual(guide, (self.guides / "CLAUDE.md").read_bytes())
        self.assertIn(b"- score at", guide)
        self.assertIn(b"- ranking at", guide)
        self.assertNotIn(b"marker", guide)
        self.assertIn(self.pin.encode(), guide)
        (self.guides / "CLAUDE.md").write_text("custom")
        with self.assertRaises(Refused):
            remember(self.source, "score")
        self.assertEqual((self.guides / "AGENTS.md").read_bytes(), guide)

    def test_handoff_cannot_escape_store(self):
        self.guides.symlink_to(self.up.root)
        with self.assertRaises(Refused):
            remember(self.source, "score")
        self.assertFalse((self.up.root / "AGENTS.md").exists())

    def test_mcp_output_is_bounded_and_read_only(self):
        result = self.invoke("score_post", text="draft-marker", media="photo", reviewed=True,
                             observations=["exposed_intimate_area"], signals=["useful"])
        self.assertEqual(result["outcome"], "OK", result)
        self.assertEqual(result["data"]["score"], 3)
        self.assertNotIn("draft-marker", json.dumps(result))
        self.assertFalse(result["data"]["evidence"])
        report = self.invoke("ask_algorithm", question="ShareWeight", details=True)
        self.assertEqual(report["data"]["commit"], self.pin)
        self.assertTrue(report["data"]["evidence"])
        self.assertFalse(self.guides.exists())
        self.assertNotEqual(self.invoke("score_post", path="arbitrary")["outcome"], "OK")

    def test_mcp_guard_checks_update_path(self):
        state = state_path(self.store)
        outside = self.up.root / "other.json"
        state.rename(outside)
        state.symlink_to(outside)
        self.assertNotEqual(self.invoke("score_post", text="test")["outcome"], "OK")
