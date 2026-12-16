"""Brand team pages: compliance overview, review queue, decisions, brand rules, insights, file verification.
"""
import hashlib
import json
import math
import os
from collections import Counter
from fastapi import File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
import assets as AST
import packs
import governance as GOV
import realestate as RE
import ui
from engine import (extract_prices, fmt_money)
import redteam as RT

from proofgate.core import (  # noqa: F401
    APPROVED_STATUSES,
    DATA_DIR,
    MAX_MB,
    QUEUE_STATUSES,
    REJECTED_STATUSES,
    SUB_SQL,
    app,
    can_view,
    count_of,
    e,
    ex,
    latest_highlight,
    load_reg,
    log,
    me,
    page,
    q,
    rep_of,
    sub_table,
    timeline_card,
)
from proofgate.pipeline import (  # noqa: F401
    TYPE_LABEL,
)
from proofgate.render import (  # noqa: F401
    timeline_html,
)



# ---------------------------------------------------------------- admin views
def setup_checklist(u, brand):
    """Getting-started steps for a new company. Returns '' once every step is done or the builder hid it."""
    reg = json.loads(brand["registry"] or "{}")
    ob = reg.get("onboarding", {})
    if ob.get("hidden"):
        return ""
    bid = u["brand_id"]
    general = reg.get("domain", "property") != "property"
    things = "products" if general else "projects"
    has_facts = bool(RE._q("SELECT 1 FROM facts f JOIN projects p ON p.id=f.project_id WHERE p.brand_id=? LIMIT 1", (bid,)))
    has_team = bool(q("SELECT 1 FROM invites WHERE brand_id=? LIMIT 1", (bid,)) or q("SELECT 1 FROM memberships WHERE brand_id=? LIMIT 1", (bid,)))
    has_sub = bool(q("SELECT 1 FROM submissions WHERE brand_id=? LIMIT 1", (bid,)))
    steps = [
        (bool(ob.get("rules_seen")), "Check your brand rules", "Your industry's starter rules are already in. Remove anything that does not apply, add your own banned phrases and confidential terms, and set brand colours and logo.", "/admin/rules", "Open Brand Rules"),
        (has_facts, f"Add your {things} and their approved facts", "Prices, discounts, dates and other facts that every claim is checked against. Fastest: import the spreadsheet, or load sample data to try it out.", "/admin/projects", f"Open {things.title()} and Facts"),
        (has_team, "Invite your team", "Channel partners, freelancers and agencies get a one-time link and can only submit for what you allow.", "/admin/team", "Invite people"),
        (has_sub, "See your first review", "When someone submits content, the result appears in the Review Queue. To see a result now, use the demo files with a test partner account.", "/test-audio", "Open demo files"),
    ]
    if all(s[0] for s in steps):
        return ""
    done = sum(1 for s in steps if s[0])
    def _step_link(ok, href, btn):
        if ok:
            return ""
        return f'<a class="btn secondary sm u-mt8" href="{href}">{e(btn)}</a>'

    # finished steps shrink to one line so the next step stays the focus
    items = "".join(f'<li class="{"done" if ok else ""}"><span class="dot">{"✓" if ok else n}</span><div><b>{e(t)}</b>'
                    + ("" if ok else f'<div class="muted">{e(d)}</div>') + f'{_step_link(ok, href, btn)}</div></li>'
                    for n, (ok, t, d, href, btn) in enumerate(steps, 1))
    return (f'<section class="card" aria-labelledby="gs"><div class="card-head"><h2 id="gs">Get started: {done} of {len(steps)} done</h2>'
            f'<span><form class="u-inline" method="post" action="/admin/onboarding/hide"><button class="btn secondary sm" type="submit">Hide</button></form></span></div>'
            f'<ol class="checklist">{items}</ol></section>')


@app.post("/admin/onboarding/hide")
def onboarding_hide(request: Request):
    u = admin_only(request)
    if u:
        reg = load_reg(u)
        reg.setdefault("onboarding", {})["hidden"] = True
        save_reg(u, reg)
    return RedirectResponse("/", 303)


def red_team_highlight(bid):
    run_ = RT.latest(bid)
    if not run_:
        return ui.highlight("Red team", "No run yet", "Attack your own gate and get a catch rate", "/admin/proof")
    t_ = run_["report"]["total"]
    return ui.highlight("Red team", f'{_rt_pct(t_["safe_rate"])} stopped, {t_["slipped"]} got through',
                        f'{t_["n"]} attempts on {run_["started_at"]}', "/admin/proof", "bad" if t_["slipped"] else "")


