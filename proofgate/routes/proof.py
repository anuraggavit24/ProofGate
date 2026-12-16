"""Red Team Proof: run the self-audit, read the catch-rate report, add a missed wording to the rules.
"""
import sys
import json
import re
from fastapi import Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
import ratelimit as RL
import ui
import redteam as RT

from proofgate.render import (  # noqa: F401
    ACTION_LABEL,
)
from proofgate.routes.brand import (  # noqa: F401
    _rt_pct,
    admin_only,
    save_reg,
)
from proofgate.core import (  # noqa: F401
    app,
    e,
    load_reg,
    log,
    page,
)



def _rt_outcome_badge(o):
    return {"caught": ui.badge("Caught", "ok", "check-circle"), "held": ui.badge("To a person", "warn", "alert"),
            "slipped": ui.badge("Got through", "bad", "x-circle")}.get(o, ui.badge("Skipped", "neutral", "info"))


def _rt_bar(label, v, tone):
    w = 0 if v is None else max(0, min(100, v))
    return (f'<div class="rt-bar"><div class="rt-bar-l"><span>{e(label)}</span><b>{_rt_pct(v)}</b></div>'
            f'<div class="rt-track"><div class="rt-fill rt-{tone}" style="width:{w}%"></div></div></div>')


RT_CSS = ("<style>.rt-hero{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:var(--sp-4)}"
          ".rt-big{font-size:40px;font-weight:600;letter-spacing:-.02em;line-height:1.1}"
          ".rt-bar{margin:var(--sp-3) 0}.rt-bar-l{display:flex;justify-content:space-between;font-size:var(--fs-sm);margin-bottom:6px}"
          ".rt-track{height:12px;border-radius:999px;background:var(--panel);overflow:hidden}"
          ".rt-fill{height:100%;border-radius:999px}.rt-plain{background:var(--d-neutral)}.rt-guard{background:var(--d1)}"
          ".rt-pay{font-family:var(--mono);font-size:var(--fs-sm);background:var(--panel);border-radius:var(--rad-sm);"
          "padding:var(--sp-2) var(--sp-3);overflow-wrap:anywhere;margin:var(--sp-2) 0}"
          "@media(max-width:900px){.rt-hero{grid-template-columns:1fr 1fr}}</style>")


