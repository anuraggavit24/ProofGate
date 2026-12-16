"""Optional AI: reviewer decisions on AI findings, suggested wording, replay of lessons, lesson management.
"""
import json
import os
from datetime import datetime
from fastapi import Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
import learning as LRN
import ai_review as AIR
import ratelimit as RL
import rewrite as RW
import ui
from engine import norm

from proofgate.render import (  # noqa: F401
    SUGGESTABLE,
)
from proofgate.routes.brand import (  # noqa: F401
    admin_only,
    save_reg,
)
from proofgate.pipeline import (  # noqa: F401
    analyze,
    finalize,
    llm_ready,
    status_of,
)
from proofgate.core import (  # noqa: F401
    app,
    can_view,
    e,
    ex,
    get_sub,
    load_reg,
    log,
    me,
    page,
    q,
    rep_of,
)



# ============================================================ AI review decisions
def _ai_target(request, sid, i):
    u, s = admin_only(request), None
    s = get_sub(sid) if u else None
    if not (u and s and s["brand_id"] == u["brand_id"]):
        return None, None, None, None
    rep = rep_of(s)
    fs = rep.get("findings", [])
    if not (0 <= i < len(fs)) or not fs[i].get("ai") or fs[i]["type"] != "BANNED_PARAPHRASE":
        return u, s, rep, None
    return u, s, rep, fs[i]


def _save_after_ai_decision(s, rep):
    finalize(rep)
    if rep.get("needs_confirmation") and not rep["verdict"].startswith("BLOCKED"):
        rep["verdict"] = "CONFIRM - project needs confirming"
    ex("UPDATE submissions SET report=?, verdict=? WHERE id=?", (json.dumps(rep, ensure_ascii=False), rep["verdict"], s["id"]))


@app.post("/ai/{sid}/{i}/dismiss")
def ai_dismiss(request: Request, sid: int, i: int):
    u, s, rep, f = _ai_target(request, sid, i)
    if not f:
        return RedirectResponse(f"/s/{sid}" if u else "/", 303)
    f["dismissed"] = True
    AIR.dismiss(s["brand_id"], f["evidence"])
    _save_after_ai_decision(s, rep)          # status is left for the builder to decide: a dismissal never auto-approves
    log(sid, u["name"], "AI_DISMISSED", f'"{f["evidence"]}" judged harmless', s["brand_id"])
    request.session["flash"] = "Dismissed. This company will not be shown that wording again."
    return RedirectResponse(f"/s/{sid}", 303)


@app.post("/ai/{sid}/{i}/ban")
def ai_ban(request: Request, sid: int, i: int):
    u, s, rep, f = _ai_target(request, sid, i)
    if not f:
        return RedirectResponse(f"/s/{sid}" if u else "/", 303)
    reg = load_reg(u)
    phrase = norm(str(f["evidence"]))[:120]
    if phrase and phrase.lower() not in {x.lower() for x in reg.get("banned_phrases", [])}:
        reg.setdefault("banned_phrases", []).append(phrase)
        save_reg(u, reg)
    f["confirmed"] = True
    _save_after_ai_decision(s, rep)
    log(sid, u["name"], "AI_BANNED", f'"{phrase}" added to banned phrases (resembles "{f.get("matches", "")}")', s["brand_id"])
    request.session["flash"] = "Added to your banned phrases. Future videos using these words are flagged automatically."
    return RedirectResponse(f"/s/{sid}", 303)


