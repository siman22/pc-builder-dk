"""Find upgrades for a PC the user already owns, within a budget.

Run: python upgrade.py [budget in DKK]
"""
import itertools
import sys

import rules
import texts

# Judgement calls, kept in one place so they are easy to discuss and change.
# ram: reaching 32 GB. x3d: getting a CPU with 3D V-Cache. tb: per extra TB of storage.
# gpu and cores: per 10 points gained in data/tiers.json.
POINTS = {
    "gaming": {"ram": 3.0, "x3d": 2.0, "tb": 2.0, "gpu": 2.0, "cores": 0},
    "video": {"ram": 3.0, "x3d": 0, "tb": 2.0, "gpu": 1.0, "cores": 1.5},
    "coding": {"ram": 3.0, "x3d": 0, "tb": 1.5, "gpu": 0, "cores": 1.5},
    "ai": {"ram": 2.5, "x3d": 0, "tb": 1.5, "gpu": 2.0, "cores": 0.5},
    "everyday": {"ram": 2.5, "x3d": 0, "tb": 2.5, "gpu": 0, "cores": 0.5},
}
MAX_STORAGE_POINTS = 2.5
PENALTY = {"ok": 0, "warn": 0.25, "unknown": 0.5}


def ram_changes(pc, offers):
    yield None, pc["RAM"], []
    for kit in (o for o in offers if o["category"] == "RAM"):
        yield "add", pc["RAM"] + [kit], [kit]
        if rules.ram_gb([kit]) > rules.ram_gb(pc["RAM"]):
            yield "replace", [kit], [kit]


def storage_changes(pc, offers):
    yield None, pc["Storage"], []
    smallest = min(pc["Storage"], key=lambda d: d["capacity"])
    for drive in (o for o in offers if o["category"] == "Storage"):
        yield "add", pc["Storage"] + [drive], [drive]
        if drive["capacity"] > smallest["capacity"]:
            yield "replace", [d for d in pc["Storage"] if d is not smallest] + [drive], [drive]


def chip_changes(pc, offers, category, kinds):
    """CPUs or GPUs that score higher than the current one. Skipped if the current one has no score."""
    yield None, pc[category], []
    now = [rules.tier(pc[category], k) for k in kinds]
    if None in now:
        return
    for part in (o for o in offers if o["category"] == category):
        new = [rules.tier(part, k) for k in kinds]
        if None not in new and any(n > o + 4 for n, o in zip(new, now)):
            yield "replace", part, [part]


def score(pc, build, results, use):
    p, points = POINTS[use], 0.0
    if rules.ram_gb(build["RAM"]) >= 32 > rules.ram_gb(pc["RAM"]):
        points += p["ram"]
    if "X3D" in build["CPU"]["name"] and "X3D" not in pc["CPU"]["name"]:
        points += p["x3d"]
    if build["CPU"] is not pc["CPU"]:
        points += p["cores"] * (rules.tier(build["CPU"], "work") - rules.tier(pc["CPU"], "work")) / 10
    if build["GPU"] is not pc["GPU"]:
        kind = "ai" if use == "ai" else "gaming"
        points += p["gpu"] * (rules.tier(build["GPU"], kind) - rules.tier(pc["GPU"], kind)) / 10
    extra_tb = (sum(d["capacity"] for d in build["Storage"]) - sum(d["capacity"] for d in pc["Storage"])) / 1000
    points += min(MAX_STORAGE_POINTS, extra_tb * p["tb"])
    return points - sum(PENALTY[r[0]] for r in results)


def unchanged(pc, combo):
    """Part types that already run together. Swapping a drive without using more M.2 slots counts as unchanged."""
    (ram_how, _, _), (_, ssd, _), (cpu_how, _, _), (gpu_how, _, _) = combo
    changed = {c for c, how in (("RAM", ram_how), ("CPU", cpu_how), ("GPU", gpu_how)) if how}
    if len(rules.m2_drives(ssd)) > len(rules.m2_drives(pc["Storage"])):
        changed.add("Storage")
    return set(rules.CATEGORIES) - changed


def find_upgrades(pc, offers, budget, use="gaming"):
    """Every affordable upgrade that breaks no rule, best first, then cheapest."""
    found = []
    changes = itertools.product(
        ram_changes(pc, offers), storage_changes(pc, offers),
        chip_changes(pc, offers, "CPU", ("gaming", "work")), chip_changes(pc, offers, "GPU", ("gaming", "ai")))
    for combo in changes:
        buy = [part for _, _, new in combo for part in new]
        cost = sum(p["price"] for p in buy)
        if not buy or cost > budget:
            continue
        (ram_how, ram, _), (ssd_how, ssd, _), (cpu_how, cpu, _), (gpu_how, gpu, _) = combo
        build = {**pc, "RAM": ram, "Storage": ssd, "CPU": cpu, "GPU": gpu,
                 "known_good_cpu": pc["CPU"]["id"], "keeps_cooler": True, "unchanged": unchanged(pc, combo)}
        results = rules.check_build(build)
        if rules.verdict(results) == "fail":
            continue
        if any(d.get("holds_windows") for d in pc["Storage"] if d not in ssd):
            results.append(("warn", "windows_drive", {}))
        points = score(pc, build, results, use)
        if points > 0:
            found.append({"buy": buy, "cost": cost, "build": build, "results": results, "score": points,
                          "how": {"RAM": ram_how, "Storage": ssd_how, "CPU": cpu_how, "GPU": gpu_how}})
    return sorted(found, key=lambda u: (-u["score"], u["cost"]))


def best_of_each_kind(found, limit=3):
    """The best upgrade for each different combination of changes."""
    kinds = {}
    for up in found:
        kinds.setdefault(tuple(up["how"].values()), up)
    return list(kinds.values())[:limit]


def main(budget):
    parts = rules.load_parts()
    offers, pc = rules.load_offers(parts), rules.load_pc(parts)
    print("CURRENT PC")
    for result in rules.check_build({**pc, "known_good_cpu": pc["CPU"]["id"], "keeps_cooler": True}):
        print(f"  {result[0]:8}{texts.message(result, 'en')}")
    found = find_upgrades(pc, offers, budget)
    print(f"\n{len(found)} valid upgrades within {budget} kr. Best of each kind:")
    for up in best_of_each_kind(found, 6):
        print(f"\n{up['cost']} kr. (score {up['score']:.2f})")
        for p in up["buy"]:
            print(f"  {up['how'][p['category']]:8}{p['price']:>5} kr. {p['name']} [{p['shop']}, {p['stock']}]")
        for result in up["results"]:
            if result[0] != "ok":
                print(f"    {result[0]}: {texts.message(result, 'en')}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3000)
