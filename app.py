"""
Flask backend for the Military Flight Tracker.

- Serves the single-page Leaflet frontend from templates/index.html
- Provides JSON API endpoints for current and historical flight data
- Runs a background scheduler to query OpenSky every 15 minutes
"""

from flask import Flask, jsonify, render_template
from apscheduler.schedulers.background import BackgroundScheduler
import atexit
from datetime import datetime
from gplane_1 import (
    get_military_flights,
    get_historical_flights,
    init_db,
    MILITARY_FILTERS,
)

app = Flask(__name__)

# ── In-memory cache of the latest fetch ──────────────────────────────
_current_flights: list = []
_last_updated: str = "never"


def _refresh():
    """Background job: fetch flights, store in DB, update cache."""
    global _current_flights, _last_updated
    ts = datetime.utcnow().strftime("%H:%M:%S")
    print(f"[{ts}] ⏳ Scheduled fetch starting …")
    try:
        _current_flights = get_military_flights()
        _last_updated = datetime.utcnow().isoformat() + "Z"
        print(f"[{ts}] ✅ Fetch complete – {len(_current_flights)} flights cached.")
    except Exception as exc:
        print(f"[{ts}] ❌ Fetch error: {exc}")


# ── Scheduler (every 15 min) ─────────────────────────────────────────
scheduler = BackgroundScheduler()
scheduler.add_job(func=_refresh, trigger="interval", minutes=15)
scheduler.start()
atexit.register(lambda: scheduler.shutdown())

# Run once at startup so the first request has data
init_db()
_refresh()


# ── Routes ────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/flights")
def api_flights():
    """Return current military flights + metadata."""
    return jsonify({
        "updated": _last_updated,
        "count": len(_current_flights),
        "flights": _current_flights,
    })


@app.route("/api/history")
def api_history():
    """Return historical positions grouped by ICAO-24 (last 24 h)."""
    history = get_historical_flights()
    return jsonify(history)


@app.route("/api/countries")
def api_countries():
    """Return the list of tracked countries with their display colours."""
    countries = {
        name: {"color": cfg["color"], "label": cfg["label"]}
        for name, cfg in MILITARY_FILTERS.items()
    }
    return jsonify(countries)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
