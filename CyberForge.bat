@echo off
cd /d "%~dp0"
title CYBER-FORGE server
start "" /min cmd /c "python -m streamlit run ui\app_new.py --server.headless true --server.port 8501 --browser.gatherUsageStats false"
timeout /t 6 /nobreak >nul
start "" msedge --app=http://localhost:8501 --window-size=1400,900