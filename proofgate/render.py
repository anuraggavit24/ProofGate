"""How a review is shown: findings grouped into sections, status banners, claims tables.
"""
import math
from collections import Counter
from urllib.parse import quote
from fastapi.responses import RedirectResponse
import assets as AST
import governance as GOV
import packs
import ui
from engine import fmt_time

from proofgate.core import (  # noqa: F401
    APPROVED_STATUSES,
    PAGE_SIZE,
    REJECTED_STATUSES,
    SUB_SQL,
    count_of,
    current_company,
    e,
    lang_attr,
    me,
    page,
    q,
    rep_of,
    sub_table,
)
from proofgate.pipeline import (  # noqa: F401
    TYPE_LABEL,
    llm_ready,
)

for _k in ("AREA", "BATHROOMS", "POSSESSION", "RERA", "OFFER", "DISTANCE", "BOOKING", "PRICE", "CUSTOM"):
    TYPE_LABEL[_k + "_UNVERIFIABLE"] = "No approved fact to compare with (not a confirmed error)"
UNCERTAIN = {"PRICE_UNIT_CHECK", "PRICE_LOW_CONFIDENCE", "UNCLEAR_AMOUNT", "PRICE_NOT_IN_REGISTRY"}
SECTIONS = [
    ("Price verification", lambda t: t.startswith("PRICE_") and not t.endswith("_UNVERIFIABLE") or t == "UNCLEAR_AMOUNT"),
    ("Product facts (your own fact types: discount, warranty, fees, dates...)", lambda t: t.startswith("CUSTOM_")),
    ("Property facts (area, bathrooms, possession, RERA, offers, distance)",
     lambda t: not t.startswith("CUSTOM_") and (t.endswith("_CHECK") and not t.startswith("PRICE_") or t.endswith("_UNVERIFIABLE"))),
    ("Project and permission", lambda t: t in ("UNAUTHORIZED_PROJECT", "PROJECT_UNCERTAIN", "IDENTITY_WEAK")),
    ("Restricted or banned language", lambda t: t in ("BANNED_PHRASE", "BANNED_PHRASE_LIKELY")),
    ("Confidential information", lambda t: t in ("CONFIDENTIAL_DATA", "CONFIDENTIAL_LIKELY")),
    ("Hidden instructions for AI reviewers", lambda t: t == "PROMPT_INJECTION"),
    ("Contact information", lambda t: t == "UNKNOWN_CONTACT"),
    ("Claims requiring evidence", lambda t: t == "UNSUPPORTED_CLAIM"),
    ("Different wording of a banned phrase (AI)", lambda t: t == "BANNED_PARAPHRASE"),
    ("Wording and tone suggestions", lambda t: t in ("TERMINOLOGY", "TONE", "AI_TONE", "AI_TERMINOLOGY", "AI_CLARITY",
                                                     "AI_ADVICE", "AI_LOWCONF")),
    ("Speech clarity", lambda t: t == "SPEECH_UNCLEAR"),
    ("Brand assets and accessibility", lambda t: t in AST.ASSET_TYPES),
]
SUGGESTABLE = ("BANNED_PHRASE", "UNSUPPORTED_CLAIM", "TERMINOLOGY", "TONE")
ACTION_LABEL = {
    "SUBMITTED": "Submission received", "SUBMITTED_LINK": "Link submission received",
    "AUTO_REVIEW": "Analysis completed", "AUTO_APPROVED": "Auto-approved", "APPROVED": "Approved by reviewer",
    "REJECTED": "Rejected by reviewer", "DISPUTE_RAISED": "Dispute raised",
    "DISPUTE_OVERTURNED": "Dispute resolved: decision overturned", "DISPUTE_UPHELD": "Dispute resolved: decision upheld",
    "RULE_ADDED": "Brand rule added", "RULE_CHANGED": "Brand rule changed", "RULE_REMOVED": "Brand rule removed",
    "FACTS_UPDATED": "Brand details updated", "PROJECT_CONFIRMED": "Project confirmed by submitter",
    "DUPLICATE_FOUND": "Identical file found", "PROJECT_ADDED": "Project added", "PROJECT_EDITED": "Project details changed",
    "FACT_SET": "Approved fact saved", "FACT_ENDED": "Approved fact withdrawn", "ACCESS_GRANTED": "Project access granted",
    "ACCESS_REVOKED": "Project access revoked", "UNIT_ADDED": "Property type added", "RERA_RECORDED": "RERA check recorded",
    "PRICE_SAVED": "Approved price saved", "PRICE_REMOVED": "Approved price removed",
    "RULES_IMPORTED": "Brand rules imported from document",
    "LESSON_LEARNED": "Lesson written from dispute", "LESSON_APPLIED": "Earlier decision applied",
    "LESSON_CHANGED": "Lesson changed", "COMPANY_CREATED": "Company created", "INVITE_CREATED": "Invite created",
    "INVITE_ACCEPTED": "Invite accepted", "INVITE_CANCELLED": "Invite cancelled", "MEMBER_REMOVED": "Member removed",
    "REWRITE_SUGGESTED": "Wording suggestion created", "REWRITE_APPLIED": "Suggested wording chosen",
    "PACK_APPLIED": "Industry rules added", "FACT_TYPE_SET": "Fact type saved", "PASSWORD_RESET_REQUESTED": "Password reset requested",
    "PASSWORD_RESET": "Password reset", "PASSWORD_CHANGED": "Password changed", "FACT_TYPE_REMOVED": "Fact type removed",
    "IMPORT_APPLIED": "Products and facts imported", "SAMPLE_LOADED": "Sample data loaded", "AI_DISMISSED": "AI concern dismissed", "AI_BANNED": "AI concern added to banned phrases", "BATCH_STARTED": "Bulk batch queued", "BATCH_DONE": "Bulk batch finished",
}
DECISION_TEXT = {
    "AUTO_APPROVED": ("ok", "check-circle", "Every price matched the approved facts and nothing needed a person to check."),
    "APPROVED": ("ok", "check-circle", "A reviewer looked at this submission and approved it."),
    "REJECTED": ("bad", "x-circle", "One or more claims break the brand rules. Fix the issues below and resubmit, or dispute the decision if you think it is wrong."),
    "BLOCKED": ("bad", "x-circle", "Confidential company information was mentioned, so this cannot be approved. Remove it and resubmit."),
    "REJECTED_FINAL": ("bad", "x-circle", "A reviewer looked at this submission and upheld the rejection."),
    "NEEDS_CONFIRMATION": ("warn", "search", "ProofGate is not certain which project this video is about, so it did not check prices against a guess. Choose the project below to continue."),
    "SUPERVISION": ("warn", "alert", "ProofGate could not be sure about some parts of this content, so a person must check it. This is not a confirmed violation."),
    "DISPUTED": ("warn", "scale", "The creator disagreed with the rejection. A reviewer must uphold or overturn it."),
}


