# ResQ — Streamlit Demo (Proof-of-Concept)
This repository contains a Streamlit-based demo of **ResQ**, a Smart Tourist Safety & Incident Response system.
The demo simulates location-based hazard analysis, recent seismic events, flood probability estimation (via Open-Meteo),
and an SOS/panic flow that produces a simulated blockchain evidence hash.

## What's included
- `app.py` — Main Streamlit app. Run with `streamlit run app.py`.
- `utils.py` — Helper functions to geocode, query public APIs (ipapi, Nominatim, USGS, Open-Meteo) and generate synthetic hazards.
- `requirements.txt` — Python dependencies.
- `README.md` — This file.

## Setup (local)
1. Create a Python venv:
   ```
   python -m venv venv
   source venv/bin/activate   # macOS / Linux
   venv\Scripts\activate    # Windows
   ```
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Run the app:
   ```
   streamlit run app.py
   ```

## Notes & Limitations
- This is a PoC/demo. Authentication, persistent storage, and real responder integrations are simulated.
- The app attempts to use public, free APIs (ipapi.co, Nominatim OSM, USGS, Open-Meteo). These are free but rate-limited; if API calls fail the demo falls back to simulated data.
- The blockchain TX shown is a simulated SHA-256 hash, not a real chain transaction.
- To improve realism, run controlled field tests and replace simulation components with real data sources.

## How it maps to ResQ design
- Location ingestion → `app.py` streaming simulation
- Hazard heatmap → pydeck HeatmapLayer from generated clusters
- Seismic feed → USGS events
- Flood probability → Open-Meteo precipitation heuristic
- Panic → simulated blockchain hash + dispatch ETA

## Contact
ResQ Team: J Eshwar, Dishu Mahajan, Ayush Thakur, Vaishnavi Soni, Sidharth P Nair, Zian Rajeshkumar Surani
