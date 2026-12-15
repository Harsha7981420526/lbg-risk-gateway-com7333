import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import pandas as pd
from fastapi.testclient import TestClient
import app as gw

client = TestClient(gw.app)
GOOD = dict(income=0.6, name_email_similarity=0.5, prev_address_months_count=-1, current_address_months_count=60,
            customer_age=35, days_since_request=0.02, intended_balcon_amount=-1.0, payment_type="AB", zip_count_4w=1200,
            velocity_6h=5000.0, velocity_24h=5200.0, velocity_4w=5100.0, bank_branch_count_8w=10,
            date_of_birth_distinct_emails_4w=8, employment_status="CA", credit_risk_score=150, email_is_free=0,
            housing_status="BC", phone_home_valid=1, phone_mobile_valid=1, bank_months_count=-1, has_other_cards=1,
            proposed_credit_limit=500.0, foreign_request=0, source="INTERNET", session_length_in_minutes=6.0,
            device_os="windows", keep_alive_session=1, device_distinct_emails_8w=1, device_fraud_count=0)

def test_health():
    assert client.get("/health").json() == {"status": "ok", "model_loaded": True}

def test_score_shape_and_tier():
    r = client.post("/score", json=GOOD); assert r.status_code == 200
    d = r.json(); assert 0 <= d["score"] <= 1 and d["tier"] in ("approve", "review", "hold")

def test_tier_boundaries():
    assert gw.tier_for(gw.THR_REVIEW - 1e-6) == "approve"
    assert gw.tier_for(gw.THR_REVIEW) == "review"
    assert gw.tier_for(gw.THR_HOLD) == "hold"

def test_rejects_bad_category_and_age():
    assert client.post("/score", json={**GOOD, "payment_type": "ZZ"}).status_code == 422
    assert client.post("/score", json={**GOOD, "customer_age": 5}).status_code == 422

def test_missing_field_rejected():
    bad = dict(GOOD); bad.pop("income"); assert client.post("/score", json=bad).status_code == 422

def test_service_matches_offline_scoring():
    """Same row through the API and through the model directly must agree (guards against feature drift)."""
    direct = float(gw.MODEL.predict_proba(gw.to_frame(gw.Application(**GOOD)))[0, 1])
    assert abs(client.post("/score", json=GOOD).json()["score"] - direct) < 1e-4

def test_metrics_exposed():
    client.post("/score", json=GOOD); assert "scoring_requests_total" in client.get("/metrics").text
