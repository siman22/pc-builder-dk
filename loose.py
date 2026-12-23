"""Parts the user only knows roughly, such as "9060 xt 16gb".

find() turns the text into groups of possible products. merge() turns a group into one part
that holds the most demanding values, plus an "easy" twin with the least demanding ones.
rules.check_build() compares the two, so a result can say that it depends on the exact model.
"""
import re

IGNORE = {"amd", "nvidia", "ram", "ssd", "psu", "gpu", "cpu", "case", "cooler", "motherboard", "kit", "the", "with", "and"}
BOARD_SIZES = ["Mini-ITX", "Micro ATX", "ATX", "E-ATX"]  # smallest first


def words(text):
    text = re.sub(r"(\d{3,4})(ti|xtx|xt|super|gre)\b", r"\1 \2", text.lower())  # 5060ti -> 5060 ti
    text = re.sub(r"\b(rtx|gtx|rx)(\d)", r"\1 \2", text)
    text = re.sub(r"\br([3579])\b", r"ryzen \1", text)
    return re.findall(r"[a-z0-9]+", text)


def read_query(category, text):
    """Split the text into measures (size, speed, watts, sticks) and other words."""
    text, wanted = text.lower(), {}

    def take(pattern, name, convert):
        nonlocal text
        found = re.search(pattern, text)
        if found:
            wanted[name] = convert(found)
            text = text[:found.start()] + " " + text[found.end():]

    if category == "RAM":
        take(r"\b(\d)\s*x\s*(\d+)\s*(?:gb?)?\b", "sticks", lambda m: (int(m[1]), int(m[2])))
        take(r"\b(\d{4})\s*(?:mhz|mt/?s)?\b", "speed", lambda m: int(m[1]))
    if category in ("RAM", "GPU", "Storage"):
        take(r"\b(\d+(?:[.,]\d+)?)\s*(tb|gb?)\b", "gb",
             lambda m: float(m[1].replace(",", ".")) * (1000 if m[2] == "tb" else 1))
    if category == "PSU":
        take(r"\b(\d{3,4})\s*w(?:att)?\b", "watts", lambda m: int(m[1]))
    return wanted, [w for w in words(text) if w not in IGNORE]


def measures_match(category, p, wanted):
    if category == "RAM":
        sticks, each = p["modules"]["quantity"], p["modules"]["capacity_gb"]
        return wanted.get("sticks", (sticks, each)) == (sticks, each) and wanted.get("speed", p["speed"]) == p["speed"] \
            and wanted.get("gb", sticks * each) == sticks * each
    if category == "GPU":
        return wanted.get("gb", p["memory"]) == p["memory"]
    if category == "Storage" and "gb" in wanted:  # people say 256 or 1000 GB for 250 or 1024 GB
        return abs((p["capacity"] or 0) - wanted["gb"]) <= .05 * wanted["gb"]
    return wanted.get("watts", p.get("wattage")) == p.get("wattage")


def kind(category, p):
    """What the user must know about a part. Products that differ here are never mixed."""
    if category == "GPU":
        chip = re.sub(r"\s*\b\d+\s*GB?\b", "", p["chipset"] or "?", flags=re.I)
        return f"{chip} {p['memory']} GB"
    if category == "Motherboard":
        return f"{p['chipset']} ({p['socket']}, {p['memory']['ram_type']})"
    if category == "RAM":
        m = p["modules"]
        return f"{p['ram_type']}-{p['speed']} {m['quantity'] * m['capacity_gb']} GB ({m['quantity']} x {m['capacity_gb']} GB)"
    if category == "Storage":
        slot = "M.2" if (p["form_factor"] or "").startswith("M.2") else p["form_factor"] or "?"
        return f"{slot} {'NVMe' if p['nvme'] else 'SATA'}"
    if category == "PSU":
        return f"{p['wattage']} W"
    if category == "CPUCooler":
        return "Liquid" if p["water_cooled"] else "Air"
    return p["name"] if category == "CPU" else "Case"


