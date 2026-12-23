"""Licensing, notices and documented limits (Milestone 6, P7 section 8)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import tomllib
import unittest
import xml.etree.ElementTree as ET

from tests.support import REPO_ROOT

DISCLAIMER = (
    "Independent community analysis of publicly available source code. "
    "Not affiliated with or endorsed by X or xAI."
)
FIGURES = REPO_ROOT / "docs" / "img"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".webp", ".bmp", ".tif",
                  ".tiff", ".pdf", ".ai", ".eps"}


def _tracked_like_files() -> list:
    skip = {".git", "__pycache__", "build", "dist"}
    return [path for path in sorted(REPO_ROOT.rglob("*"))
            if path.is_file() and not skip.intersection(path.relative_to(REPO_ROOT).parts)
            and not any(part.endswith(".egg-info") for part in path.parts)]


class NoticeTest(unittest.TestCase):
    def test_notice_states_license_disclaimer_and_runtime_fetching(self) -> None:
        notice = (REPO_ROOT / "NOTICE").read_text("utf-8")
        for text in ("Apache License, Version 2.0", "SPDX-License-Identifier: Apache-2.0",
                     DISCLAIMER, "fetched at runtime", "it is not vendored",
                     "does not include or redistribute source code",
                     "https://github.com/xai-org/x-algorithm", "docs/img/wordmark.svg",
                     "grants no rights to reuse the X mark", "no third-party runtime dependencies"):
            with self.subTest(text=text):
                self.assertIn(text, notice)

    def test_package_metadata_carries_the_license_files(self) -> None:
        project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text("utf-8"))["project"]
        self.assertEqual(project["license"], "Apache-2.0")
        self.assertEqual(project["license-files"], ["LICENSE", "NOTICE"])
        self.assertEqual(project["dependencies"], [])
        self.assertIn("Apache License 2.0", (REPO_ROOT / "README.md").read_text("utf-8"))

    def test_official_mark_and_outlined_text_are_static(self) -> None:
        root = ET.parse(FIGURES / "wordmark.svg").getroot()
        self.assertEqual([e.tag.rsplit("}", 1)[-1] for e in root.iter()],
                         ["svg", "title", "rect", "g", "path", "path", "path"])
        self.assertEqual(root[1].get("fill"), "#000")
        self.assertEqual(root[2].get("fill"), "#fff")
        mark = root[2][1]
        self.assertRegex(mark.get("transform"), r"^translate\([0-9.]+ [0-9.]+\) scale\([0-9.]+\)$")
        self.assertEqual(hashlib.sha256(mark.get("d").encode("ascii")).hexdigest(),
                         "d1c366ea06b8e2a33559059c127f65b375a7bb41dc203a2f10f26174d7ca7f6c")
        for element in root.iter():
            self.assertLessEqual(set(element.attrib), {"width", "height", "viewBox", "role",
                                                      "aria-labelledby", "id", "fill", "transform", "d"})
        self.assertIn('src="docs/img/wordmark.svg"', (REPO_ROOT / "README.md").read_text("utf-8"))

    def test_images_limited_to_documentation_svg(self) -> None:
        """Only generated diagrams and the static README wordmark are allowed."""
        images = [path for path in _tracked_like_files() if path.suffix.lower() in IMAGE_SUFFIXES]
        others = [str(path.relative_to(REPO_ROOT)) for path in images
                  if path.parent != FIGURES or path.suffix != ".svg"]
        self.assertEqual(others, [])

    def test_figures_are_generated_text_only_diagrams(self) -> None:
        """Diagrams must match the generator. All assets must be plain SVG with
        no script, embedded image, foreign object, link or external reference."""
        spec = importlib.util.spec_from_file_location("make_figures",
                                                      FIGURES / "src" / "make_figures.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        expected = module.render_all()
        committed = {path.name: path.read_text("utf-8") for path in FIGURES.glob("*.svg")}
        self.assertEqual(set(committed), {*expected, "wordmark.svg"})
        for name, data in committed.items():
            with self.subTest(figure=name):
                if name != "wordmark.svg":
                    self.assertEqual(data, expected[name])
                lowered = data.lower()
                for forbidden in ("<script", "<image", "<foreignobject", "href", "<style",
                                  "@import", "logo"):
                    self.assertNotIn(forbidden, lowered)
                self.assertEqual(re.findall(r"https?://[^\"' ]+", data),
                                 ["http://www.w3.org/2000/svg"])
                self.assertIn("<title", data)

    def test_goldens_hold_citations_not_source(self) -> None:
        data = json.loads((REPO_ROOT / "goldens" / "citations.json").read_text("utf-8"))
        for golden in data["goldens"]:
            self.assertLessEqual(len(golden["anchor"]), 80)
            self.assertLessEqual(set(golden), {"id", "source", "commit", "path", "start_line",
                                               "end_line", "anchor", "span_sha256", "expected",
                                               "history"})


class LimitsTest(unittest.TestCase):
    def test_every_known_limit_category_is_documented(self) -> None:
        limits = (REPO_ROOT / "docs" / "limits.md").read_text("utf-8")
        for text in ("Public defaults are not production values", "No model weights",
                     "Lexical parser only", "Tested clients", "untested",
                     "`EXTERNAL_RECHECK`", "A hash chain is not a signature",
                     "runs on GitHub-hosted runners", "Windows is not supported", "stdio only",
                     "not legal advice", "setuptools>=77"):
            with self.subTest(text=text):
                self.assertIn(text, limits)
        for name in ("README.md", "SECURITY.md"):
            with self.subTest(document=name):
                self.assertIn("docs/limits.md", (REPO_ROOT / name).read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
