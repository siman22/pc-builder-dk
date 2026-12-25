# Project description: a PC-building advisor for Danish buyers

**Simon Devald Andersen** · Case 5, Self-Defined · AI in Accounting and Business

## The idea

I want to upgrade my PC, and I would like to reuse some of the parts I already have. That means finding out which new parts fit the old ones, what they cost in Denmark, and which compromises are worth making.

Existing tools solve parts of this. PriceRunner compares Danish prices but does not know whether parts fit together. PCPartPicker checks compatibility and has a Danish version, but some parts have no Danish price, and it leaves the choice of parts to the user. A chatbot will happily recommend a full build, but I cannot tell whether its prices and compatibility claims are true.

I will build a web app that combines the three: it gives advice like a chatbot, but takes its prices and compatibility checks from data. A first version of the app is already running.

## What the app will do

1. The user enters a budget, a use case (such as gaming, video editing or AI development) and any parts they already own or can get at a discount.
2. The app builds around those parts. For each missing component it shows three compatible options within the budget and recommends one.
3. Each option comes with three short points on its strengths and weaknesses for that use case.
4. The user chooses, or lets the app complete the build.
5. The app ends with a parts list, the total price and a step-by-step assembly guide for that build.

## How it will work

The main design choice is what the AI is *not* allowed to do.

| Task | Done by |
|---|---|
| Understanding the user's needs | Language model |
| Compatibility, prices and budget | Ordinary code and a parts database |
| Explaining the trade-offs | Language model, using only the data it is given |

Specifications will come from BuildCores OpenDB, an open database of PC components. It is incomplete: many cases, for example, have no maximum cooler height. When a measurement is missing, the app will say "unknown, check this" instead of assuming that the part fits.

PriceRunner's terms do not allow scraping, so the app uses a fixed list of about 70 current parts with prices from Proshop, collected with help from an AI assistant. Each price has a shop link and the date it was checked. The prices are therefore real but not live.

The app will be built in Python with Streamlit and hosted online, so nobody has to install anything. The user can switch between English and Danish. Prices are in kroner and from Danish shops in both languages.

## The question I want to answer

**How often does a language model recommend a PC build that is incompatible or over budget, and how much do rules and real data reduce that?**

I will write about 20 test cases with different budgets, use cases and reused parts. The same language model will answer each case twice: once on its own, and once inside my app. For each build I will record:

- whether the parts are compatible
- whether the real total price is within the budget
- whether any part or price was made up

The app uses the same rules it would be judged by, so I will check the builds by hand against manufacturers' specifications. Twenty cases cannot give precise error rates, but they should show which kinds of mistakes occur.

The question matters beyond PC parts. A business that uses AI for quotes, purchasing or accounting also has to decide what the model may judge and what must come from verified data.

## Scope and time

| Work | Hours |
|---|---|
| Parts data and prices | 3 |
| Compatibility and budget rules | 3 |
| App and language model | 4 |
| Test cases and checking results | 3 |
| Preparing the presentation | 1 |
| **Total** | **14** |

The first version covers the PC itself, not monitors or accessories. Those, live prices and searching second-hand marketplaces such as DBA and Facebook Marketplace are possible later additions.

If time runs short, I will reduce the number of parts and simplify the assembly guide before I cut the test.

## What I will show at the exam

A short demo in which the app plans an upgrade of my own PC (Ryzen 7 5700X, Radeon RX 9060 XT 16 GB, 16 GB DDR4), followed by the test results and what they say about when to trust an AI recommendation.