def admin_dash(request, u):
    bid = u["brand_id"]
    brand = q("SELECT * FROM brands WHERE id=?", (bid,))[0]
    allrows = q(SUB_SQL + "WHERE s.brand_id=? ORDER BY s.id DESC", (bid,))
    queue = [r for r in allrows if r["status"] in QUEUE_STATUSES]
    n = Counter(r["status"] for r in allrows)
    approved = sum(n[s] for s in APPROVED_STATUSES)
    rejected = sum(n[s] for s in REJECTED_STATUSES)

    types = Counter()
    for r in allrows:
        for f in rep_of(r).get("findings", []):
            types[f["type"]] += 1
    ov = q("""SELECT a.action, COUNT(*) AS c FROM audit a JOIN submissions s ON s.id=a.sub_id
              WHERE s.brand_id=? AND a.action IN ('DISPUTE_OVERTURNED','DISPUTE_UPHELD') GROUP BY a.action""", (bid,))
    ovd = {r["action"]: r["c"] for r in ov}
    recent = q("""SELECT a.* FROM audit a LEFT JOIN submissions s ON s.id=a.sub_id
                  WHERE s.brand_id=? OR a.brand_id=? ORDER BY a.id DESC LIMIT 6""", (bid, bid))

    setup = setup_checklist(u, brand)
    if queue:
        prio = sub_table(queue[:5], show_user=True, label="Priority reviews", compact=True)
    else:
        prio = ui.empty("No decisions waiting", "Nothing is waiting for a decision right now.")
    if types:
        findings_chart = ui.hbars([(TYPE_LABEL.get(k, k), v) for k, v in types.most_common(5)])
        findings_note = (f'<p class="muted u-mt16">Disputes overturned: <b>{ovd.get("DISPUTE_OVERTURNED", 0)}</b> &middot; '
                         f'upheld: <b>{ovd.get("DISPUTE_UPHELD", 0)}</b>. Findings that creators successfully dispute may point to '
                         'guidelines that need clearer wording.</p>')
    else:
        findings_chart = ui.empty("No findings yet", "Insights appear after submissions are reviewed.")
        findings_note = ""
    body = (ui.page_header("Compliance Overview",
                           f"Review activity for {e(brand['name'])}. Pending decisions are listed first.",
                           f'<a class="btn" href="/queue">{ui.icon("inbox", 16)}Review Queue ({len(queue)})</a>')
            + '<div class="stack">' + setup
            + '<div class="stats">'
            + ui.stat("Awaiting review", len(queue), f"{n['SUPERVISION']} supervision, {n['DISPUTED']} disputed", "/queue")
            + ui.stat("Supervision required", n["SUPERVISION"], "ProofGate was unsure", "/queue?status=supervision", "warn")
            + ui.stat("Approved", approved, "Auto and reviewer approvals", "/reviews?status=approved", "ok")
            + ui.stat("Rejected", rejected, "", "/reviews?status=rejected", "bad")
            + '</div>'
            + '<div class="board">' + timeline_card(request, allrows, "/") + '<div class="hl-col">'
            + latest_highlight("Next decision", queue[::-1], QUEUE_STATUSES, "Queue is clear", "dark")
            + red_team_highlight(bid)
            + latest_highlight("Latest rejection", allrows, REJECTED_STATUSES, "No rejections", "bad")
            + (ui.highlight("Most common finding", TYPE_LABEL.get(types.most_common(1)[0][0], types.most_common(1)[0][0]),
                            count_of(types.most_common(1)[0][1], "occurrence"), "/admin/insights") if types else
               ui.highlight("Most common finding", "No findings yet", "Appears after reviews", "/admin/insights"))
            + '</div></div>'
            + '<div class="bento">'
            + '<div class="span-12">' + ui.card("Priority reviews", prio, actions='<a href="/queue">Open queue</a>' if queue else "") + '</div>'
            + '<div class="span-6">' + ui.card("Most common findings", findings_chart + findings_note,
                                              actions='<a href="/admin/insights">Open insights</a>') + '</div>'
            + '<div class="span-6">' + ui.card("Recent activity", timeline_html(recent), actions='<a href="/audit">Full audit trail</a>') + '</div>'
            + '</div></div>')
    return page("Overview", body, u, "overview", [], request)


def compliance_insights(brand_id):
    """Aggregate repeated mistakes and signals that guidelines may be unclear."""
    rows = q(SUB_SQL + "WHERE s.brand_id=?", (brand_id,))
    types, sources, kinds, by_user = Counter(), Counter(), Counter(), Counter()
    wording = Counter()
    for r in rows:
        kinds[r["status"]] += 1
        by_user[r["uname"] or "Unknown"] += 1 if r["status"] in REJECTED_STATUSES else 0
        rep = rep_of(r)
        for f in rep.get("findings", []):
            types[f.get("type", "?")] += 1
            sources[f.get("source") or "audio"] += 1
            if f.get("type") in ("BANNED_PHRASE", "UNSUPPORTED_CLAIM", "TERMINOLOGY", "TONE",
                                 "AI_TONE", "AI_TERMINOLOGY", "BANNED_PARAPHRASE"):
                wording[str(f.get("evidence") or "")[:80]] += 1
    ov = q("""SELECT a.action, COUNT(*) AS c FROM audit a JOIN submissions s ON s.id=a.sub_id
              WHERE s.brand_id=? AND a.action IN ('DISPUTE_OVERTURNED','DISPUTE_UPHELD') GROUP BY a.action""", (brand_id,))
    ovd = {r["action"]: r["c"] for r in ov}
    overturned, upheld = ovd.get("DISPUTE_OVERTURNED", 0), ovd.get("DISPUTE_UPHELD", 0)
    decided = overturned + upheld
    overturn_rate = (overturned / decided) if decided else 0.0
    unclear = overturn_rate >= 0.4 and decided >= 2
    top_creators = [(name, n) for name, n in by_user.most_common(8) if n]
    return {
        "total": len(rows), "types": types, "sources": sources, "statuses": kinds,
        "wording": wording, "overturned": overturned, "upheld": upheld,
        "overturn_rate": overturn_rate, "unclear": unclear, "creators": top_creators,
    }


