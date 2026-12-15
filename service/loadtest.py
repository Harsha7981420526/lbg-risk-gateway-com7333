import json, time, statistics as st, sys
from concurrent.futures import ThreadPoolExecutor
import pandas as pd, httpx
df = pd.read_csv("../data/Base.csv"); df = df[df.month >= 6].sample(2000, random_state=1)
y = df.fraud_bool.values
rows = df.drop(columns=["fraud_bool", "month"]).to_dict("records")
URL = "http://127.0.0.1:8000/score"
def one(c, r):
    t = time.perf_counter(); resp = c.post(URL, json=r); return (time.perf_counter() - t) * 1000, resp.status_code, resp.json()
out = {}
with httpx.Client(timeout=10) as c:
    seq = [one(c, r) for r in rows[:1000]]
lat = [s[0] for s in seq]
out["sequential_1000"] = {"p50_ms": st.median(lat), "p95_ms": sorted(lat)[949], "p99_ms": sorted(lat)[989], "errors": sum(s[1] != 200 for s in seq)}
def worker(chunk):
    with httpx.Client(timeout=30) as c: return [one(c, r) for r in chunk]
for n in (4, 8):
    t0 = time.perf_counter()
    with ThreadPoolExecutor(n) as ex: res = sum(ex.map(worker, [rows[i::n] for i in range(n)]), [])
    el = time.perf_counter() - t0; l = [x[0] for x in res]
    out[f"concurrent_{n}_clients_2000"] = {"throughput_rps": len(res) / el, "p50_ms": st.median(l), "p95_ms": sorted(l)[int(.95 * len(l))], "errors": sum(x[1] != 200 for x in res)}
with httpx.Client(timeout=10) as c: dec = [c.post(URL, json=r).json()["tier"] for r in rows]
tab = pd.crosstab(pd.Series(dec, name="tier"), pd.Series(y, name="fraud"))
tab["n"] = tab.sum(axis=1); tab["fraud_rate"] = tab[1] / tab["n"]
out["tier_table_2000_sample"] = json.loads(tab.to_json(orient="index"))
json.dump(out, open("../evidence/service_loadtest.json", "w"), indent=1); print(json.dumps(out, indent=1))
