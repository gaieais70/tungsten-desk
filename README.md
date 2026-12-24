# Tungsten Desk

**What is a tonne of tungsten actually worth outside China?**

Tungsten has no liquid exchange price. It trades privately, and the public numbers are assessments and reported quotes. Since China put export controls on it in February 2025, there has not even been one market to assess: the same material is priced at one level inside China and at a far higher one in Europe.

Tungsten Desk is a research dashboard that tries to see through that split. It collects the prices that are published, works out what the rest of the evidence implies, and combines everything into one estimate: the **Rest-of-World (ROW) assumed price**, a view of what tungsten is worth to a buyer, miner or investor outside China.

## What it is meant to show

**1. The gap.** On 22 December 2026, ammonium paratungstate (APT, the benchmark tungsten product) was quoted around $2,765/mtu in Rotterdam. Chinese APT, with tax and freight to Rotterdam added, came to about $1,103. The difference is not a transport cost. It is the price of restricted supply, and its rise or fall is the most important thing on the dashboard.

**2. Why the headline price is not the whole answer.** Rotterdam reflects a thin market, often buyers who need metal urgently. Ferrotungsten, concentrate, tungsten powder, mining shares, production costs and the supply balance all say something about value too, and most of them currently point lower. The ROW price ($1,756 on the same date) is where that evidence lands when weighed together.

**3. Where it may go.** A forward view out to 24 months, shaped by the US defence procurement ban on Chinese tungsten from January 2027, new Western mine supply, and a supply and demand balance to 2035.

**4. Whether it was right.** CME tungsten futures began trading in December 2026. Every reported trade is compared with the forecast published before it, and those past forecasts are kept unedited.

**5. How unusual this is.** Prices since 1900, set against the wars that have repeatedly driven tungsten demand.

## How the estimate is built

Each model answers a different question. The ROW price is their weighted average.

| Model | The question it asks | Weight |
|---|---|---|
| M0 Rotterdam spot | What are Western buyers being quoted? | 16% |
| M4 Western executable | What would a normal contract, not an urgent cargo, clear at? | 14% |
| M4 Global fair value | What single price best fits spot, China, equities and related products? | 13% |
| M8 Lead-lag nowcast | Where do faster-moving signals suggest spot is heading? | 11% |
| M3 Value chain | What do ferrotungsten, concentrate, powder and toolmakers imply? | 10% |
| M2 Equities | What price are 12 tungsten-related stocks discounting? | 10% |
| M9 Downstream | What can carbide, steel and defence users support? | 8% |
| M7 Incentive | What price covers costs and justifies a new Western mine? | 6% |
| M5 Supply balance | What does the global deficit or surplus imply? | 6% |
| M1 China parity | What would Chinese material cost if it could flow freely? | 6% |

M6 is the ROW price itself. The dashboard's Methodology tab has the equations and references, and `scripts/models.py` is the final word on both.

## How to read it

- **The ROW price is an opinion, not a quote.** Nobody has offered to trade at it. The weights are judgement calls, not something the data determined.
- **The models are not ten independent votes.** Several share inputs, so agreement between them is weaker evidence than it looks.
- **The history is short.** The models are fitted to data from 2025 onward, a single extreme episode. Good fit there says little about how they would do in a calmer market, and the forecasts have barely been tested: the first futures trades came in well above them.
- **Bands show model uncertainty only.** They do not cover a policy change, which is the largest risk in this market.
- **The direction and the gaps matter more than the decimals.** Watch whether Rotterdam and China are converging, and which models disagree with spot.

This is personal research, not investment advice.

## Where the data comes from

| Source | Used for |
|---|---|
| CTIA / Chinatungsten Online | Chinese and European physical prices, read from daily market reports |
| Fastmarkets and ISBP figures, as cited in public material | A few European APT reference points |
| Yahoo Finance, FRED | Equities, currencies and other metals |
| Almonty filings, USGS | Supply and demand, and prices back to 1900 |

The European price rests on far fewer reports than the Chinese ones, and days between reports are filled in by interpolation. The date in the dashboard header is that of the newest price report.

Data is refreshed weekly with `python scripts/update.py`. The refresh ends in a validation step, and one that fails it should not be published.

## Units

- **mtu**: metric tonne unit, 10 kg of tungsten trioxide (WO₃). This is how tungsten is quoted.
- **APT**: ammonium paratungstate, 88.5% WO₃, so one tonne holds 88.5 mtu. $1,000/mtu is $88,500 per tonne of APT.