def find(category, text, parts):
    """{kind: [matching products]}, most common kind first."""
    wanted, asked = read_query(category, text)
    if not wanted and not asked:
        return {}
    pool = [(p, words(f"{p['name']} {p.get('chipset') or ''}")) for p in parts if measures_match(category, p, wanted)]
    hits = [p for p, have in pool if all(w in have for w in asked)]
    if not hits:  # allow the start of a word: "b450" also finds B450M
        hits = [p for p, have in pool if all(any(h.startswith(w) for h in have) for w in asked)]
    elif category == "Motherboard":
        hits = [p for p, have in pool if all(any(h == w or h == w + "m" for h in have) for w in asked)]
    groups = {}
    for p in hits:
        groups.setdefault(kind(category, p), []).append(p)
    return dict(sorted(groups.items(), key=lambda g: -len(g[1])))


def known(values):
    return [v for v in values if v is not None]


def merge(category, name, group):
    """One stand-in part for a group of products."""
    hard = {**group[0], "id": "loose-" + name, "name": name, "loose": len(group)}
    easy = dict(hard)

    def spread(field, worst):
        values = known([p.get(field) for p in group])
        hard[field] = worst(values) if values else None
        easy[field] = (min if worst is max else max)(values) if values else None

    if category == "GPU":
        spread("length", max)
        spread("tdp", max)
        # No plugs at all on a card above 75 W means the data is missing.
        plugs = [c for p in group if (c := p.get("power_connectors")) and (any(c.values()) or (p["tdp"] or 999) <= 75)]
        weight = lambda c: (bool(c.get("pcie_12VHPWR") or c.get("pcie_12V_2x6")),
                            (c.get("pcie_8_pin") or 0) + (c.get("pcie_6_pin") or 0))
        hard["power_connectors"] = max(plugs, key=weight) if plugs else None
        easy["power_connectors"] = min(plugs, key=weight) if plugs else None
    elif category == "PCCase":
        spread("max_video_card_length", min)
        spread("max_cpu_cooler_height", min)
        sizes = [set(p["supported_motherboard_form_factors"] or []) for p in group]
        hard["supported_motherboard_form_factors"] = sorted(set.intersection(*sizes))
        easy["supported_motherboard_form_factors"] = sorted(set.union(*sizes))
    elif category == "Motherboard":
        sizes = sorted(known([p["form_factor"] for p in group]),
                       key=lambda s: BOARD_SIZES.index(s) if s in BOARD_SIZES else len(BOARD_SIZES))
        easy["form_factor"], hard["form_factor"] = sizes[0], sizes[-1]
        for part, pick in ((hard, min), (easy, max)):
            part["memory"] = {**group[0]["memory"], **{
                f: pick(known([p["memory"][f] for p in group]), default=0) for f in ("slots", "max")}}
            part["m2_slots"] = pick([p["m2_slots"] for p in group if p.get("m2_slots")], key=len, default=None)
    elif category == "PSU":
        # A strong power supply without any graphics plugs means the data is missing.
        plugs = [{**(p["connectors"] or {}), "pcie_6_plus_2_pin": (p["connectors"] or {}).get("pcie_6_plus_2_pin") or None}
                 for p in group]
        for part, pick in ((hard, min), (easy, max)):
            part["connectors"] = {f: pick(values) if (values := known([c.get(f) for c in plugs])) else None
                                  for f in ("pcie_6_plus_2_pin", "pcie_12vhpwr", "eps_8_pin")}
    elif category == "CPUCooler":
        spread("height", max)
        sockets = [set(p["cpu_sockets"] or []) for p in group]
        hard["cpu_sockets"], easy["cpu_sockets"] = sorted(set.intersection(*sockets)), sorted(set.union(*sockets))
        for part in (hard, easy):  # too rarely known to assume it for the whole group
            part["ram_clearance"] = part["watts"] = None
    elif category == "RAM":
        spread("height", max)
        spread("cas_latency", max)
    elif category == "Storage":
        spread("capacity", min)
    hard["easy"] = easy
    return hard


# The measurement that differs most between versions, shown to the user.
RANGE = {"GPU": "length", "PCCase": "max_video_card_length", "CPUCooler": "height"}


def size_range(category, part):
    """(smallest, largest) in mm, or None when it is unknown or the same for all."""
    field = RANGE.get(category)
    if not field or part[field] is None or part[field] == part["easy"][field]:
        return None
    return tuple(sorted((part[field], part["easy"][field])))
