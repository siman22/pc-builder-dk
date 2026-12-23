"""Three short points about each option, written by code from the part data."""
import rules
from texts import message, t


def specs(category, part, lang):
    """The facts about a part, most important first."""
    if part is None:
        return [t("b_nogpu", lang)]
    p = part[0] if isinstance(part, list) else part
    if category == "CPU":
        lines = [t("b_CPU", lang, cores=p["cores"]["total"], l3=p["cache"]["l3"])]
        if "X3D" in p["name"]:
            lines.append(t("b_x3d", lang))
        if p["socket"] in ("AM4", "AM5"):
            lines.append(t("b_" + p["socket"].lower(), lang))
        return lines
    if category == "Motherboard":
        return [t("b_board", lang, chipset=p["chipset"], size=p["form_factor"], slots=p["memory"]["slots"],
                  m2=len(p["m2_slots"]) if p["m2_slots"] else "?")]
    if category == "RAM":
        gb = rules.ram_gb([p])
        return [t("b_ram", lang, gb=gb, type=p["ram_type"], speed=p["speed"], cl=p["cas_latency"]),
                t("b_ram32" if gb >= 32 else "b_ram16", lang)]
    if category == "GPU":
        lines = [t("b_gpu", lang, memory=p["memory"])]
        if p["memory"] <= 8 or p["memory"] >= 16:
            lines.append(t("b_gpu8" if p["memory"] <= 8 else "b_gpu16", lang))
        return lines + [t("b_size", lang, length=p["length"], tdp=p["tdp"])]
    if category == "CPUCooler":
        return [t("b_cooler", lang, height=p["height"])]
    if category == "Storage":
        lines = [t("b_storage", lang, capacity=p["capacity"], interface=p["interface"].replace("M.2 ", ""))]
        return lines + ([t("b_storage_small", lang)] if p["capacity"] <= 500 else [])
    if category == "PSU":
        return [t("b_psu", lang, watt=p["wattage"], rating=p["efficiency_rating"], modular=p["modular"])]
    return [t("b_case", lang, gpu=p["max_video_card_length"], cooler=p["max_cpu_cooler_height"] or "?")]


def concerns(results, lang):
    """Rule results the user should act on."""
    return [t(r[0], lang) + ": " + message(r, lang) for r in results if r[0] in ("warn", "unknown")]


def added(results, before):
    """Results this part brings, so a warning about the cooler is not repeated on the SSD."""
    return [r for r in results if r not in before]


def last_point(results, left, lang):
    """The point AI may not write: the most important concern, or else the money left."""
    worries = concerns(results, lang)
    return worries[0] if worries else money_left(left, lang)


def amount(kr, lang):
    return f"{kr:,}".replace(",", "." if lang == "da" else ",")


def money_left(left, lang):
    return t("b_left", lang, left=amount(left, lang))


def price_gap(price, prices, lang):
    """How the price compares with the other options, worked out here so AI does no arithmetic."""
    if len(prices) < 2:
        return []
    return [t("b_dearer", lang, diff=amount(price - min(prices), lang)) if price > min(prices) else t("cheapest", lang)]


def bullets(category, part, results, left, lang):
    """Exactly three points: facts first, then the most important concern, then the money."""
    facts, worries = specs(category, part, lang), concerns(results, lang)
    points = facts[:2 if worries else 3] + worries[:1]
    for extra in (money_left(left, lang), t("b_fits", lang)):
        if len(points) < 3 and not (worries and extra == t("b_fits", lang)):
            points.append(extra)
    for more in facts[2:] + worries[1:]:
        if len(points) < 3:
            points.append(more)
    return points[:3]
