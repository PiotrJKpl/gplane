"""
Military Flight Tracker — Core Module (OpenSky Network)

Fetches live ADS-B data, identifies military aircraft by callsign prefix
and ICAO-24 hex ranges, persists positions in SQLite, and exposes helpers
that the Flask app consumes.
"""

import requests
import sqlite3
import threading
from datetime import datetime, timedelta

# ──────────────────────────────────────────────────────────────────────
# MILITARY IDENTIFICATION
# ──────────────────────────────────────────────────────────────────────

# Callsign prefixes known to be used by each country's military.
# The origin_country field from OpenSky must also match.
MILITARY_FILTERS = {
    "Poland": {
        "prefixes": ["PLF"],
        "color": "#e6194b",              # red
        "label": "Polish Military",
    },
    "United States": {
        "prefixes": [
            "RCH", "IRON", "DUKE", "JAKE", "EVAC", "DOOM", "EPIC",
            "FORD", "NAVY", "MC", "PAT", "SAM", "CASA", "ORDER",
            "SNTRY", "TOPCT", "HAVOC", "VIPER", "COBRA", "WOLF",
            "HAWKS", "RAIDR", "SKULL", "TABOO",
        ],
        "color": "#4363d8",              # blue
        "label": "US Military",
    },
    "Russia": {
        "prefixes": ["RF", "RFF", "RSD", "RSY"],
        "color": "#800000",              # maroon
        "label": "Russian Military",
    },
    "United Kingdom": {
        "prefixes": ["RRR", "ASCOT", "RAFR"],
        "color": "#f58231",              # orange
        "label": "UK Military",
    },
    "France": {
        "prefixes": ["FAF", "CTM", "COTAM", "FNY", "FRAF"],
        "color": "#911eb4",              # purple
        "label": "French Military",
    },
    "Germany": {
        "prefixes": ["GAF", "DCN"],
        "color": "#42d4f4",              # cyan
        "label": "German Military",
    },
    "Turkey": {
        "prefixes": ["TUAF", "THK", "TRK"],
        "color": "#f032e6",              # magenta
        "label": "Turkish Military",
    },
    "Italy": {
        "prefixes": ["IAM", "ITAF"],
        "color": "#3cb44b",             # green
        "label": "Italian Military",
    },
    "Canada": {
        "prefixes": ["CFC", "CANF"],
        "color": "#ffe119",             # yellow
        "label": "Canadian Military",
    },
    "Australia": {
        "prefixes": ["ASY", "AUSY"],
        "color": "#469990",             # teal
        "label": "Australian Military",
    },
    "Israel": {
        "prefixes": ["IAF", "ISAF"],
        "color": "#dcbeff",             # lavender
        "label": "Israeli Military",
    },
    "India": {
        "prefixes": ["IFC", "INAF"],
        "color": "#9A6324",             # brown
        "label": "Indian Military",
    },
    "Japan": {
        "prefixes": ["JASDF", "JMSDF"],
        "color": "#aaffc3",             # mint
        "label": "Japanese Military",
    },
    "South Korea": {
        "prefixes": ["KAF"],
        "color": "#000075",             # navy
        "label": "South Korean Military",
    },
    "NATO": {
        "prefixes": ["NATO", "MMF"],
        "color": "#a9a9a9",             # grey
        "label": "NATO",
    },
    "Sweden": {
        "prefixes": ["SVF", "SWF"],
        "color": "#ffd8b1",             # apricot
        "label": "Swedish Military",
    },
    "Norway": {
        "prefixes": ["NOW", "NRAF"],
        "color": "#000000",             # black
        "label": "Norwegian Military",
    },
    "Spain": {
        "prefixes": ["AME", "SPAF"],
        "color": "#fabebe",             # pink
        "label": "Spanish Military",
    },
    "Netherlands": {
        "prefixes": ["NAF", "RNLAF"],
        "color": "#e6beff",             # light purple
        "label": "Dutch Military",
    },
    "Ukraine": {
        "prefixes": ["UKM", "UKRF"],
        "color": "#fffac8",             # beige
        "label": "Ukrainian Military",
    },
    "Saudi Arabia": {
        "prefixes": ["SVA", "RSAF", "HZ"],
        "color": "#2e7d32",             # dark green
        "label": "Saudi Military",
    },
    "United Arab Emirates": {
        "prefixes": ["UAF", "UAEAF"],
        "color": "#c62828",             # dark red
        "label": "UAE Military",
    },
    "Egypt": {
        "prefixes": ["EGF", "EGAF"],
        "color": "#ff8f00",             # amber
        "label": "Egyptian Military",
    },
    "Iran": {
        "prefixes": ["IRI", "IRIAF"],
        "color": "#4e342e",             # dark brown
        "label": "Iranian Military",
    },
    "Iraq": {
        "prefixes": ["YI", "IQAF"],
        "color": "#bf360c",             # deep orange
        "label": "Iraqi Military",
    },
    "Jordan": {
        "prefixes": ["RJA", "RJAF"],
        "color": "#1b5e20",             # forest green
        "label": "Jordanian Military",
    },
    "Qatar": {
        "prefixes": ["QAF", "QQAF"],
        "color": "#6a1b9a",             # deep purple
        "label": "Qatari Military",
    },
    "Oman": {
        "prefixes": ["OMN", "RAFO"],
        "color": "#00695c",             # dark teal
        "label": "Omani Military",
    },
    "Kuwait": {
        "prefixes": ["KAC", "KAF"],
        "color": "#0277bd",             # light blue
        "label": "Kuwaiti Military",
    },
    "Bahrain": {
        "prefixes": ["BAH", "RBAF"],
        "color": "#ad1457",             # dark pink
        "label": "Bahraini Military",
    },
}

