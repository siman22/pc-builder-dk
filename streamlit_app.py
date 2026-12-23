"""PC builder for Danish buyers. Run: streamlit run streamlit_app.py"""
import datetime as dt
import functools

import streamlit as st

import ai
import builder
import explain
import guide
import loose
import rules
import upgrade
from texts import kr, message, t

st.set_page_config(page_title="PC builder DK", page_icon="🖥️", layout="wide")
S = st.session_state
ICON = {"ok": "✅", "warn": "⚠️", "unknown": "❓", "fail": "❌"}


@st.cache_resource
def data():
    parts = rules.load_parts()
    by_category = {c: sorted((p for p in parts.values() if p["category"] == c), key=lambda p: p["name"].lower())
                   for c in rules.CATEGORIES}
    return parts, by_category, rules.load_offers(parts)


PARTS, BY_CATEGORY, OFFERS = data()
with st.sidebar:
    LANG = {"English": "en", "Dansk": "da"}[st.radio("Language / Sprog", ["English", "Dansk"], key="language")]
    st.divider()
    st.caption(t("ai_on" if ai.api_key() else "ai_off", LANG))
    st.caption(t("rank_note", LANG))
    st.caption(t("source", LANG) + " https://github.com/buildcores/buildcores-open-db")
tr = functools.partial(t, lang=LANG)


def money(amount):
    return kr(amount, LANG)


def escape(text):
    """Stop part names from being read as Markdown."""
    return text.replace("*", "\\*").replace("_", "\\_").replace("[", "\\[").replace("$", "\\$")


def reset():
    for key in ("stage", "plan", "picks", "selected"):
        S.pop(key, None)


def show(selected, stage):
    S.selected, S.stage = selected, stage


def pick(category, part):
    S.picks = S.picks + [(category, part)]
    fixed = {**S.plan["own"], **dict(S.picks)}
    if all(c in fixed for c in rules.CATEGORIES):
        show(fixed, "result")


def undo():
    S.picks = S.picks[:-1]


def start(mode, use, budget, own, missing):
    S.tried = bool(missing)
    if missing:
        return
    S.plan, S.picks, S.stage = {"use": use, "budget": budget, "own": own}, [], mode
    if mode == "build" and len(own) == len(rules.CATEGORIES):
        show(own, "result")


def price_note():
    checked = min(o["checked"] for o in OFFERS)
    days = (dt.date.today() - dt.date.fromisoformat(checked)).days
    st.caption(tr("price_note", date=checked))
    if days > 14:
        st.warning(tr("price_old", days=days))


def show_checks(results):
    order = ["fail", "unknown", "warn", "ok"]
    for r in sorted(results, key=lambda r: order.index(r[0])):
        st.markdown(f"{ICON[r[0]]} **{tr(r[0])}:** {message(r, LANG)}")


# ------------------------------------------------------------- 1. needs


def read_request():
    found = ai.understand(S.get("request", ""))
    S.read_result = "ai_fail" if found is None else "read_ok"
    if found:
        S.use = found.get("use", S.use)
        S.budget = found.get("budget", S.budget)


def loose_name(category, group_name):
    """Name of a part whose exact model is unknown."""
    name = tr(group_name) if group_name in ("Air", "Liquid", "Case") else group_name
    if category in ("Storage", "PCCase", "CPUCooler"):
        name = f"{S[f'{S.picker_key}_text'].strip()} ({name})"
    return tr("any", name=name)


def part_picker(category, key, label=None):
    """Free text, then the type if the text is unclear, then the exact version if the user knows it."""
    S.picker_key = key
    text = st.text_input(label or tr(category), key=f"{key}_text", placeholder=tr(f"ph_{category}"), help=tr("type_help"),
                         max_chars=80)
    if not text.strip():
        return None
    groups = loose.find(category, text, BY_CATEGORY[category])
    if not groups:
        st.warning(tr("no_match"))
        return None
    if len(groups) > 25:
        st.warning(tr("too_many", n=len(groups)))
        return None
    group_name = next(iter(groups))
    if len(groups) > 1:
        group_name = st.selectbox(tr("which_kind"), list(groups), index=None, key=f"{key}_kind_{text}",
                                  format_func=lambda g: tr(g) if g in ("Air", "Liquid") else g)
        if group_name is None:
            return None
    group = groups[group_name]
    if len(group) == 1:
        st.caption(f"✅ {escape(group[0]['name'])}")
        return group[0]
    exact = st.selectbox(tr("exact"), [None] + group, key=f"{key}_exact_{text}_{group_name}",
                         format_func=lambda p: p["name"] if p else tr("not_sure", n=len(group)))
    if exact:
        return exact
    part = loose.merge(category, loose_name(category, group_name), group)
    span = loose.size_range(category, part)
    if category == "Storage":  # any version of the same size and type will do
        return part
    st.caption("⚠️ " + (tr(f"span_{category}", low=span[0], high=span[1]) + " " if span else "") + tr("planned"))
    return part