def finding_html(f, sid=None, rep=None, can_suggest=False, can_decide=False, industry=None):
    tone = {"FLAG": "bad", "SUPERVISION": "warn", "NOTE": "neutral"}.get(f["status"], "ok")
    if f.get("dismissed"):
        tone = "neutral"
    kind = f["type"]
    label = TYPE_LABEL.get(kind, kind.replace("_", " ").title())
    cap = f.get("source") == "caption"
    where = ("Post title or description" if cap else f'On screen at {fmt_time(f["time"])}' if f.get("source") == "screen"
             else f'Spoken at {fmt_time(f["time"])}')
    k_ = (rep or {}).get("kind", "video")
    if k_ != "video" and f.get("source") == "screen":
        where = {"image": "In the image", "document": "In the document"}.get(k_, "In the content")
    chip_txt = {"SUPERVISION": "Needs a human check", "NOTE": "Suggestion"}.get(f["status"], "Violation")
    if f.get("dismissed"):
        chip_txt = "Dismissed by a builder"
    status_chip = ui.badge(chip_txt, tone, {"warn": "alert", "neutral": "info"}.get(tone, "x-circle"))
    conf = ""
    if f.get("confidence") is not None and not cap and float(f["confidence"]) < 0.995:
        conf = f' <span class="muted">Recognition confidence {round(float(f["confidence"]) * 100)}%</span>'
    note = ""
    if kind in UNCERTAIN:
        note = ('<dt>Note</dt><dd>This is an uncertainty, not a confirmed violation. The amount may have been misheard or '
                'a unit (lakh or crore) may be wrong, so a person should listen to this moment.</dd>')
    sug = ""
    if sid is not None and rep is not None and "i" in f and kind in SUGGESTABLE:
        got = (rep.get("suggestions") or {}).get(str(f["i"]))
        applied = (rep.get("applied_rewrites") or {}).get(str(f["i"]))
        if got and got.get("rewrite"):
            by = ("Rule-based suggestion (no AI). Check it fits before using it." if got.get("by") == "rule"
                  else "AI-written. Check it before using it.")
            strat = f' · {e(got.get("strategy", "").replace("_", " "))}' if got.get("strategy") else ""
            side = (
                f'<div class="side-by-side"><div class="pane orig"><div class="lbl">Original</div>{e(got["sentence"])}</div>'
                f'<div class="pane fix"><div class="lbl">Compliant</div><b>{e(got["rewrite"])}</b></div></div>')
            variants = got.get("variants") or []
            var_html = ""
            if variants:
                bits = []
                for vi, v in enumerate(variants[:3]):
                    bits.append(
                        f'<div class="rewrite-var"><div><div class="strat">{ui.icon("wand", 14)}{e(v.get("label") or v.get("strategy") or "Rewrite")}</div>'
                        f'<div class="u-mt4">{e(v["text"])}</div>'
                        f'<div class="muted u-mt4">{e(v.get("why") or "")}</div></div>'
                        f'<form method="post" action="/apply-rewrite/{sid}/{f["i"]}" data-lock>'
                        f'<input type="hidden" name="variant" value="{vi}">'
                        f'<button class="btn secondary sm" type="submit">{ui.icon("check", 14)}Apply</button></form></div>')
                var_html = f'<div class="rewrite-variants">{"".join(bits)}</div>'
            else:
                var_html = (
                    f'<form class="u-mt8" method="post" action="/apply-rewrite/{sid}/{f["i"]}" data-lock>'
                    f'<input type="hidden" name="variant" value="0">'
                    f'<button class="btn secondary sm" type="submit">{ui.icon("check", 14)}Apply suggestion</button></form>')
            applied_note = ""
            if applied:
                applied_note = (f'<div class="alert ok u-mt8">{ui.icon("check-circle", 16)}'
                                f'<div><b>Chosen as your fix.</b> Use this wording when you edit and resubmit: {e(applied.get("text") or "")}</div></div>')
            more = ""
            if got.get("by") == "rule" and can_suggest and llm_ready():
                more = (f'<form class="u-mt8" method="post" action="/suggest/{sid}/{f["i"]}">'
                        f'<button class="btn secondary sm" type="submit">{ui.icon("wand", 14)}Ask the AI for another wording</button></form>')
            sug = (f'<dt>Suggested wording</dt><dd><div class="rewrite-box">'
                   f'<div class="muted">{by}{strat}</div>{side}{var_html}{applied_note}{more}</div></dd>')
        elif got:
            sug = f'<dt>Suggested wording</dt><dd class="muted">{e(got.get("error") or "No suggestion available.")}</dd>'
        elif can_suggest:
            sug = (f'<dt>Suggested wording</dt><dd><form class="u-inline" method="post" action="/suggest/{sid}/{f["i"]}">'
                   f'<button class="btn secondary sm" type="submit">{ui.icon("wand", 14)}Suggest compliant wording</button></form></dd>')
    if f.get("ai"):
        if f.get("alternative"):
            sug += (f'<dt>Suggested wording</dt><dd><b>{e(f["alternative"])}</b>'
                    f'<div class="muted">Written by the AI reviewer. Check it before using it.</div></dd>')
        if can_decide and sid is not None and "i" in f and f["type"] == "BANNED_PARAPHRASE" and not f.get("dismissed") and not f.get("confirmed"):
            sug += (f'<dt>Decision</dt><dd><form class="u-inline" method="post" action="/ai/{sid}/{f["i"]}/ban" data-lock>'
                    f'<button class="btn sm" type="submit">{ui.icon("thumbs-up", 14)}Yes, same claim: add to banned phrases</button></form> '
                    f'<form class="u-inline" method="post" action="/ai/{sid}/{f["i"]}/dismiss" data-lock>'
                    f'<button class="btn secondary sm" type="submit">{ui.icon("thumbs-down", 14)}No, harmless: dismiss</button></form></dd>')
        elif f.get("confirmed"):
            sug += '<dt>Decision</dt><dd>Confirmed as the same claim and added to the banned phrases.</dd>'
    src = ""
    if industry is not None:
        rule = packs.rule_source(industry, f["type"], f.get("evidence"))
        if rule:
            src = f'<div class="rule-source"><span class="muted">Rule source:</span> {e(rule)}</div>'
    sev_ic = {"CRITICAL": "zap", "HIGH": "alert", "MEDIUM": "info", "LOW": "check"}.get(
        str(f.get("severity") or "").upper(), "info")
    return (f'<div class="finding {tone}"><div class="finding-top">{status_chip}'
            f'{ui.badge(str(f.get("severity") or ""), tone, sev_ic)}'
            f'<b>{e(label)}</b>{conf}</div>'
            f'<dl><dt>Where</dt><dd>{e(where)}</dd>'
            f'<dt>Detected</dt><dd{lang_attr(str(f["evidence"]), rep)}>{e(str(f["evidence"]))}</dd>'
            f'<dt>Why it matters</dt><dd>{e(f["explanation"])}{src}</dd>{note}'
            f'<dt>What to do</dt><dd>{e(f["suggestion"])}</dd>{sug}</dl></div>')


