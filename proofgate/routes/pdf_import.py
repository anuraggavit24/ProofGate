"""Reading brand rules and projects out of a brand guide or brochure PDF, for a person to confirm.
"""
import json
import re
from fastapi import File, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
import realestate as RE
import ui
from engine import fmt_money

from proofgate.routes.setup import (  # noqa: F401
    _save_fact,
)
from proofgate.routes.brand import (  # noqa: F401
    admin_only,
    parse_price,
    save_reg,
)
from proofgate.core import (  # noqa: F401
    app,
    e,
    ex,
    load_reg,
    log,
    page,
)
from proofgate.routes.catalog import (  # noqa: F401
    parse_fact_value,
)


    


# ============================================================ import brand rules and projects from a PDF (builder)
GUIDE_HEADINGS = {
    "banned_phrases": ("banned phrases", "banned phrase", "banned words", "banned claims", "prohibited phrases",
                       "prohibited claims", "restricted phrases", "do not say", "never say", "phrases to avoid"),
    "confidential": ("confidential", "confidential terms", "confidential information", "internal terms",
                     "never disclose", "do not disclose"),
    "allowed_contacts": ("approved contacts", "approved contact numbers", "approved contact", "authorised contacts",
                         "authorized contacts", "contact numbers", "official contacts"),
    "glossary": ("glossary", "speech glossary", "project names", "key terms", "brand terms"),
}
GUIDE_LABEL = {"banned_phrases": "Banned phrases", "confidential": "Confidential terms",
               "allowed_contacts": "Approved contact numbers", "glossary": "Speech glossary"}
_BULLET = re.compile(r"^\s*(?:[•●▪‣\*\-–—]|\(?\d{1,2}[.)])\s+")

# project lines: "Project: Name", then "City: Pune", then one line per property type
PROJECT_KEYS = {
    "city": ("city",),
    "locality": ("locality", "area", "location", "micro market"),
    "rera": ("rera", "rera number", "rera no", "rera registration"),
    "possession": ("possession", "possession date"),
    "ready": ("ready to move", "ready to move in"),
    "booking": ("booking amount", "token amount"),
    "short": ("short name",),
    "aliases": ("other names", "aliases", "also called", "hindi name", "marathi name"),
}
_PROJ_START = re.compile(r"^(?:project|project name)\s*[:\-–]\s*(.+)$", re.I)
_KV = re.compile(r"^([A-Za-z ]{3,30}?)\s*[:\-–]\s*(.+)$")
_UNIT = re.compile(r"^(.{2,50}?)\s*[:\-–]\s*(.*\bprice\b.*)$", re.I)


def pdf_text(data, filename):
    """Plain text of a PDF or TXT. Scanned PDFs have no text layer and are refused clearly."""
    if filename.lower().endswith(".txt"):
        return data.decode("utf-8", "ignore")
    from pypdf import PdfReader
    import io as _io
    r = PdfReader(_io.BytesIO(data))
    if r.is_encrypted:
        raise ValueError("This PDF is password protected. Remove the password and upload it again.")
    if len(r.pages) > 40:
        raise ValueError("This PDF has more than 40 pages. Upload only the brand guidelines section.")
    text = "\n".join((p.extract_text() or "") for p in r.pages)
    if len(text.strip()) < 20:
        raise ValueError("No readable text was found. This looks like a scanned image, which is not supported yet. "
                         "Upload a PDF exported from a document, or a .txt file.")
    return text


def _heading_key(line):
    """Returns (rule key, inline text after the colon) when the line is a known rules heading."""
    base = re.sub(r"\s+", " ", _BULLET.sub("", line)).strip()
    t = base.strip(":").strip().lower()
    for k, names in GUIDE_HEADINGS.items():
        if t in names:
            return k, ""
    m = re.match(r"^([A-Za-z ]{3,30})\s*:\s*(.+)$", base)
    if m:
        head = m.group(1).strip().lower()
        for k, names in GUIDE_HEADINGS.items():
            if head in names:
                return k, m.group(2)
    return None, ""


