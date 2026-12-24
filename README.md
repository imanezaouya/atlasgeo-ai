# AtlasGeo AI · Geospatial machine learning

**A Moroccan real-estate research prototype for evidence-led spatial clustering.**

AtlasGeo AI turns a source-level register into an interactive geographic research dashboard. It compares DBSCAN, OPTICS and HDBSCAN using great-circle distances, reports both silhouette and noise ratio, and keeps geocoding and potential entity matches reviewable.

**Public demo:** the included 170 observations and 114 coordinates are entirely fictional. They are generated deterministically, are not real offices, and are explicitly labelled in the application. The original research dataset is excluded because republication rights are unconfirmed. The historical results below refer to that separate private snapshot, not the demo.

## Architecture

```mermaid
flowchart LR
  A[Browser dashboard] <-->|HTTP JSON / CSV| B[Python local API]
  B --> C[GeoAI model]
  B --> D[Evidence review]
  C --> E[Haversine distance matrix]
  E --> F[DBSCAN / OPTICS / HDBSCAN]
  D --> G[CSV register and geocoding queue]
  D --> H[SQLite decisions]
  F --> B
```

## What you can explore

- Search and filter the source-level register by city, name and provenance; export CSV.
- Explore spatial clusters on a native Canvas map with an optional attributed OSM background.
- Compare 15 parameter configurations per algorithm (45 total); select Pareto compromises rather than optimize silhouette alone.
- Review geocoding evidence and potential duplicate profiles without silently merging records.
- REST-style JSON endpoints, zero external API keys, local-only server.

![Demo model comparison, generated from synthetic data](docs/demo-comparison.png)

## Run locally (Python 3.11 or 3.12)

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

Visit **http://127.0.0.1:8765/**. On Windows, you can also use SETUP_ATLASGEO.bat and START_ATLASGEO.bat. Stop with Ctrl+C. Pure-Python DBSCAN is available if scikit-learn is missing; the complete comparison needs the scientific dependencies.

The three demo CSV files are already included and can be regenerated via `python tools/generate_demo.py`.

### Use your own authorized dataset

See [data/README.md](data/README.md). Set `ATLASGEO_DATA_DIR` to an absolute path outside this repository containing the three compatible CSVs. Do not commit private exports, personal contact details, credentials, or SQLite review state. Real-world geocodes must be documented at office level; do not substitute city centroids for missing coordinates.

## Historical research benchmark (private snapshot, 24 Dec 2026)

The research snapshot contains 2,022 source observations, 50 reported cities and 92 unique documented GPS positions (4.55% dataset coverage). It is neither a business census nor a field-verified set; most positions come from OSM. The numbers below are exploratory, based on the same 92 positions across algorithms. The private rows are not distributed here, so this benchmark cannot be independently reproduced using the demo.

| Model (default parameters) | Clusters | Clustered | Noise | Silhouette |
| --- | ---: | ---: | ---: | ---: |
| DBSCAN, eps=1 km, min_samples=4 | 4 | 46.74% | 53.26% | 0.992 |
| OPTICS, xi=.05, min_samples=4, min_cluster_size=5 | 9 | 77.17% | 22.83% | 0.769 |
| HDBSCAN, min_samples=4, min_cluster_size=5 | 9 | 92.39% | 7.61% | 0.754 |

Silhouette excludes noise and is undefined for invalid partitions. Clustered and noise percentages refer to all usable unique GPS positions; dataset coverage is separate. Higher coverage is not necessarily better if large clusters are geographically misleading. These metrics are not supervised prediction accuracy.

## API and quality

| Endpoint | Purpose |
| --- | --- |
| GET /api/overview | Coverage, provenance, mode and queue |
| GET /api/records | Filtered and paginated register |
| GET /api/clusters | Cluster labels and metrics |
| GET /api/experiments?algorithm=all | Comparative parameter grid |
| GET /api/geocoding | Geocoding queue |
| GET /api/review / POST /api/review | Local entity-review decisions |

```bash
python -m unittest discover -s tests -v
```

Automated tests cover demo provenance, geocoding validation, candidate-only imports, algorithms, metrics and the full grid. A GitHub Actions workflow is included. Public demo tests passed locally; CI execution is pending the first push. Browser rendering and the Windows setup were not verified in the build environment. A screenshot-capture script is included in tools/; run it on a machine with Chromium/Playwright installed to capture actual UI screenshots.

## Documentation

- [Technical report (French, aggregate historical results)](docs/AtlasGeo_AI_Technical_Report.pdf)
- [Data schema and safe import](data/README.md)
- [Architecture and testing notes](docs/ARCHITECTURE.md)

## Scope and roadmap

Expand documented, authorized addresses (target 500–800), review matches, test stability, and validate geographic bias. This prototype does not predict prices or verify legal status. It is designed for local research, not an authenticated production service. The source code is provided as an academic portfolio; reuse rights for external sources and map tiles remain separate.

### Capture dashboard screenshots

With the local server running in another terminal:

```bash
python -m pip install playwright
python -m playwright install chromium
python tools/capture_screenshots.py
```

Review screenshots/dashboard.png and screenshots/geoai-lab.png; only publish images of the synthetic demo. To add reviewed screenshots to the README, move them into docs/ and reference their relative paths.
