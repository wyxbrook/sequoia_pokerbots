# Boston v6 — candidate based on the larger v2 hand sample

Upload this ZIP directly: `agent.py` is at its root. It contains the complete bot and evidence notes. The bot does not read the evidence files. This is a tested candidate, not a proven tournament-score improvement; retain v2 and v5 for comparison. No external submission was made.

## What the feedback establishes

The supplied `hands-690def26-bd84-416e-8c01-9e213aad4bdd-first-5000.jsonl.gz` actually contains 5,005 complete, unique table/seat records, 537,060 dealt hero hands and no filler appearances. There are zero recorded automatic fallback decisions. Mean recorded points are 15.1129 per table. Different opponent fields and deals prevent treating a change from an earlier download's score as a controlled effect of code changes.

The strongest evidence is a resource-allocation error: across 57,224 participated auctions, v2 paid above the conservative amount sufficient to force ANY chosen flop in 1,348 auctions. Payments exceeded that bound by 66,060 flop-chips in total. This is currency waste relative to a sufficient control bound, not 66,060 poker chips or proven point gains.

Example: iteration 28 / table 0 / hand 111, AK, offered Ks Tc 4s 6c 3h. V2 paid 201, while all rivals together had one flop-chip. At most six chips would suffice to force any chosen three-card flop, irrespective of their bids. The actual selected flop Ks Tc 3h can be forced for four under the tie rule. V6 retains v5's cap that addresses this error.

The mean remaining currency at bust is 331.26, median 271.5. This does not establish that all unused chips could profitably have been spent: the table ends unexpectedly on many busts, and auction control is valuable only when it improves the chosen flop. Do not optimize for an empty balance at every table.

## Betting errors and preserved fixes

Large losing hands were inspected as diagnostic examples, not automatically classified as mistakes. The following decisions are consistent with specific source-code weaknesses:

| History location | V2 action | Weakness | V6 on reconstructed public decision |
| --- | --- | --- | --- |
| Iteration 2889 / table 12 / hand 10 | A6 calls 2,434 on Js 8s 3s 8c Ah, facing a 3,049 river bet into about 98 | Top pair is overvalued against an extreme bet on a dangerous board | Fold |
| Iteration 4406 / table 9 / hand 11 | As Jc reraises to 2,036 on 6c 3c 8c 9c, after a raise from 279 to 837 | A J-high flush is treated as too strong against a raising range | Call |
| Iteration 594 / table 3 / hand 17 | Kh Jh reraises to 2,499 on 4h Ks 9c Qh 9h, after a raise from 568 to 1,774 | A flush on a paired river is overcommitted against a raise | Call |

V5 already makes those same fold/call/call decisions. V6 further reduces the estimated equity in these states, respectively from about 52.5% to 18.6%, 80.6% to 72.5%, and 77.8% to 76.2%. These are internal heuristic estimates, not measured true probabilities. The later revealed opponent cards are excluded from every reconstructed decision. Selected lost hands cannot establish total counterfactual profit.

Earlier corrections are retained: aggression persists between streets; calling a turn raise does not make the rival's river range appear passive; vulnerable made hands need stronger evidence before reraising; board-only pairs are not credited as personal value. Preflop and ordinary postflop settings are not globally loosened in response to a few expensive losses.

## Exact new change from v5

Only the postflop range/equity estimator changes. A new `range_refinement()` helper adds a bounded value bias for the opponent who is currently betting heavily, or who has already reraised or bet on multiple streets. Sampling remains 64 worlds heads-up, 40 against two/three opponents, and 24 against larger fields.

The current-pressure proxy is:

`min(amount_to_call, hero_stack) / max(1, pot - amount_to_call)`

This is the effective additional call relative to the other money in the displayed pot. It equals the usual bet-to-pot ratio in a simple heads-up first-bet situation, but is not a universal bet-size or side-pot formula. Uncallable excess does not increase the numerator. Existing eligible-pot handling remains responsible for call pricing.

For each relevant unknown opponent, the bot ranks the sampled hole-card combinations using the CURRENT board, not the sampled future runout. It then applies the following additional factors to samples below a rank cutoff:

| Public evidence, in priority order | Sample rank cutoff | Weight below cutoff |
| --- | --- | --- |
| Current aggressor, pressure at least 2 | 85th percentile | 0.08 |
| Current aggressor, pressure at least 1 | 75th percentile | 0.20 |
| Reraise or aggression on at least two streets | 70th percentile | 0.30 |
| Other situations | None | No extra weighting |

These multiply the existing made-hand/preflop weights. They do not imply a fixed bluff percentage, and no combination is eliminated solely by this rule. For opponents with observed, smoothed raising frequency above 40%, the extra factor is at least 0.50. Full hand ranks can distinguish high and low flushes if the cutoff separates them; they do not guarantee that every weak and strong flush receives a different factor. Equal ranks remain equal, preserving shared-board ties. Publicly revealed hands are evaluated exactly.

