"""
data_prep.py
Builds app_data.json and emission_factors.csv for the Miaoli Green Mobility site.

The site (index.html + script.js) works without these files because script.js has
the same defaults built in. If app_data.json exists next to index.html, the site
loads it and uses it instead, so this file is the single place to edit data.

Usage:
    python data_prep.py
"""

import csv
import json
import math
from itertools import combinations

# Road circuity: estimated road distance = straight-line distance * this value.
CIRCUITY = 1.3

FACTOR_YEAR = 2022
FACTOR_SOURCE = "環境部《2024 版淨零綠生活行動指引》（2022 年數據；來源註明交通部運輸研究所）"

# kg CO2e per passenger-km (use phase only). Keys match script.js.
# These values are copied from the factor table of the original site.
# Please check them against the official guide before presenting.
FACTORS = {
    "walk": 0.0,
    "bicycle": 0.0,
    "car": 0.104,
    "electricCar": 0.040,
    "moto": 0.079,
    "electricMoto": 0.017,
    "cityBus": 0.078,
    "electricBus": 0.034,
    "coach": 0.077,
}

NAMES = {
    "walk": "步行",
    "bicycle": "自行車",
    "car": "自用燃油小客車",
    "electricCar": "自用電動小客車",
    "moto": "燃油機車",
    "electricMoto": "電動機車",
    "cityBus": "燃油市區公車",
    "electricBus": "電動市區公車",
    "coach": "燃油公路客運",
}

# Approximate town-center coordinates. Please verify them on a map.
TOWNS = [
    {"name": "苗栗市", "lat": 24.5602, "lng": 120.8214},
    {"name": "頭份市", "lat": 24.6870, "lng": 120.9100},
    {"name": "竹南鎮", "lat": 24.6857, "lng": 120.8760},
    {"name": "後龍鎮", "lat": 24.6150, "lng": 120.7890},
    {"name": "通霄鎮", "lat": 24.4890, "lng": 120.6770},
    {"name": "苑裡鎮", "lat": 24.4410, "lng": 120.6490},
    {"name": "卓蘭鎮", "lat": 24.3140, "lng": 120.8240},
    {"name": "造橋鄉", "lat": 24.6380, "lng": 120.8630},
    {"name": "西湖鄉", "lat": 24.5800, "lng": 120.7500},
    {"name": "頭屋鄉", "lat": 24.5750, "lng": 120.8980},
    {"name": "公館鄉", "lat": 24.4990, "lng": 120.8200},
    {"name": "大湖鄉", "lat": 24.4190, "lng": 120.8640},
    {"name": "泰安鄉", "lat": 24.4400, "lng": 120.9800},
    {"name": "銅鑼鄉", "lat": 24.4890, "lng": 120.7860},
    {"name": "三義鄉", "lat": 24.4120, "lng": 120.7700},
    {"name": "南庄鄉", "lat": 24.5970, "lng": 121.0000},
    {"name": "獅潭鄉", "lat": 24.5350, "lng": 120.9300},
    {"name": "三灣鄉", "lat": 24.6530, "lng": 120.9500},
]

# Key routes: rough road distances in km (AI estimates, NOT checked on a map).
# Replace them with values read from Google Maps (driving) when you have them.
KEY_ROUTES = {
    ("苗栗市", "公館鄉"): 8,
    ("苗栗市", "大湖鄉"): 25,
    ("苗栗市", "頭份市"): 17,
    ("苗栗市", "竹南鎮"): 19,
    ("公館鄉", "大湖鄉"): 15,
    ("公館鄉", "頭份市"): 25,
    ("公館鄉", "竹南鎮"): 24,
    ("大湖鄉", "頭份市"): 40,
    ("大湖鄉", "竹南鎮"): 40,
    ("頭份市", "竹南鎮"): 5,
}


def haversine_km(a, b):
    """Great-circle distance in km between two {lat, lng} points."""
    r = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def build_routes():
    """Return all 153 town pairs. Key routes use the table, the rest use coordinates."""
    names = {t["name"] for t in TOWNS}
    for a, b in KEY_ROUTES:
        if a not in names or b not in names:
            raise ValueError("Unknown town in KEY_ROUTES: %s, %s" % (a, b))

    routes = []
    for ta, tb in combinations(TOWNS, 2):
        a, b = ta["name"], tb["name"]
        key = KEY_ROUTES.get((a, b)) or KEY_ROUTES.get((b, a))
        if key is not None:
            routes.append({"from": a, "to": b, "km": float(key), "source": "key"})
        else:
            km = round(haversine_km(ta, tb) * CIRCUITY, 1)
            routes.append({"from": a, "to": b, "km": km, "source": "estimate"})
    return routes


def validate():
    """Make sure every factor has a name and a non-negative number."""
    for key, value in FACTORS.items():
        if key not in NAMES:
            raise ValueError("Missing name for factor: " + key)
        if not isinstance(value, (int, float)) or value < 0:
            raise ValueError("Invalid factor value for " + key)


def annual_emission(one_way_km, trips_per_week, weeks, factor):
    """One-way km * 2 (round trip) * round trips per week * weeks per year * factor."""
    return one_way_km * 2 * trips_per_week * weeks * factor


def export_json(routes):
    payload = {
        "meta": {
            "factor": {"year": FACTOR_YEAR, "source": FACTOR_SOURCE},
            "circuity": CIRCUITY,
        },
        "factors": FACTORS,
        "names": NAMES,
        "towns": TOWNS,
        "routes": routes,
    }
    with open("app_data.json", "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def export_csv():
    # utf-8-sig so that Excel opens Chinese text correctly
    with open("emission_factors.csv", "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["運具", "係數（kg CO2e／人公里）", "數據年份", "資料來源"])
        for key, value in FACTORS.items():
            writer.writerow([NAMES[key], value, FACTOR_YEAR, FACTOR_SOURCE])


def main():
    validate()
    routes = build_routes()
    export_json(routes)
    export_csv()

    key_count = sum(1 for r in routes if r["source"] == "key")
    print("app_data.json written: %d routes (%d key, %d estimated)"
          % (len(routes), key_count, len(routes) - key_count))
    print("emission_factors.csv written")

    demo = next(r for r in routes if {r["from"], r["to"]} == {"苗栗市", "公館鄉"})
    for mode in ("car", "moto", "cityBus"):
        kg = annual_emission(demo["km"], 5, 48, FACTORS[mode])
        print("Demo %s <-> %s %.1f km, %s, 5 round trips/week, 48 weeks: %.1f kg CO2e/year"
              % (demo["from"], demo["to"], demo["km"], NAMES[mode], kg))


if __name__ == "__main__":
    main()