def _clean_item(key, s):
    s = re.sub(r"[\x00-\x1f]", " ", s or "")
    s = re.sub(r"\s+", " ", s).strip().strip(".;,").strip()
    if len(s) < 2 or len(s) > 80 or re.match(r"(?i)^page \d+", s):
        return None
    if key == "allowed_contacts":
        compact = re.sub(r"(?<=\d)[\s-](?=\d)", "", s)
        ph = re.search(r"(?<!\d)(?:\+?91)?([6-9]\d{9})(?!\d)", compact)
        if ph:
            return ph.group(1)
        em = re.search(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", s)
        return em.group(0).lower() if em else None
    return s


def _category_of(label):
    t = label.lower()
    if "penthouse" in t:
        return "penthouse"
    if re.search(r"row[\s-]?house", t):
        return "row_house"
    if "villa" in t:
        return "villa"
    if "bungalow" in t:
        return "bungalow"
    if "plot" in t:
        return "plot"
    if re.search(r"apartment|flat|\bbhk\b|\brk\b", t):
        return "apartment"
    return None


def _project_key(line):
    m = _KV.match(line)
    if not m:
        return None, ""
    head = re.sub(r"\s+", " ", m.group(1)).strip().lower()
    for k, names in PROJECT_KEYS.items():
        if head in names:
            return k, m.group(2).strip()
    return None, ""


def _unit_line(line):
    """'2 BHK Apartment: Price 1.3 Cr; Carpet 720 sq ft; Bathrooms 2' -> (unit dict, skipped pieces), or None."""
    m = _UNIT.match(line)
    if not m:
        return None
    label = re.sub(r"\s+", " ", m.group(1)).strip()
    cat = _category_of(label)
    if not cat:
        return None
    bm = re.search(r"(\d)\s*bhk", label, re.I)
    unit = {"label": label[:80], "category": cat, "bhk": int(bm.group(1)) if bm else None}
    skipped = []
    for piece in re.split(r"[;|]", m.group(2)):
        p = piece.strip().strip(".")
        if not p:
            continue
        low = p.lower()
        mm = re.match(r"^price\s*[:\-]?\s*(.+)$", low)
        if mm:
            unit["price"] = p[mm.start(1):][:40]
            continue
        got = False
        for key, pat in (("carpet_sqft", r"^carpet(?:\s+area)?\s*[:\-]?\s*([\d,\.]+)"),
                         ("builtup_sqft", r"^built[\s-]?up(?:\s+area)?\s*[:\-]?\s*([\d,\.]+)"),
                         ("plot_sqft", r"^plot(?:\s+area)?\s*[:\-]?\s*([\d,\.]+)"),
                         ("bathrooms", r"^(?:bathrooms?|baths?)\s*[:\-]?\s*(\d+)"),
                         ("bathrooms", r"^(\d+)\s*(?:bathrooms?|baths?)\b"),
                         ("balconies", r"^(?:balconies|balcony)\s*[:\-]?\s*(\d+)"),
                         ("balconies", r"^(\d+)\s*(?:balconies|balcony)\b"),
                         ("parking", r"^parking(?:\s+spaces?)?\s*[:\-]?\s*(\d+)"),
                         ("parking", r"^(\d+)\s*parking\b")):
            mm = re.match(pat, low)
            if mm:
                unit[key] = mm.group(1).replace(",", "")
                got = True
                break
        if got:
            continue
        for key, pat in (("facing", r"^facing\s*[:\-]?\s*(.+)$"), ("floor_range", r"^floors?(?:\s+range)?\s*[:\-]?\s*(.+)$"),
                         ("dimensions", r"^dimensions?\s*[:\-]?\s*(.+)$"),
                         ("permitted_use", r"^(?:permitted\s+use|use)\s*[:\-]?\s*(.+)$")):
            mm = re.match(pat, low)
            if mm:
                unit[key] = p[mm.start(1):][:60]
                got = True
                break
        if not got:
            skipped.append(p[:60])
    if "price" not in unit:
        return None
    return unit, skipped


def _poss_norm(raw):
    raw = (raw or "").strip()
    m = re.fullmatch(r"(20\d\d)-(0[1-9]|1[0-2])", raw)
    if m:
        return raw
    if re.search(r"[A-Za-z]{3}[a-z]*\s+20\d\d", raw):
        return RE._parse_poss(raw)
    return None


def _is_project_line(line):
    return bool(_PROJ_START.match(line) or _project_key(line)[0] or _unit_line(line))


def parse_guide(text):
    """Reads a brand guide made of plain headings (rules) and 'Project:' blocks (projects, prices, areas).
    No guessing: only recognised lines are taken, unrecognised lines inside a project are listed, and the
    builder confirms everything before it is saved."""
    out = {k: [] for k in GUIDE_HEADINGS}
    projects = []
    curp = None

    def add(key, raw):
        v = _clean_item(key, raw)
        if v and v.lower() not in [x.lower() for x in out[key]] and len(out[key]) < 100:
            out[key].append(v)

    cur = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        pm = _PROJ_START.match(line)
        if pm:
            curp = {"name": re.sub(r"\s+", " ", pm.group(1)).strip()[:120], "short": "", "city": "", "locality": "",
                    "rera": "", "possession": "", "ready": "", "booking": "", "aliases": [], "units": [],
                    "skipped": [], "notes": []}
            if len(projects) < 20:
                projects.append(curp)
            cur = None
            continue
        key, inline = _heading_key(line)
        if key:
            cur, curp = key, None
            for part in re.split(r"[;,]", inline):
                add(cur, part)
            continue
        if curp is not None:
            pk, val = _project_key(line)
            if pk:
                if pk == "aliases":
                    curp["aliases"] += [a.strip()[:80] for a in re.split(r"[;,]", val) if a.strip()]
                elif pk == "possession":
                    norm = _poss_norm(val)
                    if norm:
                        curp["possession"] = norm
                    else:
                        curp["notes"].append(f'Possession "{val[:40]}" needs a month and year, for example December 2028.')
                elif pk == "ready":
                    v = val.strip().lower()
                    if v in ("yes", "no"):
                        curp["ready"] = v
                    else:
                        curp["notes"].append(f'Ready to move "{val[:20]}" must be yes or no.')
                else:
                    curp[pk] = val.strip()[:120]
                continue
            ul = _unit_line(line)
            if ul:
                unit, sk = ul
                curp["units"].append(unit)
                curp["skipped"] += [f'{unit["label"]}: {s}' for s in sk]
                continue
        unknown_heading = (line.endswith(":") and len(line) <= 60) or (line.isupper() and len(line) > 3)
        if unknown_heading:
            cur, curp = None, None
            continue
        if curp is not None:
            if len(curp["skipped"]) < 8:
                curp["skipped"].append(line[:90])
            continue
        if _is_project_line(line):
            continue
        if cur and (_BULLET.match(line) or len(line) <= 80):
            for part in _BULLET.sub("", line).split(";"):
                add(cur, part)
    out["projects"] = projects
    return out


def _s(v, n=120):
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f]", " ", v)).strip()[:n] if isinstance(v, str) else ""


