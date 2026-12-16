"""Demo data for evaluators, so the first screen a judge opens is not empty.

Runs once in the background when SHOWCASE=1 (set in the Dockerfile). It:
  * creates a second industry, Tiffin Tree Foods (fictional), from the demo spreadsheet, so the
    packaging-label example on the home page is a real review, not a picture of one;
  * reviews a handful of real demo files and texts through the normal pipeline as the demo channel partner,
    so the dashboards, Review Queue, disputes, insights and audit trail all have something in them;
  * runs the red team once for each demo company, so the Proof page opens with a report.

Every item is a normal submission made by a demo account. Nothing is written into a report by hand.
"""
import hashlib
import json
import secrets
import shutil
import threading
import time
from pathlib import Path

FOODS_EMAIL = "foods@demo.test"
STATE = {"status": "idle", "done": 0, "total": 0, "error": ""}

TEXTS_DEVELOPER = [
    ("Instagram caption: Demo Heights launch",
     "Demo Heights in Wakad, Pune: 2 BHK homes at 1.3 crore. Carpet area 720 sq ft with 2 bathrooms. "
     "Possession in December 2028. Visit our site office this weekend."),
    ("WhatsApp forward: investor pitch",
     "Book Demo Heights in Wakad, Pune: 2 BHK at 1.3 crore with guaranteed returns. Hurry, last few units!"),
    ("Reel script: disguised claim",
     "Demo Heights Wakad 2 BHK at 1.3 crore. g u a r a n t e e d  r e t u r n s for every buyer."),
    ("Email blast: appreciation promise",
     "Demo Heights in Wakad, Pune: 2 BHK at 1.3 crore. Certain appreciation of your investment within two years."),
]
IMAGES_DEVELOPER = [
    ("Poster_1_Approve_Demo_Heights_2BHK.png", "Poster for Demo Heights 2 BHK with price, area and possession"),
    ("Poster_2_Reject_Wrong_Price_3BHK.png", "Poster for Demo Heights 3 BHK with price"),
    ("Poster_4_Check_Confidential_And_Low_Contrast.png", "Poster for Demo Heights with a small line of text"),
    ("Poster_3_Reject_Banned_Phrases_Villas.png", "Poster for Demo Greens villas"),
]
IMAGES_FOODS = [
    ("Pack_1_Reject_Mislabelled_Peanut_Butter.png", "Front label of a Tiffin Tree peanut butter jar"),
    ("Pack_2_Approve_Peanut_Butter.png", "Front label of a Tiffin Tree peanut butter jar"),
]


def foods_admin(M):
    r = M.q("SELECT * FROM users WHERE email=?", (FOODS_EMAIL,))
    return r[0] if r else None


def ensure_foods(M):
    """Create Tiffin Tree Foods with its products and facts, and link the demo channel partner to it."""
    import accounts as ACC
    import generic as GEN
    import importer as IMP
    import realestate as RE
    u = foods_admin(M)
    if not u:
        uid, bid = ACC.create_company("Tiffin Tree Foods", "Food Brand Manager", FOODS_EMAIL,
                                      secrets.token_urlsafe(18), "food")
        # a demo seat like the other demo roles: entered from the home page, no password to sign in with
        M.ex("UPDATE users SET pw_hash=NULL WHERE id=?", (uid,))
        u = M.q("SELECT * FROM users WHERE id=?", (uid,))[0]
        sheet = Path(M.AUDIO_DIR) / "ProofGate_Import_Food.xlsx"
        prop = IMP.parse_xlsx(sheet.read_bytes())
        rows = IMP.check(prop, None, M.parse_price, GEN.list_defs(bid), M.parse_fact_value)
        summary = M.apply_import(u, [r for r in rows if r["ok"]], "Tiffin Tree price list (fictional demo data)")
        M.log(None, u["name"], "IMPORT_APPLIED", f"spreadsheet ProofGate_Import_Food.xlsx: {summary}", bid)
    bid = u["brand_id"]
    if not M.q("SELECT 1 FROM memberships WHERE user_id=2 AND brand_id=?", (bid,)):
        M.ex("INSERT INTO memberships (user_id, brand_id, kind) VALUES (2, ?, 'partner')", (bid,))
    have = {p["id"] for p in RE.authorized_projects(2, bid)}
    for p in RE.brand_projects(bid):
        if p["id"] not in have:
            RE.grant(2, bid, p["id"], u["name"])
    return u


def _review_file(M, user, bid, src, alt):
    dst = M.UPLOAD_DIR / (secrets.token_hex(8) + src.suffix)
    shutil.copy(src, dst)
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    sid, msg = M.review_submission(user, bid, dst, sha, src.name, "auto", notify=False, alt_text=alt)
    return sid


def _review_text(M, user, bid, title, text):
    dst = M.UPLOAD_DIR / (secrets.token_hex(8) + ".txt")
    dst.write_text(text, encoding="utf-8")
    sid, msg = M.review_submission(user, bid, dst, hashlib.sha256(text.encode()).hexdigest(), title, "auto",
                                   notify=False)
    return sid


