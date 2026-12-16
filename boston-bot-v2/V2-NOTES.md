# Boston v2 — history-informed revision

Upload this ZIP directly: agent.py is at its root. The other files document the changes and evidence. The bot reads no extra files. This is a new submission; v1 has not been overwritten or deployed.

## What the uploaded history showed

The uploaded file contains 1,033 complete table pairs: 1,000 scored and 33 filler appearances. There are 101,712 dealt hero hands across those appearances and no automatic fallback actions. Mean final recorded points for the 1,000 scored tables: 11.04. These are recorded history points, not a reconstruction of any unexported resampling continuations or official leaderboard corrections.

Across all appearances, 36,988 of 39,990 preflop decisions facing a raise were folds (92.5%). Voluntary preflop participation occurred in 13,733 hands (13.5%). These frequencies are observations, not proof that every fold was incorrect. The changes selectively expand small-raise defense rather than indiscriminately calling more.

For 989 observed busts, the mean unspent flop-chip balance was 909.8; median 925. Hero paid 13.95 flop-chips per participated auction on average, versus 25.84 for opponents in those auctions. This suggests the previous budget was too conservative, but unspent resources alone do not prove profitable bids were available.

Large losses included weak-value overraises: A5 on 4d Qh Ah Jh Qd raised to 2,028 after a third barrel (iteration 500, table 8, hand 18), and AQ on Ad 8h Kc 9h raised to 1,774 after a flop raise/reraise and another turn bet (iteration 769, table 12, hand 16). The revision prohibits value reraising those one-pair/board-pair holdings solely on high equity versus random hands. Another case had AK jump from a 46 open and an 88 three-bet straight to 2,292 (iteration 818, table 11, hand 15); the revision makes a normal-sized four-bet instead.

Not every loss was a leak. The largest chip loss in BB in the inspected subset included KK getting in ahead of QQ and losing on the river. The bot is not trained to avoid strong hands because of unlucky outcomes. Public final opponent cards were used to explain results, never supplied as hidden information to strategy decisions.

## Changes to the bot

### Preflop

- Uses an effective depth capped by the largest remaining opponent stack, instead of only hero's stack.
- Recognizes big blind, late-position raisers, heads-up button and small-blind steal opportunities.
- Defends additional suited/broadway hands against small late raises. Big-blind widening applies only to raises at most 3.5 BB, with price and stack-fraction caps.
- Uses 2.2 BB opens plus one BB per limper (capped at three).
- Short-stack shove thresholds depend on steal opportunities and opponents remaining. At six BB or less, thresholds loosen further to reduce blind attrition.
- Premium three-bets are generally 3x; four-bets are 2.3x. A normal three-bet no longer automatically causes a deep AK/QQ shove. At <=22 effective BB premium hands still shove, and AA/KK retain aggressive stack-off branches.
- Retains explicit hand ranges and conservative multiple-raise defense. It is not a solver range system and does not model every opponent's effective stack separately.

### Auction

- Evaluates all ten candidate flops with 20 common sampled worlds against up to two opponents. For more opponents, uses a power adjustment as a cheap approximation.
- Compares the best flop to a mixture of 25% default flop equity and 75% average equity across all candidates, rather than only the first three cards. This is a heuristic for uncertain rival selection, not a fitted opponent bid model.
- Can bid to defend an already-favorable default flop.
- Bids when estimated improvement is >=0.065. Budgets use current stack depth, remaining hands and pot commitment; all-in/high-commitment hands may spend more.
- Initial opponent spending scale increases from 3 to 9. Per-card target is generally max(8, floor(1.8*learned spending)+1), bounded by total budget and balance. Still places equal support on three selected cards.
- Spending remains finite and legal. Bids do not guarantee selection; auction spending inference is still coarse and may combine multiple skipped hands.

### Postflop

