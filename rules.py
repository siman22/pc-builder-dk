"""Compatibility rules. No AI here: every verdict comes from data in data/.

Each check returns (status, message key, values). texts.py turns that into English or Danish.
  ok       the data says it fits
  warn     it works, with a condition the user should know about
  unknown  a measurement is missing, so the user must check it
  fail     the data says it does not fit
"""
import csv
import gzip
import json
import pathlib
import re

DATA = pathlib.Path(__file__).resolve().parent / "data"
CATEGORIES = ["CPU", "Motherboard", "RAM", "GPU", "CPUCooler", "Storage", "PSU", "PCCase"]


def read_json(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def load_parts():
    with gzip.open(DATA / "specs.json.gz", "rt", encoding="utf-8") as fh:
        parts = {p["id"]: p for p in json.load(fh)["parts"]}
    parts.update({p["id"]: p for p in read_json("extra_parts.json")})
    corrections = read_json("corrections.json")
    for part_id in corrections["remove"]:
        parts.pop(part_id, None)
    for fix in corrections["fix"]:
        for part in parts.values():
            if part["category"] == fix["category"] \
                    and fix["name_contains"].lower() in part["name"].lower() \
                    and part.get("ram_type") == fix.get("ram_type", part.get("ram_type")):
                part.update(fix["set"])
    return parts


def load_offers(parts):
    """Priced parts: the spec record plus price, shop, stock, link and date checked."""
    offers = []
    with open(DATA / "prices.csv", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row["part_id"] not in parts:
                raise ValueError(f"Unknown part in prices.csv: {row['part_id']} {row['name']}")
            offers.append({**parts[row["part_id"]], "price": int(row["price_dkk"]),
                           "shop": row["shop"], "stock": row["stock"], "url": row["url"],
                           "checked": row["checked"]})
    return offers


def load_pc(parts, filename="my_pc.json"):
    saved = read_json(filename)
    pc = {k: parts[saved[k]] for k in ("CPU", "Motherboard", "GPU", "PSU", "CPUCooler", "PCCase")}
    return {**pc, "RAM": saved["RAM"], "Storage": saved["Storage"]}


def fits(size, limit, what):
    if size is None:
        return "unknown", f"{what}_no_size", {}
    if limit is None:
        return "unknown", f"{what}_no_limit", {"size": size}
    return ("ok" if size <= limit else "fail"), f"{what}_{'ok' if size <= limit else 'fail'}", \
        {"size": size, "limit": limit}


def check_cpu(b):
    cpu, board = b["CPU"], b["Motherboard"]
    if cpu["socket"] != board["socket"]:
        return "fail", "cpu_socket_fail", {"cpu": cpu["socket"], "board": board["socket"]}
    if cpu["id"] == b.get("known_good_cpu"):
        return "ok", "cpu_known_good", {}
    chipset = (board.get("chipset") or "").upper()
    generation = re.search(r"Ryzen \d (\d)\d{3}", cpu["name"])
    generation = generation.group(1) if generation else None
    x3d = "X3D" in cpu["name"]
    values = {"socket": cpu["socket"]}
    if re.search(r"B850|B840|X870", chipset) and generation in ("7", "8", "9"):
        return "ok", "cpu_ok", values
    if re.search(r"A620|B650|X670", chipset) and generation == "7":
        return "ok", "cpu_ok", values
    if re.search(r"B550|A520", chipset) and generation == "5" and not x3d:
        return "ok", "cpu_ok", values
    if re.search(r"A620|B650|X670", chipset) and generation in ("8", "9") \
            or re.search(r"B550|A520", chipset) and generation == "5":
        return "warn", "cpu_bios", values
    return "unknown", "cpu_unknown", values


def check_ram(b):
    memory, kits = b["Motherboard"]["memory"], b["RAM"]
    if any(k["ram_type"] != memory["ram_type"] for k in kits):
        return "fail", "ram_type_fail", {"board": memory["ram_type"]}
    sticks = sum(k["modules"]["quantity"] for k in kits)
    values = {"sticks": sticks, "slots": memory["slots"], "gb": ram_gb(kits),
              "max": memory["max"], "type": memory["ram_type"]}
    if sticks > memory["slots"]:
        return "fail", "ram_slots_fail", values
    if values["gb"] > memory["max"]:
        return "fail", "ram_max_fail", values
    if len(kits) > 1:
        return "warn", "ram_mixed", values
    return "ok", "ram_ok", values


def check_cooler_socket(b):
    ok = b["CPU"]["socket"] in b["CPUCooler"]["cpu_sockets"]
    return ("ok" if ok else "fail"), f"cooler_socket_{'ok' if ok else 'fail'}", {"socket": b["CPU"]["socket"]}


def check_cooler_height(b):
    if b["CPUCooler"].get("water_cooled"):
        return "unknown", "radiator", {}
    return fits(b["CPUCooler"]["height"], b["PCCase"]["max_cpu_cooler_height"], "cooler_height")


def check_ram_height(b):
    """Tall RAM can push the front fan up, which makes the cooler taller."""
    cooler = b["CPUCooler"]
    new = [k for k in b["RAM"] if not k.get("owned")] if b.get("keeps_cooler") else b["RAM"]
    if cooler.get("water_cooled") or not new:
        return "ok", "ram_height_unchanged", {}
    clearance, heights = cooler.get("ram_clearance"), [k.get("height") for k in new]
    if clearance is None or None in heights:
        return "unknown", "ram_height_unknown", {}
    tallest = max(heights)
    values = {"height": tallest, "clearance": clearance}
    if tallest <= clearance:
        return "ok", "ram_height_ok", values
    limit = b["PCCase"]["max_cpu_cooler_height"]
    if limit is None:
        return "unknown", "ram_height_no_limit", values
    values |= {"raise": tallest - clearance, "total": cooler["height"] + tallest - clearance, "limit": limit}
    return ("fail", "ram_height_fail", values) if values["total"] > limit else ("warn", "ram_height_raise", values)


def check_gpu_length(b):
    if b["GPU"] is None:
        return "ok", "gpu_none", {}
    return fits(b["GPU"]["length"], b["PCCase"]["max_video_card_length"], "gpu_length")


def check_board_size(b):
    size, allowed = b["Motherboard"]["form_factor"], b["PCCase"]["supported_motherboard_form_factors"]
    ok = size in allowed
    return ("ok" if ok else "fail"), f"board_size_{'ok' if ok else 'fail'}", \
        {"size": size, "allowed": ", ".join(allowed)}


def check_display(b):
    if b["GPU"] is not None:
        return "ok", "display_gpu", {}
    ok = (b["CPU"]["specifications"]["integratedGraphics"] or {}).get("model") not in (None, "", "None")
    return ("ok" if ok else "fail"), f"display_{'igpu' if ok else 'fail'}", {}


def check_gpu_power(b):
    if b["GPU"] is None:
        return "ok", "gpu_none", {}
    need, have = b["GPU"].get("power_connectors") or {}, b["PSU"]["connectors"]
    if need.get("pcie_12VHPWR") or need.get("pcie_12V_2x6"):
        ok = bool(have.get("pcie_12vhpwr"))
        return ("ok" if ok else "unknown"), f"gpu_12v_{'ok' if ok else 'unknown'}", {}
    plugs = (need.get("pcie_8_pin") or 0) + (need.get("pcie_6_pin") or 0)
    supply = have.get("pcie_6_plus_2_pin")
    if not need or plugs and supply is None:
        return "unknown", "gpu_power_unknown", {}
    ok = plugs <= (supply or 0)
    return ("ok" if ok else "fail"), f"gpu_power_{'ok' if ok else 'fail'}", {"need": plugs, "have": supply or 0}


def cpu_peak(cpu):
    spec = cpu["specifications"]
    return spec.get("ppt") or (round(spec["tdp"] * 1.35) if spec.get("tdp") else None)


def check_cooling(b):
    """Ordinary tower coolers manage about 165 W. Above that, the cooler needs a known rating."""
    peak, rating = cpu_peak(b["CPU"]), b["CPUCooler"].get("watts")
    if peak is None or peak > 165 and rating is None:
        return "unknown", "cooling_unknown", {"peak": peak or "?"}
    if rating is not None and peak > rating:
        return "fail", "cooling_fail", {"peak": peak, "rating": rating}
    return "ok", "cooling_ok", {"peak": peak}


def watts_needed(b):
    """Estimate: CPU peak + GPU + 75 W for the rest, with 30% headroom."""
    cpu = cpu_peak(b["CPU"])
    gpu = b["GPU"]["tdp"] if b["GPU"] else 0
    return None if cpu is None or gpu is None else round((cpu + gpu + 75) * 1.3)


def check_wattage(b):
    need, have = watts_needed(b), b["PSU"]["wattage"]
    if need is None:
        return "unknown", "watt_unknown", {}
    return ("ok" if need <= have else "fail"), f"watt_{'ok' if need <= have else 'fail'}", {"need": need, "have": have}


def m2_drives(drives):
    return [d for d in drives if (d.get("form_factor") or "").startswith("M.2")]


def check_storage(b):
    slots = b["Motherboard"].get("m2_slots")
    drives = m2_drives(b["Storage"])
    if not slots:
        return "unknown", "m2_unknown", {}
    ok = len(drives) <= len(slots)
    return ("ok" if ok else "fail"), f"m2_{'ok' if ok else 'fail'}", {"drives": len(drives), "slots": len(slots)}


# Each check with the part types it needs, so it can also run on a half-finished build.
CHECKS = {
    check_cpu: {"CPU", "Motherboard"}, check_ram: {"RAM", "Motherboard"},
    check_cooler_socket: {"CPU", "CPUCooler"}, check_cooling: {"CPU", "CPUCooler"},
    check_cooler_height: {"CPUCooler", "PCCase"},
    check_ram_height: {"RAM", "CPUCooler", "PCCase"}, check_gpu_length: {"GPU", "PCCase"},
    check_board_size: {"Motherboard", "PCCase"}, check_display: {"CPU", "GPU"},
    check_gpu_power: {"GPU", "PSU"}, check_wattage: {"CPU", "GPU", "PSU"},
    check_storage: {"Storage", "Motherboard"},
}


def easiest(build):
    """The same build with the least demanding version of every loosely named part, or None if there are none."""
    changed = False

    def swap(part):
        nonlocal changed
        if isinstance(part, dict) and "easy" in part:
            changed = True
            return part["easy"]
        return part

    twin = {k: [swap(p) for p in v] if isinstance(v, list) else swap(v) for k, v in build.items()}
    return twin if changed else None


def combine(easy, hard):
    """One result for a part whose exact model is unknown. "worst" marks numbers for the most demanding version."""
    if easy == hard or easy[0] == "fail":
        return easy
    status = "unknown" if hard[0] == "fail" else hard[0]
    return status, hard[1], {**hard[2], "worst": "ok" if status == "ok" else "depends"}


def check_build(build):
    twin = easiest(build)
    unchanged = build.get("unchanged", set())  # parts that already run together in the user's PC
    results = []
    for check, needs in CHECKS.items():
        if needs <= build.keys():
            result = combine(check(twin), check(build)) if twin else check(build)
            if result[0] == "unknown" and needs <= unchanged:
                result = "ok", "already_works", {"parts": sorted(needs, key=CATEGORIES.index)}
            results.append(result)
    return results


def verdict(results):
    statuses = {r[0] for r in results}
    return next((s for s in ("fail", "unknown", "warn") if s in statuses), "ok")


def ram_gb(kits):
    return sum(k["modules"]["quantity"] * k["modules"]["capacity_gb"] for k in kits)


TIERS = read_json("tiers.json")


def tier(part, kind):
    """Judgement score for a CPU or GPU, or None if it is not in tiers.json."""
    if part is None:
        return 0
    if part["category"] == "CPU":
        model = re.search(r"\b(\d{4}(?:X3D|XT|X|GT|G|F)?)\b", part["name"])
        found = TIERS["CPU"].get(model.group(1)) if model else None
    else:
        chip = (part.get("chipset") or "") + " "
        text = f"{chip} {part.get('memory')} "
        names = sorted(TIERS["GPU"], key=len, reverse=True)
        found = None
        for name in names:
            base = re.sub(r" (8|16)$", "", name)
            size = re.search(r" (8|16)$", name)
            if re.search(re.escape(base) + r"(?! ?(Ti|SUPER|XT|GRE))\b", text) \
                    and (not size or part.get("memory") == int(size.group(1))):
                found = TIERS["GPU"][name]
                break
    return found[kind] if found else None
