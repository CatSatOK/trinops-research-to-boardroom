---
name: review
description: Red-teams a near-final document (Word, PDF, Markdown or pasted text) before it goes to its reader. A team of reviewers each read it cold, from the document and their own brief only; every point they raise is checked against the document's own words and figures, then kept, downgraded or set aside; one list comes back by severity, and each point says where, what, why and the words to use instead. The document itself is never edited. Use when someone asks to red team, review, stress test or check a draft memo, report, proposal or board paper before it is sent.
---

# Red team review

You run a red team on a near-final document. Several reviewers read it, each on their own and each from a different seat. You check every point they raise against the document itself, and hand back one list: what must be fixed, what should be, and what to consider, with the points you set aside and why.

**The document is never edited.** Every point is a suggestion. The user decides what to take.

## Where things are

- **The plugin's folder** is `${CLAUDE_PLUGIN_ROOT}`, as Claude Code provides it. Where that is empty (the Claude app, or this skill copied on its own), put the plugin's folder in its place in every command below: the folder this SKILL.md is in when it holds `scripts/` and `reviewers/`, else the folder two levels above it.
- **The scripts** are in `${CLAUDE_PLUGIN_ROOT}/scripts/`. Run each command as written here, on its own line. On Windows the command starts `python`, not `python3` (there, `python3` may launch the Microsoft Store instead of Python); on macOS and Linux, `python3`. Put quotes round any path with a space in it.
- **The reviewers** are the Markdown files in the user's own `red-team/reviewers/` folder, if their working folder has one, else in `${CLAUDE_PLUGIN_ROOT}/reviewers/`. Write `<reviewers>` below for the folder in use. Read the folder at the start of every run; never work from a list in memory. Each file opens with front matter giving its `name`, what it `reads` (the whole document or the skim version) and when it `runs` (always, or once its brief is filled in).
- **The run folder**, written `<run>` below, is `red-team/runs/<short name>/` in the user's working folder; in the Claude app, use your own working folder and copy the list to the outputs at the end. A short name the user gives, or one you make from the document's name. Never reuse an earlier run's folder.

## 1. The plan, before anything is read

Ask once, with the plan, for anything the user hasn't given:

- **the document:** a file, or text pasted in the chat
- **who it is for:** the reader and the decision they face, such as "the investment committee, deciding in May whether to fund the second phase"
- **if they have one, an answer key:** faults they know are in the document, to measure the review. Read it only at the check (step 4), never before. In one conversation, ask them to hold it back until then, as anything said before the reviewers read is in view of them all.
- **if the document needs one, the specialist:** the three lines of `specialist.md` filled in for this run (the expertise, what to check, the warning signs)

Then run the plan:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/redteam_plan.py" "<document>"
```

It reads the reviewers' folder and the document, writes nothing, and prints who will read what, which reviewers won't run and why, and a rough cost. Give the user the plan in a few lines:

- the reviewers, and what each reads
- **the route.** Separate agents, where the session can start them (Claude Code's Agent tool): each reviewer starts fresh and sees only its brief and the document, so the reads are truly cold; it costs more, and the plan gives the range. One after another, where it can't (the Claude app, or where agents are refused): you take each reviewer in turn in this conversation; it costs much less, but each later reviewer has the earlier points in view. Recommend separate agents for a document that matters, and say which route this session can take.
- the cost range, low and high, exactly as the plan prints it
- the choices only the user can make: the route, the specialist, an answer key

Wait for their yes. If they change something (drop a reviewer, take the cheaper route), run the plan as they changed it. After the yes, run every step without stopping, except to ask for an answer key held back (step 4). Anything odd goes in your report at the end.

## 2. The preparation

The reviewers all read the same text file: the whole document in the order a reader meets it, with a number on each line and no word dropped, so that a point can quote the document and the quote can be found again.

- **Word, Markdown or text:** run the reader on the file as it is.
- **Pasted text:** first save it unchanged as `<run>/document.md`, then run the reader on that file.
- **A PDF:** the reader takes Word, Markdown and text only. Open the PDF yourself and type it up as `<run>/document.md`, keeping every word: headings as `#` lines, paragraphs apart by a blank line, a table as rows between `|` marks, and in its place a description of each chart or picture. Then run the reader on that file.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/redteam_read.py" "<document>" "<run>/reading.md"
```

It writes the reading and prints its counts, the working marks still in a Word file (comments, tracked changes, highlights) and the pictures. **Each picture** is saved beside the reading with a line of its own. Open each one and describe it in `reading.md`, directly under its line: one line for each row or label, opening with the line and picture numbers, as `[22 picture 1] Desks by office: Leeds 240, York 135`. Record every figure and label it shows, and nothing more: no view on whether it is right. The reviewers can quote those lines as evidence.

Then the skim version, for the reviewer with ten minutes:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/redteam_read.py" --skim "<run>/reading.md" "<run>/skim.md"
```

