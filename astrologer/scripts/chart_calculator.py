#!/usr/bin/env python3
"""
Natal Chart Calculator using Swiss Ephemeris.

Computes planetary positions, house cusps, and aspects for a given birth date,
time, and location. Outputs JSON for Claude to interpret.

Usage:
    python chart_calculator.py --date 1990-03-15 --time 14:30 --lat 37.7749 --lon -122.4194
    python chart_calculator.py --date 1990-03-15 --time 14:30 --lat 37.7749 --lon -122.4194 --houses whole_sign
    python chart_calculator.py --synastry --date 1990-03-15 --time 14:30 --lat 37.7749 --lon -122.4194 \
                               --date2 1988-07-04 --time2 08:00 --lat2 40.7128 --lon2 -74.0060

Dependencies:
    pip install pyswisseph timezonefinder pytz
"""

import argparse
import json
import math
import sys
from datetime import datetime

# ---------------------------------------------------------------------------
# Attempt imports – degrade gracefully
# ---------------------------------------------------------------------------
try:
    import swisseph as swe
    HAS_SWE = True
except ImportError:
    HAS_SWE = False

try:
    from timezonefinder import TimezoneFinder
    import pytz
    HAS_TZ = True
except ImportError:
    HAS_TZ = False

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer",
    "Leo", "Virgo", "Libra", "Scorpio",
    "Sagittarius", "Capricorn", "Aquarius", "Pisces",
]

PLANETS = {
    "Sun": swe.SUN if HAS_SWE else 0,
    "Moon": swe.MOON if HAS_SWE else 1,
    "Mercury": swe.MERCURY if HAS_SWE else 2,
    "Venus": swe.VENUS if HAS_SWE else 3,
    "Mars": swe.MARS if HAS_SWE else 4,
    "Jupiter": swe.JUPITER if HAS_SWE else 5,
    "Saturn": swe.SATURN if HAS_SWE else 6,
    "Uranus": swe.URANUS if HAS_SWE else 7,
    "Neptune": swe.NEPTUNE if HAS_SWE else 8,
    "Pluto": swe.PLUTO if HAS_SWE else 9,
    "Chiron": swe.CHIRON if HAS_SWE else 15,
    "North Node": swe.MEAN_NODE if HAS_SWE else 10,
}

HOUSE_SYSTEMS = {
    "placidus": b"P",
    "whole_sign": b"W",
    "equal": b"E",
    "koch": b"K",
    "porphyry": b"O",
    "regiomontanus": b"R",
    "campanus": b"C",
}

# Aspect definitions: (name, angle, default_orb)
ASPECT_DEFS = [
    ("conjunction", 0, 8),
    ("opposition", 180, 8),
    ("trine", 120, 8),
    ("square", 90, 7),
    ("sextile", 60, 6),
    ("quincunx", 150, 3),
    ("semi-sextile", 30, 2),
    ("semi-square", 45, 2),
    ("sesquiquadrate", 135, 2),
    ("quintile", 72, 2),
]

