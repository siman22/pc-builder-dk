import pathlib
import re
import sys
import time
import unittest
import unittest.mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import ai
import builder
import explain
import guide
import loose
import rules
import texts
import upgrade

PARTS = rules.load_parts()
OFFERS = rules.load_offers(PARTS)


def offer(text):
    return next(o for o in OFFERS if text in o["name"])


class Rules(unittest.TestCase):
    def setUp(self):
        self.pc = rules.load_pc(PARTS)
        self.pc["known_good_cpu"] = self.pc["CPU"]["id"]
        self.pc["keeps_cooler"] = True

    def status(self, check, **changes):
        return check({**self.pc, **changes})[0]

    def test_current_pc_passes(self):
        self.assertEqual(rules.verdict(rules.check_build(self.pc)), "ok")

    def test_am5_cpu_fails_on_am4_board(self):
        self.assertEqual(self.status(rules.check_cpu, CPU=offer("7800X3D")), "fail")

    def test_new_am4_cpu_is_unknown_until_bios_checked(self):
        self.assertEqual(self.status(rules.check_cpu, CPU=offer("5800X3D")), "unknown")

    def test_ddr5_fails(self):
        ddr5 = next(p for p in PARTS.values() if p["category"] == "RAM" and p["ram_type"] == "DDR5")
        self.assertEqual(self.status(rules.check_ram, RAM=[ddr5]), "fail")

    def test_too_many_sticks_fails(self):
        self.assertEqual(self.status(rules.check_ram, RAM=self.pc["RAM"] * 3), "fail")

    def test_ram_height_under_cooler(self):
        for name, expected in [("FURY Beast Black DDR4-3600 CL18", "ok"), ("Ripjaws V", "warn"),
                               ("Trident Z RGB", "fail"), ("BOLT X", "unknown")]:
            self.assertEqual(self.status(rules.check_ram_height, RAM=[offer(name)]), expected, name)

    def test_third_m2_drive_fails(self):
        drives = self.pc["Storage"] + [offer("CS1030 1TB")]
        self.assertEqual(self.status(rules.check_storage, Storage=drives), "fail")

    def test_long_gpu_and_missing_size(self):
        self.assertEqual(self.status(rules.check_gpu_length, GPU={**self.pc["GPU"], "length": 401}), "fail")
        self.assertEqual(self.status(rules.check_gpu_length, GPU={**self.pc["GPU"], "length": None}), "unknown")

    def test_power(self):
        big = {**self.pc["GPU"], "tdp": 450, "power_connectors": {"pcie_8_pin": 3}}
        self.assertEqual(self.status(rules.check_wattage, GPU=big), "fail")
        self.assertEqual(self.status(rules.check_gpu_power, GPU=big), "fail")

    def test_zero_connectors_are_treated_as_unknown(self):
        psu = next(p for p in PARTS.values() if p["category"] == "PSU" and (p["wattage"] or 0) >= 450
                   and p["connectors"].get("pcie_6_plus_2_pin") is None)
        self.assertEqual(self.status(rules.check_gpu_power, PSU=psu), "unknown")


    def test_no_graphics_card_needs_built_in_graphics(self):
        self.assertEqual(self.status(rules.check_display, GPU=None), "fail")
        self.assertEqual(self.status(rules.check_display, GPU=None, CPU=offer("7600X")), "ok")

    def test_hot_cpu_needs_a_rated_cooler(self):
        self.assertEqual(self.status(rules.check_cooling, CPU=offer("9950X"), CPUCooler=offer("Pure Rock 3")), "unknown")
        self.assertEqual(self.status(rules.check_cooling, CPU=offer("9950X")), "ok")


