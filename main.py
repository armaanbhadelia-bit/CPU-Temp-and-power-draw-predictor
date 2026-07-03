import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from contextlib import asynccontextmanager
from sklearn.ensemble import RandomForestRegressor
import uvicorn

# ==========================================
# 1. SYNTHETIC DATA GENERATION
# ==========================================
def generate_synthetic_telemetry(num_samples=2000):
    """Generates mock hardware telemetry dataset for training."""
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
        'cpu_load': cpu_load,
        'clock_frequency': clock_freq,
        'voltage': voltage,
        'peripheral_io': peripheral_io,
        'fan_speed': fan_speed,
        'ambient_temp': ambient_temp,
        'target_temperature': temperature,
        'target_power': power_draw,
        'target_safety': safety_score
    })

# ==========================================
# 2. LIFESPAN / MODEL LOADING
# ==========================================
# Global dictionary to store our loaded ML model
ml_models = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    This runs exactly once when the API starts. 
    We generate the data and train the Random Forest here so it is 
    ready in memory to instantly serve predictions.
    """
    print("Startup: Generating data and training Random Forest model...")
    df = generate_synthetic_telemetry(2500)
    
    X = df[['cpu_load', 'clock_frequency', 'voltage', 'peripheral_io', 'fan_speed', 'ambient_temp']]
    y = df[['target_temperature', 'target_power', 'target_safety']]
    
    model = RandomForestRegressor(n_estimators=100, random_state=42)
    model.fit(X, y)
    
    # Store model in our global dictionary
    ml_models["rf_model"] = model
    print("Startup: Model trained and ready to receive requests!")
    
    yield # The API runs and handles requests while paused here
    
    # Cleanup when shutting down the API
    ml_models.clear()
    print("Shutdown: Model removed from memory.")

# ==========================================
# 3. FASTAPI SETUP & DATA VALIDATION
# ==========================================
app = FastAPI(
    title="CPU Thermal Predictor API", 
    description="Predicts CPU temp, power, and safety score using a Random Forest.",
    version="1.0",
    lifespan=lifespan
)

# Pydantic model automatically validates incoming JSON requests
class TelemetryInput(BaseModel):
    cpu_load: float
    clock_frequency: float
    voltage: float
    peripheral_io: float
    fan_speed: float
    ambient_temp: float

# ==========================================
# 4. API ENDPOINTS
# ==========================================
@app.get("/health")
async def health_check():
    """Simple endpoint to verify the server is running."""
    return {"status": "active", "model_loaded": "rf_model" in ml_models}

@app.post("/predict")
async def predict_thermals(data: TelemetryInput):
    """
    Takes in real-time hardware telemetry and returns AI predictions.
    """
    model = ml_models.get("rf_model")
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

if __name__ == "__main__":
    # Run the server on port 8000
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)