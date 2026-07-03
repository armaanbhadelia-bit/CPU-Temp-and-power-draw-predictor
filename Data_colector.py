import time
import os
import psutil
import csv
from datetime import datetime

# ==========================================
# LIGHTWEIGHT TELEMETRY EXTRACTOR
# ==========================================
def get_live_telemetry():
    """Fetches real data from your laptop using psutil."""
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
    
    # TRY TO GET REAL TEMPERATURE 
    real_temp = None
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
                
    return load, freq, volt, io, fan, ambient, real_temp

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
        load, freq, volt, io, fan, ambient, real_temp = get_live_telemetry()
        
        # 2. Log to CSV (Only if we successfully read the temperature)
        if real_temp is not None:
            timestamp = datetime.now().strftime("%H:%M:%S")
            with open(CSV_FILE, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([timestamp, load, freq, volt, io, fan, ambient, real_temp])
            rows_logged += 1
            
            # Print on a single, refreshing line so we don't flood the console
            # \033[K clears the line to prevent text ghosting
            print(f"\r\033[K💾 Recording in background... {rows_logged} data points saved. (Current Temp: {real_temp}°C)", end="", flush=True)
        else:
            print("\r\033[K⚠️ Error: Cannot read temperature. Run as Administrator or check psutil support.", end="", flush=True)
            
        # 3. Sleep for 1.5 seconds so we use ~0% CPU
        time.sleep(1.5)

except KeyboardInterrupt:
    print(f"\n\n🛑 Recording stopped! Successfully saved {rows_logged} rows to {CSV_FILE}.")
    print("You can now use this CSV to train your real AI model!")