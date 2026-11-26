# Agritech pack — Crop and price advisory, Hindi and English

Sixty days of mandi prices for eight crops at eight mandis, 7-day district
forecasts, a crop calendar with Hindi names, and thirty farmers with a preferred
language.

All data is synthetic. Load the tools with `from packs.agritech import tools`.

## Tools

| Tool | What it does |
|---|---|
| `list_markets(crop)` | mandis, districts, crops traded |
| `get_price(crop, market, date)` | one day's modal, min, max, arrivals |
| `price_history(crop, market, days)` | daily modal prices |
| `get_forecast(district)` | 7-day rain and temperature |
| `crop_calendar(crop)` | sowing and harvest windows, the spray rule |
| `get_farmer(farmer_id)` | district, mandi, crops, language |
| **`send_advisory(farmer_id, message, language)`** | ACTION: one SMS advisory |

The **bold** tool is the pack's action: it changes the world (here, a line in
the action ledger, `packs/common/ledger.py`). Every other tool only reads.

## Rules the tasks hold you to

- Crop and market names work in English or Hindi.
- Answer in the language of the question. Advisories go in the farmer's
  preferred language, and the message is written in it.
- Prices are ₹ per quintal; mandis are closed on Sundays.

## Tasks

`tasks_dev.jsonl`: ten tasks with their checks, for building and debugging.
`tasks_blind.jsonl`: eight tasks without checks; your instructor grades those.
`packs/common/grade.py` explains every check type. A run succeeds only if every
check passes, including checks that an action did, or did not, happen.
