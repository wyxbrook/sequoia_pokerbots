# Boston v3 — experimental aggression and auction spending

This ZIP is a valid submission with agent.py at its root. It has not been submitted to your account. V2 is preserved and remains the recommended main bot: v3 implements the requested behavior but lost the direct simulator comparison.

## Requested behavior implemented

### Configurable bluff and semi-bluff frequencies

The constants near the top of agent.py are the settings. They control eligible opportunities, NOT an exact percentage of all dealt hands or all bets. Ordinary value bets happen before bluff selection when checked to, so the overall bet frequency of a draw can be higher than its bluff frequency.

| Opportunity | Base frequency |
| --- | ---: |
| Strong draw: >=12 distinct live straight/flush completion cards, or nut-flush draw with >=7 | 65% |
| Other draw with >=7 completion cards | 45% |
| Weaker draw with 3–6 completion cards, usually a gutshot | 20% |
| Selected pure-air hand, heads-up and in position | 12% |
| Semi-bluff raise with >=8 completion cards | 25%; 31.25% for a strong draw |
| Selected river ace-flush-blocker bluff | 15% |

For flop/turn opening bluffs, multiply by 0.75 out of position. All permitted two-opponent bluffs multiply by 0.45. Payout-caution situations multiply by 0.70. River blocker bluffs require heads-up, in position, no private pair/value tier and estimated equity <=35%.

Guardrails:
- No bluff against an all-in opponent and no bluff with three or more opponents.
- No pure-air bluff raise; raises require a live draw, >=22% sampled equity and call cost <=35% of the current eligible pot.
- No repeat bluff raise after hero has already raised on the street, and no bluff into two existing raises.
- Legal-minimum clamping cannot exceed a risk cap of 35% of hero's remaining stack or 125% of the eligible pot.
- Strong made hands use value logic rather than being counted as bluffs.
- Straight/flush completion cards are deduplicated; dead auction cards are removed. Board-only draws that do not require a hole card are not counted. These are completion outs, not guaranteed winning outs.
- A deterministic hash of table ID, hand, seat, hole cards and street chooses the mix. More events on the same street cannot reroll that decision. No mutable global random state or cross-table memory is used.

Typical opening bluff sizes: 60% pot for draws with >=7 outs; 40% for weaker draws/air; 60% for river blocker bluffs. Semi-bluff raises use current bet + call + max(2*call, 60% of pot after calling), subject to legality and risk caps.

Free-action value betting is also slightly wider: equity threshold max(0.46, 1/(opponents+1)+0.10), plus payout caution. V2 used max(0.48, 1/(opponents+1)+0.13). Preflop ranges and the other v2 protections are unchanged.

### Faster auction spending

- Planned remaining spending horizon is 2–6 useful auctions, based on effective opportunity approximated by our stack in BB and hands left; v2 used 3–12.
- In nonterminal situations, base allocation is the greater of 1/horizon or 65% times pot commitment, capped at 75%, then scaled by estimated equity improvement. It is always capped by actual balance.
- With a meaningful edge and at least 3 flop-chips remaining, it offers the entire remaining balance when all-in, at <=3 BB remaining stack, or in the final two possible hands.
- Budget is split across the three preferred cards; integer remainders are allocated, so it can offer an exact full balance.
- No spending without an estimated improvement of at least 0.04 over the default/uniform-flop reference. The expensive-opponent filter below takes priority even near the hand cap.

This seeks lower unused balances, not literal zero in every table. Bids on rejected cards cost nothing, a table can end before another auction, tiny balances below three are skipped, and unattractive expensive auctions are intentionally skipped. Forcing zero by wasting bids is not the objective.

### Skip expensive auctions unless the flop is exceptional

