"""Products or projects, variants, dated approved facts, and who may promote what.
"""
import re
from fastapi import Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
import generic as GEN
import realestate as RE
import ui

from proofgate.routes.brand import (  # noqa: F401
    admin_only,
    lines,
    parse_price,
)
from proofgate.core import (  # noqa: F401
    app,
    e,
    load_reg,
    log,
    page,
    q,
)


    

# ============================================================ projects, facts, access (admin)
def own_project(u, pid):
    p = RE.get_project(pid)
    return p if p and p["brand_id"] == u["brand_id"] else None


def source_id_for(u, title):
    title = (title or "").strip()
    if not title:
        return None
    hit = q("SELECT id FROM sources WHERE brand_id=? AND title=?", (u["brand_id"], title[:200]))
    return hit[0]["id"] if hit else RE.add_source(u["brand_id"], title, "document", "official", u["name"])


def parse_fact_value(key, raw):
    raw = (raw or "").strip()
    if not raw:
        raise ValueError("Enter a value.")
    if key in ("price", "booking_amount"):
        v = parse_price(raw)
        if not v or v <= 0:
            raise ValueError("Enter a price greater than zero, for example 13000000 or 1.3 Cr.")
        return float(v), None
    if key in RE.NUMERIC_FIELDS or key.startswith("landmark:"):
        v = GEN._number(raw)
        if v is None:
            raise ValueError("Enter a number.")
        if v <= 0:
            raise ValueError("The number must be greater than zero.")
        return v, None
    if key == "possession":
        if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", raw):
            raise ValueError("Write possession as year-month, for example 2028-12.")
        return None, raw
    if key == "ready_to_move":
        if raw.lower() not in ("yes", "no"):
            raise ValueError("Choose yes or no.")
        return None, raw.lower()
    return None, raw[:200]


def admin_back(request, pid, msg="", err=""):
    if msg:
        request.session["flash"] = msg
    if err:
        request.session["flash"] = err
    return RedirectResponse(f"/admin/projects/{pid}", 303)


@app.get("/admin/facts")
def facts_redirect(request: Request):
    return RedirectResponse("/admin/projects", 303)


