"""Boston v6: bounded value-range refinement for overbets and strong betting lines; bounded sampling, editable ranges, and budgeted sealed auctions.

Only immutable card/range lookups live globally. All table learning travels in
memory. Equity estimates and bidding rules are heuristics, not a solved strategy.
"""
import hashlib
import itertools
import json
import random

import eval7
import poker_agent_sdk
from poker_agent_sdk import Action, GameState

RANKS = "23456789TJQKA"
CARD_NAMES = tuple(r + s for r in RANKS for s in "cdhs")
CARDS = tuple(eval7.Card(c) for c in CARD_NAMES)
CARD_ID = {c: i for i, c in enumerate(CARD_NAMES)}
FLOPS = tuple(itertools.combinations(range(5), 3))
ROYAL_FLUSH = eval7.evaluate([eval7.Card(c) for c in ("As", "Ks", "Qs", "Js", "Ts")])


# Frequencies are for ELIGIBLE opportunities, not a quota of all dealt hands.
STRONG_DRAW_BLUFF = 0.35
DRAW_BLUFF = 0.25
GUTSHOT_BLUFF = 0.10
AIR_BLUFF = 0.0
DRAW_RAISE_BLUFF = 0.10
RIVER_BLOCKER_BLUFF = 0.0
HIGH_AUCTION_PAYMENT = 75
HIGH_CUMULATIVE_SPEND = 500
EXCEPTIONAL_EQUITY = 0.72
EXCEPTIONAL_GAIN = 0.22


def hand_key(cards):
    a, b = sorted((RANKS.index(c[0]) for c in cards), reverse=True)
    return RANKS[a] + RANKS[b] + ("" if a == b else "s" if cards[0][1] == cards[1][1] else "o")


def expand(text):
    """Small range syntax: explicit hands plus pair notation such as 77+."""
    result = set()
    for token in text.split():
        if token.endswith("+"):
            result.update(r + r for r in RANKS[RANKS.index(token[0]):])
        else:
            result.add(token)
    return frozenset(result)


# Starting heuristics for Boston; these are NOT imported solver charts.
EARLY = expand("77+ ATs AJs AQs AKs KJs KQs QJs AJo AQo AKo")
MIDDLE = EARLY | expand("55 66 A8s A9s KTs QTs JTs T9s KQo ATo")
CUTOFF = MIDDLE | expand("22 33 44 A2s A3s A4s A5s A6s A7s K9s Q9s J9s 98s 87s 76s KJo QJo")
BUTTON = CUTOFF | expand("K2s K3s K4s K5s K6s K7s K8s Q8s J8s T8s 97s 86s 65s 54s A2o A3o A4o A5o A6o A7o A8o A9o KTo QTo JTo")
PREMIUM = expand("QQ+ AKs AKo")
VALUE = expand("TT+ AQs AKs AQo AKo")
DEFEND = expand("66+ ATs AJs AQs AKs KJs KQs QJs JTs T9s AQo AKo KQo")