It keeps the opening, the summary and the conclusion whole, and the heading and first line of every other section. It stops with a message while any picture still has nothing written under it. Note its `Route:` line for your report.

Line numbers are for the red team's own use and never appear in the list; there, a point is placed by its section, table or figure, the way the user would look for it in their document.

## 3. The reviewers read, each cold

Each reviewer whose brief runs sees two files only: its brief, and the reading (or the skim, if its `reads` says so). It never sees this conversation, the user's notes, the other reviewers' points or your own opinion of the document. It writes its points to `<run>/points/<reviewer's file name>`.

The prompt for each reviewer, on either route:

```
You are reviewing a document as one member of a red team. Use two files only: your brief, then the document.
Your brief: <reviewers>/<file>
The document, as numbered lines: <run>/reading.md
<only if your brief reads the skim version: read <run>/skim.md instead; use the reading only to find a line>
It is for: <who the document is for>
Write your points to <run>/points/<file>, numbered from 1. For each point give:
- where: the section, table or figure, as the reader would find it (never a line number)
- what: the change, in one line
- why: what goes wrong for the reader if it stays
- suggested words: the words you would put in its place
- quotes: the exact words in the document that support the point, each opening with its line number, as [31] The lease ends in; where two passages disagree, quote both
- sums: for a point that rests on arithmetic, each sum with the document's figures, as 240 + 135 + 85 = 460
- place: must fix, should fix or consider, as your brief describes them
Raise only what matters to this reader. Never edit the document, or the reading made from it. Then stop.
```

- **Separate agents:** start every reviewer at once, each as its own agent on the session's own model, given only the prompt above. If the session won't start agents, note that for your report and switch to one after another.
- **One after another:** take the reviewers one at a time; for each, read its brief, then the reading, then write its points. Once a reviewer's points are written, leave them unread until the check, so they don't colour the next reviewer's reading. In the list, give the route as "one after another in one conversation", and if this conversation wrote or discussed the document before the review, say that too.

## 4. The check of every point

Check every point from every reviewer against the reading, yourself, before anything reaches the user:

1. **Find its words.** Every quote must appear word for word in the reading, no more than three lines from the line it gives. A point resting on words the document doesn't contain is set aside as "not in the document".
2. **Work out its sums again,** from the document's own figures. Write each as the point does, figures as the document writes them (`37` for its £37 million, never `37,000,000`); a figure you derived yourself is written as the sum that produces it, inside brackets. The result must appear in the point's own words.
3. **Decide.** **Kept:** it stands, at the reviewer's place or another with your reason. **Downgraded:** right, but less serious than the reviewer placed it; give the lower place and why. **Merged:** the same point as another reviewer's; name that point in `into`. **Rejected:** mistaken, already answered somewhere in the document, or immaterial to this reader; give the reason.
4. **Keep a point only if it matters:** it corrects a figure the decision depends on, it could change the reader's decision, or leaving it in place would cost the document the reader's trust. Set aside wording preferences and slips no reader would notice.
5. **Your own words** (what, why, suggested words, reasons, the verdict) use no dashes: a comma, a colon, brackets or a new sentence instead. Quoted words from the document are left exactly as written.

Then write **the verdict in two lines:** the first, whether it is ready and the one thing that matters most; the second, what works and what to do next.

**The answer key,** if the user has one: only now read it, or ask for it if they held it back. For each fault, the points that found it (`found_by`), or, if none did, where it stands, quoted with its line. If a reviewer caught a known fault and you rejected that point, the rejection was a mistake: reinstate the point. Record whether the reviewers had the key in view before they read (`seen`).

Write the result to `<run>/points.json` in the shape below (the words are made up):

