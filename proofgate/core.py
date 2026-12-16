"""Configuration, the FastAPI app and its middleware (sessions, CSRF same-origin check), the database, the
signed-in user, and the page shell every screen is drawn in.
"""
from envnum import env_float, env_int  # noqa: F401
import html
import sys
import json
import os
import re
import secrets
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.sessions import SessionMiddleware
import accounts as ACC
import jobs as JOBS
import learning as LRN
import ai_review as AIR
import generic as GEN
import importer as IMP
import formats as FMT
import assets as AST
import realestate as RE
import ui
import showcase as SHOW
from engine import (LAKH, UNITS)
import redteam as RT


#!/usr/bin/env python3
"""ProofGate web app (Round 2) - link ingestion, caption check, stricter auto-approval."""


ROOT = Path(__file__).resolve().parent.parent      # the project folder (main.py, demo_audio/, .env)


def _load_dotenv(path=ROOT / ".env"):
    """Read KEY=value lines from .env next to this file (no extra package needed).
    Settings already in the environment (Render, Docker, the start script) win."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        elif " #" in val:
            val = val.split(" #", 1)[0].rstrip()
        if key and val and not os.environ.get(key):
            os.environ[key] = val


_load_dotenv()

# short spelling seen in captions and titles, for example "Rs 90L"
UNITS.setdefault("l", LAKH)

DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "proofgate.db"
GROQ_KEY = os.environ.get("GROQ_API_KEY", "").strip().strip('"').strip("'")
MODE = os.environ.get("TRANSCRIBE_MODE", "groq")  # groq | local
LINKS_ENABLED = os.environ.get("LINKS_ENABLED", "1") == "1"
MAX_MB = 60
MAX_SECONDS = 180
VOICE_MIN_AVG = env_float("VOICE_MIN_AVG", 0.6)
VOICE_MAX_LOW = env_float("VOICE_MAX_LOW", 0.4)
THRESHOLD = 0.65
AV_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4a", ".mp3", ".wav", ".aac", ".ogg"}
ALLOWED = AV_EXT | FMT.IMAGE_EXT | FMT.DOC_EXT
LINK_HOSTS = ("youtube.com", "youtu.be", "instagram.com", "facebook.com", "fb.watch")
DEMO = {"admin": 1, "partner": 2, "freelancer": 3}
ROLE_LABEL = {"admin": "Builder / Brand Manager", "submitter": "Creator / Partner"}

# comparative and urgency claims that need supporting evidence
UNSUPPORTED = [
    "distress", "below market", "market se kam", "lowest price", "best price", "cheapest",
    "last few", "only few", "few units left", "limited units", "limited period", "hurry",
    "से कम प्राइस", "से कम कीमत", "मार्केट से कम", "सबसे कम", "सबसे सस्ता", "सिर्फ आज", "आखिरी मौका",
]

app = FastAPI(title="ProofGate")
def _secret_key():
    # never fall back to a guessable key: use SECRET_KEY, else a random key kept in the data folder
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    f = DATA_DIR / ".secret_key"
    if not f.exists():
        f.write_text(secrets.token_hex(32), encoding="utf-8")
    return f.read_text(encoding="utf-8").strip()


app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(SessionMiddleware, secret_key=_secret_key(), max_age=3 * 86400, same_site="lax")


@app.middleware("http")
async def same_origin_writes(request, call_next):
    """CSRF defence for every form at once: a write (POST, PUT, PATCH, DELETE) must come from this site.
    Browsers send Origin (or at least Referer) with every cross-site form post, so a page on another site cannot
    submit, approve or delete anything with the visitor's session. SameSite=Lax cookies are the second layer.
    Requests with neither header (scripts, health checks, the test client) carry no browser session risk."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        from urllib.parse import urlsplit
        allowed = {request.headers.get("host", "").lower()}
        pub = os.environ.get("PUBLIC_URL", "")
        if pub:
            allowed.add(urlsplit(pub).netloc.lower())
        for h in ("origin", "referer"):
            v = request.headers.get(h)
            if v and v != "null":
                if urlsplit(v).netloc.lower() not in allowed:
                    return HTMLResponse("This form was sent from another website, so it was refused.", status_code=403)
                break
            if v == "null":
                return HTMLResponse("This form was sent from another website, so it was refused.", status_code=403)
    return await call_next(request)


