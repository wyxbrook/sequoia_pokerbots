# Boston v5 — targeted auction waste fix on top of v4

Upload this ZIP directly if you want to test the candidate. agent.py is at its root. The additional files document the evidence; the agent does not read them. No account submission was made. V4 remains preserved.

## What the confirmed v3 history adds

The new file contains 1,035 complete table pairs: 1,000 scored and 35 filler appearances, covering 108,090 dealt hero hands. Zero automatic fallbacks were recorded.

| Observation | Confirmed v2 history | Confirmed v3 history |
| --- | ---: | ---: |
| Mean recorded points, scored tables only | 18.49 | 13.94 |
| Median payment at first participated auction | 51 | 214 |
| Mean payment at first participated auction | 57.85 | 224.26 |
| Mean unused flop-chips at bust | 338.58 | 72.91 |
| Median unused flop-chips at bust | 265 | 2 |
| Participated auctions with exactly zero chips available | 0 | 1,256 |

Different tournaments, opponents and deals mean the score difference is not a controlled estimate of the effect of bluffing or auction spending. The action/resource statistics include filler appearances. The confirmed v3 history supports the earlier decision not to adopt its aggressive spending schedule, but does not identify each component's separate causal contribution. Recorded points may differ from official totals if organizers use unexported resampling continuations or corrections.

V3 reached exactly zero currency in 467 table appearances; among those tables, the median hand of first exhaustion was 95. V2 generally retained at least a tiny balance, so 'not exactly zero' should not be interpreted as always having useful buying power.

### One specific waste pattern is provable

