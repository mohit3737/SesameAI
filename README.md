# SesameAI — Precision Smart Sesame Farming Platform

**SesameAI** is an AI-powered, location-based smart agriculture platform focused exclusively on **Sesame (*Sesamum indicum* / તલ)** cultivation. It helps farmers answer:

1. Is sesame cultivation suitable for my particular farmland?
2. What sesame yield (kg/ha) can I expect?
3. What total production (kg, quintals, tonnes) can I expect for my exact farm boundary area?

---

## Project Structure

```text
sesum/
├── app.py                      # Main Streamlit entrypoint
├── config.py                   # Centralized paths, env vars, color tokens & agronomy constants
├── requirements.txt            # Python dependencies
├── .env.example                # Environment variable template
├── .streamlit/config.toml        # Streamlit theme & server configuration
├── components/                 # Reusable UI styles, KPI cards, Folium maps, Plotly charts, sidebar
├── pages/                      # 10 modular SesameAI pages (Dashboard, Map, Soil, Weather, etc.)
├── services/                   # GPS, Nominatim, SoilGrids, Open-Meteo, NASA POWER, SQLite/PostgreSQL
├── ml/                         # Feature config, preprocessing, training, evaluation, inference
├── models/                     # Saved .joblib models & model_metadata.json
├── database/                   # SQL schema & SQLite initializer
├── utils/                      # Validators, geodesic area & production math, demo data
└── tests/                      # Pytest automated test suite
```

## Quick Start (Local)

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Train demonstration ML models (if `models/*.joblib` are not present):**
   ```bash
   python -m ml.train_models --max-rows 80000
   ```
3. **Run tests:**
   ```bash
   pytest -v
   ```
4. **Launch Streamlit:**
   ```bash
   streamlit run app.py
   ```

## External API Integrations & Data Transparency

- **Browser Geolocation API:** Requests device GPS permission only when the farmer clicks *Get My Current Location*.
- **OpenStreetMap Nominatim:** Reverse geocoding (state, district, taluka) and place search.
- **Open-Meteo Forecast API:** Live current weather, 7/14-day forecasts, ET₀, VPD, and modelled root-zone soil moisture/temperature.
- **ISRIC SoilGrids v2.0:** 250m gridded soil estimates (`Modelled Estimate`), paired with manual Farmer Soil Health Card overrides (`Farmer Entered`).
- **NASA POWER Agroclimatology:** Multi-year historical seasonal climate normals (`Historical Data`).

Every displayed metric carries an explicit provenance badge (`Live API Data`, `Historical Data`, `Modelled Estimate`, `Farmer Entered`, `Synthetic Demo Data`, or `Unavailable`).

## Cloud Deployment (Streamlit Community Cloud)

1. Push the repository to GitHub (`.gitignore` excludes `.env`, `*.db`, and large raw CSVs while keeping `models/*.joblib`).
2. Create a new app on [Streamlit Community Cloud](https://share.streamlit.io/) pointing to `app.py`.
3. Optionally configure `DATABASE_URL` (PostgreSQL) in **App Settings → Secrets**; if omitted, SesameAI uses local SQLite automatically.
