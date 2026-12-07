# Red team review: memo.md

*Made up for the Trinops demo story: Harnmoor Energy, Stanwold Advisory and every company figure in the memo are invented; its industry figures come from the public sources the memo lists.*

## Verdict

Not ready: the advice to keep every battery fully merchant goes further than the memo's own evidence, and two figures the board will check (the storage total and the debt) are wrong.

The case for the raise is clear and well sourced: fix the five must fix points, the battery paragraph first, and it can go to the board on 10 December.

**For:** the board of Harnmoor Energy Ltd, deciding on 10 December 2026 whether to approve the £60 million raise for Portfolio 3.

**Read by:** 5 reviewers (Intended reader; Ten minutes; Claims and sources; Numbers; Consistency and finish), one after another in one conversation (this demo used no separate agents).

**Not run:** Specialist: its brief was not filled in for this run.

**The document:** read on 3 December 2026 at 09:55 and never changed by this review (fingerprint c399264b1ad3). Every point is a suggestion: you decide what to take.

## Must fix (5)

*Wrong, or would change the reader's decision or trust in the document.*

### 1. Rewrite the conclusion on battery revenue so it claims no more than the skip rate shows.

- **Where:** 6. Recommendation, the paragraph on the batteries
- **Why:** A fall in the skip rate from 49% to 38% shows the system operator is using batteries more often in the Balancing Mechanism. It does not show that batteries are "valued fully" (38% are still skipped), it says nothing about prices, and it cannot by itself make merchant risk "no longer a material concern". The "therefore" has a gap in it. The memo's own Table 3 also shows battery revenue moves the return more than anything else, and the risk table sends the reader to this paragraph for its answer.
- **Suggested words:** The battery skip rate has fallen from 49% to 38% [S15], so batteries are being used more in the Balancing Mechanism; prices for their other services have fallen sharply [S14] [S16], and merchant revenue remains the largest risk to the return.
- **The document says:**
  - "the battery skip rate has fallen from 49% to 38% [S15], which shows that the Balancing Mechanism now values batteries fully. Merchant revenue risk is therefore no longer a material concern"
  - "the battery skip rate fell from 49% in the first half of 2025 to 38% in the first half of 2026 [S15]"
- **Raised by:** Claims and sources 2; also Intended reader 1, Ten minutes 1 and Consistency and finish 1

### 2. Correct the battery storage total in Table 1 to 380 MWh.

- **Where:** Table 1, the total row
- **Why:** The four sites' MWh add to 380, not 400. Section 3's own total after Portfolio 3, 570 MWh, also works only with 380. A total that doesn't add is the first thing a board member checks and the last they forgive.
- **Suggested words:** | **Total** | | **204.9** | **190** | **380** | | |
- **The document says:**
  - "| **Total** | | **204.9** | **190** | **400** | | |"
  - "| Wrexby Fen | East Midlands | 95.0 | 60 | 120 |"
  - "| Larkwold | East Midlands | 0 | 100 | 200 |"
  - "Harnmoor will own 339.7 MW of solar and 285 MW / 570 MWh of storage."
- **Worked out again:** `120 + 60 + 200 + 0 = 380`
- **Worked out again:** `140 + 50 + (120 + 60 + 200 + 0) = 570`
- **Raised by:** Numbers 1

### 3. Give the senior debt as £146.0 million, as Table 2 does.

- **Where:** 4. The numbers, the paragraph under Table 2
- **Why:** The text says £152 million and Table 2 says 146.0. The text's own "65% of the cost" fits 146.0 (65% of 225.0) and not 152, which would be 68%; and 152 with the other two sources makes 231, not the 225.0 the project costs.
- **Suggested words:** Senior debt of £146.0 million, 65% of the cost, is sized on the contracted solar revenue and a merchant case for the batteries.
- **The document says:**
  - "Senior debt of £152 million, 65% of the cost"
  - "| Solar construction | 106.5 | Senior project debt | 146.0 |"
  - "| **Total** | **225.0** | **Total** | **225.0** |"
- **Worked out again:** `146.0 / 225.0 = 65%`
- **Worked out again:** `152 / 225.0 = 68%`
- **Worked out again:** `152 + 60.0 + 19.0 = 231`
- **Raised by:** Numbers 2; also Intended reader 2

### 4. Name the analysts and the date of the £80,000 per MW forecast, or take the sentence out.

