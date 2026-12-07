from fastapi.testclient import TestClient
from sensor_api.main import app, readings_store

client = TestClient(app)


def clear_store():
    """Clear readings before each test"""
    readings_store.clear()


def test_A1_empty_store_post_creates_reading():
    """A1: Empty store, POST {t1, 21.5, C} -> 201, id 1, and GET /readings has it."""
    clear_store()

    response = client.post("/readings", json={
        "sensor_id": "t1",
        "value": 21.5,
        "unit": "C"
    })
    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["sensor_id"] == "t1"
    assert data["value"] == 21.5
    assert data["unit"] == "C"

    # Verify GET returns it
    get_response = client.get("/readings")
    assert len(get_response.json()) == 1
    assert get_response.json()[0]["id"] == 1


def test_A2_invalid_unit_returns_422():
    """A2: unit "F" -> 422."""
    clear_store()

    response = client.post("/readings", json={
        "sensor_id": "t1",
        "value": 21.5,
        "unit": "F"
    })
    assert response.status_code == 422


def test_A3_missing_value_returns_422():
    """A3: value missing -> 422."""
    clear_store()

    response = client.post("/readings", json={
        "sensor_id": "t1",
        "unit": "C"
    })
    assert response.status_code == 422


def test_A4_value_out_of_range_returns_422():
    """A4: value 5000 -> 422."""
    clear_store()

    response = client.post("/readings", json={
        "sensor_id": "t1",
        "value": 5000,
        "unit": "C"
    })
    assert response.status_code == 422


def test_A5_get_readings_filters_by_sensor_id():
    """A5: After t1 21.5 C, h1 40 %, t1 22.5 C: GET /readings?sensor_id=t1 -> values [21.5, 22.5]."""
    clear_store()

    # Create readings
    client.post("/readings", json={"sensor_id": "t1", "value": 21.5, "unit": "C"})
    client.post("/readings", json={"sensor_id": "h1", "value": 40, "unit": "%"})
    client.post("/readings", json={"sensor_id": "t1", "value": 22.5, "unit": "C"})

    # Query for t1
    response = client.get("/readings?sensor_id=t1")
    readings = response.json()

    assert len(readings) == 2
    assert readings[0]["value"] == 21.5
    assert readings[1]["value"] == 22.5
    assert all(r["sensor_id"] == "t1" for r in readings)


def test_A6_stats_endpoint_calculates_correctly():
    """A6: After t1 20, 22, 27: GET /stats/t1 -> count 3, min 20, max 27, mean 23.0."""
    clear_store()

    # Create readings
    client.post("/readings", json={"sensor_id": "t1", "value": 20, "unit": "C"})
    client.post("/readings", json={"sensor_id": "t1", "value": 22, "unit": "C"})
    client.post("/readings", json={"sensor_id": "t1", "value": 27, "unit": "C"})

    # Get stats
    response = client.get("/stats/t1")
    stats = response.json()

    assert stats["count"] == 3
    assert stats["min"] == 20
    assert stats["max"] == 27
    assert stats["mean"] == 23.0


def test_A7_unknown_sensor_returns_404():
    """A7: GET /stats/nope -> 404."""
    clear_store()

    response = client.get("/stats/nope")
    assert response.status_code == 404


def test_A8_dashboard_escapes_html():
    """A8: After sensor_id "<b>x</b>": the dashboard shows the text &lt;b&gt;x&lt;/b&gt;, not bold text."""
    clear_store()

    # Create reading with HTML in sensor_id
    client.post("/readings", json={
        "sensor_id": "<b>x</b>",
        "value": 21.5,
        "unit": "C"
    })

    # Get dashboard
    response = client.get("/")
    html_content = response.text

    # Check that it contains escaped HTML
    assert "&lt;b&gt;x&lt;/b&gt;" in html_content
    # Make sure it's not rendering as actual HTML
    assert "<b>x</b>" not in html_content.replace("&lt;b&gt;x&lt;/b&gt;", "")
