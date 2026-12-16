"""Getting a company's facts in: spreadsheet import with row-by-row confirmation, and sample data.
"""
import sys
import json
import os
from fastapi import File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
import generic as GEN
import importer as IMP
import realestate as RE
import ui
import redteam as RT

from proofgate.routes.catalog import (  # noqa: F401
    admin_back,
    own_project,
    parse_fact_value,
    source_id_for,
)
from proofgate.routes.brand import (  # noqa: F401
    admin_only,
    parse_price,
)
from proofgate.core import (  # noqa: F401
    app,
    count_of,
    e,
    ex,
    load_reg,
    log,
    page,
    q,
)



# ============================================================ import and sample data
SAMPLE_GENERAL = {
    "products": [{"name": "Zippy Hatchback", "aliases": ["Zippy", "ज़िप्पी", "झिप्पी"],
                  "variants": [{"name": "LXi", "price": "6.2 lakh"}, {"name": "VXi", "price": "7.1 lakh"}]},
                 {"name": "Easy Car Loan", "aliases": ["car loan", "कार लोन"], "variants": []}],
    "fact_types": [{"label": "Discount", "ftype": "percent", "unit": "", "aliases": "off, सूट, सवलत, डिस्काउंट", "direction": "max"},
                   {"label": "Mileage", "ftype": "number", "unit": "kmpl, km/l, km per litre", "aliases": "average, मायलेज", "direction": "max"},
                   {"label": "Warranty", "ftype": "number", "unit": "years, year, yrs, वर्ष, साल", "aliases": "वॉरंटी", "direction": "max"},
                   {"label": "Free insurance", "ftype": "yes_no", "unit": "", "aliases": "insurance free, मोफत विमा", "direction": "exact"},
                   {"label": "Interest rate", "ftype": "percent", "unit": "", "aliases": "rate of interest, ब्याज दर, व्याजदर", "direction": "min"},
                   {"label": "Processing fee", "ftype": "money", "unit": "", "aliases": "processing charges, प्रोसेसिंग फी", "direction": "exact"},
                   {"label": "Loan tenure", "ftype": "number", "unit": "years, year, वर्ष, साल", "aliases": "tenure", "direction": "max"}],
    "values": [{"product": "Zippy Hatchback", "variant": "", "fact": "Discount", "value": "5", "valid_to": ""},
               {"product": "Zippy Hatchback", "variant": "", "fact": "Mileage", "value": "22", "valid_to": ""},
               {"product": "Zippy Hatchback", "variant": "", "fact": "Warranty", "value": "3", "valid_to": ""},
               {"product": "Zippy Hatchback", "variant": "", "fact": "Free insurance", "value": "no", "valid_to": ""},
               {"product": "Easy Car Loan", "variant": "", "fact": "Interest rate", "value": "8.75", "valid_to": ""},
               {"product": "Easy Car Loan", "variant": "", "fact": "Processing fee", "value": "999", "valid_to": ""},
               {"product": "Easy Car Loan", "variant": "", "fact": "Loan tenure", "value": "7", "valid_to": ""}],
}
SAMPLE_PROPERTY = {
    "products": [{"name": "Sample Residency", "aliases": ["Sample Residency Baner", "सॅम्पल रेसिडेन्सी"],
                  "variants": [{"name": "1 BHK", "price": "65 lakh"}, {"name": "2 BHK", "price": "95 lakh"}]}],
    "fact_types": [{"label": "Discount", "ftype": "percent", "unit": "", "aliases": "off, सूट, सवलत", "direction": "max"}],
    "values": [{"product": "Sample Residency", "variant": "", "fact": "Discount", "value": "2", "valid_to": ""}],
}


