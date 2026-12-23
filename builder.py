"""Plan a full PC around the parts that are already chosen, within a budget."""
import rules

# What matters for each use. Judgement calls: change them here.
WEIGHTS = {
    "gaming": {"gpu_gaming": .55, "cpu_gaming": .25, "ram": .12, "storage": .08},
    "video": {"cpu_work": .40, "gpu_gaming": .30, "ram": .20, "storage": .10},
    "coding": {"cpu_work": .50, "ram": .35, "storage": .15},
    "ai": {"gpu_ai": .60, "ram": .20, "cpu_work": .10, "storage": .10},
    "everyday": {"cpu_work": .35, "ram": .35, "storage": .30},
}
GPU_OPTIONAL = {"coding", "everyday"}
PENALTY = {"ok": 0, "warn": .5, "unknown": 1.0, "fail": 0}
STOCK_PENALTY = {"order item": 1.0, "remote stock": .3, "stock not seen": .3}
PRICE_PENALTY = .4 / 1000  # per krone, so the plan does not spend money for almost no gain


def curve(value, points):
    """Straight lines between (value, score) points."""
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if value <= x1:
            return y0 + (y1 - y0) * max(0, value - x0) / (x1 - x0)
    return points[-1][1]


def as_list(part):
    return part if isinstance(part, list) else [part]


def quality(part, name):
    kind, _, which = name.partition("_")
    if kind in ("gpu", "cpu"):
        return rules.tier(part, which) or 0
    if kind == "ram":
        return curve(rules.ram_gb(as_list(part)), [(0, 0), (16, 75), (32, 100)])
    return curve(sum(d["capacity"] for d in as_list(part)), [(0, 0), (500, 65), (1000, 85), (2000, 100)])


CATEGORY_OF = {"gpu": "GPU", "cpu": "CPU", "ram": "RAM", "storage": "Storage"}


def part_quality(part, category, use):
    """How much a part adds for this use, or 0 for parts that only need to fit."""
    return sum(w * quality(part, n) for n, w in WEIGHTS[use].items() if CATEGORY_OF[n.partition("_")[0]] == category)


def cost(build):
    return sum(p.get("price", 0) for part in build.values() if part for p in as_list(part) if p)


def rate(build, budget, use):
    """Sort key: first no broken rules, then within budget, then usefulness."""
    results = rules.check_build(build)
    fails = sum(r[0] == "fail" for r in results)
    price = cost(build)
    points = sum(part_quality(p, c, use) for c, p in build.items())
    points -= sum(PENALTY[r[0]] for r in results) + price * PRICE_PENALTY
    points -= sum(STOCK_PENALTY.get(p.get("stock"), 0) for part in build.values() if part for p in as_list(part))
    return -fails, -max(0, price - budget), points


def wrap(category, offer):
    return [offer] if category in ("RAM", "Storage") else offer


def candidates(category, fixed, offers, use):
    found = [wrap(category, o) for o in offers if o["category"] == category]
    if category == "GPU" and use in GPU_OPTIONAL:
        found.append(None)
    return [c for c in found if all(r[0] != "fail" for r in rules.check_build({**fixed, category: c}))]


def cheapest_price(fixed, offers, use):
    """Price of the cheapest complete PC, whatever the budget. None if the parts can never fit."""
    build = complete(fixed, offers, 0, use, ignore_budget=True)
    return cost(build) if build else None


def complete(fixed, offers, budget, use, ignore_budget=False):
    """Fill the empty places. Returns the best build found, or None if nothing fits the budget."""
    missing = [c for c in rules.CATEGORIES if c not in fixed]
    pools = {c: candidates(c, fixed, offers, use) for c in missing}
    if not all(pools.values()):
        return None
    if not missing:
        return fixed if ignore_budget or rate(fixed, budget, use)[:2] == (0, 0) else None
    best = None
    sockets = {fixed[c]["socket"] for c in ("CPU", "Motherboard") if c in fixed} or \
        {c["socket"] for c in pools.get("CPU", [])}
    for socket in sorted(sockets):
        ram_type = {"AM4": "DDR4", "AM5": "DDR5"}.get(socket)
        local = {}
        for c, pool in pools.items():
            if c in ("CPU", "Motherboard"):
                pool = [p for p in pool if p["socket"] == socket]
            if c == "RAM" and ram_type:
                pool = [p for p in pool if p[0]["ram_type"] == ram_type]
            local[c] = sorted(pool, key=lambda p: cost({c: p}))
        if not all(local.values()):
            continue
        build = {**fixed, **{c: pool[0] for c, pool in local.items()}}
        build = climb(build, local, budget, use)
        score = rate(build, budget, use)
        if score[0] == 0 and (ignore_budget or score[1] == 0) and (best is None or score > best[0]):
            best = score, build
    return best[1] if best else None


def climb(build, pools, budget, use):
    """Keep making the best single swap; when stuck, try swapping two parts at once."""
    score = rate(build, budget, use)
    while True:
        singles = [{**build, c: p} for c, pool in pools.items() for p in pool if p is not build[c]]
        rated = max(((rate(b, budget, use), i) for i, b in enumerate(singles)), default=None)
        if rated and rated[0] > score:
            score, build = rated[0], singles[rated[1]]
            continue
        better = None
        cats = list(pools)
        for i, a in enumerate(cats):
            for b in cats[i + 1:]:
                for pa in pools[a]:
                    for pb in pools[b]:
                        trial = {**build, a: pa, b: pb}
                        if cost(trial) > budget and score[1] == 0:
                            continue
                        r = rate(trial, budget, use)
                        if r > score and (better is None or r > better[0]):
                            better = r, trial
        if not better:
            return build
        score, build = better


def options(category, fixed, offers, budget, use):
    """Up to three choices for one part. Each can be completed into a PC within the budget."""
    found = []
    for part in candidates(category, fixed, offers, use):
        plan = complete({**fixed, category: part}, offers, budget, use)
        if plan:
            found.append({"part": part, "plan": plan, "rate": rate(plan, budget, use),
                          "price": cost({category: part}), "quality": part_quality(part, category, use)})
    if not found:
        return []
    found.sort(key=lambda o: o["rate"], reverse=True)
    picks = {"recommended": found[0]}
    rest = found[1:]
    if rest:
        cheapest = min(rest, key=lambda o: (o["price"], -o["rate"][2]))
        if cheapest["price"] < found[0]["price"]:
            picks["cheapest"] = cheapest
            rest.remove(cheapest)
    if rest:
        strongest = max(rest, key=lambda o: (o["quality"], o["rate"]))
        if strongest["quality"] > found[0]["quality"]:
            picks["strongest"] = strongest
            rest.remove(strongest)
    for name in ("alternative", "alternative2"):
        if len(picks) < 3 and rest:
            picks[name] = rest.pop(0)
    return [{**o, "label": label.rstrip("2")} for label, o in picks.items()]