class Builds(unittest.TestCase):
    def test_builds_fit_budget_and_rules(self):
        for use in builder.WEIGHTS:
            for budget in (9000, 14000, 25000):
                build = builder.complete({}, OFFERS, budget, use)
                self.assertIsNotNone(build, (use, budget))
                self.assertLessEqual(builder.cost(build), budget)
                self.assertEqual(set(build), set(rules.CATEGORIES))
                self.assertNotEqual(rules.verdict(rules.check_build(build)), "fail")

    def test_impossible_budget_gives_nothing_but_a_lowest_price(self):
        self.assertIsNone(builder.complete({}, OFFERS, 3000, "gaming"))
        self.assertGreater(builder.cheapest_price({}, OFFERS, "gaming"), 3000)

    def test_builds_around_an_owned_part(self):
        board = {**rules.load_pc(PARTS)["Motherboard"], "price": 0, "owned": True}
        build = builder.complete({"Motherboard": board}, OFFERS, 9000, "gaming")
        self.assertIs(build["Motherboard"], board)
        self.assertEqual(build["CPU"]["socket"], "AM4")

    def test_options_lead_to_a_finished_pc(self):
        fixed = {}
        for category in rules.CATEGORIES:
            found = builder.options(category, fixed, OFFERS, 12000, "gaming")
            self.assertTrue(1 <= len(found) <= 3)
            self.assertEqual(found[0]["label"], "recommended")
            fixed[category] = found[-1]["part"]
            for o in found:
                for lang in ("en", "da"):
                    results = rules.check_build({**fixed, category: o["part"]})
                    self.assertEqual(len(explain.bullets(category, o["part"], results, 100, lang)), 3)
        self.assertLessEqual(builder.cost(fixed), 12000)

    def test_guides_work_in_both_languages(self):
        for use in ("gaming", "coding"):
            build = builder.complete({}, OFFERS, 14000, use)
            results = rules.check_build(build)
            self.assertEqual(len(guide.build_guide(build, results, "en")), len(guide.build_guide(build, results, "da")))
        for up in upgrade.find_upgrades(rules.load_pc(PARTS), OFFERS, 9000)[:200]:
            self.assertEqual(len(guide.upgrade_guide(up, "en")), len(guide.upgrade_guide(up, "da")))


class Text(unittest.TestCase):
    def test_both_languages_use_the_same_values(self):
        for key, (en, da) in texts.T.items():
            self.assertEqual(set(re.findall(r"{(\w+)}", en)), set(re.findall(r"{(\w+)}", da)), key)

    def test_ai_text_with_invented_numbers_is_rejected(self):
        facts = "RTX 5070, 12 GB, 7990 kr."
        self.assertTrue(ai.grounded(["Has 12 GB", "Costs 7,990 kr."], facts))
        self.assertTrue(ai.grounded(["Har 12 GB", "Koster 7.990 kr."], facts))
        self.assertFalse(ai.grounded(["Has 12 GB", "Gives 144 fps"], facts))
        self.assertFalse(ai.grounded(["Only one"], facts))


def by_category(category):
    return [p for p in PARTS.values() if p["category"] == category]


def vague(category, text):
    name, group = next(iter(loose.find(category, text, by_category(category)).items()))
    return loose.merge(category, name, group)


class LooseNames(unittest.TestCase):
    def setUp(self):
        self.pc = rules.load_pc(PARTS)

    def result(self, key, **changes):
        return next(r for r in rules.check_build({**self.pc, **changes}) if r[1].startswith(key))

    def test_different_ways_to_write_the_same_part(self):
        for text in ("9060 xt 16gb", "RX 9060XT 16 GB", "rx9060xt 16g"):
            self.assertEqual(list(loose.find("GPU", text, by_category("GPU"))), ["Radeon RX 9060 XT 16 GB"], text)

    def test_unclear_text_gives_types_to_choose_from(self):
        self.assertEqual(len(loose.find("GPU", "9060 xt", by_category("GPU"))), 2)
        self.assertEqual(len(loose.find("RAM", "16gb ddr4 3600", by_category("RAM"))), 2)
        self.assertEqual(loose.find("GPU", "nonsense", by_category("GPU")), {})
        self.assertEqual(loose.find("GPU", "  ", by_category("GPU")), {})

    def test_cpu_versions_are_not_mixed(self):
        self.assertEqual(list(loose.find("CPU", "5700x", by_category("CPU"))), ["AMD Ryzen 7 5700X"])

    def test_status_depends_on_how_many_versions_fit(self):
        gpu = vague("GPU", "9060 xt 16gb")
        low, high = loose.size_range("GPU", gpu)
        for limit, status in ((high, "ok"), (high - 1, "unknown"), (low, "unknown"), (low - 1, "fail")):
            case = {**self.pc["PCCase"], "max_video_card_length": limit}
            self.assertEqual(self.result("gpu_length", GPU=gpu, PCCase=case)[0], status, limit)

    def test_uncertain_results_say_so(self):
        case = {**self.pc["PCCase"], "max_video_card_length": 250}
        result = self.result("gpu_length", GPU=vague("GPU", "9060 xt 16gb"), PCCase=case)
        self.assertIn("Depends on your exact model", texts.message(result, "en"))
        self.assertIn("Afhænger af din præcise model", texts.message(result, "da"))

    def test_every_type_of_part_can_be_vague(self):
        loose_pc = {c: vague(c, q) for c, q in (("CPU", "5700x"), ("Motherboard", "b450"), ("GPU", "9060 xt 16gb"),
                                              ("PSU", "650w"), ("CPUCooler", "a620"), ("PCCase", "phanteks"))}
        loose_pc["RAM"] = [{**vague("RAM", "2x8 ddr4 3600"), "owned": True}]
        loose_pc["Storage"] = [{**vague("Storage", "250gb nvme"), "owned": True, "holds_windows": True}]
        self.assertNotIn("fail", {r[0] for r in rules.check_build(loose_pc)})
        for up in upgrade.find_upgrades(loose_pc, OFFERS, 3000):
            doubts = {r[1] for r in up["results"] if r[0] == "unknown"}
            self.assertFalse(doubts & {"cooler_height_fail", "board_size_fail"})  # already running together
            self.assertEqual("ram_slots_fail" in doubts, up["how"]["RAM"] == "add")  # some B450 boards have 2 slots

    def test_build_around_a_vague_card(self):
        gpu = {**vague("GPU", "9060 xt 16gb"), "price": 0, "owned": True}
        build = builder.complete({"GPU": gpu}, OFFERS, 9000, "gaming")
        self.assertLessEqual(builder.cost(build), 9000)


