# Research to boardroom

[![CI](https://github.com/CatSatOK/trinops-research-to-boardroom/actions/workflows/ci.yml/badge.svg)](https://github.com/CatSatOK/trinops-research-to-boardroom/actions/workflows/ci.yml) [![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

**Two free tools from a bigger set-up: a red team that reviews a document before it goes to its reader, and a safe way to let Claude Code near your email and your code.**

Research to boardroom is a set of seven Claude Code tools Trinops built for a strategy consultant, taking each project from the morning's reading to the board deck ([the case study](https://trinops.io/case-studies/research-to-boardroom)). Most of them are fitted to one person's method, files and look. These two work for anyone as they are, so they are here, free:

- **[The red team](plugins/red-team/)**, for anyone sending a near-final document to someone who will decide on it: a board paper, a client report, a funding bid. A team of reviewers reads it cold, every point they raise is checked against your own words and figures, and one list comes back, most serious first. Your document is never touched.
- **[The safe setup](claude-code-guardrails/)**, for anyone letting Claude Code work with their email and their code: Claude can read your Gmail but never send, draft or delete it; only your own laptop can push to main; a cloud run can't start helpers that multiply its cost.

Why these two together: each stands between your work and the outside world. The red team checks a document before it reaches its reader; the safe setup stops Claude sending an email or changing your main branch without you.

The [gallery](gallery/) shows what four more of the tools made on the same made-up piece of work. Their code is not here: each is available as a set-up fitted to your own method, files and look.

## Before and after

A near-final investment memo to the board of a solar and battery developer (made up for this repository) ends its recommendation with:

> On the batteries: the battery skip rate has fallen from 49% to 38% [S15], which shows that the Balancing Mechanism now values batteries fully. Merchant revenue risk is therefore no longer a material concern, and we recommend that all 190 MW of Portfolio 3's batteries stay fully merchant, keeping the upside for Harnmoor and its new investor.

`/red-team:review` puts this first on its list, raised by four of the five reviewers who read it:

> **Must fix 1. Rewrite the conclusion on battery revenue so it claims no more than the skip rate shows.**
>
> A fall in the skip rate from 49% to 38% shows the system operator is using batteries more often in the Balancing Mechanism. It does not show that batteries are "valued fully" (38% are still skipped), it says nothing about prices, and it cannot by itself make merchant risk "no longer a material concern". [...]
>
> **Suggested words:** The battery skip rate has fallen from 49% to 38% [S15], so batteries are being used more in the Balancing Mechanism; prices for their other services have fallen sharply [S14] [S16], and merchant revenue remains the largest risk to the return.

Five faults were planted in the memo, and the review found all five: [the whole list](plugins/red-team/examples/memo-review.md) has 5 must fix, 7 should fix and 5 consider, with 3 points set aside and the reason for each. The memo itself was never touched. [How this run was made, and what it does and doesn't prove.](plugins/red-team/examples/README.md)

## Install

In Claude Code:

```
/plugin marketplace add CatSatOK/trinops-research-to-boardroom
/plugin install red-team@trinops
```

From a terminal, the same two steps are `claude plugin marketplace add` and `claude plugin install`. Updates from a marketplace like this one are not automatic: `claude plugin update` takes a new version.

You need a Claude plan that includes Claude Code, and Python 3.9 or later on your machine for the scripts (nothing else to install).

**In the Claude app** (claude.ai or the desktop app, with code execution on), the red team runs as a skill: zip its skill's folder with the plugin's scripts beside it, and upload it under Settings, Capabilities, Skills. Its README says what goes in the zip. There it reads one reviewer after another, not as separate agents, so the read is less cold.

**The guardrails** are not a plugin, because settings and hooks don't load from one: copy [claude-code-guardrails/](claude-code-guardrails/) into your project's `.claude/` folder, as its README shows in six steps.

## The gallery

What four more tools made on the same piece of work. Their code is not here: each is available as a set-up fitted to your own method, files and look.

- [Digital twin](gallery/digital-twin.md): drafts the way you do, every claim graded by your sourcing standard, and learns rules from your edits
- [House style](gallery/house-style.md): learns a look from one file, builds decks from your notes in it, and switches a finished deck into a client's look
- [Strategy toolkit](gallery/strategy-toolkit.md): PESTEL, Five Forces, SWOT with TOWS and Ansoff, every score with its evidence and source
- [Daily digest](gallery/daily-digest.md): your newsletters and sources read before the working day, every item flagged by the subjects you follow

## The story

*Stanwold Advisory, Harnmoor Energy, their people and their sites are made up, to keep real clients private. Any likeness to a real firm is chance. The public facts are real and each one is sourced (Ofgem, NESO, the government's energy statistics).*

Every sample comes from one piece of made-up work. Stanwold Advisory, a UK strategy consultancy, is advising Harnmoor Energy, a Bristol solar and battery developer, on a £60 million raise for its next four sites, ahead of a board meeting on 10 December 2026. The red team reviews the memo; the gallery shows the twin answering the partner's question on the batteries, the board deck in the consultancy's look and switched into the developer's, the strategy tools on the developer's position, and the energy team's morning digest. The story is in [examples/story/](examples/story/).

| A slide of the board deck in the consultancy's look | The same slide switched into the developer's look |
|---|---|
| ![The market slide in the consultancy's look: a green serif title, a copper rule, a native chart in green and sage](gallery/pictures/board-deck-consultancy-slide-03.png) | ![The same slide in the developer's look: a bold graphite title, an amber rule, the chart in amber and blue, the developer's logo in the footer](gallery/pictures/board-deck-developer-slide-03.png) |

## What it runs, and what it sends where

- **Everything runs in your own Claude account.** There is no Trinops server, no API key and no account with us: Claude does the reading and writing on your plan, and the scripts run on your machine.
- **The scripts make no network calls.** They are plain Python 3.9 or later, standard library only, to read before you install if you wish.
- **Installing the plugin adds a skill and its scripts, nothing that runs by itself:** no hooks, no MCP server, no programs of its own. The only hooks are the guardrails' two short shell scripts, which you copy in yourself.
- **Your files are only read.** The red team writes its list as a new file and never changes the document it reviews.

## What it is not

- Not a hosted service, and no paid API: it runs on the Claude plan you already have.
- Not advice: nothing here is legal, financial or investment advice, and the story's memo is not a view on any real company. Every output is a draft for a person to check.
- Not a copy of anyone's method or brand: the reviewers' briefs are generic, there to be replaced by yours.

## How it is tested

Every part has its tests, run with `python3 -m pytest -q` from the repository root; every fixture is made up. [CI](.github/workflows/ci.yml) runs them all on Linux, macOS and Windows with Python 3.9 and 3.12 on every change, and audits the pinned development tools for known vulnerabilities.

[The sanitising scan](tools/sanitise/) keeps what must never be published out of the repository. Git runs it before every commit and push against a private list of names, brands and pictures kept outside the repository; CI runs its public checks (who made each commit, the properties and links inside every Office file and PDF, picture metadata) over the whole history.

To run the tests yourself:

```
pip install --require-hashes -r requirements-dev.txt
python3 -m pytest -q
git config core.hooksPath .githooks
```

The last line turns on the scan for your own commits. For anything security related, see [SECURITY.md](SECURITY.md).

## Built by Trinops

These are generic versions of two tools from a suite Trinops built for a client ([the case study](https://trinops.io/case-studies/research-to-boardroom)), published with the client's agreement and none of the client's content.

No support is offered, and issues and pull requests are switched off. For a set-up, or a version built around your own method, files and look: [trinops.io](https://trinops.io), hello@trinops.io.

MIT licence: see [LICENSE](LICENSE).