def _norm_projects(raw):
    """Rebuilds the project list from posted JSON, keeping only known text fields."""
    out = []
    for p in (raw if isinstance(raw, list) else [])[:20]:
        if not isinstance(p, dict) or not _s(p.get("name")):
            continue
        pr = {k: _s(p.get(k)) for k in ("name", "short", "city", "locality", "rera", "possession", "ready", "booking")}
        pr["aliases"] = [_s(a, 80) for a in (p.get("aliases") or [])[:20] if _s(a, 80)] if isinstance(p.get("aliases"), list) else []
        pr["units"] = []
        for un in (p.get("units") or [])[:30] if isinstance(p.get("units"), list) else []:
            if not isinstance(un, dict) or un.get("category") not in RE.CATEGORIES or not _s(un.get("label"), 80):
                continue
            nu = {"label": _s(un.get("label"), 80), "category": un["category"],
                  "bhk": un.get("bhk") if isinstance(un.get("bhk"), int) and 1 <= un["bhk"] <= 9 else None}
            for k in ("price", "carpet_sqft", "builtup_sqft", "plot_sqft", "bathrooms", "balconies", "parking",
                      "facing", "floor_range", "dimensions", "permitted_use"):
                if _s(un.get(k), 60):
                    nu[k] = _s(un.get(k), 60)
            pr["units"].append(nu)
        out.append(pr)
    return out


def _price_text(raw):
    v = parse_price(raw or "")
    return fmt_money(v) if v else "could not read"


