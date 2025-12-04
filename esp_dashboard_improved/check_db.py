import sqlite3
import json
from datetime import datetime

DB_FILE = "data.sqlite"

def check_database():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    print("=== VERIFICACIÓN DE BASE DE DATOS ===")
    
    # Verificar tablas
    c.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = c.fetchall()
    print("Tablas en la base de datos:", tables)
    
    # Verificar datos de la tabla readings
    c.execute("SELECT COUNT(*) FROM readings")
    count = c.fetchone()[0]
    print(f"Total de registros en 'readings': {count}")
    
    if count > 0:
        print("\n=== ÚLTIMOS 5 REGISTROS ===")
        c.execute("SELECT timestamp, sensor, temperatura, humedad FROM readings ORDER BY timestamp DESC LIMIT 5")
        rows = c.fetchall()
        
        for row in rows:
            print(f"Fecha: {row[0]}")
            print(f"Sensor: {row[1]}")
            print(f"Temperatura: {row[2]}°C")
            print(f"Humedad: {row[3]}%")
            print("-" * 40)
    
    # Verificar datos por sensor
    print("\n=== DATOS POR SENSOR ===")
    for sensor in ['sensor1', 'sensor2']:
        c.execute("SELECT temperatura, humedad FROM readings WHERE sensor=? ORDER BY timestamp DESC LIMIT 1", (sensor,))
        data = c.fetchone()
        if data:
            print(f"{sensor}: Temperatura={data[0]}°C, Humedad={data[1]}%")
        else:
            print(f"{sensor}: Sin datos")
    
    conn.close()

if __name__ == "__main__":
    check_database()