@app.exception_handler(OverflowError)
async def _too_big(request, exc):
    """An id far too large for the database (someone typing in the address bar) is simply 'not found'."""
    return HTMLResponse(ui.landing('<div class="u-form"><h1>Not found</h1>'
                                   '<p class="page-desc">That page does not exist.</p><p><a class="btn" href="/">Go to the start</a></p></div>'),
                        status_code=404)


@app.exception_handler(Exception)
async def _unexpected(request, exc):
    """Last safety net: a readable page instead of a bare server error. The details go to the server log."""
    import traceback
    traceback.print_exception(type(exc), exc, exc.__traceback__)
    return HTMLResponse(ui.landing('<div class="u-form"><h1>Something went wrong</h1>'
                                   '<p class="page-desc">This action could not be completed. Nothing was changed. Go back and try '
                                   'again; if it keeps happening, tell the company that invited you.</p>'
                                   '<p><a class="btn" href="/">Go to the start</a></p></div>'), status_code=500)

e = html.escape


# ------------------------------------------------------------------ database
def q(sql, args=()):
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(sql, args).fetchall()
    finally:
        con.close()


def ex(sql, args=()):
    con = sqlite3.connect(DB_PATH)
    try:
        cur = con.execute(sql, args)
        con.commit()
        return cur.lastrowid
    finally:
        con.close()


REG1 = {
    "brand": "Demo Developer", "project": "Demo Heights", "rera": "P00000000000",
    "configs": [{"name": "2 BHK", "price": 13000000}, {"name": "3 BHK", "price": 19000000}],
    "possession": "December 2028",
    "banned_phrases": ["guaranteed returns", "best in city", "price will double",
                       "100% safe", "no hidden charges"],
    "confidential": ["dealer commission", "internal discount", "unreleased project", "margin slab"],
    "allowed_contacts": ["9999999999"],
    "glossary": ["Demo Heights", "RERA", "BHK", "possession", "crore", "lakh",
                 "दीड कोटी", "सव्वा कोटी", "साडे तीन कोटी", "डेढ़ करोड़", "कोटी", "ताबा"],
}
REG2 = {
    "brand": "Sample Builders", "project": "Sample Residency", "rera": "P11111111111",
    "configs": [{"name": "1 BHK", "price": 6500000}, {"name": "2 BHK", "price": 9500000}],
    "possession": "June 2029",
    "banned_phrases": ["guaranteed returns", "price will double", "only today"],
    "confidential": ["dealer commission", "internal discount"],
    "allowed_contacts": ["8888888888"],
    "glossary": ["Sample Residency", "RERA", "BHK", "crore", "lakh", "कोटी", "लाख"],
}