@app.get("/admin/guide", response_class=HTMLResponse)
def guide_form(request: Request, err: str = ""):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    items_html = "".join("<li><b>" + e(GUIDE_LABEL[k]) + '</b> <span class="muted">(heading, for example: '
                         + e(GUIDE_HEADINGS[k][0].title()) + ")</span></li>" for k in GUIDE_HEADINGS)
    example = ("Project: Demo Lakeview\nCity: Pune\nLocality: Baner\nRERA: P44444444444\nPossession: June 2029\n"
               "Ready to move: No\nBooking amount: 6 lakh\nOther names: Lakeview; Lake View\n"
               "2 BHK Apartment: Price 1.05 Cr; Carpet 640 sq ft; Built-up 790 sq ft; Bathrooms 2; Balconies 2; Parking 1")
    help_ = ('<p class="muted">ProofGate reads two kinds of content, then shows you everything it found before anything is saved.</p>'
             '<p class="u-mb4"><b>1. Rules</b> <span class="muted">(a heading, then one item per line)</span></p>'
             "<ul style='margin:0 0 12px;padding-left:20px'>" + items_html + "</ul>"
             '<p class="u-mb4"><b>2. Projects, prices and facts</b> <span class="muted">(one property type per line)</span></p>'
             f'<pre class="mono example-pre">{e(example)}</pre>'
             '<p class="muted u-m0">Keep each property type on one line, not in a table. Property types can be Apartment, '
             'Penthouse, Villa, Bungalow, Row house or Plot. Scanned images are not supported. A new project is not visible to '
             'any partner until you grant access on the Project Access page.</p>')
    form = ('<form method="post" action="/admin/guide/preview" enctype="multipart/form-data" data-lock>'
            '<label for="gf">Brand guideline document (PDF or TXT)</label>'
            '<input id="gf" type="file" name="file" accept=".pdf,.txt" required>'
            '<p class="hint">Up to 10 MB. Nothing is saved until you confirm the list on the next screen.</p>'
            f'<button class="btn" type="submit">{ui.icon("upload", 16)}Read document</button></form>')
    body = (ui.page_header("Import from a Document",
                           f"Upload your brand guide and ProofGate turns it into rules, projects and approved prices for {e(load_reg(u).get('brand', ''))}.",
                           '<a class="btn secondary" href="/admin/rules">Back to Brand Rules</a>')
            + '<div class="stack">' + (ui.alert(e(err), "bad") if err else "")
            + ui.card("Upload", form) + ui.card("What the document should look like", help_) + "</div>")
    return page("Import", body, u, "rules", [("Brand Rules", "/admin/rules"), ("Import", None)], request)


@app.post("/admin/guide/preview", response_class=HTMLResponse)
def guide_preview(request: Request, file: UploadFile = File(...)):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    name = (file.filename or "document")[:120]
    if not name.lower().endswith((".pdf", ".txt")):
        return guide_form(request, err="Upload a PDF or a TXT file.")
    data = file.file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        return guide_form(request, err="This file is larger than 10 MB.")
    try:
        found = parse_guide(pdf_text(data, name))
    except Exception as ex_:
        msg = str(ex_) if isinstance(ex_, ValueError) else "This file could not be read. Try exporting it as a PDF again."
        return guide_form(request, err=msg)
    reg = load_reg(u)
    projects = [p for p in found["projects"] if p["units"] or p["city"] or p["rera"] or p["possession"] or p["booking"]]
    total = sum(len(found[k]) for k in GUIDE_HEADINGS) + len(projects)
    if not total:
        return guide_form(request, err="Nothing was found. Check that the document has headings such as "
                                       "\"Banned phrases\", or blocks that start with \"Project: Name\", with the details on separate lines.")
    cards = []
    for key in GUIDE_HEADINGS:
        items = found[key]
        if not items:
            continue
        have = [x.lower() for x in reg.get(key, [])]
        boxes = ""
        for it in items:
            dup = it.lower() in have
            state = " disabled" if dup else " checked"
            note = ' <span class="muted">(already in your rules)</span>' if dup else ""
            boxes += (f'<label class="check"><input type="checkbox" name="{key}" value="{e(it)}"{state}> '
                      f'{e(it)}{note}</label>')
        cards.append(ui.card(f"{GUIDE_LABEL[key]} ({len(items)} found)", boxes))
    existing = {p["official_name"].lower(): p for p in RE.brand_projects(u["brand_id"], active_only=False)}
    for i, p in enumerate(projects):
        ex_p = existing.get(p["name"].lower())
        state = ui.badge("Already exists: values will be updated", "info", "info") if ex_p else ui.badge("New project", "ok", "plus")
        det = [("City", p["city"]), ("Locality", p["locality"]), ("RERA number", p["rera"]),
               ("Possession", p["possession"]), ("Ready to move", p["ready"]),
               ("Booking amount", _price_text(p["booking"]) if p["booking"] else ""),
               ("Other names", ", ".join(p["aliases"]))]
        dl = "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in det if v)
        rows = []
        for un in p["units"]:
            rows.append([e(un["label"]), e(RE.CATEGORIES[un["category"]][0]),
                         f'{e(un["price"])}<br><span class="muted">reads as {e(_price_text(un["price"]))}</span>',
                         e(un.get("carpet_sqft") or un.get("plot_sqft") or "-"), e(un.get("builtup_sqft") or "-"),
                         e(un.get("bathrooms") or "-"), e(un.get("balconies") or "-"), e(un.get("parking") or "-")])
        tbl = (ui.table(["Property type", "Category", "Price", "Carpet / plot sq ft", "Built-up sq ft", "Bathrooms", "Balconies", "Parking"],
                        rows, "Property types in " + p["name"]) if rows else ui.empty("No property types found for this project"))
        warn = ""
        if p["notes"] or p["skipped"]:
            lines_ = "".join(f"<li>{e(x)}</li>" for x in (p["notes"] + p["skipped"])[:12])
            warn = ui.alert("<b>Not understood, so skipped:</b><ul style='margin:6px 0 0;padding-left:18px'>" + lines_ + "</ul>", "warn")
        pick = (f'<label class="check"><input type="checkbox" name="proj" value="{i}" checked> '
                f'<b>Add this project and its prices</b></label>')
        cards.append(ui.card(p["name"], f'<p>{state}</p>{pick}<dl class="kv u-m10-14">{dl}</dl>{tbl}{warn}',
                             "Check that each price reads as the amount you expect (lakh versus crore)."))
    payload = e(json.dumps(projects, ensure_ascii=False))
    form = (f'<form method="post" action="/admin/guide/apply" data-lock><input type="hidden" name="title" value="{e(name)}">'
            f'<input type="hidden" name="payload" value="{payload}">'
            + "".join(cards)
            + f'<div class="form-actions u-mt16"><button class="btn" type="submit">{ui.icon("check", 16)}Save selected</button>'
              '<a class="btn secondary" href="/admin/guide">Cancel</a></div></form>')
    body = (ui.page_header("Check what was found", f"From {e(name)}. Untick anything that should not be saved.")
            + '<div class="stack">' + ui.alert("Nothing is saved yet. Rules and prices apply to new submissions only. "
                                                "Changing an approved price creates a new version and flags earlier approvals for re-check.", "info")
            + form + "</div>")
    return page("Import", body, u, "rules", [("Brand Rules", "/admin/rules"), ("Import", None)], request)


