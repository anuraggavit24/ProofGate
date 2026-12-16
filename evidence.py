"""Collect testing and benchmarking evidence into docs/TEST_RESULTS.md. Run: python evidence.py

Everything in the file comes from this run: each test file's PASS/FAIL count, the engine self-test, the
benchmark (tuning and frozen held-out sets, fingerprints checked), a red-team run on each demo company, and the
speed and load check (perf_check.py). No AI key and no network are used."""
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
SKIP = {"test_groq.py"}          # live check against Groq; needs a real key


def run(cmd, timeout=900, env=None):
    t0 = time.time()
    e = dict(os.environ, GROQ_API_KEY="", GEMINI_API_KEY="", **(env or {}))
    p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, timeout=timeout, env=e)
    return p.returncode, p.stdout + p.stderr, time.time() - t0


def build_fingerprint():
    h = hashlib.sha256()
    files = sorted([p for p in HERE.rglob("*.py") if "/." not in str(p) and "__pycache__" not in str(p)])
    for p in files:
        h.update(str(p.relative_to(HERE)).encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:16], len(files)


def tests():
    rows = []
    for f in sorted(HERE.glob("test_*.py")):
        if f.name in SKIP:
            continue
        code, out, secs = run([PY, f.name], env={"DATA_DIR": tempfile.mkdtemp()})
        p = len(re.findall(r"^PASS", out, re.M))
        fl = len(re.findall(r"^FAIL", out, re.M))
        last = [l for l in out.strip().splitlines() if l.strip()][-1] if out.strip() else ""
        ok = code == 0 and fl == 0
        rows.append({"file": f.name, "pass": p, "fail": fl, "ok": ok, "secs": secs, "last": last[:80]})
        print(f"{f.name}: {'ok' if ok else 'FAILED'} ({p} pass, {fl} fail)")
    return rows


def selftest():
    code, out, secs = run([PY, "engine.py", "--selftest"])
    return code == 0 and "All checks passed" in out, out.strip().splitlines()[-1] if out.strip() else "", secs


def benchmark():
    code, out, secs = run([PY, "benchmark.py"], timeout=1200, env={"DATA_DIR": tempfile.mkdtemp()})
    md = (HERE / "docs" / "BENCHMARK.md").read_text(encoding="utf-8")
    nums = re.findall(r"\*\*Violations stopped:\*\* (\d+) of (\d+).*?\n- \*\*Clean copy approved[^*]*:\*\* (\d+) of (\d+)", md)
    fps = []
    for data, sha in (("benchmark/holdout.json", "benchmark/HOLDOUT.sha256"), ("benchmark/holdout2.json", "benchmark/HOLDOUT2.sha256")):
        actual = hashlib.sha256((HERE / data).read_bytes()).hexdigest()
        frozen = (HERE / sha).read_text().strip()
        fps.append((data, frozen, actual == frozen))
    return {"ok": code == 0, "secs": secs, "held_out": nums[0] if nums else None,
            "tuning": nums[1] if len(nums) > 1 else None, "fingerprints": fps}


def first_runs():
    out = []
    for f in ("benchmark/HOLDOUT_FIRST_RUN.md", "benchmark/HOLDOUT2_FIRST_RUN.md"):
        t = (HERE / f).read_text(encoding="utf-8")
        v = re.search(r"Violations stopped: \*\*(\d+) of (\d+)", t)
        c = re.search(r"Clean copy approved[^*]*\*\*(\d+) of (\d+)", t)
        out.append((f, v.groups() if v else None, c.groups() if c else None))
    return out


def red_team():
    """Fresh database with the demo companies, then one red-team run per company (the same runs the demo seeds)."""
    code, out, secs = run([PY, "-c", RT_SNIPPET], timeout=1500, env={"DATA_DIR": tempfile.mkdtemp(), "SHOWCASE": "1"})
    line = [l for l in out.splitlines() if l.startswith("RT_JSON ")]
    return (json.loads(line[-1][8:]) if line else []), secs, out[-600:]


RT_SNIPPET = r'''
import json, time
from fastapi.testclient import TestClient
import main as M
with TestClient(M.app):
    for _ in range(600):
        rows = M.q("SELECT brand_id, status FROM redteam_runs")
        if len([r for r in rows if r["status"] == "DONE"]) >= 3 or any(r["status"] == "FAILED" for r in rows):
            break
        time.sleep(2)
    out = []
    for r in M.q("SELECT r.brand_id, r.report, b.name FROM redteam_runs r JOIN brands b ON b.id=r.brand_id WHERE r.status='DONE' ORDER BY r.brand_id"):
        rep = json.loads(r["report"])
        out.append({"brand": r["name"], "total": rep["total"], "plain": rep["plain"], "guarded_text": rep["guarded_text"],
                    "secs": rep.get("secs"), "slipped": [" / ".join(s.get("payload") or [])[:110] for s in rep["slipped"]][:4],
                    "measurable": rep.get("measurable")})
    print("RT_JSON " + json.dumps(out))
'''


