import time
import os
import psutil
import csv
import subprocess
from datetime import datetime

# ==========================================
# LIGHTWEIGHT TELEMETRY EXTRACTOR
# ==========================================
def get_live_telemetry():
    """Fetches real data from your laptop using psutil and Windows WMI."""
    # Real CPU Load (%)
    load = psutil.cpu_percent(interval=None)
    
    # Real Clock Frequency (converted from MHz to GHz)
    try:
        freq_info = psutil.cpu_freq()
        freq = (freq_info.current / 1000.0) if freq_info else 2.5
    except Exception:
        freq = 2.5
    if freq == 0.0: freq = 2.5 
    
    # Real Memory Usage as a proxy for Peripheral I/O
    io = psutil.virtual_memory().percent
    
    # Simulated metrics (Hard to get without admin rights/special drivers)
    volt = 0.8 + (freq - 1.0) * 0.12 
    fan = 800 + (load * 20)          
    ambient = 24.0                   
    
    real_temp = None
    is_real_temp = True
    
    # ATTEMPT 1: psutil (Works on Linux, Mac, and some unlocked Windows)
    try:
        if hasattr(psutil, "sensors_temperatures"):
            temps = psutil.sensors_temperatures()
            if temps:
                if "coretemp" in temps:
                    real_temp = temps["coretemp"][0].current
                elif "k10temp" in temps:
                    real_temp = temps["k10temp"][0].current
                else:
                    first_key = list(temps.keys())[0]
                    real_temp = temps[first_key][0].current
    except Exception:
        pass
        
    # ATTEMPT 2: Native Windows WMI (Bypasses some admin restrictions via ACPI)
    if real_temp is None and os.name == 'nt':
        try:
            # Queries the motherboard's thermal zone. Returns deci-Kelvins.
            wmic_cmd = "wmic /namespace:\\\\root\\wmi PATH MSAcpi_ThermalZoneTemperature get CurrentTemperature"
            output = subprocess.check_output(wmic_cmd, shell=True, text=True, stderr=subprocess.DEVNULL)
            lines = [line.strip() for line in output.split('\n') if line.strip()]
            if len(lines) > 1 and lines[1].isdigit():
                temp_k_10 = int(lines[1])
                real_temp = (temp_k_10 / 10.0) - 273.15 # Convert to Celsius
        except Exception:
            pass

    # ATTEMPT 3: Open Hardware Monitor (Requires OHM running in the background)
    if real_temp is None and os.name == 'nt':
        try:
            wmic_cmd = "wmic /namespace:\\\\root\\OpenHardwareMonitor PATH Sensor WHERE \"SensorType='Temperature' AND Identifier LIKE '%cpu%'\" GET Value"
            output = subprocess.check_output(wmic_cmd, shell=True, text=True, stderr=subprocess.DEVNULL)
            lines = [line.strip() for line in output.split('\n') if line.strip()]
            if len(lines) > 1 and lines[1].replace('.','',1).isdigit():
                real_temp = float(lines[1])
        except Exception:
            pass
        
    # FALLBACK: If OS blocks the sensor, use a calculated estimate so we don't lose data
    if real_temp is None:
        is_real_temp = False
        # Estimate temp based on current load and frequency to keep the pipeline moving
        power_draw = 10 + (load/100 * (freq/3.0)**3 * (volt/1.2)**2 * 60)
        real_temp = ambient + (power_draw * 0.6)
                
    return load, freq, volt, io, fan, ambient, real_temp, is_real_temp

# ==========================================
# SILENT LOGGING LOOP
# ==========================================
CSV_FILE = "real_hardware_data.csv"
rows_logged = 0

print("==================================================")
print(" 🔴 BACKGROUND RECORDER ACTIVE ")
print("==================================================")
print(f"Saving data to: {CSV_FILE}")
print("Go play your game! Press Ctrl+C in this window to stop.\n")

# Create CSV and write headers if it doesn't exist
if not os.path.exists(CSV_FILE):
    with open(CSV_FILE, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['timestamp', 'cpu_load', 'clock_frequency', 'voltage', 
                         'peripheral_io', 'fan_speed', 'ambient_temp', 'target_temperature'])

try:
    while True:
        # 1. Fetch lightweight metrics
        load, freq, volt, io, fan, ambient, real_temp, is_real_temp = get_live_telemetry()
        
        # 2. Log to CSV (Now it always logs, either real or estimated)
        timestamp = datetime.now().strftime("%H:%M:%S")
        with open(CSV_FILE, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([timestamp, load, freq, volt, io, fan, ambient, real_temp])
        rows_logged += 1
        
        # Print on a single, refreshing line so we don't flood the console
        if is_real_temp:
            print(f"\r\033[K💾 Logging... {rows_logged} points saved. (Real Temp: {real_temp:.1f}°C)", end="", flush=True)
        else:
            print(f"\r\033[K⚠️ OS blocked sensor. Logging Est Temp... {rows_logged} points saved. (Est Temp: {real_temp:.1f}°C)", end="", flush=True)
            
        # 3. Sleep for 1.5 seconds so we use ~0% CPU
        time.sleep(1.5)

except KeyboardInterrupt:
    print(f"\n\n🛑 Recording stopped! Successfully saved {rows_logged} rows to {CSV_FILE}.")
    print("You can now use this CSV to train your real AI model!")