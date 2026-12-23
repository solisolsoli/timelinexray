<h1 align="center"><img src="docs/img/wordmark.svg" alt="Timeline X ray" width="100%"></h1>

<p align="center"><strong>Compare two drafts for your X account. Ask why one scores higher.</strong></p>
<p align="center"><a href="#quick-start">Connect your assistant</a> · <a href="#compare-drafts">See an example</a> · <a href="docs/daily/">Daily changes</a> · <a href="docs/README.md">Documentation</a></p>

TimelineXray is a local MCP server and command-line tool. It reads
[X’s public recommendation code](https://github.com/xai-org/x-algorithm) so your assistant
can explain ranking signals, flag potential visibility issues and compare a draft with
posts you’ve published. No X API key or account password is required.

## Quick start

**Paste this into an assistant that can run local commands.**

```text
Add https://github.com/solisolsoli/timelinexray as a local MCP server for this assistant.
Follow its Quick start. Keep existing connections. Verify the tools, then ask which X account I publish from.
```

**Or run one command.** Choose the client you already use on macOS or Linux.
The [installer](install.sh) checks for Python 3.11+ with SQLite FTS5 and Git 2.38+,
installs `txray`, fetches and indexes the public code, then registers a read-only server.

**Codex**

```sh
curl -fsSL https://raw.githubusercontent.com/solisolsoli/timelinexray/main/install.sh | sh -s -- --connect codex
```

**Claude Code**

```sh
curl -fsSL https://raw.githubusercontent.com/solisolsoli/timelinexray/main/install.sh | sh -s -- --connect claude-code
```

Open a new session and ask **“How does X handle sensitive media in Home and Search?”**
For other local MCP clients, [get the JSON configuration](docs/install.md#connect-an-assistant).
You can also [inspect the script first](docs/install.md#inspect-first) or [use the CLI](REFERENCE.md#quick-start).

## Compare drafts

Imagine a photograph of the moon reflected in a window. The picture stays the same.
Only the caption changes.

| Caption | Algorithm fit | Why |
| --- | ---: | --- |
| Two moons. | **7.5/10** | The viewer discovers the reflection unaided. |
| Which moon will disappear when the window opens? | **8.25/10** | The question invites a second look at the glass. |

[Reproduce the comparison](docs/analysis.md#a-first-comparison). The first caption keeps
the surprise intact. The second gives a reader a reason to pause.

For a personal comparison, give your assistant a handle or a public profile link. It can
look at recent original posts with your permission or ask for examples or a CSV if the
profile is unavailable.

| What you get | What it measures |
| --- | --- |
| **Algorithm fit / 10** | How the draft lines up with signals and risks in the public code. |
| **Account fit / 10** | How closely the topic, format, length and voice match your posts. |
| **Combined score / 10** | How the two ratings balance when enough examples are available. Media risk deductions still apply in full. |

Your assistant examines attachments before scoring. TimelineXray uses those observations
and [its own scoring rules](docs/analysis.md). X’s live decisions and future impressions
remain unknown. The server cannot sign in to X or publish posts.

## How it works

Ask **“What changed since the last update?”** TimelineXray compares two saved versions,
checks which public defaults moved and shows where a rule applies. A change to video
processing alone says little about how X treats a still photo.

- **Follow the source.** Each [daily record](docs/daily/) links to the exact revision of
  [`xai-org/x-algorithm`](https://github.com/xai-org/x-algorithm). For example, compare the
  [December 23 observation](docs/daily/2026-12-23.json) with the
  [search rules it read](https://github.com/xai-org/x-algorithm/blob/7e15606a396122627075f34345461fa9090c8ac2/visibility-filtering/rules/search_rules.rs#L24-L31).
- **Check the explanation.** Ask for the file and lines behind an answer. The server
  reads the pinned Git objects and flags older findings when the cited text changes.
- **Refresh your local copy.** Run `txray update --out "$HOME/txray-reports"` and then
  `txray brief`. The first successful check sets a baseline. Later checks compare it with
  new public code. The [read-only MCP server](docs/mcp.md) uses the last accepted revision.

<details>
<summary>See how a finding is checked against a new revision</summary>

<picture>
  <source media="(max-width: 700px) and (prefers-color-scheme: dark)" srcset="docs/img/overview-narrow-dark.svg">
  <source media="(max-width: 700px)" srcset="docs/img/overview-narrow-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/overview-dark.svg">
  <img src="docs/img/overview-light.svg" width="100%" alt="Four steps. 1: the published repository is pinned at commit 92f0918. 2: an exact span, line 347 of home-mixer/params/param.rs, is read from the git blob with its SHA-256 and the anchor ClickWeight. 3: a finding says the public default of ClickWeight is 0.3 at that commit and is reviewed by a different reviewer. 4: at the newer commit ed78e06 the cited bytes are gone, so the finding becomes STALE and goes back to review.">
</picture>

**The idea in one example.** At commit `92f0918` the published code declares
`ClickWeight` in `home-mixer/params/param.rs` with the public default `0.3` (line 347). A
finding records that and cites those exact bytes. At the newer commit `ed78e06` the line
reads `0.274` (now line 492), so TimelineXray marks the finding `STALE` instead of letting
it quietly stay "true". Someone then re-reads both spans and decides.

</details>

## Documentation

[Scoring and account fit](docs/analysis.md) · [All 16 MCP tools](docs/mcp.md) · [Commands and examples](REFERENCE.md#commands) · [Agent setup](docs/agents/) · [Limits](docs/limits.md)

TimelineXray is in public alpha. See the [changelog](CHANGELOG.md) for changes on `main`
and [contributing guide](CONTRIBUTING.md) for tests and review.

## Source and license

Independent community analysis of publicly available source code. Not affiliated with or endorsed by X or xAI.

TimelineXray’s original code uses the [Apache License 2.0](LICENSE). Upstream code is
fetched at runtime from [X’s public repository](https://github.com/xai-org/x-algorithm)
and retains its own [license](https://github.com/xai-org/x-algorithm/blob/main/LICENSE)
and notices. The X mark in the heading belongs to X Corp. See [NOTICE](NOTICE) for
attribution and trademark scope.