- **Where:** 2. The market, Batteries, the paragraph on analysts' forecasts
- **Why:** It is the only figure in the market section with no source, and it does real work: it makes the base case of £58,000 look cautious. A sceptical board member will ask who the analysts are, and the memo has no answer.
- **Suggested words:** (Named firm), in its (month year) outlook, expects battery revenues of about £80,000 per MW a year by 2028, above the £58,000 in Harnmoor's base case [S30].
- **The document says:**
  - "Market analysts expect battery revenues to recover to about £80,000 per MW a year by 2028, well above the £58,000 in Harnmoor's base case."
- **Raised by:** Claims and sources 1

### 5. Give the Capacity Market price per kW, as section 2 does: £27.10/kW/year.

- **Where:** 5. Risks, the battery revenue row
- **Why:** Section 2 gives £27.10 per kW a year and the risk table £27.10 per MW a year. Per MW, the price would be a thousand times smaller than per kW, and nothing like the £60 to £65 of earlier auctions that section 2 compares it with. A reader who knows the market will stop trusting the table.
- **Suggested words:** the Capacity Market's latest T-4 auction cleared at £27.10/kW/year [S14]
- **The document says:**
  - "the Capacity Market's latest T-4 auction cleared at £27.10/MW/year [S14]"
  - "cleared at £27.10/kW/year, less than half the £60 to £65 of the three auctions before it"
- **Raised by:** Numbers 3; also Claims and sources 5

## Should fix (7)

*A careful reader would notice, and the case is weaker for it.*

### 6. Say what return the board and the investors need, and set the 9.4% and the downside cases against it.

- **Where:** 4. The numbers, the base case return
- **Why:** The memo gives a 9.4% return "on Harnmoor's own basis" without saying what basis, or what the hurdle is. Section 2 says government analysis puts hurdle rates for large-scale solar at 7.6%. I cannot tell whether 8.6% in the worst case in Table 3 is still acceptable.
- **Suggested words:** Harnmoor's model gives a blended project return of 9.4% (pre-tax, nominal, unlevered) against a hurdle of X%; every case in Table 3 stays above it.
- **The document says:**
  - "Harnmoor's model gives a blended project return of 9.4% in the base case, on Harnmoor's own basis."
  - "to 7.6% for large-scale solar within a range of 6.5% to 8.9% [S27]"
- **Raised by:** Intended reader 3; also Numbers 5

### 7. Explain why battery revenue rises in the base case when every revenue line in section 2 falls.

- **Where:** 4. The numbers, the base case for battery revenue
- **Why:** The base case assumes £58,000 per MW a year, 7% above what Harnmoor's batteries earned in 2025/26. Over the same years, section 2 shows Dynamic Containment prices down 83% and the Capacity Market price less than half its earlier level. Battery revenue is the biggest sensitivity in Table 3, so the base case needs its reasons.
- **Suggested words:** The base case assumes £58,000 per MW a year, 7% above 2025/26, because (the reasons: Larkwold's constraint revenue, the Balancing Mechanism's share).
- **The document says:**
  - "The base case assumes merchant battery revenue of £58,000 per MW a year over 2028 to 2032, a little above the £54,000 per MW that Harnmoor's operating batteries earned in 2025/26."
  - "Dynamic Containment Low averaged £19.21/MW/h in 2022 and £3.31/MW/h in 2025/26"
- **Worked out again:** `(58,000 - 54,000) / 54,000 = 7%`
- **Worked out again:** `(19.21 - 3.31) / 19.21 = 83%`
- **Raised by:** Numbers 4

### 8. Say which solar revenue is contracted today, since the debt is sized on it.

- **Where:** 4. The numbers, the paragraph under Table 2
- **Why:** The debt is said to be sized on contracted solar revenue, but the memo shows heads of terms at Haxmere, a bid at Brindlecote with no result, and nothing at Wrexby Fen. A lender and a board will both ask what is signed.
- **Suggested words:** Senior debt is sized on the solar revenue we expect to contract: Haxmere's power purchase agreement (heads of terms, 70% of output) and Brindlecote's Allocation Round 8 bid (results due ...).
- **The document says:**
  - "is sized on the contracted solar revenue and a merchant case for the batteries"
  - "is consented, with heads of terms for a ten-year power purchase agreement covering 70% of its output."
  - "Brindlecote has bid; the results are not out."
- **Raised by:** Intended reader 6

### 9. Say how long the 2026 tender prices hold, given that fixed prices come only at financial close.