# Aircraft type hints (best-effort mapping from callsign prefix)
AIRCRAFT_TYPE_HINTS = {
    "PLF": "Military (PL)", "RCH": "C-17/C-5 Transport", "EVAC": "C-130/C-17 Medevac",
    "IRON": "Fighter", "DOOM": "Fighter", "EPIC": "Fighter",
    "DUKE": "Army Aviation", "JAKE": "Navy Fighter", "FORD": "Navy Aviation",
    "NAVY": "Navy Aircraft", "MC": "Marine Corps", "PAT": "VIP Transport",
    "SAM": "VC-25/C-32 VIP", "CASA": "C-130 SOUTHCOM", "ORDER": "E-8 JSTARS",
    "SNTRY": "E-3 AWACS", "RF": "Military (RU)", "RFF": "Military (RU)",
    "RSD": "Il-96/Tu-214 VIP", "RSY": "State Transport (RU)",
    "RRR": "RAF Transport", "ASCOT": "RAF VIP/Transport",
    "FAF": "Military (FR)", "GAF": "Military (DE)",
    "IAM": "Military (IT)", "NATO": "NATO AWACS/Transport",
    "SVA": "Military (SA)", "RSAF": "F-15/Typhoon (SA)", "HZ": "Military (SA)",
    "UAF": "Military (UAE)", "UAEAF": "F-16/Mirage (UAE)",
    "EGF": "Military (EG)", "EGAF": "F-16/Rafale (EG)",
    "IRI": "Military (IR)", "IRIAF": "F-14/Su-24 (IR)",
    "YI": "Military (IQ)", "IQAF": "F-16 (IQ)",
    "RJA": "Military (JO)", "RJAF": "F-16 (JO)",
    "QAF": "Military (QA)", "QQAF": "Rafale/Typhoon (QA)",
    "OMN": "Military (OM)", "RAFO": "Typhoon/F-16 (OM)",
    "KAC": "Military (KW)", "BAH": "Military (BH)", "RBAF": "F-16 (BH)",
}


def guess_aircraft_type(callsign: str) -> str:
    upper = callsign.upper()
    for prefix in sorted(AIRCRAFT_TYPE_HINTS, key=len, reverse=True):
        if upper.startswith(prefix):
            return AIRCRAFT_TYPE_HINTS[prefix]
    return "Unknown"


# ──────────────────────────────────────────────────────────────────────
# DATABASE
# ──────────────────────────────────────────────────────────────────────

DB_FILE = "/app/data/flight_data.db"
_db_lock = threading.Lock()