These are explicit heuristics, not a calibrated solver. Small samples, extreme weighting, multiway pots, and unusual opponents can still produce poor estimates. The thresholds were fixed before fresh-seed comparisons and were not tuned to their outcomes.

## Preflop, auctions and bluffing

- **Preflop:** same positional ranges, short-stack decisions, raise sizing and blind-defense rules as v5. This release adds no wider starting-hand range.
- **Auctions:** keep moderate spending over an estimated 3–12 useful-auction horizon, the costly-rival skip unless a flop is exceptional, and the exact sufficient-control cap from v5. With all rivals broke, the default first three cards require zero bids; other choices require only one to three. All-in rivals still count as bidders. Current sealed rival bids are never observed or used.
- **Postflop bluffs:** keep the existing base frequencies at eligible opportunities: 35% strong draws, 25% ordinary draws, 10% gutshots, and 10% draw raises (12.5% for strong draws). Position, multiple opponents, payout pressure, legal raise sizes and risk caps reduce or veto them. Pure-air and river-blocker bluff rates remain zero. These are not percentages of all dealt hands.
- **Memory:** schema stays at version 4 for compatibility; all per-table observations travel in the returned memory. No network calls, simulator imports, mutable global table state, file writes, background work or new dependencies are added.

## Validation and stopping rule

79 unit/regression tests pass. Coverage includes ordinary bets preserving the old estimator, larger bets reducing marginal-hand equity in controlled fixtures, uncallable excess, passive callers, previous-street aggression, loose opponents, nuts, shared-board ties, exact shown cards and the three historical decisions above. Existing auction tests exhaustively check 4,620 legal small-budget scenarios.

The in-process engine harness covers 10 tables at 2/3/6/8/10 players with alternate payouts and malformed-memory injections: 4,005 bot decisions, zero rejected actions and maximum observed memory of 221 bytes. This harness does not enforce process deadlines.

The 5,700-call CPU benchmark excludes IPC. Median times were 0.0220 ms preflop, 0.2794 ms auction, 0.2752 ms postflop; ten-way stress p95 was 0.7796 ms. Two calls exceeded 1 ms; the observed maximum was 1.1093 ms. These host-specific timings were collected while other validation work was active. Process tests use the normal 100 ms table bank; zero failures does not imply every decision completed under 1 ms.

Development: 80 tables against v2, four seats per version, v6 12.5625 versus v2 12.4375 points per seat. Fresh confirmation runs used different seeds and the same frozen candidate:

| Comparison | Tables | V6 mean points/seat | Other mean | V6 minus other | Approx. 95% interval for difference |
| --- | ---: | ---: | ---: | ---: | --- |
| v6 vs v2 | 200 | 12.7875 | 12.2125 | +0.5750 | [-1.26, 2.41] |
| v6 vs v5 | 200 | 11.9875 | 13.0125 | -1.0250 | [-2.89, 0.84] |

The intervals use table-level differences, not correlated individual seats. These results do not establish superiority against either version or the real tournament field. Supplied-baseline run: 200 tables, v6 46.0000 mean points and 172 first places, against check_or_fold and min_raiser. Those are weak opponents. Across all 680 process-level tables, there were 0 failed decisions for all entries combined.

The completion criterion for this iteration is met: diagnose concrete leaks, retain proven bid-control safeguards, add one bounded range change, pass legality/deadline checks and report fresh comparisons. Do not keep tuning until one seed happens to show a large win. Test this candidate against the real field while retaining v2/v5; promote it on performance only with stronger comparative evidence.

Source SHA-256: `aaed166c52a91cd3acc96a6af50aadb160baa1c1302e27625645f43675a665f5`

## Reproduce the fresh comparisons

Use the supplied Python 3.12 SDK environment with the named version folders and starter kit available:

```bash
poker-agent check boston-bot-v6/agent.py
poker-agent play boston-bot-v6 boston-bot-v2 boston-bot-v6 boston-bot-v2 boston-bot-v6 boston-bot-v2 boston-bot-v6 boston-bot-v2 --tables 200 --seed v6-confirmation-v2 --no-history
poker-agent play boston-bot-v6 boston-bot-v5 boston-bot-v6 boston-bot-v5 boston-bot-v6 boston-bot-v5 boston-bot-v6 boston-bot-v5 --tables 200 --seed v6-confirmation-v5 --no-history
poker-agent play boston-bot-v6 starter-kit/examples/check_or_fold starter-kit/examples/min_raiser --tables 200 --seed v6-baseline --no-history
```

Evidence files include raw simulator summaries, source check/hash, test output, engine timing, historical aggregates and selected public-prefix regression outcomes. Reconstructed prefixes infer some engine fields and do not reproduce every legal-reopening or uncalled-refund detail. They are regression fixtures, not full counterfactual tournament replays.
