# Round 3 analysis and Boston V8 experiment

## Release decision

Keep V5 as the recommended baseline. V8 is an experimental candidate, not an established improvement. Do not replace the competition submission merely because its version number is larger. Nothing was submitted or deployed.

## What was analyzed

The attached file contains 5,161 distinct table records, 733,372 table-hands, and 571,865 hands dealt to the export owner, identified by its header as **a_b**. Of those tables, 156 mark the owner as a filler; 5,005 contribute to the previously computed 13.7183-point owner average. No duplicate table records were found. The new attachment is byte-for-byte identical to the earlier Round 3 workspace file; these are not two independent datasets.

Input SHA-256: `efba8484b75571ce86333ca006160ec4ecbfefbbc40c75e6e13c4efee5aa97cd`.

The screenshot supplies leaderboard rank, not strategy. The figures below are independently recomputed from the public hand events. Opponents appear in only 157–208 of these owner-selected tables; these are not their full competition histories. Counts include filler appearances. Differences in cards, stack depth, position, surviving to later hands and opponents can explain part of the observed rate differences. These descriptive rates do not establish that copying a rate improves results.

## Leading-team behavior

VPIP means the fraction of dealt hands with a voluntary preflop call or raise; PFR means the fraction with at least one preflop raise. Facing-raise columns count action opportunities, including responses to reraises; they are **not** standard first-opportunity three-bet statistics. Postflop folds are conditional on facing a bet. Auction payment is total currency spent on selected cards per auction, including zero payments; it does not reveal individual bids.

| Team | Tables | VPIP % | PFR % | Fold facing preflop raise % | Reraise facing preflop raise % | Fold facing postflop bet % | Mean auction payment |
|---|---:|---:|---:|---:|---:|---:|---:|
| a_b | 5161 | 21.0 | 15.5 | 85.6 | 2.6 | 55.6 | 59.3 |
| Du-o | 192 | 23.6 | 22.1 | 73.2 | 23.1 | 38.4 | 88.3 |
| Situational Awareness | 197 | 28.8 | 25.6 | 68.8 | 23.6 | 63.8 | 72.4 |
| BHTG | 190 | 29.6 | 24.5 | 71.5 | 15.9 | 54.4 | 53.1 |
| Preesh | 192 | 35.8 | 30.8 | 71.0 | 15.2 | 59.5 | 46.3 |
| Magnus RLsen | 175 | 39.8 | 35.1 | 73.9 | 15.3 | 46.0 | 53.6 |
| NP Complete | 174 | 34.1 | 32.2 | 71.4 | 23.1 | 63.9 | 50.6 |
| 0_o GTO Slop | 208 | 37.0 | 31.3 | 64.7 | 20.5 | 72.3 | 34.6 |
| Hotwheels | 181 | 32.4 | 29.8 | 78.4 | 13.9 | 61.2 | 60.5 |
| artisans | 183 | 32.2 | 31.0 | 65.2 | 31.7 | 61.7 | 70.9 |
| Golem All in | 200 | 27.5 | 22.2 | 80.8 | 7.3 | 46.0 | 50.9 |
| Group Chat | 174 | 22.5 | 18.4 | 85.4 | 4.7 | 65.1 | 62.1 |
| mao | 195 | 23.9 | 19.8 | 77.6 | 13.2 | 40.3 | 67.0 |
| team bj | 157 | 32.3 | 27.3 | 82.1 | 7.3 | 48.0 | 53.8 |
| Team 175 | 165 | 26.9 | 21.9 | 77.9 | 10.2 | 48.6 | 58.6 |
| DependablePokerOracle | 197 | 27.8 | 24.4 | 75.4 | 17.1 | 52.0 | 47.6 |

### What these observations support

- **Du-o:** selective participation (23.6%), but raises in almost every entered hand (22.1% PFR), responds aggressively to preflop raises, and folds less often postflop. Its average auction payment is higher. This is consistent with selective aggression; it does not reveal exact ranges, bluff rates or a bidding algorithm.
- **Situational Awareness:** wider preflop entry and frequent reraises, followed by more postflop folding than Du-o. This contradicts the idea that all leaders simply call more after the flop.
- **BHTG:** wider entry and more preflop pressure than a_b, with postflop folding close to ours and lower auction spending. High auction expenditure is not a common requirement for success.
- **Preesh and Magnus RLsen:** substantially wider entry ranges in this observed sample. Their raw frequencies cannot safely be copied into every position and stack depth.
- **Our most testable weakness:** 85.6% folding and only 2.6% reraising at preflop raised-action opportunities, compared with 68.8–73.2% folding and 15.9–23.6% reraising for the top three. This motivates testing selective pressure, not indiscriminate calling.
- **All-in frequency alone is misleading:** preflop all-in raises per 100 dealt hands are 4.9 for a_b, 9.5 for Du-o, 13.4 for Situational Awareness and 6.8 for BHTG. These are not matched-depth comparisons and do not prove the shoves are profitable. They do refute the claim that the leaders simply avoid all-ins.

