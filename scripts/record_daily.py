"""Publishable, allowlisted observations from successful txray update runs."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path

REPO = "xai-org/x-algorithm"
BRANCH = "main"
CATEGORIES = ("parameter-default", "model-config", "scoring-logic", "visibility-rule",
              "registration", "test-only", "unknown")
KEY = "timelinexray/daily/v1"


def number(v):
    if type(v) is not int or v < 0:
        raise ValueError("invalid count")
    return v


def commit(v):
    if not isinstance(v, str) or not re.fullmatch("[0-9a-f]{40}", v):
        raise ValueError("expected a full commit ID")
    return v


def observation(event, day):
    """Require a fresh, successful direct observation. Never copy raw event text."""
    if (event["schema"] != "timelinexray/update-status/v1"
            or event["upstream"]["repository"] != REPO
            or event["upstream"]["url"] != f"https://github.com/{REPO}.git"
            or event["branch"] != BRANCH or event["observation_succeeded"] is not True
            or event["quarantined"]):
        raise ValueError("upstream or observation requires review")
    observed = dt.datetime.fromisoformat(event["observed_at"])
    if observed.utcoffset() != dt.timedelta() or observed.date() != day:
        raise ValueError("expected the UTC day of this observation")
    old, new = commit(event["previous"]), commit(event["head"])
    if new != event["accepted"]:
        raise ValueError("head was not accepted")
    counts = {}
    if old == new:
        if event["outcome"] != "no-change" or event["digest_summary"] is not None:
            raise ValueError("inconsistent no-change event")
        n = 0
    else:
        d = event["digest_summary"]
        if (event["outcome"] != "updated" or not d or (d["old"], d["new"]) != (old, new)
                or d["range"]["history_complete"] is not True
                or d["range"]["relationship"] != "ancestor"):
            raise ValueError("incomplete comparison")
        n = number(d["range"]["commits_in_range"])
        if not n:
            raise ValueError("different pins with zero commits")
        for k in CATEGORIES:
            if k in d["items_by_class"]:
                counts[k] = number(d["items_by_class"][k])
    return dict(schema=KEY, upstream=REPO, branch=BRANCH, day_utc=day.isoformat(),
                previous=old, head=new, commits_since_previous=n, classified_items=counts,
                evidence="SUPPORTED", evidence_class="CODE", scope="public-repository-observation",
                source=f"https://github.com/{REPO}/commit/{new}")


def store(root, row):
    root = Path(root)
    day = dt.date.fromisoformat(row["day_utc"])
    path = root / (day.isoformat() + ".json")
    if root.is_symlink() or path.is_symlink():
        raise ValueError("unexpected link")
    root.mkdir(parents=True, exist_ok=True)
    content = json.dumps(row, sort_keys=True, indent=2) + "\n"
    if path.exists():
        if path.read_text("utf-8") != content:
            raise ValueError("day already recorded with different evidence")
        return path
    files = sorted(root.glob("????-??-??.json"))
    if files:
        last = files[-1]
        if (last.is_symlink() or last >= path or
                json.loads(last.read_text("utf-8"))["head"] != row["previous"]):
            raise ValueError("check the preceding published pin and date")
    with path.open("x", encoding="utf-8") as out:
        out.write(content)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("status", type=Path)
    ap.add_argument("--day", type=dt.date.fromisoformat,
                    default=dt.datetime.now(dt.timezone.utc).date())
    args = ap.parse_args()
    event = json.loads(args.status.read_text("utf-8"))
    row = observation(event, args.day)
    print(store(Path(__file__).resolve().parents[1] / "docs/daily", row).name)


if __name__ == "__main__":
    main()
