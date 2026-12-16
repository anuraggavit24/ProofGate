"""One review and the lists of reviews: result page, project confirmation, disputes, approvals, audit trail.
"""
import json

import math
from urllib.parse import quote
from fastapi import Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
import learning as LRN
import packs
import governance as GOV
import realestate as RE
import ui
from engine import fmt_time

from proofgate.render import (  # noqa: F401
    ACTION_LABEL,
    DECISION_TEXT,
    SECTIONS,
    checks_card,
    claims_table,
    finding_html,
    identity_card,
    list_view,
    scope_sql,
    timeline_html,
)
from proofgate.core import (  # noqa: F401
    LANG_LABEL,
    QUEUE_STATUSES,
    SUB_SQL,
    THRESHOLD,
    app,
    can_view,
    count_of,
    current_company,
    e,
    ex,
    get_sub,
    lang_attr,
    log,
    me,
    new_approval_id,
    page,
    q,
    rep_of,
)
from proofgate.pipeline import (  # noqa: F401
    notify_builders,
    notify_result,
)


    

@app.get("/s/{sid}", response_class=HTMLResponse)
def view_submission(request: Request, sid: int):
    u = me(request)
    if not u:
        return RedirectResponse("/", 303)
    s = get_sub(sid)
    if not s or not can_view(u, s):
        return page("Not found", ui.page_header("Submission not found")
                    + ui.card("", ui.empty("We could not find that submission",
                                           "It may not exist, or you may not have access to it.",
                                           '<a class="btn" href="/">Back to dashboard</a>')),
                    u, "", [("Not found", None)], request)
    rep = rep_of(s)
    admin = u["role"] == "admin"
    tone, ic, why = DECISION_TEXT.get(s["status"], ("neutral", "info", ""))
    findings = rep.get("findings", [])

    # ---- decision summary
    counts = (f'{ui.badge(count_of(rep.get("flags", 0), "violation"), "bad", "x-circle")} '
              f'{ui.badge(str(rep.get("supervision", 0)) + " to check", "warn", "alert")} '
              f'{ui.badge(count_of(rep.get("passed", 0), "claim") + " verified", "ok", "check-circle")}')
    approval = ""
    if s["approval_id"]:
        approval = ui.approval_record(s["approval_id"], s["sha256"])
    summary = ui.card("", f'<div class="verdict {tone}">{ui.icon(ic, 26)}<div><h2>{e(ui.STATUS.get(s["status"], (s["status"],))[0])}</h2>'
                      f'<p>{e(why)}</p><p class="u-mt10">{counts}</p></div></div>{approval}')

    # Brand Risk Radar (explainable pre-flight score) — always compute so older reports still show it
    radar_html, _risk = GOV.risk_radar_html(rep, icon_fn=ui.icon)
    radar_card = ui.card("Brand Risk Radar", radar_html,
                         "Pre-flight score across claims, tone, facts, visual, accessibility and confidentiality. "
                         "Expand any spoke for the concrete findings behind it.")

    # Claim → fact provenance panel
    claim_graph = ui.card("Claim provenance", GOV.claim_graph_html(rep, icon_fn=ui.icon),
                          "Each promotional claim mapped to an approved fact: matched, mismatched, or unsupported.")

    # ---- actions
    actions, dialogs = "", ""
    said_val = (s["dispute_said"] or "") if "dispute_said" in s.keys() else ""
    if not admin and s["user_id"] == u["id"] and s["status"] in ("REJECTED", "BLOCKED"):
        actions = ui.card("What would you like to do?",
                          f'<p class="muted">Fix the issues and <a href="/submit">submit a corrected version</a>, or dispute the '
                          f'decision if you believe a finding is wrong.</p>'
                          f'<button type="button" class="btn secondary" data-dialog="dlg-dispute">{ui.icon("scale", 16)}Raise a dispute</button>')
        dialogs = (
            f'<dialog id="dlg-dispute" class="dlg" aria-labelledby="dlg-dispute-t">'
            f'<form method="post" action="/dispute/{sid}" data-lock>'
            f'<h2 id="dlg-dispute-t">Raise a dispute</h2>'
            f'<p class="muted">Explain why the finding is wrong. Mention the time in the video if you can. A builder will review it.</p>'
            f'<label for="dsp-said">What did you actually say? <span class="muted">(optional, helps the builder check quickly)</span></label>'
            f'<input id="dsp-said" name="said" maxlength="80" placeholder="Example: 1 crore 30 lakh">'
            f'<label for="dsp-note">Why is the finding wrong? <span class="req">(required)</span></label>'
            f'<textarea id="dsp-note" name="note" rows="3" maxlength="1000" required></textarea>'
            f'<div class="dlg-actions"><button type="button" class="btn secondary" data-close>Cancel</button>'
            f'<button type="submit" class="btn primary">Submit dispute</button></div></form></dialog>')
    elif not admin and s["status"] == "DISPUTED":
        you_said = f'<p><b>You said:</b> {e(said_val)}</p>' if said_val else ""
        actions = ui.card("Your dispute", f'<p>{e(s["dispute_note"] or "")}</p>{you_said}'
                          '<p class="muted">Waiting for a builder to review it. You will see the outcome here.</p>')
    if admin and s["brand_id"] == u["brand_id"] and s["status"] in QUEUE_STATUSES:
        disputed = s["status"] == "DISPUTED"
        ctx = ""
        if disputed:
            ctx = f'<p><b>Creator\'s explanation:</b> {e(s["dispute_note"] or "")}</p>'
            if said_val:
                ctx += f'<p><b>What the creator says they said:</b> {e(said_val)}</p>'
            ctx += ('<p class="muted">If you overturn a wording flag (a banned or unsupported phrase), an AI writes a lesson '
                    'from both notes. Next time the same phrase appears in the same context it passes by precedent. '
                    'Anything new is still flagged or sent to a person. Prices and facts are never learned. '
                    'Manage lessons under Lessons.</p>')
        yes, no = ("Overturn decision", "Uphold rejection") if disputed else ("Approve", "Reject")
        actions = ui.card("Your decision", ctx + '<p class="muted">Review the findings, then record a decision. '
                          'It is saved to the audit trail. With focus in this card: <kbd>A</kbd> approve, <kbd>R</kbd> reject, <kbd>N</kbd> next in queue.</p>'
                          f'<div class="form-actions"><button type="button" class="btn success" data-dialog="dlg-approve" data-key="a" aria-keyshortcuts="A">{ui.icon("thumbs-up", 16)}{yes}</button>'
                          f'<button type="button" class="btn danger" data-dialog="dlg-reject" data-key="r" aria-keyshortcuts="R">{ui.icon("thumbs-down", 16)}{no}</button></div>',
                          cls="keyscope")
        dialogs = (ui.confirm_dialog("dlg-approve", f"{yes}?",
                                     "This approves the content and issues an approval ID." if not disputed else
                                     "This approves the content and issues an approval ID. The creator's dispute is resolved in their favour.",
                                     f"/decide/{sid}", yes, "success", ("note", "Note", False), {"decision": "approve"})
                   + ui.confirm_dialog("dlg-reject", f"{no}?",
                                       "This is a final decision for this submission." if not disputed else
                                       "The original rejection stands and the dispute is closed.",
                                       f"/decide/{sid}", no, "danger", ("note", "Reason for the creator", True),
                                       {"decision": "reject"}))
    if s["decision_note"]:
        actions += ui.card("Reviewer note", f'<p class="u-m0">{e(s["decision_note"])}</p>')

    # ---- left column: details + transcript
    lang = s["language"] if s["language"] in ("mr", "hi", "en") else ""
    src = ""
    if s["source_url"]:
        src = (f'<dt>Source link</dt><dd><a href="{e(s["source_url"])}" target="_blank" rel="noopener noreferrer">'
               f'{e(s["source_url"])}</a></dd>')
    ckind = rep.get("kind", "video")
    klabel = {"image": "Image", "document": "Document" if not s["source_url"] else "Web page"}.get(ckind, "Video")
    langrow = (f'<dt>Spoken language</dt><dd>{e(LANG_LABEL.get(s["language"], s["language"] or ""))}</dd>' if ckind == "video" else "")
    details = ui.card("Submission details", f"""<dl class="kv"><dt>{klabel}</dt><dd>{e(s["filename"] or "Untitled")}</dd>
      <dt>Company</dt><dd>{e(s["bname"])}</dd><dt>Submitted by</dt><dd>{e(s["uname"])}</dd>
      <dt>Submitted</dt><dd>{e(s["created_at"])}</dd>{langrow}{src}</dl>"""
                      + (ui.alert("This was fetched from a link. The platform's copy can differ from the original file, so the "
                                  "file-hash check does not apply to link submissions.", "info") if s["source_url"] else ""))
    tr = rep.get("transcript", [])
    if tr:
        rows = "".join(
            f'<div class="tr-row{" low" if t["conf"] < THRESHOLD else ""}"><time>{fmt_time(t["start"])}</time>'
            f'<span{f" lang={lang}" if lang else lang_attr(t["text"], rep)}>{e(t["text"])}</span>'
            f'<span class="muted conf">{round(t["conf"] * 100)}%{" (low)" if t["conf"] < THRESHOLD else ""}</span></div>'
            for t in tr)
        transcript = ui.card("Transcript and recognition confidence",
                             f'<p class="muted">Confidential terms are redacted. Highlighted lines had low recognition '
                             f'confidence and may contain mistakes.</p>{rows}')
    elif ckind != "video":
        transcript = ""
    else:
        transcript = ui.card("Transcript and recognition confidence", ui.empty("No transcript available"))
    scr_lines = rep.get("inputs", {}).get("screen") or []
    meta = rep.get("screen_meta")
    if meta is not None:
        if scr_lines:
            timed = ckind == "video"
            def _conf(l):
                c = l.get("conf")
                if not isinstance(c, (int, float)) or (ckind not in ("video", "image") and c >= 0.995):
                    return '<span class="muted conf"></span>'
                return f'<span class="muted conf">{round(c * 100)}%</span>'
            srows = "".join(
                f'<div class="tr-row"><time>{fmt_time(l["start"]) if timed else ""}</time><span{lang_attr(l.get("raw") or l["text"], rep)}>{e(l.get("raw") or l["text"])}</span>'
                f'{_conf(l)}</div>' for l in scr_lines)
        else:
            srows = ui.empty("No text was found on screen")
        if ckind == "video":
            transcript += ui.card("Text read from the screen",
                                  f'<p class="muted">{meta["frames"]} frames read (2 per second plus every scene change). '
                                  f'Each line is shown once, at the first time it appeared.</p>{srows}')
        else:
            note_ = ('Each line that was read and checked, with OCR confidence. A price on its own line is joined '
                     'with the label above it, so it is checked against the right variant.' if ckind == "image"
                     else "Each line that was checked.")
            transcript += ui.card("Text read from the image" if ckind == "image" else "Text of the document",
                                  f'<p class="muted">{note_}</p>' + srows)

    cleared = rep.get("cleared") or []
    if cleared:
        crows = "".join(
            f'<div class="tr-row"><time>{fmt_time(c["time"])}</time><span><b>"{e(c["evidence"])}"</b> not flagged. {e(c["summary"])} '
            f'<a href="/s/{c["source_sub"]}">Decision in #{c["source_sub"]}</a></span></div>' for c in cleared)
        transcript += ui.card("Cleared by earlier builder decisions",
                              '<p class="muted">A builder already decided this wording is harmless in this context. '
                              'Anything new would still be flagged.</p>' + crows)

    # ---- right column: grouped findings
    parts, clean = [], []
    used = set()
    can_sug = (admin and s["brand_id"] == u["brand_id"]) or s["user_id"] == u["id"]
    can_dec = admin and s["brand_id"] == u["brand_id"]
    claims = rep.get("claims", [])
    try:
        sub_reg = json.loads(q("SELECT registry FROM brands WHERE id=?", (s["brand_id"],))[0]["registry"] or "{}")
    except Exception:
        sub_reg = {}
    sub_domain = sub_reg.get("domain", "property")
    industry = packs.industry_of(sub_reg)
    for title, test in SECTIONS:
        fs = [f for f in findings if test(f["type"])]
        used.update(id(f) for f in fs)
        if sub_domain != "property" and title.startswith("Property facts"):
            if not fs:
                continue                   # a food or bank company has no property checks: do not list them as passed
            title = "Offers, dates and other facts"
        inner = ""
        if title == "Price verification" and claims and "verdict" in claims[0]:
            pass
        elif title == "Price verification" and claims:
            crow = []
            for c in claims:
                when = "Caption" if c.get("source") == "caption" else fmt_time(c["time"])
                crow.append([e(when), e(c["heard"]), e(c["config"]), e(c["approved"]),
                             {"PASS": ui.badge("Matches", "ok", "check-circle"), "FLAG": ui.badge("Mismatch", "bad", "x-circle")}.get(
                                 c["status"], ui.badge("Needs check", "warn", "alert"))])
            inner += ui.table(["Time", "Detected", "Compared with", "Approved", "Result"], crow, "Price claims")
            inner += '<p></p>'
        inner += "".join(finding_html(f, sid, rep, can_sug, can_dec, industry) for f in fs)
        if inner:
            parts.append(f'<h3 class="sec-title">{e(title)}</h3>{inner}')
        else:
            clean.append(title.lower())
    other = [f for f in findings if id(f) not in used]
    if other:
        parts.append('<h3 class="sec-title">Other checks</h3>' + "".join(finding_html(f, sid, rep, can_sug, can_dec, industry) for f in other))
    unchecked = s["status"] in ("NEEDS_CONFIRMATION", "PROCESSING", "QUEUED", "FAILED")
    if unchecked:
        # nothing was compared yet: saying "no issues" here would read as a pass
        clean = []
        parts.insert(0, ui.empty("Not checked yet",
                                 "Prices and facts are only checked once the project or product is confirmed. "
                                 "Nothing on this page is a pass." if s["status"] == "NEEDS_CONFIRMATION"
                                 else "This content has not been checked yet.", "", "search"))
    elif not findings and not claims:
        parts.append(ui.empty("No issues found", "Nothing in this content broke a rule."))
    if clean and (findings or claims) and not unchecked:
        parts.append(f'<p class="muted u-mt12">{ui.icon("check-circle", 14)} No issues found in: {", ".join(clean)}.</p>')
    if s["source_url"]:
        cf = [f for f in findings if f.get("source") == "caption"]
        parts.append('<h3 class="sec-title">Link metadata</h3><p class="muted">'
                     + (f'{count_of(len(cf), "finding")} came from the post title or description (marked above).' if cf
                        else "The post title and description were checked and had no findings.") + "</p>")
    air = rep.get("ai_review") or {}
    ai_card = ""
    if air:
        body_ = f'<p class="muted">{e(air.get("text", ""))}</p>'
        if air.get("why") and admin:
            body_ += f'<p class="muted u-fs13">Reason: {e(air["why"])}</p>'
        if air.get("summary"):
            en = air.get("summary_en") or ""
            body_ = (f'<p><b>What was said:</b> {e(air["summary"])}</p>'
                     + (f'<p class="muted"><b>In English:</b> {e(en)}</p>' if en and en != air["summary"] else "")
                     + body_)
        ai_card = ui.card("AI review", body_, "Advice only. The AI never approves or rejects. Rules and people decide.")
    findings_card = ui.card("Compliance findings", "".join(parts))
    new_claims = [c for c in claims if "verdict" in c]
    claims_card = (ui.card("Claim-by-claim checks", claims_table(new_claims, timed=ckind in ("video", "audio")),
                           "Every claim found in the content, what it was compared with, and the result.") if new_claims else "")
    extra = identity_card(rep) + checks_card(rep)
    notes = ""
    if rep.get("duplicate_of") and rep["duplicate_of"] != sid:
        notes += ui.alert(f'An identical file was already submitted as #{rep["duplicate_of"]}.', "info", "Duplicate file.")
    if s["approval_id"]:
        rs, why_ = RE.reuse_status(sid, rep, s["user_id"], s["brand_id"])
        if rs == "OK":
            notes += ui.alert("Facts used for this approval are still current and the creator still has access. "
                              "This is a check at this moment, not a permanent guarantee.", "ok", "Reuse check: no change found.")
        else:
            notes += ui.alert("; ".join(why_) + ". The original approval is unchanged, but this content should be re-checked before it is used again.",
                              "warn", "Re-check needed before reuse.")
    confirm = ""
    if not admin and s["user_id"] == u["id"] and s["status"] == "NEEDS_CONFIRMATION":
        cands = [RE.get_project(i) for i in rep.get("candidates", [])]
        auth = RE.authorized_projects(u["id"], s["brand_id"])
        opts_ = {p["id"]: p for p in auth}
        for c_ in cands:
            if c_ and c_["id"] not in opts_ and False:
                pass
        pool = [p for p in auth] if not cands or any(c_ is None for c_ in cands) else [opts_[c_["id"]] for c_ in cands if c_ and c_["id"] in opts_]
        if not pool:
            pool = auth
        boxes = "".join(f'<label class="check"><input type="checkbox" name="project_id" value="{p["id"]}"> '
                        f'{e(p["official_name"])}{" (" + e(p["city"]) + ")" if p["city"] else ""}</label>' for p in pool)
        confirm = ui.card("Which project is this video about?",
                          f'<form method="post" action="/confirm/{sid}" data-lock><p class="muted">Tick every project the video promotes. '
                          f'Prices and facts are then checked against those projects only.</p>{boxes}'
                          f'<p></p><button class="btn" type="submit">Confirm and continue</button></form>')

    au = q("SELECT * FROM audit WHERE sub_id=? ORDER BY id", (sid,))
    audit = ui.card("History", timeline_html(au))

    crumbs = [("Review Queue" if admin else "My Submissions", "/queue" if admin else "/reviews"), (f"Submission #{sid}", None)]
    nxt_link = ""
    if admin and s["brand_id"] == u["brand_id"]:
        nx = q("SELECT id FROM submissions WHERE brand_id=? AND status IN ('SUPERVISION','DISPUTED') AND id<>? "
               "ORDER BY id LIMIT 1", (s["brand_id"], sid))
        if nx:
            nxt_link = (f'<a class="btn" href="/s/{nx[0]["id"]}" data-key="n">'
                        f'Next in queue (#{nx[0]["id"]}){ui.icon("arrow-right", 16)}</a>')
    body = (ui.page_header(f"Submission #{sid}", e(s["filename"] or ""),
                           f'<a class="btn secondary" href="/reviews">{ui.icon("list", 16)}Back to list</a>' + nxt_link)
            + '<div class="stack"><div class="stats record">'
            + ui.stat("Status", ui.chip(s["status"]))
            + ui.stat("Submitted", e(s["created_at"] or ""))
            + ui.stat("Creator", ui.avatar(s["uname"]) + e(s["uname"]))
            + ui.stat("Company", ui.avatar(s["bname"]) + e(s["bname"]))
            + '</div>' + summary + notes + confirm
            + '<div class="split"><div class="stack">' + findings_card + '</div><div class="stack rail">'
            + actions + ai_card + radar_card + '</div></div>'
            + ui.disclosure("Evidence and history",
                            '<div class="cols"><div class="stack">' + details + extra + claim_graph + transcript
                            + '</div><div class="stack">' + claims_card + audit + '</div></div>',
                            "What was checked, how claims map to approved facts, the text read, and the audit trail.")
            + '</div>' + dialogs)
    return page(f"Submission {sid}", body, u, "queue" if admin and s["status"] in QUEUE_STATUSES else "reviews", crumbs, request)


