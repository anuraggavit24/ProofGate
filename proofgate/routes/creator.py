"""Creator pages: dashboard, submit content (file, link, page, pasted copy), upload limits.
"""
from envnum import env_float, env_int  # noqa: F401
import hashlib
import json
import os
import uuid
from datetime import datetime, timedelta
from fastapi import File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
import formats as FMT
import assets as AST
import realestate as RE
import ui

from proofgate.core import (  # noqa: F401
    ALLOWED,
    LINKS_ENABLED,
    MAX_MB,
    MAX_SECONDS,
    UPLOAD_DIR,
    _sfx,
    app,
    current_company,
    e,
    err_page,
    ex,
    get_sub,
    log,
    me,
    new_approval_id,
    page,
    q,
    rep_of,
    user_brands,
)
from proofgate.pipeline import (  # noqa: F401
    add_ai_review,
    allowed_brand,
    analyze,
    attach_default_suggestions,
    fetch_link,
    finish_report,
    host_ok,
    notify_result,
    record_lessons,
    run_review,
    save_upload,
    status_of,
    store_projects,
)



@app.get("/submit", response_class=HTMLResponse)
def submit_form(request: Request):
    u = me(request)
    if not u or u["role"] != "submitter":
        return RedirectResponse("/", 303)
    brands = user_brands(u)
    cid = current_company(request, u)
    opts = "".join(f'<option value="{b["id"]}"{" selected" if b["id"] == cid else ""}>{e(b["name"])}</option>'
                   for b in brands)
    langs = "".join(f'<option value="{k}">{v}</option>' for k, v in
                    (("mr", "Marathi"), ("hi", "Hindi"), ("en", "English"), ("auto", "Auto-detect")))
    projs = RE.authorized_projects(u["id"], cid)
    popts = '<option value="">Detect automatically (recommended)</option>' + "".join(
        f'<option value="{p["id"]}">{e(p["official_name"])}{" - " + e(p["city"]) if p["city"] else ""}</option>' for p in projs)
    company = (f'<label for="brand_id">Company</label><select id="brand_id" name="brand_id">{opts}</select>'
               f'<label for="project_id">Project <span class="muted">(optional)</span></label>'
               f'<select id="project_id" name="project_id">{popts}</select>'
               f'<p class="hint">ProofGate finds the project from what is said and written. You only need to choose one if '
               f'you want to be explicit. You can only pick projects you have been given access to'
               f'{"" if projs else ". You have none for this company yet, so ask the company to grant access"}.</p>')
    lang = (f'<label for="language">Spoken language</label><select id="language" name="language">{langs}</select>'
            '<p class="hint">Choose the language spoken in the video. If unsure, pick Auto-detect.</p>')
    exts = ",".join(sorted(ALLOWED))
    file_form = f"""
    <form method="post" action="/upload" enctype="multipart/form-data" data-lock>
      <div class="dropzone" id="dropzone">{ui.icon("upload", 32)}
        <p><b>Drag a video, audio, poster, image or document here</b></p>
        <p class="muted">Accepted: {", ".join(x.lstrip(".") for x in sorted(ALLOWED))}. Up to {MAX_MB} MB.
        The first {MAX_SECONDS // 60} minutes are reviewed.</p>
        <label class="btn secondary" for="file">Browse files</label>
        <input id="file" type="file" name="file" required data-max="{MAX_MB * 1024 * 1024}" data-ext="{exts}"
               accept="video/*,audio/*,image/png,image/jpeg,image/webp,.pdf,.docx,.txt" aria-describedby="file-err"></div>
      <div class="picked" id="picked">{ui.icon("file", 18)}<b id="picked-name"></b><span class="sp"></span>
        <button type="button" class="btn secondary sm" id="remove-file">Remove</button></div>
      <p class="req" id="file-err" role="alert" hidden></p>
      <label for="alt_text">Image description / alt text <span class="muted">(optional — used for posters &amp; images)</span></label>
      <input id="alt_text" type="text" name="alt_text" maxlength="500"
             placeholder="e.g. Demo Heights 2 BHK offer poster with price and RERA">
      <p class="hint">If Brand Rules require alt text, leave this blank on an image and ProofGate will flag it for accessibility.</p>
      {_sfx(company, 'file')}{_sfx(lang, 'file')}
      <p data-busy hidden class="muted" role="status">Reviewing. A video usually takes 1–3 minutes. Please keep this page open.</p>
      <button id="submit-file" class="btn" type="submit" data-busy-label="Reviewing...">Submit for Compliance Review</button>
    </form>"""
    if LINKS_ENABLED:
        link_form = f"""
    {ui.alert("Link submission is supported on a laptop or desktop. On a phone, download the video and upload the file instead.", "info")}
    <form class="u-mt16" method="post" action="/upload_link" data-lock>
      <label for="url">Link to a public video</label>
      <input id="url" type="url" name="url" required placeholder="https://www.youtube.com/shorts/..." aria-describedby="url-h">
      <p class="hint" id="url-h">YouTube Shorts, Instagram videos and Facebook videos. Both the audio and the post's title and
      description are reviewed. Private posts cannot be fetched.</p>
      {_sfx(company, 'link')}{_sfx(lang, 'link')}
      <p data-busy hidden class="muted" role="status">Fetching and reviewing. This can take up to a minute. Please keep this page open.</p>
      <button class="btn" type="submit" data-busy-label="Fetching...">Fetch and Submit for Compliance Review</button>
    </form>"""
    else:
        link_form = ui.alert(
            "Link checking is switched off on this hosted demo, because YouTube, Instagram and Facebook block automated "
            "downloads from shared cloud servers. It works in the local build on a laptop or desktop. To check a posted video "
            "here, download it and use <b>Upload a file</b>.", "warn", "Links are unavailable here.")
    page_form = f"""
    <form class="u-mt22" method="post" action="/upload_page" data-lock>
      <label for="purl">Link to a blog post or web page</label>
      <input id="purl" type="url" name="url" required placeholder="https://www.example.com/blog/new-launch">
      <p class="hint">The page's text is read and checked like a document: prices, banned claims, product facts and wording.
      Only public pages can be read.</p>
      {_sfx(company, 'page')}
      <button class="btn" type="submit" data-busy-label="Reading...">Check this page</button>
    </form>"""
    link_form = link_form + page_form
    text_form = f"""
    <form method="post" action="/upload_text" data-lock>
      <label for="copy-title">Title <span class="muted">(optional)</span></label>
      <input id="copy-title" type="text" name="title" maxlength="80" placeholder="Instagram caption / email subject">
      <label for="copy-text">Marketing copy</label>
      <textarea id="copy-text" name="text" rows="8" required maxlength="20000"
        placeholder="Paste a caption, ad, email or script. Example: Book Demo Heights 2 BHK at 1 crore with guaranteed returns."></textarea>
      <p class="hint">Checked like a document: banned phrases, confidential terms, prices, tone and preferred wording.
      No speech key needed — ideal for a quick demo.</p>
      {_sfx(company, 'text')}
      <button class="btn" type="submit" data-busy-label="Reviewing...">Check this copy</button>
    </form>"""
    body = (ui.page_header("Submit Content for Review",
                           "ProofGate checks videos, posters, documents, pages and pasted copy against the brand's approved "
                           "facts and rules. Anything uncertain goes to a person for a decision.")
            + '<details class="muted note-disclosure"><summary>Copy takes seconds, video takes 1–3 minutes. Why?</summary>'
              '<p>For a video, ProofGate turns the speech into text and reads the text on screen frame by frame, then checks '
              'every claim. Keep the page open until '
              'the result appears. Short videos (under 15 seconds) are quickest.</p></details>'
            + '<div class="cols"><div>'
            + ui.card("", f"""
              <div class="method" role="tablist" aria-label="Submission method">
                <button type="button" class="btn" role="tab" id="tab-text" aria-selected="true" aria-controls="panel-text">{ui.icon("clipboard", 16)}Paste copy</button>
                <button type="button" class="btn" role="tab" id="tab-file" aria-selected="false" aria-controls="panel-file">{ui.icon("video", 16)}Upload file</button>
                <button type="button" class="btn" role="tab" id="tab-link" aria-selected="false" aria-controls="panel-link">{ui.icon("link", 16)}Paste a link</button></div>
              <div id="panel-text" role="tabpanel" aria-labelledby="tab-text">{text_form}</div>
              <div id="panel-file" role="tabpanel" aria-labelledby="tab-file" hidden>{file_form}</div>
              <div id="panel-link" role="tabpanel" aria-labelledby="tab-link" hidden>{link_form}</div>""")
            + '</div><div>'
            + ui.card("What happens next", """<ol class="muted u-list">
              <li><b>Brand Risk Radar</b> summarises findings on claims, tone, facts, visuals, accessibility and confidentiality.</li>
              <li><b>Claim provenance</b> maps each claim to an approved fact.</li>
              <li><b>Suggested wording</b> shows a compliant way to say it, where one can be made safely.</li>
              <li>Uncertain items go to a person. Nothing is approved just because it uploaded.</li></ol>""")
            + '</div></div>')
    return page("Submit Content", body, u, "submit", [("Submit Content", None)], request)