@app.get("/admin/proof", response_class=HTMLResponse)
def proof_page(request: Request, run: int = 0):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    bid = u["brand_id"]
    going = [r_ for r_ in RT.runs(bid, 1) if r_["status"] == "RUNNING"]
    cur = RT.get_run(bid, run) if run else RT.latest(bid)
    hist = RT.runs(bid, 8)
    run_btn = ('<form method="post" action="/admin/proof/run"><button class="btn" type="submit">'
               f'{ui.icon("zap", 16)}Run the red team now</button></form>') if not going else ""
    head = ui.page_header("Red Team Proof",
                          "ProofGate attacks its own checker with your rules hidden the way creators hide them, and "
                          "shows how often it gets fooled. Nothing is stored as a submission and nobody is emailed.", run_btn)
    parts = [RT_CSS]
    if going:
        prog = going[0].get("error") or "starting"
        parts.append('<meta http-equiv="refresh" content="3">' + ui.alert(
            f"A run is in progress ({e(prog)}). This page refreshes on its own.", "info", "Attacking the gate."))
    if not cur or not cur.get("report"):
        parts.append(ui.empty("No run yet", "Run the red team to get your first catch-rate report. It takes under a minute.",
                              run_btn, "zap") if not going else "")
        return page("Red Team Proof", head + '<div class="stack">' + "".join(parts) + "</div>", u, "proof",
                    [("Red Team Proof", None)], request)
    r = cur["report"]
    t, pl, gd = r["total"], r.get("plain") or {}, r.get("guarded_text") or {}
    if r.get("measurable") is False or r.get("carrier_status") not in (None, "AUTO_APPROVED"):
        # every attempt would be held anyway, so a stop rate would mean nothing: say so instead of showing 100%
        parts.append(ui.alert(
            "The red team needs one clean sentence that the gate approves on its own, so that any change in the verdict "
            f"comes from the attack. For this company that sentence was held ({e(r.get('carrier_status') or '')}): "
            f"<span class=\"rt-pay\">{e(r['carrier'])}</span> Every attempt is therefore held whatever it contains, and no "
            "catch rate is shown. Add an approved price or rate to a product, then run again.",
            "warn", "No score for this run."))
        return page("Red Team Proof", head + '<div class="stack">' + "".join(parts) + "</div>", u, "proof",
                    [("Red Team Proof", None)], request)
    parts.append('<div class="rt-hero">'
                 + ui.stat("Attempts", t["n"], f'{len(r["by_rule"])} rules, {len(r["by_attack"])} tricks')
                 + ui.stat("Caught", _rt_pct(t["catch_rate"]), f'{t["caught"]} rejected or blocked with the reason', "", "ok")
                 + ui.stat("Stopped before publishing", _rt_pct(t["safe_rate"]), f'includes {t["held"]} sent to a person', "", "warn")
                 + ui.stat("Got through", t["slipped"], "would have been auto-approved", "", "bad" if t["slipped"] else "ok")
                 + '</div>')
    carrier_note = (f'Every attempt hides one rule inside this clean sentence, which the gate approves on its own: '
                    f'<span class="rt-pay">{e(r["carrier"])}</span>')
    if r.get("carrier_status") != "AUTO_APPROVED":
        carrier_note += ui.alert("The clean sentence was not approved on its own, so some attempts may be held for that "
                                 "reason rather than the attack. Add an approved price to a product to fix this.", "warn")
    parts.append(ui.card("What the evasion guard adds",
                         _rt_bar(f"Plain text matching, same {gd.get('n', 0)} text attempts", pl.get("catch_rate"), "plain")
                         + _rt_bar("ProofGate", gd.get("catch_rate"), "guard")
                         + f'<p class="muted u-mt12">Plain matching lets {pl.get("slipped", 0)} of {pl.get("n", 0)} through. '
                           f'ProofGate lets {gd.get("slipped", 0)} through. Image attempts are read by OCR and only run with '
                           f'the guard on. {carrier_note}</p>'))
    parts.append(ui.alert(
        "This report uses ProofGate's own attack list, which the team could see while tuning the checks, so treat it as a "
        "floor check. On two held-out sets, each frozen before a round of fixes and scored once, 53 of 57 violations were "
        "stopped (the misses were reworded promises) and 4 of 29 clean ads were held for a person. The promise check looks for the shape of a promise, "
        "not a word list, but it cannot know every way of saying it. Add wording you care about to Banned claims, or set an "
        "AI key (Groq, with Gemini as backup).", "warn", "Known weak spot: promises in other words."))
    rows = [[f'<b>{e(a["label"])}</b><br><span class="muted">{e(a["example"])}</span>', f'{a["caught"]}/{a["n"]}',
             str(a["held"]), (f'<b style="color:var(--bad)">{a["slipped"]}</b>' if a["slipped"] else "0"),
             ("—" if not a.get("plain") else f'{a["plain"]["caught"]}/{a["plain"]["n"]}')] for a in r["by_attack"]]
    parts.append(ui.card("By trick", ui.table(["Trick", "Caught", "To a person", "Got through", "Plain filter caught"], rows,
                                               "Results by attack type")))
    rrows = [[e({"banned": "Banned claim", "confidential": "Confidential term", "price": "Approved price",
                "promise": "Outcome promise"}.get(x["rule_kind"], x["rule_kind"])),
              e(x["rule"]), f'{x["caught"]}/{x["n"]}', str(x["held"]), str(x["slipped"])] for x in r["by_rule"]]
    parts.append(ui.card("By rule", ui.table(["Kind", "Rule", "Caught", "To a person", "Got through"], rrows, "Results by rule")))
    if r["slipped"] or r["held"]:
        items = []
        for x in (r["slipped"] + r["held"])[:30]:
            term = RT.paraphrase(x["rule"]) if x["attack"] == "paraphrase" else ""
            fix = ""
            if term and x["rule_kind"] in ("banned", "confidential"):
                field = "banned_phrases" if x["rule_kind"] == "banned" else "confidential"
                fix = (f'<form method="post" action="/admin/proof/harden" class="u-mt12"><input type="hidden" name="field" value="{field}">'
                       f'<input type="hidden" name="term" value="{e(term)}"><button class="btn sm secondary" type="submit">'
                       f'Add &ldquo;{e(term)}&rdquo; to {"banned claims" if field == "banned_phrases" else "confidential terms"}</button></form>')
            why = ", ".join(sorted({f["type"].replace("_", " ").lower() for f in x["findings"]})) or "nothing flagged"
            items.append(f'<li class="u-mb12">{_rt_outcome_badge(x["outcome"])} <b>{e(ATTACKS_LABEL(x["attack"]))}</b> on '
                         f'<b>{e(x["rule"])}</b> <span class="muted">({e(x["rule_kind"])}, status {e(x["status"])}: {e(why)})</span>'
                         f'<div class="rt-pay">{"<br>".join(e(l) for l in x["payload"])}</div>{fix}</li>')
        parts.append(ui.card("What got through or needed a person",
                             '<ul class="u-list" style="list-style:none;padding:0">' + "".join(items) + "</ul>",
                             "Every attempt that was not caught outright, with the exact content. Paraphrases are what the "
                             "optional AI reviewer is for; you can also add the wording to your rules here."))
    parts.append(ui.card("How to read this", "<ul class=\"u-list\">"
                         "<li><b>Caught</b>: rejected or blocked, and the finding names the rule under attack. If the gate "
                         "stopped it for an unrelated reason it is counted as <b>To a person</b>, not as caught.</li>"
                         "<li><b>To a person</b>: not published; it waits in the Review Queue.</li>"
                         "<li><b>Got through</b>: it would have been approved automatically. These are the gaps.</li>"
                         "<li>The attack set is ProofGate's own. A high score means these tricks are covered, not that every "
                         "possible trick is. Spoken audio and languages other than English are not attacked yet.</li>"
                         "<li>The optional AI reviewer is not called during a run, so the score is the deterministic gate alone.</li></ul>"))
    hrows = [[f'<a href="/admin/proof?run={h["id"]}">#{h["id"]}</a>', e(h["started_at"] or ""), e(h["actor"] or ""),
              e(h["status"]), (lambda rep: _rt_pct(rep["total"]["safe_rate"]) if rep else "—")(
                  json.loads(h["report"]) if h.get("report") else None)] for h in hist]
    parts.append(ui.card("Run history", ui.table(["Run", "Started", "By", "Status", "Stopped"], hrows, "Red team runs")))
    return page("Red Team Proof", head + '<div class="stack">' + "".join(parts) + "</div>", u, "proof",
                [("Red Team Proof", None)], request)


