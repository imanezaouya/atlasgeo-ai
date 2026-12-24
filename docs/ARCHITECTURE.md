# Architecture and verification
The dashboard uses local HTML/CSS/JS and Canvas. The API runs on loopback only. CSV source observations are kept intact; approvals are applied as an in-memory overlay, and entity decisions are stored locally in SQLite. The clustering engine compares three density-based algorithms using a single deduplicated Haversine distance matrix; no model trains on missing or candidate-only coordinates.

## Local verification
12 unit tests passed with the scientific dependencies in the build environment. The 45-configuration comparison is also exercised in the test suite. GitHub Actions is configured for Python 3.11 and 3.12; results depend on running it after the repository is pushed. The screenshot script can be used to capture real dashboard and GeoAI lab views. No screenshots have been fabricated.