@app.post("/dispute/{sid}")
def dispute(request: Request, sid: int, note: str = Form(""), said: str = Form("")):
    u, s = me(request), get_sub(sid)
    if u and s and s["user_id"] == u["id"] and s["status"] in ("REJECTED", "BLOCKED") and note.strip():
        ex("UPDATE submissions SET status='DISPUTED', dispute_note=?, dispute_said=? WHERE id=?",
           (note.strip()[:1000], said.strip()[:80], sid))
        detail = note.strip()[:300]
        if said.strip():
            detail += f" (creator says they said: {said.strip()[:80]})"
        log(sid, u["name"], "DISPUTE_RAISED", detail)
        notify_builders(sid, "dispute")
        request.session["flash"] = "Dispute sent to the builder."
    return RedirectResponse(f"/s/{sid}", 303)


@app.post("/decide/{sid}")
def decide(request: Request, sid: int, decision: str = Form(...), note: str = Form("")):
    u, s = me(request), get_sub(sid)
    if (u and s and u["role"] == "admin" and s["brand_id"] == u["brand_id"]
            and s["status"] in ("SUPERVISION", "DISPUTED")):
        was_dispute = s["status"] == "DISPUTED"
        if decision == "approve":
            status, approval = "APPROVED", new_approval_id()
            action = "DISPUTE_OVERTURNED" if was_dispute else "APPROVED"
        else:
            status, approval = "REJECTED_FINAL", None
            action = "DISPUTE_UPHELD" if was_dispute else "REJECTED"
        ex("UPDATE submissions SET status=?, approval_id=?, decision_note=? WHERE id=?",
           (status, approval, note.strip()[:1000], sid))
        log(sid, u["name"], action, (approval or "") + (" " + note.strip()[:300] if note.strip() else ""))
        notify_result(sid, decided_by=u["name"], note=note.strip()[:500])
        if was_dispute and decision == "approve":
            try:
                made = LRN.create_from_dispute(get_sub(sid), rep_of(s), s["dispute_note"] or "", note.strip()[:300], u["name"])
                for m in made:
                    if m["reused"]:
                        continue
                    log(sid, "ProofGate engine", "LESSON_LEARNED",
                        f'Lesson #{m["id"]} ({"active" if m["active"] else "waiting for approval"}): {m["summary"]}', u["brand_id"])
                if made and any(not m["reused"] for m in made):
                    request.session["flash"] = ("Decision recorded. ProofGate wrote a lesson from this dispute. "
                                                "Prices and facts are never learned. Review it under Lessons.")
                    return RedirectResponse(f"/s/{sid}", 303)
            except Exception:
                pass  # learning must never block a decision
        request.session["flash"] = "Decision recorded: " + ui.STATUS[status][0] + "."
    return RedirectResponse(f"/s/{sid}", 303)


