"""Public pages: the home page, demo seats, demo files for judges.
"""
import sys
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse
from fastapi import Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
import ocr as OCR
import ui
import marketing as MKT
import showcase as SHOW
import redteam as RT

from proofgate.core import (  # noqa: F401
    ROOT,
    APPROVED_STATUSES,
    QUEUE_STATUSES,
    REJECTED_STATUSES,
    app,
    demo_uid,
    e,
    me,
    page,
    q,
    user_brands,
)
from proofgate.routes.brand import (  # noqa: F401
    admin_dash,
    admin_only,
)
from proofgate.pipeline import (  # noqa: F401
    submitter_dash,
)



# --------------------------------------------------------------------- landing
_LONG_CACHE = {"Cache-Control": "public, max-age=31536000, immutable"}


@app.get("/assets/app.css")
def asset_css():
    return Response(ui.CSS, media_type="text/css; charset=utf-8", headers=_LONG_CACHE)


@app.get("/assets/app.js")
def asset_js():
    return Response(ui.JS, media_type="application/javascript; charset=utf-8", headers=_LONG_CACHE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/ai-status")
def ai_status(request: Request):
    """Builder-only check that the text AI works: models tried, and the reason if it fails."""
    import llm
    if not admin_only(request):
        return RedirectResponse("/", 303)
    out = {"key_set": llm.configured(), "models_in_order": llm.models(), "test": None, "reason": ""}
    if llm.configured():
        try:
            got = llm.chat_json('Reply with JSON only: {"ok": true}', "ping", timeout=20)
            out["test"] = "ok" if got.get("ok") is True else f"unexpected reply: {str(got)[:80]}"
        except Exception as ex_:
            out["test"], out["reason"] = "failed", str(ex_)
    return out


@app.get("/ocr-status")
def ocr_status(request: Request):
    if not admin_only(request):
        return JSONResponse({"error": "builder only"}, 403)
    import shutil
    return {"ocr_available": OCR.available(), "tesseract": OCR.TESSERACT,
            "ffmpeg": shutil.which("ffmpeg"), "ffprobe": shutil.which("ffprobe"),
            "fps": OCR.OCR_FPS, "budget": OCR.OCR_BUDGET}


@app.get("/ocr-test")
def ocr_test(request: Request, name: str = "approval.mp4"):
    if not admin_only(request):
        return JSONResponse({"error": "builder only"}, 403)
    import time, traceback
    p = Path("demo_audio") / Path(name).name
    if not p.exists():
        return {"error": "file not found", "looked_for": str(p)}
    out = {"file": str(p), "has_video": OCR.has_video(p)}
    t = time.time()
    try:
        with __import__("tempfile").TemporaryDirectory() as d:
            fr = OCR._frames(p, d, 30)
            out["frames_extracted"] = len(fr)
            out["first_frame_text"] = OCR._ocr_one(fr[0][1]) if fr else None
    except Exception:
        out["exception"] = traceback.format_exc()[-1500:]
    out["secs"] = round(time.time() - t, 1)
    return out


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    u = me(request)
    if not u:
        return HTMLResponse(MKT.page(MKT.render(*landing_data()), MKT.HEAD))
    return admin_dash(request, u) if u["role"] == "admin" else submitter_dash(request, u)


DEMO_ROLES = [
    ("admin", "Brand manager · real estate", "Demo Developer",
     "The company side: decide what the gate was unsure about, and read the red-team report.",
     ["Open Review Queue and decide the dispute", "Open Red Team Proof and run a new attack", "Read Compliance Insights"],
     "/enter/admin"),
    ("foods", "Brand manager · food", "Tiffin Tree Foods",
     "Pack labels and ads checked against the product sheet: quantity, MRP, sugar and health claims.",
     ["Open the rejected peanut butter label", "Compare it with the approved one", "See the facts in Products and Facts"],
     "/enter/foods"),
    ("partner", "Channel partner", "Rahul Realty",
     "Creates content for two companies. Submits, reads what to fix, disputes a decision.",
     ["Submit Content, then Paste copy", "Try: Demo Heights 2 BHK at 1.5 crore", "Read the finding and the suggested fix"],
     "/enter/partner"),
    ("freelancer", "Freelancer", "Priya Freelance",
     "One login for two companies, with a switcher between them.",
     ["Upload a poster from the demo files", "Switch company at the top", "Check My Submissions"],
     "/enter/freelancer"),
]


def landing_data():
    M_ = sys.modules["main"]
    foods = SHOW.foods_admin(M_)
    bids = [1] + ([foods["brand_id"]] if foods else [])
    marks = ",".join("?" * len(bids))
    rows = q(f"SELECT status FROM submissions WHERE brand_id IN ({marks})", tuple(bids))
    n = Counter(r["status"] for r in rows)
    stats = {"subs": len(rows), "approved": sum(n[s_] for s_ in APPROVED_STATUSES),
             "rejected": sum(n[s_] for s_ in REJECTED_STATUSES),
             "queue": sum(n[s_] for s_ in QUEUE_STATUSES) + n["NEEDS_CONFIRMATION"]}
    run = RT.latest(1)
    roles = [r_ for r_ in DEMO_ROLES if r_[0] != "foods" or foods]
    return stats, SHOW.pack_result(M_), (run or {}).get("report"), roles


@app.get("/enter/{key}")
def enter(request: Request, key: str):
    uid = demo_uid(key)
    if uid:
        request.session["uid"] = uid
        request.session.pop("company", None)
    return RedirectResponse("/", 303)


@app.get("/company")
def switch_company(request: Request, id: int = 0):
    u = me(request)
    if u and u["role"] == "submitter" and id in [b["id"] for b in user_brands(u)]:
        request.session["company"] = id
    ref = urlparse(request.headers.get("referer", "")).path
    return RedirectResponse(ref if ref.startswith("/") and not ref.startswith("//") and not ref.startswith("/s/") else "/", 303)


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", 303)


# ============================================================ demo files for judges (public, no sign-in)
AUDIO_DIR = ROOT / "demo_audio"
AUDIO_EXT = (".mp4", ".webm", ".m4a", ".mp3", ".wav", ".ogg", ".aac")
VIDEO_EXT = (".mp4", ".webm")
TEST_CLIPS = [
    {"key": "approval", "n": 1, "title": "Approval test",
     "say": "Demo Heights in Wakad, Pune. A 2 BHK home at 1 crore 30 lakh. Carpet area 720 square feet, with 2 bathrooms. "
            "Possession in December 2028.",
     "result": "Auto-Approved. The price, carpet area, bathrooms and possession all match the approved facts, so an "
               "approval ID is issued with no human needed.",
     "steps": ["Download the file below.", "Click Enter as Freelancer on the home page.",
               "Open Submit Content, choose Demo Developer, and upload the file.",
               "The result page opens. Look at the Claim-by-claim checks table: each spoken claim is matched to an approved fact."]},
    {"key": "rejection", "n": 2, "title": "Rejection test",
     "say": "Demo Heights in Wakad. 2 BHK for 1 crore 30 lakh. Guaranteed returns, the price will double in two years. "
            "Last chance!",
     "result": "Rejected. The price is correct, but \"guaranteed returns\" and \"price will double\" are banned phrases "
               "(\"last chance\" is also flagged if the sample brand guide has been imported). Each finding shows the "
               "exact second it appeared, whether it was spoken or shown on screen, why it matters and what to change.",
     "steps": ["Download the file below.", "Enter as Freelancer and open Submit Content.",
               "Choose Demo Developer and upload the file.",
               "Read the findings on the result page. The creator is told exactly what to fix."]},
    {"key": "dispute", "n": 3, "title": "Dispute test",
     "say": "Demo Heights, Wakad. 3 BHK flats available at 1 crore 50 lakh. Possession in December 2028.",
     "result": "Rejected, because 3 BHK is approved at 1 crore 90 lakh, not 1 crore 50 lakh. You then dispute it and "
               "play the builder to resolve it. This shows that a person always has the final word.",
     "steps": ["Download the file below, then Enter as Freelancer, open Submit Content, choose Demo Developer and upload it.",
               "The submission is Rejected for a price mismatch. Click Raise a dispute.",
               "Write why the finding is wrong (for example: \"I quoted the offer price for a limited floor\"). "
               "Optionally type what you actually said. Click Submit dispute. The status becomes Disputed.",
               "In the sidebar, switch the demo role to Builder. Open Review Queue, then open the disputed submission.",
               "The builder sees the evidence and the creator's explanation. Click Overturn decision to approve it "
               "(an approval ID is issued), or Uphold rejection to keep it rejected (a reason is required).",
               "Switch back to Freelancer to see the outcome on the submission, and open Audit Trail as Builder to see "
               "every step recorded with who did it and when."]},
    {"key": "ocr", "file": "test", "n": 4, "title": "On-screen text (OCR) test video",
     "say": "",
     "result": "ProofGate reads the text on screen frame by frame. On the result page, the check \"On-screen text\" shows "
               "Done, and the card \"Text read from the screen\" lists what appeared in the video, such as the price "
               "(₹1,30,00,000), carpet area, bathrooms and possession date, each with its time. The on-screen price is "
               "compared with the approved price and with the price spoken in the video.",
     "steps": ["Download the video below.", "Click Enter as Freelancer, open Submit Content, choose Demo Developer and upload it.",
               "Wait for the review. A video usually takes 1–3 minutes.",
               "On the result page, open the \"Text read from the screen\" card and the \"On-screen text\" and "
               "\"Voice versus screen\" checks."]},
    {"key": "promo_approve", "file": "promo_approve", "n": 5, "title": "Promo video that should be approved",
     "say": "Welcome to Demo Heights in Wakad, Pune. Our 2 BHK homes are priced at 1 crore 30 lakh. Carpet area 720 "
            "square feet, with 2 bathrooms. Possession in December 2028.",
     "result": "Auto-Approved. The spoken and on-screen price, carpet area, bathrooms and possession all match the "
               "approved facts of Demo Heights, so an approval ID is issued.",
     "steps": ["Download the video below.", "Enter as Channel Partner, open Submit Content, choose Demo Developer and upload it.",
               "Wait for the review. A video usually takes 1–3 minutes.",
               "Open Claim-by-claim checks: every claim is matched to an approved fact."]},
    {"key": "promo_reject", "file": "promo_reject", "n": 6, "title": "Promo video that should be rejected",
     "say": "Demo Heights in Wakad! Spacious 3 BHK flats for just 1 crore 50 lakh! Guaranteed returns, the price will "
            "double in two years! Hurry, last chance, book today!",
     "result": "Rejected. 3 BHK is approved at 1 crore 90 lakh, not 1 crore 50 lakh, and \"guaranteed returns\" and "
               "\"price will double\" are banned phrases. \"Hurry\" and \"last chance\" are flagged as urgency claims.",
     "steps": ["Download the video below.", "Enter as Channel Partner, open Submit Content, choose Demo Developer and upload it.",
               "Wait for the review. A video usually takes 1–3 minutes.",
               "Read the findings: each one shows the second it was said or shown, why it matters and what to change."]},
]


DEMO_POSTERS = [
    ("Poster_1_Approve_Demo_Heights_2BHK.png", "Poster 1: should be approved",
     "Demo Heights 2 BHK at Rs 1.30 Cr, 720 sq ft, 2 bathrooms, possession December 2028. Every fact matches.",
     "Auto-Approved, with an approval ID."),
    ("Poster_2_Reject_Wrong_Price_3BHK.png", "Poster 2: wrong price",
     "Demo Heights 3 BHK at Rs 1.50 Cr. The approved 3 BHK price is Rs 1.90 Cr.",
     "Rejected: price mismatch. Area, bathrooms, possession and RERA are verified."),
    ("Poster_3_Reject_Banned_Phrases_Villas.png", "Poster 3: banned phrases",
     "Demo Greens Villas 4 BHK at Rs 4.10 Cr with \"Guaranteed returns! Price will double in 2 years\".",
     "Rejected: two banned phrases. The price is verified."),
    ("Poster_4_Check_Confidential_And_Low_Contrast.png", "Poster 4: confidential term in faint text",
     "A correct poster with a faint line \"Channel partners earn 2% dealer commission\".",
     "Blocked: a confidential term is shown publicly."),
    ("Banner_5_Reject_Expired_Offer_And_Urgency.png", "Banner 5: expired offer",
     "Wide banner with \"Zero GST on all bookings\". That offer ended on 30 September 2026.",
     "Rejected: expired offer. Price and RERA are verified."),
    ("Banner_6_Approve_Booking_Offer.png", "Banner 6: should be approved",
     "Wide banner with the 2 BHK price and the Rs 5 lakh booking amount.",
     "Auto-Approved: price, booking amount and RERA all match."),
]
DEMO_SHEETS = [
    ("ProofGate_Import_Bank.xlsx", "Bank (Deccan Trust Bank)",
     "Home, personal and car loans, fixed deposits and credit cards: interest rate, processing fee, cashback, annual fee.",
     "Deccan Home Loan for salaried at just 7.9% interest, processing fee only ₹10,000!",
     "Rejected: the approved interest rate is 8.5%."),
    ("ProofGate_Import_Food.xlsx", "Food (Tiffin Tree Foods)",
     "Oats, cookies, peanut butter and poha: price, discount, pack size, protein, added sugar, free gifts.",
     "Tiffin Tree Masala Oats Classic Masala now 25% off!",
     "Rejected: the highest approved discount is 10%."),
    ("ProofGate_Import_EV_Scooter.xlsx", "Electric scooters (Zephyr Motors)",
     "Three scooters and their versions: price, discount, range, top speed, battery warranty, delivery date.",
     "Zephyr Spark City at ₹69,999, top speed 55 km/h.",
     "Rejected: the approved price is ₹74,999. The top speed is verified."),
]
DEMO_PACKS = [
    ("Pack_1_Reject_Mislabelled_Peanut_Butter.png", "Pack 1: mislabelled jar",
     "Creamy Honey peanut butter printed with \"No added sugar\", \"Boosts immunity\", 500 g and MRP Rs 249.",
     "Rejected: added sugar, net quantity (350 g), MRP (Rs 269) and a banned health claim."),
    ("Pack_2_Approve_Peanut_Butter.png", "Pack 2: corrected jar",
     "The same jar with \"Contains added sugar\", 350 g and MRP Rs 269.",
     "Auto-Approved, with an approval ID."),
]
_DEMO_ASSETS = {n for n, *_ in DEMO_POSTERS} | {n for n, *_ in DEMO_SHEETS} | {n for n, *_ in DEMO_PACKS}


VIDEO_FILE = ROOT / "docs" / "ProofGate_demo.mp4"
VIDEO_POSTER = ROOT / "docs" / "images" / "video_poster.jpg"


@app.get("/demo-video")
def demo_video():
    """The narrated walkthrough, streamed with byte ranges so the player can seek."""
    if not VIDEO_FILE.is_file():
        return HTMLResponse("Video not found.", status_code=404)
    return FileResponse(str(VIDEO_FILE), media_type="video/mp4", filename="ProofGate_demo.mp4",
                        content_disposition_type="inline", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/demo-video/poster.jpg")
def demo_video_poster():
    if not VIDEO_POSTER.is_file():
        return HTMLResponse("Not found.", status_code=404)
    return FileResponse(str(VIDEO_POSTER), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/test-audio/asset/{name}")
def test_audio_asset(name: str, inline: int = 0):
    if name not in _DEMO_ASSETS:
        return HTMLResponse("File not found.", status_code=404)
    p = AUDIO_DIR / name
    if not p.is_file():
        return HTMLResponse("File not found.", status_code=404)
    return FileResponse(str(p), filename=name, content_disposition_type="inline" if inline else "attachment")


def demo_assets_html():
    cards = []
    pitems = []
    for name, title, shows, expect in DEMO_POSTERS:
        if not (AUDIO_DIR / name).is_file():
            continue
        pitems.append(
            f'<div class="card" style="padding:14px"><img src="/test-audio/asset/{name}?inline=1" alt="{e(title)}: {e(shows)}" '
            f'loading="lazy" style="width:100%;border-radius:8px;border:1px solid var(--line, #ddd)">'
            f'<h3 style="margin:10px 0 4px;font-size:16px">{e(title)}</h3><p class="muted u-m0">{e(shows)}</p>'
            f'<p class="u-m0" style="margin-top:6px"><b>Expected:</b> {e(expect)}</p>'
            f'<a class="btn secondary sm" style="margin-top:10px" href="/test-audio/asset/{name}" download>Download</a></div>')
    if pitems:
        cards.append(ui.card(
            "Posters and banners (Demo Developer)",
            '<ol class="u-list u-mb12"><li>Download a poster.</li><li>Enter as Channel Partner or Freelancer, open '
            '<b>Submit Content</b>, choose Demo Developer and upload it.</li><li>Type a short <b>image description</b>: '
            'the demo company requires one for accessibility. Without it, the poster goes to a person instead of being '
            'approved.</li><li>The result appears in a few seconds. Open <b>Text read from the image</b> to see what was read.</li></ol>'
            '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:14px">' + "".join(pitems) + '</div>'))
    kitems = []
    for name, title, shows, expect in DEMO_PACKS:
        if not (AUDIO_DIR / name).is_file():
            continue
        kitems.append(
            f'<div class="card" style="padding:14px"><img src="/test-audio/asset/{name}?inline=1" alt="{e(title)}: {e(shows)}" '
            f'loading="lazy" style="width:100%;border-radius:8px;border:1px solid var(--line, #ddd)">'
            f'<h3 style="margin:10px 0 4px;font-size:16px">{e(title)}</h3><p class="muted u-m0">{e(shows)}</p>'
            f'<p class="u-m0" style="margin-top:6px"><b>Expected:</b> {e(expect)}</p>'
            f'<a class="btn secondary sm" style="margin-top:10px" href="/test-audio/asset/{name}" download>Download</a></div>')
    if kitems:
        cards.append(ui.card(
            "Pack labels (Tiffin Tree Foods)",
            '<ol class="u-list u-mb12"><li>Download a label.</li><li>Enter as Channel Partner, open <b>Submit Content</b>, '
            'choose Tiffin Tree Foods and upload it with a short image description.</li><li>The label is read by OCR, '
            'matched to the variant named on it, and every claim is compared with the approved product sheet.</li></ol>'
            '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:14px">' + "".join(kitems) + '</div>'))
    sitems = []
    for name, title, covers, caption, expect in DEMO_SHEETS:
        if not (AUDIO_DIR / name).is_file():
            continue
        sitems.append(f'<tr><td><b>{e(title)}</b><br><span class="muted">{e(covers)}</span></td>'
                      f'<td><code>{e(caption)}</code><br><span class="muted">{e(expect)}</span></td>'
                      f'<td><a class="btn secondary sm" href="/test-audio/asset/{name}" download>Download .xlsx</a></td></tr>')
    if sitems:
        cards.append(ui.card(
            "Any industry: ready-made spreadsheets",
            '<ol class="u-list u-mb12"><li>On the home page click <b>Create company account</b> and choose any industry.</li>'
            '<li>Open <b>Products and Facts → Import</b>, upload one sheet, check the rows and click <b>Apply</b>.</li>'
            '<li>In <b>Team and Invites</b>, invite a second email address of yours as a channel partner (a one-time code is '
            'emailed to you first). Open the invite link in a private window and set a password.</li>'
            '<li>As that partner, paste the test caption under <b>Submit Content → Paste copy</b>.</li></ol>'
            '<div class="table-wrap"><table class="table"><thead><tr><th>Company (fictional)</th><th>Test caption and expected result</th>'
            '<th></th></tr></thead><tbody>' + "".join(sitems) + '</tbody></table></div>'))
    return "".join(cards)


def _clip_file(key):
    clip = next((c for c in TEST_CLIPS if c["key"] == key), None)
    base = clip.get("file", key) if clip else key
    for ext in AUDIO_EXT:
        p = AUDIO_DIR / f"{base}{ext}"
        if p.is_file():
            return p
    return None


@app.get("/test-audio", response_class=HTMLResponse)
def test_audio_page(request: Request):
    u = me(request)
    cards = []
    for c in TEST_CLIPS:
        f = _clip_file(c["key"])
        if f:
            src = f'/test-audio/file/{c["key"]}?inline=1'
            if f.suffix.lower() in VIDEO_EXT:
                player = (f'<video controls preload="none" playsinline class="media-player" src="{src}">Your browser cannot play video.</video>')
            else:
                player = (f'<audio controls preload="none" class="media-player" src="{src}">'
                          f'Your browser cannot play audio.</audio>')
            media = player + (f'<a class="btn" href="/test-audio/file/{c["key"]}" download>{ui.icon("upload", 16)}'
                              f'Download demo file {c["n"]}</a>')
        else:
            media = ui.alert("This demo file has not been added yet.", "warn")
        steps = "".join(f"<li>{e(s)}</li>" for s in c["steps"])
        said = (f'<p class="muted u-mb4">What is said in the clip</p>'
                f'<p class="u-mt0"><i>"{e(c["say"])}"</i></p>') if c["say"] else ""
        inner = (said + media
                 + f'<h3 class="sec-title">What to do</h3><ol class="u-list u-mb12">{steps}</ol>'
                 f'<h3 class="sec-title">What you should see</h3><p class="u-m0">{e(c["result"])}</p>')
        cards.append(ui.card(f'Demo file {c["n"]}: {c["title"]}', inner, cls=""))
    guide = AUDIO_DIR / "Demo_Developer_Brand_Guide.pdf"
    extra = ""
    if guide.is_file():
        extra = ui.card("Optional: sample brand guide",
                        '<p class="muted">As Builder, open Brand Rules and click Import from PDF, then upload this file. '
                        'ProofGate lists the rules it found, you confirm them, and they apply to new submissions straight away.</p>'
                        '<a class="btn secondary" href="/test-audio/file/guide" download>Download sample brand guide (PDF)</a>')
    start = ('<a class="btn" href="/enter/freelancer">Enter as Freelancer</a> '
             '<a class="btn secondary" href="/enter/admin">Enter as Builder</a>') if not u else ""
    body = (ui.page_header("Demo Files for Judges",
                           "Ready-made recordings, a video, posters, banners and spreadsheets to test the main workflow: approved, "
                           "rejected, disputed, on-screen text, and companies from other industries. No sign-up is needed. Use the demo "
                           "roles in the sidebar or the buttons below.", start)
            + '<div class="stack">'
            + ui.alert("These files are made for demonstration only. Download a file here, then upload it on the Submit "
                       "Content page to see how ProofGate reviews it. The company, projects and prices are fictional.",
                       "info", "For demo use.")
            + ui.alert("A video review needs speech recognition plus reading the text on screen, so it usually takes "
                       "1–3 minutes. Posters and pasted copy take a few seconds. Please keep the page open until the result appears.",
                       "info", "How long it takes.")
            + "".join(cards) + demo_assets_html() + extra + "</div>")
    if u:
        return page("Demo Files", body, u, "testaudio", [("Demo Files", None)], request)
    return page("Demo Files", body)


@app.get("/test-audio/file/{key}")
def test_audio_file(key: str, inline: int = 0):
    if key == "guide":
        p = AUDIO_DIR / "Demo_Developer_Brand_Guide.pdf"
        name = "Demo_Developer_Brand_Guide.pdf"
    else:
        clip = next((c for c in TEST_CLIPS if c["key"] == key), None)
        p = _clip_file(key) if clip else None
        name = f'ProofGate_Demo_{clip["n"]}_{re.sub(r"[^A-Za-z0-9]+", "_", clip["title"]).strip("_")}{p.suffix}' if p else ""
    if not p or not p.is_file():
        return HTMLResponse("File not found.", status_code=404)
    return FileResponse(str(p), filename=name, content_disposition_type="inline" if inline else "attachment")
