"""Speed and load check. Run: python perf_check.py

Starts the real server (uvicorn) on a free port with an empty data folder, signs in as the demo channel partner
and measures:
  1. one review of pasted copy, end to end over HTTP (submit + decision), 30 times, median and 95th percentile;
  2. 60 submissions sent 30 at a time, total time and failures;
  3. the gate alone (pipeline.analyze on the same text, no HTTP), 200 times.
No AI key and no network are used. Prints a JSON summary on the last line."""
import json
import os
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
TEXTS = [
    "Demo Heights in Wakad, Pune: 2 BHK at 1.3 crore. Possession December 2028.",
    "Demo Heights in Wakad, Pune: 2 BHK at 1.5 crore. Book today.",
    "Demo Heights in Wakad, Pune: 2 BHK at 1.3 crore. g u a r a n t e e d returns on every flat.",
]


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def pct(values, q):
    v = sorted(values)
    return v[min(len(v) - 1, int(round(q * (len(v) - 1))))]


def session(base):
    s = requests.Session()
    s.get(base + "/enter/partner", timeout=30)
    return s


def submit(s, base, text):
    t0 = time.perf_counter()
    r = s.post(base + "/upload_text", data={"brand_id": "1", "text": text, "title": "perf"},
               allow_redirects=False, timeout=60)
    loc = r.headers.get("location", "")
    ok = r.status_code in (302, 303) and "/s/" in loc
    if ok:
        page = s.get(base + loc, timeout=60)
        ok = page.status_code == 200
    return ok, (time.perf_counter() - t0) * 1000


def main():
    data = tempfile.mkdtemp()
    port = free_port()
    env = dict(os.environ, DATA_DIR=data, SHOWCASE="0", UPLOADS_PER_HOUR="100000", GROQ_API_KEY="", GEMINI_API_KEY="")
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port", str(port), "--log-level", "warning"],
                           cwd=HERE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(120):
            try:
                if requests.get(base + "/", timeout=2).status_code == 200:
                    break
            except requests.RequestException:
                time.sleep(0.5)
        s = session(base)
        submit(s, base, TEXTS[0])                                      # warm-up
        single = [submit(s, base, TEXTS[i % 3])[1] for i in range(30)]

        sessions = [session(base) for _ in range(30)]
        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=30) as ex:
            res = list(ex.map(lambda i: submit(sessions[i % 30], base, TEXTS[i % 3]), range(60)))
        load_secs = time.perf_counter() - t0
        failures = sum(1 for ok, _ in res if not ok)
    finally:
        srv.terminate()
        srv.wait(timeout=20)

    os.environ["DATA_DIR"] = tempfile.mkdtemp()
    sys.path.insert(0, HERE)
    import main as M
    from fastapi.testclient import TestClient
    with TestClient(M.app):
        reg = json.loads(M.q("SELECT registry FROM brands WHERE id=1")[0]["registry"])
        u = M.q("SELECT * FROM users WHERE id=2")[0]
        gate = []
        for i in range(200):
            t0 = time.perf_counter()
            M.pipeline.analyze(u, 1, [], TEXTS[i % 3], reg, use_lessons=False)
            gate.append((time.perf_counter() - t0) * 1000)

    out = {
        "single_review_http_ms": {"n": 30, "median": round(statistics.median(single), 1), "p95": round(pct(single, 0.95), 1)},
        "load": {"submissions": 60, "concurrency": 30, "seconds": round(load_secs, 2), "failures": failures},
        "gate_only_ms": {"n": 200, "median": round(statistics.median(gate), 2), "p95": round(pct(gate, 0.95), 2)},
        "cpu_count": os.cpu_count(),
    }
    print("single review over HTTP: median %.1f ms, p95 %.1f ms" % (out["single_review_http_ms"]["median"], out["single_review_http_ms"]["p95"]))
    print("60 submissions, 30 at once: %.2f s, %d failed" % (load_secs, failures))
    print("gate alone: median %.2f ms, p95 %.2f ms" % (out["gate_only_ms"]["median"], out["gate_only_ms"]["p95"]))
    print(json.dumps(out))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