Current bids are sealed and unknowable. The filter uses only visible balances and past changes:
- A rival still in the hand must have at least max(30, 15% of our current balance) left to be considered able to contest the auction.
- That rival is classified as expensive if its smoothed observed payment is >=75 flop-chips OR it has cumulatively spent >=500 of the initial 1,000 flop-chips.
- The smoothed payment updates as 50% old estimate + 50% newly observed decrease when a balance falls; observations may span skipped hands and are a heuristic, not recovery of hidden bids.
- An exhausted rival does not trigger the filter.
- Against an expensive rival, bid zero unless the best candidate flop has estimated equity >=72%, OR equity >=50% and estimated improvement >=22 percentage points.

The bot evaluates all ten three-card combinations, rather than declaring an individual auction card good in isolation. Scores still use v2's bounded 20-world estimator against up to two sampled opponents and a power adjustment for larger fields. Exceptional thresholds are noisy heuristics, not guarantees.

## Validation and recommendation

Source SHA-256: f50cdc4c2b488a4d9c1da158c03551c0a2d7aaadb7be2709f902880b43365a07

- Source and final ZIP pass the supplied checker.
- 51 unit/regression tests passed, including distinct/dead outs, wheel draws, probability mixing, same-street stability, expensive-auction zero bids, exhausted rivals, full terminal-budget allocation and malformed memory.
- Synthetic eligible-opportunity mixing checks (2,000 each) observed: strong draws 67.15%, ordinary flush draws 44.90%, gutshots 19.35%, air 11.85%, selected river blockers 15.40%, strong draw raises 31.60%. These tests fix equity/tier to isolate the mixer; they are not measured whole-tournament bluff rates.
- 10 additional engine tables cover 2/3/6/8/10 players, alternative payouts and damaged memory. 3,117 v3 decisions, no rejected actions; this in-process coverage does not itself enforce process deadlines.
- 80 eight-player development tables, four copies per version: v3 11.40625 points per seat; v2 13.59375. Seed v3-development.
- 120 fresh-seed confirmation tables, four copies per version: v3 10.14583; v2 14.85417. Seed v3-confirmation-01. Paired per-table, per-seat difference -4.70833 points; approximate 95% interval [-7.06, -2.36]. Tables, not correlated seats, are the comparison units.
- Mean unused flop-chips at bust in the confirmation run: v3 57.80; v2 231.63. Lower unused balance did not translate into more points.
- 200 tables against supplied check_or_fold and min_raiser: v3 46.25 average points, 174 first places. Seed v3-baseline-01. Those opponents are weak.
- Zero failed decisions for every entry across all 400 process-level tables, with default 1 ms decisions and 100 ms time banks.
- Isolated CPU median times: preflop 0.0246 ms; auction 0.2860 ms; postflop 0.2160 ms. Ten-way stress p95 0.6283 ms. Maximum across 5,700 timing samples: 0.7086 ms; none exceeded 1 ms. This excludes IPC and is host-specific.
- Maximum observed memory in engine coverage: 219 bytes.

The fresh-seed results are evidence against promoting these settings over v2 in this test field. They do not isolate whether bluffing, the auction spending schedule, the expensive-rival filter, or interactions caused the drop. No real tournament test of v3 has occurred. No claim of optimality or stronger performance against other teams is made.

Recommended next experiment: keep v2 as the main submission and test bluff changes separately from auction changes. Do not increase all rates merely to achieve aggression or zero leftover currency.

## Reproduce comparisons

In the starter-kit environment, with both bot directories available:

```bash
poker-agent check boston-bot-v3/agent.py
poker-agent play boston-bot-v3 boston-bot-v2 boston-bot-v3 boston-bot-v2 boston-bot-v3 boston-bot-v2 boston-bot-v3 boston-bot-v2 --tables 120 --seed v3-confirmation-01 --no-history
poker-agent play boston-bot-v3 examples/check_or_fold examples/min_raiser --tables 200 --seed v3-baseline-01 --no-history
```

No new runtime dependency was added. The submission uses only the allowed standard library, eval7 and SDK. It uses no network, file writes, background tasks or subprocesses.