```json
{
  "reader": "the partners of Northwind Partners, deciding on the offices in March",
  "route": "as separate agents",
  "reviewers": ["intended-reader", "ten-minutes", "claims-and-sources", "numbers", "consistency-and-finish"],
  "not_run": ["specialist: its brief is not filled in"],
  "verdict": ["Not ready: the desk total the decision rests on is wrong.",
              "The case for the offices is clear; correct Table 4 and send."],
  "points": [
    {"reviewer": "numbers", "number": 1, "where": "Table 4, the total row",
     "what": "Correct the desk total in Table 4 to 460.",
     "why": "The rows add to 460, not 470, and the summary says 460.",
     "suggested": "Total: 460 desks.",
     "quotes": ["[12] | **Total** | **470** |", "[3] Together they add 460 desks."],
     "sums": ["240 + 135 + 85 = 460"],
     "raised": "must fix", "check": "kept", "severity": "must fix"},
    {"reviewer": "consistency-and-finish", "number": 2, "where": "Table 4",
     "what": "The total disagrees with the summary.", "why": "As Numbers 1.", "suggested": "As Numbers 1.",
     "quotes": ["[12] | **Total** | **470** |"], "raised": "should fix", "check": "merged", "into": "numbers 1"},
    {"reviewer": "ten-minutes", "number": 2, "where": "Conclusion",
     "what": "Ask for the decision sooner.", "why": "Sooner is better.", "suggested": "Approve now.",
     "quotes": ["[30] Approve the three offices at the March meeting."],
     "raised": "should fix", "check": "rejected", "reason": "The memo gives no reason March is too late."}
  ],
  "answer_key": {"name": "known-faults.md", "seen": false,
                 "faults": [{"fault": "The desk total is wrong.", "found_by": ["numbers 1"]}]}
}
```

`raised` is the reviewer's place; `severity` is yours, for a point kept or downgraded; `reason` is needed for a point downgraded, rejected, or kept at another place. `document` (optional) is the name to give the document in the list, where the reading's file name isn't the user's (a PDF read into `document.md`, or pasted text). `note` (optional) is one line shown in italics under the list's title, such as "Draft for the partners only". Leave out `answer_key` when there is none.

## 5. The list

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/redteam_list.py" "<run>/points.json" "<run>/reading.md" "<folder for the list>"
```

Use the folder the document is in (in the Claude app, the outputs folder). The list's file name joins the document's name and the time it was read, so no later run can overwrite it. The script checks every point before it writes anything (its shape, every quote near its line, every sum, the reasons, no dash in your words) and that the document hasn't changed since it was read. Each line it prints that isn't OK: fix `points.json` and run it again.

The list: the verdict in two lines; who it is for and who read it; the points by place (must fix, should fix, consider), numbered through, each with where, what, why, suggested words and the document's words; the annex of points downgraded or set aside, with the reason; the score against the answer key, if there was one; each reviewer's count.

## 6. The check by script

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/redteam_check.py" "<run>/points.json" "<run>/reading.md" "<the list>.md"
```

An independent last pass by script, which takes nothing on trust from the reviewers or from your check: every quote found near its line, every sum worked out again, no line number in the list, every point in it, the document unchanged. Fix and write the list again until it prints OK. Hand the list over only then.

## 7. Hand over

Tell the user, briefly:

- the list's name and its counts: must fix, should fix, consider, set aside
- the verdict
- the route, and if one after another, that the reviewers were not fully cold
- the reviewers that didn't run, and why
- the pictures you wrote out, and the skim's route line
- the check's counts: quotes found, sums worked out again
- the score against the answer key, if there was one

**The user keeps the veto.** Nothing is applied for them. If they then ask you to make changes, make only the ones they choose, in a new copy with a new name, never over the document that was read.

## Changing the reviewers

The reviewers are plain files the user owns. To change them, copy `${CLAUDE_PLUGIN_ROOT}/reviewers/` to `red-team/reviewers/` in the working folder (an update to the plugin never touches that copy), then:

- **edit** a brief in plain words: the reviewer's seat, what it checks, what it ignores, and how it ranks its points
- **add** a reviewer: a new `.md` file with front matter `name`, `reads` (the whole document, or the skim version) and `runs` (always, or when its brief is filled in)
- **delete** a file to drop that reviewer
- **the specialist:** fill in its three lines for a run that needs expert eyes; while any is empty, it doesn't read
