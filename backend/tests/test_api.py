"""API-level tests using FastAPI's TestClient."""

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

# A valid, in-range feature payload (a high-risk / fire sample).
FIRE_SAMPLE = {
    "mean_red": 0.73,
    "mean_green": 0.49,
    "mean_blue": 0.55,
    "red_blue_ratio": 1.32,
    "intensity_std": 0.26,
    "edge_density": 0.33,
    "smoke_whiteness": 0.71,
    "haze_index": 0.63,
    "hot_pixel_fraction": 0.36,
    "local_contrast": 0.7,
}


@pytest.fixture(scope="module")
def client():
    # `with` triggers the lifespan handler, which loads the model.
    with TestClient(create_app()) as c:
        yield c


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "healthy"
    assert body["model_loaded"] is True


def test_root_metadata(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["features"] == 10


def test_predict_returns_full_contract(client):
    r = client.post("/predict", json=FIRE_SAMPLE)
    assert r.status_code == 200
    body = r.json()
    for key in ("fire_detected", "fire_probability", "confidence", "risk_level", "message", "model_version"):
        assert key in body
    assert isinstance(body["fire_detected"], bool)
    assert 0.0 <= body["fire_probability"] <= 1.0
    assert 0.0 <= body["confidence"] <= 1.0
    assert body["risk_level"] in {"Low", "Moderate", "High", "Critical"}


def test_confidence_matches_predicted_class(client):
    body = client.post("/predict", json=FIRE_SAMPLE).json()
    if body["fire_detected"]:
        assert body["confidence"] == pytest.approx(body["fire_probability"], abs=1e-4)
    else:
        assert body["confidence"] == pytest.approx(1 - body["fire_probability"], abs=1e-4)


def test_out_of_range_rejected(client):
    bad = {**FIRE_SAMPLE, "mean_red": 120}  # old un-normalized scale
    assert client.post("/predict", json=bad).status_code == 422


def test_missing_field_rejected(client):
    incomplete = {k: v for k, v in FIRE_SAMPLE.items() if k != "haze_index"}
    assert client.post("/predict", json=incomplete).status_code == 422


def test_batch_prediction(client):
    r = client.post("/predict-batch", json={"samples": [FIRE_SAMPLE, FIRE_SAMPLE]})
    assert r.status_code == 200
    body = r.json()
    assert body["total_samples"] == 2
    assert len(body["results"]) == 2


def test_empty_batch_rejected(client):
    assert client.post("/predict-batch", json={"samples": []}).status_code == 422


def test_model_info_exposes_real_importance(client):
    body = client.get("/model-info").json()
    assert len(body["feature_importance"]) == 10
    importances = [f["importance"] for f in body["feature_importance"]]
    assert importances == sorted(importances, reverse=True)  # sorted desc


def test_process_time_header_present(client):
    r = client.get("/health")
    assert "X-Process-Time-Ms" in r.headers


def test_response_time_reported(client):
    r = client.post("/predict", json=FIRE_SAMPLE)
    assert float(r.headers["X-Process-Time-Ms"]) >= 0


# ----------------------------------------------------------- production hardening


def test_security_headers_present(client):
    r = client.get("/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "X-Request-ID" in r.headers


def test_request_id_echoed_when_provided(client):
    r = client.get("/health", headers={"X-Request-ID": "abc123"})
    assert r.headers["X-Request-ID"] == "abc123"


def test_metrics_endpoint_exposed(client):
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "http_request" in r.text  # prometheus exposition text


def test_api_key_required_when_configured():
    with TestClient(create_app(Settings(api_key="s3cret"))) as c:
        assert c.post("/predict", json=FIRE_SAMPLE).status_code == 401
        ok = c.post("/predict", json=FIRE_SAMPLE, headers={"X-API-Key": "s3cret"})
        assert ok.status_code == 200
        bad = c.post("/predict", json=FIRE_SAMPLE, headers={"X-API-Key": "wrong"})
        assert bad.status_code == 401


def test_rate_limit_enforced():
    with TestClient(create_app(Settings(rate_limit="2/minute"))) as c:
        assert c.post("/predict", json=FIRE_SAMPLE).status_code == 200
        assert c.post("/predict", json=FIRE_SAMPLE).status_code == 200
        assert c.post("/predict", json=FIRE_SAMPLE).status_code == 429


def test_docs_disabled_in_production():
    with TestClient(create_app(Settings(environment="production"))) as c:
        assert c.get("/docs").status_code == 404
