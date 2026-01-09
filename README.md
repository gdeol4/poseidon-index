# Poseidon Index

A complete metadata warehouse and viewer for the Poseidon framework's public archives.

## Overview

Poseidon Index provides:

- **Data Ingestion**: Pulls metadata from Poseidon's public archives (community-archive, minotaur-archive, aadr-archive)
- **Warehouse**: Stores data in DuckDB with full provenance tracking
- **Exports**: Publishes clean Parquet tables for downstream use
- **Web UI**: Flask + HTMX interface for browsing and syncing

## Quick Start

### Prerequisites

- Python 3.9+
- pip

### Installation

```powershell
# Install dependencies
pip install -r requirements.txt
```

### Running the Application

```powershell
# Start the Flask web server
python app.py
```

The application will be available at: http://localhost:5000

### First Sync

1. Open http://localhost:5000 in your browser
2. Select an archive (or "All Archives")
3. Choose sync type (recommend "All" for first run)
4. Click "Start Sync"
5. Watch progress in real-time

## Project Structure

```
poseidon-index/
├── app.py                  # Flask web application
├── sync.py                 # Sync orchestration
├── requirements.txt        # Python dependencies
├── utils/                  # Core utilities
│   ├── config.py          # Configuration (URLs, paths, settings)
│   ├── poseidon_api.py    # HTTP client for Poseidon server
│   ├── snapshots.py       # Raw JSON snapshot storage
│   ├── normalize.py       # Schema normalization
│   ├── warehouse.py       # DuckDB operations
│   ├── export.py          # Parquet export
│   ├── jobs.py            # Job tracking
│   └── validate.py        # Data validation
├── templates/             # HTML templates
│   ├── base.html
│   ├── index.html         # Dashboard
│   ├── packages.html      # Package browser
│   └── individuals.html   # Individual browser
└── data/                  # Data directory (created on first run)
    ├── warehouse.duckdb   # DuckDB warehouse
    ├── snapshots/         # Raw API responses
    │   └── YYYYMMDD_HHMMSS/
    │       └── {archive}/
    │           ├── packages.json
    │           ├── individuals.json
    │           └── groups.json
    └── parquet/           # Exported Parquet files
        ├── packages.parquet
        ├── individuals.parquet
        └── groups.parquet
```

## Data Flow

1. **Fetch**: HTTP requests to Poseidon server API (`/packages`, `/individuals`, `/groups`)
2. **Snapshot**: Raw JSON responses saved to `data/snapshots/{timestamp}/`
3. **Normalize**: 
   - Add standard columns (archive, snapshot_at, source_endpoint)
   - Type coercion and missing value standardization
   - Keep raw_json for forward compatibility
4. **Validate**: Check required fields (Poseidon_ID, Group_Name, Genetic_Sex)
5. **Load**: Upsert into DuckDB warehouse
6. **Export**: Export to Parquet files (optionally partitioned)

## DuckDB Schema

### packages table
- Core: archive, package_name, package_version
- Metadata: description, nr_individuals, last_modified
- Tracking: snapshot_at, source_endpoint, raw_json

### individuals table
- Core: poseidon_id, group_names, genetic_sex
- Location: country, site, latitude, longitude
- Dating: date_type, date_bc_ad_median, date_c14_*
- Genetics: mt_haplogroup, y_haplogroup, nr_snps, coverage_on_target_snps
- Quality: endogenous, damage, contamination
- Tracking: archive, package_name, snapshot_at, raw_json

### groups table
- Core: group_name
- Metadata: nr_individuals
- Tracking: archive, package_name, snapshot_at

### sync_runs table
- Provenance: run_id, run_type, started_at, completed_at
- Results: packages_count, individuals_count, groups_count
- Validation: validation_report (JSON)
- Errors: error_message, warnings

## API Endpoints

### Dashboard
- `GET /` - Dashboard UI
- `GET /api/dashboard` - Dashboard data (stats, recent syncs)

### Sync
- `POST /api/sync` - Start sync job
- `GET /api/sync/status/<job_id>` - Get job status
- `GET /api/sync/logs/<job_id>` - Get job logs

### Packages
- `GET /packages` - Package browser UI
- `GET /api/packages?archive=&limit=&offset=` - List packages

### Individuals
- `GET /individuals` - Individual browser UI
- `GET /api/individuals?archive=&package=&limit=&offset=` - List individuals

## Configuration

Edit `utils/config.py` to customize:

- `POSEIDON_SERVER_URL`: Base URL for Poseidon server
- `ARCHIVES`: List of archives to sync
- `REQUEST_TIMEOUT`: HTTP timeout
- `DUCKDB_THREADS`: DuckDB parallelism
- `ADDITIONAL_JANNO_COLUMNS`: Columns to fetch from individuals endpoint

## Step 1 Acceptance Criteria

✅ **DuckDB Warehouse** (`data/warehouse.duckdb`)
- ✅ packages, individuals, groups, sync_runs tables

✅ **Parquet Exports** (`data/parquet/`)
- ✅ packages.parquet, individuals.parquet, groups.parquet
- ✅ Optional partitioning by archive

✅ **Flask UI**
- ✅ Archive selector
- ✅ "Sync now" buttons
- ✅ Live progress (polling)
- ✅ Browse packages and preview individuals

✅ **Can answer from UI:**
- ✅ How many packages per archive?
- ✅ How many individuals per archive?
- ✅ Which packages have missing core janno identifiers?
- ✅ When was last successful sync?

## Tech Stack

- **Backend**: Python, Flask
- **Database**: DuckDB
- **Data**: Pandas, PyArrow
- **Frontend**: HTMX, Alpine.js, Pico CSS
- **HTTP**: requests

## Poseidon Resources

- **Main Site**: https://www.poseidon-adna.org
- **Server**: https://server.poseidon-adna.org
- **API Docs**: https://www.poseidon-adna.org/#/web_api
- **Archives**: 
  - community-archive (per-paper packages)
  - minotaur-archive (reprocessed data)
  - aadr-archive (AADR dataset)

## License

MIT

## Contributing

This is Step 1 of the Poseidon Index project. Future steps will add:
- Static site generation for Netlify
- DuckDB-WASM in-browser querying
- Advanced filtering and visualizations