@app.get("/help", response_class=HTMLResponse)
def help_page(request: Request):
    u = me(request)
    if not u:
        return RedirectResponse("/", 303)
    legend = [[ui.chip(k), t] for k, t in (
        ("AUTO_APPROVED", "Every price matched the approved facts and nothing needed a person. An approval ID was issued."),
        ("SUPERVISION", "ProofGate was not sure (for example, unclear audio or a possible lakh/crore mix-up). A builder will decide."),
        ("REJECTED", "A claim breaks the brand rules, such as a wrong price or a banned phrase. Fix and resubmit, or dispute."),
        ("BLOCKED", "Confidential company information was mentioned. Remove it before resubmitting."),
        ("DISPUTED", "You disagreed with a rejection. A builder will uphold or overturn it."),
        ("APPROVED", "A builder approved this after review."),
        ("REJECTED_FINAL", "A builder upheld the rejection after review."))]
    body = (ui.page_header("Help and Guidelines", "How reviews work and what each status means.")
            + '<div class="stack">'
            + ui.card("What ProofGate checks", """<ul class="muted u-list">
              <li>Prices spoken or written, compared with the approved price list (including forms like "dedh crore" or "sava crore").</li>
              <li>Banned claims and confidential company terms.</li>
              <li>Phone numbers and emails that are not on the approved contact list.</li>
              <li>Comparative or urgency claims that need evidence, such as "lowest price" or "limited units".</li>
              <li>For linked posts, the title and description as well as the audio.</li>
              <li>Posters, banners and images (text read from the image), documents (PDF, Word, text) and blog pages.</li>
              <li>Visual consistency: logo/palette on images; colour words, logo name, fonts and visual don’ts in paste/docs/OCR.</li>
              <li>Accessibility: contrast and text size on images; ALL CAPS, wall-of-text, colour-only cues, weak CTAs and alt text on copy.</li>
              <li>The company's own product facts, such as discounts, warranties, fees, rates and dates.</li></ul>""")
            + ui.card("What each status means", ui.table(["Status", "Meaning"], legend, "Status meanings"))
            + ui.card("Not available", """<p class="muted u-m0">Checking a RERA number against the official
              register, identifying fonts, and finding a logo that has been redrawn or heavily recoloured.</p>""")
            + '</div>')
    return page("Help and Guidelines", body, u, "help", [("Help and Guidelines", None)], request)