# ============================================================ suggested wording
@app.post("/apply-rewrite/{sid}/{i}")
def apply_rewrite(request: Request, sid: int, i: int, variant: int = Form(0)):
    """Apply a counterfactual rewrite variant to the submission draft (advice → chosen fix)."""
    u, s = me(request), get_sub(sid)
    if not (u and s and can_view(u, s)):
        return RedirectResponse("/", 303)
    rep = rep_of(s)
    got = (rep.get("suggestions") or {}).get(str(i)) or {}
    variants = got.get("variants") or []
    text = None
    strategy = got.get("strategy") or "rewrite"
    if variants and 0 <= variant < len(variants):
        text = variants[variant].get("text")
        strategy = variants[variant].get("strategy") or strategy
    elif got.get("rewrite") and variant == 0:
        text = got["rewrite"]
    if not text:
        request.session["flash"] = "No rewrite variant to apply."
        return RedirectResponse(f"/s/{sid}", 303)
    applied = rep.setdefault("applied_rewrites", {})
    applied[str(i)] = {"text": text, "strategy": strategy, "sentence": got.get("sentence") or ""}
    # Also set as the primary suggested rewrite so the side-by-side updates.
    if str(i) in (rep.get("suggestions") or {}):
        rep["suggestions"][str(i)]["rewrite"] = text
        rep["suggestions"][str(i)]["strategy"] = strategy
    # Append a lightweight draft lineage note on the report (passport-lite).
    lineage = rep.setdefault("lineage", [])
    lineage.append({"at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "action": "REWRITE_APPLIED",
                    "finding": i, "strategy": strategy, "text": text[:200]})
    ex("UPDATE submissions SET report=? WHERE id=?", (json.dumps(rep, ensure_ascii=False), sid))
    log(sid, u["name"], "REWRITE_APPLIED", f"Finding {i}: {strategy}", s["brand_id"])
    request.session["flash"] = "Saved as your chosen fix. Change your content to this wording, then resubmit."
    return RedirectResponse(f"/s/{sid}", 303)


@app.post("/suggest/{sid}/{i}")
def suggest_wording(request: Request, sid: int, i: int):
    u, s = me(request), get_sub(sid)
    if not (u and s and can_view(u, s)):
        return RedirectResponse("/", 303)
    ok_, wait_ = RL.hit(f"suggest:{u['id']}", 30, 3600)
    if not ok_:
        request.session["flash"] = f"You have asked for many suggestions. Try again in {RL.wait_text(wait_)}."
        return RedirectResponse(f"/s/{sid}", 303)
    rep = rep_of(s)
    fs = rep.get("findings", [])
    if not (0 <= i < len(fs)) or fs[i]["type"] not in SUGGESTABLE:
        return RedirectResponse(f"/s/{sid}", 303)
    sugg = rep.setdefault("suggestions", {})
    if str(i) in sugg and (sugg[str(i)].get("by") == "ai" or not llm_ready() or fs[i]["type"] == "TERMINOLOGY"):
        return RedirectResponse(f"/s/{sid}", 303)
    if len(sugg) >= 10:
        request.session["flash"] = "Enough suggestions for this video. Fix these first."
        return RedirectResponse(f"/s/{sid}", 303)
    f = fs[i]
    reg = json.loads(q("SELECT registry FROM brands WHERE id=?", (s["brand_id"],))[0]["registry"])
    sentence = LRN._sentence_for(rep, f)
    if not sentence:
        sugg[str(i)] = {"sentence": "", "rewrite": None, "error": "The original sentence is not available.", "by": "none"}
    elif f["type"] == "TERMINOLOGY":
        prefer = ""
        for rule in reg.get("terminology", []):
            a_, _, b_ = norm(rule).partition("=>")
            if a_.strip().lower() == str(f["evidence"]).lower():
                prefer = b_.strip()
        text = RW.replace_term(sentence, str(f["evidence"]), prefer)
        sugg[str(i)] = {"sentence": sentence, "rewrite": text, "by": "rule",
                        "error": None if text else "No preferred wording is set for this term."}
    else:
        text, err = RW.ai_rewrite(sentence, str(f["evidence"]), f["explanation"], reg)
        if not text and (sugg.get(str(i)) or {}).get("rewrite"):
            request.session["flash"] = f"{err} The rule-based suggestion is still shown."
            return RedirectResponse(f"/s/{sid}", 303)
        sugg[str(i)] = {"sentence": sentence, "rewrite": text, "by": "ai", "error": err}
    RW.attach_counterfactuals(rep, reg)
    ex("UPDATE submissions SET report=? WHERE id=?", (json.dumps(rep, ensure_ascii=False), sid))
    log(sid, u["name"], "REWRITE_SUGGESTED", f"Finding {i}: {f['type']}", s["brand_id"])
    return RedirectResponse(f"/s/{sid}", 303)


