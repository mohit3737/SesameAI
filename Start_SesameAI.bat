@echo off
title SesameAI Server
cd /d "%~dp0"
echo Starting SesameAI... Please wait a few seconds.
start "" "http://localhost:8501"
streamlit run app.py --server.port 8501 --server.headless true
pause
