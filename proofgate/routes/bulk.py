"""Bulk upload: many files reviewed one after another in the background.
"""
from envnum import env_float, env_int  # noqa: F401
import os
from pathlib import Path
from fastapi import File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
import jobs as JOBS
import mailer
import realestate as RE
import ui

from proofgate.core import (  # noqa: F401
    ALLOWED,
    MAX_MB,
    app,
    count_of,
    current_company,
    e,
    err_page,
    log,
    me,
    page,
    q,
    user_brands,
)
from proofgate.pipeline import (  # noqa: F401
    allowed_brand,
    review_submission,
    save_upload,
    sweep_uploads,
)
from proofgate.routes.creator import (  # noqa: F401
    too_many_uploads,
)



# ============================================================ bulk upload queue
BULK_MAX_FILES = env_int("BULK_MAX_FILES", 10)
BULK_MAX_PENDING = env_int("BULK_MAX_PENDING", 30)


def process_job(job):
    """Worker callback: review one stored file. Returns (submission_id, error message)."""
    rows = q("SELECT * FROM users WHERE id=?", (job["user_id"],))
    if not rows:
        return None, "The account that uploaded this file no longer exists."
    p = Path(job["path"])
    if not p.exists():
        return None, "The stored file is missing. It may have been cleared when the server restarted. Upload it again."
    sid, msg = review_submission(rows[0], job["brand_id"], p, job["sha"], job["filename"], job["language"], notify=False,
                                 hint_pid=job["hint_pid"])
    return sid, msg


def notify_batch(batch):
    u = q("SELECT * FROM users WHERE id=?", (batch["user_id"],))
    if not u:
        return
    u = u[0]
    sm = JOBS.summary(batch["id"])
    log(None, "ProofGate engine", "BATCH_DONE",
        f"Batch {batch['id']}: {sm['approved']} approved, {sm['rejected']} rejected, {sm['check']} need a person, {sm['failed']} failed.",
        batch["brand_id"])
    if u["pw_hash"] and u["email"]:
        base = os.environ.get("PUBLIC_URL", "").rstrip("/")
        mailer.send(u["email"], f"Your ProofGate batch #{batch['id']} is ready",
                    f"{sm['total']} videos were reviewed.\n\nApproved: {sm['approved']}\nRejected: {sm['rejected']}\n"
                    f"Need a person to check: {sm['check']}\nCould not be reviewed: {sm['failed']}\n\n"
                    f"Open the results: {base}/bulk/{batch['id']}\n")


def run_queue_once():
    """One worker step. Used by the background thread and by tests."""
    return JOBS.run_once(process_job, notify_batch)


@app.on_event("startup")
def start_worker():
    JOBS.reset_stuck()
    sweep_uploads()
    if os.environ.get("BG_WORKER", "1") != "0":
        JOBS.start(process_job, notify_batch)


JOB_BADGE = {"QUEUED": ("Waiting", "neutral", "clock"), "PROCESSING": ("Reviewing now", "warn", "clock"),
             "DONE": ("Reviewed", "ok", "check-circle"), "FAILED": ("Could not review", "bad", "x-circle")}


@app.get("/bulk", response_class=HTMLResponse)
def bulk_form(request: Request):
    u = me(request)
    if not u or u["role"] != "submitter":
        return RedirectResponse("/", 303)
    brands = user_brands(u)
    cid = current_company(request, u)
    projs = RE.authorized_projects(u["id"], cid) if cid else []
    popts = '<option value="">Detect from the video</option>' + "".join(
        f'<option value="{p["id"]}">{e(p["official_name"])}</option>' for p in projs)
    bopts = "".join(f'<option value="{b["id"]}"{" selected" if b["id"] == cid else ""}>{e(b["name"])}</option>' for b in brands)
    exts = ",".join(sorted(ALLOWED))
    form = (f'<form method="post" action="/bulk" enctype="multipart/form-data" data-lock>'
            f'<label for="bc">Company</label><select id="bc" name="brand_id">{bopts}</select><p></p>'
            f'<label for="bl">Spoken language</label><select id="bl" name="language"><option value="auto">Auto-detect</option>'
            f'<option value="mr">Marathi</option><option value="hi">Hindi</option><option value="en">English</option></select><p></p>'
            f'<label for="bp">Project (optional)</label><select id="bp" name="project_id">{popts}</select><p></p>'
            f'<label for="bf">Videos (up to {BULK_MAX_FILES} at a time)</label>'
            f'<input id="bf" type="file" name="files" multiple required accept="{exts}">'
            f'<p class="hint">Up to {MAX_MB} MB each. They are saved first and reviewed one at a time in the background, '
            f'so you can close this page. You get an email when the batch is done if email is set up for this server, '
            f'and the results stay on this page either way.</p>'
            f'<button class="btn" type="submit">{ui.icon("upload", 16)}Upload and review</button></form>')
    recent = []
    for b in JOBS.recent_batches(u["id"]):
        sm = JOBS.summary(b["id"])
        recent.append([f'<a href="/bulk/{b["id"]}">Batch #{b["id"]}</a>', e(b["created_at"]), str(sm["total"]),
                       "Done" if sm["waiting"] == 0 else f'{sm["waiting"]} waiting'])
    body = (ui.page_header("Bulk Upload", "Upload many videos at once. They are queued and reviewed one by one.")
            + '<div class="stack">' + ui.card("New batch", form)
            + ui.card("Your recent batches", ui.table(["Batch", "Started", "Videos", "Status"], recent, "Batches")
                      if recent else ui.empty("No batches yet")) + "</div>")
    return page("Bulk Upload", body, u, "bulk", [("Bulk Upload", None)], request)


