# Daily upstream observations

Each dated JSON file records one successful observation of the public
[x-algorithm repository](https://github.com/xai-org/x-algorithm). Open its
`source` link to inspect the pinned revision. A zero means the two observed
heads matched. A missing date means there is no published observation for
that date. Live settings and deployments remain unknown.

`commits_since_previous` covers the entire interval between pins, including
gaps. On changes, `classified_items` contains a subset of the mechanical
digest counts. A single commit can produce many items. Review the cited
code before drawing conclusions about ranking.

Run `txray update` with the snapshot store and output directory outside the
checkout. Use the preceding published head for the comparison. Then run
`python scripts/record_daily.py /path/to/update-status.json` on the UTC day
of observation. It validates the upstream, date, pins, comparison and
continuity, then writes an allowlisted record. Failed or ambiguous checks
require review. Repeating the same input is safe. The tool never pushes.

## After the commit

On a push to the main branch, one Linux CI job reads the newest dated record and
pins the two public revisions in a temporary store. It computes the analysis from
the source and places a brief in the [Actions run summary](https://github.com/solisolsoli/timelinexray/actions/workflows/ci.yml).
The job has read-only permissions. It never commits a second file. A zero-change day
keeps the current signal map and reports no new commit. A missing or invalid source
fails the analysis. No guessed effect replaces missing evidence.

To reproduce a particular day from a checkout, use an existing store containing both
public pins and pass the date printed on the record.

```sh
python scripts/daily_brief.py --store "$TXRAY_STORE" --day 2026-12-23
python scripts/daily_brief.py --store "$TXRAY_STORE" --day 2026-12-23 --json
```

For the latest accepted change in a local store, run `txray brief`. A user can
also ask the connected assistant what changed and which signals add to or subtract
from the base score. [How the interpretation works](../analysis.md#questions-and-changes).