def _import_fact(u, p, key, uid, raw, title, stats, warns, label):
    """Saves one fact. Unchanged values are skipped, so re-importing never creates empty versions."""
    try:
        num, txt = parse_fact_value(key, raw)
        state, cur, _d = RE.resolve_fact(p["id"], key, uid)
        if state == "ok" and cur is not None:
            same = (abs((cur["value_num"] or 0) - num) < 1e-6) if num is not None else (cur["value_text"] == txt)
            if same:
                stats["unchanged"] += 1
                return
        _save_fact(u, p, key, uid, raw, title, "Imported from brand guide", "", "")
        stats["facts"] += 1
    except ValueError as ex_:
        warns.append(f"{label}: {RE.FACT_LABEL.get(key, key)} not saved. {ex_}")


def _import_project(u, pr, title, stats, warns):
    existing = next((p for p in RE.brand_projects(u["brand_id"], active_only=False)
                     if p["official_name"].lower() == pr["name"].lower()), None)
    if existing:
        pid = existing["id"]
        ex("UPDATE projects SET city=?, locality=?, short_name=? WHERE id=?",
           (pr["city"] or existing["city"], pr["locality"] or existing["locality"], pr["short"] or existing["short_name"], pid))
    else:
        pid = RE.add_project(u["brand_id"], pr["name"], pr["short"], pr["city"], pr["locality"], "", [], u["name"])
        log(None, u["name"], "PROJECT_ADDED", pr["name"] + " (from brand guide)", u["brand_id"])
        stats["projects"] += 1
    p = RE.get_project(pid)
    changed_before = stats["facts"] + stats["units"]
    if pr["rera"]:
        r = pr["rera"].strip().upper()
        if not RE.rera_format_ok(r):
            warns.append(f'{pr["name"]}: RERA number "{pr["rera"]}" was skipped. It should look like P followed by 11 digits.')
        elif r != (p["rera_no"] or ""):
            ex("UPDATE projects SET rera_no=?, rera_level='format', rera_source=NULL, rera_checked_at=NULL, rera_checked_by=NULL WHERE id=?", (r, pid))
    have = [a.lower() for a in RE.aliases_of(pid)]
    for a in pr["aliases"]:
        if a.lower() not in have:
            ex("INSERT INTO project_aliases (project_id, alias) VALUES (?,?)", (pid, a))
            have.append(a.lower())
    p = RE.get_project(pid)
    for key, field in (("possession", pr["possession"]), ("ready_to_move", pr["ready"]), ("booking_amount", pr["booking"])):
        if field:
            _import_fact(u, p, key, None, field, title, stats, warns, pr["name"])
    for un in pr["units"]:
        match = None
        for ut in RE.unit_types(pid, active_only=False):
            if (un["bhk"] is not None and ut["category"] == un["category"] and ut["bhk"] == un["bhk"]) \
                    or ut["label"].lower() == un["label"].lower():
                match = ut
                break
        try:
            if not parse_fact_value("price", un["price"])[0]:
                raise ValueError("Enter a price greater than zero.")
        except ValueError as ex_:
            warns.append(f'{pr["name"]} {un["label"]}: skipped. The price could not be read. {ex_}')
            continue
        if match:
            uid = match["id"]
        else:
            bhk = un["bhk"] if "bhk" in RE.CATEGORIES[un["category"]][1] else None
            uid = RE.add_unit_type(pid, un["category"], un["label"], bhk)
            stats["units"] += 1
        label = f'{pr["name"]} {un["label"]}'
        _import_fact(u, p, "price", uid, un["price"], title, stats, warns, label)
        for key in ("carpet_sqft", "builtup_sqft", "plot_sqft", "bathrooms", "balconies", "parking",
                    "facing", "floor_range", "dimensions", "permitted_use"):
            if un.get(key):
                _import_fact(u, p, key, uid, un[key], title, stats, warns, label)
    if existing and stats["facts"] + stats["units"] > changed_before:
        stats["updated"] += 1
    log(None, u["name"], "PROJECT_EDITED", f'{pr["name"]}: details imported from brand guide', u["brand_id"])


