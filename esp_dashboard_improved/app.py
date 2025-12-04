# app.py — Sistema Completo de Monitoreo Ambiental SIN NaN
from flask import Flask, render_template, jsonify, request, send_file, make_response
from flask_cors import CORS
import sqlite3, pandas as pd
from datetime import datetime
from io import BytesIO
import json
import logging
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

# -------- CONFIG --------
DB_FILE = "data.sqlite"

# Configurar logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# -------- APP --------
app = Flask(__name__, template_folder="templates", static_folder="static")
CORS(app)

# -------- DB UTIL --------
def init_db():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            sensor TEXT NOT NULL,
            temperatura REAL,
            humedad REAL
        )
    ''')
    c.execute('CREATE INDEX IF NOT EXISTS idx_sensor ON readings (sensor)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON readings (timestamp)')
    conn.commit()
    logger.info("✅ Base de datos inicializada correctamente")
    return conn

db_conn = init_db()

def insert_reading(ts, sensor, temp, hum):
    c = db_conn.cursor()
    c.execute(
        'INSERT INTO readings (timestamp, sensor, temperatura, humedad) VALUES (?, ?, ?, ?)',
        (ts, sensor, temp, hum)
    )
    db_conn.commit()
    logger.debug(f"Lectura insertada: {sensor} - Temp: {temp}, Hum: {hum}")

def query_range(start_iso=None, end_iso=None):
    c = db_conn.cursor()
    q = "SELECT timestamp, sensor, temperatura, humedad FROM readings WHERE 1=1"
    params = []
    if start_iso:
        q += " AND timestamp >= ?"
        params.append(start_iso)
    if end_iso:
        q += " AND timestamp <= ?"
        params.append(end_iso)
    q += " ORDER BY timestamp ASC"
    c.execute(q, params)
    rows = c.fetchall()
    cols = ["timestamp", "sensor", "temperatura", "humedad"]
    return [dict(zip(cols, r)) for r in rows]

def parse_datetime_range(start_str, end_str):
    """Parsea fechas desde strings en formato ISO simple."""
    def safe_parse(s):
        if not s:
            return None
        try:
            return datetime.fromisoformat(s.replace('Z', ''))
        except ValueError:
            try:
                pd_dt = pd.to_datetime(s, errors='coerce')
                if pd.isna(pd_dt):
                    return None
                if pd_dt.tz is not None:
                    pd_dt = pd_dt.tz_localize(None)
                return pd_dt.to_pydatetime()
            except Exception:
                return None

    start_dt = safe_parse(start_str)
    end_dt = safe_parse(end_str)
    return start_dt, end_dt

# -------- FUNCIONES DE SEGURIDAD PARA EVITAR NaN --------
def safe_avg(values):
    """Calcular promedio de manera segura, evitando NaN y divisiones por cero."""
    if not values:
        return 0
    valid_values = [v for v in values if v is not None and not pd.isna(v)]
    if not valid_values:
        return 0
    try:
        return round(sum(valid_values) / len(valid_values), 2)
    except:
        return 0

def safe_min(values):
    """Calcular mínimo de manera segura."""
    if not values:
        return 0
    valid_values = [v for v in values if v is not None and not pd.isna(v)]
    if not valid_values:
        return 0
    try:
        return min(valid_values)
    except:
        return 0

def safe_max(values):
    """Calcular máximo de manera segura."""
    if not values:
        return 0
    valid_values = [v for v in values if v is not None and not pd.isna(v)]
    if not valid_values:
        return 0
    try:
        return max(valid_values)
    except:
        return 0

def safe_count(values):
    """Contar valores válidos."""
    if not values:
        return 0
    return len([v for v in values if v is not None and not pd.isna(v)])

# -------- ROUTES --------
@app.route("/")
def index():
    c = db_conn.cursor()
    latest_data = {"sensor1": {}, "sensor2": {}}
    for sensor in ["sensor1", "sensor2"]:
        c.execute("""SELECT timestamp, temperatura, humedad FROM readings 
                     WHERE sensor=? ORDER BY timestamp DESC LIMIT 1""", (sensor,))
        row = c.fetchone()
        if row:
            latest_data[sensor] = {
                "timestamp": row[0], 
                "temperatura": row[1] if row[1] is not None else 0, 
                "humedad": row[2] if row[2] is not None else 0
            }
        else:
            latest_data[sensor] = {"timestamp": None, "temperatura": 0, "humedad": 0}
    
    c.execute("""SELECT timestamp, sensor, temperatura, humedad FROM readings 
                 ORDER BY timestamp DESC LIMIT 6""")
    historico_rows = c.fetchall()
    historico_data = []
    for r in historico_rows:
        historico_data.append({
            "timestamp": r[0], 
            "sensor": r[1], 
            "temperatura": r[2] if r[2] is not None else 0, 
            "humedad": r[3] if r[3] is not None else 0
        })
    
    return render_template("dashboard.html", latest=latest_data, historico=historico_data)

@app.route("/api/latest")
def api_latest():
    c = db_conn.cursor()
    out = []
    for sensor in ["sensor1", "sensor2"]:
        c.execute("""SELECT timestamp, temperatura, humedad FROM readings 
                     WHERE sensor=? ORDER BY timestamp DESC LIMIT 120""", (sensor,))
        rows = c.fetchall()[::-1]
        sensor_data = []
        for r in rows:
            sensor_data.append({
                "timestamp": r[0], 
                "temperatura": r[1] if r[1] is not None else 0, 
                "humedad": r[2] if r[2] is not None else 0
            })
        out.append({"sensor": sensor, "rows": sensor_data})
    return jsonify(out)

@app.route("/api/current")
def api_current():
    c = db_conn.cursor()
    result = {}
    for sensor in ["sensor1", "sensor2"]:
        c.execute("""SELECT timestamp, temperatura, humedad FROM readings 
                     WHERE sensor=? ORDER BY timestamp DESC LIMIT 1""", (sensor,))
        row = c.fetchone()
        if row:
            result[sensor] = {
                "timestamp": row[0], 
                "temperatura": row[1] if row[1] is not None else 0, 
                "humedad": row[2] if row[2] is not None else 0
            }
        else:
            result[sensor] = {"timestamp": None, "temperatura": 0, "humedad": 0}
    return jsonify(result)

@app.route("/api/historico")
def api_historico():
    c = db_conn.cursor()
    c.execute("""SELECT timestamp, sensor, temperatura, humedad FROM readings 
                 ORDER BY timestamp DESC LIMIT 40""")
    rows = c.fetchall()
    
    historico_dict = {}
    for row in rows:
        timestamp = row[0]
        sensor = row[1]
        if timestamp not in historico_dict:
            historico_dict[timestamp] = {
                'timestamp': timestamp,
                'sensor1': {'temperatura': 0, 'humedad': 0},
                'sensor2': {'temperatura': 0, 'humedad': 0}
            }
        if sensor == 'sensor1':
            historico_dict[timestamp]['sensor1'] = {
                'temperatura': row[2] if row[2] is not None else 0, 
                'humedad': row[3] if row[3] is not None else 0
            }
        elif sensor == 'sensor2':
            historico_dict[timestamp]['sensor2'] = {
                'temperatura': row[2] if row[2] is not None else 0, 
                'humedad': row[3] if row[3] is not None else 0
            }
    
    historico = list(historico_dict.values())
    historico.sort(key=lambda x: x['timestamp'], reverse=True)
    return jsonify(historico[:20])

@app.route("/api/add", methods=["POST"])
def api_add():
    try:
        data = request.get_json()
        logger.info(f"Recibido datos: {data}")

        if not data:
            return jsonify({"status": "error", "msg": "JSON vacío"}), 400

        # --- Timestamp ---
        ts = data.get("timestamp")
        if not ts:
            ts = datetime.now().isoformat().split(".")[0]

        # --- Caso 1: ESP envía sensor, temperatura, humedad ---
        if "sensor" in data and "temperatura" in data and "humedad" in data:
            # Convertir a float de manera segura
            try:
                temp = float(data["temperatura"])
            except:
                temp = 0.0
            try:
                hum = float(data["humedad"])
            except:
                hum = 0.0
                
            insert_reading(ts, data["sensor"], temp, hum)
            return jsonify({"status": "ok", "added": 1})

        # --- Caso 2: ESP envía sensor1 y/o sensor2 ---
        added = 0
        for sensor_key in ["sensor1", "sensor2"]:
            if sensor_key in data and data[sensor_key]:
                s = data[sensor_key]
                # Convertir de manera segura
                try:
                    temp = float(s.get("temperatura", 0))
                except:
                    temp = 0.0
                try:
                    hum = float(s.get("humedad", 0))
                except:
                    hum = 0.0
                    
                insert_reading(ts, sensor_key, temp, hum)
                added += 1

        if added == 0:
            return jsonify({"status": "error", "msg": "JSON no contiene sensor válido"}), 400

        return jsonify({"status": "ok", "added": added})

    except Exception as e:
        logger.error(f"Error en api_add: {str(e)}")
        return jsonify({"status": "error", "msg": str(e)}), 400

@app.route("/api/chart_data")
def api_chart_data():
    try:
        start_str = request.args.get("start")
        end_str = request.args.get("end")
        sensor_filter = request.args.get("sensor", "both")  # RECIBIR FILTRO DE SENSOR
        
        start_dt, end_dt = parse_datetime_range(start_str, end_str)

        if start_str and start_dt is None:
            return jsonify({"status": "error", "msg": "Fecha de inicio inválida"}), 400
        if end_str and end_dt is None:
            return jsonify({"status": "error", "msg": "Fecha de fin inválida"}), 400

        start_iso = start_dt.isoformat().replace('Z', '').split('.')[0] if start_dt else None
        end_iso = end_dt.isoformat().replace('Z', '').split('.')[0] if end_dt and not pd.isna(end_dt) else None

        rows = query_range(start_iso, end_iso)
        
        # FILTRAR POR SENSOR SI ES NECESARIO
        if sensor_filter != "both":
            rows = [row for row in rows if row["sensor"] == sensor_filter]
        
        if not rows:
            return jsonify({
                "status": "ok", 
                "msg": "No hay datos", 
                "data": {
                    "sensor1": {"timestamps": [], "temperaturas": [], "humedades": []},
                    "sensor2": {"timestamps": [], "temperaturas": [], "humedades": []}
                }, 
                "stats": {}
            })

        data = {
            "sensor1": {"timestamps": [], "temperaturas": [], "humedades": []},
            "sensor2": {"timestamps": [], "temperaturas": [], "humedades": []},
        }
        
        for row in rows:
            sensor = row["sensor"]
            if sensor in data:
                data[sensor]["timestamps"].append(row["timestamp"])
                # Usar 0 si es None
                data[sensor]["temperaturas"].append(row["temperatura"] if row["temperatura"] is not None else 0)
                data[sensor]["humedades"].append(row["humedad"] if row["humedad"] is not None else 0)

        stats = {}
        for sensor in ["sensor1", "sensor2"]:
            # Solo calcular estadísticas si el sensor está incluido en el filtro
            if sensor_filter == "both" or sensor_filter == sensor:
                temps = data[sensor]["temperaturas"]
                hums = data[sensor]["humedades"]
                
                # Usar funciones seguras para evitar NaN
                stats[sensor] = {
                    "avg": safe_avg(temps),
                    "min": safe_min(temps),
                    "max": safe_max(temps),
                    "count": safe_count(temps)
                }

        return jsonify({
            "status": "ok",
            "data": data,
            "stats": stats
        })
    except Exception as e:
        logger.error(f"Error en api_chart_data: {str(e)}")
        return jsonify({"status": "error", "msg": str(e)}), 400

@app.route("/api/hourly_summary")
def api_hourly_summary():
    try:
        start_str = request.args.get("start")
        end_str = request.args.get("end")
        sensor = request.args.get("sensor", "both")
        start_dt, end_dt = parse_datetime_range(start_str, end_str)

        if start_str and pd.isna(start_dt):
            return jsonify({"status": "error", "msg": "Fecha de inicio inválida"}), 400
        if end_str and pd.isna(end_dt):
            return jsonify({"status": "error", "msg": "Fecha de fin inválida"}), 400

        c = db_conn.cursor()
        where_clause = "1=1"
        params = []

        if sensor != "both":
            where_clause += " AND sensor = ?"
            params.append(sensor)

        if start_dt and not pd.isna(start_dt):
            iso_start = start_dt.isoformat().replace('Z', '').split('.')[0]
            where_clause += " AND timestamp >= ?"
            params.append(iso_start)
        if end_dt and not pd.isna(end_dt):
            iso_end = end_dt.isoformat().replace('Z', '').split('.')[0]
            where_clause += " AND timestamp <= ?"
            params.append(iso_end)

        query = f"""
            SELECT 
                strftime('%Y-%m-%d %H:00:00', timestamp) as hour,
                AVG(temperatura) as avg_temp,
                COUNT(*) as count
            FROM readings 
            WHERE {where_clause}
            GROUP BY hour 
            ORDER BY hour ASC
        """
        c.execute(query, params)
        rows = c.fetchall()

        hours = [r[0] for r in rows]
        avg_temps = [round(r[1], 2) if r[1] is not None else 0 for r in rows]
        valid_temps = [t for t in avg_temps if t is not None and t > 0]
        
        stats = {}
        if valid_temps:
            stats = {
                "avg_temperature": round(sum(valid_temps) / len(valid_temps), 2),
                "min_temperature_overall": min(valid_temps),
                "max_temperature_overall": max(valid_temps)
            }
        else:
            stats = {
                "avg_temperature": 0,
                "min_temperature_overall": 0,
                "max_temperature_overall": 0
            }

        return jsonify({
            "status": "success",
            "data": {
                "hours": hours,
                "avg_temperatures": avg_temps
            },
            "stats": stats
        })
    except Exception as e:
        logger.error(f"Error en api_hourly_summary: {str(e)}")
        return jsonify({"status": "error", "msg": str(e)}), 400

@app.route("/api/daily_summary")
def api_daily_summary():
    try:
        start_str = request.args.get("start")
        end_str = request.args.get("end")
        sensor = request.args.get("sensor", "both")
        start_dt, end_dt = parse_datetime_range(start_str, end_str)

        if start_str and pd.isna(start_dt):
            return jsonify({"status": "error", "msg": "Fecha de inicio inválida"}), 400
        if end_str and pd.isna(end_dt):
            return jsonify({"status": "error", "msg": "Fecha de fin inválida"}), 400

        c = db_conn.cursor()
        where_clause = "1=1"
        params = []

        if sensor != "both":
            where_clause += " AND sensor = ?"
            params.append(sensor)

        if start_dt and not pd.isna(start_dt):
            iso_start = start_dt.date().isoformat()
            where_clause += " AND date(timestamp) >= ?"
            params.append(iso_start)
        if end_dt and not pd.isna(end_dt):
            iso_end = end_dt.date().isoformat()
            where_clause += " AND date(timestamp) <= ?"
            params.append(iso_end)

        query = f"""
            SELECT 
                date(timestamp) as day,
                AVG(temperatura) as avg_temp,
                COUNT(*) as count
            FROM readings 
            WHERE {where_clause}
            GROUP BY day 
            ORDER BY day ASC
        """
        c.execute(query, params)
        rows = c.fetchall()

        days = [r[0] for r in rows]
        avg_temps = [round(r[1], 2) if r[1] is not None else 0 for r in rows]
        valid_temps = [t for t in avg_temps if t is not None and t > 0]
        
        stats = {}
        if valid_temps:
            stats = {
                "avg_temperature": round(sum(valid_temps) / len(valid_temps), 2),
                "min_temperature_overall": min(valid_temps),
                "max_temperature_overall": max(valid_temps)
            }
        else:
            stats = {
                "avg_temperature": 0,
                "min_temperature_overall": 0,
                "max_temperature_overall": 0
            }

        return jsonify({
            "status": "success",
            "data": {
                "days": days,
                "avg_temperatures": avg_temps
            },
            "stats": stats
        })
    except Exception as e:
        logger.error(f"Error en api_daily_summary: {str(e)}")
        return jsonify({"status": "error", "msg": str(e)}), 400

@app.route("/api/stats")
def api_stats():
    c = db_conn.cursor()
    c.execute("SELECT COUNT(*) FROM readings")
    total = c.fetchone()[0] or 0
    
    c.execute("SELECT COUNT(*) FROM readings WHERE sensor='sensor1'")
    s1 = c.fetchone()[0] or 0
    
    c.execute("SELECT COUNT(*) FROM readings WHERE sensor='sensor2'")
    s2 = c.fetchone()[0] or 0
    
    c.execute("SELECT MAX(timestamp) FROM readings")
    last = c.fetchone()[0] or "Nunca"
    
    # Calcular promedios de manera segura
    c.execute("SELECT AVG(temperatura), AVG(humedad) FROM readings WHERE sensor='sensor1'")
    avg1 = c.fetchone()
    
    c.execute("SELECT AVG(temperatura), AVG(humedad) FROM readings WHERE sensor='sensor2'")
    avg2 = c.fetchone()
    
    return jsonify({
        "total_readings": total,
        "sensor1_readings": s1,
        "sensor2_readings": s2,
        "last_reading": last,
        "averages": {
            "sensor1": {
                "temperatura": round(avg1[0], 2) if avg1 and avg1[0] is not None else 0,
                "humedad": round(avg1[1], 2) if avg1 and avg1[1] is not None else 0
            },
            "sensor2": {
                "temperatura": round(avg2[0], 2) if avg2 and avg2[0] is not None else 0,
                "humedad": round(avg2[1], 2) if avg2 and avg2[1] is not None else 0
            }
        }
    })

@app.route("/api/ping")
def api_ping():
    return jsonify({
        "status": "ok", 
        "message": "Sistema funcionando correctamente", 
        "timestamp": datetime.now().isoformat(),
        "version": "2.0.0"
    })

# -------- EXPORTACIÓN EXCEL MEJORADA --------
@app.route("/api/export_excel", methods=["GET"])
def api_export_excel():
    try:
        start_str = request.args.get("start")
        end_str = request.args.get("end")
        sensor_filter = request.args.get("sensor", "both")
        
        start_dt, end_dt = parse_datetime_range(start_str, end_str)
        
        # Preparar datos para Excel
        start_iso = start_dt.isoformat().split('.')[0] if start_dt else None
        end_iso = end_dt.isoformat().split('.')[0] if end_dt else None
        
        rows = query_range(start_iso, end_iso)
        
        # Filtrar por sensor si es necesario
        if sensor_filter != "both":
            rows = [row for row in rows if row["sensor"] == sensor_filter]
        
        if not rows:
            return jsonify({"status": "error", "msg": "No hay datos para exportar"}), 404
        
        # Crear DataFrame
        df = pd.DataFrame(rows)
        
        # Limpiar valores NaN en el DataFrame
        df['temperatura'] = df['temperatura'].fillna(0)
        df['humedad'] = df['humedad'].fillna(0)
        
        # Renombrar columnas para mejor presentación
        df = df.rename(columns={
            "timestamp": "Fecha/Hora",
            "sensor": "Sensor",
            "temperatura": "Temperatura (°C)",
            "humedad": "Humedad (%)"
        })
        
        # Convertir nombres de sensor a español
        df["Sensor"] = df["Sensor"].replace({
            "sensor1": "Habitación",
            "sensor2": "Sala"
        })
        
        # Crear hoja de estadísticas
        stats_rows = []
        
        # Estadísticas para Habitación
        df_habitacion = df[df["Sensor"] == "Habitación"]
        if not df_habitacion.empty:
            stats_rows.append({
                "Sensor": "Habitación",
                "Promedio Temp (°C)": round(df_habitacion["Temperatura (°C)"].mean(), 2),
                "Mínima Temp (°C)": round(df_habitacion["Temperatura (°C)"].min(), 2),
                "Máxima Temp (°C)": round(df_habitacion["Temperatura (°C)"].max(), 2),
                "Promedio Hum (%)": round(df_habitacion["Humedad (%)"].mean(), 2),
                "Mínima Hum (%)": round(df_habitacion["Humedad (%)"].min(), 2),
                "Máxima Hum (%)": round(df_habitacion["Humedad (%)"].max(), 2),
                "Total Lecturas": len(df_habitacion)
            })
        
        # Estadísticas para Sala
        df_sala = df[df["Sensor"] == "Sala"]
        if not df_sala.empty:
            stats_rows.append({
                "Sensor": "Sala",
                "Promedio Temp (°C)": round(df_sala["Temperatura (°C)"].mean(), 2),
                "Mínima Temp (°C)": round(df_sala["Temperatura (°C)"].min(), 2),
                "Máxima Temp (°C)": round(df_sala["Temperatura (°C)"].max(), 2),
                "Promedio Hum (%)": round(df_sala["Humedad (%)"].mean(), 2),
                "Mínima Hum (%)": round(df_sala["Humedad (%)"].min(), 2),
                "Máxima Hum (%)": round(df_sala["Humedad (%)"].max(), 2),
                "Total Lecturas": len(df_sala)
            })
        
        # Estadísticas generales si hay ambos sensores
        if not df.empty and sensor_filter == "both":
            stats_rows.append({
                "Sensor": "GENERAL",
                "Promedio Temp (°C)": round(df["Temperatura (°C)"].mean(), 2),
                "Mínima Temp (°C)": round(df["Temperatura (°C)"].min(), 2),
                "Máxima Temp (°C)": round(df["Temperatura (°C)"].max(), 2),
                "Promedio Hum (%)": round(df["Humedad (%)"].mean(), 2),
                "Mínima Hum (%)": round(df["Humedad (%)"].min(), 2),
                "Máxima Hum (%)": round(df["Humedad (%)"].max(), 2),
                "Total Lecturas": len(df)
            })
        
        df_stats = pd.DataFrame(stats_rows)
        
        # Crear archivo Excel en memoria
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            # Hoja 1: Datos detallados
            df.to_excel(writer, sheet_name='📋 Datos Detallados', index=False)
            
            # Hoja 2: Estadísticas
            df_stats.to_excel(writer, sheet_name='📊 Estadísticas', index=False)
            
            # Formatear hojas
            workbook = writer.book
            
            # Formato para hoja de datos
            data_ws = writer.sheets['📋 Datos Detallados']
            
            # Encabezados
            for cell in data_ws[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(start_color="34495E", end_color="2C3E50", fill_type="solid")
                cell.alignment = Alignment(horizontal='center')
            
            # Agregar título
            data_ws.insert_rows(1)
            title_cell = data_ws.cell(row=1, column=1)
            title_cell.value = "REPORTE DE TEMPERATURA Y HUMEDAD"
            title_cell.font = Font(bold=True, size=14, color="FFFFFF")
            title_cell.fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
            data_ws.merge_cells('A1:H1')
            title_cell.alignment = Alignment(horizontal='center')
            
            # Información de filtros
            if start_str or end_str or sensor_filter != "both":
                data_ws.insert_rows(2)
                filter_info = "FILTROS APLICADOS: "
                filters = []
                if start_str:
                    filters.append(f"Desde: {start_str}")
                if end_str:
                    filters.append(f"Hasta: {end_str}")
                if sensor_filter != "both":
                    sensor_name = "Habitación" if sensor_filter == "sensor1" else "Sala"
                    filters.append(f"Sensor: {sensor_name}")
                filter_cell = data_ws.cell(row=2, column=1)
                filter_cell.value = filter_info + ", ".join(filters)
                data_ws.merge_cells('A2:H2')
                filter_cell.font = Font(italic=True, size=10)
                filter_cell.alignment = Alignment(horizontal='center')
            
            # Formato para hoja de estadísticas
            stats_ws = writer.sheets['📊 Estadísticas']
            
            # Encabezados de estadísticas
            for cell in stats_ws[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(start_color="27AE60", end_color="219653", fill_type="solid")
                cell.alignment = Alignment(horizontal='center')
            
            # Resaltar fila GENERAL
            for row in stats_ws.iter_rows(min_row=2, max_row=stats_ws.max_row):
                if row[0].value == "GENERAL":
                    for cell in row:
                        cell.font = Font(bold=True, color="FFFFFF")
                        cell.fill = PatternFill(start_color="E74C3C", end_color="C0392B", fill_type="solid")
            
            # Ajustar ancho de columnas
            for ws in [data_ws, stats_ws]:
                for column in ws.columns:
                    max_length = 0
                    column_letter = get_column_letter(column[0].column)
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 30)
                    ws.column_dimensions[column_letter].width = adjusted_width
        
        output.seek(0)
        
        # Generar nombre de archivo
        sensor_text = "ambos_sensores" if sensor_filter == "both" else sensor_filter
        filename = f"reporte_ambiental_{sensor_text}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        
        # Crear respuesta
        response = make_response(output.getvalue())
        response.headers["Content-Disposition"] = f"attachment; filename={filename}"
        response.headers["Content-type"] = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        response.headers["Access-Control-Expose-Headers"] = "Content-Disposition"
        
        logger.info(f"✅ Excel exportado: {filename} con {len(rows)} registros")
        return response
        
    except Exception as e:
        logger.error(f"❌ Error exportando Excel: {str(e)}", exc_info=True)
        return jsonify({"status": "error", "msg": str(e)}), 500

@app.route("/api/export_json", methods=["GET"])
def api_export_json():
    try:
        start_str = request.args.get("start")
        end_str = request.args.get("end")
        sensor_filter = request.args.get("sensor", "both")
        
        start_dt, end_dt = parse_datetime_range(start_str, end_str)
        
        # Preparar datos
        start_iso = start_dt.isoformat().split('.')[0] if start_dt else None
        end_iso = end_dt.isoformat().split('.')[0] if end_dt else None
        
        rows = query_range(start_iso, end_iso)
        
        # Filtrar por sensor si es necesario
        if sensor_filter != "both":
            rows = [row for row in rows if row["sensor"] == sensor_filter]
        
        if not rows:
            return jsonify({"status": "error", "msg": "No hay datos para exportar"}), 404
        
        # Limpiar valores NaN
        for row in rows:
            row["temperatura"] = row["temperatura"] if row["temperatura"] is not None else 0
            row["humedad"] = row["humedad"] if row["humedad"] is not None else 0
        
        # Agregar metadatos
        export_data = {
            "metadata": {
                "export_date": datetime.now().isoformat(),
                "data_range": {
                    "start": start_iso,
                    "end": end_iso
                },
                "sensor_filter": sensor_filter,
                "total_records": len(rows)
            },
            "readings": rows
        }
        
        # Convertir a JSON string
        json_str = json.dumps(export_data, indent=2, ensure_ascii=False, default=str)
        
        # Generar nombre de archivo
        filename = f"reporte_ambiental_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        # Crear respuesta
        response = make_response(json_str)
        response.headers["Content-Disposition"] = f"attachment; filename={filename}"
        response.headers["Content-type"] = "application/json"
        response.headers["Access-Control-Expose-Headers"] = "Content-Disposition"
        
        logger.info(f"✅ JSON exportado: {filename} con {len(rows)} registros")
        return response
        
    except Exception as e:
        logger.error(f"❌ Error exportando JSON: {str(e)}")
        return jsonify({"status": "error", "msg": str(e)}), 500

@app.route("/api/clear_data", methods=["DELETE"])
def api_clear_data():
    """Endpoint para limpiar datos de gráficas (o todos los datos)"""
    try:
        # Obtener parámetros opcionales para filtro
        start_str = request.args.get("start")
        end_str = request.args.get("end")
        sensor = request.args.get("sensor")
        
        c = db_conn.cursor()
        
        if not start_str and not end_str and not sensor:
            # Si no hay filtros, limpiar todos los datos
            c.execute("DELETE FROM readings")
            db_conn.commit()
            deleted_count = c.rowcount
            logger.info(f"🗑️ Todos los datos eliminados: {deleted_count} registros")
            return jsonify({
                "status": "success", 
                "msg": "Todos los datos han sido eliminados",
                "deleted": deleted_count
            })
        else:
            # Limpiar con filtros
            where_clauses = []
            params = []
            
            if start_str:
                start_dt, _ = parse_datetime_range(start_str, None)
                if start_dt:
                    where_clauses.append("timestamp >= ?")
                    params.append(start_dt.isoformat().split('.')[0])
            
            if end_str:
                _, end_dt = parse_datetime_range(None, end_str)
                if end_dt:
                    where_clauses.append("timestamp <= ?")
                    params.append(end_dt.isoformat().split('.')[0])
            
            if sensor:
                where_clauses.append("sensor = ?")
                params.append(sensor)
            
            query = f"DELETE FROM readings WHERE {' AND '.join(where_clauses)}" if where_clauses else "DELETE FROM readings"
            c.execute(query, params)
            db_conn.commit()
            
            deleted_count = c.rowcount
            logger.info(f"🗑️ Datos filtrados eliminados: {deleted_count} registros")
            
            return jsonify({
                "status": "success",
                "msg": f"Datos filtrados eliminados ({deleted_count} registros)",
                "deleted": deleted_count
            })
            
    except Exception as e:
        logger.error(f"❌ Error limpiando datos: {str(e)}")
        return jsonify({"status": "error", "msg": str(e)}), 500

@app.route("/api/health")
def api_health():
    """Verificar salud del sistema"""
    try:
        c = db_conn.cursor()
        c.execute("SELECT 1")
        db_status = "healthy ✅"
        
        # Verificar tablas
        c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='readings'")
        table_exists = c.fetchone() is not None
        
        # Contar registros
        c.execute("SELECT COUNT(*) FROM readings")
        record_count = c.fetchone()[0] or 0
        
        # Verificar sensores
        c.execute("SELECT COUNT(DISTINCT sensor) FROM readings")
        sensor_count = c.fetchone()[0] or 0
        
    except Exception as e:
        db_status = f"unhealthy ❌: {str(e)}"
        table_exists = False
        record_count = 0
        sensor_count = 0
    
    return jsonify({
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
        "database": {
            "status": db_status,
            "table_exists": table_exists,
            "record_count": record_count,
            "sensor_count": sensor_count
        },
        "version": "2.0.0",
        "features": {
            "export_excel": True,
            "export_json": True,
            "statistics": True,
            "charts": True,
            "filters": True,
            "real_time": True
        }
    })

# -------- ERROR HANDLERS --------
@app.errorhandler(404)
def not_found_error(error):
    return jsonify({"status": "error", "msg": "Endpoint no encontrado"}), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"❌ Error interno del servidor: {str(error)}")
    return jsonify({"status": "error", "msg": "Error interno del servidor"}), 500

@app.errorhandler(400)
def bad_request_error(error):
    return jsonify({"status": "error", "msg": "Solicitud incorrecta"}), 400

# -------- INICIO DE LA APLICACIÓN --------
if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("🚀 SISTEMA DE MONITOREO AMBIENTAL - v2.0 CORREGIDO")
    logger.info("📊 Sin errores de NaN - Con exportación Excel mejorada")
    logger.info("=" * 60)
    logger.info("📁 Base de datos: data.sqlite")
    logger.info("🌐 Servidor: http://0.0.0.0:5000")
    logger.info("📈 Endpoints principales:")
    logger.info("   GET  /                    - Dashboard principal")
    logger.info("   GET  /api/current         - Datos actuales")
    logger.info("   GET  /api/stats           - Estadísticas sin NaN")
    logger.info("   GET  /api/chart_data      - Datos para gráficas (con filtro sensor)")
    logger.info("   GET  /api/export_excel    - 📊 Exportar Excel (2 hojas con estadísticas)")
    logger.info("   GET  /api/export_json     - Exportar JSON")
    logger.info("   POST /api/add             - Agregar lecturas")
    logger.info("=" * 60)
    logger.info("✅ Sistema listo y funcionando correctamente")
    logger.info("=" * 60)
    
    app.run(host="0.0.0.0", port=5000, debug=True)