@app.post("/confirm/{sid}")
async def confirm_project(request: Request, sid: int):
    u = me(request)
    s = get_sub(sid)
    if not u or u["role"] != "submitter" or not s or s["user_id"] != u["id"]:
        return RedirectResponse("/", 303)
    if s["status"] != "NEEDS_CONFIRMATION":
        return RedirectResponse(f"/s/{sid}", 303)
    form = await request.form()
    ids = []
    for v in form.getlist("project_id"):
        if str(v).isdigit():
            ids.append(int(v))
    ids = list(dict.fromkeys(ids))
    if not ids:
        request.session["flash"] = "Choose at least one project to continue."
        return RedirectResponse(f"/s/{sid}", 303)
    for pid in ids:  # backend check, whatever the form sent
        if not RE.can_use_project(u["id"], pid) or RE.get_project(pid)["brand_id"] != s["brand_id"]:
            return err_page(u, "You do not have access to one of those projects.")
    old = rep_of(s)
    reg = json.loads(q("SELECT registry FROM brands WHERE id=?", (s["brand_id"],))[0]["registry"])
    segs = old.get("inputs", {}).get("segments", [])
    caption = old.get("inputs", {}).get("caption", "")
    scr_old = old.get("inputs", {}).get("screen")
    screen = None
    if scr_old is not None and old.get("screen_meta"):
        screen = {"lines": [{"start": l["start"], "end": l["end"], "text": l["text"], "raw": l.get("raw", l["text"]),
                             "conf": l["conf"]} for l in scr_old], **old["screen_meta"]}
    kind = old.get("kind", "video")
    if kind != "video" and screen is None and scr_old is not None:
        screen = {"lines": [{"start": l["start"], "end": l["end"], "text": l["text"], "raw": l.get("raw", l["text"]),
                             "conf": l["conf"]} for l in scr_old], "frames": 1, "total": 1, "partial": False}
    rep = analyze(u, s["brand_id"], segs, caption, reg, confirmed=ids, is_link=bool(s["source_url"]) and kind == "video",
                  screen=screen, kind=kind)
    keep = [f for f in old.get("findings", []) if f["type"] in AST.ASSET_TYPES]
    if keep:
        rep["findings"] += keep
        rep["checks"] += [c for c in old.get("checks", []) if c[0] in AST.ASSET_CHECK_NAMES]
        finish_report(rep)
    add_ai_review(rep, s["brand_id"], reg)
    attach_default_suggestions(rep, reg)
    if old.get("duplicate_of"):
        rep["duplicate_of"] = old["duplicate_of"]
    status = status_of(rep)
    approval = new_approval_id() if status == "AUTO_APPROVED" else None
    ex("UPDATE submissions SET status=?, verdict=?, report=?, approval_id=? WHERE id=?",
       (status, rep["verdict"], json.dumps(rep, ensure_ascii=False), approval, sid))
    store_projects(sid, rep, u["name"])
    record_lessons(sid, rep, s["brand_id"])
    names = ", ".join(RE.get_project(i)["official_name"] for i in ids)
    log(sid, u["name"], "PROJECT_CONFIRMED", f"Confirmed project: {names}", s["brand_id"])
    notify_result(sid)
    log(sid, "ProofGate engine", "AUTO_REVIEW", f"{rep['verdict']} ({rep['flags']} flags, {rep['supervision']} to check)", s["brand_id"])
    if approval:
        log(sid, "ProofGate engine", "AUTO_APPROVED", f"{approval} (policy {RE.POLICY_VERSION})", s["brand_id"])
    return RedirectResponse(f"/s/{sid}", 303)


