@echo off
echo Starting AI Voice Agent at http://localhost:8000
echo Keep this window open while using the app.
start "" http://localhost:8000
python -m http.server 8000
pause