@app.get("/queue", response_class=HTMLResponse)
def queue_page(request: Request):
    return list_view(request, "queue")


@app.get("/reviews", response_class=HTMLResponse)
def reviews_page(request: Request):
    return list_view(request, "reviews")


# --------------------------------------------------------------------- disputes
@app.get("/disputes", response_class=HTMLResponse)
def disputes_page(request: Request):
    u = me(request)
    if not u:
        return RedirectResponse("/", 303)
    admin = u["role"] == "admin"
    where, args = scope_sql(request, u)
    rows = q(SUB_SQL + f"WHERE {where} AND s.id IN (SELECT sub_id FROM audit WHERE action='DISPUTE_RAISED') ORDER BY s.id DESC",
             tuple(args))
    open_rows = [r for r in rows if r["status"] == "DISPUTED"]
    done = [r for r in rows if r["status"] != "DISPUTED"]

    def tbl(rs, resolved):
        if not rs:
            return ui.empty("No resolved disputes" if resolved else "No open disputes",
                            "Disputes appear here after a creator challenges a rejection." if admin else
                            "If a rejection looks wrong, open the submission and choose Raise a dispute.")
        heads = ["Submission"] + (["Creator"] if admin else []) + ["Explanation", "Outcome" if resolved else "Status", "Action"]
        out = []
        for r in rs:
            outcome = ({"APPROVED": ui.badge("Decision overturned", "ok", "check-circle"),
                        "REJECTED_FINAL": ui.badge("Decision upheld", "bad", "x-circle")}.get(r["status"], ui.chip(r["status"]))
                       if resolved else ui.chip(r["status"]))
            lbl = "Resolve" if admin and not resolved else "View"
            out.append([f'<a href="/s/{r["id"]}"><b>#{r["id"]}</b></a><span class="trunc">{e(r["filename"] or "")}</span>']
                       + ([e(r["uname"])] if admin else [])
                       + [f'<span class="trunc u-w340" title="{e(r["dispute_note"] or "")}">{e(r["dispute_note"] or "")}</span>',
                          outcome, f'<a class="btn sm" href="/s/{r["id"]}" aria-label="{lbl} dispute for submission {r["id"]}">{lbl}</a>'])
        return ui.table(heads, out, "Disputes")
    body = (ui.page_header("Disputes", "A creator can dispute a rejection. A builder then upholds the rejection or overturns it. "
                           "Every resolution is recorded in the audit trail.")
            + '<div class="stack">' + ui.card(f"Open ({len(open_rows)})", tbl(open_rows, False))
            + ui.card(f"Resolved ({len(done)})", tbl(done, True)) + '</div>')
    return page("Disputes", body, u, "disputes", [("Disputes", None)], request)