VERDICT_BADGE = {
    "VERIFIED": ("Verified", "ok", "check-circle"), "VIOLATION": ("Violation", "bad", "x-circle"),
    "UNVERIFIABLE": ("Cannot verify", "warn", "alert"), "REVIEW": ("Person must review", "warn", "alert"),
    "INCOMPLETE": ("Incomplete", "warn", "alert"), "NA": ("Not applicable", "neutral", "info"),
}
KIND_LABEL = {"price": "Price", "booking": "Booking amount", "area": "Area", "bathrooms": "Bathrooms",
              "possession": "Possession", "rera": "RERA", "offer": "Offer", "distance": "Distance", "custom": "Product fact"}
IDENT_TEXT = {
    "MATCHED": ("ok", "Project identified from the content."), "CONFIRMED": ("ok", "Project confirmed by the submitter."),
    "MULTIPLE": ("info", "Several projects are mentioned. Each claim was checked against its own project."),
    "LIKELY": ("warn", "Likely match, but not certain."), "AMBIGUOUS": ("warn", "The name fits more than one project."),
    "NOT_FOUND": ("warn", "No project could be identified from the content."),
    "CONFLICT": ("warn", "The selected project differs from the project in the content."),
    "SELECTED": ("warn", "The content does not name the project. Only your selection was used."),
    "NOT_AUTHORIZED": ("bad", "The content promotes a project this account cannot use."),
}


