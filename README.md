# Military Flight Tracker

This project is a small Flask web application that displays military aircraft
positions on an interactive Leaflet map. It retrieves live aircraft state
vectors from the [OpenSky Network](https://opensky-network.org/) and identifies
military aircraft using a combination of country and callsign-prefix filters.

The application:

- refreshes live OpenSky data every 15 minutes;
- stores positions in SQLite for up to 24 hours of history;
- supports country filtering and 24-hour flight-path display;
- exposes live, historical, and country-filter data as JSON endpoints;
- provides a responsive single-page interface built with Flask and Leaflet.

## Requirements

### Docker (recommended)

- Docker Engine or Docker Desktop
- Docker Compose
- Internet access for OpenSky, map tiles, Leaflet, and Font Awesome

### Local Python

- Python 3.12 or newer
- `pip`
- Internet access

Python dependencies are listed in `requirements.txt`:

- Flask 3.1
- Requests 2.32
- APScheduler 3.10

## Run with Docker Compose

From the repository directory:

```bash
docker compose up --build
```

Open <http://localhost:5001>. Docker Compose publishes container port `5000`
on host port `5001`.

Stop the application with:

```bash
docker compose down
```

Flight history is kept in a Docker volume named `flight-data`, so it remains
available across container restarts. To remove the application and its stored
history:

```bash
docker compose down -v
```

## Run locally

From the repository directory, create and activate a virtual environment:

```bash
python -m venv .venv
```

On Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python app.py
```

On Linux or macOS:

```bash
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python app.py
```

Open <http://localhost:5000>.

> [!NOTE]
> The current database configuration is designed for the Docker layout:
> SQLite is stored in `/app/data/flight_data.db`. On local runs, Python is
> attempting to use the platform equivalent of `/app/data`; Docker is therefore
> the supported and predictable setup.

## API endpoints

| Endpoint | Description |
| --- | --- |
| `GET /` | Web interface |
| `GET /api/flights` | Latest identified flights and last-refresh timestamp |
| `GET /api/history` | Flight positions from the last 24 hours, grouped by ICAO-24 |
| `GET /api/countries` | Countries, labels, and map colors used by the filters |

## Data and behavior

- Live data comes from the anonymous OpenSky states endpoint.
- Refreshes happen once at startup and then every 15 minutes.
- Data is identified as military only when both the origin country and a known
  callsign prefix match.
- Records older than 25 hours are purged; historical API results cover the
  latest 24 hours.
- Detection is heuristic rather than definitive; callsign and country metadata
  can be incomplete or incorrect.

This tool is intended for informational and educational use. Its data is not
independent verification of operational or military activity.