- **Where:** 4. The numbers, construction costs, and 5. Risks, construction costs
- **Why:** Costs are 2026 tender prices, input prices rose 10.8% in a year, and the fixed-price contracts are signed at close in 2027 and 2028. Table 3 shows a 10% rise takes the return to 8.7%. The gap between tender and close is where the board carries the risk.
- **Suggested words:** Harnmoor's tender prices hold until (date); after that, each 10% on construction cost takes 0.7 points off the return (Table 3).
- **The document says:**
  - "Construction costs are Harnmoor's tender prices of 2026"
  - "Producer input prices rose 10.8% in the year to October 2026 [S29] | Fixed-price construction contracts signed at financial close |"
  - "| Construction cost 10% higher | 8.7% |"
- **Worked out again:** `9.4% - 8.7% = 0.7%`
- **Raised by:** Intended reader 5

### 10. Put the advice on the batteries in the summary, as the board is being asked to decide it.

- **Where:** 1. Summary, the recommendation
- **Why:** Section 6 asks the board to keep all 190 MW of batteries fully merchant, but the summary's recommendation is only the raise. A board member who approves from the summary approves the merchant position without having seen it.
- **Suggested words:** We recommend that the board approves a raise of £60 million of new equity for a stake of up to 49% in Portfolio 3, that it goes to the four shortlisted investors in January 2027, and (our advice on the batteries, in one line).
- **The document says:**
  - "We recommend that the board approves a raise of £60 million of new equity for a stake of up to 49% in Portfolio 3, and that it goes to the four shortlisted investors in January 2027."
  - "we recommend that all 190 MW of Portfolio 3's batteries stay fully merchant"
- **Raised by:** Ten minutes 2

### 11. Give the return and what moves it in the summary.

- **Where:** 1. Summary
- **Why:** The summary gives the cost and the market but no return, so a busy reader cannot say whether the deal is worth doing, or what would make it not worth doing.
- **Suggested words:** Harnmoor's model gives a project return of (the base case), against a hurdle of (the board's); (the two risks) move it most.
- **The document says:**
  - "It costs £225.0 million to build."
  - "The risks are known and each has an answer"
- **Raised by:** Ten minutes 3

### 12. Say how firm Harnmoor's connection dates are, rather than calling them firm.

- **Where:** 2. The market, Batteries, first paragraph
- **Why:** The memo calls Harnmoor's battery connection dates firm, but the grid section and the risk table both say Ofgem expects most projects in the reformed queue to face later dates. The claim needs its support, or a softer word.
- **Suggested words:** Batteries with connection offers under the reformed queue, as Harnmoor's have, are scarcer than the pipeline suggests, though Ofgem expects most dates to move [S28].
- **The document says:**
  - "Batteries with firm connection dates, as Harnmoor's have, are scarcer than the pipeline suggests."
  - "saying most in the reformed queue face later dates than before [S28]"
- **Raised by:** Claims and sources 3

## Consider (5)

*Would make the document better; it would not change a decision.*

### 13. State what £60 million for up to 49% implies for the value of Portfolio 3.

- **Where:** 1. Summary, and 4. The numbers, on value
- **Why:** £60 million for 49% values the equity at about £122.4 million, against £79.0 million of equity cash going in. That premium is the heart of the deal and the memo does not show it.
- **Suggested words:** The raise values Portfolio 3's equity at about £122.4 million, against £79.0 million of equity invested; two of the four investors have indicated pricing in that range.
- **The document says:**
  - "We recommend that the board approves a raise of £60 million of new equity for a stake of up to 49% in Portfolio 3"
  - "The detail is in the confidential annex for the board."
- **Worked out again:** `60 / 49% = 122.4`
- **Worked out again:** `60.0 + 19.0 = 79.0`
- **Raised by:** Intended reader 4
- **Downgraded** from should fix: The memo says the pricing detail is in the confidential annex for the board, so the board has it; a line on the implied value would still help, but the decision does not turn on it.

### 14. Correct "the other three sites connect first".

- **Where:** 4. The numbers, the paragraph under Table 3
- **Why:** Table 1 gives Brindlecote a 2029 connection, the same year as Wrexby Fen, so only two sites connect first. The reason given for the small effect of a delay at Wrexby Fen then needs another look.
- **Suggested words:** A year's delay at Wrexby Fen costs less than either, because Haxmere and Larkwold connect a year earlier and Brindlecote does not depend on it.
- **The document says:**
  - "A year's delay at Wrexby Fen costs less than either, because the other three sites connect first."
  - "| Brindlecote | South West | 49.9 | 0 | 0 | Consented | 2029 |"
  - "| Wrexby Fen | East Midlands | 95.0 | 60 | 120 | Decision expected Q2 2027 | 2029 |"