def claims_table(claims, timed=True):
    rows = []
    for c in claims:
        b = VERDICT_BADGE.get(c["verdict"], VERDICT_BADGE["REVIEW"])
        when = ("Caption" if c.get("source") == "caption" else
                "In the content" if not timed else
                f'{fmt_time(c.get("time") or 0)} (screen)' if c.get("source") == "screen" else fmt_time(c.get("time") or 0))
        off = e(str(c.get("official") or "-"))
        if c.get("fact_version"):
            off += f'<br><span class="muted">{e(c["fact_version"])}</span>'
        if c.get("source_title"):
            off += f'<br><span class="muted">Source: {e(c["source_title"])}</span>'
        why = e(c.get("reason") or "")
        if c.get("level") == "registry_match":
            why += " " + ui.badge("Registry match only", "warn", "info")
        elif c.get("level") == "authoritative":
            why += " " + ui.badge("Confirmed with official register", "ok", "check")
        rows.append([e(when), e(KIND_LABEL.get(c["kind"], c["kind"])), e(c.get("project") or "-"),
                     e(str(c.get("heard") or "")), off, ui.badge(b[0], b[1], b[2]), why])
    return ui.table(["Where", "Claim", "Project", "Said", "Approved value", "Result", "Why"], rows, "Claim checks")


