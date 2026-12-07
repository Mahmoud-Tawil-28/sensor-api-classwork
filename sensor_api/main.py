from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, field_validator
from typing import Optional
from collections import deque
import statistics
import html

app = FastAPI()

# Bounded so an unauthenticated client cannot exhaust memory by POSTing in a
# loop; the oldest reading is evicted once the cap is reached.
MAX_READINGS = 10_000

readings_store = deque(maxlen=MAX_READINGS)
next_id = 1


class Reading(BaseModel):
    sensor_id: str = Field(..., min_length=1, max_length=20)
    value: float = Field(..., ge=-1000, le=1000)
    unit: str

    @field_validator('unit')
    @classmethod
    def validate_unit(cls, v):
        if v not in ['C', '%', 'V']:
            raise ValueError('unit must be C, %, or V')
        return v


class ReadingResponse(BaseModel):
    id: int
    sensor_id: str
    value: float
    unit: str


@app.post("/readings", status_code=201, response_model=ReadingResponse)
def create_reading(reading: Reading):
    global next_id
    new_reading = {
        "id": next_id,
        "sensor_id": reading.sensor_id,
        "value": reading.value,
        "unit": reading.unit
    }
    readings_store.append(new_reading)
    next_id += 1
    return new_reading


@app.get("/readings", response_model=list[ReadingResponse])
def get_readings(sensor_id: Optional[str] = Query(None, max_length=20)):
    if sensor_id:
        return [r for r in readings_store if r["sensor_id"] == sensor_id]
    return readings_store


@app.get("/stats/{sensor_id}")
def get_stats(sensor_id: str):
    readings = [r for r in readings_store if r["sensor_id"] == sensor_id]
    if not readings:
        raise HTTPException(status_code=404, detail="Sensor not found")

    values = [r["value"] for r in readings]
    return {
        "count": len(values),
        "min": min(values),
        "max": max(values),
        "mean": round(statistics.mean(values), 2)
    }


@app.get("/", response_class=HTMLResponse)
def dashboard():
    # Get last 10 readings, newest first
    recent = sorted(readings_store, key=lambda r: r["id"], reverse=True)[:10]

    rows = "".join(
        f"<tr><td>{r['id']}</td><td>{html.escape(r['sensor_id'])}</td>"
        f"<td>{r['value']}</td><td>{r['unit']}</td></tr>"
        for r in recent
    )

    return f"""
    <html>
    <head>
        <title>Sensor Dashboard</title>
        <meta http-equiv="refresh" content="5">
    </head>
    <body>
        <h1>Sensor Readings</h1>
        <table border="1">
            <tr><th>ID</th><th>Sensor ID</th><th>Value</th><th>Unit</th></tr>
            {rows}
        </table>
    </body>
    </html>
    """
