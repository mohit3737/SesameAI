-- SesameAI Relational Database Schema
-- Compatible with SQLite (local fallback) and PostgreSQL (cloud deployment)

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    phone TEXT,
    role TEXT NOT NULL CHECK (role IN ('admin', 'farmer')),
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    preferred_lang TEXT DEFAULT 'gu',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_user_id INTEGER,
    actor_username TEXT,
    action TEXT NOT NULL,
    target_type TEXT,
    target_id TEXT,
    details TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (actor_user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS farmers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_name TEXT,
    phone TEXT,
    preferred_unit TEXT DEFAULT 'hectares',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS farms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    farmer_id INTEGER,
    farm_name TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    gps_accuracy_m REAL,
    location_source TEXT NOT NULL,
    state TEXT,
    district TEXT,
    taluka TEXT,
    area_sqm REAL,
    area_ha REAL,
    area_acres REAL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (farmer_id) REFERENCES farmers(id)
);

CREATE TABLE IF NOT EXISTS farm_boundaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    farm_id INTEGER NOT NULL,
    geojson TEXT NOT NULL,
    area_sqm REAL NOT NULL,
    area_ha REAL NOT NULL,
    area_acres REAL NOT NULL,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (farm_id) REFERENCES farms(id)
);

CREATE TABLE IF NOT EXISTS soil_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    farm_id INTEGER,
    data_source TEXT NOT NULL,
    data_status TEXT NOT NULL,
    soil_ph REAL,
    soil_ec_ds_m REAL,
    organic_carbon_pct REAL,
    available_n_kg_ha REAL,
    available_p_kg_ha REAL,
    available_k_kg_ha REAL,
    sulphur_mg_kg REAL,
    zinc_mg_kg REAL,
    boron_mg_kg REAL,
    clay_pct REAL,
    sand_pct REAL,
    silt_pct REAL,
    texture_class TEXT,
    bulk_density_g_cm3 REAL,
    cec_cmol_kg REAL,
    water_holding_capacity_mm_m REAL,
    drainage_class TEXT,
    retrieved_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (farm_id) REFERENCES farms(id)
);

CREATE TABLE IF NOT EXISTS weather_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    farm_id INTEGER,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    data_source TEXT NOT NULL,
    temperature_c REAL,
    min_temp_c REAL,
    max_temp_c REAL,
    relative_humidity_pct REAL,
    rainfall_mm REAL,
    wind_speed_m_s REAL,
    solar_radiation_mj REAL,
    eto_mm_day REAL,
    observed_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (farm_id) REFERENCES farms(id)
);

CREATE TABLE IF NOT EXISTS soil_moisture_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    farm_id INTEGER,
    data_source TEXT NOT NULL,
    data_status TEXT NOT NULL,
    moisture_0_10_pct REAL,
    moisture_10_30_pct REAL,
    moisture_30_60_pct REAL,
    moisture_60_100_pct REAL,
    soil_temp_5cm_c REAL,
    soil_temp_20cm_c REAL,
    recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (farm_id) REFERENCES farms(id)
);

CREATE TABLE IF NOT EXISTS farming_inputs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    farm_id INTEGER,
    season TEXT,
    sesame_variety TEXT,
    planned_sowing_date TEXT,
    irrigation_type TEXT,
    irrigation_events INTEGER,
    seed_rate_kg_ha REAL,
    nitrogen_applied_kg_ha REAL,
    phosphorus_applied_kg_ha REAL,
    potassium_applied_kg_ha REAL,
    previous_crop TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (farm_id) REFERENCES farms(id)
);

CREATE TABLE IF NOT EXISTS prediction_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    farm_id INTEGER,
    farm_name TEXT,
    latitude REAL,
    longitude REAL,
    state TEXT,
    district TEXT,
    area_ha REAL,
    prediction_stage TEXT NOT NULL,
    season TEXT,
    sesame_variety TEXT,
    suitability_class TEXT NOT NULL,
    suitability_confidence REAL,
    predicted_yield_kg_ha REAL NOT NULL,
    yield_lower_kg_ha REAL,
    yield_upper_kg_ha REAL,
    predicted_production_kg REAL NOT NULL,
    weather_risk_level TEXT NOT NULL,
    model_version TEXT NOT NULL,
    is_demo_data INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (farm_id) REFERENCES farms(id)
);

CREATE TABLE IF NOT EXISTS model_metadata (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name TEXT NOT NULL,
    model_type TEXT NOT NULL,
    model_version TEXT NOT NULL,
    dataset_name TEXT NOT NULL,
    is_synthetic_training INTEGER DEFAULT 1,
    metrics_json TEXT,
    trained_at TEXT DEFAULT CURRENT_TIMESTAMP
);