def _get_conn():
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    import os
    os.makedirs("/app/data", exist_ok=True)
    with _db_lock:
        conn = _get_conn()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS flight_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                icao24 TEXT NOT NULL,
                callsign TEXT,
                lat REAL, lon REAL,
                altitude REAL, velocity REAL, heading REAL,
                country TEXT DEFAULT '',
                aircraft_type TEXT DEFAULT 'Unknown'
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_ts ON flight_history(timestamp)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_icao ON flight_history(icao24)
        """)
        conn.commit()
        conn.close()


def purge_old_data(hours: int = 25):
    """Delete records older than *hours* to keep DB small."""
    cutoff = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
    with _db_lock:
        conn = _get_conn()
        conn.execute("DELETE FROM flight_history WHERE timestamp < ?", (cutoff,))
        conn.commit()
        conn.close()


def save_flights_to_db(flights: list):
    if not flights:
        return
    now = datetime.utcnow().isoformat()
    rows = [
        (now, f["icao24"], f["callsign"], f["lat"], f["lon"],
         f["altitude"], f["velocity"], f.get("heading", 0),
         f.get("country", ""), f.get("aircraft_type", "Unknown"))
        for f in flights
    ]
    with _db_lock:
        conn = _get_conn()
        conn.executemany("""
            INSERT INTO flight_history
                (timestamp, icao24, callsign, lat, lon, altitude, velocity, heading, country, aircraft_type)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, rows)
        conn.commit()
        conn.close()


def get_historical_flights() -> dict:
    """Return {icao24: [{timestamp, callsign, lat, lon, …}, …]} for last 24 h."""
    cutoff = (datetime.utcnow() - timedelta(hours=24)).isoformat()
    with _db_lock:
        conn = _get_conn()
        cur = conn.execute("""
            SELECT timestamp, icao24, callsign, lat, lon, altitude, velocity, heading, country, aircraft_type
            FROM flight_history WHERE timestamp >= ? ORDER BY timestamp ASC
        """, (cutoff,))
        rows = cur.fetchall()
        conn.close()

    history: dict[str, list] = {}
    for r in rows:
        entry = {
            "timestamp": r[0], "icao24": r[1], "callsign": r[2],
            "lat": r[3], "lon": r[4], "altitude": r[5],
            "velocity": r[6], "heading": r[7],
            "country": r[8], "aircraft_type": r[9],
        }
        history.setdefault(r[1], []).append(entry)
    return history


# ──────────────────────────────────────────────────────────────────────
# OPENSKY FETCH + MILITARY FILTER
# ──────────────────────────────────────────────────────────────────────

OPENSKY_URL = "https://opensky-network.org/api/states/all"


def get_military_flights() -> list[dict]:
    """
    Fetch all state vectors from OpenSky (anonymous) and return only those
    matching known military callsign prefixes + origin country.
    """
    ts = datetime.utcnow().strftime("%H:%M:%S")
    print(f"[{ts}] 📡 Fetching from OpenSky Network …")

    try:
        resp = requests.get(OPENSKY_URL, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        print(f"[{ts}] ❌ OpenSky error: {exc}")
        return []

    states = data.get("states") or []
    if not states:
        print(f"[{ts}] ⚠️ No states received.")
        return []

    results = []
    for s in states:
        callsign = (s[1] or "").strip()
        origin   = s[2] or ""
        lon, lat = s[5], s[6]
        if not (lon and lat):
            continue

        matched = None
        for country, cfg in MILITARY_FILTERS.items():
            if origin == country:
                for pfx in cfg["prefixes"]:
                    if callsign.upper().startswith(pfx):
                        matched = country
                        break
            if matched:
                break
        if not matched:
            continue

        cfg = MILITARY_FILTERS[matched]
        results.append({
            "callsign": callsign,
            "icao24": s[0],
            "lat": lat,
            "lon": lon,
            "altitude": s[7] or 0,
            "velocity": s[9] or 0,
            "heading": s[10] or 0,
            "country": matched,
            "aircraft_type": guess_aircraft_type(callsign),
            "color": cfg["color"],
            "label": cfg["label"],
        })

    # Console summary
    if results:
        counts = {}
        for f in results:
            counts[f["country"]] = counts.get(f["country"], 0) + 1
        summary = ", ".join(f"{c}: {n}" for c, n in sorted(counts.items()))
        print(f"[{ts}] ✈️  {len(results)} military flights ({summary})")
    else:
        print(f"[{ts}] ℹ️  No military flights found this cycle.")

    # Persist & housekeeping
    save_flights_to_db(results)
    purge_old_data()

    return results