def preflop_score(a, b):
    """Cheap ranking of hole cards for range weighting and short-stack play."""
    hi, lo = max(a // 4, b // 4) + 2, min(a // 4, b // 4) + 2
    if hi == lo:
        return 0.48 + hi * 0.029
    return (0.16 + hi * 0.024 + lo * 0.010 + (0.045 if a % 4 == b % 4 else 0)
            + (0.025 if hi - lo == 1 else 0) - (0.025 if hi - lo > 4 else 0))


SCORES = tuple(tuple(preflop_score(a, b) for b in range(52)) for a in range(52))


def read_memory(raw):
    default = {"v": 4, "stats": [[0, 0] for _ in range(10)], "balances": [], "spend": 9.0, "paid": [0.0]*10}
    try:
        data = json.loads(raw) if raw else default
        if not isinstance(data, dict) or data.get("v") != 4:
            return default
        stats = data.get("stats")
        balances = data.get("balances")
        spend = data.get("spend")
        paid = data.get("paid")
        if (not isinstance(paid,list) or len(paid)!=10
                or any(type(v) not in (int,float) or not 0<=v<=1000000 for v in paid)
                or not isinstance(stats, list) or len(stats) != 10
                or any(not isinstance(x, list) or len(x) != 2
                       or any(type(v) is not int or not 0 <= v <= 100000 for v in x)
                       or x[1] > x[0] for x in stats)
                or not isinstance(balances, list) or len(balances) not in (0, 2, 3, 4, 5, 6, 7, 8, 9, 10)
                or any(type(v) is not int or not 0 <= v <= 1000000 for v in balances)
                or type(spend) not in (int, float) or not 0 <= spend <= 1000000):
            return default
        return data
    except (ValueError, TypeError, UnicodeError, RecursionError):
        return default


def learn(state, data):
    for event in state.events:
        if event.seat is not None and event.seat != state.seat and event.kind in ("raise", "call", "check", "fold"):
            row = data["stats"][event.seat]
            if row[0] >= 1000:
                row[0] //= 2
                row[1] //= 2
            row[0] += 1
            row[1] += event.kind == "raise"
    balances = state.variant.get("flop_chips_by_seat", [])
    previous = data["balances"]
    if previous and len(previous) == len(balances):
        for i,(old,new) in enumerate(zip(previous,balances)):
            if i != state.seat and old > new:
                data["paid"][i] = round(0.5*data["paid"][i]+0.5*(old-new),2)
        payments = [max(0, a - b) for i, (a, b) in enumerate(zip(previous, balances)) if i != state.seat]
        if payments and max(payments) > 0:
            # Total observed payment is not a per-card bid; use a conservative scale.
            observed = max(payments) / 3
            data["spend"] = round(0.75 * data["spend"] + 0.25 * observed, 2)
    data["balances"] = list(balances)


def aggression(data, seat):
    actions, raises = data["stats"][seat]
    return (raises + 2) / (actions + 12)


def passive(state):
    if state.can("check"):
        return Action.check()
    if state.can("fold"):
        return Action.fold()
    if state.can("call"):
        return Action.call()
    legal = state.legal_actions[0]
    return Action(legal.kind, legal.min_amount)


def raise_to(state, total):
    legal = state.can("raise")
    if legal is None:
        return Action.call() if state.can("call") else passive(state)
    return Action.raise_to(max(legal.min_amount, min(legal.max_amount, int(total))))


def rng_for(state):
    # Reproducible without mutable global RNG state or Python's salted hash.
    seed = 17 + state.hand_number * 1009 + state.seat * 97 + len(state.history) * 31
    for c in state.cards + state.board:
        seed = (seed * 53 + CARD_ID[c]) & 0xFFFFFFFF
    return random.Random(seed)


def position_range(state):
    alive = sorted(s.seat for s in state.seats if s.status != "busted")
    order = sorted(alive, key=lambda s: (s - state.button) % len(state.seats))
    # order: button, small blind, big blind, early ... cutoff (HU: button, BB).
    index = order.index(state.seat)
    if index == 0:
        return BUTTON
    if len(order) <= 3 or index in (1, 2):
        return CUTOFF
    behind = len(order) - index
    return CUTOFF if behind == 1 else MIDDLE if behind <= 3 else EARLY


def risk_margin(state, hero):
    """Payout-sensitive caution, not a full ICM solver."""
    paid = sum(p > 0 for p in state.config.payouts)
    if paid <= 1 or state.players_remaining > paid + 1 or state.players_remaining <= 2:
        return 0.0
    shorter = any(0 < s.stack < hero.stack * 0.6 for s in state.seats if s.seat != hero.seat)
    return 0.035 if shorter else 0.015


def preflop(state, data):
    hero = state.seats[state.seat]
    bb = max(1, state.blinds.big_blind)
    call = min(state.to_call, hero.stack)
    key = hand_key(state.cards)
    a, b = (CARD_ID[c] for c in state.cards)
    score = SCORES[a][b]
    raises = [e for e in state.history if e.kind == "raise"]
    opponents = [x for x in state.seats if x.seat != state.seat and x.status in ("active", "all_in")]
    effective = min(hero.stack + hero.bet, max((x.stack+x.bet for x in opponents), default=0))
    depth = effective / bb
    margin = risk_margin(state, hero)
    open_range = position_range(state)
    if not raises:
        limpers = sum(e.kind == "call" for e in state.history)
        # Real heads-up/button and blind-vs-blind opening opportunities.
        alive = sorted((x.seat for x in state.seats if x.status != "busted"),
                       key=lambda x:(x-state.button) % len(state.seats))
        is_sb = state.seat == (alive[0] if len(alive)==2 else alive[1])
        steal = state.seat == state.button or (is_sb and len(opponents)==1)
        if steal:
            open_range = BUTTON
        eligible = key in open_range or (steal and score >= 0.47)
        if depth <= 12:
            cutoff = (0.46 if steal else 0.51 if len(opponents)<=3 else 0.55) + margin
            if depth <= 6:
                cutoff -= 0.035
            if (eligible or depth <= 6) and score >= cutoff:
                return raise_to(state, hero.stack + hero.bet)
            return passive(state)
        if eligible:
            return raise_to(state, (2.2 + min(limpers, 3)) * bb)
        return passive(state)
    raiser = raises[-1].seat
    loose = raiser is not None and aggression(data, raiser) > 0.40
    price = call / max(1, state.pot + call)
    # Do not jump from an ordinary three-bet to a 100-BB shove with AK/QQ.
    if key in PREMIUM or (loose and key in VALUE):
        if depth <= 22 or (key in ("AA", "KK") and len(raises)>=3):
            return raise_to(state, hero.stack + hero.bet)
        if len(raises)>=3:
            if price <= 0.30 and call <= hero.stack * 0.22:
                return Action.call() if state.can("call") else passive(state)
            return passive(state)
        target = raises[-1].amount * (2.3 if len(raises)>=2 else 3.0)
        if target >= (hero.bet+hero.stack)*0.45 and key in ("AA","KK"):
            target = hero.bet+hero.stack
        return raise_to(state, target)
    if depth <= 12:
        cutoff = (0.54 if loose else 0.60) + margin
        if score >= cutoff and price <= 0.40:
            return Action.call() if state.can("call") else passive(state)
        return passive(state)
    if len(raises)>=2:
        if key in VALUE and price<=0.27 and call<=hero.stack*0.16:
            return Action.call() if state.can("call") else passive(state)
        return passive(state)
    # Infer opener position from PUBLIC seat/button information, not hidden cards.
    alive = sorted((x.seat for x in state.seats if x.status != "busted"),
                   key=lambda x:(x-state.button)%len(state.seats))
    late = raiser in (alive[0], alive[1], alive[-1]) or len(alive)<=4
    is_bb = state.seat == (alive[1] if len(alive)==2 else alive[2])
    defend = key in DEFEND or ((late or loose) and key in CUTOFF)
    if is_bb and raises[-1].amount <= 3.5*bb:
        defend = defend or key in BUTTON or (score>=0.46 and late)
    if defend and price <= (0.36 if is_bb else 0.32) and call <= hero.stack*0.20:
        return Action.call() if state.can("call") else passive(state)
    return passive(state)


def available_deck(state):
    # All FIVE auction cards are unavailable: selected ones are on the board,
    # rejected ones can never be hole cards or future board cards.
    known = set(state.cards + state.board)
    known.update(state.variant.get("auction_cards", ()))
    for seat in state.seats:
        known.update(seat.shown_cards)
    return [i for i, c in enumerate(CARD_NAMES) if c not in known]


def made_tier(a, b, board_ids, rank):
    """Hole-card contribution, not simply 'the board contains a pair'."""
    category = rank >> 24
    ranks = [x//4 for x in board_ids]
    ra, rb = a//4, b//4
    if category >= 4:
        if len(board_ids)==5 and rank == eval7.evaluate([CARDS[x] for x in board_ids]):
            return 0
        return 5
    if category == 3:
        return 4 if max(ranks.count(r) for r in set(ranks)) < 3 else 0
    matches = {r for r in (ra,rb) if r in ranks}
    if category == 2 and ra != rb and len(matches)==2:
        return 3
    if ra == rb:
        if ranks.count(ra):
            return 4
        return 2 if ra > max(ranks) else 1
    if matches:
        return 2 if max(matches)==max(ranks) else 1
    return 0


def line_context(state):
    """Keep public aggression across streets; distinguish bets from reraises."""
    n=len(state.seats)
    pre=set();raises=[0]*n;reraises=[0]*n;streets=[0]*n;calls=[0]*n;current=[0]*n
    street=0;bet=False;last=None;previous=None
    for e in state.history:
        if e.kind=="board":
            previous=last
            last=None;bet=False;street+=1;current=[0]*n
        elif e.kind=="raise":
            if street==0:
                pre.add(e.seat)
            else:
                raises[e.seat]+=1
                current[e.seat]+=1
                streets[e.seat]|=1<<street
                reraises[e.seat]+=bet
                last=e.seat
            bet=True
        elif e.kind=="call" and street:
            calls[e.seat]+=1
    return {"pre":pre,"raises":raises,"reraises":reraises,"streets":streets,
            "calls":calls,"current":current,"previous":previous}


def range_refinement(state,seat,context):
    """Return (quantile, weak-weight) for an aggressor; never use hidden cards.

    Pressure measures the effective call relative to money already in the pot
    before that unpaid amount. Uncallable excess is not treated as hero's risk.
    The mixture leaves bluffs possible; this is not an automatic overbet fold.
    """
    hero=state.seats[state.seat]
    pressure=min(state.to_call,hero.stack)/max(1,state.pot-state.to_call)
    largest=max(x.bet for x in state.seats)
    current=state.to_call>0 and state.seats[seat].bet==largest and context["current"][seat]>0
    if current and pressure>=2.0:return 0.85,0.08
    if current and pressure>=1.0:return 0.75,0.20
    if context["reraises"][seat] or context["streets"][seat].bit_count()>=2:
        return 0.70,0.30
    return None


def equity(state, data, context=None):
    """Bounded weighted rollout, refining strong lines by actual made-hand rank.

    Full ranks can separate weak and strong hands within the same category when
    the sampled cutoff lies between them. Cutoffs use decision-visible samples,
    not a lookup of later outcomes.
    """
    opponents=[x for x in state.seats if x.seat!=state.seat and x.status in ("active","all_in")]
    if not opponents:return 1.0
    board_ids=[CARD_ID[c] for c in state.board]
    board=[CARDS[i] for i in board_ids]
    hole=[CARDS[CARD_ID[c]] for c in state.cards]
    deck=available_deck(state)
    unknown=[x for x in opponents if len(x.shown_cards)!=2]
    shown=[[CARDS[CARD_ID[c]] for c in x.shown_cards] for x in opponents if len(x.shown_cards)==2]
    context=context or line_context(state)
    profiles=[(x.seat in context["pre"],context["raises"][x.seat],context["reraises"][x.seat],
               context["streets"][x.seat].bit_count(),context["calls"][x.seat],aggression(data,x.seat)) for x in unknown]
    refinements=[range_refinement(state,x.seat,context) for x in unknown]
    rng=rng_for(state)
    samples=64 if len(opponents)==1 else 40 if len(opponents)<=3 else 24
    missing=5-len(board)
    evaluate=eval7.evaluate
    columns=[[] for _ in unknown]
    rows=[]
    for _ in range(samples):
        draw=rng.sample(deck,missing+2*len(unknown))
        final_board=board+[CARDS[i] for i in draw[:missing]]
        ours=evaluate(hole+final_board)
        best,ties,weight=ours,1,1.0
        ranks=[]
        for j,(raised_pre,raise_count,reraise_count,barrel_count,call_count,frequency) in enumerate(profiles):
            a,b=draw[missing+2*j:missing+2*j+2]
            other=[CARDS[a],CARDS[b]]
            rank=evaluate(other+final_board)
            if rank>best:best,ties=rank,1
            elif rank==best:ties+=1
            if raised_pre and frequency<0.40:
                weight*=1.0 if SCORES[a][b]>=0.56 else 0.28
            current_rank=0
            if raise_count or call_count:
                current_rank=evaluate(other+board)
                tier=made_tier(a,b,board_ids,current_rank)
                if reraise_count>=1 or barrel_count>=2:weights=(0.025,0.06,0.18,0.65,1.0,1.0)
                elif raise_count:weights=(0.10,0.25,0.65,1.0,1.0,1.0)
                else:weights=(0.45,0.75,1.0,1.0,1.0,1.0)
                w=weights[tier]
                if frequency>0.40 and raise_count:w=0.30+0.70*w
                if missing and tier<2:
                    suits=[x%4 for x in board_ids]+[a%4,b%4]
                    if max(suits.count(su) for su in set(suits))>=4:w=max(w,0.30)
                weight*=w
            if refinements[j]:columns[j].append(current_rank)
            ranks.append(current_rank)
        for other in shown:
            rank=evaluate(other+final_board)
            if rank>best:best,ties=rank,1
            elif rank==best:ties+=1
        rows.append((1/ties if ours==best else 0.0,weight,ranks))
    cutoffs=[sorted(columns[j])[int((samples-1)*r[0])] if r else 0 for j,r in enumerate(refinements)]
    wins=total=0.0
    for share,weight,ranks in rows:
        for j,r in enumerate(refinements):
            if r and ranks[j]<cutoffs[j]:
                # Even observed frequent raisers retain some strong-value bias.
                floor=max(r[1],0.50) if profiles[j][-1]>0.40 else r[1]
                weight*=floor
        total+=weight;wins+=share*weight
    return wins/total if total else 0.0


def eligible_pot(state, call):
    """Exclude side-pot chips hero cannot win, using public contribution events."""
    contributed = [0] * len(state.seats)
    street = [0] * len(state.seats)
    for e in state.history:
        if e.kind == "board":
            street = [0] * len(state.seats)
        elif e.seat is not None:
            if e.kind == "ante":
                contributed[e.seat] += e.amount
            elif e.kind in ("blind", "call"):
                contributed[e.seat] += e.amount
                street[e.seat] += e.amount
            elif e.kind == "raise":
                contributed[e.seat] += max(0, e.amount - street[e.seat])
                street[e.seat] = e.amount
    cap = contributed[state.seat] + call
    return min(state.pot, sum(min(c, cap) for c in contributed)) if cap else state.pot


def bluff_roll(state):
    """Stable per table/hand/street: extra actions cannot reroll the bluff coin."""
    key = f"{state.config.table_id}:{state.hand_number}:{state.seat}:{','.join(state.cards)}:{len(state.board)}"
    return int.from_bytes(hashlib.blake2s(key.encode(),digest_size=8).digest(),"big") / 2**64


def draw_info(state):
    """Count distinct LIVE straight/flush completion cards requiring our hole cards.

    These are draw completions, not guaranteed winning outs (board pairs and
    higher draws can beat us). Equity still prices the possible losing outcomes.
    """
    result={"outs":0,"flush":0,"straight":0,"nut_flush":False}
    if len(state.board) not in (3,4):
        return result
    hole=[CARD_ID[c] for c in state.cards]
    board=[CARD_ID[c] for c in state.board]
    all_ids=hole+board
    ranks={c//4+2 for c in all_ids}
    board_ranks={c//4+2 for c in board}
    if 14 in ranks:ranks.add(1)
    if 14 in board_ranks:board_ranks.add(1)
    missing_ranks=set()
    runs=[set(range(start,start+5)) for start in range(1,11)]
    if not any(run<=ranks for run in runs):
        for run in runs:
            absent=run-ranks
            if len(absent)==1 and (run & ranks)-board_ranks:
                missing_ranks.update(14 if x==1 else x for x in absent)
    suits=[c%4 for c in all_ids]
    flush_suits={su for su in range(4) if suits.count(su)==4 and any(c%4==su for c in hole)}
    available=available_deck(state)
    flush={c for c in available if c%4 in flush_suits}
    straight={c for c in available if c//4+2 in missing_ranks}
    result.update(outs=len(flush|straight),flush=len(flush),straight=len(straight),
                  nut_flush=any(c//4==12 and c%4 in flush_suits for c in hole))
    return result


def bluff_action(state, value, tier, pot, call):
    """Return a bounded bluff/semi-bluff, or None to use the normal decision."""
    legal=state.can("raise")
    if legal is None or tier>=3:
        return None
    opponents=[x for x in state.seats if x.seat!=state.seat and x.status in ("active","all_in")]
    if not 1<=len(opponents)<=2 or any(x.status=="all_in" for x in opponents):
        return None
    last_board=max((i for i,e in enumerate(state.history) if e.kind=="board"),default=-1)
    street=state.history[last_board+1:]
    if any(e.kind=="raise" and e.seat==state.seat for e in street):
        return None
    if sum(e.kind=="raise" for e in street)>=2:
        return None
    context=line_context(state)
    if any(context["reraises"][x.seat] or context["streets"][x.seat].bit_count()>=2 for x in opponents):
        return None
    hero=state.seats[state.seat]
    order=sorted([hero.seat]+[x.seat for x in opponents],key=lambda i:(i-state.button-1)%len(state.seats))
    in_position=order[-1]==hero.seat
    draws=draw_info(state)
    strong=draws["outs"]>=12 or (draws["nut_flush"] and draws["outs"]>=7)
    if call:
        # No pure-air bluff raises. Do not use bluffing to call an unaffordable bet.
        if draws["outs"]<8 or value<0.22 or call>pot*0.35:
            return None
        probability=DRAW_RAISE_BLUFF*(1.25 if strong else 1.0)
        target=hero.bet+call+max(2*call,(pot+call)*0.60)
    elif len(state.board)==5:
        # A narrow river bluff: ace flush blocker, no private pair, in position.
        suits=[c[1] for c in state.board]
        blocker=any(c[0]=="A" and suits.count(c[1])>=3 for c in state.cards)
        if tier!=0 or not in_position or not blocker or len(opponents)!=1 or value>0.35:
            return None
        probability=RIVER_BLOCKER_BLUFF
        target=hero.bet+pot*0.60
    else:
        if strong:probability=STRONG_DRAW_BLUFF
        elif draws["outs"]>=7:probability=DRAW_BLUFF
        elif draws["outs"]>=3:probability=GUTSHOT_BLUFF
        elif tier==0 and in_position and len(opponents)==1:
            probability=AIR_BLUFF
        else:return None
        probability*=1.0 if in_position else 0.75
        target=hero.bet+pot*(0.60 if draws["outs"]>=7 else 0.40)
    probability*=1.0 if len(opponents)==1 else 0.45
    if risk_margin(state,hero)>0:probability*=0.70
    # Clamping to the legal minimum must not silently turn a small bluff into a shove.
    target=max(legal.min_amount,min(legal.max_amount,int(target)))
    risk=target-hero.bet
    if risk>hero.stack*0.35 or risk>pot*1.25:
        return None
    if bluff_roll(state)<probability:
        return Action.raise_to(target)
    return None


def postflop(state,data):
    hero=state.seats[state.seat]
    call=min(state.to_call,hero.stack)
    board_ids=[CARD_ID[c] for c in state.board]
    board=[CARDS[c] for c in board_ids]
    if len(board)==5 and eval7.evaluate(board)==ROYAL_FLUSH:
        return Action.call() if state.can("call") else passive(state)
    pot=eligible_pot(state,call)
    context=line_context(state)
    value=equity(state,data,context)
    a,b=(CARD_ID[c] for c in state.cards)
    rank=eval7.evaluate([CARDS[a],CARDS[b]]+board)
    tier=made_tier(a,b,board_ids,rank)
    opponents=[x for x in state.seats if x.seat!=state.seat and x.status in ("active","all_in")]
    caution=risk_margin(state,hero)
    facing_pressure=any(context["reraises"][x.seat] or context["streets"][x.seat].bit_count()>=2 for x in opponents)
    previous=context["previous"]
    previous_rival=previous is not None and previous!=state.seat and any(x.seat==previous for x in opponents)
    suits=[c%4 for c in board_ids];ranks=[c//4 for c in board_ids]
    dangerous=max(suits.count(su) for su in set(suits))>=3 or len(set(ranks))<len(ranks)
    if call==0:
        # A call of a turn raise must not erase the opponent's range on the river.
        if previous_rival:
            if tier<4 or value<0.86 or (dangerous and (rank>>24)<6):
                return passive(state)
        threshold=max(0.48,1/(len(opponents)+1)+0.13)+caution
        # Equity versus random hands is not evidence worse hands call a large bet.
        marginal=(tier<2) or (tier==2 and len(board)==5 and facing_pressure)
        if not marginal and value>=threshold and state.can("raise"):
            fraction=0.60 if tier>=3 and value>0.78 else 0.35
            return raise_to(state,hero.bet+max(state.blinds.big_blind,pot*fraction))
        bluff=bluff_action(state,value,tier,pot,call)
        return bluff if bluff is not None else passive(state)
    price=call/max(1,pot+call)
    margin=(0.045 if len(board)==5 else 0.075)+caution
    if facing_pressure and tier<=2:
        margin+=0.08
    if value<price+margin:
        # A bounded draw raise is permitted only without the strong-line guard.
        bluff=bluff_action(state,value,tier,pot,call)
        return bluff if bluff is not None else passive(state)
    # Paired-board flushes / monotone-board straights need stronger confirmation.
    threshold=(0.84 if len(opponents)==1 else 0.78)+caution
    if dangerous:threshold+=0.05
    if tier>=3 and value>threshold and state.can("raise"):
        return raise_to(state,hero.bet+call+max(2*call,(pot+call)*0.65))
    bluff=bluff_action(state,value,tier,pot,call)
    return bluff if bluff is not None else Action.call() if state.can("call") else passive(state)


def auction(state, data):
    legal = state.can("bid")
    balance = legal.max_amount if legal else 0
    bids = [0]*5
    offered = state.variant.get("auction_cards",())
    if balance<=0 or len(offered)!=5:
        return Action("bid",cards=tuple(bids))
    cards=[CARDS[CARD_ID[c]] for c in offered]
    hole=[CARDS[CARD_ID[c]] for c in state.cards]
    deck=available_deck(state)
    rng=rng_for(state)
    opponents=sum(s.seat!=state.seat and s.status in ("active","all_in") for s in state.seats)
    sampled=min(opponents,2)
    worlds=[rng.sample(deck,2+2*sampled) for _ in range(20)]
    scores=[]
    evaluate=eval7.evaluate
    for combo in FLOPS:
        flop=[cards[i] for i in combo]
        won=0.0
        for draw in worlds:
            board=flop+[CARDS[draw[0]],CARDS[draw[1]]]
            own=evaluate(hole+board)
            best,ties=own,1
            for j in range(sampled):
                rank=evaluate([CARDS[draw[2+2*j]],CARDS[draw[3+2*j]]]+board)
                if rank>best:best,ties=rank,1
                elif rank==best:ties+=1
            if own==best:won+=1/ties
        scores.append((won/len(worlds))**(opponents/max(1,sampled)))
    return auction_bids(state,data,scores)


def guaranteed_flop_bid(state, selected):
    """Sufficient bids to force selected cards against ALL legal rival bids.

    Rival total currency bounds the score of any one omitted card. An earlier
    selected card can tie that bound; a later one must exceed it by one.
    Returns None if public balance information is incomplete.
    """
    balances=state.variant.get("flop_chips_by_seat")
    if not isinstance(balances,(list,tuple)) or len(balances)!=len(state.seats):
        return None
    rivals=[x.seat for x in state.seats if x.seat!=state.seat and x.status in ("active","all_in")]
    if any(type(balances[i]) is not int or balances[i]<0 for i in rivals):
        return None
    maximum_score=sum(balances[i] for i in rivals)
    first_omitted=min(i for i in range(5) if i not in selected)
    return tuple(maximum_score+int(i>first_omitted) if i in selected else 0 for i in range(5))


def auction_bids(state,data,scores):
    """Select a spending budget; current sealed bids are never observable."""
    balance=state.can("bid").max_amount
    bids=[0]*5
    if balance<=0:return Action("bid",cards=tuple(bids))
    best_index=max(range(10),key=lambda i:scores[i])
    best=FLOPS[best_index]
    reference=0.25*scores[0]+0.75*sum(scores)/10
    improvement=scores[best_index]-reference
    balances=state.variant.get("flop_chips_by_seat",[])
    rivals=[s.seat for s in state.seats if s.seat!=state.seat and s.status in ("active","all_in")]
    # High past spend matters only for opponents still able to contest this auction.
    expensive=any(i<len(balances) and balances[i]>=max(30,balance*0.15) and
                  (data["paid"][i]>=HIGH_AUCTION_PAYMENT or 1000-balances[i]>=HIGH_CUMULATIVE_SPEND)
                  for i in rivals)
    exceptional=(scores[best_index]>=EXCEPTIONAL_EQUITY or
                 (scores[best_index]>=0.50 and improvement>=EXCEPTIONAL_GAIN))
    if expensive and not exceptional:
        return Action("bid",cards=tuple(bids))
    if improvement<0.065:
        return Action("bid",cards=tuple(bids))
    hero=state.seats[state.seat]
    bb=max(1,state.blinds.big_blind)
    hands_left=max(1,state.config.hand_cap-state.hand_number+1)
    horizon=max(3,min(12,(hero.stack+hero.bet)/bb/4+3))
    horizon=min(horizon,max(1,hands_left/3))
    committed=state.pot/max(1,state.pot+hero.stack)
    if hands_left<=2 and exceptional:
        budget=balance
    else:
        fraction=min(0.55,max(1/horizon,committed*improvement*2))
        budget=min(balance,int(balance*fraction*min(1.8,0.6+improvement*4)))
        target=max(8,int(data["spend"]*1.8)+1)
        if hero.status=="all_in" or committed>0.65:
            target=max(target,int(balance*improvement*0.5))
        budget=min(budget,3*target)
    guaranteed=guaranteed_flop_bid(state,best)
    if guaranteed is not None and sum(guaranteed)<=balance:
        if sum(guaranteed)<=budget or balance<3:
            return Action("bid",cards=guaranteed)
    if balance<3:
        return Action("bid",cards=tuple(bids))
    amount,remainder=divmod(budget,3)
    for j,i in enumerate(best):bids[i]=amount+(j<remainder)
    return Action("bid",cards=tuple(bids))


class Agent(poker_agent_sdk.Agent):
    def act(self, state: GameState, memory: bytes) -> tuple[Action, bytes]:
        data = read_memory(memory)
        learn(state, data)
        if state.phase == "auction":
            action = auction(state, data)
        elif state.phase == "betting":
            action = postflop(state, data) if state.board else preflop(state, data)
        else:
            action = passive(state)
        # Never send a truncated JSON document; small configurations can reset learning.
        packed = json.dumps(data, separators=(",", ":")).encode()
        return action, packed if len(packed) <= state.config.memory_bytes else b""
