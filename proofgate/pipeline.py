"""The gate. Read (speech, OCR, documents), normalise (evasion guard), identify the product, check facts and
rules, decide the status. analyze() and review_submission() are the entry points; the red team calls the same
functions.
"""
import hashlib
import json
import math
import os
import re
import llm as LLM
import subprocess
import time
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
import requests
from fastapi import UploadFile
from fastapi.responses import RedirectResponse
import learning as LRN
import ai_review as AIR
import formats as FMT
import assets as AST
import mailer
import threading
import rewrite as RW
import governance as GOV
import ocr as OCR
import realestate as RE
import ui
import evasion as EV
from engine import (extract_prices, fmt_money, norm, review)

from proofgate.core import (  # noqa: F401
    ALLOWED,
    APPROVED_STATUSES,
    AV_EXT,
    GROQ_KEY,
    LINK_HOSTS,
    MAX_MB,
    MAX_SECONDS,
    MODE,
    QUEUE_STATUSES,
    REJECTED_STATUSES,
    SUB_SQL,
    THRESHOLD,
    UNSUPPORTED,
    UPLOAD_DIR,
    VOICE_MAX_LOW,
    VOICE_MIN_AVG,
    count_of,
    current_company,
    e,
    err_page,
    ex,
    get_sub,
    latest_highlight,
    log,
    new_approval_id,
    page,
    q,
    rep_of,
    sub_table,
    timeline_card,
    user_brands,
)



# ------------------------------------------------------------ submitter views
def submitter_dash(request, u):
    cid = current_company(request, u)
    brand = q("SELECT name FROM brands WHERE id=?", (cid,))
    cname = brand[0]["name"] if brand else "your company"
    mine = q(SUB_SQL + "WHERE s.user_id=? AND s.brand_id=? ORDER BY s.id DESC", (u["id"], cid))
    n = Counter(r["status"] for r in mine)
    approved = sum(n[s] for s in APPROVED_STATUSES)
    rejected = sum(n[s] for s in REJECTED_STATUSES)
    in_review = n["SUPERVISION"] + n["DISPUTED"] + n["NEEDS_CONFIRMATION"]
    multi = len(user_brands(u)) > 1

    attn = ""
    if n["REJECTED"] + n["BLOCKED"]:
        attn = ui.alert(f'{count_of(n["REJECTED"] + n["BLOCKED"], "submission")} rejected. Open them to see what to fix. '
                        'You can resubmit a corrected file, or dispute the decision if you think it is wrong.',
                        "warn", "Needs your attention.")
    scope = (f'<p class="muted">Showing activity for <b>{e(cname)}</b>. Use the company switcher at the top to change.</p>'
             if multi else "")
    body = (ui.page_header("My Dashboard", f"Your submissions for {e(cname)}.",
                           f'<a class="btn" href="/submit">{ui.icon("upload", 16)}Submit content</a>')
            + '<div class="stack">' + attn + scope
            + '<div class="stats">'
            + ui.stat("Submissions", len(mine), "All time", "/reviews")
            + ui.stat("In review", in_review, "Waiting for a person", "/reviews?status=supervision", "warn")
            + ui.stat("Approved", approved, "", "/reviews?status=approved", "ok")
            + ui.stat("Rejected", rejected, "Fix and resubmit, or dispute", "/reviews?status=rejected", "bad")
            + '</div>'
            + '<div class="board">' + timeline_card(request, mine, "/") + '<div class="hl-col">'
            + latest_highlight("Latest rejection", mine, REJECTED_STATUSES, "No rejections", "bad")
            + latest_highlight("Waiting for a person", mine, QUEUE_STATUSES, "Nothing in review", "dark")
            + latest_highlight("Latest approval", mine, APPROVED_STATUSES, "No approvals yet")
            + '</div></div>'
            + ui.card("Recent submissions",
                      sub_table(mine[:5], show_user=False, label="Recent submissions", compact=True) if mine else
                      ui.empty("No submissions yet", f"Check your first piece of content for {e(cname)}. Pasting copy takes seconds.",
                               '<a class="btn" href="/submit">Submit content</a>'),
                      actions='<a href="/reviews">View all</a>' if len(mine) > 5 else "")
            + '</div>')
    return page("My Dashboard", body, u, "overview", [], request)


