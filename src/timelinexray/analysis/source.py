"""Resolve the accepted snapshot once and read verified bytes for a single question."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite
from typing import Any
from urllib.parse import quote

from ..digest.update import load_state
from ..errors import IntegrityError, InvalidInput, NotFound, Refused, TxrayError
from ..netguard import DEFAULT_UPSTREAM_URL
from ..snapshot import SnapshotStore
from ..span import LineMap, SpanRead, read_span

HOME_PARAMS = "home-mixer/params/param.rs"
HOME_BINDING = "home-mixer/scorers/value_model.rs"
PARAMS = "vm-ranker/params.rs"
BINDING = "vm-ranker/scoring/value_model.rs"
SCORER = "xai-value-model/scoring.rs"
ACCESSOR = "xai-value-model/weights.rs"
# These two terms can add a candidate-specific boost before multiplication.
ACCESSORS = {
    "reply": "04b86534ad8a903647ede755b8ca3bc4e6748ddfd02df052b449f7d98642e29b",
    "dwell": "6be49f558778f95a2d241395948a797cea9a33aac55a622bbbb9d2d2d8a25a7d",
}
WEIGHTS = {
    "favorite": "FavoriteWeight", "reply": "ReplyWeight", "retweet": "RetweetWeight",
    "quote": "QuoteWeight", "share": "ShareWeight", "share_via_dm": "ShareViaDmWeight",
    "share_via_copy_link": "ShareViaCopyLinkWeight", "photo_expand": "PhotoExpandWeight",
    "video_open": "VideoOpenWeight", "post_video": "PostVideoWeight", "click": "ClickWeight",
    "open_link": "OpenLinkWeight", "dwell": "DwellWeight", "follow_author": "FollowAuthorWeight",
    "not_interested": "NotInterestedWeight", "block_author": "BlockAuthorWeight",
    "mute_author": "MuteAuthorWeight", "report": "ReportWeight",
    "not_dwelled": "NotDwelledWeight", "profile_click": "ProfileClickWeight",
}
FULL = re.compile(r"[0-9a-f]{40}")


@dataclass(frozen=True)
class Weight:
    name: str
    literal: str
    spans: tuple[SpanRead, ...]


class Source:
    """A short-lived view. No stored answer or model output is accepted as source."""

    def __init__(self, store: SnapshotStore, commit: str | None = None, *,
                 check: Callable[[], None] = lambda: None,
                 guard_pin: Callable[[str], object] | None = None):
        self.store = store
        self.check = check
        self.state = load_state(store) or {}
        if (not isinstance(self.state.get("quarantined", []), list)
                or not isinstance(self.state.get("last_attempt", {}), dict)
                or not isinstance(self.state.get("last_change", {}), dict)):
            raise IntegrityError("Malformed update state.")
        self.notice = ""
        if commit is None:
            accepted = self.state.get("accepted")
            if accepted:
                if not isinstance(accepted, str) or not FULL.fullmatch(accepted):
                    raise IntegrityError("Invalid accepted snapshot.")
                commit = accepted
                if (self.state.get("last_observed_head") != accepted or
                        (self.state.get("last_attempt") or {}).get("outcome") not in
                        ("updated", "baseline", "no-change")):
                    self.notice = "The last check did not promote a clean update. Using the prior accepted pin."
            elif self.state:
                raise Refused("No accepted snapshot. Inspect the update before choosing a pin.")
            else:
                pins = store.list_pins()
                if not pins:
                    raise NotFound("No local snapshot. Run txray setup, then txray update --out reports.")
                if len(pins) != 1:
                    raise InvalidInput("Several pins, no accepted update. Choose --commit or run txray update.")
                commit = pins[0].commit
                self.notice = "Only a local pin is available. Run txray update to check upstream."
        self.guard_pin = guard_pin
        if guard_pin:
            guard_pin(commit)
        self.pin, self.manifest = store.load_manifest(commit)
        self.commit = self.pin.commit
        if self.state.get("upstream_url") and self.pin.upstream_url != self.state["upstream_url"]:
            raise Refused("The selected snapshot belongs to another upstream.")
        if self.commit in self.state.get("quarantined", []):
            raise Refused("That update is quarantined. Review it before analysis.")
        if self.state.get("accepted") and self.commit != self.state["accepted"]:
            self.notice = "Explicit snapshot. This is not the accepted head."
        self._files: dict[str, tuple[bytes, LineMap, str, str]] = {}
        self._weights: dict[str, Weight | None] = {}

    def previous(self, since: str | None = None) -> Source | None:
        pair = self.state.get("last_change")
        if since is None and isinstance(pair, dict) and pair.get("head") == self.commit:
            prior = pair.get("previous")
            if isinstance(prior, str) and FULL.fullmatch(prior):
                since = prior
        if since is None:
            return None
        return Source(self.store, since, check=self.check, guard_pin=self.guard_pin)

    def load(self, paths: list[str]) -> None:
        wanted = [p for p in dict.fromkeys(paths) if p not in self._files and self.manifest.entry(p)]
        if not wanted:
            return
        self.check()
        _, items = self.store.read_blobs(self.commit, wanted)
        for path, item in items.items():
            if isinstance(item, TxrayError):
                raise item
            entry, data = item
            self._files[path] = data, LineMap.of(data), entry.oid, entry.sha256

    def text(self, path: str) -> str:
        self.load([path])
        if path not in self._files:
            return ""
        return self._files[path][0].decode("utf-8", "replace")

    def span(self, path: str, first: int, last: int) -> SpanRead:
        self.load([path])
        blob, lines, oid, digest = self._files[path]
        return read_span(blob, first, last, commit=self.commit, path=path, blob_oid=oid,
                         line_map=lines, blob_sha256=digest)

    def match(self, path: str, pattern: str) -> tuple[re.Match[str], SpanRead] | None:
        """Fixed program patterns only. Reject ambiguity, fixtures and commented examples."""
        raw = self.text(path).partition("#[cfg(test)]")[0]
        if not raw:
            return None
        code = re.sub(r"/\*.*?\*/", lambda m: "\n" * m[0].count("\n"), raw, flags=re.S)
        code = re.sub(r"//[^\n]*", "", code)
        hits = list(re.finditer(pattern, code, re.M))
        if len(hits) != 1:
            return None
        hit = hits[0]
        return hit, self.span(path, code.count("\n", 0, hit.start()) + 1,
                              code.count("\n", 0, hit.end()) + 1)

    def weight(self, signal: str) -> Weight | None:
        """Require declaration, mapping, use and multiplication in this same snapshot."""
        if signal not in self._weights:
            self._weights[signal] = self._resolve(signal)
        return self._weights[signal]

    def _resolve(self, signal: str) -> Weight | None:
        name = WEIGHTS[signal]
        self.load([PARAMS, HOME_PARAMS, HOME_BINDING, BINDING, SCORER, ACCESSOR])
        declaration = (rf'^[ \t]*param!\(\s*{name}\s*,\s*f64\s*,\s*"([^"\n]+)"\s*,'
                       r'\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*,?\s*\);')
        binding = rf"^[ \t]*{signal}:\s*params\.get\({name}\)\s*,"
        decl, home = self.match(PARAMS, declaration), self.match(HOME_PARAMS, declaration)
        bind, other = self.match(BINDING, binding), self.match(HOME_BINDING, binding)
        if not (decl and bind and home and other):
            return None
        if (decl[0][1] != home[0][1] or not isfinite(float(decl[0][2]))
                or float(decl[0][2]) != float(home[0][2])):
            return None
        field = signal + (r"_weight_for\(candidate\)" if signal in ("dwell", "reply") else "")
        term = self.match(SCORER, rf"\bapply\(\s*scores\.{signal}_score,\s*weights\.{field}\s*,?\s*\)")
        mul = self.match(SCORER, r"^fn apply\(score: Option<f64>, weight: f64\) -> f64 \{\s*"
                         r"score\.unwrap_or\(0\.0\) \* weight\s*\}")
        if not (term and mul):
            return None
        path = [decl[1], home[1], bind[1], other[1], term[1], mul[1]]
        if signal in ACCESSORS:
            body = self.match(ACCESSOR, rf"^[ \t]*pub fn {signal}_weight_for\([^\n]*\n"
                              r"(?:[^\n]*\n){6}[ \t]*\}")
            if not body or body[1].sha256 != ACCESSORS[signal]:
                return None
            path.insert(2, body[1])
        return Weight(name, decl[0][2], tuple(path))

    def cite(self, span: SpanRead) -> dict[str, Any]:
        url = None
        if self.pin.upstream_url == DEFAULT_UPSTREAM_URL:
            url = (f"https://github.com/xai-org/x-algorithm/blob/{span.commit}/"
                   f"{quote(span.path)}#L{span.start_line}-L{span.end_line}")
        return dict(commit=span.commit, path=span.path, start_line=span.start_line,
                    end_line=span.end_line, blob_oid=span.blob_oid,
                    span_sha256=span.sha256, url=url)

    def evidence(self, spans: list[SpanRead]) -> list[dict[str, Any]]:
        unique = {(s.commit, s.path, s.start_line, s.end_line): self.cite(s) for s in spans}
        return list(unique.values())
