import sqlite3
import json
from datetime import datetime

DB_FILE = "data.sqlite"

def check_all_data():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    print("=" * 60)
    print("VERIFICACIÓN COMPLETA DE LA BASE DE DATOS")
    print("=" * 60)
    
    # 1. Verificar estructura
    print("\n1. ESTRUCTURA DE LA TABLA:")
    c.execute("PRAGMA table_info(readings)")
    columns = c.fetchall()
    for col in columns:
        print(f"  - {col[1]}: {col[2]} ({'PK' if col[5] else ''})")
    
    # 2. Contar registros
    print("\n2. CONTEO DE REGISTROS:")
    c.execute("SELECT COUNT(*) FROM readings")
    total = c.fetchone()[0]
    print(f"  Total registros: {total}")
    
    c.execute("SELECT COUNT(*) FROM readings WHERE sensor='sensor1'")
    s1 = c.fetchone()[0]
    print(f"  Sensor 1: {s1}")
    
    c.execute("SELECT COUNT(*) FROM readings WHERE sensor='sensor2'")
    s2 = c.fetchone()[0]
    print(f"  Sensor 2: {s2}")
    
    # 3. Últimos registros
    print("\n3. ÚLTIMOS 5 REGISTROS DE CADA SENSOR:")
    
    for sensor in ['sensor1', 'sensor2']:
        print(f"\n  {sensor.upper()}:")
        c.execute("""
            SELECT timestamp, temperatura, humedad 
            FROM readings 
            WHERE sensor=? 
            ORDER BY timestamp DESC 
            LIMIT 5
        """, (sensor,))
        rows = c.fetchall()
        
        if rows:
            for i, row in enumerate(rows):
                print(f"    {i+1}. {row[0]} - Temp: {row[1]}°C, Hum: {row[2]}%")
        else:
            print(f"    No hay datos para {sensor}")
    
    # 4. Datos para API /api/current
    print("\n4. DATOS QUE DEVOLVERÍA /api/current:")
    
    result = {}
    for sensor in ['sensor1', 'sensor2']:
        c.execute("""
            SELECT temperatura, humedad 
            FROM readings 
            WHERE sensor=? 
            ORDER BY timestamp DESC 
            LIMIT 1
        """, (sensor,))
        row = c.fetchone()
        
        if row:
            print(f"  {sensor}: Temp={row[0]}°C, Hum={row[1]}%")
            result[sensor] = {
                "temperatura": row[0],
                "humedad": row[1]
            }
        else:
            print(f"  {sensor}: Sin datos")
            result[sensor] = {
                "temperatura": 0.0,
                "humedad": 0.0
            }
    
    # 5. Insertar datos de prueba si no hay
    if total == 0:
        print("\n5. INSERTANDO DATOS DE PRUEBA...")
        from datetime import datetime, timedelta
        import random
        
        base_time = datetime.now()
        for i in range(10):
            timestamp = (base_time - timedelta(minutes=i)).isoformat()
            
            # Datos similares a tu imagen
            data_s1 = {
                "timestamp": timestamp,
                "sensor": "sensor1",
                "temperatura": round(30.9 + random.uniform(-0.5, 0.5), 1),
                "humedad": round(99.0 + random.uniform(-0.5, 0.5), 1)
            }
            
            data_s2 = {
                "timestamp": timestamp,
                "sensor": "sensor2",
                "temperatura": round(31.0 + random.uniform(-0.5, 0.5), 1),
                "humedad": round(100.0 + random.uniform(-0.5, 0.5), 1)
            }
            
            c.execute('''
                INSERT INTO readings (timestamp, sensor, temperatura, humedad)
                VALUES (?, ?, ?, ?)
            ''', (data_s1['timestamp'], data_s1['sensor'], 
                  data_s1['temperatura'], data_s1['humedad']))
            
            c.execute('''
                INSERT INTO readings (timestamp, sensor, temperatura, humedad)
                VALUES (?, ?, ?, ?)
            ''', (data_s2['timestamp'], data_s2['sensor'], 
                  data_s2['temperatura'], data_s2['humedad']))
            
            print(f"  Insertados datos para tiempo {timestamp}")
        
        conn.commit()
        print("  ¡Datos de prueba insertados!")
    
    conn.close()
    
    print("\n" + "=" * 60)
    print("VERIFICACIÓN COMPLETADA")
    print("=" * 60)
    
    return result

if __name__ == "__main__":
    check_all_data()