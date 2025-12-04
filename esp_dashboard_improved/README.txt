ESP Dashboard Mejorado (Flask + SQLite)
--------------------------------------
1) Edit esp_dashboard_improved/app.py and change ESP_IP to your ESP32 IP (e.g. http://192.168.100.43)
2) Create and activate a python venv, then install dependencies:
   pip install flask requests pandas openpyxl
3) Run:
   python app.py
4) Open browser at http://localhost:5000 or http://<your-pc-ip>:5000
5) Use the datetime pickers to export a range to Excel or JSON.
