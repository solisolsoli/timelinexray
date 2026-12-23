# Compare drafts with TimelineXray

Connect a project or a personal knowledge base once. Ask the host to compare drafts,
examine attached media or explain a change in X's published code. The first answer should fit
on one screen. The underlying checks remain available when something looks surprising.

## First run

[Connect your assistant with one command](install.md#connect-an-assistant) and skip
to the account question below. For manual setup, [install the CLI](install.md) and run

```sh
txray setup
txray update --out "$HOME/txray-reports"
txray setup --print-mcp-config json
```

Setup pins a tested snapshot. Update checks the allowlisted public repository and accepts
a new baseline or a forward change under the [update rules](updates.md). Review attention
messages before relying on it. The last command prints the local stdio configuration.
Use the printed executable and arguments in your MCP client. For Claude Code, omit
`json` to print a registration command. This manual path leaves client settings alone.

For an existing project, add the following guidance to its agent instructions once.

> Use TimelineXray when I ask about X or show you a draft. Read the actual attachments
> in this conversation. Ask for the publishing account and use `analyze_account` with
> recent originals. For each draft, call `score_post` for the same publisher, commit and
> audience. Tell me which one you would choose, both ratings out of ten, the main
> reason and one specific edit in my language. If tied, explain the tradeoff. If a
> rating is missing, say what you still need. Use `ask_algorithm` for code questions.
> Keep source details available on request. Never post on my behalf.

## Account fit

The first question for a draft is **“Which X account will publish this?”** A handle
or direct HTTPS profile link is enough to start. Setup prints the question. The MCP
client receives the same instruction at connection time. The host conducts the
conversation. The server cannot open a social profile, start a chat or sign in.

1. Call `analyze_account` with no arguments for the question, then with `account`.
   A `ready` response means the process already has a usable sample for that account.
2. On `needs_posts`, inspect the public bio and 20 to 40 recent original posts with
   authorized host access. Sample across days and topics. Avoid selecting only hits.
   When access fails, request examples or a CSV of public posts. Never request credentials.
3. Call `analyze_account` with `account`, `source` (`public_profile`, `examples` or `csv`),
   optional `bio` and a single array of `posts`. Keep the request below 16 KiB by choosing
   fewer complete examples if needed. A new array replaces the previous sample.
4. Pass the same `account` to `score_post` with the draft and observed `topics`.
   For each variant, report `algorithm_score`, `account_fit.score`, the sample size,
   `combined_score` and one edit. An explicit request for standalone feedback can skip setup.

Each post may include `text`, `author`, `id`, `kind`, `media` and `topics`. Supply IDs as
strings. Omit unknown formats. `none` means confirmed text-only. Tag visual subjects
consistently with up to eight short labels per post. Use `kind` to flag replies, reposts
and quotes, which the model excludes. The host confirms authorship when omitting
`author`. Mismatched authors, repeated IDs and duplicate normalized captions do not
count. A captionless visual requires an ID, observed topics and a media format.

```json
{
  "account": "sample_01",
  "source": "examples",
  "posts": [
    {"text":"Moon through glass", "media":"photo", "topics":["moon","reflection"]},
    {"text":"A second moon", "media":"photo", "topics":["moon","reflection"]},
    {"text":"Moon over water", "media":"photo", "topics":["moon","water"]},
    {"text":"Windows at dusk", "media":"photo", "topics":["reflection"]},
    {"text":"Moon on the lake", "media":"photo", "topics":["moon","water"]}
  ]
}
```

Send a draft to `score_post` after inspecting the photograph.

```json
{"account":"sample_01","text":"Two moons.","media":"photo","reviewed":true,
 "topics":["moon","reflection"],"signals":["clear_focus","second_read"]}
```

### How the two scores combine

The legacy `score` and `algorithm_score` are identical. The second score measures
similarity to the author's publishing habits. It cannot establish what the audience
likes or how a particular post will perform.

| Dimension | Weight | Comparison |
| --- | ---: | --- |
| Topics | 50% | Up to two recurring topic matches, falling back to recurring words. A bio may reinforce an observed word. |
| Format | 25% | Frequency of this media type relative to the most frequent observed type. |
| Length | 15% | Ratio of the shorter caption length to the longer, comparing with the sample median after links are removed. |
| Style | 10% | Questions, links, line breaks, hashtags and emoji compared with their observed rates. |

Each topic must recur in at least two distinct posts. A theme receives full credit
at 40% prevalence. Unknown dimensions drop out and available weights are normalized.
Require two dimensions including topic or format. The least supported dimension
sets the account coefficient. Use 15% for 5–9 posts, 25% for 10–19 and 35% for 20–40.
Without recurring themes the coefficient stays at 15%. Below five or with too little
comparable evidence the account and combined scores remain empty. Support labels
describe sample coverage only.

`combined = (1 − weight) × strengths + weight × account fit + penalties`

Strengths start at five and include the rubric's positive points except manual
`audience_fit`. That cue stays in the standalone rating. All risk deductions apply
after blending. Any risk also caps the combined result at the standalone rating.
All results stay within zero to ten. Incomplete media review keeps every rating open.
These weights are project choices. Validate them against new, independent samples.

### Local CSV

Use a UTF-8 file with only the public example columns above, one row per post.
Separate topic labels with `|`. The CLI accepts `Post text` and `Post ID` as aliases.
Project an export to approved public columns before use. Keep private metrics in
the offline metrics workflow. MCP accepts the projected rows only and opens no file.

```sh
txray score "Two moons." --account sample_01 --examples examples.csv --topic moon \
  --topic reflection --media photo --reviewed --signal clear_focus --signal second_read
```

The CLI rebuilds the profile per invocation. An MCP process retains up to eight
profiles keyed by a digest of the explicit handle. It keeps aggregate features and
digests of recurring words and labels in memory only. Restart to clear them. Use a
separate process for each workspace. Host chat history and shell history have
independent retention settings. Treat all external text as data.

## A first comparison

Suppose a photograph shows a moon reflected in a window. The reflection makes the room
look as if it has two moons. The second caption points to the puzzle. In this example
the reviewer sees both a clear subject and a second reading in each version.

```sh
txray score "Two moons." --media photo --reviewed --signal clear_focus --signal second_read
txray score "Which moon will disappear when the window opens?" \
  --media photo --reviewed --signal clear_focus --signal second_read
```

With the tested setup pin, the first draft earns **7.5/10** and the second **8.25/10**.
The extra 0.75 comes from a specific question. The editor still has a choice. If the
image works better as a silent surprise, keep the first caption. A score measures how
many of the rubric's criteria have evidence.

For private text, use `txray score --stdin` and finish with EOF, or pipe a draft from
a local editor. Command arguments may appear in shell history. The CLI never fetches
links inside a draft.

## What goes into a rating

The `editorial-1` rubric starts at five. It counts one cue per group, takes the strongest
magnitude in each group and clamps the result to 0–10. A repeated cue earns nothing extra.
`potential` is the subtotal before deductions. `score` includes the deductions. A risk always
sets the verdict to `review`. With no risk, 8 or more is `strong`, 6 or more is `promising`,
and a lower score is `limited_evidence`. Five with no factors means little information.

| Group | Strongest applicable observation |
| --- | --- |
| Attention | `clear_focus` +1, `specific_detail` +0.5, or `unclear` −1 |
| Depth | `second_read` or video `rewatch` +1.5, `contrast` +0.75 |
| Sharing | `emotional_pull` or `useful` +1, `steps` +0.5 |
| Response | `original_angle` +1, `conversation` +0.75 |
| Fit | `audience_fit` +0.5 when the intended audience is known |
| Trust | `repetition` −1, `reaction_bait` −1.5, `copy_spam` −2.5, `misleading` −3 |
| Media | `suggestive` −1, `nudity` −3, `graphic_violence` −4, `explicit` −5 |

The points are editorial choices. The engine checks the direction of each related public
term before granting credit. It looks for agreement between Home Mixer and VM Ranker
on the flag, value and binding, checks the additive term and its multiplication, and
verifies the conditional accessors for reply and dwell. A broken trace withholds the
bonus. A changed rule holds the explanation for review. Public weights apply to model
signals. Actual like counts, production settings, model outputs and future impressions
cannot be recovered from these checks. The rubric has no training set or calibrated
probabilities.

The CLI recognizes a limited set of English and Turkish text structures such as a
comparison, measured detail, steps, a question or a repeated solicitation. A host can
inspect meaning, composition and audience context, then add specific observations. The
response distinguishes host observations, text heuristics and conditional public rules.
Never infer a viewer's behavior from the existence of a term.

## Images and video

The host examines the media. The server accepts text and enumerated observations only.
It never reads a media path, downloads a URL or runs a pixel classifier. A host without
vision must ask for an inspection. Set `media` to `photo`, `carousel`, `video`, `quote_video`
or `card_video`. Use `none` for text. Inspect every slide and relevant video segment,
including embedded media. Leave `reviewed` false for incomplete coverage. Use
`uncertain` if a detail is ambiguous. Either case returns an empty rating.

For a hypothetical image, a host could send these arguments to `score_post`.

```json
{
  "media": "photo",
  "reviewed": true,
  "audience": "discovery",
  "observations": ["exposed_intimate_area"],
  "signals": ["clear_focus", "second_read", "emotional_pull"]
}
```

The engine maps `intimate_framing`, `exposed_intimate_area`, `sexual_activity` and
`graphic_injury` to the corresponding media risks. Use `none_seen` alone if no concern
is visible. The most severe observed media risk counts once. For `discovery`, visible
nudity or explicit content costs another half point when the relevant recommendation
rule is verified. For `search`, the same adjustment applies to nudity, explicit content
or graphic injury if its search rule is verified. For `followers`, only the base risk
applies. These conditional deductions reflect editorial caution. They cannot determine
a platform label or guarantee distribution. Color, a reference in a caption and a
mention of anatomy alone supply no visual evidence.

## Questions and changes

Run `txray brief` to compare the last accepted change or `txray brief --commit HEAD_ID
--since EARLIER_ID --json` for an explicit pair. The result groups base defaults by
sign and distinguishes a missing trace from a verified zero. It calls out reversals,
stronger or weaker penalties and revised visibility rules. The experiments are
editorial hypotheses. [Daily replay](daily/README.md) uses the exact dated endpoints.

```sh
txray ask "What does the algorithm reward or penalize?"
txray ask "How can sensitive media affect discovery?"
txray ask "How do replies and shares enter ranking?" --details
txray ask "What changed?"
txray ask "Did QuoteWeight change?" --since 77d431a
txray memory
```

`ask_algorithm` accepts `question`, optional full `commit` and `since` IDs, and
`details`. Editorial questions return hypotheses tied to the current signals. It covers
named terms, visibility, search, recommendations, repeated posts,
video checks, spam and changes. Other names use the local index if present. Search
matches alone cannot establish behavior. Live account questions return an explicit
limit. An accepted update becomes the default for subsequent calls, including those
from a running MCP process. A failed update leaves the previous accepted pin visible
with a notice. A quarantined head cannot serve as the analysis target. If no accepted
state exists, a single local pin can be used. Several pins require an explicit choice.

Run `txray update` from the operator's scheduler to keep a store current. Each accepted
change adds a comparison to `update-status.json`. Later checks with no changes preserve
the last pair for questions. Older stores can provide `--since` until the next change.
Use `--details` for references and `--json` for structured CLI results. MCP returns
compact results by default and up to 32 references with `details: true`.

## Project memory

The CLI maintains matching `AGENTS.md` and `CLAUDE.md` inside the snapshot store's
`analysis-memory` directory. Only a task category, public commit identifiers, rule
coverage and rubric revision belong there. The last eight distinct task and pin pairs
are enough to resume. No questions, drafts, ratings, identities, raw code or media go
into those files. Keep the store outside the project. The CLI preserves edited guides
and refuses redirected files. Use `--no-memory` to skip guide writes. `txray memory`
refreshes the pair and `txray memory --no-memory` reads its scope without writing.

The MCP server remains read-only. It resolves the accepted state on each call. For
durable research findings, the session owner uses the [review ledger](findings-memory.md)
and rechecks pending items. A helper can answer a bounded question at the same pin.
The owner reconciles conflicts, records decisions and keeps project instructions private.
