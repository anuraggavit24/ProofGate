"""Sign-up, sign-in, invites, one-time codes, password reset, the account page and email notifications.
"""
from envnum import env_float, env_int  # noqa: F401
import io
import json
import os
import re
import time
from datetime import datetime
from fastapi import File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
import accounts as ACC
import importer as IMP
import mailer
import ratelimit as RL
import packs
import realestate as RE
import ui

from proofgate.routes.creator import (  # noqa: F401
    UPLOADS_PER_HOUR,
)
from proofgate.routes.setup import (  # noqa: F401
    _read_small,
)
from proofgate.routes.brand import (  # noqa: F401
    admin_only,
    save_reg,
)
from proofgate.core import (  # noqa: F401
    app,
    count_of,
    e,
    ex,
    load_reg,
    log,
    me,
    page,
    q,
)
from proofgate.routes.catalog import (  # noqa: F401
    own_project,
)
from proofgate.pipeline import (  # noqa: F401
    real_email,
    send_later,
)



# ============================================================ accounts, sign-in and invites
def client_ip(request):
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else ""))


def public_base(request):
    base = os.environ.get("PUBLIC_URL", "").rstrip("/")
    if base:
        return base
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return f"{proto}://{request.headers.get('host', request.url.netloc)}"


def start_session(request, user_id):
    request.session.clear()          # a fresh session on every sign-in
    request.session["uid"] = user_id
    row = q("SELECT pw_version FROM users WHERE id=?", (user_id,))
    request.session["pv"] = int(row[0]["pw_version"] or 0) if row else 0


def auth_form(title, intro, fields, action, button, error="", extra="", industry=None):
    inputs = "".join(
        f'<div><label for="f-{n}">{e(lbl)}</label><input id="f-{n}" name="{n}" type="{t}" value="{e(v)}" '
        f'{"required " if req else ""}autocomplete="{ac}"></div>' for n, lbl, t, v, req, ac in fields)
    alert = ui.alert(e(error), "bad", "Could not continue.") if error else ""
    if industry is not None:
        opts = "".join(f'<option value="{k}"{" selected" if k == industry else ""}>{e(lbl)}</option>' for k, lbl in packs.OPTIONS)
        inputs += (f'<div><label for="f-industry">Your industry</label><select id="f-industry" name="industry">{opts}</select>'
                   f'<p class="hint">You get a starter list of claims to avoid for this industry. You can edit it any time.</p></div>')
    return (f'<div class="u-narrow"><h1>{e(title)}</h1><p class="page-desc">{intro}</p>{alert}'
            f'<form method="post" action="{action}" data-lock class="stack">{inputs}'
            f'<button class="btn" type="submit">{e(button)}</button></form>{extra}</div>')


@app.get("/signup", response_class=HTMLResponse)
def signup_form(request: Request):
    if me(request):
        return RedirectResponse("/", 303)
    return page("Create company", auth_form(
        "Set up your company", "You become the builder for this company. You can invite everyone else afterwards.",
        [("company", "Company name", "text", "", True, "organization"), ("name", "Your name", "text", "", True, "name"),
         ("email", "Work email", "email", "", True, "email"),
         ("password", f"Password (at least {ACC.MIN_PASSWORD} characters)", "password", "", True, "new-password")],
        "/signup", "Create company",
        extra='<p class="muted u-mt14">Already have an account? <a href="/login">Sign in</a></p>', industry=""))


@app.post("/signup")
def signup(request: Request, company: str = Form(""), name: str = Form(""), email: str = Form(""),
           password: str = Form(""), industry: str = Form("")):
    industry = industry if industry in packs.PACKS else ""
    ok_, wait_ = RL.hit("signup:" + client_ip(request), 5, 3600)
    if not ok_:
        return page("Create company", auth_form("Set up your company", "Too many new companies from this network.",
                                                [], "/signup", "Create company",
                                                f"Please try again in {RL.wait_text(wait_)}."))
    try:
        uid, bid = ACC.create_company(company, name, email, password, industry)
    except ValueError as ex_:
        return page("Create company", auth_form(
            "Set up your company", "You become the builder for this company.",
            [("company", "Company name", "text", company, True, "organization"), ("name", "Your name", "text", name, True, "name"),
             ("email", "Work email", "email", email, True, "email"),
             ("password", f"Password (at least {ACC.MIN_PASSWORD} characters)", "password", "", True, "new-password")],
            "/signup", "Create company", str(ex_), industry=industry))
    start_session(request, uid)
    log(None, name.strip(), "COMPANY_CREATED", f"Company created: {company.strip()}", bid)
    request.session["flash"] = "Company created. Follow the steps on this page to finish setting up."
    return RedirectResponse("/", 303)