@app.get("/admin/insights", response_class=HTMLResponse)
def insights_page(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    brand = q("SELECT * FROM brands WHERE id=?", (u["brand_id"],))[0]
    data = compliance_insights(u["brand_id"])
    if not data["total"]:
        body = (ui.page_header("Compliance Insights", f"Patterns across reviews for {e(brand['name'])}.")
                + ui.empty("No submissions yet", "Insights appear after creators submit content for review."))
        return page("Compliance Insights", body, u, "insights", [("Compliance Insights", None)], request)
    top = "".join(f"<li>{e(TYPE_LABEL.get(k, k))}: <b>{v}</b></li>" for k, v in data["types"].most_common(10)) or "<li>None</li>"
    src = "".join(f"<li>{e({'audio': 'Spoken', 'screen': 'On screen / document', 'caption': 'Caption'}.get(k, k))}: <b>{v}</b></li>"
                  for k, v in data["sources"].most_common()) or "<li>None</li>"
    words = "".join(f"<li><span class='mono'>{e(k)}</span>: <b>{v}</b></li>"
                    for k, v in data["wording"].most_common(8) if k) or "<li>No repeated wording flags yet.</li>"
    creators = "".join(f"<li>{e(n)}: <b>{count_of(c, 'rejection')}</b></li>" for n, c in data["creators"]) or "<li>No rejections yet.</li>"
    rate_pct = round(data["overturn_rate"] * 100)
    if data["unclear"]:
        clarity = ui.alert(
            f"{rate_pct}% of resolved disputes were overturned ({data['overturned']} of {data['overturned'] + data['upheld']}). "
            "That often means a rule is too broad, a preferred term is missing, or creators were never told the guideline. "
            "Review Brand Rules and add clearer preferred wording or tone notes.",
            "warn", "Guidelines may be unclear")
    elif data["overturned"] or data["upheld"]:
        clarity = ui.alert(
            f"Dispute overturn rate: {rate_pct}% ({data['overturned']} overturned, {data['upheld']} upheld). "
            "A low rate usually means rules are understood; keep watching repeats in the lists below.",
            "ok", "Dispute signal")
    else:
        clarity = ui.alert("No disputes have been resolved yet. After creators dispute and you decide, this page shows whether guidelines need clearer wording.", "info")
    status_bits = "".join(
        f'<div class="stat"><div class="stat-label">{e(ui.STATUS.get(k, (k,))[0] if k in ui.STATUS else k)}</div>'
        f'<div class="stat-value">{v}</div></div>' for k, v in data["statuses"].most_common())
    rows = q(SUB_SQL + "WHERE s.brand_id=?", (u["brand_id"],))
    health_cards = GOV.guideline_health(rows, rep_of, TYPE_LABEL)
    health = ui.card("Guideline Health", GOV.guideline_health_html(health_cards, icon_fn=ui.icon),
                     "Meta-intelligence: rules that look too strict, too vague, or need clearer creator guidance — with evidence counts.")
    body = (ui.page_header("Compliance Insights",
                           f"Repeated mistakes and signals that brand guidelines for {e(brand['name'])} may need clearer wording.",
                           f'<a class="btn secondary" href="/admin/rules">{ui.icon("shield", 16)}Edit Brand Rules</a>')
            + '<div class="stack">' + clarity + health
            + f'<div class="stats">{status_bits}</div>'
            + '<div class="grid-2">'
            + ui.card("Most common findings", f"<ul style='margin:0;padding-left:20px'>{top}</ul>")
            + ui.card("Where issues appear", f"<ul style='margin:0;padding-left:20px'>{src}</ul>")
            + ui.card("Repeated wording flags", f"<ul style='margin:0;padding-left:20px'>{words}</ul>"
                      "<p class='muted'>The same banned phrase or tone note firing often is a training or guideline gap.</p>")
            + ui.card("Creators with most rejections", f"<ul style='margin:0;padding-left:20px'>{creators}</ul>")
            + '</div></div>')
    return page("Compliance Insights", body, u, "insights", [("Compliance Insights", None)], request)

    

def lines(s):
    return [x.strip() for x in (s or "").splitlines() if x.strip()]


def parse_price(s):
    s = (s or "").strip()
    try:
        v = float(s.replace(",", ""))
        if math.isfinite(v) and 0 <= v < 1e13:
            return int(v)
        return None
    except (ValueError, OverflowError):
        pass
    found = extract_prices(s)
    return found[0]["value"] if found else None


def save_reg(u, reg):
    ex("UPDATE brands SET name=?, registry=? WHERE id=?",
       ((reg.get("brand") or "").strip() or "Brand", json.dumps(reg, ensure_ascii=False), u["brand_id"]))


def admin_only(request):
    u = me(request)
    return u if u and u["role"] == "admin" else None


RULE_KINDS = [
    ("banned_phrases", "Banned phrases", "Claims creators must never make. Any match is a violation.", "e.g. guaranteed returns"),
    ("confidential", "Confidential terms", "Internal terms that must never be spoken or written. A match blocks approval and is redacted in transcripts.", "e.g. dealer commission"),
    ("allowed_contacts", "Approved contact numbers", "Other phone numbers or emails are sent to a person to check.", "e.g. 9999999999"),
    ("terminology", "Preferred wording", "Words to avoid and what to say instead, written as: avoid => prefer. A match is shown as a suggestion only. It never rejects a video.", "e.g. cheap => affordable"),
    ("avoid_tone", "Tone to avoid", "Pushy or hype words that do not fit the brand voice. A match is shown as a suggestion only.", "e.g. hurry up"),
    ("glossary", "Speech glossary", "Project names and key terms that help the speech recogniser spell things correctly. This does not create violations.", "e.g. Demo Heights"),
]


@app.get("/admin/rules", response_class=HTMLResponse)
def rules_page(request: Request, err: str = ""):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    reg = load_reg(u)
    if not reg.get("onboarding", {}).get("rules_seen"):
        reg.setdefault("onboarding", {})["rules_seen"] = True
        save_reg(u, reg)
    term = request.query_params.get("q", "").strip().lower()[:60]
    cards, dialogs = [], []
    for key, title, desc, ph in RULE_KINDS:
        items = [x for x in reg.get(key, []) if not term or term in x.lower()]
        rows = []
        for i, x in enumerate(items):
            did = f"{key}-{i}"
            rows.append([f'<span lang="mr">{e(x)}</span>', ui.badge("Active", "ok", "check-circle"),
                         f'<button type="button" class="btn secondary sm" data-dialog="ed-{did}" aria-label="Edit {e(x)}">Edit</button> '
                         f'<button type="button" class="btn secondary sm" data-dialog="rm-{did}" aria-label="Remove {e(x)}">Remove</button>'])
            dialogs.append(ui.confirm_dialog(f"rm-{did}", "Remove this rule?",
                                             f"<b>{e(x)}</b> will no longer be checked. This affects new submissions only.",
                                             "/admin/rules/remove", "Remove rule", "danger", None, {"field": key, "value": x}))
            dialogs.append(
                f'<dialog id="ed-{did}" class="dlg" aria-labelledby="ed-{did}-t"><form method="post" action="/admin/rules/edit" data-lock>'
                f'<input type="hidden" name="field" value="{key}"><input type="hidden" name="old" value="{e(x)}">'
                f'<h2 id="ed-{did}-t">Edit rule</h2><label for="ed-{did}-v">Rule</label>'
                f'<input id="ed-{did}-v" name="value" value="{e(x)}" required maxlength="200">'
                f'<p class="muted">Changing a rule affects new submissions only. Earlier decisions are not re-evaluated.</p>'
                f'<div class="dlg-actions"><button type="button" class="btn secondary" data-close>Cancel</button>'
                f'<button type="submit" class="btn">Save change</button></div></form></dialog>')
        tbl = (ui.table(["Rule", "Status", "Actions"], rows, title) if rows else
               ui.empty("No matching rules" if term else "No rules yet", "Add one below." if not term else ""))
        add = (f'<form method="post" action="/admin/rules/add" class="toolbar u-mt14" data-lock>'
               f'<input type="hidden" name="field" value="{key}"><label class="sr-only" for="add-{key}">Add to {e(title)}</label>'
               f'<input id="add-{key}" name="value" required maxlength="200" placeholder="{e(ph)}" class="inline-add">'
               f'<button class="btn" type="submit">{ui.icon("plus", 16)}Add</button></form>')
        cards.append(ui.card(f"{title} ({len(reg.get(key, []))})", tbl + add, desc))
    search = (f'<div class="toolbar"><form method="get" action="/admin/rules" role="search"><label class="sr-only" for="q">Search rules</label>'
              f'<input id="q" type="search" name="q" value="{e(term)}" placeholder="Search all rules">'
              f'<button class="btn secondary" type="submit">{ui.icon("search", 16)}Search</button></form></div>')
    body = (ui.page_header("Brand Rules", f"The rules every submission for {e(reg.get('brand', ''))} is checked against. "
                           "Changes apply to new submissions only.",
                           f'<a class="btn" href="/admin/guide">{ui.icon("upload", 16)}Import from PDF</a>')
            + '<div class="stack">' + (ui.alert(e(err), "bad") if err else "") + ui.card("", search)
            + pack_card() + assets_card(reg) + "".join(cards) + "</div>" + "".join(dialogs))
    return page("Brand Rules", body, u, "rules", [("Brand Rules", None)], request)


def assets_card(reg):
    c = AST.config(reg)
    logo = ("Logo uploaded." if c.get("logo") and os.path.exists(c["logo"]) else "No logo uploaded.")
    return ui.card("Brand assets, visual consistency and accessibility",
                   f'<form method="post" action="/admin/assets" enctype="multipart/form-data" data-lock>'
                   f'<p class="muted">Applies to posters <b>and</b> paste/docs/OCR text. Contrast and pixel palette stay image-only.</p>'
                   f'<div class="field-grid">'
                   f'<div><label for="pal">Brand colours (hex)</label><input id="pal" name="palette" value="{e(", ".join(c["palette"]))}" '
                   f'placeholder="#1F3A5F, #F2A900"></div>'
                   f'<div><label for="pnames">Approved colour names</label><input id="pnames" name="palette_names" '
                   f'value="{e(", ".join(c["palette_names"]))}" placeholder="navy, gold, blue"></div>'
                   f'<div><label for="mc">Minimum text contrast</label><input id="mc" name="min_contrast" value="{c["min_contrast"]:g}"></div>'
                   f'<div><label for="mt">Smallest text (% of image height)</label><input id="mt" name="min_text_pct" value="{c["min_text_pct"]:g}"></div>'
                   f'<div><label for="lg">Logo (PNG or JPG)</label><input id="lg" type="file" name="logo" accept="image/png,image/jpeg"></div>'
                   f'<div><label for="lname">Logo / brand name in copy</label><input id="lname" name="logo_name" value="{e(c.get("logo_name") or "")}" '
                   f'placeholder="Demo Developer"></div>'
                   f'<div><label for="fonts">Approved fonts</label><input id="fonts" name="fonts" value="{e(", ".join(c["fonts"]))}" '
                   f'placeholder="Montserrat, Open Sans"></div>'
                   f'<div><label for="wall">Wall-of-text threshold (chars)</label><input id="wall" name="wall_text_chars" '
                   f'value="{int(c.get("wall_text_chars") or 600)}"></div></div>'
                   f'<label for="vdont">Visual don’ts <span class="muted">(comma-separated)</span></label>'
                   f'<input id="vdont" name="visual_donts" value="{e(", ".join(c["visual_donts"]))}" '
                   f'placeholder="comic sans, neon pink, drop shadow spam">'
                   f'<label for="vdos">Visual dos <span class="muted">(optional notes)</span></label>'
                   f'<input id="vdos" name="visual_dos" value="{e(", ".join(c["visual_dos"]))}" '
                   f'placeholder="use navy headlines, generous whitespace">'
                   f'<p><label><input type="checkbox" name="check_palette" value="1" {"checked" if c["check_palette"] else ""}> '
                   f'{ui.icon("image", 14)} Point out large image areas in non-brand colours</label><br>'
                   f'<label><input type="checkbox" name="check_color_words" value="1" {"checked" if c["check_color_words"] else ""}> '
                   f'Flag off-brand colour words in paste / docs / OCR</label><br>'
                   f'<label><input type="checkbox" name="require_logo" value="1" {"checked" if c["require_logo"] else ""}> '
                   f'Every poster must show the logo (image match)</label><br>'
                   f'<label><input type="checkbox" name="require_logo_mention" value="1" {"checked" if c["require_logo_mention"] else ""}> '
                   f'Text creatives must mention the logo / brand name</label><br>'
                   f'<label><input type="checkbox" name="require_alt_text" value="1" {"checked" if c["require_alt_text"] else ""}> '
                   f'{ui.icon("eye", 14)} Require alt text / image description on image uploads</label><br>'
                   f'<label><input type="checkbox" name="check_text_a11y" value="1" {"checked" if c["check_text_a11y"] else ""}> '
                   f'Text accessibility (ALL CAPS, wall of text, colour-only cues, weak CTAs)</label></p>'
                   f'<p class="hint">{logo} Contrast 4.5 is WCAG for normal text. Font identification on pixels is not attempted — '
                   f'font checks are name mentions in copy only.</p>'
                   f'<button class="btn" type="submit">Save brand assets</button></form>')


@app.post("/admin/assets")
async def save_assets(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    f = await request.form()
    reg = load_reg(u)
    c = AST.config(reg)
    try:
        c["palette"] = AST.parse_palette(f.get("palette", ""))
        c["min_contrast"] = min(21.0, max(1.0, float(f.get("min_contrast") or 4.5)))
        c["min_text_pct"] = min(20.0, max(0.1, float(f.get("min_text_pct") or 1.2)))
        c["wall_text_chars"] = min(5000, max(120, int(float(f.get("wall_text_chars") or 600))))
    except ValueError:
        request.session["flash"] = "Contrast, text size and wall-of-text threshold must be numbers."
        return RedirectResponse("/admin/rules", 303)
    c["palette_names"] = AST.parse_list(f.get("palette_names", ""), 24)
    c["fonts"] = AST.parse_list(f.get("fonts", ""), 16)
    c["visual_donts"] = AST.parse_list(f.get("visual_donts", ""), 24)
    c["visual_dos"] = AST.parse_list(f.get("visual_dos", ""), 24)
    c["logo_name"] = (f.get("logo_name") or "").strip()[:80]
    c["check_palette"] = bool(f.get("check_palette"))
    c["check_color_words"] = bool(f.get("check_color_words"))
    c["require_logo"] = bool(f.get("require_logo"))
    c["require_logo_mention"] = bool(f.get("require_logo_mention"))
    c["require_alt_text"] = bool(f.get("require_alt_text"))
    c["check_text_a11y"] = bool(f.get("check_text_a11y"))
    up = f.get("logo")
    if up is not None and getattr(up, "filename", ""):
        data = await up.read()
        import cv2
        import numpy as np
        img = cv2.imdecode(np.frombuffer(data[:3 * 1024 * 1024], np.uint8), cv2.IMREAD_COLOR) if data else None
        if img is None or len(data) > 3 * 1024 * 1024:
            request.session["flash"] = "The logo must be a PNG or JPG image under 3 MB."
            return RedirectResponse("/admin/rules", 303)
        (DATA_DIR / "assets").mkdir(parents=True, exist_ok=True)
        dst = DATA_DIR / "assets" / f"brand_{u['brand_id']}_logo.png"
        cv2.imwrite(str(dst), img)               # re-encoded, so only pixels are kept
        c["logo"] = str(dst)
    if c["require_logo"] and not c.get("logo"):
        c["require_logo"] = False
        request.session["flash"] = "Upload a logo before making it required."
    if c["require_logo_mention"] and not c.get("logo_name"):
        c["require_logo_mention"] = False
        request.session.setdefault("flash", "Set a logo / brand name before requiring it in copy.")
    reg["assets"] = c
    save_reg(u, reg)
    log(None, u["name"], "RULE_CHANGED", "Brand assets and accessibility settings updated", u["brand_id"])
    request.session.setdefault("flash", "Brand assets saved.")
    return RedirectResponse("/admin/rules", 303)


def pack_card():
    rows = ""
    for k, lbl in packs.OPTIONS:
        if not k:
            continue
        p, n = packs.PACKS[k], packs.counts(k)
        src = "".join(f"<li><b>{e(t)}</b><br><span class='muted'>{e(d)}</span></li>" for t, d in p.get("sources", []))
        rows += (f'<details class="u-mb10"><summary><b>{e(lbl)}</b> '
                 f'<span class="muted">({n["banned"]} banned phrases, {n["terminology"]} terms, {n["tone"]} tone notes)</span></summary>'
                 f'<div class="based-on"><p class="muted u-mb6">Based on:</p><ul>{src}</ul>'
                 f'<form method="post" action="/admin/rules/pack" data-lock>'
                 f'<input type="hidden" name="pack" value="{k}"><button class="btn secondary sm" type="submit">Add {e(lbl)} rules</button></form>'
                 f'</div></details>')
    return ui.card("Starter rules by industry",
                   f'<p class="muted">Add a ready list of commonly challenged claims for your industry. Phrases already in your '
                   f'rules are skipped, and every phrase can be edited or removed below. Open an industry to see which public '
                   f'rules the list is based on. These lists are a starting point, not legal advice: some phrases may be '
                   f'allowed for your product, so review them and remove what does not apply.</p>{rows}')


@app.post("/admin/rules/pack")
def rules_pack(request: Request, pack: str = Form("")):
    u = admin_only(request)
    if not u or pack not in packs.PACKS:
        return RedirectResponse("/admin/rules", 303)
    reg = load_reg(u)
    added = packs.apply(reg, [pack])
    save_reg(u, reg)
    n = sum(added.values())
    log(None, u["name"], "PACK_APPLIED", f"{packs.PACKS[pack]['label']}: {n} rule(s) added", u["brand_id"])
    request.session["flash"] = (f"{packs.PACKS[pack]['label']}: {count_of(n, 'rule')} added." if n
                                else "All of those rules were already there.")
    return RedirectResponse("/admin/rules", 303)


def rule_field(field):
    return field if field in {k for k, *_ in RULE_KINDS} else None


@app.post("/admin/rules/add")
def rule_add(request: Request, field: str = Form(""), value: str = Form("")):
    u, field, value = admin_only(request), rule_field(field), value.strip()[:200]
    if not u or not field:
        return RedirectResponse("/", 303)
    reg = load_reg(u)
    if not value:
        return RedirectResponse("/admin/rules?err=Enter+a+value+to+add.", 303)
    if value.lower() in [x.lower() for x in reg.get(field, [])]:
        return RedirectResponse("/admin/rules?err=That+rule+already+exists.", 303)
    reg.setdefault(field, []).append(value)
    save_reg(u, reg)
    log(None, u["name"], "RULE_ADDED", f"{field}: {value}", u["brand_id"])
    request.session["flash"] = "Rule added. It applies to new submissions."
    return RedirectResponse("/admin/rules", 303)


@app.post("/admin/rules/edit")
def rule_edit(request: Request, field: str = Form(""), old: str = Form(""), value: str = Form("")):
    u, field, value = admin_only(request), rule_field(field), value.strip()[:200]
    if not u or not field:
        return RedirectResponse("/", 303)
    reg = load_reg(u)
    items = reg.get(field, [])
    if old not in items or not value:
        return RedirectResponse("/admin/rules?err=Could+not+find+that+rule.", 303)
    if value.lower() != old.lower() and value.lower() in [x.lower() for x in items]:
        return RedirectResponse("/admin/rules?err=That+rule+already+exists.", 303)
    items[items.index(old)] = value
    save_reg(u, reg)
    log(None, u["name"], "RULE_CHANGED", f"{field}: {old} -> {value}", u["brand_id"])
    request.session["flash"] = "Rule updated. It applies to new submissions."
    return RedirectResponse("/admin/rules", 303)


@app.post("/admin/rules/remove")
def rule_remove(request: Request, field: str = Form(""), value: str = Form("")):
    u, field = admin_only(request), rule_field(field)
    if not u or not field:
        return RedirectResponse("/", 303)
    reg = load_reg(u)
    if value in reg.get(field, []):
        reg[field].remove(value)
        save_reg(u, reg)
        log(None, u["name"], "RULE_REMOVED", f"{field}: {value}", u["brand_id"])
        request.session["flash"] = "Rule removed."
    return RedirectResponse("/admin/rules", 303)


def facts_view(request, u, reg, err="", form=None):
    f = form or {}
    rows, dialogs = [], []
    for i, c in enumerate(reg.get("configs", [])):
        rows.append([f'<b>{e(c["name"])}</b>', f'{ui.money(c["price"])} <span class="muted">({e(fmt_money(c["price"]))})</span>',
                     ui.badge("Checked on every review", "ok", "check-circle"),
                     f'<button type="button" class="btn secondary sm" data-dialog="ec-{i}" aria-label="Edit {e(c["name"])}">Edit</button> '
                     f'<button type="button" class="btn secondary sm" data-dialog="rc-{i}" aria-label="Remove {e(c["name"])}">Remove</button>'])
        dialogs.append(ui.confirm_dialog(f"rc-{i}", "Remove this approved price?",
                                         f"<b>{e(c['name'])}</b> will no longer be used to check prices. New submissions only.",
                                         "/admin/facts/price/remove", "Remove price", "danger", None, {"name": c["name"]}))
        dialogs.append(
            f'<dialog id="ec-{i}" class="dlg" aria-labelledby="ec-{i}-t"><form method="post" action="/admin/facts/price" data-lock>'
            f'<input type="hidden" name="old" value="{e(c["name"])}"><h2 id="ec-{i}-t">Edit approved price</h2>'
            f'<label for="ec-{i}-n">Configuration</label><input id="ec-{i}-n" name="name" value="{e(c["name"])}" required maxlength="80">'
            f'<label for="ec-{i}-p">Approved price</label><input id="ec-{i}-p" name="price" value="{c["price"]}" required>'
            f'<p class="hint">Rupees, e.g. 13000000, or 1.3 Cr, or 90 lakh. The saved value is shown back in full.</p>'
            f'<div class="dlg-actions"><button type="button" class="btn secondary" data-close>Cancel</button>'
            f'<button type="submit" class="btn">Save price</button></div></form></dialog>')
    price_tbl = (ui.table(["Configuration", "Approved price", "Engine", "Actions"], rows, "Approved prices") if rows
                 else ui.empty("No approved prices", "Add at least one price. Without it, prices cannot be verified."))
    add = (f'<form class="u-mt16" method="post" action="/admin/facts/price" data-lock><div class="field-grid">'
           f'<div><label for="pn">Configuration <span class="req">(required)</span></label><input id="pn" name="name" required maxlength="80" '
           f'value="{e(f.get("name", ""))}" placeholder="e.g. 2 BHK"></div>'
           f'<div><label for="pp">Approved price <span class="req">(required)</span></label><input id="pp" name="price" required '
           f'value="{e(f.get("price", ""))}" placeholder="e.g. 13000000 or 1.3 Cr" aria-describedby="pph"></div></div>'
           f'<p class="hint" id="pph">Enter rupees, or write 90 lakh / 1.3 Cr. The saved value is shown back in full so you can check lakh versus crore.</p>'
           f'<button class="btn" type="submit">{ui.icon("plus", 16)}Add approved price</button></form>')
    d = reg
    details = (f'<form method="post" action="/admin/setup" data-lock><div class="field-grid">'
               f'<div><label for="brand">Brand name</label><input id="brand" name="brand" value="{e(d.get("brand", ""))}"></div>'
               f'<div><label for="project">Project name</label><input id="project" name="project" value="{e(d.get("project", ""))}"></div>'
               f'<div><label for="rera">RERA number</label><input id="rera" name="rera" value="{e(d.get("rera", ""))}"></div>'
               f'<div><label for="poss">Possession date</label><input id="poss" name="possession" value="{e(d.get("possession", ""))}"></div></div>'
               f'<button class="btn" type="submit">Save details</button></form>')
    status = ui.table(["Fact", "Stored", "Used by the compliance engine"], [
        ["Approved prices", ui.badge("Stored", "ok", "check"), ui.badge("Checked on every review", "ok", "check-circle")],
        ["RERA number", ui.badge("Stored", "ok", "check"), ui.badge("Not checked yet", "neutral", "clock")],
        ["Possession date", ui.badge("Stored", "ok", "check"), ui.badge("Not checked yet", "neutral", "clock")]], "What is checked")
    body = (ui.page_header("Approved Facts", f"The reference information that content for {e(d.get('brand', ''))} is checked against. "
                           "Changes apply to new submissions only.")
            + '<div class="stack">' + (ui.alert(e(err), "bad") if err else "")
            + ui.card("Approved prices", price_tbl + add, "Spoken and written prices are compared with these.")
            + ui.card("Brand and project details", details)
            + ui.card("What is stored and what is checked", status,
                      "RERA numbers and possession dates are kept as reference only. Verifying them is planned, not available today.")
            + "</div>" + "".join(dialogs))
    return page("Approved Facts", body, u, "facts", [("Approved Facts", None)], request)


@app.get("/admin/setup")
def setup_redirect():
    return RedirectResponse("/admin/facts", 303)


@app.post("/admin/setup")
def setup_save(request: Request, brand: str = Form(None), project: str = Form(None), rera: str = Form(None),
               possession: str = Form(None), banned: str = Form(None), confidential: str = Form(None),
               contacts: str = Form(None), glossary: str = Form(None)):
    """Update only the fields that were sent. Price configurations have their own routes."""
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    reg = load_reg(u)
    for key, val in (("brand", brand), ("project", project), ("rera", rera), ("possession", possession)):
        if val is not None:
            reg[key] = val.strip()[:120]
    for key, val in (("banned_phrases", banned), ("confidential", confidential),
                     ("allowed_contacts", contacts), ("glossary", glossary)):
        if val is not None:
            reg[key] = lines(val)
    save_reg(u, reg)
    log(None, u["name"], "FACTS_UPDATED", "Brand and project details", u["brand_id"])
    request.session["flash"] = "Saved. New submissions use these details."
    return RedirectResponse("/admin/facts", 303)


@app.post("/admin/facts/price")
def price_save(request: Request, name: str = Form(""), price: str = Form(""), old: str = Form("")):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    reg = load_reg(u)
    name = name.strip()[:80]
    val = parse_price(price) if price.strip() else None
    if not name or not val or val <= 0:
        return facts_view(request, u, reg, "Enter a configuration name and a price greater than zero, such as 13000000 or 1.3 Cr.",
                          {"name": name, "price": price})
    cfgs = reg.setdefault("configs", [])
    names = [c["name"].lower() for c in cfgs if c["name"] != old]
    if name.lower() in names:
        return facts_view(request, u, reg, f'"{name}" already has an approved price. Edit that row instead.',
                          {"name": name, "price": price})
    for c in cfgs:
        if old and c["name"] == old:
            c["name"], c["price"] = name, val
            break
    else:
        cfgs.append({"name": name, "price": val})
    save_reg(u, reg)
    log(None, u["name"], "PRICE_SAVED", f"{name} = {ui.money(val)}", u["brand_id"])
    request.session["flash"] = f"Saved {name} at {ui.money(val)}."
    return RedirectResponse("/admin/facts", 303)


@app.post("/admin/facts/price/remove")
def price_remove(request: Request, name: str = Form("")):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    reg = load_reg(u)
    if len(reg.get("configs", [])) <= 1:
        return facts_view(request, u, reg, "At least one approved price must remain, otherwise prices cannot be verified.")
    before = len(reg["configs"])
    reg["configs"] = [c for c in reg["configs"] if c["name"] != name]
    if len(reg["configs"]) != before:
        save_reg(u, reg)
        log(None, u["name"], "PRICE_REMOVED", name, u["brand_id"])
        request.session["flash"] = "Approved price removed."
    return RedirectResponse("/admin/facts", 303)


# -------------------------------------------------------- tamper check (hash)
def verify_page(request, u, result=""):
    body = (ui.page_header("Verify an Approved File",
                           "Check whether a file is exactly the one that was approved, before you post it.")
            + '<div class="cols"><div class="stack">'
            + ui.card("", f"""<form method="post" action="/verify" enctype="multipart/form-data" data-lock>
              <label for="vf">File to check</label><input id="vf" type="file" name="file" required>
              <p class="hint">Up to {MAX_MB} MB. The file is read only to compute its fingerprint and is not stored.</p>
              <p data-busy hidden class="muted" role="status">Checking...</p>
              <button class="btn" type="submit" data-busy-label="Checking...">{ui.icon("file-check", 16)}Verify File</button></form>""")
            + result + '</div><div>'
            + ui.card("How this works", """<p class="muted">Every approved file has a SHA-256 fingerprint. Even a tiny edit changes
              it completely. If the file you upload has the same fingerprint as an approved submission, it is identical to what was approved.</p>
              <p class="muted u-m0">A file that does not match has simply not been approved in this form. That does not mean it is unsafe.</p>""")
            + '</div></div>')
    return page("Verify a File", body, u, "verify", [("Verify a File", None)], request)


@app.get("/verify", response_class=HTMLResponse)
def verify_form(request: Request):
    u = me(request)
    if not u:
        return RedirectResponse("/", 303)
    return verify_page(request, u)


@app.post("/verify", response_class=HTMLResponse)
def verify_check(request: Request, file: UploadFile = File(...)):
    u = me(request)
    if not u:
        return RedirectResponse("/", 303)
    h, size = hashlib.sha256(), 0
    while True:
        chunk = file.file.read(1024 * 1024)
        if not chunk:
            break
        size += len(chunk)
        if size > MAX_MB * 1024 * 1024:
            return verify_page(request, u, ui.alert(f"This file is larger than {MAX_MB} MB, so it could not be checked.",
                                                    "bad", "Could not verify."))
        h.update(chunk)
    digest = h.hexdigest()
    rows = q("SELECT id, approval_id, brand_id, user_id FROM submissions WHERE sha256=? AND approval_id IS NOT NULL AND source_url IS NULL",
             (digest,))
    fp = f'<dl class="kv u-mt12"><dt>File fingerprint (SHA-256)</dt><dd class="mono">{digest}</dd></dl>'
    if rows:
        r = rows[0]
        link = ""
        if can_view(u, {"brand_id": r["brand_id"], "user_id": r["user_id"]}):
            link = f' <a href="/s/{r["id"]}">View submission #{r["id"]}</a>.'
        result = ui.card("", ui.alert(f'This file is identical to an approved submission.{link}', "ok", "Match.")
                         + ui.approval_record(r["approval_id"], digest))
    else:
        result = ui.card("", ui.alert("This file does not match any approved record. It may have been edited after approval, "
                                      "or it was never approved in this form.", "warn", "No match.") + fp)
    return verify_page(request, u, result)


# ============================================================ red team proof (ProofGate self-audit)
def _rt_pct(v):
    return "—" if v is None else (f"{v:.0f}%" if float(v).is_integer() else f"{v:.1f}%")
