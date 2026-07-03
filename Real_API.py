from turtle import pd

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import pickle
import numpy as np
import psutil

with open('model.pkl', 'rb') as f:

    model = pickle.load(f)

app = FastAPI(
    title="CPU Thermal Predictor API", 
    description="Predicts CPU temp, power, and safety score using a Random Forest.",
    version="1.0",
    lifespan=None
    )

# Pydantic model automatically validates incoming JSON requests
class TelemetryInput(BaseModel):
    cpu_load: float
    clock_frequency: float
    voltage: float
    peripheral_io: float
    fan_speed: float
    ambient_temp: float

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

@app.get("/")
def home():
    return {"message": "Welcome to the CPU Thermal Predictor API! Use the /predict endpoint to get predictions."}   

@app.get("/health")
async def health_check():
    """Simple endpoint to verify the server is running."""
    return {"status": "active", "model_loaded": model is not None}

@app.post("/predict")
def predict_thermals(data: TelemetryInput):
    """
    Takes in real-time hardware telemetry and returns AI predictions.
    """
    if not model:
        raise HTTPException(status_code=503, detail="Machine learning model is not loaded yet.")
    
    # Convert incoming JSON data into a pandas DataFrame for the model
    # data.model_dump() converts the Pydantic class to a python dictionary
    input_df = pd.DataFrame([data.model_dump()])
    
    # Make prediction
    prediction = model.predict(input_df)[0]
    
    # Return formatted JSON response
    return {
        "predicted_temperature_c": round(prediction[0], 2),
        "predicted_power_w": round(prediction[1], 2),
        "system_safety_score": round(prediction[2], 2)
    }