@app.get("/admin/projects", response_class=HTMLResponse)
def projects_page(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    rows = []
    for p in RE.brand_projects(u["brand_id"], active_only=False):
        n_units = len(RE.unit_types(p["id"]))
        rera = (e(p["rera_no"]) + "<br>" + ui.badge({"authoritative": "Confirmed with official register", "format": "Format only",
                "registry_match": "Registry match"}.get(p["rera_level"], "Not recorded"),
                "ok" if p["rera_level"] == "authoritative" else "neutral")) if p["rera_no"] else '<span class="muted">Not recorded</span>'
        rows.append([f'<a href="/admin/projects/{p["id"]}"><b>{e(p["official_name"])}</b></a>',
                     e(", ".join(x for x in (p["locality"], p["city"]) if x) or "-"), rera, str(n_units),
                     f'<a class="btn secondary sm" href="/admin/projects/{p["id"]}">Open</a>'])
    add = (f'<form method="post" action="/admin/projects/add" data-lock><div class="field-grid">'
           f'<div><label for="pn">Official project name</label><input id="pn" name="official_name" required maxlength="120"></div>'
           f'<div><label for="ps">Short name</label><input id="ps" name="short_name" maxlength="60"></div>'
           f'<div><label for="pc">City</label><input id="pc" name="city" maxlength="60"></div>'
           f'<div><label for="pl">Locality</label><input id="pl" name="locality" maxlength="60"></div>'
           f'<div><label for="pr">RERA number</label><input id="pr" name="rera_no" maxlength="20" placeholder="P followed by 11 digits"></div>'
           f'<div><label for="pa">Other names (one per line)</label><textarea id="pa" name="aliases" rows="3" '
           f'placeholder="Hindi, Marathi and short spellings"></textarea></div></div>'
           f'<button class="btn" type="submit">{ui.icon("plus", 16)}Add project</button></form>')
    tools = ui.card("Set up faster", '<p class="muted">Fill our spreadsheet template, or upload a brochure or price list and let '
                    'the AI propose the products and facts. Nothing is saved until you check it and confirm.</p>'
                    '<a class="btn" href="/admin/import">Import spreadsheet or brochure</a> '
                    '<a class="btn secondary" href="/admin/fact-types">Fact types</a> '
                    '<form class="u-inline" method="post" action="/admin/sample" data-lock>'
                    '<button class="btn secondary" type="submit">Load sample data</button></form>')
    if load_reg(u).get("domain", "property") != "property":
        prow = [[r_[0], r_[3], r_[4]] for r_ in rows]
        add_g = (f'<form method="post" action="/admin/projects/add" data-lock><div class="field-grid">'
                 f'<div><label for="pn">Product name</label><input id="pn" name="official_name" required maxlength="120"></div>'
                 f'<div><label for="pa">Other names (one per line)</label><textarea id="pa" name="aliases" rows="3" '
                 f'placeholder="Short names, Hindi or Marathi spellings"></textarea></div></div>'
                 f'<button class="btn" type="submit">{ui.icon("plus", 16)}Add product</button></form>')
        body = (ui.page_header("Products and Facts", "Every product, its variants and the approved facts that content is checked against.")
                + '<div class="stack">' + tools
                + ui.card("Products", ui.table(["Product", "Variants", ""], prow, "Products") if prow else ui.empty("No products yet"))
                + ui.card("Add a product", add_g, "Other names help ProofGate recognise the product in speech.") + "</div>")
        return page("Products and Facts", body, u, "facts", [("Products and Facts", None)], request)
    body = (ui.page_header("Projects and Facts", "Every project, its property types and the approved facts that content is checked against.")
            + '<div class="stack">' + tools
            + ui.card("Projects", ui.table(["Project", "Location", "RERA", "Property types", ""], rows, "Projects") if rows else ui.empty("No projects yet"))
            + ui.card("Add a project", add, "Aliases help ProofGate recognise the project in Hindi, Marathi or short forms.") + "</div>")
    return page("Projects and Facts", body, u, "facts", [("Projects and Facts", None)], request)


@app.post("/admin/projects/add")
def project_add(request: Request, official_name: str = Form(""), short_name: str = Form(""), city: str = Form(""),
                locality: str = Form(""), rera_no: str = Form(""), aliases: str = Form("")):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    if not official_name.strip():
        request.session["flash"] = "Enter the project name."
        return RedirectResponse("/admin/projects", 303)
    pid = RE.add_project(u["brand_id"], official_name, short_name, city, locality, rera_no, lines(aliases), u["name"])
    log(None, u["name"], "PROJECT_ADDED", official_name.strip(), u["brand_id"])
    request.session["flash"] = "Project added. Now add its property types and facts."
    return RedirectResponse(f"/admin/projects/{pid}", 303)


def fact_rows_html(pid, unit_id=None):
    fs = RE._q("SELECT * FROM facts WHERE project_id=? AND key NOT LIKE 'g:%' AND "
               + ("unit_type_id=?" if unit_id else "unit_type_id IS NULL") + " ORDER BY key, id",
               (pid, unit_id) if unit_id else (pid,))
    out = []
    for f in fs:
        cur = RE._is_current(f)
        state = ui.badge("Current", "ok", "check") if cur else ui.badge("Not current", "neutral", "clock")
        src = q("SELECT title FROM sources WHERE id=?", (f["source_id"],)) if f["source_id"] else []
        end = ""
        if cur:
            end = (f'<form class="u-inline" method="post" action="/admin/projects/{pid}/fact/end"><input type="hidden" name="fact_id" value="{f["id"]}">'
                   f'<button class="btn secondary sm" type="submit">Withdraw</button></form>')
        label = (f["key"][2:].capitalize() if f["key"].startswith("g:") else
                 RE.FACT_LABEL.get(f["key"], f["key"].replace("offer:", "Offer: ").replace("landmark:", "Place: ")))
        out.append([e(label),
                    e(RE.fact_display(f)), f'{e(f["valid_from"] or "")} to {e(f["valid_to"] or "open")}',
                    e(src[0]["title"] if src else "-"), state, end])
    return out


@app.get("/admin/projects/{pid}", response_class=HTMLResponse)
def project_detail(request: Request, pid: int):
    u = admin_only(request)
    p = own_project(u, pid) if u else None
    if not p:
        return RedirectResponse("/admin/projects", 303)
    heads = ["Fact", "Value", "Valid", "Source", "State", ""]
    prop = load_reg(u).get("domain", "property") == "property"
    units_html = ""
    for ut in RE.unit_types(pid):
        cat = RE.CATEGORIES[ut["category"]][0]
        rows = fact_rows_html(pid, ut["id"])
        units_html += ui.card(f'{ut["label"]} ({cat})', ui.table(heads, rows, ut["label"]) if rows else ui.empty("No facts yet"),
                              actions=f'<a href="#fact-form">Add fact</a>')
    cat_opts = "".join(f'<option value="{k}">{e(v[0])}</option>' for k, v in RE.CATEGORIES.items())
    field_inputs = "".join(f'<div><label for="uf-{k}">{e(RE.FIELD_LABEL[k])}</label><input id="uf-{k}" name="{k}"></div>'
                           for k in ("bhk", "carpet_sqft", "builtup_sqft", "plot_sqft", "bathrooms", "balconies", "parking", "floor_range", "facing", "dimensions", "permitted_use"))
    unit_form = (f'<form method="post" action="/admin/projects/{pid}/unit" data-lock><div class="field-grid">'
                 f'<div><label for="uc">Property category</label><select id="uc" name="category">{cat_opts}</select></div>'
                 f'<div><label for="ul">Name</label><input id="ul" name="label" required placeholder="e.g. 2 BHK, Corner plot A"></div>'
                 f'<div><label for="uprice">Price (required)</label><input id="uprice" name="price" required placeholder="e.g. 1.3 Cr"></div>'
                 f'{field_inputs}'
                 f'<div><label for="usrc">Source document</label><input id="usrc" name="source" placeholder="e.g. Approved price sheet Oct 2026"></div></div>'
                 f'<p class="hint">Fill only what applies. Fields that do not apply to the category (for example BHK for a plot) are ignored.</p>'
                 f'<button class="btn" type="submit">{ui.icon("plus", 16)}Add property type</button></form>')
    unit_opts = '<option value="">Whole project</option>' + "".join(
        f'<option value="{ut["id"]}">{e(ut["label"])}</option>' for ut in RE.unit_types(pid))
    key_opts = "".join(f'<option value="{k}">{v}</option>' for k, v in (
        ("price", "Price"), ("booking_amount", "Booking amount"), ("carpet_sqft", "Carpet area (sq ft)"),
        ("builtup_sqft", "Built-up area (sq ft)"), ("plot_sqft", "Plot area (sq ft)"), ("bathrooms", "Bathrooms"),
        ("balconies", "Balconies"), ("parking", "Parking"), ("possession", "Possession (YYYY-MM)"),
        ("ready_to_move", "Ready to move (yes or no)")))
    offer_opts = "".join(f'<option value="offer:{k}">{v[0]}</option>' for k, v in RE.OFFER_TAGS.items())
    fact_form = (f'<form id="fact-form" method="post" action="/admin/projects/{pid}/fact" data-lock><div class="field-grid">'
                 f'<div><label for="fk">Fact</label><select id="fk" name="key">{key_opts}{offer_opts}</select></div>'
                 f'<div><label for="fu">Applies to</label><select id="fu" name="unit_type_id">{unit_opts}</select></div>'
                 f'<div><label for="fv">Value or terms</label><input id="fv" name="value" required></div>'
                 f'<div><label for="ffrom">Valid from</label><input id="ffrom" name="valid_from" type="date"></div>'
                 f'<div><label for="fto">Valid until (offers)</label><input id="fto" name="valid_to" type="date"></div>'
                 f'<div><label for="fs">Source document</label><input id="fs" name="source" required placeholder="Where this number comes from"></div>'
                 f'<div><label for="fr">Reason for change</label><input id="fr" name="reason" placeholder="e.g. Revised price sheet"></div></div>'
                 f'<p class="hint">Saving a new value closes the old one. Earlier approvals that used the old value are flagged for re-check, '
                 f'not changed.</p><button class="btn" type="submit">Save fact</button></form>')
    lm_form = (f'<form method="post" action="/admin/projects/{pid}/landmark" data-lock><div class="field-grid">'
               f'<div><label for="lmn">Place</label><input id="lmn" name="place" required placeholder="e.g. Wakad bridge"></div>'
               f'<div><label for="lmm">Travel time (minutes)</label><input id="lmm" name="minutes" required></div>'
               f'<div><label for="lmh">By</label><input id="lmh" name="how" placeholder="car, walking..."></div>'
               f'<div><label for="lms">Source document</label><input id="lms" name="source" required></div></div>'
               f'<button class="btn" type="submit">Save travel time</button></form>')
    proj_facts = fact_rows_html(pid, None)
    lm = RE._q("SELECT * FROM facts WHERE project_id=? AND key LIKE 'landmark:%' ORDER BY id", (pid,))
    lm_rows = [[e(f["key"].split(":", 1)[1].title()), e(f"{f['value_num']:g} min {f['unit'] or ''}"),
                f'{e(f["valid_from"] or "")} to {e(f["valid_to"] or "open")}', ui.badge("Current", "ok") if RE._is_current(f) else ui.badge("Not current", "neutral")]
               for f in lm]
    rera_info = (f'<dl class="kv"><dt>RERA number</dt><dd>{e(p["rera_no"] or "Not recorded")}</dd>'
                 f'<dt>Verification level</dt><dd>{e({"authoritative": "Confirmed with the official register", "format": "Format is valid. Not checked against any register.", "registry_match": "Matches the ProofGate registry only"}.get(p["rera_level"], "Not recorded"))}</dd>'
                 + (f'<dt>Checked</dt><dd>{e(p["rera_checked_at"] or "")} by {e(p["rera_checked_by"] or "")} against {e(p["rera_source"] or "")}</dd>' if p["rera_level"] == "authoritative" else "")
                 + '</dl>')
    rera_form = (f'<form method="post" action="/admin/projects/{pid}/rera" data-lock><div class="field-grid">'
                 f'<div><label for="rn">RERA number</label><input id="rn" name="rera_no" value="{e(p["rera_no"] or "")}"></div>'
                 f'<div><label for="rs">Official register checked (optional)</label><input id="rs" name="source" placeholder="e.g. MahaRERA website, checked on screen"></div></div>'
                 f'<p class="hint">Fill the second box only if you have actually looked the number up on the official register. '
                 f'Otherwise it stays a format or registry match, never a confirmed registration.</p>'
                 f'<button class="btn" type="submit">Save RERA details</button></form>')
    names = RE.names_of(p)
    alias_form = (f'<form method="post" action="/admin/projects/{pid}/alias" data-lock><label for="al">Add another name</label>'
                  f'<input id="al" name="alias" required maxlength="80" placeholder="Hindi, Marathi or short spelling"><br><br>'
                  f'<button class="btn" type="submit">Add name</button></form>')
    gcard = product_facts_card(u, p)
    if prop:
        body = (ui.page_header(p["official_name"], e(", ".join(x for x in (p["locality"], p["city"]) if x)),
                               '<a class="btn secondary" href="/admin/projects">All projects</a>')
                + '<div class="stack">'
                + ui.card("Names ProofGate listens for", "<p>" + e(" | ".join(names)) + "</p>" + alias_form)
                + ui.card("RERA", rera_info + rera_form)
                + ui.card("Project-wide facts", ui.table(heads, proj_facts, "Project facts") if proj_facts else ui.empty("None yet"))
                + units_html
                + ui.card("Add a property type", unit_form, "Apartment, penthouse, villa, bungalow, row house or plot.")
                + ui.card("Add or change a fact", fact_form, "Possession, ready to move, booking amount, offers and unit facts.")
                + gcard
                + ui.card("Travel times to landmarks", (ui.table(["Place", "Time", "Valid", "State"], lm_rows, "Landmarks") if lm_rows else "") + lm_form)
                + "</div>")
    else:
        variant_form = (f'<form method="post" action="/admin/projects/{pid}/unit" data-lock><input type="hidden" name="category" value="product">'
                        f'<div class="field-grid"><div><label for="vl">Version name</label><input id="vl" name="label" required '
                        f'placeholder="e.g. VXi, 500 g pack, Gold plan" aria-describedby="vl-h">'
                        f'<p class="muted" id="vl-h" style="font-size:13px;margin-top:4px">Write it the way creators say it, so ProofGate '
                        f'can tell which version the content is about.</p></div>'
                        f'<div><label for="vp">Approved price (optional)</label><input id="vp" name="price" placeholder="e.g. 9,470 or 8.5 lakh" aria-describedby="vp-h">'
                        f'<p class="muted" id="vp-h" style="font-size:13px;margin-top:4px">Leave empty if this version has no price, '
                        f'like a loan or a deposit. Any other price said for it is flagged.</p></div>'
                        f'<div><label for="vs">Where the price comes from (optional)</label><input id="vs" name="source" '
                        f'placeholder="e.g. Price list, November 2026" aria-describedby="vs-h">'
                        f'<p class="muted" id="vs-h" style="font-size:13px;margin-top:4px">Shown next to every check against this price, '
                        f'so a reviewer can trace it.</p></div></div>'
                        f'<button class="btn" type="submit">{ui.icon("plus", 16)}Add this version</button></form>')
        body = (ui.page_header(p["official_name"], "Product, its variants and the approved facts content is checked against.",
                               '<a class="btn secondary" href="/admin/projects">All products</a>')
                + '<div class="stack">'
                + ui.card("Names ProofGate listens for", "<p>" + e(" | ".join(names)) + "</p>" + alias_form)
                + gcard
                + (ui.card("Other product-wide facts", ui.table(heads, proj_facts, "Product facts")) if proj_facts else "")
                + units_html
                + ui.card("Add a version (variant)", variant_form,
                          "Only needed when this product comes in versions with different prices or facts: car models (VXi, ZXi), "
                          "pack sizes (200 g, 500 g) or plans (Silver, Gold). One version only? You can skip this.")
                + "</div>")
    crumb = "Projects and Facts" if prop else "Products and Facts"
    return page(p["official_name"], body, u, "facts", [(crumb, "/admin/projects"), (p["official_name"], None)], request)


def product_facts_card(u, p):
    defs = GEN.list_defs(u["brand_id"])
    if not defs:
        return ui.card("Your own fact types", '<p class="muted">No fact types yet. Define what you sell on (discount, warranty, '
                       'fees, mileage, interest rate, delivery date...) once, then give each product its approved values.</p>'
                       '<a class="btn" href="/admin/fact-types">Define fact types</a>')
    def_opts = "".join(f'<option value="{d["id"]}">{e(d["label"])} ({e(GEN.TYPES[d["ftype"]])}'
                       f'{(", " + e(d["units"][0])) if d["units"] else ""})</option>' for d in defs)
    unit_opts = '<option value="">Whole product</option>' + "".join(
        f'<option value="{ut["id"]}">{e(ut["label"])}</option>' for ut in RE.unit_types(p["id"]))
    rows = []
    for d in defs:
        for f in RE._q("SELECT * FROM facts WHERE project_id=? AND key=? ORDER BY id", (p["id"], d["key"])):
            if not RE._is_current(f):
                continue
            ut = RE._q("SELECT label FROM unit_types WHERE id=?", (f["unit_type_id"],)) if f["unit_type_id"] else []
            rows.append([e(d["label"]), e(RE.fact_display(f)), e(ut[0]["label"] if ut else "Whole product"),
                         e(GEN.DIRECTIONS[d["direction"]]), f'{e(f["valid_from"] or "")} to {e(f["valid_to"] or "open")}',
                         f'<form class="u-inline" method="post" action="/admin/projects/{p["id"]}/fact/end">'
                         f'<input type="hidden" name="fact_id" value="{f["id"]}"><button class="btn secondary sm" type="submit">Withdraw</button></form>'])
    form = (f'<form method="post" action="/admin/projects/{p["id"]}/gfact" data-lock><div class="field-grid">'
            f'<div><label for="gd">Fact</label><select id="gd" name="def_id">{def_opts}</select></div>'
            f'<div><label for="gu">Applies to</label><select id="gu" name="unit_type_id">{unit_opts}</select></div>'
            f'<div><label for="gv">Approved value</label><input id="gv" name="value" required placeholder="30, 999, 22, 2027-03, yes"></div>'
            f'<div><label for="gt">Valid until (optional)</label><input id="gt" name="valid_to" type="date"></div>'
            f'<div><label for="gs">Source document</label><input id="gs" name="source" required placeholder="Where this value comes from"></div></div>'
            f'<button class="btn" type="submit">Save value</button> <a class="btn secondary" href="/admin/fact-types">Manage fact types</a></form>')
    return ui.card("Your own fact types", (ui.table(["Fact", "Approved", "Applies to", "Rule", "Valid", ""], rows, "Fact values")
                                          if rows else '<p class="muted">No approved values yet.</p>') + form,
                   "Claims about these are found in speech, captions, screen text and documents, and compared with these values.")


@app.post("/admin/projects/{pid}/gfact")
def project_gfact(request: Request, pid: int, def_id: int = Form(0), unit_type_id: str = Form(""), value: str = Form(""),
                  valid_to: str = Form(""), source: str = Form("")):
    u = admin_only(request)
    p = own_project(u, pid) if u else None
    if not p:
        return RedirectResponse("/admin/projects", 303)
    try:
        save_generic_fact(u, p, def_id, unit_type_id, value, valid_to, source)
    except ValueError as ex_:
        return admin_back(request, pid, err=str(ex_))
    return admin_back(request, pid, "Saved. Earlier approvals that relied on the old value have been flagged for re-check.")


def save_generic_fact(u, p, def_id, unit_type_id, value, valid_to, source, reason="Set by builder"):
    d = GEN.get_def_by_id(u["brand_id"], def_id)
    if not d:
        raise ValueError("Choose a fact type.")
    if not (source or "").strip():
        raise ValueError("Name the source document for this value.")
    ut_id = int(unit_type_id) if str(unit_type_id).isdigit() else None
    if ut_id and not RE._q("SELECT 1 FROM unit_types WHERE id=? AND project_id=?", (ut_id, p["id"])):
        raise ValueError("That variant does not belong to this product.")
    num, txt = GEN.parse_value(d["ftype"], value)
    if valid_to and valid_to < RE.today():
        raise ValueError("The end date is in the past.")
    unit = {"percent": "%", "money": "INR"}.get(d["ftype"], d["units"][0] if d["units"] else "")
    RE.set_fact(p["id"], d["key"], num, txt, ut_id, unit, source_id_for(u, source), None, valid_to or None, u["name"], reason)
    log(None, u["name"], "FACT_SET", f'{p["official_name"]}: {d["label"]} = {txt if txt is not None else f"{num:g}"}', u["brand_id"])