@app.post("/bulk")
def bulk_submit(request: Request, brand_id: int = Form(...), language: str = Form("auto"), project_id: str = Form(""),
                files: list[UploadFile] = File(...)):
    u = me(request)
    if not u or u["role"] != "submitter":
        return RedirectResponse("/", 303)
    if not allowed_brand(u, brand_id):
        return err_page(u, "You are not linked to that company.")
    files = [f for f in files if f and f.filename]
    if not files:
        return err_page(u, "Choose at least one file.")
    if too_many_uploads(u, len(files)):
        return err_page(u, too_many_uploads(u, len(files)))
    if len(files) > BULK_MAX_FILES:
        return err_page(u, f"Upload at most {BULK_MAX_FILES} files at a time.")
    if JOBS.pending_count(u["id"]) + len(files) > BULK_MAX_PENDING:
        return err_page(u, "You already have many videos waiting. Wait for them to finish, then upload more.")
    hint = int(project_id) if project_id.isdigit() else None
    if hint and not RE.can_use_project(u["id"], hint):
        return err_page(u, "You do not have access to that project.")
    items, skipped = [], []
    for f in files:
        try:
            path, sha = save_upload(f)
            items.append({"filename": f.filename, "path": path, "sha": sha})
        except Exception as ex_:
            skipped.append(f"{f.filename}: {ex_ if isinstance(ex_, (ValueError, RuntimeError)) else 'upload failed'}")
    if not items:
        return err_page(u, "None of the files could be accepted. " + " ".join(skipped))
    bid = JOBS.create_batch(brand_id, u["id"], items, language if language in ("auto", "mr", "hi", "en") else "auto", hint)
    log(None, u["name"], "BATCH_STARTED", f"Batch {bid}: {len(items)} file(s) queued", brand_id)
    request.session["flash"] = (f"{count_of(len(items), 'video')} queued." + (f" Skipped: {' '.join(skipped)}" if skipped else ""))[:400]
    return RedirectResponse(f"/bulk/{bid}", 303)


@app.get("/bulk/{batch_id}", response_class=HTMLResponse)
def bulk_view(request: Request, batch_id: int):
    u = me(request)
    b = JOBS.get_batch(batch_id)
    if not u or not b or not (b["user_id"] == u["id"] or (u["role"] == "admin" and u["brand_id"] == b["brand_id"])):
        return RedirectResponse("/", 303)
    sm = JOBS.summary(batch_id)
    rows = []
    for j in JOBS.batch_jobs(batch_id):
        txt, tone, ic = JOB_BADGE[j["status"]]
        extra = ""
        if j["status"] == "QUEUED":
            extra = f'<span class="muted"> {JOBS.ahead_of(j)} ahead</span>'
        if j["status"] == "DONE" and j["sub_id"]:
            result = f'{ui.chip(j["sub_status"])} <a href="/s/{j["sub_id"]}">Open report</a>'
        elif j["status"] == "FAILED":
            result = e(j["error"] or "")
        else:
            result = ""
        rows.append([e(j["filename"] or ""), ui.badge(txt, tone, ic) + extra, result])
    done = sm["waiting"] == 0
    refresh = "" if done else '<meta http-equiv="refresh" content="6">'
    stats = (f'<p><b>{sm["total"]}</b> videos. <b>{sm["approved"]}</b> approved, <b>{sm["rejected"]}</b> rejected, '
             f'<b>{sm["check"]}</b> need a person, <b>{sm["failed"]}</b> failed'
             + ("." if done else f', <b>{sm["waiting"]}</b> still waiting. This page refreshes by itself.') + '</p>')
    body = (refresh + ui.page_header(f"Batch #{batch_id}", "Videos are reviewed one at a time in the background.")
            + '<div class="stack">' + ui.card("Summary", stats)
            + ui.card("Videos", ui.table(["File", "Progress", "Result"], rows, "Batch videos"))
            + f'<p><a class="btn secondary" href="/bulk">Back to bulk upload</a></p></div>')
    return page(f"Batch #{batch_id}", body, u, "bulk", [("Bulk Upload", "/bulk"), (f"Batch #{batch_id}", None)], request)
