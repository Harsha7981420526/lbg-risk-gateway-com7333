import sys, time, threading, httpx, pandas as pd
df = pd.read_csv("../data/Base.csv", nrows=20000); df = df[df.month >= 0].head(500)
rows = df.drop(columns=["fraud_bool", "month"]).to_dict("records")
stop = time.time() + int(sys.argv[1]); cnt = [0, 0]
def w(i):
    with httpx.Client(timeout=30) as c:
        k = i
        while time.time() < stop:
            r = c.post("http://127.0.0.1:8080/score", json=rows[k % 500]); k += 7; cnt[0 if r.status_code == 200 else 1] += 1
ts = [threading.Thread(target=w, args=(i,)) for i in range(int(sys.argv[2]))]
[t.start() for t in ts]; [t.join() for t in ts]; print("ok", cnt[0], "errors", cnt[1])
