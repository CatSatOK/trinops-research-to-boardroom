# The red team on the story's memo

*Stanwold Advisory, Harnmoor Energy, their people and their sites are made up, to keep real clients private. Any likeness to a real firm is chance. The public facts are real and each one is sourced (Ofgem, NESO, the government's energy statistics).*

The red team's review of [the story's investment memo](../../../examples/story/memo.md): Stanwold Advisory's near-final paper asking Harnmoor Energy's board to approve a £60 million raise. Five faults were planted in the memo on purpose ([the answer key](../../../examples/story/memo-faults.md)). The review found all five, and twelve other points worth the partner's time.

- **The list:** [memo-review.md](memo-review.md)
- **Everything behind it:** [memo-run/](memo-run/)

## How it was made

- Run on 2 December 2026, following [SKILL.md](../skills/review/SKILL.md) step by step, with the plugin's own reviewers as they stand in [reviewers/](../reviewers/).
- **Route: one after another in one conversation.** One session took each reviewer in turn: read its brief and the reading, wrote its points to its file, then moved on. No separate agents.
- **Not a blind test.** The session that played the reviewers had read a summary of the five planted faults before it wrote the reviewer briefs and before the review. The list says so, under "Against the answer key". The fair test is a fresh run as separate agents, which never see the key; that live run from a fresh install comes before the repository goes public, and replaces this sample where they differ.
- The specialist didn't read: its brief was not filled in for this run.
- The answer key was read only after every point had been checked, and changed no decision: every point that found a fault had already been kept, or merged into a point kept.
- On 3 December the memo's cover note gained a first sentence, on the same line. The scripts read the memo again and wrote the list again from the same points; every quote, line and sum still holds, so only the date and fingerprint the list shows changed.

## Against the answer key: 5 of 5

| Planted fault | Found by | In the list |
|---|---|---|
| 1. Table 1's battery total is 400 MWh; the rows add to 380 | Numbers | Must fix, point 2, with the sum worked out again and the 570 MWh total in section 3 that only 380 fits |
| 2. Senior debt of £152 million in the text, £146.0m in Table 2 | Numbers, Intended reader | Must fix, point 3, with three sums: 65% fits 146.0 not 152, and 152 makes the sources 231 |
| 3. Analysts' £80,000 per MW with no source | Claims and sources | Must fix, point 4 |
| 4. A lower skip rate taken to show merchant battery risk is no longer material | Claims and sources, Intended reader, Ten minutes, Consistency and finish | Must fix, point 1: four reviewers from four seats, kept once |
| 5. £27.10/MW/year in the risk table, £27.10/kW/year in section 2 | Numbers, Claims and sources | Must fix, point 5 |

## What else it found

Twelve more points stand in the list. None is in the answer key; each was checked against the memo's own words.

- **Real slips the key doesn't list:** "the other three sites connect first", where Table 1 gives Brindlecote 2029, as Wrexby Fen (point 14, downgraded to consider, as only the reason given is loose); the source list jumps from S16 to S18 (point 16); the preferred investor is chosen by the end of March but its terms come to the board in March (point 17).
- **Questions the board would ask:** what the 9.4% return is measured on and what hurdle it must clear (point 6); why battery revenue rises 7% in the base case while every revenue line in section 2 falls (point 7); which solar revenue is actually contracted, since the debt is sized on it (point 8); how long 2026 tender prices hold before fixed prices at close (point 9); whether "firm" connection dates are firm, when Ofgem says most will move (point 12).
- **For the busy reader:** the advice to keep the batteries merchant is in section 6 only, not in the summary the board approves from (point 10); the summary gives no return (point 11); the risks section opens on a table (point 15).
- **Downgraded:** what £60 million for 49% implies for value (point 13), as the memo says the pricing is in a confidential annex for the board.

Set aside (the annex says why):

- The italic note saying the story is made up. The answer key lists it as deliberate, under "Not faults"; the check set it aside before the key was read.
- A doubt about gas prices "roughly tripling" against a source titled for a 26% rise in the price cap: not a contradiction, as the cap is the whole bill.
- The holding company named in the resolution but not in the summary: normal, and not material.

The key's other "Not faults" were left alone as it expects: the build rate that mixes a Great Britain range with a UK figure (the memo says so itself), and Harnmoor's own costs, return and sensitivities (the review asked for their basis and reasons, and called none of them an error).

## The check by script

From [memo-run/check.txt](memo-run/check.txt):

```
58 quotes: every one is in the reading, at or near the line it gives
10 sums: every one, recomputed from the document's figures, comes to what its point claims
memo-review.md: shows no line numbers, holds all 17 points still standing and names the 9 merged or set aside
memo.md: the same as when it was read (sha256 c399264b1ad3...)
OK
```

## The files

| File | What it is |
|---|---|
| [memo-review.md](memo-review.md) | The list the partner reads |
| [memo-run/plan.txt](memo-run/plan.txt) | The plan put to the user before anything was read, with its cost |
| [memo-run/reading.md](memo-run/reading.md) | The memo as numbered lines: what every reviewer read and every quote is checked against |
| [memo-run/skim.md](memo-run/skim.md) | The skim version the ten-minute reviewer read |
| [memo-run/points/](memo-run/points/) | Each reviewer's points, as written before the check |
| [memo-run/points.json](memo-run/points.json) | Every point after the check: kept, downgraded, merged or set aside, and the answer key's score |
| [memo-run/check.txt](memo-run/check.txt) | The check by script |

## Run it again

From the repository's root (on Windows, `python` for `python3`):

```
python3 plugins/red-team/scripts/redteam_plan.py examples/story/memo.md
python3 plugins/red-team/scripts/redteam_read.py examples/story/memo.md plugins/red-team/examples/memo-run/reading.md
python3 plugins/red-team/scripts/redteam_read.py --skim plugins/red-team/examples/memo-run/reading.md plugins/red-team/examples/memo-run/skim.md
python3 plugins/red-team/scripts/redteam_list.py plugins/red-team/examples/memo-run/points.json plugins/red-team/examples/memo-run/reading.md plugins/red-team/examples/memo-review.md
python3 plugins/red-team/scripts/redteam_check.py plugins/red-team/examples/memo-run/points.json plugins/red-team/examples/memo-run/reading.md plugins/red-team/examples/memo-review.md
```

The reviewers' reads and the check of their points are Claude's work, so a new run gives a new list; the scripts make sure every quote, sum and reason in it holds.
