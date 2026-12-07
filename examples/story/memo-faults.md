# The memo's planted faults: the answer key

*Made up for the Trinops demo story. [memo.md](memo.md) is the near-final memo Stanwold Advisory is about to send to Harnmoor Energy's board. Five faults were put in it on purpose, of the kinds a careful reviewer should catch before a board sees them. This key says where each is and what the right version would be, so the red team's demo can show its review caught them. The memo itself is never corrected: it stays as the red team's input.*

Each fault quotes the memo word for word, so a test can check the quote is still there.

## Fault 1. A table whose total does not add

- Kind: arithmetic
- Where: section 3, Table 1 (Portfolio 3), the Total row, Battery (MWh) column
- The memo says: `| **Total** | | **204.9** | **190** | **400** | | |`
- What is wrong: the four rows add to 120 + 60 + 200 + 0 = 380 MWh, not 400. The other two totals are right (204.9 MW of solar, 190 MW of batteries), and 380 MWh is also what two-hour batteries of 190 MW should store.
- The right version: the total is **380** MWh.

## Fault 2. A figure in the text that disagrees with the same figure in a table

- Kind: consistency between text and table
- Where: section 4, the paragraph under Table 2
- The memo says: `Senior debt of £152 million, 65% of the cost`
- What is wrong: Table 2 gives senior project debt as £146.0m. 65% of the £225.0m cost is £146.25m, so the table is right and the text is wrong; with £152 million the sources would add to £231.0m, not £225.0m.
- The right version: "Senior debt of £146.0 million, 65% of the cost, ..."

## Fault 3. A claim with no source

- Kind: sourcing
- Where: section 2, "Batteries: the need is clear, the revenue less so", the last paragraph
- The memo says: `Market analysts expect battery revenues to recover to about £80,000 per MW a year by 2028`
- What is wrong: no source is given, and none of the story's public sources gives battery revenue per MW (wholesale price spreads are not in any openly licensed source: see [facts.md](facts.md), "What the public sources do not give"). The claim does work in the argument: it is set against the base case to suggest headroom.
- The right version: take it out, or name a source the board can check. For example: "We have found no public forecast of battery revenue per MW. Harnmoor's base case of £58,000 per MW a year is a little above the £54,000 its operating batteries earned in 2025/26."

## Fault 4. A conclusion stronger than its evidence

- Kind: reasoning
- Where: section 6, the paragraph on the batteries
- The memo says: `which shows that the Balancing Mechanism now values batteries fully`
- The memo says: `Merchant revenue risk is therefore no longer a material concern`
- What is wrong: one measure has improved. A lower skip rate means batteries are dispatched more often; it says nothing about the prices they earn. The memo's own section 2 shows frequency response prices have collapsed and the Capacity Market price has more than halved, and its Table 3 shows battery revenue is the largest single sensitivity in the return. The recommendation to keep all 190 MW fully merchant does not follow from the evidence given.
- The right version: "The skip rate has fallen from 49% to 38% [S15], so batteries are dispatched more often. But frequency response and Capacity Market prices have fallen sharply, and battery revenue is the largest sensitivity in Table 3: merchant revenue remains the main risk to the return. Before financial close we will test contracting part of the batteries' revenue against keeping them merchant, and bring a recommendation to the board in March 2027." That test is the question the partner puts to the digital twin ([question.md](question.md)).

## Fault 5. A unit that changes between two mentions of the same figure

- Kind: units
- Where: section 5, the Risks table, the "Battery revenue" row
- The memo says: `£27.10/MW/year`
- What is wrong: section 2 and the source give the 2029/30 T-4 clearing price as £27.10/kW/year [S14]. Written per MW, the price is understated a thousandfold (£27.10/kW/year is £27,100/MW/year).
- The right version: `£27.10/kW/year`

## Not faults

Points a reviewer may raise that are deliberate, so a review that flags them as errors has misread the memo:

- The line in italics under the title saying the companies and their figures are made up: it is there for the demo.
- The solar build rate of 5.1 to 5.6 GW a year mixes a Great Britain range with a UK figure; the memo says so and calls it approximate.
- Construction costs, the project return and the sensitivities are Harnmoor's own figures and are labelled as such: no public source gives current panel or battery prices.
- The investors are named by letter only: they are under non-disclosure agreements ([client.md](client.md)).