V3 paid more than 3*(rivals' combined remaining balance + 1) in 102 auctions, totaling 9,745 chips above that conservative guarantee bound. V2 did so in 259 auctions, totaling 12,702 above the same bound. These are resource amounts, not poker-chip profit or point gains.

Examples from the confirmed v3 file:

- Iteration 48 / table 9 / hand 112: KK, offered Qc 3h 3c Ac 2h. Every rival had zero flop-chips. The chosen flop was Qc 3h 3c, already the default. Hero paid 310; zero bids would have selected that same flop.
- Iteration 15 / table 19 / hand 50: hero paid 86 with all rivals at zero. At most three chips suffice to force any desired three-card flop; the actual selected combination can be forced even more cheaply using tie priority.
- Iteration 83 / table 21 / hand 10: hero paid 181 while rivals had six chips combined. Three bids of seven would guarantee any chosen flop, for at most 21 chips.

The old bots sized support using estimated importance and historical spending without capping it by what opponents could possibly bid now. V4 retains that issue even though it spends more moderately than v3.

## Exact code change

`guaranteed_flop_bid(state, selected)` computes a sufficient allocation to force a chosen set of three cards against EVERY legal distribution of rivals' current balances.

Let M be the sum of flop-chip balances of all other active/all-in players in this hand. No omitted card can receive more than M from opponents. For each selected card i:

- Bid M when i precedes every omitted card in auction order; it wins a tie.
- Otherwise bid M+1; it strictly beats every omitted card's maximum score.
- Bid zero on omitted cards.

When v4's planned spend is at least this sufficient allocation, v5 uses the allocation instead. It never increases a normal budget to buy this guarantee. If public balances are incomplete, it conservatively keeps the old behavior rather than assuming opponents are broke. Folded/busted players are excluded, but all-in players are included because they still bid.

With rivals at zero, the default first three cards need no bid. Other combinations need only one, two or three chips. A remaining balance of one or two is now usable when it suffices to force the selected combination; otherwise the tiny balance is left unspent.

The guarantee concerns WHICH FLOP IS SELECTED, not whether that flop wins the poker hand or whether the sampling model chose the best flop. Future play and opponent responses can still change, so resource savings do not establish a tournament scoring improvement.

## What is deliberately unchanged

All v4 preflop ranges, postflop range persistence, value-betting safeguards, selective draw-bluff settings, expensive-rival auction filter, and normal auction budget policy are unchanged. The table-memory schema remains version 4 for compatibility. This is a narrow update, not another wholesale strategy rewrite.

The new history also contains expensive v3 calls/leads that v4 already avoids in reconstructed decision-visible prefixes:

- Iteration 349 / table 1 / hand 14: 77 on 8h 8s 3c called 1,943 after a huge raise. V4 folds the reconstructed decision.
- Iteration 757 / table 5 / hand 17: QQ on 7s 3h 3s Th 8c led 796 after calling a turn raise. V4 checks the reconstructed decision.

Neither reconstruction exposes the opponent's later cards. These are selected regression examples, not estimates of counterfactual hand profit. Set-over-set and other strong-hand losses were not automatically labeled mistakes. This evidence does not justify raising or lowering every bluff rate again, so no such change was made.

## Validation

- 69 unit/regression tests pass.
- The guarantee was checked for every target flop and every aggregate rival-bid vector with total <=M for M=0..5: 4,620 cases. All produced the intended flop under the actual score/tie ordering.
- Tests cover zero-cost default flops, one/two-chip control, summing multiple rival balances, all-in bidders, folded opponents, unavailable balance information and all previous v4 protections.
- Additional engine coverage: 10 tables at 2/3/6/8/10 players and alternate payouts, with malformed-memory cases; 4,016 bot decisions and no rejected actions. This in-process harness does not enforce process deadlines.
- Isolated CPU medians: preflop 0.0220 ms, auction 0.2819 ms, postflop 0.2510 ms. Ten-way stress p95 0.6351 ms. One of 5,700 calls exceeded 1 ms; worst 2.4304 ms. Timings exclude IPC and are host-specific.
- Maximum observed memory: 226 bytes.
- 80-table development comparison, four v5 and four v4 seats with randomized seating: 12.5 points per seat each, zero failures. Seed v5-development.

Fresh-seed simulator results and source hash are appended below. Zero failed decisions does not imply every call was under 1 ms: process tests use the normal 100 ms time bank.

## Fresh-seed outcomes

- 200 confirmation tables, four seats per version: v5 12.2875 points per seat, v4 12.7125. Seed v5-confirmation-01.
- Paired per-table, per-seat difference -0.4250; approximate 95% interval [-2.26, 1.41]. Tables, not correlated individual seats, are comparison units. This does not establish superiority or inferiority.
- 200 supplied-baseline tables: v5 44.8 mean points, 164 first places. Other entries were check_or_fold and min_raiser. Seed v5-baseline. These opponents are deliberately weak.
- Zero failed decisions for every entry across all 480 process-level tables (80 development, 200 confirmation, 200 baseline).

Source SHA-256: ec4b2c67dc48ff0056a3638310cd5f153390f1daf877b3cec7fa816e9aa50ba5

Recommendation: v5 is a tested resource-waste fix, not a proven scoring upgrade. Keep v4 as fallback. Test v5 against the real field before promoting it on performance grounds. The actual-flop guarantee is supported by the bid rule and exhaustive tests; tournament profit is not guaranteed.

## Reproduce the main checks

Within the supplied Python 3.12 SDK environment, with the bot directories available:

```bash
poker-agent check boston-bot-v5/agent.py
poker-agent play boston-bot-v5 boston-bot-v4 boston-bot-v5 boston-bot-v4 boston-bot-v5 boston-bot-v4 boston-bot-v5 boston-bot-v4 --tables 200 --seed v5-confirmation-01 --no-history
poker-agent play boston-bot-v5 examples/check_or_fold examples/min_raiser --tables 200 --seed v5-baseline --no-history
```

No SDK/engine code or dependency was changed. The new helper uses only public seat statuses, balances and auction order. The source retains v4's 1 ms-oriented bounded calculations and per-table memory rules. No network, subprocesses, file writes, global table state or background work are introduced.