# ------------------------------------------------------------------- approvals
@app.get("/approvals", response_class=HTMLResponse)
def approvals_page(request: Request):
    u = me(request)
    if not u:
        return RedirectResponse("/", 303)
    admin = u["role"] == "admin"
    where, args = scope_sql(request, u)
    term = request.query_params.get("q", "").strip()[:60]
    w2, a2 = where + " AND s.approval_id IS NOT NULL", list(args)
    if term:
        w2 += " AND (s.approval_id LIKE ? OR s.filename LIKE ?)"
        a2 += [f"%{term}%", f"%{term}%"]
    rows = q(f"""SELECT s.*, u.name AS uname, b.name AS bname,
                 (SELECT MAX(at) FROM audit a WHERE a.sub_id=s.id AND a.action IN ('AUTO_APPROVED','APPROVED','DISPUTE_OVERTURNED')) AS approved_at
                 FROM submissions s JOIN users u ON u.id=s.user_id JOIN brands b ON b.id=s.brand_id
                 WHERE {w2} ORDER BY s.id DESC LIMIT 200""", tuple(a2))
    search = (f'<div class="toolbar"><form method="get" action="/approvals" role="search">'
              f'<label class="sr-only" for="q">Search approval records</label>'
              f'<input id="q" type="search" name="q" value="{e(term)}" placeholder="Search by approval ID or file">'
              f'<button class="btn secondary" type="submit">{ui.icon("search", 16)}Search</button></form></div>')
    if rows:
        out = []
        for r in rows:
            h = r["sha256"] or ""
            verif = (ui.badge("Not applicable (link)", "neutral", "link") if r["source_url"]
                     else ui.badge("Verifiable by file", "ok", "file-check"))
            out.append([f'<b class="mono">{e(r["approval_id"])}</b>', f'<a href="/s/{r["id"]}">#{r["id"]}</a><span class="trunc">{e(r["filename"] or "")}</span>',
                        e(r["bname"]), f'<span class="muted">{e(r["approved_at"] or r["created_at"])}</span>',
                        f'<span class="mono" title="{e(h)}">{e(h[:12])}…</span>' if h else "-", verif])
        listing = ui.table(["Approval ID", "Submission", "Company", "Approved", "SHA-256", "Verification"], out, "Approval records")
    else:
        listing = ui.empty("No approval records yet", "An approval ID is issued when a submission is auto-approved or a reviewer approves it.")
    body = (ui.page_header("Approval Records", "Each approved file has an approval ID and a SHA-256 fingerprint. "
                           "You can check a file against these records on the Verify a File page.",
                           '<a class="btn secondary" href="/verify">Verify a File</a>')
            + ui.card("", search + listing))
    return page("Approval Records", body, u, "approvals", [("Approval Records", None)], request)


