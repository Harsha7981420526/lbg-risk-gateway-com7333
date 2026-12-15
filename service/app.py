"""Risk-tiered scoring gateway for bank account applications (Assessment 2, Section 3).
Wraps the Section 4 model behind a REST API and applies the three autonomy tiers
from the Assessment 1 control loop: approve, review, hold."""
import json, time, threading
from pathlib import Path
from typing import Literal

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

BASE = Path(__file__).parent
MODEL = joblib.load(BASE / "model_gb.joblib")
META = json.loads((BASE / "model_meta.json").read_text())
FEATURES = META["features"]
THR_REVIEW, THR_HOLD = META["thr_review"], META["thr_hold"]
MISSING_COLS = ["prev_address_months_count", "current_address_months_count", "credit_risk_score",
                "bank_months_count", "session_length_in_minutes", "device_distinct_emails_8w"]

class Application(BaseModel):
    income: float = Field(ge=0, le=1)
    name_email_similarity: float = Field(ge=0, le=1)
    prev_address_months_count: int = Field(ge=-1)
    current_address_months_count: int = Field(ge=-1)
    customer_age: int = Field(ge=10, le=120)  # BAF stores age in decade bands starting at 10
    days_since_request: float = Field(ge=0)
    intended_balcon_amount: float
    payment_type: Literal["AA", "AB", "AC", "AD", "AE"]
    zip_count_4w: int = Field(ge=0)
    velocity_6h: float
    velocity_24h: float
    velocity_4w: float
    bank_branch_count_8w: int = Field(ge=0)
    date_of_birth_distinct_emails_4w: int = Field(ge=0)
    employment_status: Literal["CA", "CB", "CC", "CD", "CE", "CF", "CG"]
    credit_risk_score: int
    email_is_free: int = Field(ge=0, le=1)
    housing_status: Literal["BA", "BB", "BC", "BD", "BE", "BF", "BG"]
    phone_home_valid: int = Field(ge=0, le=1)
    phone_mobile_valid: int = Field(ge=0, le=1)
    bank_months_count: int = Field(ge=-1)
    has_other_cards: int = Field(ge=0, le=1)
    proposed_credit_limit: float = Field(ge=0)
    foreign_request: int = Field(ge=0, le=1)
    source: Literal["INTERNET", "TELEAPP"]
    session_length_in_minutes: float
    device_os: Literal["linux", "other", "windows", "x11", "macintosh"]
    keep_alive_session: int = Field(ge=0, le=1)
    device_distinct_emails_8w: int = Field(ge=-1)
    device_fraud_count: int = Field(ge=0)

class Decision(BaseModel):
    score: float
    tier: Literal["approve", "review", "hold"]
    action: str
    model_version: str

ACTIONS = {"approve": "Proceed automatically; log decision for audit.",
           "review": "Step-up verification, then colleague review if unresolved.",
           "hold": "Hold the application; a named colleague must decide."}

app = FastAPI(title="Application risk gateway", version="1.0.0")
_lock = threading.Lock()
STATS = {"requests": 0, "errors": 0, "approve": 0, "review": 0, "hold": 0, "latency_ms_sum": 0.0}

def to_frame(a: Application) -> pd.DataFrame:
    d = pd.DataFrame([a.model_dump()])
    for c in MISSING_COLS:
        d[c + "_missing"] = (d[c] == -1).astype(int)
        d[c] = d[c].replace(-1, np.nan)
    return d[FEATURES]

def tier_for(score: float) -> str:
    return "hold" if score >= THR_HOLD else "review" if score >= THR_REVIEW else "approve"

@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": MODEL is not None}

@app.post("/score", response_model=Decision)
def score(a: Application):
    t0 = time.perf_counter()
    try:
        s = float(MODEL.predict_proba(to_frame(a))[0, 1])
    except Exception as exc:
        with _lock: STATS["errors"] += 1
        raise HTTPException(status_code=500, detail="scoring failed") from exc
    tier = tier_for(s)
    with _lock:
        STATS["requests"] += 1; STATS[tier] += 1
        STATS["latency_ms_sum"] += (time.perf_counter() - t0) * 1000
    return Decision(score=round(s, 5), tier=tier, action=ACTIONS[tier], model_version="gb-2026-12")

@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    with _lock: s = dict(STATS)
    avg = s["latency_ms_sum"] / s["requests"] if s["requests"] else 0.0
    lines = [f"scoring_requests_total {s['requests']}", f"scoring_errors_total {s['errors']}",
             f"scoring_latency_ms_avg {avg:.3f}"] + [f'decisions_total{{tier="{t}"}} {s[t]}' for t in ("approve", "review", "hold")]
    return "\n".join(lines) + "\n"