def loose_warning(parts):
    """Say what is uncertain when the user did not know the exact model."""
    vague = [p for p in parts if p and p.get("loose") and p["category"] != "Storage"]
    if vague:
        lines = "\n".join(f"- {escape(p['name'])}: {tr('find_' + p['category'])}" for p in vague)
        st.warning(f"{tr('loose_title')}\n\n{lines}\n\n{tr('loose_limits')}")
    return vague


def flat(build):
    return [p for part in build.values() for p in builder.as_list(part)]


def own_parts_for_build():
    """Parts the PC must be built around, with what the user pays for them."""
    fixed, missing = {}, []
    chosen = st.multiselect(tr("own"), rules.CATEGORIES, format_func=tr, help=tr("own_help"), key="own_categories")
    for category in chosen:
        left, right = st.columns([3, 1])
        with left:
            part = part_picker(category, f"own_{category}")
        with right:
            paid = st.number_input(tr("pays"), 0, 50000, 0, 50, key=f"paid_{category}")
        if part is None:
            missing.append(category)
        else:
            fixed[category] = builder.wrap(category, {**part, "price": paid, "owned": True})
    return fixed, missing


def own_pc_for_upgrade():
    if st.toggle(tr("example"), help=tr("example_help"), key="example"):
        st.caption(tr("example_help"))
        return rules.load_pc(PARTS), []
    pc, missing = {}, []
    columns = st.columns(2)
    for i, category in enumerate(c for c in rules.CATEGORIES if c != "Storage"):
        with columns[i % 2]:
            part = part_picker(category, f"pc_{category}")
        if part is None:
            missing.append(category)
        else:
            pc[category] = [{**part, "owned": True}] if category == "RAM" else part
    count = st.number_input(tr("drives"), 1, 6, 1, key="pc_drive_count")
    columns, drives = st.columns(2), []
    for i in range(count):
        with columns[i % 2]:
            drives.append(part_picker("Storage", f"pc_drive_{i}", tr("drive", n=i + 1)))
    if None in drives:
        missing.append("Storage")
    else:
        windows = st.selectbox(tr("windows"), range(count), key="pc_windows",
                               format_func=lambda i: f"{tr('drive', n=i + 1)}: {drives[i]['name']}") if count > 1 else 0
        pc["Storage"] = [{**d, "owned": True, "holds_windows": i == windows} for i, d in enumerate(drives)]
    return pc, missing


def needs_page():
    st.title(tr("title"))
    st.markdown(f"{tr('tagline')} {tr('how')}")
    S.setdefault("use", "gaming")
    S.setdefault("budget", 10000)
    # Widget values disappear when another page is shown, so keep them.
    S.use, S.budget = S.use, S.budget
    mode = st.radio(tr("mode"), ["build", "upgrade"], format_func=lambda m: tr(f"mode_{m}"), horizontal=True, key="mode")
    if ai.api_key():
        st.text_area(tr("describe"), placeholder=tr("describe_ph"), max_chars=1000, key="request")
        st.button(tr("read"), on_click=read_request, disabled=not S.get("request"))
        if S.get("read_result"):
            note = S.pop("read_result")
            (st.success if note == "read_ok" else st.warning)(tr(note))
    left, right = st.columns(2)
    use = left.selectbox(tr("use"), list(builder.WEIGHTS), format_func=tr, key="use")
    budget = right.number_input(tr("budget"), 500, 100000, step=500, key="budget")
    own, missing = own_parts_for_build() if mode == "build" else own_pc_for_upgrade()
    if missing and S.get("tried"):
        st.warning(tr("missing_own", parts=", ".join(tr(c) for c in missing)))
    st.button(tr("start"), type="primary", on_click=start, args=(mode, use, budget, own, missing))
    price_note()