@app.post("/admin/guide/apply")
async def guide_apply(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    f = await request.form()
    reg = load_reg(u)
    added = {}
    for key in GUIDE_HEADINGS:
        cur = reg.setdefault(key, [])
        have = [x.lower() for x in cur]
        for raw in f.getlist(key)[:100]:
            v = _clean_item(key, raw)
            if v and v.lower() not in have:
                cur.append(v)
                have.append(v.lower())
                added[key] = added.get(key, 0) + 1
    title = (f.get("title") or "document")[:120]
    stats = {"projects": 0, "updated": 0, "units": 0, "facts": 0, "unchanged": 0}
    warns = []
    chosen = [int(i) for i in f.getlist("proj") if str(i).isdigit()]
    try:
        projects = _norm_projects(json.loads((f.get("payload") or "[]")[:300000]))
    except ValueError:
        projects = []
    source_title = "Brand guide: " + title
    for i in chosen:
        if 0 <= i < len(projects):
            _import_project(u, projects[i], source_title, stats, warns)
    if not added and not (stats["projects"] or stats["updated"] or stats["facts"] or stats["units"]):
        request.session["flash"] = ("Nothing new to save. " + (warns[0] if warns else "Everything selected already matched."))
        return RedirectResponse("/admin/rules", 303)
    if added:
        save_reg(u, reg)
    RE.add_source(u["brand_id"], source_title, "brand_guide", "official", u["name"])
    parts = [f"{n} {GUIDE_LABEL[k].lower()}" for k, n in added.items()]
    if stats["projects"]:
        parts.append(f'{stats["projects"]} new project(s)')
    if stats["updated"]:
        parts.append(f'{stats["updated"]} existing project(s) updated')
    if stats["units"]:
        parts.append(f'{stats["units"]} property type(s)')
    if stats["facts"]:
        parts.append(f'{stats["facts"]} approved fact(s) saved')
    log(None, u["name"], "RULES_IMPORTED", f"{title}: " + ", ".join(parts), u["brand_id"])
    msg = "Imported: " + ", ".join(parts) + "."
    if stats["unchanged"]:
        msg += f' {stats["unchanged"]} value(s) were already up to date.'
    if warns:
        msg += f' {len(warns)} item(s) skipped: ' + warns[0]
    request.session["flash"] = msg[:400]
    return RedirectResponse("/admin/projects" if (stats["projects"] or stats["updated"]) else "/admin/rules", 303)