# Wider orbs for luminaries
LUMINARY_EXTRA_ORB = 2  # added to default orb when a luminary is involved

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def lon_to_sign(lon):
    """Convert ecliptic longitude to sign, degree, minute."""
    sign_idx = int(lon // 30)
    deg_in_sign = lon % 30
    degrees = int(deg_in_sign)
    minutes = int((deg_in_sign - degrees) * 60)
    return {
        "sign": SIGNS[sign_idx],
        "degrees": degrees,
        "minutes": minutes,
        "absolute_longitude": round(lon, 4),
    }


def local_to_utc(date_str, time_str, lat, lon):
    """Convert local birth time to UTC datetime. Returns (datetime, utc_offset_hours)."""
    local_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")

    if HAS_TZ:
        tf = TimezoneFinder()
        tz_name = tf.timezone_at(lat=lat, lng=lon)
        if tz_name:
            tz = pytz.timezone(tz_name)
            local_aware = tz.localize(local_dt)
            utc_dt = local_aware.astimezone(pytz.utc)
            offset = local_aware.utcoffset().total_seconds() / 3600
            return utc_dt, offset

    # Fallback: rough UTC offset from longitude
    offset = round(lon / 15)
    from datetime import timedelta
    utc_dt = local_dt - timedelta(hours=offset)
    return utc_dt, offset


def datetime_to_jd(dt):
    """Convert datetime to Julian Day number."""
    return swe.julday(dt.year, dt.month, dt.day,
                      dt.hour + dt.minute / 60.0 + dt.second / 3600.0)


def calc_aspect(lon1, lon2, planet1, planet2):
    """Check if two longitudes form a recognized aspect. Returns aspect dict or None."""
    diff = abs(lon1 - lon2) % 360
    if diff > 180:
        diff = 360 - diff

    luminaries = {"Sun", "Moon"}
    is_luminary = planet1 in luminaries or planet2 in luminaries

    for name, angle, base_orb in ASPECT_DEFS:
        orb = base_orb + (LUMINARY_EXTRA_ORB if is_luminary else 0)
        deviation = abs(diff - angle)
        if deviation <= orb:
            # Determine applying vs separating
            applying = None
            if name != "conjunction":
                # Simplified: if diff < angle, aspect is applying
                applying = diff < angle
            return {
                "aspect": name,
                "angle": angle,
                "orb": round(deviation, 2),
                "applying": applying,
            }
    return None


# ---------------------------------------------------------------------------
# Chart Calculation
# ---------------------------------------------------------------------------

def calculate_chart(date_str, time_str, lat, lon, house_system="placidus"):
    """Calculate a full natal chart. Returns dict with planets, houses, aspects."""
    if not HAS_SWE:
        return {"error": "pyswisseph not installed. Run: pip install pyswisseph"}

    utc_dt, utc_offset = local_to_utc(date_str, time_str, lat, lon)
    jd = datetime_to_jd(utc_dt)

    # Set ephemeris path (uses built-in Moshier ephemeris if no files found)
    swe.set_ephe_path("")

    # Calculate planet positions
    planets = {}
    planet_lons = {}
    for name, planet_id in PLANETS.items():
        flags = swe.FLG_SWIEPH | swe.FLG_SPEED
        try:
            result = swe.calc_ut(jd, planet_id, flags)
            lon_val = result[0][0]
            lat_val = result[0][1]
            speed = result[0][3]
        except Exception:
            # Fallback to Moshier
            try:
                result = swe.calc_ut(jd, planet_id, swe.FLG_MOSEPH | swe.FLG_SPEED)
                lon_val = result[0][0]
                lat_val = result[0][1]
                speed = result[0][3]
            except Exception as e:
                planets[name] = {"error": str(e)}
                continue

        retrograde = speed < 0
        position = lon_to_sign(lon_val)
        position["latitude"] = round(lat_val, 4)
        position["speed"] = round(speed, 4)
        position["retrograde"] = retrograde
        planets[name] = position
        planet_lons[name] = lon_val

    # Calculate house cusps
    hsys = HOUSE_SYSTEMS.get(house_system, b"P")
    cusps, ascmc = swe.houses(jd, lat, lon, hsys)

    houses = {}
    for i, cusp in enumerate(cusps, 1):
        houses[f"House {i}"] = lon_to_sign(cusp)

    angles = {
        "Ascendant": lon_to_sign(ascmc[0]),
        "Midheaven": lon_to_sign(ascmc[1]),
        "Descendant": lon_to_sign((ascmc[0] + 180) % 360),
        "IC": lon_to_sign((ascmc[1] + 180) % 360),
    }

    # Calculate aspects between all planet pairs
    aspects = []
    planet_names = list(planet_lons.keys())
    for i in range(len(planet_names)):
        for j in range(i + 1, len(planet_names)):
            p1, p2 = planet_names[i], planet_names[j]
            asp = calc_aspect(planet_lons[p1], planet_lons[p2], p1, p2)
            if asp:
                asp["planet1"] = p1
                asp["planet2"] = p2
                aspects.append(asp)

    # Sort aspects by orb (tightest first)
    aspects.sort(key=lambda a: a["orb"])

    return {
        "birth_data": {
            "date": date_str,
            "time": time_str,
            "latitude": lat,
            "longitude": lon,
            "utc_offset": utc_offset,
            "house_system": house_system,
        },
        "planets": planets,
        "houses": houses,
        "angles": angles,
        "aspects": aspects,
    }


def calculate_synastry(chart1, chart2):
    """Calculate inter-chart aspects between two natal charts."""
    cross_aspects = []
    for p1_name, p1_data in chart1["planets"].items():
        if "error" in p1_data:
            continue
        for p2_name, p2_data in chart2["planets"].items():
            if "error" in p2_data:
                continue
            asp = calc_aspect(
                p1_data["absolute_longitude"],
                p2_data["absolute_longitude"],
                p1_name, p2_name,
            )
            if asp:
                asp["person1_planet"] = p1_name
                asp["person2_planet"] = p2_name
                del asp["planet1"]
                del asp["planet2"]
                cross_aspects.append(asp)

    cross_aspects.sort(key=lambda a: a["orb"])

    # House overlays: which houses do Person 1's planets fall in for Person 2?
    overlays_1_in_2 = {}
    overlays_2_in_1 = {}

    for p_name, p_data in chart1["planets"].items():
        if "error" in p_data:
            continue
        house = _find_house(p_data["absolute_longitude"], chart2["houses"])
        overlays_1_in_2[p_name] = house

    for p_name, p_data in chart2["planets"].items():
        if "error" in p_data:
            continue
        house = _find_house(p_data["absolute_longitude"], chart1["houses"])
        overlays_2_in_1[p_name] = house

    return {
        "cross_aspects": cross_aspects,
        "person1_planets_in_person2_houses": overlays_1_in_2,
        "person2_planets_in_person1_houses": overlays_2_in_1,
    }


def _find_house(planet_lon, houses):
    """Determine which house a planet falls in given house cusps."""
    cusps = []
    for i in range(1, 13):
        key = f"House {i}"
        if key in houses:
            cusps.append(houses[key]["absolute_longitude"])

    if not cusps:
        return None

    for i in range(12):
        cusp_start = cusps[i]
        cusp_end = cusps[(i + 1) % 12]
        if cusp_start < cusp_end:
            if cusp_start <= planet_lon < cusp_end:
                return i + 1
        else:  # wraps around 0 Aries
            if planet_lon >= cusp_start or planet_lon < cusp_end:
                return i + 1
    return 1  # fallback


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Natal Chart Calculator")
    parser.add_argument("--date", required=True, help="Birth date YYYY-MM-DD")
    parser.add_argument("--time", required=True, help="Birth time HH:MM (24h local)")
    parser.add_argument("--lat", required=True, type=float, help="Birth latitude")
    parser.add_argument("--lon", required=True, type=float, help="Birth longitude")
    parser.add_argument("--houses", default="placidus",
                        choices=list(HOUSE_SYSTEMS.keys()),
                        help="House system (default: placidus)")
    parser.add_argument("--synastry", action="store_true",
                        help="Calculate synastry with a second person")
    parser.add_argument("--date2", help="Second person birth date YYYY-MM-DD")
    parser.add_argument("--time2", help="Second person birth time HH:MM")
    parser.add_argument("--lat2", type=float, help="Second person birth latitude")
    parser.add_argument("--lon2", type=float, help="Second person birth longitude")

    args = parser.parse_args()

    chart1 = calculate_chart(args.date, args.time, args.lat, args.lon, args.houses)

    if "error" in chart1:
        print(json.dumps(chart1, indent=2))
        sys.exit(1)

    output = {"person1": chart1}

    if args.synastry:
        if not all([args.date2, args.time2, args.lat2 is not None, args.lon2 is not None]):
            print(json.dumps({"error": "Synastry requires --date2, --time2, --lat2, --lon2"}))
            sys.exit(1)

        chart2 = calculate_chart(args.date2, args.time2, args.lat2, args.lon2, args.houses)
        if "error" in chart2:
            print(json.dumps(chart2, indent=2))
            sys.exit(1)

        output["person2"] = chart2
        output["synastry"] = calculate_synastry(chart1, chart2)

    json.dump(output, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
