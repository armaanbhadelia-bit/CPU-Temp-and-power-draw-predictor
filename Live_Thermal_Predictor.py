import time
import os
import psutil
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

# ==========================================
# 1. SYNTHETIC DATA GENERATION (For Training)
# ==========================================
def generate_synthetic_telemetry(num_samples=1000):
    """Generates mock dataset to train our Random Forest."""
    np.random.seed(42)
    cpu_load = np.random.uniform(0, 100, num_samples)
    clock_freq = np.random.uniform(1.0, 5.5, num_samples)
    voltage = 0.8 + (clock_freq - 1.0) * 0.12 + np.random.normal(0, 0.05, num_samples)
    peripheral_io = np.random.uniform(0, 100, num_samples)
    fan_speed = np.random.uniform(800, 3500, num_samples)
    ambient_temp = np.random.uniform(20, 35, num_samples)
    
    power_draw = 10 + (cpu_load/100 * (clock_freq/3.0)**3 * (voltage/1.2)**2 * 60) + (peripheral_io * 0.2)
    thermal_resistance = 0.8 - (fan_speed / 4000) * 0.5 
    temperature = ambient_temp + (power_draw * thermal_resistance)
    
    safety_score = 100 - (temperature - 30) * 1.5 - (power_draw * 0.2)
    safety_score = np.clip(safety_score, 0, 100)
    
    return pd.DataFrame({
        'cpu_load': cpu_load, 'clock_frequency': clock_freq, 'voltage': voltage,
        'peripheral_io': peripheral_io, 'fan_speed': fan_speed, 'ambient_temp': ambient_temp,
        'target_temperature': temperature, 'target_power': power_draw, 'target_safety': safety_score
    })

# ==========================================
# 2. TRAIN THE AI ON STARTUP
# ==========================================
print("🧠 Training the AI model (this only takes a second)...")
df = generate_synthetic_telemetry(2000)
X = df[['cpu_load', 'clock_frequency', 'voltage', 'peripheral_io', 'fan_speed', 'ambient_temp']]
y = df[['target_temperature', 'target_power', 'target_safety']]

model = RandomForestRegressor(n_estimators=50, random_state=42)
model.fit(X, y)
print("✅ Model Trained! Starting Live Monitor...\n")
time.sleep(1)

# ==========================================
# 3. LIVE MONITORING LOOP
# ==========================================
def get_live_telemetry():
    """Fetches real data from your laptop using psutil."""
    # Real CPU Load (%)
    load = psutil.cpu_percent(interval=None)
    
    # Real Clock Frequency (converted from MHz to GHz)
    # Note: Some VMs/Macs hide this, so we provide a fallback of 2.5 GHz
    freq_info = psutil.cpu_freq()
    freq = (freq_info.current / 1000.0) if freq_info else 2.5
    if freq == 0.0: freq = 2.5 # Another fallback just in case
    
    # Real Memory Usage as a proxy for Peripheral I/O
    io = psutil.virtual_memory().percent
    
    # Simulated metrics (Hard to get without admin rights/special drivers)
    volt = 0.8 + (freq - 1.0) * 0.12 # Estimates voltage based on real frequency
    fan = 800 + (load * 20)          # Estimates fan ramping up with CPU load
    ambient = 24.0                   # Assume a standard room temperature (Celsius)
    
    return load, freq, volt, io, fan, ambient

def clear_screen():
    """Clears the console for a clean dashboard look."""
    os.system('cls' if os.name == 'nt' else 'clear')

try:
    while True:
        # 1. Get Live Data
        load, freq, volt, io, fan, ambient = get_live_telemetry()
        
        # 2. Make AI Prediction
        input_data = pd.DataFrame([[load, freq, volt, io, fan, ambient]], columns=X.columns)
        prediction = model.predict(input_data)[0]
        
        pred_temp = prediction[0]
        pred_power = prediction[1]
        safety = prediction[2]
        
        # 3. Draw a "Cute" Dashboard
        clear_screen()
        print("=======================================")
        print(" 💻 LIVE CPU THERMAL PREDICTOR 💻")
        print("=======================================\n")
        
        print("📡 LIVE SENSOR READINGS:")
        print(f"   CPU Load:       {load}%")
        print(f"   Clock Speed:    {freq:.2f} GHz")
        print(f"   Memory/IO Load: {io}%")
        print(f"   Est. Vcore:     {volt:.2f} V")
        print(f"   Est. Fan Speed: {fan:.0f} RPM\n")
        
        print("🤖 AI PREDICTIONS:")
        print(f"   🌡️  Predicted Temp:  {pred_temp:.1f} °C")
        print(f"   ⚡ Predicted Power: {pred_power:.1f} W")
        
        # Dynamic Safety Bar
        bar_length = 20
        filled = int((safety / 100) * bar_length)
        bar = "█" * filled + "-" * (bar_length - filled)
        
        if safety > 80:
            status = "🟢 EXCELLENT"
        elif safety > 50:
            status = "🟡 OKAY"
        else:
            status = "🔴 DANGER / THROTTLING"
            
        print(f"   🛡️  Safety Score:    [{bar}] {safety:.1f}% ({status})")
        print("\n(Press Ctrl+C to stop)")
        
        # Wait 1.5 seconds before updating again
        time.sleep(1.5)

except KeyboardInterrupt:
    print("\n👋 Monitoring stopped. Have a great day!")