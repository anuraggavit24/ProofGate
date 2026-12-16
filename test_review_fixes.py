"""Checks for the round-4 review fixes: Word headers/footers/footnotes/text boxes, Guideline Health minimum
evidence, and the rule source shown on every finding. Run: python test_review_fixes.py"""
import io, os, sys, tempfile, zipfile
os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ.pop("GROQ_API_KEY", None)
os.environ.pop("GEMINI_API_KEY", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docx
import main
import governance as GOV
import importer
import packs
from fastapi.testclient import TestClient

fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


BODY = "Demo Heights Wakad brochure. Our 2 BHK is 1.3 crore. RERA P52100012345."
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def make_docx(header="", footer="", textbox="", footnote="", comment=""):
    d = docx.Document()
    d.add_paragraph(BODY)
    if header:
        d.sections[0].header.paragraphs[0].text = header
    if footer:
        d.sections[0].footer.paragraphs[0].text = footer
    buf = io.BytesIO()
    d.save(buf)
    if not (textbox or footnote or comment):
        return buf.getvalue()
    src = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "word/document.xml" and textbox:
                box = (f'<w:p><w:r><w:pict><v:shape xmlns:v="urn:schemas-microsoft-com:vml"><v:textbox><w:txbxContent>'
                       f'<w:p><w:r><w:t>{textbox}</w:t></w:r></w:p></w:txbxContent></v:textbox></v:shape></w:pict></w:r></w:p>')
                data = data.replace(b"<w:sectPr", box.encode() + b"<w:sectPr", 1)
            z.writestr(item, data)
        if footnote:
            z.writestr("word/footnotes.xml", f'<w:footnotes {W}><w:footnote w:id="1"><w:p><w:r><w:t>{footnote}</w:t>'
                                             f'</w:r></w:p></w:footnote></w:footnotes>')
        if comment:
            z.writestr("word/comments.xml", f'<w:comments {W}><w:comment w:id="0"><w:p><w:r><w:t>{comment}</w:t>'
                                            f'</w:r></w:p></w:comment></w:comments>')
    return out.getvalue()


# ---------------------------------------------------------------- 1. Word parts
txt = importer.extract_text("b.docx", make_docx(header="Demo Heights Wakad", footer="Guaranteed returns on every flat",
                                                 textbox="Price will double in two years", footnote="Assured rental income",
                                                 comment="Remove guaranteed returns before sending"))
check("1a: footer is read and labelled", "Footer: Guaranteed returns on every flat" in txt, txt)
check("1b: header is read", "Header: Demo Heights Wakad" in txt, txt)
check("1c: text box is read", "Price will double in two years" in txt, txt)
check("1d: footnote is read", "Footnote: Assured rental income" in txt, txt)
check("1e: reviewer comments are not read as copy", "Remove guaranteed" not in txt, txt)
check("1f: body is not duplicated", txt.count("Demo Heights Wakad brochure") == 1, txt)
check("1h: header and footer stay separate lines", "\n\nFooter: Guaranteed returns on every flat" in txt, repr(txt[-200:]))
check("1g: a broken zip does not crash the extra reader", importer.docx_hidden_parts(b"not a zip", set()) == [])


def submit_doc(c, data):
    r = c.post("/upload", data={"brand_id": "1", "language": "en", "project_id": ""},
               files={"file": ("brochure.docx", data,
                               "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
               follow_redirects=False)
    sid = int(r.headers["location"].rsplit("/", 1)[-1])
    row = main.q("SELECT * FROM submissions WHERE id=?", (sid,))[0]
    return sid, row["status"], main.rep_of(row)


with TestClient(main.app) as c:
    c.get("/enter/partner")
    sid, st, rep = submit_doc(c, make_docx(footer="Guaranteed returns on every flat"))
    ev = " ".join(str(f["evidence"]).lower() for f in rep["findings"] if f["type"] == "BANNED_PHRASE")
    check("2a: banned phrase only in the footer is no longer auto-approved", st != "AUTO_APPROVED" and "guaranteed returns" in ev,
          f"{st} {[f['type'] for f in rep['findings']]}")
    sid2, st2, rep2 = submit_doc(c, make_docx(footnote="Price will double in two years"))
    check("2b: banned phrase only in a footnote is caught", st2 != "AUTO_APPROVED", st2)

    # ------------------------------------------------------------ 2c. demo video on the home page
    c.get("/logout")
    home = c.get("/").text
    check("2c: home page has the demo video section", 'id="video"' in home and 'src="/demo-video"' in home)
    vr = c.get("/demo-video", headers={"Range": "bytes=0-99"})
    check("2d: the video streams with byte ranges", vr.status_code == 206 and len(vr.content) == 100, str(vr.status_code))
    check("2e: the poster image is served", c.get("/demo-video/poster.jpg").status_code == 200)
    c.get("/enter/partner")

    # ------------------------------------------------------------ 3. rule source on the result page
    page = c.get(f"/s/{sid}").text
    check("3a: result page names the rule source", "Rule source:" in page)
    check("3b: guaranteed returns cites the SEBI collective investment rules for a property company",
          "SEBI (Collective Investment Scheme) Regulations" in page)

check("3c: price mismatch in real estate cites RERA", packs.rule_source("real_estate", "PRICE_MISMATCH", "1.1 crore").startswith("RERA Act 2016"))
check("3d: bank fact cites the RBI code", packs.rule_source("finance", "CUSTOM_CHECK", "9.5%").startswith("RBI"))
check("3e: insurance never cites the IRDAI note line", "note" not in packs.rule_source("insurance", "BANNED_PHRASE", "guaranteed").lower())
check("3f: confidential terms say company policy, not a law", packs.rule_source("food", "CONFIDENTIAL_DATA", "x") == packs.POLICY)
check("3g: absolute claims cite ASCI", "ASCI" in packs.rule_source("", "UNSUPPORTED_CLAIM", "best in Pune"))
check("3h: unknown check types cite nothing", packs.rule_source("food", "ALL_CAPS", "X") == "")
reg = {}
packs.apply(reg, ["food"])
check("3i: sign-up records the industry pack", packs.industry_of(reg) == "food", str(reg.get("packs")))


# ---------------------------------------------------------------- 4. Guideline Health minimum evidence
def row(i, status, note="disputed"):
    return {"id": i, "status": status, "dispute_note": note,
            "_rep": {"findings": [{"type": "BANNED_PHRASE", "status": "FLAG", "evidence": "best"}]}}


class R(dict):
    def keys(self):
        return super().keys()


rows = [R(row(1, "APPROVED"))]
cards = GOV.guideline_health(rows, lambda r: r["_rep"], {"BANNED_PHRASE": "Banned phrase used"})
kinds = [c["kind"] for c in cards]
check("4a: one overturned dispute gives no 'too strict' recommendation", "too_strict" not in kinds, str(cards))
check("4b: it shows low evidence instead", "low_evidence" in kinds and "1 decided dispute" in cards[0]["evidence"], str(cards))
rows = [R(row(i, "APPROVED")) for i in range(1, 4)]
kinds = [c["kind"] for c in GOV.guideline_health(rows, lambda r: r["_rep"], {})]
check("4c: three overturned disputes do give a recommendation", "too_strict" in kinds, str(kinds))
rows = [R(row(1, "APPROVED")), R(row(2, "REJECTED_FINAL")), R(row(3, "REJECTED_FINAL")), R(row(4, "REJECTED_FINAL"))]
kinds = [c["kind"] for c in GOV.guideline_health(rows, lambda r: r["_rep"], {})]
check("4d: mostly upheld disputes give no recommendation", "too_strict" not in kinds and "low_evidence" not in kinds, str(kinds))


# ---------------------------------------------------------------- 5. live-site poster misread (Render, Submission #5)
import amounts as AMT
import ocr as OCR
vals = [p["value"] for p in AMT.phrases("2 BHK at rs 1.30 cr 7203100")]
check("5a: a bare number after '1.30 cr' is not added into it", 13000000.0 in vals and 20203100.0 not in vals, str(vals))
check("5b: real compound amounts still join", [p["value"] for p in AMT.phrases("1 crore 20 lakh")] == [12000000.0]
      and [p["value"] for p in AMT.phrases("2 lakh 50 thousand")] == [250000.0])
price = {"text": "2 BHK at rs 1.30 cr", "conf": 0.95, "box": (64, 660, 800, 70)}
junk = {"text": "69 ६७ 0:80 (७०", "conf": 0.69, "box": (60, 655, 790, 75)}
junk2 = {"text": "२ ७२०३१००", "conf": 0.9, "box": (64, 660, 790, 72)}
other = {"text": "Carpet area 720 sq ft", "conf": 0.96, "box": (64, 750, 400, 36)}
hindi = {"text": "२ बीएचके फक्त १.३ कोटी", "conf": 0.88, "box": (64, 900, 700, 60)}
kept = [l["text"] for l in OCR._drop_misreads([price, junk, junk2, other, hindi])]
check("5c: misreads on the price line are dropped", kept == [price["text"], other["text"], hindi["text"]], str(kept))
if OCR.available():
    poster = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_audio", "Poster_1_Approve_Demo_Heights_2BHK.png")
    lines = [l["text"] for l in OCR.read_image(poster)]
    check("5d: the approve poster reads with no Devanagari junk", not any(OCR._DEVANAGARI.search(t) for t in lines), str(lines))

print("\n%d failed" % len(fails) if fails else "\nALL PASSED")
sys.exit(1 if fails else 0)
