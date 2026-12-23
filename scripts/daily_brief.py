"""Rebuild a readable brief from the two pinned sources after a daily commit."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from timelinexray.analysis.changes import compare
from timelinexray.analysis.source import FULL, Source
from timelinexray.errors import TxrayError
from timelinexray.netguard import DEFAULT_UPSTREAM_URL, Allowlist
from timelinexray.snapshot import SnapshotStore

UPSTREAM = "https://github.com/xai-org/x-algorithm/commit/"


def pins(path: Path) -> tuple[str, str]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8192:
        raise ValueError("Expected a small daily record.")
    row = json.loads(path.read_bytes())
    if not isinstance(row, dict) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", path.name):
        raise ValueError("Expected a dated record.")
    old, head = row["previous"], row["head"]
    count = row["commits_since_previous"]
    if (row.get("schema") != "timelinexray/daily/v1" or row.get("upstream") != "xai-org/x-algorithm"
            or row.get("branch") != "main" or row.get("day_utc") != dt.date.fromisoformat(path.stem).isoformat()
            or not all(isinstance(v, str) and FULL.fullmatch(v) for v in (old, head))
            or row.get("source") != UPSTREAM + head or type(count) is not int or count < 0
            or (count == 0) != (head == old)):
        raise ValueError("Invalid daily record.")
    return old, head


def replay(path: Path, store: SnapshotStore, *, fetch: bool = False) -> dict:
    previous, head = pins(path)
    if fetch:
        for commit in dict.fromkeys((head, previous)):
            store.pin(commit, allowlist=Allowlist())
    before, after = Source(store, previous), Source(store, head)
    if any(s.pin.upstream_url != DEFAULT_UPSTREAM_URL for s in (before, after)):
        raise ValueError("Daily analysis requires the public upstream.")
    return compare(before, after)


def markdown(day: str, delta: dict) -> str:
    info = delta["interpretation"]
    lines = [f"## TimelineXray · {day}", "",
             f"[{delta['previous'][:9]}]({UPSTREAM}{delta['previous']}) → "
             f"[{delta['head'][:9]}]({UPSTREAM}{delta['head']})", ""]
    if delta["previous"] == delta["head"]:
        lines.append("No new upstream commit in this observation.")
    else:
        lines.append(f"{delta['changed_files']} changed paths. "
                     f"The engine verified {len(info['terms'])} additive terms at the new pin.")
        if not delta["weight_changes"] and info["terms"]:
            lines.append("The tracked public base defaults held steady.")
        lines.extend("- " + message for message in info["movements"])
        for key, pair in info["rules"].items():
            if pair["previous"] and pair["current"]:
                lines.extend(["", f"**{key}**", "", "Earlier — " + pair["previous"],
                              "", "Current — " + pair["current"]])
            elif pair["current"]:
                lines.append(f"- Now verifiable ({key}) — " + pair["current"])
            else:
                lines.append(f"- {key} needs review. The prior explanation no longer verifies.")
    lines.extend(["", "### What affects the additive score", "", info["scope"], ""])
    for key, label in (("positive", "Positive"), ("negative", "Negative"),
                       ("zero", "Zero"), ("unresolved", "Unverified")):
        values = info["directions"][key]
        if values:
            lines.append(f"- **{label}** — " + ", ".join(s.replace("_", " ") for s in values))
    if info["conditional"]:
        lines.extend(["", info["conditional"]])
    if info["experiments"]:
        lines.extend(["", "### Editorial tests", "", *("- " + s for s in info["experiments"])])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--store", type=Path, help="offline replay from existing pins")
    mode.add_argument("--ci", action="store_true", help="fetch public pins in a disposable store")
    parser.add_argument("--day", type=dt.date.fromisoformat, help="defaults to the latest committed day")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    daily = ROOT / "docs" / "daily"
    try:
        path = daily / f"{args.day.isoformat()}.json" if args.day else max(daily.glob("????-??-??.json"))
        if args.ci:
            with tempfile.TemporaryDirectory() as tmp:
                delta = replay(path, SnapshotStore(tmp), fetch=True)
        else:
            delta = replay(path, SnapshotStore(args.store))
        print(json.dumps(delta, sort_keys=True) if args.json else markdown(path.stem, delta))
        return 0
    except (OSError, ValueError, KeyError, TypeError, TxrayError):
        print("Daily brief unavailable. Check the dated record and pin both public revisions.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