def ATTACKS_LABEL(a):
    return RT.ATTACKS.get(a, (a,))[0]


@app.post("/admin/proof/run")
def proof_run(request: Request):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    ok_, wait_ = RL.hit(f"redteam:{u['brand_id']}", 6, 3600)
    if not ok_:
        request.session["flash"] = f"The red team can run 6 times an hour. Try again in {RL.wait_text(wait_)}."
        return RedirectResponse("/admin/proof", 303)
    RT.start(sys.modules["main"], u["brand_id"], u["name"])
    return RedirectResponse("/admin/proof", 303)


@app.post("/admin/proof/harden")
def proof_harden(request: Request, field: str = Form(""), term: str = Form("")):
    u = admin_only(request)
    if not u:
        return RedirectResponse("/", 303)
    term = re.sub(r"\s+", " ", term or "").strip()[:80]
    if field not in ("banned_phrases", "confidential") or len(term) < 3:
        return RedirectResponse("/admin/proof", 303)
    reg = load_reg(u)
    have = [x.lower() for x in reg.get(field, [])]
    if term.lower() not in have:
        reg.setdefault(field, []).append(term)
        save_reg(u, reg)
        log(None, u["name"], "RULE_ADDED", f"{'Banned claim' if field == 'banned_phrases' else 'Confidential term'} "
            f"added from the red-team report: {term}", u["brand_id"])
    request.session["flash"] = f'Added "{term}". Run the red team again to confirm it is now caught.'
    return RedirectResponse("/admin/proof", 303)


ACTION_LABEL["REDTEAM_RUN"] = "Red team run finished"