@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    if me(request):
        return RedirectResponse("/", 303)
    return page("Sign in", auth_form(
        "Sign in", "Use the email and password you registered with.",
        [("email", "Email", "email", "", True, "email"), ("password", "Password", "password", "", True, "current-password")],
        "/login", "Sign in",
        extra='<p class="muted u-mt14"><a href="/forgot">Forgot your password?</a></p>'
              '<p class="muted u-mt6">New here? <a href="/signup">Create a company account</a>. '
              'Invited by a company? Open the link in your invite email.</p>'))


@app.post("/login")
def login(request: Request, email: str = Form(""), password: str = Form("")):
    try:
        user = ACC.authenticate(email, password, client_ip(request))
        err = "" if user else "Wrong email or password."
    except ValueError as ex_:
        user, err = None, str(ex_)
    if not user:
        return page("Sign in", auth_form(
            "Sign in", "Use the email and password you registered with.",
            [("email", "Email", "email", email, True, "email"), ("password", "Password", "password", "", True, "current-password")],
            "/login", "Sign in", err))
    start_session(request, user["id"])
    return RedirectResponse("/", 303)


@app.get("/invite/{token}", response_class=HTMLResponse)
def invite_form(request: Request, token: str):
    inv = ACC.get_invite(token)
    if not inv:
        return page("Invite", ui.alert("This invite link is not valid any more. It may have been used or have expired. "
                                       "Ask the company to send a new one.", "bad", "Invite not valid."))
    return page("Join " + inv["company"], invite_html(inv, token))


def invite_html(inv, token, error=""):
    label = ACC.KINDS[inv["kind"]][0]
    existing = bool(q("SELECT 1 FROM users WHERE lower(email)=?", (inv["email"],)))
    fields = ([] if existing else [("name", "Your name", "text", "", True, "name")]) + [
        ("password", "Your password" if existing else f"Choose a password (at least {ACC.MIN_PASSWORD} characters)",
         "password", "", True, "current-password" if existing else "new-password")]
    intro = (f"{e(inv['company'])} has invited <b>{e(inv['email'])}</b> as <b>{e(label)}</b>. "
             + ("This email already has an account. Enter its password to join." if existing else "Create your account to join."))
    return auth_form("Join " + inv["company"], intro, fields, f"/invite/{e(token)}", "Join company", error)


@app.post("/invite/{token}")
def invite_accept(request: Request, token: str, name: str = Form(""), password: str = Form("")):
    inv = ACC.get_invite(token)
    if not inv:
        return page("Invite", ui.alert("This invite link is not valid any more.", "bad", "Invite not valid."))
    if ACC.too_many_attempts(inv["email"], client_ip(request)):
        return page("Join " + inv["company"], invite_html(inv, token, "Too many attempts. Wait a few minutes and try again."))
    try:
        uid, bid, kind = ACC.accept_invite(token, name, password)
    except ValueError as ex_:
        ACC._note_fail(inv["email"], client_ip(request))
        return page("Join " + inv["company"], invite_html(inv, token, str(ex_)))
    pids = json.loads(inv["project_ids"] or "[]")
    who = q("SELECT name FROM users WHERE id=?", (uid,))[0]["name"]
    if ACC.KINDS[kind][1] == "submitter" and "*" in pids:
        ex("UPDATE memberships SET all_projects=1 WHERE user_id=? AND brand_id=?", (uid, bid))
        pids = [p["id"] for p in RE.brand_projects(bid)]
    if ACC.KINDS[kind][1] == "submitter":
        for pid in pids:
            p = RE.get_project(int(pid))
            if p and p["brand_id"] == bid:
                RE.grant(uid, bid, int(pid), "invite by " + (inv["invited_by"] or "company"))
    log(None, who, "INVITE_ACCEPTED", f"{who} joined as {ACC.KINDS[kind][0]}", bid)
    start_session(request, uid)
    request.session["flash"] = f"Welcome to {inv['company']}."
    return RedirectResponse("/", 303)