def identity_card(rep):
    idn = rep.get("identity")
    if not idn:
        return ""
    tone, text = IDENT_TEXT.get(idn["state"], ("info", ""))
    names = idn.get("names", {})
    plist = ", ".join(names.get(str(i), "?") for i in idn.get("project_ids", []))
    inner = f"<p>{e(text)} {e(idn.get('note') or '')}</p>"
    if plist:
        inner += f"<p><b>Project:</b> {e(plist)}</p>"
    ev = [f"{e(names.get(k, 'Project'))}: {e(v)}" for k, v in idn.get("evidence", {}).items() if v]
    if ev:
        inner += '<p class="muted">Evidence: ' + "; ".join(ev) + "</p>"
    return ui.card("Project identification", inner)


def checks_card(rep):
    chk = rep.get("checks")
    if not chk:
        return ""
    lab = {"done": ("Done", "ok", "check-circle"), "pending": ("Waiting", "warn", "clock"),
           "incomplete": ("Incomplete", "warn", "alert"), "not_available": ("Not performed", "neutral", "info")}
    items = "".join(f'<li class="check-row">'
                    f'<div class="check-row-top">'
                    f'<b>{e(n)}</b>{ui.badge(*lab.get(st, lab["pending"]))}</div>'
                    f'<div class="muted u-mt4">{e(note)}</div></li>' for n, st, note in chk)
    return ui.card("What was and was not checked", f'<ul class="plain-list">{items}</ul>',
                   f"Policy version {e(rep.get('policy', ''))}. A check that was not performed is never counted as passed.")


def timeline_html(rows):
    if not rows:
        return ui.empty("No events recorded")
    items = "".join(f'<li><span class="when">{e(a["at"])}</span><span><b>{e(ACTION_LABEL.get(a["action"], a["action"]))}</b>'
                    f' <span class="muted">by {e(a["actor"])}</span>'
                    f'{"<br>" + e(a["note"]) if a["note"] else ""}</span></li>' for a in rows)
    return f'<ul class="timeline">{items}</ul>'

    

# ------------------------------------------------------------------ list views
TABS = {
    "all": ("All", None), "supervision": ("Supervision Required", ("SUPERVISION",)),
    "disputed": ("Disputed", ("DISPUTED",)), "approved": ("Approved", APPROVED_STATUSES),
    "rejected": ("Rejected", REJECTED_STATUSES),
}


def scope_sql(request, u):
    if u["role"] == "admin":
        return "s.brand_id=?", [u["brand_id"]]
    return "s.user_id=? AND s.brand_id=?", [u["id"], current_company(request, u)]


SORTS = {"newest": "Newest first", "oldest": "Oldest first", "risk": "Highest risk first"}