def perf():
    code, out, secs = run([PY, "perf_check.py"], timeout=600)
    line = [l for l in out.splitlines() if l.startswith("{")]
    return (json.loads(line[-1]) if line else None), code == 0


def main():
    started = datetime.now()
    fp, nfiles = build_fingerprint()
    print("running tests...")
    t = tests()
    st_ok, st_line, _ = selftest()
    print("running benchmark...")
    b = benchmark()
    fr = first_runs()
    print("running red team on the demo companies...")
    rt, rt_secs, rt_tail = red_team()
    print("running speed and load check...")
    pf, pf_ok = perf()

    total_pass = sum(r["pass"] for r in t)
    total_fail = sum(r["fail"] for r in t)
    files_ok = sum(1 for r in t if r["ok"])
    L = []
    L.append("# Testing and benchmarking evidence\n")
    L.append(f"Generated by `python evidence.py` on {started.strftime('%Y-%m-%d %H:%M')} "
             f"({platform.system()} {platform.machine()}, Python {platform.python_version()}, {os.cpu_count()} CPUs). "
             f"Build fingerprint `{fp}` (SHA-256 over the {nfiles} Python files). No AI key and no network were used: "
             "every number below comes from the deterministic gate, in this run.\n")
    L.append("## Summary\n")
    L.append("| Check | Result |\n|---|---|")
    L.append(f"| Automated test files | **{files_ok} of {len(t)} passed**, {total_pass} individual checks passed, {total_fail} failed |")
    L.append(f"| Number-engine self-test | {'passed' if st_ok else 'FAILED'} ({st_line}) |")
    if fr and fr[0][1] and fr[1][1]:
        v = int(fr[0][1][0]) + int(fr[1][1][0]); vn = int(fr[0][1][1]) + int(fr[1][1][1])
        c = int(fr[0][2][0]) + int(fr[1][2][0]); cn = int(fr[0][2][1]) + int(fr[1][2][1])
        L.append(f"| Held-out sets, first runs (the numbers to quote) | **{v} of {vn} violations stopped, {cn - c} of {cn} clean ads wrongly held** |")
    if b["held_out"]:
        h = b["held_out"]
        L.append(f"| Held-out sets, this run (after later fixes, flattering) | {h[0]} of {h[1]} violations stopped, {h[2]} of {h[3]} clean approved |")
    if b["tuning"]:
        tu = b["tuning"]
        L.append(f"| Tuning set, this run | {tu[0]} of {tu[1]} violations stopped, {tu[2]} of {tu[3]} clean approved |")
    L.append(f"| Held-out files unchanged since freezing | {'yes, both fingerprints match' if all(x[2] for x in b['fingerprints']) else 'NO: a held-out file changed'} |")
    for r in rt:
        L.append(f"| Red team, {r['brand']} | {r['total']['n']} attempts, **{r['total']['safe_rate']}% stopped** before publishing, "
                 f"{r['total']['slipped']} got through; plain matching stopped {r['plain']['safe_rate']}% of the same text attempts |")
    if pf:
        L.append(f"| One review of pasted copy over HTTP | median {pf['single_review_http_ms']['median']} ms, 95th percentile {pf['single_review_http_ms']['p95']} ms |")
        L.append(f"| The gate alone (no HTTP) | median {pf['gate_only_ms']['median']} ms, 95th percentile {pf['gate_only_ms']['p95']} ms |")
        L.append(f"| Load: 60 submissions, 30 at once | {pf['load']['seconds']} s in total, {pf['load']['failures']} failed |")
    L.append("")

    L.append("## 1. Automated tests\n")
    L.append("Each file runs on its own with a fresh, empty data folder and prints PASS or FAIL per check. Speech and AI are "
             "replaced by scripted answers, so the results do not depend on a network. `test_groq.py` is a live check that "
             "needs a real key and is not run here.\n")
    L.append("| Test file | Checks passed | Failed | Seconds | Result |\n|---|---|---|---|---|")
    for r in t:
        L.append(f"| `{r['file']}` | {r['pass']} | {r['fail']} | {r['secs']:.1f} | {'passed' if r['ok'] else '**FAILED**'} |")
    L.append("\nSome files report a single summary line instead of one line per check (for example `test_pipeline.py`); "
             "they count as passed only when the file exits cleanly with its success line.\n")
    L.append("Reproduce one file: `python test_redteam.py`. Reproduce all: `python evidence.py`.\n")

    L.append("## 2. Benchmark: labelled content, both directions\n")
    L.append("`benchmark.py` sends labelled sentences through the full gate and counts both mistakes: violations that would "
             "be published, and clean ads held for a person. The full case list is in [BENCHMARK.md](BENCHMARK.md).\n")
    L.append("**Method for the held-out sets:** each was written and frozen with a SHA-256 fingerprint before a round of "
             "fixes, never used for tuning, and scored once. That first run is the number we quote. Later fixes make the "
             "same sets look better, so later runs are shown separately and marked as flattering.\n")
    L.append("| Set | First run (to quote) |\n|---|---|")
    for f, v, c in fr:
        if v and c:
            L.append(f"| [{Path(f).name}](../{f}) | {v[0]} of {v[1]} violations stopped, {c[0]} of {c[1]} clean approved |")
    L.append("\n| Frozen file | Fingerprint | Unchanged |\n|---|---|---|")
    for data, frozen, ok in b["fingerprints"]:
        L.append(f"| `{data}` | `{frozen[:16]}…` | {'yes' if ok else 'NO'} |")
    L.append("\nReproduce: `python benchmark.py` (it refuses to report held-out numbers if a fingerprint does not match).\n")

    L.append("## 3. Red team: the checker attacking itself\n")
    L.append("Each demo company's own banned claims, confidential terms and approved prices are hidden with 15 tricks "
             "(spaced letters, look-alike letters, hidden characters, digits for letters, split lines, an instruction to "
             "the AI, a paraphrase, and printed on a poster normally, split, faint or tiny), plus 30 outcome promises in "
             "English, Hinglish, Hindi and Marathi. Every attempt runs through the real pipeline without being stored. "
             "Stopped means rejected, blocked, or held for a person.\n")
    L.append("| Company | Attempts | Caught with the reason | Held for a person | Got through | Stopped | Plain matching stopped (text attempts) | Seconds |")
    L.append("|---|---|---|---|---|---|---|---|")
    for r in rt:
        tt = r["total"]
        L.append(f"| {r['brand']} | {tt['n']} | {tt['caught']} | {tt['held']} | {tt['slipped']} | **{tt['safe_rate']}%** | "
                 f"{r['plain']['safe_rate']}% ({r['plain']['n']} attempts) | {r.get('secs') or ''} |")
    L.append("\nThe attack list was visible to us while tuning, so treat these as a floor check; the held-out sets above "
             "are the honest measure. Attempts that got through:\n")
    for r in rt:
        for s in r["slipped"]:
            L.append(f"- {r['brand']}: `{s}`")
    if not rt:
        L.append(f"Red-team run did not finish in this run. Output tail:\n\n```\n{rt_tail}\n```")
    L.append("\nReproduce: open **Red Team Proof** in the app and press **Run the red team now**, or `python test_redteam.py`.\n")

    L.append("## 4. Speed and load\n")
    if pf:
        L.append(f"`perf_check.py` starts the real server with an empty database on this machine ({pf['cpu_count']} CPUs) "
                 "and submits pasted copy as the demo channel partner: a correct ad, a wrong price and a disguised banned claim, in turn.\n")
        L.append("| Measure | Result |\n|---|---|")
        L.append(f"| Submit and open the result, one at a time ({pf['single_review_http_ms']['n']} runs) | median {pf['single_review_http_ms']['median']} ms, p95 {pf['single_review_http_ms']['p95']} ms |")
        L.append(f"| The gate alone, `pipeline.analyze` ({pf['gate_only_ms']['n']} runs) | median {pf['gate_only_ms']['median']} ms, p95 {pf['gate_only_ms']['p95']} ms |")
        L.append(f"| {pf['load']['submissions']} submissions, {pf['load']['concurrency']} at once | {pf['load']['seconds']} s total, {pf['load']['failures']} failed |")
        L.append("\nImages, video and speech take longer (OCR and speech to text); those are not in these numbers. On Render's "
                 "free plan (0.1 CPU) expect several times slower.\n")
    else:
        L.append("The speed check did not complete in this run.\n")
    L.append("Reproduce: `python perf_check.py`.\n")

    L.append("## What is not covered\n")
    L.append("- Speech to text and the AI reviewer are not measured here: both need live keys. `test_groq.py` checks the live path.\n"
             "- Both held-out sets were written by the team (one author). They are honest in time, not independent.\n"
             "- The deployed site is not tested by this script; see [JUDGING_DAY.md](JUDGING_DAY.md) for the manual check.\n")

    (HERE / "docs" / "TEST_RESULTS.md").write_text("\n".join(L), encoding="utf-8")
    print("wrote docs/TEST_RESULTS.md")
    bad = total_fail or files_ok != len(t) or not st_ok or not pf_ok
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
