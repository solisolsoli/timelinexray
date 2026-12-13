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