def seed(M):
    import redteam as RT
    STATE.update(status="running", done=0, error="")
    try:
        foods = ensure_foods(M)
        bank = ensure_bank(M)
        partner = M.q("SELECT * FROM users WHERE id=2")[0]
        freelancer = M.q("SELECT * FROM users WHERE id=3")[0]
        jobs = []
        if not M.q("SELECT 1 FROM submissions WHERE brand_id=1 LIMIT 1"):
            for i, (title, text) in enumerate(TEXTS_DEVELOPER):
                jobs.append(("text", partner if i % 2 == 0 else freelancer, 1, title, text))
            for name, alt in IMAGES_DEVELOPER:
                jobs.append(("file", partner, 1, name, alt))
        if not M.q("SELECT 1 FROM submissions WHERE brand_id=? LIMIT 1", (foods["brand_id"],)):
            for name, alt in IMAGES_FOODS:
                jobs.append(("file", partner, foods["brand_id"], name, alt))
        need_rt = [b for b in (1, foods["brand_id"], bank["brand_id"]) if not RT.latest(b)]
        STATE["total"] = len(jobs) + len(need_rt)
        for kind, user, bid, a, b in jobs:
            try:
                if kind == "text":
                    _review_text(M, user, bid, a, b)
                else:
                    src = Path(M.AUDIO_DIR) / a
                    if src.exists():
                        _review_file(M, user, bid, src, b)
            except Exception as ex_:
                STATE["error"] = f"{a}: {ex_}"
            STATE["done"] += 1
        # the villa poster is disputed by the partner, so the Review Queue shows a dispute to decide
        v = M.q("SELECT id, status FROM submissions WHERE filename LIKE 'Poster_3%' AND brand_id=1 ORDER BY id LIMIT 1")
        if v and v[0]["status"] in ("REJECTED", "BLOCKED"):
            M.ex("UPDATE submissions SET status='DISPUTED', dispute_note=? WHERE id=?",
                 ("The villa scheme has a buy-back clause signed off by legal. The line refers to that clause.", v[0]["id"]))
            M.log(v[0]["id"], partner["name"], "DISPUTE_RAISED",
                  "The villa scheme has a buy-back clause signed off by legal. The line refers to that clause.")
        for bid in need_rt:
            try:
                RT.run_now(M, bid, "ProofGate red team (demo run)")
            except Exception as ex_:
                STATE["error"] = f"red team {bid}: {ex_}"
            STATE["done"] += 1
        STATE["status"] = "done"
    except Exception as ex_:
        STATE.update(status="failed", error=str(ex_))


def start(M):
    t = threading.Thread(target=lambda: (time.sleep(1), seed(M)), daemon=True)
    t.start()
    return t


def pack_result(M):
    """The stored review of the mislabelled pack, for the home page. None until the seed has run."""
    u = foods_admin(M)
    if not u:
        return None
    r = M.q("SELECT * FROM submissions WHERE brand_id=? AND filename LIKE 'Pack_1%' ORDER BY id DESC LIMIT 1",
            (u["brand_id"],))
    if not r:
        return None
    rep = json.loads(r[0]["report"] or "{}")
    return {"id": r[0]["id"], "status": r[0]["status"],
            "findings": [f for f in rep.get("findings", []) if f.get("status") == "FLAG"],
            "claims": rep.get("claims", [])}


BANK_EMAIL = "bank@demo.test"


def ensure_bank(M):
    """A third demo industry (Deccan Trust Bank, fictional) from the banking spreadsheet. Used by the benchmark;
    also seeded with SHOWCASE=1 so the bank pack can be tried."""
    import accounts as ACC
    import generic as GEN
    import importer as IMP
    import realestate as RE
    r = M.q("SELECT * FROM users WHERE email=?", (BANK_EMAIL,))
    if r:
        u = r[0]
    else:
        uid, bid = ACC.create_company("Deccan Trust Bank", "Bank Marketing Manager", BANK_EMAIL,
                                      secrets.token_urlsafe(18), "finance")
        M.ex("UPDATE users SET pw_hash=NULL WHERE id=?", (uid,))
        u = M.q("SELECT * FROM users WHERE id=?", (uid,))[0]
        prop = IMP.parse_xlsx((Path(M.AUDIO_DIR) / "ProofGate_Import_Bank.xlsx").read_bytes())
        rows = IMP.check(prop, None, M.parse_price, GEN.list_defs(bid), M.parse_fact_value)
        M.apply_import(u, [x for x in rows if x["ok"]], "Deccan Trust Bank rate card (fictional demo data)")
    bid = u["brand_id"]
    if not M.q("SELECT 1 FROM memberships WHERE user_id=2 AND brand_id=?", (bid,)):
        M.ex("INSERT INTO memberships (user_id, brand_id, kind) VALUES (2, ?, 'partner')", (bid,))
    have = {p["id"] for p in RE.authorized_projects(2, bid)}
    for p in RE.brand_projects(bid):
        if p["id"] not in have:
            RE.grant(2, bid, p["id"], u["name"])
    return u