def apply_import(u, rows, source_title):
    """Save the ticked rows of a checked proposal. Returns a summary string."""
    prop_domain = load_reg(u).get("domain", "property") == "property"
    src = source_id_for(u, source_title)
    made = {"fact types": 0, "products": 0, "variants": 0, "values": 0}
    for r in rows:
        if r["kind"] == "fact_type":
            d = r["data"]
            GEN.add_def(u["brand_id"], d["label"], d["ftype"], d.get("unit", ""), d.get("aliases", ""), d.get("direction", "exact"))
            made["fact types"] += 1
    projects = {p["official_name"].lower(): p for p in RE.brand_projects(u["brand_id"], active_only=False)}

    def product(name, aliases=()):
        p = projects.get(name.lower())
        if not p:
            pid = RE.add_project(u["brand_id"], name, "", "", "", "", list(aliases), u["name"])
            p = RE.get_project(pid)
            projects[name.lower()] = p
            made["products"] += 1
            log(None, u["name"], "PROJECT_ADDED", name, u["brand_id"])
        else:
            have = {a.lower() for a in RE.names_of(p)}
            for a in aliases:
                if a.lower() not in have:
                    RE._ex("INSERT INTO project_aliases (project_id, alias) VALUES (?,?)", (p["id"], a))
        return p
    for r in rows:
        if r["kind"] == "product":
            product(r["data"]["name"], r["data"].get("aliases", []))
    for r in rows:
        if r["kind"] != "variant":
            continue
        v = r["data"]
        p = product(v["product"])
        ut = next((x for x in RE.unit_types(p["id"]) if x["label"].lower() == v["name"].lower()), None)
        if not ut:
            bhk = RE._bhk_in(v["name"]) if prop_domain else None
            uid = RE.add_unit_type(p["id"], "apartment" if bhk else "product", v["name"], int(bhk) if bhk else None)
            made["variants"] += 1
        else:
            uid = ut["id"]
        if v.get("price"):
            RE.set_fact(p["id"], "price", float(parse_price(v["price"])), None, uid, "INR", src, None, None, u["name"], "Imported")
    for r in rows:
        if r["kind"] != "value":
            continue
        v = r["data"]
        p = product(v["product"])
        d = GEN.get_def(u["brand_id"], v["fact"])
        if not d:
            continue
        uid = None
        if v.get("variant"):
            ut = next((x for x in RE.unit_types(p["id"]) if x["label"].lower() == v["variant"].lower()), None)
            uid = ut["id"] if ut else None
        num, txt = GEN.parse_value(d["ftype"], v["value"])
        unit = {"percent": "%", "money": "INR"}.get(d["ftype"], d["units"][0] if d["units"] else "")
        RE.set_fact(p["id"], d["key"], num, txt, uid, unit, src, None, GEN.parse_date(v.get("valid_to", "")) or None,
                    u["name"], "Imported")
        made["values"] += 1
    for r in rows:
        if r["kind"] != "prop_fact":
            continue
        v = r["data"]
        p = product(v["product"])
        if v["key"] == "rera_no":
            RE._ex("UPDATE projects SET rera_no=?, rera_level=? WHERE id=?",
                   (v["value"], "format" if RE.rera_format_ok(v["value"]) else "none", p["id"]))
            made["values"] += 1
            continue
        uid = None
        if v.get("variant"):
            ut = next((x for x in RE.unit_types(p["id"]) if x["label"].lower() == v["variant"].lower()), None)
            uid = ut["id"] if ut else None
        if v["key"] in IMP.UNIT_LEVEL and not uid:
            continue                       # the unit type row was not ticked, so there is nothing to attach this to
        num, txt = parse_fact_value(v["key"], v["value"])
        unit = "INR" if v["key"] == "booking_amount" else ("sq ft" if v["key"].endswith("sqft") else "")
        RE.set_fact(p["id"], v["key"], num, txt, uid if v["key"] in IMP.UNIT_LEVEL else None, unit, src, None, None,
                    u["name"], "Imported")
        made["values"] += 1
    return ", ".join(f"{n} {k}" for k, n in made.items() if n) or "nothing new"