def init_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS brands (id INTEGER PRIMARY KEY, name TEXT, registry TEXT);
    CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT, email TEXT, role TEXT, brand_id INTEGER);
    CREATE TABLE IF NOT EXISTS memberships (user_id INTEGER, brand_id INTEGER);
    CREATE TABLE IF NOT EXISTS submissions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, brand_id INTEGER, filename TEXT,
        sha256 TEXT, language TEXT, status TEXT, verdict TEXT, report TEXT, created_at TEXT,
        approval_id TEXT, decision_note TEXT, dispute_note TEXT);
    CREATE TABLE IF NOT EXISTS audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT, sub_id INTEGER, at TEXT, actor TEXT, action TEXT, note TEXT);
    """)
    try:
        con.execute("ALTER TABLE submissions ADD COLUMN source_url TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        con.execute("ALTER TABLE audit ADD COLUMN brand_id INTEGER")
    except sqlite3.OperationalError:
        pass
    if con.execute("SELECT COUNT(*) FROM brands").fetchone()[0] == 0:
        con.execute("INSERT INTO brands VALUES (1, ?, ?)", ("Demo Developer", json.dumps(REG1, ensure_ascii=False)))
        con.execute("INSERT INTO brands VALUES (2, ?, ?)", ("Sample Builders", json.dumps(REG2, ensure_ascii=False)))
        con.execute("INSERT INTO users VALUES (1, 'Builder Admin', 'admin@demo.test', 'admin', 1)")
        con.execute("INSERT INTO users VALUES (2, 'Rahul Realty (Channel Partner)', 'partner@demo.test', 'submitter', NULL)")
        con.execute("INSERT INTO users VALUES (3, 'Priya Freelance (Freelancer)', 'freelancer@demo.test', 'submitter', NULL)")
        con.execute("INSERT INTO memberships VALUES (2, 1)")
        con.execute("INSERT INTO memberships VALUES (3, 1)")
        con.execute("INSERT INTO memberships VALUES (3, 2)")
    con.execute("UPDATE users SET name='Priya Freelance (Freelancer)', email='freelancer@demo.test' "
                "WHERE id=3 AND name LIKE '%Fvideoanc%'")
    # the two demo companies start with the general and real estate starter rules, like a real signup would
    import packs as _packs
    for bid, bname in con.execute("SELECT id, name FROM brands WHERE id IN (1, 2)").fetchall():
        reg_ = json.loads(con.execute("SELECT registry FROM brands WHERE id=?", (bid,)).fetchone()[0] or "{}")
        changed = False
        if bname in ("Demo Developer", "Sample Builders") and reg_.get("packs_seeded") != 2:
            _packs.apply(reg_, ["real_estate"])
            reg_["packs_seeded"] = 2
            changed = True
        # Seed visual + a11y defaults once so paste demos light up Risk Radar spokes without manual setup.
        if bname == "Demo Developer" and reg_.get("assets_seeded") != 1:
            base = AST.config(reg_)
            base.update({
                "palette": base.get("palette") or ["#1F3A5F", "#F2A900"],
                "palette_names": base.get("palette_names") or ["navy", "gold", "blue", "yellow"],
                "check_palette": True if base.get("palette") else base.get("check_palette", False),
                "check_color_words": True,
                "check_text_a11y": True,
                "fonts": base.get("fonts") or ["Montserrat", "Open Sans"],
                "visual_donts": base.get("visual_donts") or ["comic sans", "neon pink"],
                "visual_dos": base.get("visual_dos") or ["navy headlines", "generous whitespace"],
                "logo_name": base.get("logo_name") or "Demo Developer",
                "require_logo_mention": False,
                "require_alt_text": True,
                "wall_text_chars": int(base.get("wall_text_chars") or 600),
            })
            reg_["assets"] = base
            reg_["assets_seeded"] = 1
            changed = True
        if changed:
            con.execute("UPDATE brands SET registry=? WHERE id=?", (json.dumps(reg_, ensure_ascii=False), bid))
    con.commit()
    con.close()


init_db()
RE.setup(DB_PATH)
RE.seed_if_empty()
LRN.setup(DB_PATH)
AIR.setup(DB_PATH)
GEN.setup(DB_PATH)
IMP.setup(DB_PATH)
ACC.setup(DB_PATH)
# demo memberships were created before roles were stored: Rahul is a channel partner, Priya a freelancer
ex("UPDATE memberships SET kind='partner' WHERE user_id=2 AND kind IS NULL")
ex("UPDATE memberships SET kind='freelancer' WHERE user_id=3 AND kind IS NULL")
JOBS.setup(DB_PATH)
RT.setup(DB_PATH)


def log(sid, actor, action, note="", brand_id=None):
    ex("INSERT INTO audit (sub_id, at, actor, action, note, brand_id) VALUES (?,?,?,?,?,?)",
       (sid, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), actor, action, note, brand_id))


def me(request):
    uid = request.session.get("uid")
    if not uid:
        return None
    rows = q("SELECT * FROM users WHERE id=?", (uid,))
    if not rows:
        return None
    if rows[0]["pw_hash"] and int(request.session.get("pv", 0)) != int(rows[0]["pw_version"] or 0):
        request.session.clear()            # the password was changed or reset: older sessions end
        return None
    return rows[0]


def get_sub(sid):
    rows = q("""SELECT s.*, u.name AS uname, b.name AS bname FROM submissions s
                JOIN users u ON u.id=s.user_id JOIN brands b ON b.id=s.brand_id WHERE s.id=?""", (sid,))
    return rows[0] if rows else None


def can_view(u, s):
    return (u["role"] == "admin" and s["brand_id"] == u["brand_id"]) or s["user_id"] == u["id"]


def new_approval_id():
    return f"BG-{datetime.now().year}-{secrets.token_hex(3).upper()}"


# ---------------------------------------------------------------------- pages
LANG_LABEL = {"mr": "Marathi", "hi": "Hindi", "en": "English", "auto": "Auto-detect"}
QUEUE_STATUSES = ("SUPERVISION", "DISPUTED")
APPROVED_STATUSES = ("APPROVED", "AUTO_APPROVED")
REJECTED_STATUSES = ("REJECTED", "BLOCKED", "REJECTED_FINAL")
PAGE_SIZE = 15

SUB_SQL = """SELECT s.*, u.name AS uname, b.name AS bname FROM submissions s
             JOIN users u ON u.id=s.user_id JOIN brands b ON b.id=s.brand_id """


def user_brands(u):
    return q("SELECT b.* FROM brands b JOIN memberships m ON m.brand_id=b.id WHERE m.user_id=? ORDER BY b.id",
             (u["id"],))


def current_company(request, u):
    """The company a submitter is working in. Always one of their own memberships."""
    ids = [b["id"] for b in user_brands(u)]
    if not ids:
        return None
    cid = request.session.get("company") if request is not None else None
    return cid if cid in ids else ids[0]


def page(title, body, user=None, active="", crumbs=None, request=None):
    if not user:
        return HTMLResponse(ui.landing(body))
    flash = request.session.pop("flash", "") if request is not None else ""
    company, queue_n = None, 0
    if user["role"] == "submitter":
        company = (current_company(request, user), [(b["id"], b["name"]) for b in user_brands(user)])
    else:
        queue_n = q("SELECT COUNT(*) AS c FROM submissions WHERE brand_id=? AND status IN ('SUPERVISION','DISPUTED')",
                    (user["brand_id"],))[0]["c"]
    demo = [] if user["pw_hash"] else [(k, lbl, demo_uid(k) == user["id"]) for k, lbl in
                                       (("admin", "Builder"), ("foods", "Food Brand"), ("partner", "Channel Partner"),
                                        ("freelancer", "Freelancer")) if demo_uid(k)]
    general = False
    if user["role"] == "admin" and user["brand_id"]:
        try:
            general = load_reg(user).get("domain", "property") != "property"
        except Exception:
            general = False
    return HTMLResponse(ui.shell(title, body, user, ROLE_LABEL[user["role"]], active, crumbs,
                                 queue_n, company, flash, demo, general))


def err_page(u, msg, request=None):
    back = "/submit" if u["role"] == "submitter" else "/"
    body = (ui.page_header("Could not complete this request")
            + ui.alert(e(msg), "bad", "Something went wrong.")
            + f'<p class="u-mt20"><a class="btn" href="{back}">Go back</a></p>')
    return page("Could not complete", body, u, "", [("Error", None)], request)


def rep_of(row):
    try:
        return json.loads(row["report"] or "{}")
    except (TypeError, ValueError):
        return {}


def _sfx(html_, suffix):
    """Make ids and label targets unique when the same field group is repeated in several forms on one page."""
    return re.sub(r'(?<![\w-])(id|for)="([A-Za-z_]+)"', lambda m: f'{m.group(1)}="{m.group(2)}-{suffix}"', html_)


def lang_attr(text, rep=None):
    """lang attribute for quoted Devanagari text, so screen readers pronounce Marathi and Hindi correctly."""
    if any("ऀ" <= ch <= "ॿ" for ch in text):
        code = "mr" if (rep or {}).get("language") == "mr" else "hi"
        return f' lang="{code}"'
    return ""


def timeline_card(request, rows, path):
    """Submissions and rejections per day, from real created_at stamps."""
    from datetime import date, timedelta
    span = 30 if request.query_params.get("days") == "30" else 7
    days = [date.today() - timedelta(days=i) for i in range(span - 1, -1, -1)]
    every = Counter((r["created_at"] or "")[:10] for r in rows)
    bad = Counter((r["created_at"] or "")[:10] for r in rows if r["status"] in REJECTED_STATUSES)
    labels = [d.strftime("%a" if span == 7 else "%d %b") for d in days]
    toggle = "".join(f'<a href="{path}?days={k}"{" aria-current=true" if k == span else ""}>{k} days</a>' for k in (7, 30))
    chart = ui.line_chart(labels, [("Submitted", [every[d.isoformat()] for d in days], "s-main"),
                                   ("Rejected", [bad[d.isoformat()] for d in days], "s-bad")], f"Last {span} days")
    return ui.card("Submission timeline", chart, actions=f'<nav class="segments" aria-label="Timeline range">{toggle}</nav>')


def latest_highlight(kind, rows, statuses, empty, tone=""):
    """Highlight for the newest submission in `statuses` (rows are newest first)."""
    r = next((r for r in rows if r["status"] in statuses), None)
    if not r:
        return ui.highlight(kind, empty, "Nothing to open yet", "/reviews", tone)
    return ui.highlight(kind, r["filename"] or "Untitled", f'#{r["id"]} by {r["uname"]}', f'/s/{r["id"]}', tone)


def count_of(n, word):
    """'1 violation', '2 violations'."""
    return f"{n} {word}{'' if n == 1 else 's'}"


def risk_badge(rep):
    order = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    sev = [f.get("severity", "LOW") for f in rep.get("findings", [])]
    if not sev:
        return ui.badge("No findings", "ok", "check-circle")
    top = max(sev, key=lambda s: order.index(s) if s in order else 0)
    tone = {"CRITICAL": "bad", "HIGH": "bad", "MEDIUM": "warn"}.get(top, "neutral")
    return ui.badge(f"{top.title()} risk", tone, "alert" if tone != "neutral" else "info")


def sub_table(rows, show_user=True, label="Submissions", review_label="Review", compact=False):
    if not rows:
        return ui.empty("Nothing here yet", "Submissions will appear here as soon as they are made.")
    heads = ["Submission"] + (["Creator"] if show_user else []) + ([] if compact else ["Company"]) + ["Submitted", "Findings", "Status", "Action"]
    out = []
    for r in rows:
        rep = rep_of(r)
        link = f' {ui.icon("link", 14)}' if r["source_url"] else ""
        fname = e(r["filename"] or "Untitled")
        cells = [f'<a href="/s/{r["id"]}"><b>#{r["id"]}</b></a>{link}<span class="trunc" title="{fname}">{fname}</span>']
        if show_user:
            cells.append(ui.avatar(r["uname"]) + e(r["uname"]))
        n = f'{count_of(rep.get("flags", 0), "violation")}, {rep.get("supervision", 0)} to check'
        cells += ([] if compact else [e(r["bname"])]) + [f'<span class="muted">{e(r["created_at"])}</span>',
                  f'{risk_badge(rep)}<br><span class="muted">{n}</span>', ui.chip(r["status"]),
                  f'<a class="btn sm {"" if r["status"] in QUEUE_STATUSES and show_user else "secondary"}" '
                  f'href="/s/{r["id"]}" aria-label="{review_label if (r["status"] in QUEUE_STATUSES and show_user) else "View"} submission {r["id"]}">'
                  f'{review_label if (r["status"] in QUEUE_STATUSES and show_user) else "View"}</a>']
        out.append(cells)
    return ui.table(heads, out, label)


def demo_uid(key):
    if key == "foods":
        r = SHOW.foods_admin(sys.modules["main"])
        return r["id"] if r else None
    return DEMO.get(key)


def load_reg(u):
    return json.loads(q("SELECT registry FROM brands WHERE id=?", (u["brand_id"],))[0]["registry"])
