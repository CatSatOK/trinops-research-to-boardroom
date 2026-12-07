# The story every demo shares

*Stanwold Advisory, Harnmoor Energy, their people and their sites are made up, to keep real clients private. Any likeness to a real firm is chance. The public facts are real and each one is sourced (Ofgem, NESO, the government's energy statistics).*

Each tool in this repository, and each sample in the [gallery](../../gallery/), is shown on one piece of professional work: a strategy consultancy advising a solar and battery developer on a £60 million raise, in December 2026.

## Who is who

**The consultancy: Stanwold Advisory.** A partner-led strategy firm of 31 people in London and Leeds that advises boards and investors in energy, infrastructure and regulated industries. Its lead partner on this work is Daniel Osei. It is the user of every tool here. [consultancy.md](consultancy.md)

**The client: Harnmoor Energy.** A Bristol developer that builds and keeps solar farms and battery storage in England: 84.9 MW of solar and 70 MW / 140 MWh of batteries operating, one more site under construction. [client.md](client.md)

## What the client is trying to do

Raise £60 million of new equity for a stake of up to 49% in Portfolio 3, its next four sites: 204.9 MW of solar and 190 MW / 380 MWh of storage in Lincolnshire, Nottinghamshire, Suffolk and Wiltshire. They cost £225.0 million to build, with project debt and Harnmoor's own money, and connect to the grid in 2028 and 2029.

The setting is the real one of late 2026: the grid queue has been reformed but dates are slipping, battery income has moved from frequency response to the Balancing Mechanism, a solar auction has opened with no set budget, and Bank Rate has just risen to 4%.

## What Stanwold has been asked for

- The investment memo for Harnmoor's board meeting on 10 December 2026, and a board deck to go with it
- A view on whether Portfolio 3's batteries should stay merchant or have part of their revenue contracted
- Every weekday, the news that bears on the work

## Which part shows which piece of the work

| Part | The piece of work | What it runs on here |
|---|---|---|
| `red-team` | Reviews the near-final memo before it goes to the board, and should find the five faults planted in it | [memo.md](memo.md) and [memo.docx](memo.docx); the answer key, [memo-faults.md](memo-faults.md) |
| The gallery | What the other tools made on the same work: the twin's answer to the partner's question, the board deck in two looks, the strategy tools' results, a morning digest | [question.md](question.md) and [facts.md](facts.md), with [client.md](client.md) |

## The files

- [consultancy.md](consultancy.md): Stanwold Advisory, its partners, its work and how it writes
- [client.md](client.md): Harnmoor Energy, its portfolio, accounts, the raise and its risks
- [memo.md](memo.md): the near-final investment memo, with five faults planted in it; [memo.docx](memo.docx) is the same memo in Word
- [memo-faults.md](memo-faults.md): the answer key to the five faults
- [question.md](question.md): the partner's question on the batteries, and the material the answer may use
- [facts.md](facts.md): the 42 public facts the story rests on
- [sources.md](sources.md): every public source, with its link, publisher, date, licence and the credit it asks for

`memo.docx` is made from the memo with pandoc, from this folder: `pandoc memo.md -o memo.docx`. The tests in `tests/` check that every file listed here exists, that each figure the memo marks as sourced sits next to a source listed in sources.md, and that the memo in Word names no one and matches the memo.

## Credit

Contains public sector information licensed under the Open Government Licence v3.0. Ofgem material is Crown copyright. Bank of England Database data: copyright the Governor and Company of the Bank of England, under the Open Government Licence v3.0. Supported by National Energy SO Open Data. The full credit, source by source, is in [sources.md](sources.md). No public body named here endorses this repository or the made-up companies in it.