@app.get("/admin/team", response_class=HTMLResponse)
def team_page(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    bid = u["brand_id"]
    link = request.session.pop("invite_link", "")
    notice = ""
    if link:
        notice = ui.alert(f'Invite link (shown once, single use, valid {ACC.INVITE_DAYS} days): '
                          f'<br><input class="u-w100" readonly value="{e(link)}" onclick="this.select()">',
                          "ok", "Invite created.")
    mrows = []
    for m in ACC.members(bid):
        label = "Builder" if m["kind"] == "builder" else ACC.KINDS.get(m["kind"], (m["kind"],))[0]
        rm = ""
        if m["kind"] != "builder":
            rm = (f'<form class="u-inline" method="post" action="/admin/team/remove"><input type="hidden" name="user_id" value="{m["id"]}">'
                  f'<button class="btn secondary sm" type="submit">Remove</button></form>')
        mrows.append([e(m["name"]), e(m["email"] or ""), e(label), e(str(m["joined"] or "")[:10]), rm])
    irows = []
    for i in ACC.pending_invites(bid):
        irows.append([e(i["email"]), e(ACC.KINDS[i["kind"]][0]), e(i["expires_at"][:10]),
                      f'<form class="u-inline" method="post" action="/admin/team/revoke"><input type="hidden" name="invite_id" value="{i["id"]}">'
                      f'<button class="btn secondary sm" type="submit">Cancel</button></form>'])
    projects = RE.brand_projects(bid)
    word = "projects" if load_reg(u).get("domain", "property") == "property" else "products"
    boxes = (f'<label class="all-projects"><input type="checkbox" name="all_projects" value="1" checked '
             f'id="allp"> All {word}, including ones you add later</label>'
             + (f'<p class="hint u-mt6">Or untick that and choose only some:</p>' if projects else
                f'<p class="hint u-mt6">You have no {word} yet. With this ticked, the person gets each one as you add it.</p>')
             + "".join(f'<label class="sub-project"><input type="checkbox" name="project_id" value="{p["id"]}"> '
                       f'{e(p["official_name"])}</label>' for p in projects))
    kinds = "".join(f'<option value="{k}">{e(v[0])}</option>' for k, v in ACC.KINDS.items())
    mail_note = ("The invite is also emailed." if mailer.configured()
                 else "Email sending is not set up on this server, so copy the link and send it yourself.")
    gate = otp_gate_html(u, request)
    form = gate or (f'<form method="post" action="/admin/team/invite" data-lock><label for="ie">Email address</label>'
            f'<input id="ie" name="email" type="email" required><p></p><label for="ik">Role</label>'
            f'<select id="ik" name="kind">{kinds}</select><p></p><b>What they may promote</b><div>{boxes}</div>'
            f'<p class="hint">Partners, freelancers and agencies only see and submit for the {word} chosen here. Managers get full '
            f'builder access. {mail_note}</p>'
            f'<button class="btn" type="submit">Create invite</button></form>')
    body = (ui.page_header("Team and Invites", f"Invite people to your company and control which {word} they can use.")
            + '<div class="stack">' + notice
            + ui.card("People", ui.table(["Name", "Email", "Role", "Joined", ""], mrows, "People"))
            + ui.card("Pending invites", ui.table(["Email", "Role", "Expires", ""], irows, "Pending invites")
                      if irows else ui.empty("No pending invites"))
            + ui.card("Invite someone", form) + bulk_invite_card(word) + email_card(u) + security_card(u) + "</div>")
    return page("Team and Invites", body, u, "team", [("Team and Invites", None)], request)


INVITE_COLUMNS = ["Email", "Name", "Role", "Access"]
ROLE_WORDS = {"channel partner": "partner", "partner": "partner", "cp": "partner", "freelancer": "freelancer",
              "agency": "agency", "marketing agency": "agency", "manager": "manager", "builder": "manager", "admin": "manager"}


def email_card(u):
    p = mailer.provider()
    state = {"brevo": "Email is sent through Brevo.", "smtp": "Email is sent through your SMTP server."}.get(
        p, "Email is not set up, so invite links are shown on screen and you send them yourself.")
    how = ("" if p else
           '<p class="muted">To send invites automatically: create a free Brevo account (300 emails a day), verify the address '
           'you send from, create an API key, then add <span class="mono">BREVO_API_KEY</span> and <span class="mono">MAIL_FROM</span> '
           'in the server settings (Render: Environment). Render\'s free plan blocks normal email ports, so Gmail SMTP will not '
           'work there; Brevo does.</p>')
    btn = ('' if not p else f'<form method="post" action="/admin/email-test" data-lock><button class="btn secondary" type="submit">'
           f'Send a test email to {e(u["email"] or "me")}</button></form>')
    return ui.card("Email", f"<p>{e(state)}</p>{how}{btn}")


@app.post("/admin/email-test")
def email_test(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    ok = bool(u["email"]) and mailer.send(u["email"], "ProofGate test email",
                                           "This is a test from ProofGate. If you can read it, invites will be emailed.")
    request.session["flash"] = (f"Test email sent to {u['email']}. Check the inbox and the spam folder." if ok
                                else f"The test email was not sent. {mailer.last_error or 'Your account has no email address.'}")
    return RedirectResponse("/admin/team", 303)


def bulk_invite_card(word):
    return ui.card("Invite many people from a spreadsheet",
                   f'<p class="muted">One row per person. Columns: <b>Email</b>, <b>Name</b> (optional, used in the email), '
                   f'<b>Role</b> (Channel partner, Freelancer, Agency or Manager) and <b>Access</b> (write <b>All</b>, or the '
                   f'{word} names separated by commas; empty means All). You see every row before invites are created.</p>'
                   f'<p><a class="btn secondary sm" href="/admin/team/template">Download the template (.xlsx)</a></p>'
                   f'<form method="post" action="/admin/team/bulk" enctype="multipart/form-data" data-lock>'
                   f'<input type="file" name="file" accept=".xlsx,.csv" required> '
                   f'<button class="btn" type="submit">Read the list</button></form>')


@app.get("/admin/team/template")
def team_template(request: Request):
    if not admin_only(request):
        return RedirectResponse("/", 303)
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "People"
    ws.append(INVITE_COLUMNS)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3A5F")
    for col, w in zip("ABCD", (34, 24, 20, 40)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="proofgate-invite-list.xlsx"'})


def read_people(filename, data):
    """[{email, name, role, access}] from an .xlsx or .csv list."""
    rows = []
    if (filename or "").lower().endswith(".csv"):
        import csv
        text = data.decode("utf-8-sig", errors="replace")
        for r in csv.DictReader(io.StringIO(text)):
            rows.append({(k or "").strip().lower(): (v or "").strip() for k, v in r.items()})
    else:
        from openpyxl import load_workbook
        try:
            wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except Exception:
            raise ValueError("This file could not be read. Upload the filled template (.xlsx) or a .csv file.")
        got = list(wb.worksheets[0].iter_rows(values_only=True))
        if not got:
            return []
        head = [str(h or "").strip().lower() for h in got[0]]
        for r in got[1:501]:
            rows.append({head[i]: str(v).strip() if v is not None else "" for i, v in enumerate(r) if i < len(head)})
    out = [r for r in rows if any(r.values())]
    if out and "email" not in out[0]:
        raise ValueError("The first row must have an Email column.")
    return out[:500]


def check_people(u, rows):
    projects = RE.brand_projects(u["brand_id"])
    names = {}
    for p in projects:
        for n in RE.names_of(p):
            names[n.strip().lower()] = p
    seen, out = set(), []
    for r in rows:
        email = ACC.clean_email(r.get("email", ""))
        role_raw = (r.get("role") or "channel partner").strip().lower()
        kind = ROLE_WORDS.get(role_raw) or (role_raw if role_raw in ACC.KINDS else "")
        access = (r.get("access") or "all").strip()
        problem, pids, all_p = "", [], False
        if not email:
            problem = f'"{r.get("email", "")}" is not an email address.'
        elif email in seen:
            problem = "This email is listed twice."
        elif not kind:
            problem = f'Role "{r.get("role")}" is not one of Channel partner, Freelancer, Agency, Manager.'
        elif q("SELECT 1 FROM users WHERE lower(email)=? AND role='admin' AND brand_id=?", (email, u["brand_id"])):
            problem = "Already a builder in your company."
        elif ACC.KINDS[kind][1] == "submitter":
            if access.lower() in ("all", "*", "everything"):
                all_p = True
            else:
                for part in [x.strip() for x in access.split(",") if x.strip()]:
                    p = names.get(part.lower())
                    if not p:
                        problem = f'"{part}" is not one of your projects or products.'
                        break
                    pids.append(p["id"])
        seen.add(email)
        out.append({"email": email or r.get("email", ""), "name": (r.get("name") or "")[:80], "kind": kind, "pids": pids,
                    "all": all_p, "ok": not problem, "problem": problem,
                    "access": "All" if all_p else ", ".join(RE.get_project(i)["official_name"] for i in pids) or "-"})
    return out


@app.post("/admin/team/bulk")
def team_bulk(request: Request, file: UploadFile = File(...)):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    try:
        people = check_people(u, read_people(file.filename, _read_small(file, 2)))
        if not people:
            raise ValueError("No people were found in the file.")
    except ValueError as ex_:
        request.session["flash"] = str(ex_)
        return RedirectResponse("/admin/team", 303)
    iid = IMP.save(u["brand_id"], "invites", file.filename or "Invite list", {"people": people}, u["name"])
    return RedirectResponse(f"/admin/team/bulk/{iid}", 303)


@app.get("/admin/team/bulk/{iid}", response_class=HTMLResponse)
def team_bulk_preview(request: Request, iid: int):
    u = admin_only(request)
    meta, data = IMP.load(u["brand_id"], iid) if u else (None, None)
    if not meta or meta["kind"] != "invites":
        return RedirectResponse("/admin/team", 303)
    people = data["people"]
    rows = [[e(p["email"]), e(p["name"] or "-"), e(ACC.KINDS[p["kind"]][0] if p["kind"] else "-"), e(p["access"]),
             ui.badge("Ready", "ok", "check") if p["ok"] else f'{ui.badge("Skipped", "warn", "alert")} <span class="muted">{e(p["problem"])}</span>']
            for p in people]
    n_ok = sum(1 for p in people if p["ok"])
    sends = "Each person gets an email with their own link." if mailer.configured() else \
        "Email is not set up, so you will get a list of links to send yourself."
    need = otp_needed(u)
    code_box = ("" if not need else
                f'<div class="u-my14"><form class="u-inline" method="post" action="/admin/otp/send">'
                f'<input type="hidden" name="purpose" value="bulk:{iid}"><input type="hidden" name="back" value="/admin/team/bulk/{iid}">'
                f'<button class="btn secondary" type="submit">Email me a code</button></form>'
                f'<p class="hint u-mt8">For safety, every bulk invite needs a fresh code sent to {e(u["email"])}.</p></div>')
    form = ('' if meta["applied_at"] else code_box +
            f'<form method="post" action="/admin/team/bulk/{iid}/send" data-lock>'
            + (f'<label for="oc">Code from the email</label><input class="u-w200" id="oc" name="code" inputmode="numeric" autocomplete="one-time-code" '
               f'maxlength="6" required>' if need else "")
            + f'<button class="btn" type="submit" {"disabled" if not n_ok else ""}>Create {count_of(n_ok, "invite")}</button></form>')
    body = (ui.page_header("Check the invite list", f"{n_ok} of {len(people)} rows are ready. Rows with a problem are skipped. {sends}",
                           '<a class="btn secondary" href="/admin/team">Back</a>')
            + '<div class="stack">' + (ui.alert(f"Already sent on {e(meta['applied_at'])}.", "ok") if meta["applied_at"] else "")
            + ui.card("People", ui.table(["Email", "Name", "Role", "Access", "Check"], rows, "Invite list") + form) + "</div>")
    return page("Invite list", body, u, "team", [("Team and Invites", "/admin/team"), ("Invite list", None)], request)


@app.post("/admin/team/bulk/{iid}/send", response_class=HTMLResponse)
def team_bulk_send(request: Request, iid: int, code: str = Form("")):
    u = admin_only(request)
    meta, data = IMP.load(u["brand_id"], iid) if u else (None, None)
    if not meta or meta["kind"] != "invites" or meta["applied_at"]:
        return RedirectResponse("/admin/team", 303)
    if otp_needed(u) and not ACC.check_otp(u["id"], f"bulk:{iid}", code):
        request.session["flash"] = "That code is wrong or has expired. Ask for a new one."
        return RedirectResponse(f"/admin/team/bulk/{iid}", 303)
    left = invites_left_today(u)
    ready = [p for p in data["people"] if p["ok"]]
    if len(ready) > left:
        request.session["flash"] = (f"This list has {len(ready)} people but only {max(0, left)} more invites are allowed today "
                                    f"(limit {INVITES_PER_DAY} a day). Split the list or try tomorrow.")
        return RedirectResponse(f"/admin/team/bulk/{iid}", 303)
    IMP.mark_applied(iid)
    company = q("SELECT name FROM brands WHERE id=?", (u["brand_id"],))[0]["name"]
    results = []
    for p in data["people"]:
        if not p["ok"]:
            continue
        try:
            tok = ACC.create_invite(u["brand_id"], p["email"], p["kind"], p["pids"], u["name"], all_projects=p["all"])
        except ValueError as ex_:
            results.append((p["email"], "", False, str(ex_)))
            continue
        link = f"{public_base(request)}/invite/{tok}"
        hello = f"Hello {p['name']},\n\n" if p["name"] else ""
        sent = mailer.send(p["email"], f"{u['name']} invited you to {company} on ProofGate",
                           f"{hello}{u['name']} has invited you to join {company} on ProofGate as {ACC.KINDS[p['kind']][0]}.\n\n"
                           f"Open this link to create your account (valid {ACC.INVITE_DAYS} days, single use):\n{link}\n")
        results.append((p["email"], link, sent, ""))
    n_sent = sum(1 for r in results if r[2])
    n_made = sum(1 for r in results if r[1])
    log(None, u["name"], "INVITE_CREATED", f"Bulk: {n_made} invite(s) created, {n_sent} emailed", u["brand_id"])
    rows = [[e(em), ui.badge("Emailed", "ok", "check") if sent else (ui.badge("Not created", "bad", "x-circle") if not link
             else ui.badge("Send yourself", "warn", "alert")),
             (f'<input class="u-w100 u-m0" readonly value="{e(link)}" onclick="this.select()">' if link and not sent else e(err or ""))]
            for em, link, sent, err in results]
    note = ("Links are shown only on this page, once. Copy the ones marked 'Send yourself' now."
            if n_made > n_sent else "Everyone was emailed.")
    body = (ui.page_header("Invites created", f"{count_of(n_made, 'invite')} created, {n_sent} emailed.",
                           '<a class="btn" href="/admin/team">Back to Team</a>')
            + '<div class="stack">' + ui.alert(note, "info" if n_made > n_sent else "ok")
            + (ui.alert(f"Email problem: {e(mailer.last_error)}", "warn") if n_made > n_sent and mailer.configured() and mailer.last_error else "")
            + ui.card("Results", ui.table(["Email", "Status", "Link"], rows, "Invite results")) + "</div>")
    return page("Invites created", body, u, "team", [("Team and Invites", "/admin/team"), ("Invites created", None)], request)


# ============================================================ safety: OTP, limits, notifications, account
INVITES_PER_DAY = env_int("INVITES_PER_DAY", 100)
OTP_SESSION_MINUTES = 30


def otp_needed(u):
    """Real accounts confirm with an emailed code before adding people. Demo accounts (fake emails) cannot receive
    a code, and without email set up nobody can, so they are not blocked."""
    return bool(u["pw_hash"]) and real_email(u["email"]) and mailer.configured()


def otp_fresh(request):
    try:
        return float(request.session.get("otp_until", 0)) > time.time()
    except (TypeError, ValueError):
        return False


def otp_gate_html(u, request):
    if not otp_needed(u) or otp_fresh(request):
        return ""
    return (f'<div id="verify"><p>For safety, confirm it is you before adding people. We email a 6-digit code to '
            f'<b>{e(u["email"])}</b>. It works for {OTP_SESSION_MINUTES} minutes in this sign-in.</p>'
            f'<form class="u-mb12" method="post" action="/admin/otp/send"><input type="hidden" name="purpose" value="invite">'
            f'<input type="hidden" name="back" value="/admin/team#verify"><button class="btn secondary" type="submit">Email me a code</button></form>'
            f'<form method="post" action="/admin/otp/verify" data-lock><label for="otp">Code</label>'
            f'<input class="u-w200" id="otp" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" required>'
            f'<button class="btn" type="submit">Confirm</button></form></div>')


@app.post("/admin/otp/send")
def otp_send(request: Request, purpose: str = Form("invite"), back: str = Form("/admin/team")):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    back = back if back.startswith("/admin/team") else "/admin/team"
    if not (purpose == "invite" or re.fullmatch(r"bulk:\d+", purpose)) or not otp_needed(u):
        return RedirectResponse(back, 303)
    code, wait_ = ACC.new_otp(u["id"], purpose)
    if not code:
        request.session["flash"] = f"A code was just sent. You can ask for another in {wait_} seconds."
        return RedirectResponse(back, 303)
    what = "send a list of invites" if purpose.startswith("bulk") else "add people to your company"
    ok = mailer.send(u["email"], f"Your ProofGate code: {code}",
                     f"Your code to {what} is {code}.\nIt expires in {ACC.OTP_MINUTES} minutes.\n\n"
                     f"If you did not ask for it, change your password: someone may be using your account.")
    request.session["flash"] = (f"Code sent to {u['email']}. It expires in {ACC.OTP_MINUTES} minutes." if ok
                                else f"The code could not be emailed ({mailer.last_error}).")
    return RedirectResponse(back, 303)


@app.post("/admin/otp/verify")
def otp_verify(request: Request, code: str = Form("")):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    if ACC.check_otp(u["id"], "invite", code):
        request.session["otp_until"] = time.time() + OTP_SESSION_MINUTES * 60
        request.session["flash"] = f"Confirmed. You can add people for the next {OTP_SESSION_MINUTES} minutes."
    else:
        request.session["flash"] = "That code is wrong or has expired. Ask for a new one."
    return RedirectResponse("/admin/team", 303)


def invites_left_today(u):
    n = q("SELECT COUNT(*) AS c FROM invites WHERE brand_id=? AND created_at>=?",
          (u["brand_id"], datetime.now().strftime("%Y-%m-%d 00:00:00")))[0]["c"]
    return INVITES_PER_DAY - n


def reset_cooldown_for(user):
    """Minutes between reset emails for this person: their company's setting (the strictest one if they work
    with several companies), else RESET_COOLDOWN_MIN, else 10."""
    default = env_int("RESET_COOLDOWN_MIN", 10)
    ids = [user["brand_id"]] if user["role"] == "admin" else [m["brand_id"] for m in q(
        "SELECT brand_id FROM memberships WHERE user_id=?", (user["id"],))]
    vals = []
    for b in ids:
        r = q("SELECT registry FROM brands WHERE id=?", (b,))
        if r:
            v = json.loads(r[0]["registry"] or "{}").get("security", {}).get("reset_cooldown_min")
            if v:
                vals.append(int(v))
    return max(vals) if vals else default


def security_card(u):
    reg = load_reg(u)
    cd = reg.get("security", {}).get("reset_cooldown_min", env_int("RESET_COOLDOWN_MIN", 10))
    return ui.card("Security",
                   f'<form method="post" action="/admin/security" data-lock><label for="rc">Password reset cool-down (minutes)</label>'
                   f'<input class="u-w200" id="rc" name="reset_cooldown_min" type="number" min="1" max="1440" value="{int(cd)}">'
                   f'<p class="hint">After someone in your company asks for a password reset email, they must wait this long before '
                   f'asking again. Reset links work for {ACC.RESET_MINUTES} minutes and only once. Adding people needs a code '
                   f'emailed to the builder; a list of people needs a fresh code every time. Limits: {INVITES_PER_DAY} invites a '
                   f'day per company, {UPLOADS_PER_HOUR} submissions an hour per person.</p>'
                   f'<button class="btn" type="submit">Save</button></form>')


@app.post("/admin/security")
def security_save(request: Request, reset_cooldown_min: str = Form("10")):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    try:
        v = int(reset_cooldown_min)
        if not 1 <= v <= 1440:
            raise ValueError
    except ValueError:
        request.session["flash"] = "Enter a number of minutes between 1 and 1440."
        return RedirectResponse("/admin/team", 303)
    reg = load_reg(u)
    reg.setdefault("security", {})["reset_cooldown_min"] = v
    save_reg(u, reg)
    log(None, u["name"], "RULE_CHANGED", f"Password reset cool-down set to {v} minutes", u["brand_id"])
    request.session["flash"] = f"Saved. Password reset cool-down is {v} minutes."
    return RedirectResponse("/admin/team", 303)


# ---- password reset
FORGOT_MSG = ("If an account with that email exists, we have sent a link to reset the password. It works for "
              f"{60} minutes. Check the spam folder too.")


@app.get("/forgot", response_class=HTMLResponse)
def forgot_form(request: Request):
    return page("Reset password", auth_form("Reset your password", "Enter the email you sign in with. We will email you a link.",
                                            [("email", "Email", "email", "", True, "email")], "/forgot", "Email me a link",
                                            extra='<p class="muted u-mt14"><a href="/login">Back to sign in</a></p>'))


@app.post("/forgot", response_class=HTMLResponse)
def forgot(request: Request, email: str = Form("")):
    ok_, wait_ = RL.hit("forgot:" + client_ip(request), 10, 3600)
    if not ok_:
        return page("Reset password", auth_form("Reset your password", "", [], "/forgot", "Email me a link",
                                                f"Too many requests from this network. Try again in {RL.wait_text(wait_)}."))
    clean = ACC.clean_email(email)
    if clean:
        rows = q("SELECT * FROM users WHERE lower(email)=?", (clean,))
        if rows:
            user, tok = ACC.request_reset(clean, reset_cooldown_for(rows[0]))
            if user:
                link = f"{public_base(request)}/reset/{tok}"
                send_later(clean, "Reset your ProofGate password",
                           f"Hello {user['name']},\n\nOpen this link to choose a new password (works once, for "
                           f"{ACC.RESET_MINUTES} minutes):\n{link}\n\nIf you did not ask for this, ignore this email. "
                           f"Your password stays the same.")
                log(None, user["name"], "PASSWORD_RESET_REQUESTED", "Reset link emailed", user["brand_id"])
    return page("Reset password", '<div class="u-narrow"><h1>Check your email</h1>'
                + ui.alert(e(FORGOT_MSG), "info") + '<p><a href="/login">Back to sign in</a></p></div>')


@app.get("/reset/{token}", response_class=HTMLResponse)
def reset_form(request: Request, token: str, err: str = ""):
    r = ACC.get_reset(token)
    if not r:
        return page("Reset password", '<div class="u-narrow">' + ui.alert(
            "This reset link is not valid any more. Ask for a new one.", "bad") + '<p><a href="/forgot">Reset password</a></p></div>')
    return page("Reset password", auth_form(f"New password for {e(r['email'])}", "Choose a new password.",
                                            [("password", f"New password (at least {ACC.MIN_PASSWORD} characters)", "password", "", True, "new-password"),
                                             ("confirm", "Type it again", "password", "", True, "new-password")],
                                            f"/reset/{token}", "Save new password", err))


@app.post("/reset/{token}", response_class=HTMLResponse)
def reset_save(request: Request, token: str, password: str = Form(""), confirm: str = Form("")):
    if password != confirm:
        return reset_form(request, token, "The two passwords are different.")
    try:
        uid = ACC.complete_reset(token, password)
    except ValueError as ex_:
        return reset_form(request, token, str(ex_))
    user = q("SELECT * FROM users WHERE id=?", (uid,))[0]
    log(None, user["name"], "PASSWORD_RESET", "Password changed with a reset link; other sessions signed out", user["brand_id"])
    send_later(user["email"], "Your ProofGate password was changed",
               "Your password was just changed. If this was not you, reset it again now and tell your company.")
    start_session(request, uid)
    request.session["flash"] = "Password changed. You are signed in, and any other sign-ins have ended."
    return RedirectResponse("/", 303)


# ---- account page
@app.get("/account", response_class=HTMLResponse)
def account_page(request: Request):
    u = me(request)
    if not u:
        return RedirectResponse("/", 303)
    on = int(u["notify"] if u["notify"] is not None else 1)
    notif = (f'<form method="post" action="/account/notify" data-lock><label><input type="checkbox" name="notify" value="1" '
             f'{"checked" if on else ""}> Email me about my reviews</label>'
             f'<p class="hint">{"Results, decisions and disputes on your submissions." if u["role"] == "submitter" else "New items in the Review Queue and new disputes."}'
             f'{"" if real_email(u["email"]) else " This demo account has no real email, so nothing is sent."}</p>'
             f'<button class="btn secondary" type="submit">Save</button></form>')
    pw = ('<p class="muted">Demo accounts have no password.</p>' if not u["pw_hash"] else
          f'<form method="post" action="/account/password" data-lock>'
          f'<label for="cp">Current password</label><input id="cp" name="current" type="password" required autocomplete="current-password">'
          f'<label for="np">New password (at least {ACC.MIN_PASSWORD} characters)</label>'
          f'<input id="np" name="new" type="password" required autocomplete="new-password">'
          f'<button class="btn" type="submit">Change password</button>'
          f'<p class="hint">Changing it signs you out on every other device.</p></form>')
    body = (ui.page_header("My account", f"{e(u['name'])} · {e(u['email'] or '')}")
            + '<div class="stack">' + ui.card("Email notifications", notif) + ui.card("Password", pw) + "</div>")
    return page("My account", body, u, "account", [("My account", None)], request)


@app.post("/account/notify")
def account_notify(request: Request, notify: str = Form("")):
    u = me(request)
    if u:
        ex("UPDATE users SET notify=? WHERE id=?", (1 if notify else 0, u["id"]))
        request.session["flash"] = "Saved."
    return RedirectResponse("/account", 303)


@app.post("/account/password")
def account_password(request: Request, current: str = Form(""), new: str = Form("")):
    u = me(request)
    if not u:
        return RedirectResponse("/", 303)
    ok_, wait_ = RL.hit(f"pwchange:{u['id']}", 5, 900)
    if not ok_:
        request.session["flash"] = f"Too many tries. Wait {RL.wait_text(wait_)}."
        return RedirectResponse("/account", 303)
    try:
        ACC.change_password(u["id"], current, new)
    except ValueError as ex_:
        request.session["flash"] = str(ex_)
        return RedirectResponse("/account", 303)
    start_session(request, u["id"])
    log(None, u["name"], "PASSWORD_CHANGED", "Password changed; other sessions signed out", u["brand_id"])
    request.session["flash"] = "Password changed. Other sign-ins have ended."
    return RedirectResponse("/account", 303)


@app.post("/admin/team/invite")
async def team_invite(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    f = await request.form()
    if otp_needed(u) and not otp_fresh(request):
        request.session["flash"] = "Confirm it is you first: enter the code we email you."
        return RedirectResponse("/admin/team#verify", 303)
    left = invites_left_today(u)
    if left <= 0:
        request.session["flash"] = f"Your company has created {INVITES_PER_DAY} invites today, the daily limit. Try again tomorrow."
        return RedirectResponse("/admin/team", 303)
    pids = [int(p) for p in f.getlist("project_id") if str(p).isdigit() and own_project(u, int(p))]
    all_p = bool(f.get("all_projects"))
    try:
        tok = ACC.create_invite(u["brand_id"], f.get("email", ""), f.get("kind", ""), pids, u["name"], all_projects=all_p)
    except ValueError as ex_:
        request.session["flash"] = str(ex_)
        return RedirectResponse("/admin/team", 303)
    link = f"{public_base(request)}/invite/{tok}"
    request.session["invite_link"] = link
    company = q("SELECT name FROM brands WHERE id=?", (u["brand_id"],))[0]["name"]
    sent = mailer.send(ACC.clean_email(f.get("email", "")), f"{u['name']} invited you to {company} on ProofGate",
                       f"{u['name']} has invited you to join {company} on ProofGate.\n\nOpen this link to create your "
                       f"account (valid {ACC.INVITE_DAYS} days, single use):\n{link}\n")
    log(None, u["name"], "INVITE_CREATED", f"{ACC.clean_email(f.get('email', ''))} as {ACC.KINDS[f.get('kind')][0]}"
        + (" (emailed)" if sent else ""), u["brand_id"])
    who = ACC.clean_email(f.get("email", ""))
    request.session["flash"] = (f"Invite emailed to {who}. The link is also shown below." if sent else
                                f"Invite created, but the email was not sent ({mailer.last_error}). Copy the link below and send it."
                                if mailer.configured() else "Invite created. Copy the link below and send it to them.")
    return RedirectResponse("/admin/team", 303)


@app.post("/admin/team/revoke")
def team_revoke(request: Request, invite_id: int = Form(0)):
    u = admin_only(request)
    if u and ACC.revoke_invite(u["brand_id"], invite_id):
        log(None, u["name"], "INVITE_CANCELLED", f"Invite {invite_id}", u["brand_id"])
        request.session["flash"] = "Invite cancelled."
    return RedirectResponse("/admin/team", 303)


@app.post("/admin/team/remove")
def team_remove(request: Request, user_id: int = Form(0)):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    if ACC.remove_member(u["brand_id"], user_id):
        for g in q("SELECT id FROM grants WHERE user_id=? AND brand_id=? AND revoked_at IS NULL", (user_id, u["brand_id"])):
            RE.revoke(g["id"], u["brand_id"], u["name"])
        log(None, u["name"], "MEMBER_REMOVED", f"User {user_id} removed. Their access ended immediately.", u["brand_id"])
        request.session["flash"] = "Removed. Their project access ended immediately."
    return RedirectResponse("/admin/team", 303)
