# Boston v4 — history-informed range and value-betting repair

This ZIP can be uploaded directly; agent.py is at its root. The notes and evidence are not read by the bot. No submission or account changes were made automatically. Prior versions remain preserved.

## What the new history says

File: hands-61812d38-c866-4bf4-9283-db2ac53a9471-first-1000.jsonl.gz.

- 1,025 complete table pairs: 1,000 scored and 25 filler appearances.
- 113,633 dealt hero hands across all appearances.
- Zero automatic fallback actions.
- Mean final recorded points over scored tables: 18.49 (first uploaded test: 11.04).
- Voluntary preflop participation: 23.00% (first test: 13.50%).
- Fold frequency on preflop decisions facing a raise: 84.47% (first test: 92.49%).
- Mean unused flop-chips at bust: 338.58; median 265 (first test: mean 909.80; median 925).

The tournament fields/deals differ; these comparisons are descriptive, not a controlled causal effect. Non-point statistics include filler appearances. Recorded points may not reconstruct official totals if organizers apply unexported resampling continuations or corrections.

### Version fingerprint

The file has no source hash. Reconstructing 500 auction decisions from decision-visible history, v2 reproduced 471 bids (94.2%), including 428 of 457 nonzero bids. V3 reproduced 15, all zero bids. This is strongly consistent with v2, not proof of the exact submitted source. Reconstruction approximates table configuration and some chip-return details. No opponent cards shown later were supplied to the auction model.

### Concrete remaining leak

V2 conditions its opponent range mainly on the current street. A turn raise can effectively disappear from the equity estimate after the river is dealt. V2 can then lead a weak hand into the very opponent whose turn raise it just called. It also treats sufficiently frequent raisers almost as random hands, even after a strong line.

Across the uploaded hands there were 419 river opportunities to act without facing a river bet after an opponent was the turn's final aggressor. Hero led 223 times, including 135 classified as board-only or one-pair-strength holdings by the bot's tier heuristic. Those 223 hands collectively WON about 193 BB; they are not all demonstrated losing bets. The concern is the information-loss bug and costly examples, not a claim that this entire category loses money.

Examples addressed:

| Iteration / table / hand | Hero | River board | Old lead | v4 response to reconstructed state |
| --- | --- | --- | ---: | --- |
| 113 / 18 / 6 | Ac 7c | Ah 4h Td Ts 9c | 618 | Check |
| 230 / 7 / 3 | As Kh | Qd Tc Ks 7d Kc | 376 | Check |
| 255 / 16 / 5 | 9d 9h | 2h 6d Kh Ts 5d | 735 | Check |
| 716 / 6 / 50 | Jc Js | 9d 6s 9c 5s 3d | 2,843 | Check |
| 884 / 13 / 7 | Qc Jh | Ts 8s 9c 5s Kd | 2,039 | Check |
| 895 / 2 / 34 | Qc Qh | 6c 4d 4c Ah 5c | 1,144 | Check |

All six fixtures use only the public action prefix plus hero's cards; no opponent hole cards were visible. Tests verify behavior changes, not the counterfactual profit from checking. Later opponent actions are unknown. Some other large losses, such as KK versus worse hands getting lucky, are normal variance and were not treated as a reason to fold premiums.

## Changes

### Preserve range information across streets

`line_context()` scans the public hand history and tracks, for each seat:
- Preflop raising.
- Total postflop raises and which streets contain them.
- Actual reraises, distinguished from first bets on a street.
- Postflop calls.
- The previous street's final aggressor.

Equity weights now retain this information on later streets. Repeated barrels and reraises use stronger value ranges. Prior calls also receive modest conditioning. A frequent raiser gets wider weights, but does not bypass range filtering entirely.

The weights remain heuristic, not trained probabilities. In particular, present-board strength is a proxy for the range implied by earlier actions; this is not a full temporal range solver.

### Stop automatic large leads with marginal value

- After an opponent was the previous street's final aggressor, generally check to them. Leading requires a high made-hand tier and >=86% sampled equity; on paired/three-flush boards it also requires at least a full house category.
- Without that restriction, free-action value bets require a private top-pair/overpair-or-better tier. Weaker pairs no longer bet merely because they beat enough random hands.
- Ordinary value bets are 35% pot; strong value bets are 60% pot.
- Marginal hands facing a repeated strong line require an extra 8 percentage points beyond the normal pot-odds/uncertainty threshold.
- Value raises need >=84% equity heads-up or >=78% multiway, plus payout caution and an extra 5 percentage points on paired/three-flush boards.

These safeguards can miss thin value and can be exploited by excessive aggression. They address observed mistakes but are not a claim of equilibrium play.

### Keep selective draw aggression