# ----------------------------------------------------------------------- audit
@app.get("/audit", response_class=HTMLResponse)
def audit_page(request: Request):
    u = me(request)
    if not u:
        return RedirectResponse("/", 303)
    admin = u["role"] == "admin"
    term = request.query_params.get("q", "").strip()[:60]
    try:
        pg = max(1, int(request.query_params.get("page", "1")))
    except ValueError:
        pg = 1
    if admin:
        where, args = "(s.brand_id=? OR a.brand_id=?)", [u["brand_id"], u["brand_id"]]
    else:
        where, args = "s.user_id=? AND s.brand_id=?", [u["id"], current_company(request, u)]
    if term:
        where += " AND (a.actor LIKE ? OR a.action LIKE ? OR a.note LIKE ? OR CAST(a.sub_id AS TEXT)=?)"
        args += [f"%{term}%", f"%{term.upper().replace(' ', '_')}%", f"%{term}%", term.lstrip("#")]
    frm = "FROM audit a LEFT JOIN submissions s ON s.id=a.sub_id"
    total = q(f"SELECT COUNT(*) AS c {frm} WHERE {where}", tuple(args))[0]["c"]
    pages = max(1, math.ceil(total / 25))
    pg = min(pg, pages)
    rows = q(f"SELECT a.* {frm} WHERE {where} ORDER BY a.id DESC LIMIT 25 OFFSET {(pg - 1) * 25}", tuple(args))
    search = (f'<div class="toolbar"><form method="get" action="/audit" role="search">'
              f'<label class="sr-only" for="q">Search the audit trail</label>'
              f'<input id="q" type="search" name="q" value="{e(term)}" placeholder="Search by person, action or submission number">'
              f'<button class="btn secondary" type="submit">{ui.icon("search", 16)}Search</button></form></div>')
    if rows:
        out = [[f'<span class="muted">{e(a["at"])}</span>', e(a["actor"]), f'<b>{e(ACTION_LABEL.get(a["action"], a["action"]))}</b>',
                f'<a href="/s/{a["sub_id"]}">#{a["sub_id"]}</a>' if a["sub_id"] else "-", e(a["note"] or "")] for a in rows]
        listing = ui.table(["When", "Who", "Event", "Submission", "Details"], out, "Audit trail") + \
            ui.pager("/audit" + (f"?q={quote(term)}" if term else ""), pg, pages)
    else:
        listing = ui.empty("No events found", "Events appear as submissions are made and decided." if not term else "Try a different search.")
    body = (ui.page_header("Audit Trail", "A history of what happened and who did it, newest first. This is a record of past events, "
                           "not the current status of a submission. File verification checks are not recorded here.")
            + ui.card("", search + listing))
    return page("Audit Trail", body, u, "audit", [("Audit Trail", None)], request)