- **Raised by:** Consistency and finish 2
- **Downgraded** from should fix: Table 3's figure for the delay is Harnmoor's model and stands; only the reason the text gives for it is loose.

### 15. Open the risks section with a sentence saying which risks matter most.

- **Where:** 5. Risks, its opening
- **Why:** The section starts straight into a table, so the busy reader learns nothing from its first line.
- **Suggested words:** Two risks move the return most: (the two). The table gives each risk and Harnmoor's answer.
- **The document says:**
  - "| Risk | What could happen | What Harnmoor is doing |"
- **Raised by:** Ten minutes 4

### 16. Fill the gap in the source list, which runs from S16 to S18.

- **Where:** Sources
- **Why:** A missing number makes a careful reader wonder whether a source was dropped and a claim left resting on it.
- **Suggested words:** Renumber S18 to S29 as S17 to S28, or add S17.
- **The document says:**
  - "**S16.** NESO Data Portal"
  - "**S18.** NESO Data Portal"
- **Raised by:** Consistency and finish 3

### 17. Line up the dates: the preferred investor by the end of March, and its terms at the board in March.

- **Where:** 6. Recommendation, points 2 and 3
- **Why:** If the preferred investor is chosen at the end of March, the board can only see its terms in March if it meets on the last days of the month.
- **Suggested words:** 3. asks Stanwold and the finance director to bring the preferred investor's terms to the board in April 2027.
- **The document says:**
  - "with a preferred investor by the end of March 2027;"
  - "to bring the preferred investor's terms to the board in March 2027."
- **Raised by:** Consistency and finish 4

## Annex: points downgraded or set aside

**Downgraded** (in the list above, at their new place):

- Point 13 (Intended reader 4), from should fix to consider: The memo says the pricing detail is in the confidential annex for the board, so the board has it; a line on the implied value would still help, but the decision does not turn on it.
- Point 14 (Consistency and finish 2), from should fix to consider: Table 3's figure for the delay is Harnmoor's model and stands; only the reason the text gives for it is loose.

**Set aside:**

| Point | What it said | Why it was set aside |
|---|---|---|
| Claims and sources 4 | Check that the source supports wholesale gas prices having roughly tripled. | Not a contradiction: the price cap covers the whole bill, of which wholesale gas is one part, so a 26% rise in the cap fits a much larger rise in wholesale prices. The source's title does not undercut the claim. |
| Consistency and finish 5 | Take out the note that the memo is made up before it goes to the board. | Not a slip: the note marks the story as made up for readers of this repository, and stays by design. |
| Consistency and finish 6 | Use the same name for what is being sold in the summary and the resolution. | Not material: a resolution names the legal company, and the summary's shorthand for it is normal. |

## Against the answer key

**Not a blind test.** The reviewers knew of the faults in the answer key (examples/story/memo-faults.md) before they read, so this score is weaker evidence than a blind run's.

Found 5 of 5.

- **Found:** Fault 1, a table whose total does not add: Table 1's battery total is 400 MWh where the rows add to 380. By point 2 (Numbers 1).
- **Found:** Fault 2, a figure in the text that disagrees with the same figure in a table: senior debt of £152 million in the text, £146.0m in Table 2. By point 3 (Numbers 2 and Intended reader 2).
- **Found:** Fault 3, a claim with no source: the analysts' £80,000 per MW a year. By point 4 (Claims and sources 1).
- **Found:** Fault 4, a conclusion stronger than its evidence: a lower skip rate taken to show that merchant revenue risk is no longer material. By point 1 (Claims and sources 2, Intended reader 1, Ten minutes 1 and Consistency and finish 1).
- **Found:** Fault 5, a unit that changes between two mentions of the same figure: £27.10/MW/year in the risk table, £27.10/kW/year in section 2. By point 5 (Numbers 3 and Claims and sources 5).

## The count

| Reviewer | Raised | Kept | Downgraded | Merged | Set aside |
|---|---:|---:|---:|---:|---:|
| Intended reader | 6 | 3 | 1 | 2 | 0 |
| Ten minutes | 4 | 3 | 0 | 1 | 0 |
| Claims and sources | 5 | 3 | 0 | 1 | 1 |
| Numbers | 5 | 4 | 0 | 1 | 0 |
| Consistency and finish | 6 | 2 | 1 | 1 | 2 |