# ============================================================ replay: before and after lessons
def replay_status(s, use_lessons):
    old = rep_of(s)
    inp = old.get("inputs", {})
    reg = json.loads(q("SELECT registry FROM brands WHERE id=?", (s["brand_id"],))[0]["registry"])
    user = q("SELECT * FROM users WHERE id=?", (s["user_id"],))[0]
    screen = None
    if inp.get("screen") is not None and old.get("screen_meta"):
        screen = {"lines": [{"start": l["start"], "end": l["end"], "text": l["text"], "raw": l.get("raw", l["text"]),
                             "conf": l["conf"]} for l in inp["screen"]], **old["screen_meta"]}
    rep = analyze(user, s["brand_id"], inp.get("segments", []), inp.get("caption", ""), reg,
                  confirmed=old.get("project_ids") or None, is_link=bool(s["source_url"]), screen=screen,
                  use_lessons=use_lessons)
    return status_of(rep)


def replay(brand_id, limit=60):
    """Re-run stored disputed videos with lessons off and on. Nothing is saved."""
    rows = q("""SELECT * FROM submissions WHERE brand_id=? AND dispute_note IS NOT NULL
                AND status IN ('APPROVED','REJECTED_FINAL') ORDER BY id DESC LIMIT ?""", (brand_id, limit))
    out = []
    for s in rows:
        old = rep_of(s)
        learnable = any(f["type"] in LRN.LEARNABLE for f in old.get("findings", []))
        try:
            before, after = replay_status(s, False), replay_status(s, True)
        except Exception:
            before = after = "ERROR"
        out.append({"id": s["id"], "file": s["filename"], "overturned": s["status"] == "APPROVED",
                    "learnable": learnable, "before": before, "after": after})
    rej = ("REJECTED", "BLOCKED")
    ov = [r for r in out if r["overturned"]]
    up = [r for r in out if not r["overturned"]]
    return {"rows": out,
            "overturned": len(ov), "overturned_wording": sum(1 for r in ov if r["learnable"]),
            "rejected_before": sum(1 for r in ov if r["before"] in rej),
            "cleared": sum(1 for r in ov if r["before"] in rej and r["after"] not in rej),
            "upheld": len(up), "wrongly_cleared": sum(1 for r in up if r["before"] in rej and r["after"] not in rej)}