def list_view(request, mode):
    u = me(request)
    if not u or (mode == "queue" and u["role"] != "admin"):
        return RedirectResponse("/", 303)
    admin = u["role"] == "admin"
    tab_keys = ("all", "supervision", "disputed") if mode == "queue" else tuple(TABS)
    st = request.query_params.get("status", "all")
    st = st if st in tab_keys else "all"
    term = request.query_params.get("q", "").strip()[:80]
    try:
        pg = max(1, int(request.query_params.get("page", "1")))
    except ValueError:
        pg = 1
    where, args = scope_sql(request, u)
    if mode == "queue":
        where += " AND s.status IN ('SUPERVISION','DISPUTED')"
    counts = Counter({r["status"]: r["c"] for r in q(
        f"SELECT s.status, COUNT(*) AS c FROM submissions s WHERE {where} GROUP BY s.status", tuple(args))})

    def tab_count(k):
        sts = TABS[k][1]
        return sum(counts.values()) if sts is None else sum(counts[x] for x in sts)

    w2, a2 = where, list(args)
    if TABS[st][1]:
        w2 += " AND s.status IN (%s)" % ",".join("?" * len(TABS[st][1]))
        a2 += list(TABS[st][1])
    if term:
        w2 += " AND (s.filename LIKE ? OR u.name LIKE ? OR s.approval_id LIKE ? OR CAST(s.id AS TEXT)=?)"
        a2 += [f"%{term}%", f"%{term}%", f"%{term}%", term.lstrip("#")]
    total = q(f"SELECT COUNT(*) AS c FROM submissions s JOIN users u ON u.id=s.user_id WHERE {w2}", tuple(a2))[0]["c"]
    pages = max(1, math.ceil(total / PAGE_SIZE))
    pg = min(pg, pages)
    sort = request.query_params.get("sort", "newest")
    sort = sort if sort in SORTS else "newest"
    if sort == "risk":
        # risk lives inside each stored report, so rank in code; review lists are small enough for this
        allr = q(SUB_SQL + f"WHERE {w2} ORDER BY s.id DESC LIMIT 500", tuple(a2))
        allr.sort(key=lambda r: GOV.compute_risk(rep_of(r))["score"], reverse=True)
        rows = allr[(pg - 1) * PAGE_SIZE: pg * PAGE_SIZE]
    else:
        order = "s.id ASC" if sort == "oldest" else "s.id DESC"
        rows = q(SUB_SQL + f"WHERE {w2} ORDER BY {order} LIMIT {PAGE_SIZE} OFFSET {(pg - 1) * PAGE_SIZE}", tuple(a2))
    sq = "" if sort == "newest" else f"&sort={sort}"

    base = "/queue" if mode == "queue" else "/reviews"
    tabs = "".join(
        f'<a href="{base}?status={k}{"&q=" + quote(term) if term else ""}{sq}"{" aria-current=true" if k == st else ""}>'
        f'{e(TABS[k][0])} ({tab_count(k)})</a>' for k in tab_keys)
    sort_opts = "".join(f'<option value="{k}"{" selected" if k == sort else ""}>{e(v)}</option>' for k, v in SORTS.items())
    toolbar = (f'<div class="toolbar"><nav class="tabs" aria-label="Filter by status">{tabs}</nav></div>'
               f'<div class="toolbar"><form method="get" action="{base}" role="search"><input type="hidden" name="status" value="{st}">'
               f'<label for="sort" class="sr-only">Sort by</label>'
               f'<select id="sort" name="sort" data-autosubmit class="sort-select">{sort_opts}</select>'
               f'<label for="q" class="sr-only">Search submissions</label>'
               f'<input id="q" type="search" name="q" value="{e(term)}" placeholder="Search by file, creator or approval ID">'
               f'<button class="btn secondary" type="submit">{ui.icon("search", 16)}Search</button></form></div>')
    if rows:
        listing = sub_table(rows, show_user=admin, label="Submissions") + ui.pager(
            f"{base}?status={st}" + (f"&q={quote(term)}" if term else "") + sq, pg, pages)
    elif term or st != "all":
        listing = ui.empty("No matching submissions", "Try a different filter or search term.",
                           f'<a class="btn secondary" href="{base}">Clear filters</a>')
    else:
        listing = ui.empty("Nothing waiting for you" if mode == "queue" else "No submissions yet",
                           "New items that need a decision will appear here." if mode == "queue" else
                           "Submit a video to see its review here.",
                           '' if admin else '<a class="btn" href="/submit">Submit content</a>')
    if mode == "queue":
        head = ui.page_header("Review Queue", f"{count_of(sum(counts.values()), 'submission')} need{'s' if sum(counts.values()) == 1 else ''} a decision. Open one to see the evidence and decide.")
        crumbs, active = [("Review Queue", None)], "queue"
    else:
        head = ui.page_header("All Reviews" if admin else "My Submissions",
                              "Every submission and its current status." if admin else "Every video you have submitted for the selected company.",
                              "" if admin else '<a class="btn" href="/submit">Submit content</a>')
        crumbs, active = [("All Reviews" if admin else "My Submissions", None)], "reviews"
    return page(("Review Queue" if mode == "queue" else "Reviews"), head + toolbar + listing, u, active, crumbs, request)
