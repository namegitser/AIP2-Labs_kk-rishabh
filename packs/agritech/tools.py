"""Agritech pack: crop and price advisory, in Hindi and English.  PROVIDED.

Plain, typed Python functions. Lab 16 exposes them through an MCP server; Lab 17's
agent calls them. Crop and market names are accepted in English or Hindi
("soybean" or "सोयाबीन", "Indore" or "इंदौर"). Answer a farmer in the language
they asked in; send an advisory in the language the farmer's record prefers.

Read-only tools: list_markets, get_price, price_history, get_forecast,
                 crop_calendar, get_farmer.
Action tool:     send_advisory -- records an SMS advisory in the action ledger
                 (Lab 17 puts a human approval in front of it).

Synthetic prices, weather and farmers. Prices are ₹ per quintal.
"""
from __future__ import annotations

import json
from functools import cache
from pathlib import Path

from packs.common import ledger

DATA = Path(__file__).parent / "data"


@cache
def _load(name: str):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


@cache
def _names() -> tuple[dict, dict]:
    crops = {}
    for c in _load("calendar")["crops"]:
        crops[c["crop"]] = c["crop"]
        crops[c["hindi"]] = c["crop"]
    crops.update({"प्याज": "onion", "गेहूं": "wheat", "चने": "chana", "chickpea": "chana", "rice": "paddy"})
    markets = {}
    for m in _load("markets"):
        markets[m["market"].lower()] = m["market"]
        markets[m["hindi"]] = m["market"]
    markets.update({"आजादपुर": "Azadpur", "delhi": "Azadpur", "लासलगांव": "Lasalgaon"})
    return crops, markets


def _crop(name: str) -> str | None:
    return _names()[0].get(name.strip().lower()) or _names()[0].get(name.strip())


def _market(name: str) -> str | None:
    return _names()[1].get(name.strip().lower()) or _names()[1].get(name.strip())


def list_markets(crop: str | None = None) -> list[dict]:
    """The mandis (markets): name (English and Hindi), district, state, crops traded.

    Give a crop to list only the mandis that trade it.
    """
    c = _crop(crop) if crop else None
    if crop and c is None:
        return [{"error": f"unknown crop {crop!r}"}]
    return [m for m in _load("markets") if c is None or c in m["crops"]]


def get_price(crop: str, market: str, date: str | None = None) -> dict:
    """One day's price for a crop at a mandi: modal, min, max (₹/quintal) and arrivals (tonnes).

    Without a date, the latest trading day. Mandis are closed on Sundays.
    """
    c, m = _crop(crop), _market(market)
    if c is None or m is None:
        return {"error": f"unknown {'crop ' + repr(crop) if c is None else 'market ' + repr(market)}"}
    rows = [p for p in _load("prices") if p["crop"] == c and p["market"] == m]
    if not rows:
        return {"error": f"{m} does not trade {c}; see list_markets"}
    if date:
        hit = [p for p in rows if p["date"] == date]
        return hit[0] if hit else {"error": f"no trading on {date} for {c} at {m}"}
    return max(rows, key=lambda p: p["date"])


def price_history(crop: str, market: str, days: int = 14) -> dict:
    """Daily modal prices (₹/quintal) for the last `days` calendar days (max 60), oldest first."""
    c, m = _crop(crop), _market(market)
    if c is None or m is None:
        return {"error": "unknown crop or market"}
    rows = sorted((p for p in _load("prices") if p["crop"] == c and p["market"] == m), key=lambda p: p["date"])
    if not rows:
        return {"error": f"{m} does not trade {c}"}
    from datetime import date as _d, timedelta
    cut = str(_d.fromisoformat(rows[-1]["date"]) - timedelta(days=max(1, min(days, 60))))
    sel = [{"date": p["date"], "modal": p["modal"]} for p in rows if p["date"] >= cut]
    return {"crop": c, "market": m, "unit": "₹/quintal", "prices": sel}


def get_forecast(district: str) -> dict:
    """The 7-day weather forecast for a district: date, rain_mm, tmax_c, tmin_c per day."""
    f = _load("forecast")
    for k, rows in f["districts"].items():
        if k.lower() == district.strip().lower():
            return {"district": k, "issued": f["issued"], "days": rows}
    m = _market(district)                                       # a mandi name is accepted too
    if m:
        k = next(x["district"] for x in _load("markets") if x["market"] == m)
        return {"district": k, "issued": f["issued"], "days": f["districts"][k]}
    return {"error": f"no forecast for {district!r}; districts: {sorted(f['districts'])}"}


def crop_calendar(crop: str) -> dict:
    """A crop's season, sowing and harvest windows (MM-DD..MM-DD), notes, and the spraying rule."""
    c = _crop(crop)
    cal = _load("calendar")
    if c is None:
        return {"error": f"unknown crop {crop!r}"}
    return {**next(x for x in cal["crops"] if x["crop"] == c), "spray_rule": cal["spray_rule"]}


def get_farmer(farmer_id: str) -> dict:
    """A farmer's record: name, district, nearest mandi, crops, preferred language ("hi" or "en")."""
    f = next((x for x in _load("farmers") if x["farmer_id"] == farmer_id.strip().upper()), None)
    return f if f else {"error": f"no farmer {farmer_id!r}"}


def send_advisory(farmer_id: str, message: str, language: str) -> dict:
    """ACTION. Send one SMS advisory to a farmer.

    language is "hi" or "en" and must be the farmer's preferred language; the
    message must be written in it. Keep it under 480 characters.
    """
    f = get_farmer(farmer_id)
    if "error" in f:
        return f
    lang = language.strip().lower()
    if lang not in ("hi", "en"):
        return {"error": 'language must be "hi" or "en"'}
    if len(message) > 480:
        return {"error": f"message is {len(message)} characters; the limit is 480"}
    return ledger.record("send_advisory", farmer_id=f["farmer_id"], language=lang, message=message)


READ_TOOLS = [list_markets, get_price, price_history, get_forecast, crop_calendar, get_farmer]
ACTION_TOOLS = [send_advisory]