@app.post("/upload")
def upload(request: Request, brand_id: int = Form(...), language: str = Form("auto"),
           project_id: str = Form(""), file: UploadFile = File(...), alt_text: str = Form("")):
    u = me(request)
    if not u or u["role"] != "submitter":
        return RedirectResponse("/", 303)
    if not allowed_brand(u, brand_id):
        return err_page(u, "You are not linked to that company.")
    if too_many_uploads(u):
        return err_page(u, too_many_uploads(u))
    try:
        path, sha = save_upload(file)
    except Exception as ex_:
        return err_page(u, str(ex_) if isinstance(ex_, (ValueError, RuntimeError)) else "Upload failed.")
    return run_review(u, brand_id, path, sha, file.filename, language,
                      hint_pid=int(project_id) if project_id.isdigit() else None,
                      alt_text=(alt_text or "").strip()[:500])


@app.post("/upload_link")
def upload_link(request: Request, brand_id: int = Form(...), language: str = Form("auto"),
                url: str = Form(...), project_id: str = Form("")):
    u = me(request)
    if not u or u["role"] != "submitter":
        return RedirectResponse("/", 303)
    if not allowed_brand(u, brand_id):
        return err_page(u, "You are not linked to that company.")
    url = url.strip()
    if too_many_uploads(u):
        return err_page(u, too_many_uploads(u))
    if not host_ok(url):
        return err_page(u, "Please paste a link from YouTube, Instagram or Facebook.")
    try:
        path, sha, title, desc = fetch_link(url)
    except Exception as ex_:
        return err_page(u, str(ex_) if isinstance(ex_, (ValueError, RuntimeError)) else "Could not fetch this link.")
    caption = (title + "\n" + desc).strip()
    return run_review(u, brand_id, path, sha, title[:80], language, source_url=url, caption=caption,
                      hint_pid=int(project_id) if project_id.isdigit() else None)