The configurable base frequencies are now 35% for strong draws, 25% for ordinary draws, 10% for gutshots, and 10% for draw raises (12.5% for strong draw raises). Position, multiway and payout-caution reductions still apply. No draw bluff is attempted into an earlier reraise or two-street betting line. Pure-air and selected river-blocker bluff rates are set to zero pending stronger evidence.

These are probabilities at eligible opportunities, not a fixed percentage of all dealt hands. Value bets are separate. The same-street hash, legal/risk caps, no bluffing against all-in players, and dead-card-aware draw detection are retained.

### Moderate auction spending

V3's broad accelerated spending hurt the direct comparison. V4 returns to v2-style pacing: a 3–12 useful-auction horizon and learned per-card spending caps. It keeps the requested skip rule for expensive opponents when no candidate flop is exceptional. It offers its entire remaining balance only on an exceptional opportunity in the final two possible hands, rather than on every useful all-in auction.

All five auction cards remain excluded from future draws. Bidding remains a noisy, bounded estimator rather than an auction solver. The objective is points, not mechanically reaching a zero resource balance.

Preflop strategy is unchanged from v2/v3. No new dependency is required. All per-table learning remains in bounded JSON memory, now version 4. There is no mutable global table state, network, subprocess, background work, or file writing.

## Test design

The uploaded history informed the repairs and is not an untouched validation set. The six historical fixtures deliberately cover selected losing hands. Fresh-seed simulator matches, not those selected fixtures, evaluate comparative performance.

- 59 unit/regression tests pass, plus all six historical-prefix behavior checks.
- 10 additional engine tables cover 2/3/6/8/10 players, alternate payouts and damaged memory; 4,016 v4 decisions with no rejected actions. This in-process coverage does not enforce process deadlines.
- CPU medians: preflop 0.0223 ms, auction 0.3047 ms, postflop 0.2745 ms. Ten-way stress p95 0.7283 ms. Three of 5,700 samples exceeded 1 ms; worst 2.2117 ms. IPC is excluded; timings are host-specific. Process tests use the normal 1 ms decision limit and 100 ms time bank.
- Maximum observed table memory: 226 bytes.
- 80 development tables versus v2: v4 12.90625 points per seat, v2 12.09375. Four seats per version, randomized seating; seed v4-development. This small advantage alone is inconclusive.

Source SHA-256: 296aeda6a39465e03389c295c1d6a283e856670174a0084b8a5d1ae4a439af7b

Fresh-seed results are appended below and retained as JSON in evidence/.

## Fresh-seed outcomes

- ab-confirmation: 200 tables; seed `v4-confirmation-01`; mean points per seat {'v4': 12.5125, 'v2': 12.4875}; failed decisions across all entries: 0.
- vs-v3: 80 tables; seed `v4-v3-confirmation`; mean points per seat {'v4': 14.34375, 'v3': 10.65625}; failed decisions across all entries: 0.
- baseline-200: 200 tables; seed `v4-baseline`; mean points per seat {'v4': 46.1}; failed decisions across all entries: 0.

Against v2, the paired per-table, per-seat difference is +0.025 points, with an approximate 95% interval [-1.90, +1.95]. This is effectively tied, not proof of superiority. The comparison uses tables as units because seats within a table are correlated. Against v3, the reported mean is a sample result, not a confidence interval.

All 560 process-level tables (80 development, 200 v2 confirmation, 80 v3 comparison, 200 supplied-baseline tables) completed with zero failed decisions for every entry. Standard decision limits/time banks were enabled; isolated timing outliers still exist.

Recommendation: v4 is a tested repair candidate for the next real tournament, not an established scoring upgrade over v2. Keep v2 as the fallback. The key next validation is whether the repaired range logic reduces expensive marginal-hand leads against the actual field without sacrificing too much value. Do not infer that more aggression or more auction spending must be better.

## Reproduction

In the supplied Python 3.12 SDK environment with the respective bot directories available:

```bash
poker-agent check boston-bot-v4/agent.py
poker-agent play boston-bot-v4 boston-bot-v2 boston-bot-v4 boston-bot-v2 boston-bot-v4 boston-bot-v2 boston-bot-v4 boston-bot-v2 --tables 200 --seed v4-confirmation-01 --no-history
poker-agent play boston-bot-v4 boston-bot-v3 boston-bot-v4 boston-bot-v3 boston-bot-v4 boston-bot-v3 boston-bot-v4 boston-bot-v3 --tables 80 --seed v4-v3-confirmation --no-history
poker-agent play boston-bot-v4 examples/check_or_fold examples/min_raiser --tables 200 --seed v4-baseline --no-history
```

Evidence files include aggregate history analysis, version fingerprint, selected decision-prefix regressions, unit-test results, engine/timing coverage and tournament summaries. The full source of the bot is agent.py. Existing SDK/engine code was not modified.