- Evaluates whether sampled opponents actually contribute to a made hand. A shared board pair is no longer automatically treated as personal value.
- Gives stronger ranges to repeat raises and multi-barrel river bets; retains some bluff probability and flush draws on earlier streets.
- Requires a genuine two-pair-or-better value tier AND equity >0.82 heads-up / >0.75 multiway, plus payout caution, before raising a bet. A one-pair hand can still call appropriately.
- Uses 64 rollouts heads-up, 40 versus two/three opponents, and 24 in larger pots. All rejected auction cards stay excluded.
- Retains pot-odds checks, contribution-based eligible-pot caps, legal raise clamps, royal-board tie handling and small payout-sensitive caution.

All table state remains in small, defensive JSON memory (version 2). No mutable global table state, network, subprocesses, background work or file writes. Only standard library, eval7 and the supplied SDK are imported.

## Validation

Source SHA-256: b9291e36678426bc717d889f2eb592562c13b0c1619b89f05c43fe1bf0fde973

Python 3.12.14, eval7 0.1.11, pokerkit 0.7.6, unchanged supplied SDK/engine.

- 27 unit/regression tests passed.
- Additional engine coverage: 10 tables spanning 2, 3, 6, 8 and 10 players, normal and winner-take-all payouts, damaged memory. 3,299 v2 decisions; no rejected actions. This coverage does not itself enforce process deadlines.
- 80 development comparison tables: four v2 and four v1 seats, randomized seating. Mean points per seat: v2 18.375; v1 6.625. Seed v2-development.
- 120 fresh-seed confirmation tables with the same mixed-version design: v2 18.7917; v1 6.2083. Seed v2-confirmation-01. Approximate 95% interval for paired per-table, per-seat difference: +10.69 to +14.48 points. Tables, not correlated individual seats, are the units used for this interval.
- In that confirmation run, mean unused flop-chips at bust: v2 304.46; v1 918.83. This supports increased resource use but does not isolate the contribution of auction changes from other changes.
- 200 three-player baseline tables: v2 47.75 points, 185 first places. Seed v2-baseline-01. Other entries: supplied check_or_fold and min_raiser.
- Zero failed decisions for every entry across all 400 process-level tables. Normal 1 ms decisions and 100 ms time banks were enabled.
- CPU-only median act times: preflop 0.0202 ms; auction 0.2732 ms; postflop 0.2032 ms. Ten-way stress p95 0.7665 ms. Four timing samples across 5,700 benchmark calls exceeded 1 ms; worst 1.6834 ms. Timings exclude IPC and are host-specific. Zero failures does not mean every call was below 1 ms.

Historical regression fixtures use public decision prefixes, fresh opponent priors, covering opponent stacks and simplified legal raise minimums. They check specific behavior, not exact historical counterfactual profitability. Their details are in evidence/history-regressions.json.

## Reproduce the main comparison

In the original starter-kit environment with both bot directories available:

```bash
poker-agent check boston-bot-v2/agent.py
poker-agent play boston-bot-v2 boston-bot boston-bot-v2 boston-bot boston-bot-v2 boston-bot boston-bot-v2 boston-bot --tables 120 --seed v2-confirmation-01 --no-history
poker-agent play boston-bot-v2 examples/check_or_fold examples/min_raiser --tables 200 --seed v2-baseline-01 --no-history
```

Use boston-bot for the preserved original v1 directory. The submission ZIP can also be checked directly with poker-agent check.

## Limits and next decision

The exploratory uploaded history informed the changes; it is not an untouched validation set. The fresh-seed simulator results establish improvement against v1 in these fields, not improvement against real teams. No new real tournament has been run or submitted automatically.

Remaining limitations include noisy weighted equity, approximate multiway auction value, no exact ICM solver, no tier-by-tier side-pot equity, no opponent-specific positional ranges, combined all-street aggression counts, and no balanced bluff strategy. The stronger-line filter counts raises, which is a proxy for barrels rather than a full action-tree model. Generic risk caution and short-stack thresholds remain heuristics.

Next: run one real competition test using v2 and compare points, preflop defense, costly postflop raises, and remaining auction balances. Avoid tuning additional thresholds solely to beat v1.
