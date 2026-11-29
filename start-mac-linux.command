#!/bin/bash
echo "Starting AI Voice Agent at http://localhost:8000"
echo "Keep this window open while using the app."
(sleep 1; open http://localhost:8000) 2>/dev/null || (sleep 1; xdg-open http://localhost:8000) 2>/dev/null &
python3 -m http.server 8000