@app.get("/admin/learned/replay", response_class=HTMLResponse)
def learned_replay(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    r = replay(u["brand_id"])
    rows = [[f'<a href="/s/{x["id"]}">#{x["id"]}</a> {e(x["file"] or "")}', "Overturned" if x["overturned"] else "Upheld",
             "Yes" if x["learnable"] else "No (price or fact)", ui.chip(x["before"]) if x["before"] in ui.STATUS else e(x["before"]),
             ui.chip(x["after"]) if x["after"] in ui.STATUS else e(x["after"])] for x in r["rows"]]
    stats = (f'<p>Of <b>{r["overturned"]}</b> disputes you overturned, <b>{r["rejected_before"]}</b> are still rejected without lessons. '
             f'With lessons, <b>{r["cleared"]}</b> of those now clear.</p>'
             f'<p>Of <b>{r["upheld"]}</b> disputes you upheld (the rejection was right), <b>{r["wrongly_cleared"]}</b> would wrongly clear. '
             f'This number should always be 0.</p>'
             f'<p class="muted">Only wording mistakes can be learned. Price and fact disputes are never cleared by lessons. '
             f'This replay re-runs the stored transcripts with the current rules and saves nothing.</p>')
    table = (ui.table(["Video", "Your decision", "Wording issue?", "Without lessons", "With lessons"], rows, "Replay")
             if rows else ui.empty("No resolved disputes yet", "Resolve a dispute first, then replay it here."))
    body = (ui.page_header("Replay disputed videos", "Measures what the lessons change, using your own past decisions.")
            + '<div class="stack">' + ui.card("Result", stats) + ui.card("Videos", table)
            + '<p><a class="btn secondary" href="/admin/learned">Back to Lessons</a></p></div>')
    return page("Replay", body, u, "learned", [("Lessons", "/admin/learned"), ("Replay", None)], request)


# ============================================================ lessons
@app.get("/admin/learned", response_class=HTMLResponse)
def learned_page(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    st = LRN.stats(u["brand_id"])
    rows = []
    for c in LRN.list_lessons(u["brand_id"]):
        state = ui.badge("Active", "ok", "check-circle") if c["active"] else ui.badge("Off", "neutral", "clock")
        cue = "any context" if c["scope"] == "phrase" else (c["cue"] or "-")
        note = f'<div class="muted">{e(c["pending_reason"])}</div>' if c["pending_reason"] else ""
        tog = (f'<form class="u-inline" method="post" action="/admin/learned/toggle">'
               f'<input type="hidden" name="lesson_id" value="{c["id"]}">'
               f'<input type="hidden" name="on" value="{0 if c["active"] else 1}">'
               f'<button class="btn secondary sm" type="submit">{"Switch off" if c["active"] else "Switch on"}</button></form>')
        scope = (f'<form class="u-inline" method="post" action="/admin/learned/scope">'
                 f'<input type="hidden" name="lesson_id" value="{c["id"]}">'
                 f'<input type="hidden" name="scope" value="{"context" if c["scope"] == "phrase" else "phrase"}">'
                 f'<button class="btn secondary sm" type="submit">{"Only in this context" if c["scope"] == "phrase" else "Allow anywhere"}</button></form>')
        rows.append([f'<b>{e(c["summary"] or "")}</b>{note}', e(c["trigger"]), e(cue), e(c["example"] or ""),
                     f'<a href="/s/{c["source_sub"]}">#{c["source_sub"]}</a>', str(c["uses"]), state, tog + " " + scope])
    table = (ui.table(["Lesson", "Phrase", "Harmless when", "Example", "From", "Used", "State", ""], rows, "Lessons")
             if rows else ui.empty("No lessons yet", "When you overturn a dispute about wording, a lesson appears here."))
    body = (ui.page_header("Lessons", "What ProofGate learned from disputes you resolved.")
            + '<div class="stack">'
            + ui.alert(f"Lessons only cover wording and understanding mistakes. {LRN.NEVER_LEARNED.capitalize()} are never learned. "
                       "A lesson clears a flag only when the same phrase appears with the same harmless cue words. "
                       "Anything new still goes to a person or is flagged.", "info", "How this works.")
            + ui.card("Impact", f'<p><b>{st["lessons"]}</b> lessons, <b>{st["active"]}</b> active. '
                      f'<b>{st["cleared"]}</b> flags cleared across <b>{st["videos"]}</b> videos.</p>'
                      f'<p class="muted">AI lesson summaries: {"on" if os.environ.get("GROQ_API_KEY") else "off (lessons use a plain summary and may need your approval)"}.</p>'
                      '<p><a class="btn secondary sm" href="/admin/learned/replay">Replay disputed videos</a></p>')
            + ui.card("Lessons", table) + "</div>")
    return page("Lessons", body, u, "learned", [("Lessons", None)], request)


@app.post("/admin/learned/toggle")
def learned_toggle(request: Request, lesson_id: int = Form(0), on: int = Form(0)):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    if LRN.set_active(u["brand_id"], lesson_id, bool(on)):
        log(None, u["name"], "LESSON_CHANGED", f"Lesson {lesson_id} switched {'on' if on else 'off'}", u["brand_id"])
        request.session["flash"] = "Lesson switched on." if on else "Lesson switched off. That wording is checked normally again."
    return RedirectResponse("/admin/learned", 303)


@app.post("/admin/learned/scope")
def learned_scope(request: Request, lesson_id: int = Form(0), scope: str = Form("context")):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    if LRN.set_scope(u["brand_id"], lesson_id, scope):
        log(None, u["name"], "LESSON_CHANGED", f"Lesson {lesson_id} scope set to {scope}", u["brand_id"])
    return RedirectResponse("/admin/learned", 303)