@app.post("/upload_page")
def upload_page(request: Request, brand_id: int = Form(...), url: str = Form(...), project_id: str = Form("")):
    """A blog post or any public web page: its text is fetched and checked like a document."""
    u = me(request)
    if not u or u["role"] != "submitter":
        return RedirectResponse("/", 303)
    if not allowed_brand(u, brand_id):
        return err_page(u, "You are not linked to that company.")
    if too_many_uploads(u):
        return err_page(u, too_many_uploads(u))
    try:
        title, desc, text = FMT.fetch_page(url)
    except ValueError as ex_:
        return err_page(u, str(ex_))
    body = "\n\n".join(x for x in (title, desc, text) if x).strip()
    if len(body) < 20:
        return err_page(u, "Almost no text was found on that page.")
    path = UPLOAD_DIR / (uuid.uuid4().hex + ".txt")
    path.write_text(body, encoding="utf-8")
    sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return run_review(u, brand_id, path, sha, (title or url)[:80], "auto", source_url=url.strip(),
                      hint_pid=int(project_id) if project_id.isdigit() else None)


@app.post("/upload_text")
def upload_text(request: Request, brand_id: int = Form(...), text: str = Form(...), title: str = Form(""),
                project_id: str = Form("")):
    """Paste marketing copy (caption, email, ad text) and review it as a document — no speech key needed."""
    u = me(request)
    if not u or u["role"] != "submitter":
        return RedirectResponse("/", 303)
    if not allowed_brand(u, brand_id):
        return err_page(u, "You are not linked to that company.")
    if too_many_uploads(u):
        return err_page(u, too_many_uploads(u))
    body = (text or "").strip()
    if len(body) < 12:
        return err_page(u, "Paste at least a short sentence of copy to review.")
    if len(body) > 20000:
        return err_page(u, "That text is too long to review in one go (20,000 character limit).")
    name = (title or "Pasted copy").strip()[:80] or "Pasted copy"
    path = UPLOAD_DIR / (uuid.uuid4().hex + ".txt")
    path.write_text(body, encoding="utf-8")
    sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return run_review(u, brand_id, path, sha, name, "auto",
                      hint_pid=int(project_id) if project_id.isdigit() else None)
UPLOADS_PER_HOUR = env_int("UPLOADS_PER_HOUR", 30)


def too_many_uploads(u, adding=1):
    """Uploads per person per hour, counted from the database so a restart does not reset it. '' when allowed."""
    since = (datetime.now() - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
    n = q("SELECT COUNT(*) AS c FROM submissions WHERE user_id=? AND created_at>=?", (u["id"], since))[0]["c"]
    try:
        n += q("SELECT COUNT(*) AS c FROM jobs WHERE user_id=? AND status IN ('QUEUED','PROCESSING')", (u["id"],))[0]["c"]
    except Exception:
        pass
    if n + adding > UPLOADS_PER_HOUR:
        return (f"You can submit up to {UPLOADS_PER_HOUR} files an hour, and this would go over it. "
                f"Please wait a while and try again.")
    return ""