# ------------------------------------------------------ 2. choose parts


@st.cache_data(show_spinner=False, max_entries=300)
def cached_options(category, fixed, budget, use):
    return builder.options(category, fixed, OFFERS, budget, use)


def option_text(category, options, fixed, budget, use):
    """Three points per option. AI words the first two if they pass the number check; the app always writes the last."""
    facts, fallback, last = {}, {}, {}
    before = rules.check_build(fixed)
    for i, o in enumerate(options):
        results = explain.added(rules.check_build({**fixed, category: o["part"]}), before)
        left = budget - builder.cost(o["plan"])
        name = str(i)
        fallback[name] = explain.bullets(category, o["part"], results, left, LANG)
        last[name] = explain.last_point(results, left, LANG)
        part = builder.as_list(o["part"])[0]
        facts[name] = [part["name"] if part else tr("no_gpu"), *explain.specs(category, o["part"], LANG),
                       *explain.price_gap(o["price"], [other["price"] for other in options], LANG),
                       *([tr("strongest")] if o["label"] == "strongest" else [])]
    # All we know about a cooler is its height and price, which gives AI nothing useful to say.
    written = ai.explain(facts, use, LANG) if category != "CPUCooler" else {}
    return [written[k] + [last[k]] if k in written else fallback[k] for k in fallback]


def options_page():
    plan, fixed = S.plan, {**S.plan["own"], **dict(S.picks)}
    todo = [c for c in rules.CATEGORIES if c not in fixed]
    budget, use = plan["budget"], plan["use"]
    category = todo[0]
    total = len(rules.CATEGORIES) - len(plan["own"])
    st.title(tr("step", n=len(S.picks) + 1, total=total, part=tr(category)))
    spent = builder.cost(fixed)
    st.progress(min(1.0, spent / budget), tr("spent", spent=money(spent).removesuffix(" kr."), budget=money(budget).removesuffix(" kr.")))
    loose_warning(flat(plan["own"]))
    with st.spinner(tr("working")):
        options = cached_options(category, fixed, budget, use)
        if options:
            texts = option_text(category, options, fixed, budget, use)
    if not options:
        conflicts = [r for r in rules.check_build(fixed) if r[0] == "fail"]
        if conflicts:
            st.error(tr("pc_conflict"))
            show_checks(conflicts)
        else:
            st.error(tr("none_fit"))
            lowest = builder.cheapest_price(fixed, OFFERS, use)
            if lowest:
                st.info(tr("cheapest_pc", price=money(lowest)))
    for i, (column, option) in enumerate(zip(st.columns(3), options)):
        part = builder.as_list(option["part"])[0]
        with column.container(border=True):
            st.caption(("⭐ " if option["label"] == "recommended" else "") + tr(option["label"]))
            st.markdown(f"**{escape(part['name']) if part else tr('no_gpu')}**")
            st.markdown(f"### {money(option['price'])}")
            st.markdown("\n".join(f"- {escape(line)}" for line in texts[i]))
            if part:
                st.caption(f"{tr(part['stock'])} · [{tr('shop', shop=part['shop'])}]({part['url']})")
            st.button(tr("choose"), key=f"choose_{category}_{i}", use_container_width=True,
                      type="primary" if option["label"] == "recommended" else "secondary",
                      on_click=pick, args=(category, option["part"]))
    buttons = st.columns(3)
    if options:
        buttons[0].button(tr("finish"), on_click=show, args=(options[0]["plan"], "result"), use_container_width=True)
    if S.picks:
        buttons[1].button(tr("back"), on_click=undo, use_container_width=True)
    buttons[2].button(tr("restart"), on_click=reset, use_container_width=True)
    price_note()


