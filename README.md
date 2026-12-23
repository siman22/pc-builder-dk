# PC builder for Danish buyers

A website (English and Danish) that plans a PC, or an upgrade, within a budget. It can build
around parts the user already owns, gives up to three options per part, and ends with a parts
list, a compatibility check and a step-by-step guide.

**Code decides** compatibility, prices, budget and ranking. **AI (Google Gemini) only** reads the
user's description and words a strength and a weakness for each option. Warnings are always written
by the app, never by AI. An explanation containing a number that is not in
the data, or a claim that something fits, is thrown away and replaced by the app's own text. The site also works without AI.

## Run it

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\streamlit run streamlit_app.py
```

To turn AI on, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and add a Gemini
key. On Streamlit Community Cloud, paste the same line under Advanced settings, Secrets. Never commit the key.

Tests: `python -m unittest discover tests` (in the environment above).

## Files

| File | Contents |
|---|---|
| `streamlit_app.py` | The website |
| `rules.py` | Compatibility checks: ok, warn, unknown or fail |
| `builder.py` | Plans full PCs and finds the options for each part |
| `upgrade.py` | Finds upgrades for an existing PC. Also runs alone: `python upgrade.py 3000` |
| `loose.py` | Finds parts from a rough name such as "9060 xt 16gb" |
| `ai.py` | Gemini calls and the number check |
| `explain.py`, `guide.py`, `texts.py` | The app's own explanations, build guides and translations |
| `data/prices.csv` | Prices with shop, link and date checked. Shipping is not included |
| `data/corrections.json`, `data/extra_parts.json` | Fixes and additions to the open data, with sources |
| `data/tiers.json` | Rough ranking scores. Judgement calls, not benchmarks |
| `data/my_pc.json` | The example PC |
| `data/specs.json.gz` | Part data, made with `tools/build_specs.py` |

## When the exact model is unknown

The user can write "9060 xt 16gb" without a brand. Every rule then runs twice, for the least and the
most demanding version in the data. If both fit, it fits. If only one does, the app says it depends
on the exact model. If neither does, it does not fit. In an upgrade, parts that already run together
are not questioned.

## Known limits

- With a rough name, missing measurements are skipped, and versions outside the data are not considered.
- Only parts in `prices.csv` can be suggested, all from Proshop so far, and prices are not live.
- Many RAM heights are missing, so "check this" is common for RAM under the cooler.
- The number check catches invented numbers, not every wrong statement.
- The power and cooling limits are estimates.

## Data source and licence

Specifications come from [BuildCores OpenDB](https://github.com/buildcores/buildcores-open-db),
licensed [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Changes: reduced to
eight categories and selected fields, implausible zeros set to unknown, and the edits in
`data/corrections.json`. `data/specs.json.gz` is shared under the same licence.