We cannot recover folded cards, exact opening ranges, private rival auction bids, or source code from this export. No opponent names or IDs are hard-coded into V8; seats are anonymous at runtime.

## Implemented change

V8 starts from V5, whose previous validation was more favorable than the tighter V7. It adds one preflop value-reraise branch for TT, JJ, AQs and AQo:

1. Exactly one prior raise, from a late-position opener (or a table with at most four remaining players).
2. The open is at most 3 BB, effective depth exceeds 12 BB, no other active player has cold-called above the big blind, and the existing payout-caution heuristic is zero.
3. Reraise to three times the opening total, respecting the legal minimum, only if that total is at most 35% of effective starting chips.
4. Otherwise fall through to V5's original decision rules.

This adds no new shove trigger. V5's existing short-stack and premium-hand shove rules remain; **V8 is not the V7 five-BB-only style**. Auction, postflop, memory format and dependencies are unchanged. Stronger pressure in these exact spots is a hypothesis tested below, not a conclusion inferred from the leaderboard.

## Validation and results

| Comparison | Tables | V8 average points per seat | Opponent average |
|---|---:|---:|---:|
| Development vs V5 | 80 | 11.6875 | 13.3125 |
| Frozen vs V5 | 400 | 12.7000 | 12.3000 |
| Frozen vs V6 | 200 | 13.1375 | 11.8625 |

Frozen V8–V5 difference: **0.4000** points per seat; approximate 95% interval **[-0.9884, 1.7884]**. Tables are the independent units: four seats per version are averaged inside each table before computing the difference. The 400 confirmation tables use a fresh fixed seed and unchanged source after development. The interval is descriptive and does not establish real-field performance.

The weak-reference baseline scored 45.1500 over 200 tables against check_or_fold and min_raiser. Across all 880 process-test tables there were 0 failed decisions. Baseline opponents are not substitutes for the leaders' unavailable bots.

- 76 unit/regression tests passed, including new value-reraise, weak-hand exclusion, commitment, large-open, cold-caller, early-position and bubble guards.
- Ten in-process real-engine tables covered 2/3/6/8/10 players, alternate payouts and malformed memory: 3971 bot decisions, zero rejected actions, maximum memory 226 bytes.
- Host-specific timing excludes IPC. See `evidence/validation.json` for percentiles and occasional calls above 1 ms. The process tests use the standard table time bank; zero failures is not a guarantee every call finishes within 1 ms.
- SDK submission checker passed. ZIP contains `agent.py` at its root. Source SHA-256: `3a28fa3c10c676bc4afe85f864f905e393f0c809cbd538d80692c96e6ee8317e`.

## Next development decision

Do not keep retuning this branch until a favorable random seed appears. Retain the tested experiment and V5 rollback. The next distinct hypothesis worth testing is opponent-specific preflop adaptation: separate fold-to-open and fold-to-reraise observations from generic all-street aggression, shrink sparse observations toward conservative priors, and condition on stack depth and position. That change needs its own frozen comparison and timing budget. It has not been implemented in V8.

## Reproduction and handoff

No Git repository is attached in this workspace, so there is no branch or HEAD to report. Source hashes identify the frozen files. All changes are isolated in `boston-bot-v8` and `v8-work`; earlier bot versions are preserved. No SDK or engine source was changed.

From the original workspace with the supplied SDK environment:

```bash
.venv/bin/python -m unittest discover -s v8-work/tests
.venv/bin/poker-agent check boston-bot-v8/agent.py
.venv/bin/poker-agent play boston-bot-v8 boston-bot-v5 boston-bot-v8 boston-bot-v5 boston-bot-v8 boston-bot-v5 boston-bot-v8 boston-bot-v5 --tables 400 --seed round3-v8-frozen-confirmation --history v8-work/results/confirmation-v5.jsonl.gz
.venv/bin/python v8-work/summarize.py
```

The development archive preserves source, verification scripts, machine-readable evidence, the frozen confirmation replay and V5 rollback source. It does not include the private input export or the SDK/dependencies.
