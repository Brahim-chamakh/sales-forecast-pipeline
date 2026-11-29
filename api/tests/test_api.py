from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_version():
    response = client.get("/version")
    assert response.status_code == 200
    body = response.json()
    assert body["api_version"] == "1.0.0"
    assert "model_version" in body


def test_predict_success():
    payload = {
        "products": [
            {
                "product_id": "85123A",
                "units_1w_ago": 120,
                "units_2w_ago": 95,
                "units_3w_ago": 110,
                "units_4w_ago": 88,
            }
        ]
    }
    response = client.post("/predict", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["model_version"]
    assert len(body["forecasts"]) == 1
    assert body["forecasts"][0]["product_id"] == "85123A"


def test_predict_invalid_input_returns_422():
    payload = {"products": [{"product_id": "85123A", "units_1w_ago": -5}]}
    response = client.post("/predict", json=payload)
    assert response.status_code == 422


def test_predict_missing_body_returns_422():
    response = client.post("/predict")
    assert response.status_code == 422


def test_metrics_tracks_calls():
    before = client.get("/metrics").json()["calls"]
    client.post(
        "/predict",
        json={
            "products": [
                {
                    "product_id": "10002",
                    "units_1w_ago": 10,
                    "units_2w_ago": 10,
                    "units_3w_ago": 10,
                    "units_4w_ago": 10,
                }
            ]
        },
    )
    after = client.get("/metrics").json()["calls"]
    assert after == before + 1