class FakeGemini(unittest.TestCase):
    """The AI path with a stand-in for Gemini: no key and no network."""

    def reply(self, answer):
        for name, value in (("api_key", lambda: "test"), ("ask", lambda prompt, system: answer)):
            patcher = unittest.mock.patch.object(ai, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        ai._explain.clear()

    def test_good_answers_are_used_and_bad_ones_dropped(self):
        self.reply({"0": ["Has 16 GB", "Costs more"], "1": ["Gives 200 fps", "a"], "9": ["x", "y"]})
        found = ai.explain({"0": ["Card A", "16 GB"], "1": ["Card B", "8 GB"]}, "gaming", "en")
        self.assertEqual(list(found), ["0"])

    def test_no_answer_falls_back(self):
        self.reply(None)
        self.assertEqual(ai.explain({"0": ["Card A"]}, "gaming", "en"), {})
        self.assertIsNone(ai.understand("a gaming pc"))

    def test_request_reading_ignores_invalid_values(self):
        self.reply({"use": "mining", "budget": 9000})
        self.assertEqual(ai.understand("text"), {"budget": 9000})
        self.reply({"use": "gaming", "budget": -5})
        self.assertEqual(ai.understand("text"), {"use": "gaming"})


class Upgrades(unittest.TestCase):
    def test_all_suggestions_are_affordable_and_not_failing(self):
        pc = rules.load_pc(PARTS)
        for budget in (500, 1500, 3000):
            for up in upgrade.find_upgrades(pc, OFFERS, budget):
                self.assertLessEqual(sum(p["price"] for p in up["buy"]), budget)
                self.assertNotEqual(rules.verdict(up["results"]), "fail")

    def test_replacing_the_windows_drive_is_flagged(self):
        for up in upgrade.find_upgrades(rules.load_pc(PARTS), OFFERS, 3000):
            flagged = any(key == "windows_drive" for _, key, _ in up["results"])
            self.assertEqual(flagged, up["how"]["Storage"] == "replace")

    def test_nothing_affordable_gives_no_suggestions(self):
        self.assertEqual(upgrade.find_upgrades(rules.load_pc(PARTS), OFFERS, 500), [])

    def test_the_recommendation_adds_ram_and_storage(self):
        best = upgrade.find_upgrades(rules.load_pc(PARTS), OFFERS, 3000)[0]
        self.assertEqual({p["category"] for p in best["buy"]}, {"RAM", "Storage"})


class AiLimits(unittest.TestCase):
    def test_numbers_written_as_words_are_refused(self):
        self.assertTrue(ai.grounded(["Holds 1000 GB.", "Costs more."], "1000 GB"))
        self.assertFalse(ai.grounded(["Holds one thousand gigabytes.", "Costs more."], "1000 GB"))
        self.assertFalse(ai.grounded(["Fem hundrede gigabyte.", "Dyrere."], "500 GB"))

    def test_ai_may_not_say_that_something_fits(self):
        for claim in ("At 154 mm it fits in your build.", "It works for your setup.", "Den passer til dit kabinet."):
            self.assertFalse(ai.grounded([claim, "Costs more."], "154 mm"))
        self.assertTrue(ai.grounded(["8 GB limits which AI models fit.", "Costs more."], "8 GB"))

    def test_a_hanging_call_is_given_up(self):
        started = time.time()
        with self.assertRaises(TimeoutError):
            ai.within(0.1, lambda: time.sleep(2))
        self.assertLess(time.time() - started, 1)

    def test_a_warning_is_only_shown_on_the_part_that_causes_it(self):
        old, new = ("unknown", "a", {}), ("warn", "b", {})
        self.assertEqual(explain.added([old, new], [old]), [new])


if __name__ == "__main__":
    unittest.main()