def save_upload(up: UploadFile):
    ext = Path(up.filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise ValueError("Unsupported file type. Upload a video or audio file (mp4, mov, m4a, wav...), an image "
                         "(png, jpg, webp) or a document (pdf, docx, txt).")
    dst = UPLOAD_DIR / (uuid.uuid4().hex + ext)
    h = hashlib.sha256()
    size = 0
    too_big = False
    with open(dst, "wb") as f:
        while True:
            chunk = up.file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_MB * 1024 * 1024:
                too_big = True
                break
            h.update(chunk)
            f.write(chunk)
    if too_big:
        dst.unlink(missing_ok=True)
        raise ValueError(f"File is larger than {MAX_MB} MB.")
    return dst, h.hexdigest()


def host_ok(url: str) -> bool:
    try:
        p = urlparse(url.strip())
    except Exception:
        return False
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    h = p.hostname.lower()
    return any(h == d or h.endswith("." + d) for d in LINK_HOSTS)


def fetch_link(url: str):
    """Download one public video from an allowed host. Returns (path, sha256, title, description)."""
    import yt_dlp
    from yt_dlp.utils import DownloadError

    fail = ("Could not fetch this link. The post may be private, removed, or blocked for automated "
            "access. Please download the video and upload the file instead.")
    stem = uuid.uuid4().hex
    opts = {
        "outtmpl": str(UPLOAD_DIR / (stem + ".%(ext)s")),
        "format": "bv*[height<=480]+ba[format_note*=original]/bv*[height<=480]+ba/b[height<=480]/b",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
        "retries": 1,
        "max_filesize": MAX_MB * 1024 * 1024,
        "match_filter": yt_dlp.utils.match_filter_func("duration <=? 300"),
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url.strip(), download=True)
    except DownloadError:
        raise RuntimeError(fail)
    except Exception:
        raise RuntimeError(fail)
    if not info:
        raise RuntimeError("This video is longer than 5 minutes or larger than the size limit, "
                           "so it was not fetched. Please upload a shorter file.")
    files = [f for f in UPLOAD_DIR.glob(stem + ".*") if f.suffix.lower() in AV_EXT]
    if not files:
        raise RuntimeError(fail)
    path = files[0]
    if path.stat().st_size > MAX_MB * 1024 * 1024:
        path.unlink(missing_ok=True)
        raise RuntimeError(f"The video is larger than {MAX_MB} MB.")
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    title = (info.get("title") or "Linked video").strip()[:200]
    desc = (info.get("description") or "").strip()[:1500]
    return path, h.hexdigest(), title, desc


def extract_audio(src: Path, dst: Path):
    cmd = ["ffmpeg", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000",
           "-t", str(MAX_SECONDS), str(dst)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if r.returncode != 0 or not dst.exists() or dst.stat().st_size < 1000:
        raise RuntimeError("Could not read audio from this file. Check that it has sound and try again.")


def transcribe_groq(wav: Path, lang: str, glossary):
    if not GROQ_KEY:
        raise RuntimeError("The speech service key is not configured on the server.")
    data = {"model": "whisper-large-v3", "response_format": "verbose_json", "temperature": "0"}
    if glossary:
        data["prompt"] = ", ".join(glossary)[:400]
    if lang in ("mr", "hi", "en"):
        data["language"] = lang
    with open(wav, "rb") as f:
        r = requests.post("https://api.groq.com/openai/v1/audio/transcriptions",
                          headers={"Authorization": f"Bearer {GROQ_KEY}"},
                          files={"file": ("audio.wav", f)}, data=data, timeout=120)
    if r.status_code in (401, 403):
        raise RuntimeError("The speech service did not accept this server's API key (error "
                           f"{r.status_code}). The site owner needs to replace GROQ_API_KEY in the server "
                           "settings. Pasted copy, documents and posters still work.")
    if r.status_code == 429:
        raise RuntimeError("The speech service is busy or its free daily limit is used up (error 429). "
                           "Try again in a few minutes.")
    if r.status_code != 200:
        raise RuntimeError(f"The speech service returned an error ({r.status_code}). Please try again.")
    j = r.json()
    segs = [{"start": round(s["start"], 2), "end": round(s["end"], 2), "text": s["text"].strip(),
             "conf": round(math.exp(s.get("avg_logprob", -1.0)), 3)} for s in j.get("segments", [])]
    if not segs and (j.get("text") or "").strip():
        segs = [{"start": 0, "end": 0, "text": j["text"].strip(), "conf": 0.5}]
    return segs


def transcribe(wav: Path, lang: str, glossary):
    if MODE == "local":
        from engine import transcribe as local_transcribe
        segs, _ = local_transcribe(wav, os.environ.get("LOCAL_MODEL", "medium"),
                                   lang if lang in ("mr", "hi", "en") else None, glossary, "auto", "auto")
        return segs
    return transcribe_groq(wav, lang, glossary)


def record_lessons(sid, rep, brand_id):
    ids = [c["lesson_id"] for c in rep.get("cleared", [])]
    LRN.record_uses(sid, ids)
    for c in rep.get("cleared", []):
        log(sid, "ProofGate engine", "LESSON_APPLIED",
            f'"{c["evidence"]}" not flagged: lesson #{c["lesson_id"]} from submission #{c["source_sub"]}.', brand_id)


def apply_lessons(rep, brand_id):
    """Clear wording flags that a builder already decided are harmless in this exact context (precedent)."""
    inp = rep.get("inputs", {})
    rep["cleared"], keep = [], []
    for f in rep["findings"]:
        les = None
        if f["type"] in LRN.LEARNABLE:
            src = f.get("source", "audio")
            if src == "caption":
                cands = [inp.get("caption", "")]
            elif src == "screen":
                cands = [l["text"] for l in inp.get("screen", []) if abs(l["start"] - f["time"]) < 0.01] or [l["text"] for l in inp.get("screen", [])]
            else:
                cands = [x["text"] for x in inp.get("segments", []) if abs(x["start"] - f["time"]) < 0.01] or [x["text"] for x in inp.get("segments", [])]
            trig = LRN.tokens(f.get("evidence", ""))
            for text in cands:
                if LRN._occurrences(LRN.tokens(text), trig):
                    les = LRN.match(brand_id, f["type"], f.get("evidence", ""), text)
                    break
        if les:
            rep["cleared"].append({"lesson_id": les["id"], "type": f["type"], "evidence": f["evidence"], "time": f["time"],
                                   "summary": les["summary"], "source_sub": les["source_sub"]})
        else:
            keep.append(f)
    rep["findings"] = keep


def finalize(rep):
    """Recount findings and set the verdict from the final list."""
    live = [f for f in rep["findings"] if not f.get("dismissed")]
    fl = [f for f in live if f["status"] == "FLAG"]
    su = [f for f in live if f["status"] == "SUPERVISION"]
    rep["flags"], rep["supervision"] = len(fl), len(su)
    if any(f["severity"] == "CRITICAL" for f in live):
        rep["verdict"] = "BLOCKED - confidential data"
    elif fl:
        rep["verdict"] = "REJECT - fix and resubmit"
    elif su:
        rep["verdict"] = "SUPERVISION - manager check needed"
    else:
        rep["verdict"] = "PASS - auto-clear candidate"


def make_finding(status, severity, ftype, t, evidence, why, fix, conf=None, source="audio"):
    return {"status": status, "severity": severity, "type": ftype, "time": t, "evidence": evidence,
            "explanation": why, "suggestion": fix, "confidence": conf, "source": source}


def redact(text, reg):
    out = text or ""
    for w in reg.get("confidential", []):
        if w.strip():
            out = re.sub(re.escape(norm(w)), "[REDACTED]", out, flags=re.I)
    return out


def glossary_for(reg, brand_id, user_id):
    terms = list(reg.get("glossary", []))
    for p in RE.authorized_projects(user_id, brand_id):
        terms += RE.names_of(p)
    seen, out = set(), []
    for t in terms:
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out


def transcribe_file(src: Path, lang: str, glossary):
    wav = src.parent / (src.stem + "_16k.wav")
    try:
        extract_audio(src, wav)
        return transcribe(wav, lang, glossary)
    finally:
        wav.unlink(missing_ok=True)

        

def _close(a, b):
    """True if two words differ by at most one letter (two for long words): OCR and speech-to-text slips."""
    if a == b:
        return True
    if len(b) < 4 or abs(len(a) - len(b)) > 2:
        return False
    limit = 2 if len(b) >= 8 else 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
        prev = cur
        if min(prev) > limit:
            return False
    return prev[-1] <= limit


def confidential_figures(text, confidential):
    """A confidential subject stated with a number ("2% commission", "कमिशन 2 टक्के") even when the exact confidential
    phrase ("dealer commission") is not used. The subject is the longest word of each confidential phrase, matched by
    sound so Devanagari spellings count. Returns [(confidential phrase, heard words)]."""
    import phon
    toks = phon.tokens(text)
    out = []
    for ph in confidential:
        words = [w for w in re.findall(r"[\w\u0900-\u097F]+", (ph or "").lower()) if len(phon.skel(w)) >= 3]
        if not words:
            continue
        head = max(words, key=lambda w: len(phon.skel(w)))
        hs = phon.skel(head)
        for i, t in enumerate(toks):
            if t != head and phon.skel(t) != hs:
                continue
            near = toks[max(0, i - 4):i + 5]
            if any(re.fullmatch(r"\d+(?:[.,]\d+)?%?", w) for w in near) or "%" in text:
                words = text.split()
                pos = min(range(len(words)), key=lambda k: 0 if phon.skel(re.sub(r"\W", "", words[k].lower())) == hs else 1) if words else 0
                out.append((ph, " ".join(words[max(0, pos - 4):pos + 5]) or " ".join(near)))
                break
    return out


def _has_banned(text, phrase):
    return EV.has_phrase(EV.canon(text), phrase)


def near_banned(text, banned):
    """Banned phrases (of at least two words) that appear in the text with small spelling slips but not exactly."""
    toks = re.findall(r"[\w%']+", norm(text or "").lower())
    out = []
    low = " ".join(toks)
    for ph in banned:
        pt = re.findall(r"[\w%']+", norm(ph).lower())
        if len(pt) < 2 or not ph.isascii() or (" " + " ".join(pt) + " ") in (" " + low + " ") \
                or EV.has_phrase(EV.canon(text or ""), ph) or EV.squashed_hit(text or "", ph):
            continue
        for i in range(len(toks) - len(pt) + 1):
            window = toks[i:i + len(pt)]
            if all(_close(w, p) for w, p in zip(window, pt)) and sum(w != p for w, p in zip(window, pt)) <= 2:
                out.append(ph)
                break
    return out


def analyze(u, brand_id, segs, caption, reg, hint_pid=None, confirmed=None, is_link=False, screen=None, use_lessons=True,
            kind="video", as_company=False):
    """Rules plus project-aware claim checks. Never approves anything it could not fully check."""
    rep = review(segs, reg, THRESHOLD, check_prices=False)
    caption_parts = RE._split_caption(caption) if caption.strip() else []
    if caption.strip():
        cap = review([{"start": 0, "end": 0, "text": caption, "conf": 1.0}], reg, THRESHOLD, check_prices=False)
        for f in cap["findings"]:
            f["source"] = "caption"
            rep["findings"].append(f)

    screen_lines = list((screen or {}).get("lines", []))
    if screen_lines:  # banned phrases and confidential terms drawn on screen
        scr = review([{"start": l["start"], "end": l["end"], "text": l["text"], "conf": l["conf"]} for l in screen_lines],
                     reg, THRESHOLD, check_prices=False)
        for f in scr["findings"]:
            f["source"] = "screen"
            rep["findings"].append(f)
    sources = [(s["text"], s["start"], "audio") for s in segs]
    sources += [(l["text"], l["start"], "screen") for l in screen_lines]
    if caption.strip():
        sources.append((caption, 0, "caption"))
    # a banned phrase misread by OCR or speech-to-text ("watch your meney grow") is not an exact match, but a person must see it
    exact = {(f.get("source"), norm(str(f["evidence"])).lower()) for f in rep["findings"] if f["type"] == "BANNED_PHRASE"}
    near_seen = set()
    secret_hit = {(f.get("source")) for f in rep["findings"] if f["type"] == "CONFIDENTIAL_DATA"}
    for text, t, srcname in sources:
        for phrase, heard in confidential_figures(text, reg.get("confidential", [])):
            if srcname in secret_hit or (srcname, "c:" + phrase) in near_seen:
                continue
            near_seen.add((srcname, "c:" + phrase))
            rep["findings"].append(make_finding(
                "SUPERVISION", "HIGH", "CONFIDENTIAL_LIKELY", t, heard[:120],
                f'A figure is given for something the company keeps confidential ("{phrase}").',
                "Remove the figure unless the company has approved sharing it.", None, srcname))
        for phrase in near_banned(text, reg.get("banned_phrases", [])):
            if (srcname, phrase.lower()) in exact or (srcname, phrase.lower()) in near_seen:
                continue
            near_seen.add((srcname, phrase.lower()))
            rep["findings"].append(make_finding(
                "SUPERVISION", "MEDIUM", "BANNED_PHRASE_LIKELY", t, text[:120],
                f'This looks like the banned phrase "{phrase}" with a letter or two misread by '
                f'{"on-screen text reading" if srcname == "screen" else "speech recognition"}.',
                "A person should check the wording. If it is the banned claim, remove it.", None, srcname))
    seen = set()
    for text, t, srcname in sources:
        low = norm(text).lower()
        # "certain profit", "promised returns": a certainty word on an outcome, in words not on the banned list
        for hit in EV.certainty_claims(text):
            if ("certainty", hit, srcname) in seen or any(_has_banned(hit, b) for b in reg.get("banned_phrases", [])):
                continue
            seen.add(("certainty", hit, srcname))
            rep["findings"].append(make_finding(
                "SUPERVISION", "HIGH", "UNSUPPORTED_CLAIM", t, hit,
                f'"{hit}" promises an outcome. It is not on the banned list in these exact words, but it makes the same '
                "kind of promise, so a person must check it.",
                "Remove the promise, or back it with an approved fact.", None, srcname))
        for hit, kind in EV.unverifiable_claims(text):
            if ("unverifiable", hit, srcname) in seen:
                continue
            seen.add(("unverifiable", hit, srcname))
            why = {"superlative": "a ranking or 'best' claim", "scarcity": "a stock or 'only a few left' claim",
                   "approval": "an approval claim without the registration number",
                   "distance": "a distance or travel-time claim"}[kind]
            rep["findings"].append(make_finding(
                "SUPERVISION", "MEDIUM", "UNSUPPORTED_CLAIM", t, hit,
                f'"{hit}" is {why}. No approved fact can confirm it, so a person must check the evidence.',
                {"approval": "Add the RERA registration number, or remove the claim.",
                 "distance": "Use the approved distance, or remove the claim."}.get(kind, "Remove the claim, or add the evidence behind it."),
                None, srcname))
        for hit in EV.commercial_terms(text):
            if ("commercial", hit, srcname) in seen:
                continue
            seen.add(("commercial", hit, srcname))
            rep["findings"].append(make_finding(
                "SUPERVISION", "HIGH", "CONFIDENTIAL_LIKELY", t, hit,
                f'"{hit}" looks like an internal commercial term (margin, commission, payout). It is not on the '
                "confidential list in these words, so a person must check it before anything is published.",
                "Remove internal terms from customer-facing content.", None, srcname))
        if re.search(r"(?<!\w)possession\b.{0,25}\b(?:next month|this month|next week|immediate|immediately|right away|now|"
                     r"ready to move|in \d+ (?:days|weeks|months))|ready[- ]to[- ]move", low):
            if ("possession_rel", srcname) not in seen:
                seen.add(("possession_rel", srcname))
                rep["findings"].append(make_finding(
                    "SUPERVISION", "HIGH", "POSSESSION_CHECK", t, "possession soon",
                    "The content promises possession soon in relative words, which cannot be matched to the approved "
                    "possession date. A person must check it.", "State the approved possession month and year.",
                    None, srcname))
        for w in UNSUPPORTED:
            if w in low and (w, srcname) not in seen:
                seen.add((w, srcname))
                rep["findings"].append(make_finding(
                    "SUPERVISION", "MEDIUM", "UNSUPPORTED_CLAIM", t, w,
                    f'"{w}" is a comparative or urgency claim that needs supporting evidence.',
                    "Add proof from the approved facts or offers, or remove the claim.", None, srcname))

    all_p = RE.brand_projects(brand_id)
    # the red team checks content the way the company itself would: every active project is in scope
    authorised = list(all_p) if as_company else RE.authorized_projects(u["id"], brand_id)
    texts = [("audio", i, s["text"]) for i, s in enumerate(segs)] + [("caption", i, c) for i, c in enumerate(caption_parts)]
    texts += [("screen", i, l["text"]) for i, l in enumerate(screen_lines)]
    if confirmed:
        idres = {"state": "CONFIRMED", "project_ids": list(confirmed), "evidence": {}, "out_of_scope": [],
                 "segments": {}, "note": "Project confirmed by the submitter."}
    else:
        idres = RE.identify(texts, authorised, all_p, hint_pid, reg.get("domain", "property"))
    state = idres["state"]
    names = {p["id"]: p["official_name"] for p in all_p}
    rep["identity"] = {"state": state, "project_ids": idres["project_ids"], "note": idres["note"],
                       "evidence": {str(k): v for k, v in idres["evidence"].items()},
                       "names": {str(k): names.get(k, "?") for k in set(idres["project_ids"]) | set(idres["out_of_scope"])}}
    rep["project_ids"] = list(idres["project_ids"])
    rep["inputs"] = {"segments": [{"start": s["start"], "end": s.get("end", s["start"]), "text": redact(s["text"], reg),
                                   "conf": s.get("conf", 1.0)} for s in segs],
                     "caption": redact(caption, reg),
                     "screen": [{"start": l["start"], "end": l["end"], "text": redact(l["text"], reg),
                                 "raw": redact(l.get("raw", l["text"]), reg), "conf": l["conf"]} for l in screen_lines]}
    if screen is not None:
        rep["screen_meta"] = {"frames": screen.get("frames", 0), "total": screen.get("total", 0), "partial": bool(screen.get("partial"))}
    rep["policy"] = RE.POLICY_VERSION
    rep["kind"] = kind
    rep["claims"], rep["facts_used"] = [], []
    # Screen/document/image text must also trigger confirmation — otherwise posters and paste-copy never ask.
    rep["needs_confirmation"] = (state in ("LIKELY", "AMBIGUOUS", "NOT_FOUND", "CONFLICT")
                                 and bool(segs or caption.strip() or screen_lines))
    rep["candidates"] = [p["id"] for p in authorised] if state in ("NOT_FOUND",) else list(idres["project_ids"])

    checks = [("Project identification", "done" if not rep["needs_confirmation"] else "pending",
               idres["note"] or "Project identified from the content.")]
    if state == "NOT_AUTHORIZED":
        rep["findings"].append(make_finding(
            "SUPERVISION", "HIGH", "UNAUTHORIZED_PROJECT", 0,
            ", ".join(names.get(p, "?") for p in idres["out_of_scope"]),
            "The content seems to promote a project this account has not been given access to.",
            "Remove that project, or ask the company to grant access."))
    elif state == "SELECTED":
        rep["findings"].append(make_finding(
            "SUPERVISION", "LOW", "IDENTITY_WEAK", 0, names.get(idres["project_ids"][0], ""),
            "The content never names the project, so the project could only be taken from your selection.",
            "A person should confirm this video is about the selected project."))
    if idres["out_of_scope"] and state not in ("NOT_AUTHORIZED",):
        rep["findings"].append(make_finding(
            "SUPERVISION", "HIGH", "UNAUTHORIZED_PROJECT", 0, ", ".join(names.get(p, "?") for p in idres["out_of_scope"]),
            "The content also mentions a project this account has not been given access to.",
            "Remove that project, or ask the company to grant access."))

    if not rep["needs_confirmation"] and idres["project_ids"]:
        by_proj, unassigned = RE.assign_segments(segs, caption_parts, idres, all_p, screen_lines)
        claims, used = RE.validate(by_proj, all_p, THRESHOLD, reg.get("domain", "property"))
        rep["claims"], rep["facts_used"] = claims, used
        for c in claims:
            if c["verdict"] != RE.VERIFIED:
                rep["findings"].append(RE.claim_to_finding(c))
        for src_, t_, conf_, text_ in unassigned:
            if extract_prices(text_) or RE.AREA_RE.search(norm(text_)):
                rep["findings"].append(make_finding(
                    "SUPERVISION", "MEDIUM", "PROJECT_UNCERTAIN", t_, text_[:80],
                    "A price or area was mentioned, but it could not be linked to one project.",
                    "A person should check which project this refers to.", conf_, src_))

    rep["passed"] = sum(1 for c in rep["claims"] if c["verdict"] == RE.VERIFIED)
    speech = bool(segs)
    if kind == "video":
        checks.append(("Spoken claims", "done" if speech else "incomplete",
                       "Speech transcribed and checked." if speech else "No speech could be detected, so spoken claims were not checked."))
    else:
        n_lines = len(screen_lines)
        what = {"image": "Text in the image", "document": "Text in the document"}.get(kind, "Text")
        checks.append((what, "done" if n_lines else "incomplete",
                       f"{n_lines} line(s) of text read and checked." if n_lines else
                       ("No text could be read." if screen is not None else "Text could not be read on this server (OCR unavailable).")))
    if is_link:
        has_cap = bool(caption.strip())
        checks.append(("Post title and description", "done" if has_cap else "incomplete",
                       "Checked." if has_cap else "No title or description was available."))
    checks.append(("Project facts (price, area, bathrooms, possession, RERA, offers, distance)"
                   if reg.get("domain", "property") == "property" else "Product facts (price and your own fact types)",
                   "done" if not rep["needs_confirmation"] and idres["project_ids"] else "pending",
                   "Checked against the approved facts of the identified project."
                   if idres["project_ids"] and not rep["needs_confirmation"] else "Waiting for the project to be confirmed."))
    if kind != "video":
        pass
    elif screen is None:
        checks.append(("On-screen text", "not_available",
                       "Not analysed. This file has no video, or on-screen reading was off or unavailable."))
    elif screen.get("partial"):
        checks.append(("On-screen text", "incomplete",
                       f"Only {screen['frames']} of {screen['total']} frames were read in the time allowed."))
        rep["findings"].append(make_finding(
            "SUPERVISION", "MEDIUM", "SCREEN_PARTIAL", 0, f"{screen['frames']}/{screen['total']} frames",
            "Not every frame could be read in the time allowed, so some on-screen text may not have been checked.",
            "A person should watch the rest of the video."))
    else:
        checks.append(("On-screen text", "done",
                       f"{screen.get('frames', 0)} frames read (2 per second plus every scene change); "
                       f"{len(screen_lines)} distinct text lines found."))
    spoken_p = {p["value"] for s in segs for p in extract_prices(s["text"])}
    shown_p = {p["value"] for l in screen_lines for p in extract_prices(l["text"])}
    if spoken_p and shown_p and not (spoken_p & shown_p):
        rep["findings"].append(make_finding(
            "SUPERVISION", "HIGH", "VOICE_SCREEN_MISMATCH", 0,
            "voice: " + ", ".join(fmt_money(v) for v in sorted(spoken_p)) + " / screen: " + ", ".join(fmt_money(v) for v in sorted(shown_p)),
            "The price spoken in the video is different from the price shown on screen.",
            "Make the voice and the on-screen price the same, and match the approved price."))
    if kind == "video":
        checks.append(("Voice versus screen", "done" if (spoken_p and shown_p) else "incomplete",
                       "Spoken and on-screen prices compared." if (spoken_p and shown_p)
                       else "Needs both a spoken price and an on-screen price to compare."))
    checks.append(("RERA authoritative verification", "not_available",
                   "Not available. A RERA number is only compared with the ProofGate registry unless an administrator has recorded an official check."))
    rep["checks"] = checks

    if use_lessons:
        apply_lessons(rep, brand_id)
    if kind != "video" and not screen_lines:
        rep["findings"].append(make_finding(
            "SUPERVISION", "MEDIUM", "NO_TEXT_FOUND", 0, "-",
            "No text could be read from this file, so nothing was checked.", "A person should look at the file."))
    elif kind == "video" and not segs:
        rep["findings"].append(make_finding(
            "SUPERVISION", "MEDIUM", "NO_SPEECH_DETECTED", 0, "-",
            "No speech could be detected in this file.", "A human should check the file."))
    elif (not rep["needs_confirmation"] and rep["passed"] == 0
          and not any(f["status"] == "FLAG" for f in rep["findings"])
          and not any(f["type"] == "NO_VERIFIABLE_CLAIM" for f in rep["findings"])):
        rep["findings"].append(make_finding(
            "SUPERVISION", "LOW", "NO_VERIFIABLE_CLAIM", 0, "-",
            "Nothing in this content could be matched against approved facts, so nothing was verified.",
            "A person should confirm that no price or fact needs checking."))
    # reliability across voices: very unclear speech is never auto-approved
    if segs:
        confs = [float(x.get("conf", 1.0)) for x in segs]
        avg = sum(confs) / len(confs)
        low = sum(1 for c_ in confs if c_ < 0.5)
        rep["voice"] = {"avg": round(avg, 2), "low_lines": low, "lines": len(confs)}
        clear = avg >= VOICE_MIN_AVG and low / len(confs) <= VOICE_MAX_LOW
        rep["checks"].append(("Speech clarity", "done" if clear else "incomplete",
                              f"Average recognition {round(avg * 100)}%, {low} of {len(confs)} lines unclear."))
        if not clear:
            rep["findings"].append(make_finding(
                "SUPERVISION", "MEDIUM", "SPEECH_UNCLEAR", 0, f"{round(avg * 100)}% average recognition",
                "The speech was hard to recognise (noise, accent or low volume), so the transcript may contain mistakes.",
                "A person should listen to the video before it is approved.", avg))
    finish_report(rep)
    return rep


def finish_report(rep):
    """Show repeated advice once, number the findings, set the verdict. Safe to call again after adding findings."""
    seen_notes, kept = set(), []
    for f in rep["findings"]:
        if f["status"] == "NOTE":
            k = (f["type"], f["evidence"], f.get("source"))
            if k in seen_notes:
                continue
            seen_notes.add(k)
        kept.append(f)
    rep["findings"] = kept
    for i_, f in enumerate(rep["findings"]):
        f["i"] = i_
    finalize(rep)
    # Confirm project only when there is no confirmed violation yet — bans/wrong prices still reject first.
    if (rep["needs_confirmation"]
            and not any(f["severity"] == "CRITICAL" or f["status"] == "FLAG" for f in rep["findings"])):
        rep["verdict"] = "CONFIRM - project needs confirming"


def llm_ready():
    return LLM.configured()


def attach_default_suggestions(rep, reg):
    """Pre-fill terminology replacements (and offline rewrites for banned/unsupported wording) so creators see a fix without an extra click."""
    sugg = rep.setdefault("suggestions", {})
    for f in rep.get("findings", []):
        i = f.get("i")
        if i is None or str(i) in sugg or f.get("type") not in ("BANNED_PHRASE", "UNSUPPORTED_CLAIM", "TERMINOLOGY", "TONE"):
            continue
        sentence = LRN._sentence_for(rep, f) or str(f.get("evidence") or "")
        if f["type"] == "TERMINOLOGY":
            prefer = ""
            for rule in reg.get("terminology", []):
                a_, _, b_ = norm(rule).partition("=>")
                if a_.strip().lower() == str(f["evidence"]).lower():
                    prefer = b_.strip()
            text = RW.replace_term(sentence, str(f["evidence"]), prefer)
            sugg[str(i)] = {"sentence": sentence, "rewrite": text, "by": "rule",
                            "error": None if text else "No preferred wording is set for this term."}
        elif f["type"] in ("BANNED_PHRASE", "UNSUPPORTED_CLAIM", "TONE"):
            text, _err = RW.demo_rewrite(sentence, str(f["evidence"]), f.get("explanation", ""), reg)
            low_t = norm(text or "").lower()
            still_risky = text and (any(w in low_t for w in UNSUPPORTED) or
                                    any(t_.strip() and t_.strip().lower() in low_t for t_ in reg.get("avoid_tone", [])))
            if text and not still_risky:   # only a clean sentence with nothing else flagged in it is offered
                sugg[str(i)] = {"sentence": sentence, "rewrite": text, "by": "rule", "error": None}
    RW.attach_counterfactuals(rep, reg)
    # Persist explainable Brand Risk Radar on the report for the review UI.
    risk = GOV.compute_risk(rep)
    rep["brand_risk"] = risk


def add_ai_review(rep, brand_id, reg):
    """Run the AI reviewer on the finished report. Never raises and never changes a verdict on its own:
    paraphrase matches become 'needs a human check', everything else is advice."""
    try:
        units = AIR.units_from(rep.get("inputs", {}))
        result, state = AIR.get_or_run(brand_id, units, reg)
        rep["ai_review"] = {"state": state, "text": AIR.STATE_TEXT.get(state, ""),
                            "why": AIR.last_reason if state == "error" else "",
                            "summary": (result or {}).get("summary", ""),
                            "summary_en": (result or {}).get("summary_en", ""),
                            "tone_consistent": (result or {}).get("tone_consistent", True)}
        for f in AIR.findings_for(result, brand_id, make_finding):
            rep["findings"].append(f)
        n = sum(1 for f in rep["findings"] if f.get("ai"))
        rep["checks"].append(("AI review (paraphrase, tone, terminology, clarity)",
                              "done" if state in ("fresh", "cached") else "not_available",
                              AIR.STATE_TEXT.get(state, "") + (f" {n} point(s) raised." if n else "")))
        finish_report(rep)
    except Exception:
        rep["ai_review"] = {"state": "error", "text": AIR.STATE_TEXT["error"], "summary": "", "tone_consistent": True}
    return rep


def status_of(rep):
    """Turn a finished report into a status. Approval needs certain identity, a verified claim and no open issue."""
    if rep["verdict"].startswith("BLOCKED"):
        return "BLOCKED"
    if rep["flags"]:
        return "REJECTED"
    if rep.get("needs_confirmation"):
        return "NEEDS_CONFIRMATION"
    if rep["supervision"]:
        return "SUPERVISION"
    ident = rep.get("identity", {}).get("state")
    if ident in ("MATCHED", "MULTIPLE", "CONFIRMED") and rep.get("passed", 0) >= 1:
        return "AUTO_APPROVED"
    return "SUPERVISION"


def allowed_brand(u, brand_id):
    return bool(q("SELECT 1 FROM memberships WHERE user_id=? AND brand_id=?", (u["id"], brand_id)))


def store_projects(sid, rep, actor):
    ex("DELETE FROM submission_projects WHERE sub_id=?", (sid,))
    for pid in rep.get("project_ids", []):
        ex("INSERT INTO submission_projects (sub_id, project_id, identity_state, evidence, confirmed_by) VALUES (?,?,?,?,?)",
           (sid, pid, rep.get("identity", {}).get("state"),
            rep.get("identity", {}).get("evidence", {}).get(str(pid), ""),
            actor if rep.get("identity", {}).get("state") == "CONFIRMED" else None))


def review_submission(u, brand_id, path, sha, filename, language, source_url=None, caption="", hint_pid=None,
                      notify=True, alt_text=""):
    """Review one file, then delete the uploaded copy. Only the report, transcript and file hash are kept, so the
    file can still be verified later by its hash, and uploads do not fill the disk."""
    try:
        sid, msg = _review_submission(u, brand_id, path, sha, filename, language, source_url, caption, hint_pid,
                                     alt_text=alt_text)
        if sid and notify:
            notify_result(sid)
        return sid, msg
    finally:
        remove_upload(path)


def remove_upload(path):
    if os.environ.get("KEEP_UPLOADS") == "1":
        return
    try:
        p = Path(path).resolve()
        if UPLOAD_DIR.resolve() in p.parents and p.is_file():
            p.unlink()
    except Exception:
        pass


def sweep_uploads(max_age_hours=24):
    """Delete leftover uploads (from crashes) older than a day, except files still waiting in the bulk queue."""
    if os.environ.get("KEEP_UPLOADS") == "1" or not UPLOAD_DIR.exists():
        return 0
    try:
        waiting = {str(Path(r["path"]).resolve()) for r in q("SELECT path FROM jobs WHERE status IN ('QUEUED','PROCESSING')")}
    except Exception:
        waiting = set()
    cutoff, n = time.time() - max_age_hours * 3600, 0
    for f in UPLOAD_DIR.iterdir():
        try:
            if f.is_file() and f.stat().st_mtime < cutoff and str(f.resolve()) not in waiting:
                f.unlink()
                n += 1
        except Exception:
            pass
    return n


def _review_submission(u, brand_id, path, sha, filename, language, source_url=None, caption="", hint_pid=None,
                       alt_text=""):
    """Review one file and store the result. Returns (submission_id, None) or (None, message)."""
    brand = q("SELECT * FROM brands WHERE id=?", (brand_id,))[0]
    reg = json.loads(brand["registry"])
    if not RE.authorized_projects(u["id"], brand_id):
        return None, (f"You have not been given access to any {brand['name']} project yet. "
                      "Ask the company to grant you access, then submit again.")
    if hint_pid and not RE.can_use_project(u["id"], hint_pid):
        return None, "You do not have access to that project."
    try:
        kind = FMT.kind_of(path)
        if kind == "image":
            segs, lines = [], FMT.read_image(path)
            screen = {"lines": lines, "frames": 1, "total": 1, "partial": False} if lines is not None else None
        elif kind == "document":
            segs = []
            screen = {"lines": FMT.read_document(path), "frames": 0, "total": 0, "partial": False}
        else:
            segs = transcribe_file(path, language, glossary_for(reg, brand_id, u["id"]))
            screen = None if source_url else OCR.read_screen(path, MAX_SECONDS)
        rep = analyze(u, brand_id, segs, caption, reg, hint_pid, is_link=bool(source_url) and kind == "video", screen=screen,
                      kind=kind)
        lines = (screen or {}).get("lines") or []
        af, ac = AST.check_content(reg, make_finding, path=path if kind == "image" else None,
                                   lines=lines, segments=segs, caption=caption, alt_text=alt_text or "",
                                   kind=kind)
        if af or ac:
            rep["findings"] += af
            rep["checks"] += ac
            rep.setdefault("inputs", {})["alt_text"] = (alt_text or "")[:500]
            finish_report(rep)
        add_ai_review(rep, brand_id, reg)
        attach_default_suggestions(rep, reg)
    except Exception as ex_:
        msg = str(ex_) if isinstance(ex_, (ValueError, RuntimeError)) else "Something went wrong while reviewing this file."
        return None, msg

    dup = q("SELECT id FROM submissions WHERE sha256=? AND brand_id=? ORDER BY id LIMIT 1", (sha, brand_id))
    if dup:
        rep["duplicate_of"] = dup[0]["id"]
    status = status_of(rep)
    approval = new_approval_id() if status == "AUTO_APPROVED" else None
    sid = ex("""INSERT INTO submissions (user_id, brand_id, filename, sha256, language, status, verdict, report,
                created_at, approval_id, source_url) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
             (u["id"], brand_id, filename, sha, language, status, rep["verdict"],
              json.dumps(rep, ensure_ascii=False), datetime.now().strftime("%Y-%m-%d %H:%M"),
              approval, source_url))
    store_projects(sid, rep, u["name"])
    record_lessons(sid, rep, brand_id)
    how = "SUBMITTED_LINK" if source_url else "SUBMITTED"
    log(sid, u["name"], how, f"{filename} for {brand['name']}", brand_id)
    log(sid, "ProofGate engine", "AUTO_REVIEW",
        f"{rep['verdict']} ({rep['flags']} flags, {rep['supervision']} to check). Identity: {rep['identity']['state']}", brand_id)
    if dup:
        log(sid, "ProofGate engine", "DUPLICATE_FOUND", f"Identical file already submitted as #{dup[0]['id']}", brand_id)
    if approval:
        log(sid, "ProofGate engine", "AUTO_APPROVED", f"{approval} (policy {RE.POLICY_VERSION})", brand_id)
    return sid, None


def run_review(u, brand_id, path, sha, filename, language, source_url=None, caption="", hint_pid=None, alt_text=""):
    sid, msg = review_submission(u, brand_id, path, sha, filename, language, source_url, caption, hint_pid,
                                 alt_text=alt_text)
    return err_page(u, msg) if msg else RedirectResponse(f"/s/{sid}", 303)


# ------------------------------------------------------------- result / review
TYPE_LABEL = {
    "PRICE_MISMATCH": "Price does not match the approved price",
    "PRICE_UNIT_CHECK": "Possible unit or transcription error",
    "PRICE_LOW_CONFIDENCE": "Price heard with low confidence",
    "PRICE_NOT_IN_REGISTRY": "Price is not close to any approved price",
    "UNCLEAR_AMOUNT": "Amount could not be read",
    "BANNED_PHRASE": "Banned phrase used",
    "CONFIDENTIAL_DATA": "Confidential information mentioned",
    "UNKNOWN_CONTACT": "Contact detail not on the approved list",
    "UNSUPPORTED_CLAIM": "Claim needs supporting evidence",
    "NO_SPEECH_DETECTED": "No speech detected",
    "NO_VERIFIABLE_CLAIM": "Nothing could be verified",
    "AREA_CHECK": "Area does not match the approved area",
    "BATHROOMS_CHECK": "Bathroom count does not match",
    "POSSESSION_CHECK": "Possession claim needs attention",
    "RERA_CHECK": "RERA number needs attention",
    "OFFER_CHECK": "Offer claim needs attention",
    "OFFER_DATE_CHECK": "Offer advertised past its approved end date",
    "DISTANCE_CHECK": "Distance claim does not match",
    "BOOKING_CHECK": "Booking amount does not match",
    "UNAUTHORIZED_PROJECT": "Project this account cannot promote",
    "PROJECT_UNCERTAIN": "Could not link a claim to one project",
    "IDENTITY_WEAK": "Project not named in the content",
    "CUSTOM_CHECK": "Product fact does not match the approved value",
    "BANNED_PHRASE_LIKELY": "Looks like a banned phrase (misread)",
    "PROMPT_INJECTION": "Hidden instruction aimed at an AI reviewer",
    "CONFIDENTIAL_LIKELY": "Confidential figure mentioned",
    "LOW_CONTRAST": "Text is hard to read (low contrast)", "SMALL_TEXT": "Text smaller than the brand minimum",
    "OFF_PALETTE": "Colour outside the brand palette", "LOGO_MISSING": "Brand logo not found", "NO_TEXT_FOUND": "No text found",
    "OFF_BRAND_COLOR": "Off-brand colour named in copy", "LOGO_MENTION_MISSING": "Brand/logo name missing from copy",
    "VISUAL_DONT": "Matches a brand visual don’t", "FONT_OFF_BRAND": "Font name not on the brand list",
    "ALL_CAPS": "Shouty ALL CAPS hurts readability", "WALL_OF_TEXT": "Long block with little punctuation",
    "COLOR_ONLY_CUE": "Instruction relies on colour alone", "UNCLEAR_CTA": "Vague call to action",
    "MISSING_ALT": "Image missing alt text / description",
    "TERMINOLOGY": "Preferred wording", "TONE": "Tone of voice", "SPEECH_UNCLEAR": "Speech was hard to recognise",
    "BANNED_PARAPHRASE": "Same meaning as a banned phrase (AI)", "AI_TONE": "Tone (AI review)",
    "AI_TERMINOLOGY": "Terminology (AI review)", "AI_CLARITY": "Hard to follow (AI review)",
    "AI_ADVICE": "Claim may need evidence (AI review)", "AI_LOWCONF": "Words that may be misheard (AI review)",
}


def real_email(addr):
    a = (addr or "").lower()
    return bool(a) and not a.endswith(".test") and not a.endswith(".example") and "@" in a


# ---- email notifications
def send_later(to, subject, text):
    """Send in the background so a slow email service never slows the page. Fake demo addresses are skipped."""
    if not real_email(to) or not mailer.configured():
        return
    if os.environ.get("MAIL_SYNC") == "1":       # tests
        mailer.send(to, subject, text)
        return
    threading.Thread(target=mailer.send, args=(to, subject, text), daemon=True).start()


NOTE_STATUS = {
    "AUTO_APPROVED": "was approved", "APPROVED": "was approved by a reviewer", "REJECTED": "was rejected",
    "REJECTED_FINAL": "was rejected by a reviewer", "BLOCKED": "was blocked (confidential information)",
    "SUPERVISION": "needs a person to check it", "NEEDS_CONFIRMATION": "needs you to confirm the project or product",
}


def _sub_summary(s, rep):
    lines = []
    for f in rep.get("findings", []):
        if f["status"] in ("FLAG", "SUPERVISION") and not f.get("dismissed"):
            lines.append(f"- {TYPE_LABEL.get(f['type'], f['type'])}: {str(f['evidence'])[:80]}")
    return "\n".join(lines[:6])


def notify_result(sid, decided_by="", note=""):
    s = get_sub(sid)
    if not s:
        return
    owner = q("SELECT * FROM users WHERE id=?", (s["user_id"],))
    rep = rep_of(s)
    what = NOTE_STATUS.get(s["status"])
    if owner and what and int(owner[0]["notify"] if owner[0]["notify"] is not None else 1):
        reasons = _sub_summary(s, rep)
        body = (f"Hello {owner[0]['name']},\n\nYour submission \"{s['filename']}\" {what}."
                + (f"\nDecided by {decided_by}." if decided_by else "")
                + (f"\nReviewer's note: {note}" if note else "")
                + (f"\n\nWhat to look at:\n{reasons}" if reasons and s["status"] not in ("AUTO_APPROVED", "APPROVED") else "")
                + f"\n\nOpen the full result: {os.environ.get('PUBLIC_URL', '').rstrip('/')}/s/{sid}\n")
        send_later(owner[0]["email"], f"ProofGate: \"{s['filename']}\" {what}", body)
    if s["status"] == "SUPERVISION" and not decided_by:
        notify_builders(sid, "supervision")


def notify_builders(sid, why):
    s = get_sub(sid)
    if not s:
        return
    who = q("SELECT name FROM users WHERE id=?", (s["user_id"],))
    text = {"supervision": "needs a person to check it", "dispute": "was disputed by the creator"}[why]
    for b in q("SELECT * FROM users WHERE role='admin' AND brand_id=?", (s["brand_id"],)):
        if int(b["notify"] if b["notify"] is not None else 1):
            send_later(b["email"], f"ProofGate: a submission {text}",
                       f"\"{s['filename']}\" from {who[0]['name'] if who else 'a creator'} {text}.\n\n"
                       f"Open it: {os.environ.get('PUBLIC_URL', '').rstrip('/')}/s/{sid}\n")