@app.get("/admin/import", response_class=HTMLResponse)
def import_page(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    domain = "property" if load_reg(u).get("domain", "property") == "property" else "general"
    thing = "project" if domain == "property" else "product"
    sheet = (f'<ol><li><a class="btn secondary sm" href="/admin/import/template">Download the template (.xlsx)</a></li>'
             f'<li>Fill one row per {thing} (or per variant). The columns are explained below.</li><li>Upload it here.</li></ol>'
             f'<form method="post" action="/admin/import/sheet" enctype="multipart/form-data" data-lock>'
             f'<input type="file" name="file" accept=".xlsx" required> <button class="btn" type="submit">Read spreadsheet</button></form>')
    guide_rows = [[f'<b>{e(c)}</b>', e(IMP.COLUMN_HELP.get(c, ("", ""))[0]), f'<span class="mono">{e(IMP.COLUMN_HELP.get(c, ("", ""))[1])}</span>']
                  for c in IMP.COLUMNS[domain]]
    guide = (ui.table(["Column", "What to write", "Example"], guide_rows, "Template columns")
             + f'<h3 class="sec-title">Rules</h3><ul class="muted u-indent">'
             f'<li>Leave a cell empty if it does not apply. Empty cells are skipped, never saved as zero.</li>'
             f'<li>For a {thing} with variants, write one row per variant and repeat the {thing} name.</li>'
             + (f'<li>Fill once-per-project columns (other names, booking amount, possession, RERA) on any one of its rows.</li>'
                if domain == "property" else f'<li>Fill "Other names" once per product, on any one of its rows.</li>') +
             f'<li>A value written on a variant row applies to that variant only. For a value that applies to the whole '
             f'{thing}, add a row with the variant column empty, or repeat the value on every row.</li>'
             f'<li>Dates can be 2027-03-15, 15 March 2027 or March 2027.</li></ul>'
             f'<h3 class="sec-title">Add your own columns</h3><p class="muted">Anything else your content talks about can be a new '
             f'column. Put the unit in brackets and ProofGate works out the type from it and from the values:</p>'
             + ui.table(["Column you add", "ProofGate treats it as", "Rule"], [
                 ["Mileage (kmpl)", "A number in kmpl", "Must not be more than this"],
                 ["Interest rate (%)", "A percentage", "Must not be less than this"],
                 ["Processing fee (₹)", "Money", "Must be exactly this"],
                 ["Free insurance", "Yes or no (when the values are yes / no)", "Must match"],
                 ["Colour options", "Text", "One of the written values must be used"]], "Own columns")
             + '<p class="hint">You can change the type and rule of any column later on the Fact types page.</p>')
    body_extra = ui.card("How to fill the spreadsheet", guide)
    ai_on = bool(os.environ.get("GROQ_API_KEY"))
    bro = (f'<p class="muted">PDF, Word, text or a photo of a price list. The AI proposes products and facts; every number '
           f'is checked against the document, and you confirm row by row.</p>'
           + ('' if ai_on else ui.alert("AI is not set up on this server, so brochure import is off. Use the spreadsheet.", "warn"))
           + f'<form method="post" action="/admin/import/brochure" enctype="multipart/form-data" data-lock>'
           f'<input type="file" name="file" accept=".pdf,.docx,.txt,.png,.jpg,.jpeg" required {"" if ai_on else "disabled"}> '
           f'<button class="btn" type="submit" {"" if ai_on else "disabled"}>Read brochure</button></form>')
    body = (ui.page_header("Import products and facts", "Nothing is saved until you check the rows and confirm.",
                           '<a class="btn secondary" href="/admin/projects">Products and facts</a>')
            + '<div class="stack"><div class="cols-2">' + ui.card("Spreadsheet (no AI)", sheet) + ui.card("Brochure or price list (AI)", bro)
            + "</div>" + body_extra + "</div>")
    return page("Import", body, u, "facts", [("Products and Facts", "/admin/projects"), ("Import", None)], request)


@app.get("/admin/import/template")
def import_template(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    domain = "property" if load_reg(u).get("domain", "property") == "property" else "general"
    name = "proofgate-projects-template.xlsx" if domain == "property" else "proofgate-products-template.xlsx"
    return Response(IMP.template_xlsx(domain), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _read_small(up, limit_mb=10):
    data = up.file.read(limit_mb * 1024 * 1024 + 1)
    if len(data) > limit_mb * 1024 * 1024:
        raise ValueError(f"The file is larger than {limit_mb} MB.")
    return data


@app.post("/admin/import/sheet")
def import_sheet(request: Request, file: UploadFile = File(...)):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    try:
        if not (file.filename or "").lower().endswith(".xlsx"):
            raise ValueError("Upload the filled template as an .xlsx file.")
        prop = IMP.parse_xlsx(_read_small(file))
    except ValueError as ex_:
        request.session["flash"] = str(ex_)
        return RedirectResponse("/admin/import", 303)
    rows = IMP.check(prop, None, parse_price, GEN.list_defs(u["brand_id"]), parse_fact_value)
    iid = IMP.save(u["brand_id"], "spreadsheet", file.filename or "Spreadsheet", {"rows": rows}, u["name"])
    return RedirectResponse(f"/admin/import/{iid}", 303)


@app.post("/admin/import/brochure")
def import_brochure(request: Request, file: UploadFile = File(...)):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    try:
        text = IMP.extract_text(file.filename, _read_small(file))
        if len(text.strip()) < 20:
            raise ValueError("Almost no text was found in this file.")
        prop = IMP.ai_propose(text)
    except ValueError as ex_:
        request.session["flash"] = str(ex_)
        return RedirectResponse("/admin/import", 303)
    except Exception as ex_:
        request.session["flash"] = (str(ex_) if "AI is not set up" in str(ex_)
                                    else "The AI could not read this document. Try again, or use the spreadsheet.")
        return RedirectResponse("/admin/import", 303)
    rows = IMP.check(prop, text, parse_price, GEN.list_defs(u["brand_id"]), parse_fact_value)
    iid = IMP.save(u["brand_id"], "brochure", file.filename or "Brochure", {"rows": rows}, u["name"])
    return RedirectResponse(f"/admin/import/{iid}", 303)


@app.get("/admin/import/{iid}", response_class=HTMLResponse)
def import_preview(request: Request, iid: int):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    meta, data = IMP.load(u["brand_id"], iid)
    if not meta:
        return RedirectResponse("/admin/import", 303)
    rows = data["rows"]
    kind_label = {"fact_type": "Fact type", "product": "Product", "variant": "Variant and price", "value": "Approved value",
                  "prop_fact": "Property fact"}
    trs = []
    for r in rows:
        box = (f'<input type="checkbox" name="row" value="{r["id"]}" {"checked" if r["ok"] else ""} '
               f'{"" if r["ok"] or "not found in the document" in r["problem"] else "disabled"} aria-label="Include">')
        trs.append([box, e(kind_label[r["kind"]]), e(r["text"]),
                    ui.badge("Ready", "ok", "check") if r["ok"] else f'{ui.badge("Check", "warn", "alert")} <span class="muted">{e(r["problem"])}</span>'])
    done = meta["applied_at"]
    by = "the AI read the document" if meta["kind"] == "brochure" else "read from your spreadsheet"
    form = (f'<form method="post" action="/admin/import/{iid}/apply" data-lock>'
            + ui.table(["", "What", "Row", "Check"], trs, "Proposed rows")
            + f'<div class="field-grid u-mt12"><div><label for="st">Source document name</label>'
            f'<input id="st" name="source" required value="{e(meta["title"])}"></div></div>'
            f'<p class="hint">Rows marked Check are unticked. Values the AI proposed that are not in the document are unticked: tick them '
            f'only if you know they are right. Rows with errors cannot be imported; fix them in the file and upload again.</p>'
            f'<button class="btn" type="submit" {"disabled" if done else ""}>Confirm and save ticked rows</button></form>')
    body = (ui.page_header("Check before saving", f"{len(rows)} rows {by}. Untick anything that is wrong.",
                           '<a class="btn secondary" href="/admin/import">Back</a>')
            + '<div class="stack">' + (ui.alert(f"Already saved on {e(done)}.", "ok") if done else "")
            + ui.card("Proposed products and facts", form) + "</div>")
    return page("Check import", body, u, "facts", [("Products and Facts", "/admin/projects"), ("Import", "/admin/import"), ("Check", None)], request)


@app.post("/admin/import/{iid}/apply")
async def import_apply(request: Request, iid: int):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    meta, data = IMP.load(u["brand_id"], iid)
    if not meta or meta["applied_at"]:
        return RedirectResponse("/admin/import", 303)
    form = await request.form()
    pick = {int(x) for x in form.getlist("row") if str(x).isdigit()}
    rows = [r for r in data["rows"] if r["id"] in pick and (r["ok"] or "not found in the document" in r["problem"])]
    source = (form.get("source") or meta["title"]).strip()[:200]
    if not rows:
        request.session["flash"] = "Nothing was ticked, so nothing was saved."
        return RedirectResponse(f"/admin/import/{iid}", 303)
    try:
        summary = apply_import(u, rows, source)
    except ValueError as ex_:
        request.session["flash"] = f"Import stopped: {ex_}"
        return RedirectResponse(f"/admin/import/{iid}", 303)
    IMP.mark_applied(iid)
    log(None, u["name"], "IMPORT_APPLIED", f"{meta['kind']} {meta['title']}: {summary}", u["brand_id"])
    RT.start(sys.modules["main"], u["brand_id"], "ProofGate red team (after import)")   # first report, no clicks
    request.session["flash"] = f"Saved: {summary}."
    return RedirectResponse("/admin/projects", 303)


@app.post("/admin/sample")
def load_sample(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    sample = SAMPLE_PROPERTY if load_reg(u).get("domain", "property") == "property" else SAMPLE_GENERAL
    rows = IMP.check(json.loads(json.dumps(sample)), None, parse_price, GEN.list_defs(u["brand_id"]))
    summary = apply_import(u, [r for r in rows if r["ok"]], "ProofGate sample data (not real)")
    log(None, u["name"], "SAMPLE_LOADED", summary, u["brand_id"])
    RT.start(sys.modules["main"], u["brand_id"], "ProofGate red team (after import)")
    request.session["flash"] = f"Sample data loaded: {summary}. It is marked as sample data; remove it before real use."
    return RedirectResponse("/admin/projects", 303)


@app.get("/admin/fact-types", response_class=HTMLResponse)
def fact_types_page(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    rows = [[f'<b>{e(d["label"])}</b>', e(GEN.TYPES[d["ftype"]]), e(", ".join(d["units"]) or "-"),
             e(", ".join(d["aliases"]) or "-"), e(GEN.DIRECTIONS[d["direction"]]),
             f'<form class="u-inline" method="post" action="/admin/fact-types/remove"><input type="hidden" name="def_id" value="{d["id"]}">'
             f'<button class="btn secondary sm" type="submit">Remove</button></form>'] for d in GEN.list_defs(u["brand_id"])]
    t_opts = "".join(f'<option value="{k}">{e(v)}</option>' for k, v in GEN.TYPES.items())
    d_opts = "".join(f'<option value="{k}">{e(v)}</option>' for k, v in GEN.DIRECTIONS.items())
    form = (f'<form method="post" action="/admin/fact-types" data-lock><div class="field-grid">'
            f'<div><label for="dl">Name</label><input id="dl" name="label" required maxlength="60" placeholder="Discount, Mileage, Processing fee"></div>'
            f'<div><label for="dt">Type of value</label><select id="dt" name="ftype">{t_opts}</select></div>'
            f'<div><label for="du">Unit (numbers only)</label><input id="du" name="unit" placeholder="kmpl, km/l  or  years, yrs"></div>'
            f'<div><label for="da">Other words people use</label><input id="da" name="aliases" placeholder="off, सूट, सवलत"></div>'
            f'<div><label for="dd">Rule</label><select id="dd" name="direction">{d_opts}</select></div></div>'
            f'<p class="hint">Separate several spellings with commas. "Must not be more than this" suits discounts, mileage and '
            f'warranties. "Must not be less than this" suits interest rates and delivery dates.</p>'
            f'<button class="btn" type="submit">{ui.icon("plus", 16)}Save fact type</button></form>')
    body = (ui.page_header("Fact types", "What your content makes claims about. Define each once; give each product its values.",
                           '<a class="btn secondary" href="/admin/projects">Products and facts</a>')
            + '<div class="stack">' + ui.card("Your fact types", ui.table(["Name", "Type", "Unit", "Other words", "Rule", ""], rows, "Fact types")
                                              if rows else ui.empty("No fact types yet", "Add one below, or import a spreadsheet or brochure."))
            + ui.card("Add or change a fact type", form) + "</div>")
    return page("Fact types", body, u, "facts", [("Products and Facts", "/admin/projects"), ("Fact types", None)], request)


@app.post("/admin/fact-types")
def fact_types_save(request: Request, label: str = Form(""), ftype: str = Form(""), unit: str = Form(""),
                    aliases: str = Form(""), direction: str = Form("exact")):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    try:
        GEN.add_def(u["brand_id"], label, ftype, unit, aliases, direction)
        log(None, u["name"], "FACT_TYPE_SET", f"{label.strip()} ({ftype})", u["brand_id"])
        request.session["flash"] = f"Saved {label.strip()}."
    except ValueError as ex_:
        request.session["flash"] = str(ex_)
    return RedirectResponse("/admin/fact-types", 303)


@app.post("/admin/fact-types/remove")
def fact_types_remove(request: Request, def_id: int = Form(0)):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    d = GEN.get_def_by_id(u["brand_id"], def_id)
    if d:
        GEN.remove_def(u["brand_id"], def_id)
        log(None, u["name"], "FACT_TYPE_REMOVED", d["label"], u["brand_id"])
        request.session["flash"] = f"Removed {d['label']}. Its stored values are kept but no longer checked."
    return RedirectResponse("/admin/fact-types", 303)


def _save_fact(u, p, key, unit_type_id, value, source, reason, valid_from, valid_to):
    num, txt = parse_fact_value(key, value)
    if unit_type_id:
        ut = RE._q("SELECT * FROM unit_types WHERE id=? AND project_id=?", (unit_type_id, p["id"]))
        if not ut:
            raise ValueError("That property type does not belong to this project.")
        if key in ("possession", "ready_to_move", "booking_amount") or key.startswith("offer:"):
            unit_type_id = None
        elif key not in RE.CATEGORIES[ut[0]["category"]][1] and key != "price":
            raise ValueError("That fact does not apply to this property category.")
    elif key in RE.NUMERIC_FIELDS or key == "price":
        raise ValueError("Choose the property type this applies to.")
    if valid_from and valid_to and valid_to < valid_from:
        raise ValueError("The end date is before the start date.")
    sid_ = source_id_for(u, source)
    unit = "INR" if key in ("price", "booking_amount") else ("sq ft" if key.endswith("sqft") else "")
    fid, old = RE.set_fact(p["id"], key, num, txt, unit_type_id, unit, sid_, valid_from or None, valid_to or None,
                           u["name"], reason)
    log(None, u["name"], "FACT_SET", f'{p["official_name"]}: {RE.FACT_LABEL.get(key, key)} = {txt if txt else num}'
        + (f" (replaced {len(old)} earlier value)" if old else ""), u["brand_id"])
    return fid


@app.post("/admin/projects/{pid}/unit")
async def project_unit(request: Request, pid: int):
    u = admin_only(request)
    p = own_project(u, pid) if u else None
    if not p:
        return RedirectResponse("/admin/projects", 303)
    f = await request.form()
    cat, label = f.get("category", ""), (f.get("label", "") or "").strip()
    try:
        if cat not in RE.CATEGORIES or not label:
            raise ValueError("Choose a category and give the property type a name.")
        allowed = RE.CATEGORIES[cat][1]
        bhk = None
        if "bhk" in allowed and (f.get("bhk") or "").strip():
            try:
                bhk = int(float(f.get("bhk")))
            except ValueError:
                raise ValueError("BHK must be a number.")
        if cat == "product" and (f.get("price") or "").strip() and not (f.get("source") or "").strip():
            raise ValueError("Name the source document for the price.")
        uid = RE.add_unit_type(pid, cat, label, bhk)
        if cat != "product" or (f.get("price") or "").strip():
            _save_fact(u, p, "price", uid, f.get("price", ""), f.get("source", ""), "Added with property type", "", "")
        for k in allowed:
            if k in ("bhk",) or not (f.get(k) or "").strip():
                continue
            if k in RE.NUMERIC_FIELDS:
                _save_fact(u, p, k, uid, f.get(k), f.get("source", ""), "Added with property type", "", "")
            else:
                num, txt = None, f.get(k).strip()[:100]
                RE.set_fact(pid, k, num, txt, uid, "", source_id_for(u, f.get("source", "")), None, None, u["name"], "Added with property type")
        log(None, u["name"], "UNIT_ADDED", f'{p["official_name"]}: {label} ({cat})', u["brand_id"])
        return admin_back(request, pid, f"Added {label}.")
    except ValueError as ex_:
        return admin_back(request, pid, err=str(ex_))


@app.post("/admin/projects/{pid}/fact")
def project_fact(request: Request, pid: int, key: str = Form(""), unit_type_id: str = Form(""), value: str = Form(""),
                 source: str = Form(""), reason: str = Form(""), valid_from: str = Form(""), valid_to: str = Form("")):
    u = admin_only(request)
    p = own_project(u, pid) if u else None
    if not p:
        return RedirectResponse("/admin/projects", 303)
    if not key or not source.strip():
        return admin_back(request, pid, err="Choose a fact and name the source document.")
    if key.startswith("offer:") and not valid_to:
        return admin_back(request, pid, err="Offers need an end date, so that expired offers are never treated as current.")
    try:
        _save_fact(u, p, key, int(unit_type_id) if unit_type_id.isdigit() else None, value, source, reason, valid_from, valid_to)
    except ValueError as ex_:
        return admin_back(request, pid, err=str(ex_))
    return admin_back(request, pid, "Saved. Earlier approvals that relied on the old value have been flagged for re-check.")


@app.post("/admin/projects/{pid}/fact/end")
def project_fact_end(request: Request, pid: int, fact_id: int = Form(0)):
    u = admin_only(request)
    p = own_project(u, pid) if u else None
    if not p:
        return RedirectResponse("/admin/projects", 303)
    f = RE._q("SELECT * FROM facts WHERE id=? AND project_id=?", (fact_id, pid))
    if f:
        RE.end_fact(fact_id, u["name"])
        log(None, u["name"], "FACT_ENDED", f'{p["official_name"]}: {RE.FACT_LABEL.get(f[0]["key"], f[0]["key"])}', u["brand_id"])
    return admin_back(request, pid, "Fact withdrawn. It is no longer treated as current.")


@app.post("/admin/projects/{pid}/landmark")
def project_landmark(request: Request, pid: int, place: str = Form(""), minutes: str = Form(""), how: str = Form(""),
                     source: str = Form("")):
    u = admin_only(request)
    p = own_project(u, pid) if u else None
    if not p:
        return RedirectResponse("/admin/projects", 303)
    try:
        if not place.strip() or not source.strip():
            raise ValueError("Enter the place and the source document.")
        num, _ = parse_fact_value("landmark:x", minutes)
        RE.set_fact(pid, "landmark:" + place.strip().lower()[:60], num, None, None, (how.strip() or "min")[:30],
                    source_id_for(u, source), None, None, u["name"], "Travel time")
        log(None, u["name"], "FACT_SET", f'{p["official_name"]}: {place.strip()} {num:g} min', u["brand_id"])
    except ValueError as ex_:
        return admin_back(request, pid, err=str(ex_))
    return admin_back(request, pid, "Saved.")


@app.post("/admin/projects/{pid}/alias")
def project_alias(request: Request, pid: int, alias: str = Form("")):
    u = admin_only(request)
    p = own_project(u, pid) if u else None
    if not p:
        return RedirectResponse("/admin/projects", 303)
    if alias.strip():
        ex("INSERT INTO project_aliases (project_id, alias) VALUES (?,?)", (pid, alias.strip()[:80]))
        log(None, u["name"], "PROJECT_EDITED", f'{p["official_name"]}: added name "{alias.strip()}"', u["brand_id"])
    return admin_back(request, pid, "Name added.")


@app.post("/admin/projects/{pid}/rera")
def project_rera(request: Request, pid: int, rera_no: str = Form(""), source: str = Form("")):
    u = admin_only(request)
    p = own_project(u, pid) if u else None
    if not p:
        return RedirectResponse("/admin/projects", 303)
    rera_no = rera_no.strip().upper()
    if rera_no and not RE.rera_format_ok(rera_no):
        return admin_back(request, pid, err="A RERA number looks like P followed by 11 digits.")
    level = "none" if not rera_no else "format"
    ex("UPDATE projects SET rera_no=?, rera_level=?, rera_source=NULL, rera_checked_at=NULL, rera_checked_by=NULL WHERE id=?",
       (rera_no, level, pid))
    if rera_no and source.strip():
        ex("UPDATE projects SET rera_level='authoritative', rera_source=?, rera_checked_at=?, rera_checked_by=? WHERE id=?",
           (source.strip()[:120], RE.today(), u["name"], pid))
        log(None, u["name"], "RERA_RECORDED", f'{p["official_name"]}: {rera_no} confirmed against {source.strip()}', u["brand_id"])
    else:
        log(None, u["name"], "PROJECT_EDITED", f'{p["official_name"]}: RERA number {rera_no or "removed"}', u["brand_id"])
    return admin_back(request, pid, "RERA details saved.")


@app.get("/admin/access", response_class=HTMLResponse)
def access_page(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    users = q("""SELECT us.id, us.name FROM users us JOIN memberships m ON m.user_id=us.id
                 WHERE m.brand_id=? ORDER BY us.name""", (u["brand_id"],))
    projs = RE.brand_projects(u["brand_id"])
    rows = []
    for us in users:
        gs = [g for g in q("SELECT * FROM grants WHERE user_id=? AND brand_id=? ORDER BY id", (us["id"], u["brand_id"])) if RE._grant_active(g)]
        items = ""
        for g in gs:
            pr = RE.get_project(g["project_id"])
            exp = f' <span class="muted">until {e(g["expires"])}</span>' if g["expires"] else ""
            items += (f'<form method="post" action="/admin/access/revoke" class="revoke-form">'
                      f'<input type="hidden" name="grant_id" value="{g["id"]}">{ui.badge(pr["official_name"] if pr else "?", "info")}{exp} '
                      f'<button class="btn secondary sm" type="submit" aria-label="Remove access to {e(pr["official_name"] if pr else "")}">Remove</button></form>')
        rows.append([e(us["name"]), items or '<span class="muted">No project access</span>'])
    boxes = "".join(f'<label class="check"><input type="checkbox" name="project_id" value="{p["id"]}"> {e(p["official_name"])}'
                    f'{" (" + e(p["city"]) + ")" if p["city"] else ""}</label>' for p in projs)
    uopts = "".join(f'<option value="{us["id"]}">{e(us["name"])}</option>' for us in users)
    form = (f'<form method="post" action="/admin/access/grant" data-lock><label for="gu">Partner or freelancer</label>'
            f'<select id="gu" name="user_id">{uopts}</select><p></p><b>Projects</b><div>{boxes}</div><p></p>'
            f'<label for="gx">Access ends on (optional)</label><input id="gx" type="date" name="expires">'
            f'<p class="hint">Tick as many projects as needed. A city or company link does not grant every project, only the ticked ones.</p>'
            f'<button class="btn" type="submit">Grant access</button></form>')
    body = (ui.page_header("Project Access", "Who may submit content for which project. Nobody needs a per-video assignment.")
            + '<div class="stack">' + ui.card("Current access", ui.table(["Person", "Projects"], rows, "Access") if rows else ui.empty("No partners linked"))
            + ui.card("Grant access", form) + "</div>")
    return page("Project Access", body, u, "access", [("Project Access", None)], request)


@app.post("/admin/access/grant")
async def access_grant(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    f = await request.form()
    uid = f.get("user_id", "")
    if not str(uid).isdigit() or not q("SELECT 1 FROM memberships WHERE user_id=? AND brand_id=?", (int(uid), u["brand_id"])):
        request.session["flash"] = "That person is not linked to your company."
        return RedirectResponse("/admin/access", 303)
    n = 0
    for pid in f.getlist("project_id"):
        if str(pid).isdigit() and own_project(u, int(pid)):
            RE.grant(int(uid), u["brand_id"], int(pid), u["name"], (f.get("expires") or None))
            log(None, u["name"], "ACCESS_GRANTED", f"user {uid} -> {RE.get_project(int(pid))['official_name']}", u["brand_id"])
            n += 1
    request.session["flash"] = f"Access granted for {count_of(n, 'project')}." if n else "Tick at least one project."
    return RedirectResponse("/admin/access", 303)


@app.post("/admin/access/revoke")
def access_revoke(request: Request, grant_id: int = Form(0)):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    if RE.revoke(grant_id, u["brand_id"], u["name"]):
        log(None, u["name"], "ACCESS_REVOKED", f"grant {grant_id}", u["brand_id"])
        request.session["flash"] = "Access removed. It takes effect immediately."
    return RedirectResponse("/admin/access", 303)