def upgrade_page():
    plan = S.plan
    st.title(tr("mode_upgrade"))
    conflicts = [r for r in rules.check_build({**plan["own"], "known_good_cpu": plan["own"]["CPU"]["id"],
                                               "keeps_cooler": True, "unchanged": set(rules.CATEGORIES)}) if r[0] == "fail"]
    if conflicts:
        st.error(tr("pc_conflict"))
        show_checks(conflicts)
        st.button(tr("restart"), on_click=reset)
        return
    found = upgrade.best_of_each_kind(upgrade.find_upgrades(plan["own"], OFFERS, plan["budget"], plan["use"]))
    loose_warning(flat(plan["own"]))
    if not found:
        st.info(tr("no_upgrade"))
    for i, (column, up) in enumerate(zip(st.columns(3), found)):
        with column.container(border=True):
            st.caption("⭐ " + tr("recommended") if i == 0 else tr("alternative"))
            st.markdown(f"### {money(up['cost'])}")
            for p in up["buy"]:
                st.markdown(f"**{tr(up['how'][p['category']])}:** {escape(p['name'])}  \n"
                            f"{money(p['price'])} · {tr(p['stock'])} · [{tr('shop', shop=p['shop'])}]({p['url']})")
            points = [explain.specs(p["category"], p, LANG)[0] for p in up["buy"]]
            points += explain.concerns(up["results"], LANG)
            st.markdown("\n".join(f"- {escape(line)}" for line in points))
            st.button(tr("see"), key=f"upgrade_{i}", use_container_width=True,
                      type="primary" if i == 0 else "secondary", on_click=show, args=(up, "upgrade_result"))
    st.button(tr("restart"), on_click=reset)
    price_note()


# ------------------------------------------------------------ 3. result


def result_page(bought, owned, results, steps, title, kept):
    """bought and owned are lists of (category, part). kept: every part that was not bought."""
    st.title(title)
    budget, total = S.plan["budget"], sum(p.get("price", 0) for _, p in bought + owned)
    left, right = st.columns(2)
    left.metric(tr("total"), money(total))
    right.metric(tr("left"), money(budget - total))
    rows = [f"| {tr('part')} | {tr('product')} | {tr('price')} | {tr('link')} |", "|---|---|---|---|"]
    for category, p in bought:
        rows.append(f"| {tr(category)} | {escape(p['name'])} | {money(p['price'])} | [{p['shop']}]({p['url']}) |")
    for category, p in owned:
        rows.append(f"| {tr(category)} | {escape(p['name'])} | {money(p.get('price', 0))} | {tr('owned')} |")
    st.markdown("\n".join(rows))
    price_note()
    vague = loose_warning(kept)
    st.subheader(tr("checks"))
    show_checks(results)
    st.subheader(tr("guide"))
    numbered = "\n".join(f"{i}. {step}" for i, step in enumerate(steps, 1))
    st.markdown(numbered)
    checks = "\n".join(f"- {tr(r[0])}: {message(r, LANG)}" for r in results)
    document = (f"# {title}\n\n" + "\n".join(rows) + f"\n\n**{tr('total')}: {money(total)}**\n\n"
                f"{tr('price_note', date=min(o['checked'] for o in OFFERS))}\n\n"
                + (f"{tr('loose_title')} {', '.join(p['name'] for p in vague)}. {tr('loose_limits')}\n\n" if vague else "") +
                f"## {tr('checks')}\n\n{checks}\n\n## {tr('guide')}\n\n{numbered}\n")
    a, b = st.columns(2)
    a.download_button(tr("download"), document, "pc.md", "text/markdown", type="primary", use_container_width=True)
    b.button(tr("restart"), on_click=reset, use_container_width=True)


def build_result():
    build = S.selected
    listed = [(c, p) for c in rules.CATEGORIES if build[c] for p in builder.as_list(build[c])]
    results = rules.check_build(build)
    result_page([x for x in listed if not x[1].get("owned")], [x for x in listed if x[1].get("owned")],
                results, guide.build_guide(build, results, LANG), tr("result"),
                [p for p in flat(build) if p and p.get("owned")])


def upgrade_result():
    up = S.selected
    result_page([(p["category"], p) for p in up["buy"]], [], up["results"], guide.upgrade_guide(up, LANG), tr("result_up"),
                [p for p in flat({c: up["build"][c] for c in rules.CATEGORIES}) if p not in up["buy"]])


PAGES = {"build": options_page, "upgrade": upgrade_page, "result": build_result, "upgrade_result": upgrade_result}
PAGES.get(S.get("stage"), needs_page)()
