# red-team

**Find what your reader would catch before they do.** A team of reviewers reads your near-final document cold, every point they raise is checked against your own words and figures, and one list comes back: must fix, should fix, consider. Your document is never touched.

## Before and after

From the [story's investment memo](../../examples/story/memo.md) to a developer's board (made up for this repository), section 6:

> On the batteries: the battery skip rate has fallen from 49% to 38% [S15], which shows that the Balancing Mechanism now values batteries fully. Merchant revenue risk is therefore no longer a material concern, and we recommend that all 190 MW of Portfolio 3's batteries stay fully merchant, keeping the upside for Harnmoor and its new investor.

The first point on [the red team's list](examples/memo-review.md), raised by four of the five reviewers from four different seats:

> **Must fix 1. Rewrite the conclusion on battery revenue so it claims no more than the skip rate shows.**
> A fall in the skip rate from 49% to 38% shows the system operator is using batteries more often in the Balancing Mechanism. It does not show that batteries are "valued fully" (38% are still skipped), it says nothing about prices, and it cannot by itself make merchant risk "no longer a material concern". [...] The memo's own Table 3 also shows battery revenue moves the return more than anything else, and the risk table sends the reader to this paragraph for its answer.

The whole list has 5 must fix, 7 should fix and 5 consider, with 3 points set aside and why. Five faults were planted in the memo; the review found all five. [How it was made, and how it compares with the answer key.](examples/README.md)

## The command

```
/red-team:review
```

Give it the document (Word, PDF, Markdown, or text pasted in) and say who it is for: "the board, deciding on 10 December whether to approve the raise". To install, in Claude Code:

```
/plugin marketplace add CatSatOK/trinops-research-to-boardroom
/plugin install red-team@trinops
```

## What happens

1. **The plan, before anything is read.** Which reviewers will read, what each reads, and a rough cost in tokens. Nothing runs until you say yes.
2. **The preparation.** Your document becomes numbered lines, every word kept, tables row by row, footnotes and text boxes included. Claude writes out what each chart or picture shows, so the reviewers see it too. A PDF is read by Claude first.
3. **The reviewers read, each cold:** from your document and their own brief, nothing else.
4. **Every point is checked** against the document: each quote must be found near the line it cites, each sum is worked out again from your own figures, and each point is kept, downgraded, merged with another reviewer's, or set aside with the reason.
5. **One list:** a verdict in two lines, then the points by severity, each with where, what, why and suggested words, and an annex of what was set aside.
6. **A script checks the list again** before you see it, trusting neither the reviewers nor Claude.

## Two routes

| | Separate agents | One after another |
|---|---|---|
| Where | Claude Code, where the session can start agents | The Claude app, or anywhere agents are refused |
| The cold read | Each reviewer starts fresh and sees only its brief and your document | One conversation takes each reviewer in turn; later reviewers have earlier points in view |
| Cost | Higher: each agent has its own set-up (the plan gives the range) | Much lower: the document is read once |
| Best for | A document that matters | A quick pass, or where agents aren't available |

## The reviewers

| Reviewer | Reads | Looks for |
|---|---|---|
| Intended reader | the whole document | What the person it is for would push back on, need, or refuse to approve |
| Ten minutes | the skim version | What a busy senior reader takes from the summary, the conclusion and each section's first line |
| Claims and sources | the whole document | Claims with no source, sources that don't carry the claim, conclusions stronger than their evidence |
| Numbers | the whole document | Totals, shares, units and periods; the same figure given two ways |
| Consistency and finish | the whole document | Names, dates and statuses that change; cross references; working marks left in |
| Specialist | the whole document | Your field's own errors, once you fill in its three lines |

Each reviewer is a short [brief in plain words](reviewers/). To change them, copy the `reviewers/` folder into your working folder as `red-team/reviewers/`: edit a brief, add a file for a new reviewer, delete one to drop it. Your copy is used in place of the plugin's, and an update never touches it.

## What it reads, and what it never does

- **Reads:** your document, the reviewers' briefs, and an answer key of faults you know are in it, if you give one (only at the check, to measure the review).
- **Writes:** a run folder (`red-team/runs/<name>/`) with the reading, each reviewer's points and the checked points, and the list, named by the document and the time, beside your document.
- **Never** edits your document: the list shows its fingerprint, unchanged. Never reads other files beside it. The scripts make no network calls and send nothing anywhere: the reviewers run in your own Claude account.
- **You keep the veto.** Every point is a suggestion; nothing is applied for you.

The scripts are Python 3.9 or later, standard library only, so they run on Windows, macOS and Linux with nothing to install.

## What it is not

- Not a proofreader: wording preferences and slips no reader would notice are set aside.
- Not a fact check against the outside world: the reviewers judge your document on its own words and the sources it cites. The specialist brings a field's knowledge when you brief it.
- Not an editor: it tells you what to change and suggests the words; you decide.

## How it is tested

144 tests in [tests/](tests/), all passing on macOS with Python 3.9 on 3 December 2026: the reader on Word files built in memory (headings by style, tables, tracked changes, text boxes, footnotes, pictures) and on Markdown and text; the sum checker, which works sums out with no `eval`; every rule of the check, each broken on purpose; the list's shape; the plan; the skill's words against its scripts; and the saved demo, checked again against the memo as it stands. Every fixture is made up.

```
python3 -m pytest -q -p no:cacheprovider plugins/red-team
```

## In the Claude app

The skill also runs in the Claude app (claude.ai or the desktop app) with code execution turned on. Make one folder holding `skills/review/SKILL.md` at its top, with the plugin's `scripts/` and `reviewers/` folders beside it, zip that folder, and upload the zip under Settings, Capabilities, Skills. Then ask Claude to "red team this" with your document attached.

Its limits there:

- One after another only: the app can't start separate agents, so the read is less cold.
- To change a reviewer, edit its file, zip the folder again and upload it again.
- The list comes back as a file in the conversation's outputs, not beside your document.
- The skill is named `review`. If you have another skill of that name, change `name:` at the top of SKILL.md first.

---

Built by [Trinops](https://trinops.io), part of [Research to boardroom](../../README.md). We build versions fitted to your own method, files and look: hello@trinops.io. MIT licence.
