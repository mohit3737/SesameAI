# SesameAI Data Directory

- `original/sesame_only_extracted.csv`: Historical state-level Indian sesame area, production, and yield records (1997+). Macro-level reference only — not farm-level GPS ground truth.
- `syntethic/x/SesameAI_400K_Enhanced_Model_Dataset.csv`: 400,000-row synthetic pre-sowing sesame scenario dataset (`SesameAI_Location_v2`) used for pipeline development, temporal split validation, and demonstration model training.
- `syntethic/x/SesameAI_400K_Enhanced_Data_Dictionary.csv`: Column definitions, units, and roles.
- `syntethic/x/SesameAI_Training_Config.json`: Recommended features, exclusions, and temporal split specification (`train`: 2000–2018, `validation`: 2019–2021, `test`: 2022–2025).
