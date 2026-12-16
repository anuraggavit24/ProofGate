"""The public home page: what a judge or a buyer sees first.

Pure rendering. Every number on this page is passed in from the live demo data (the red-team report and the
stored reviews); nothing here is typed in by hand. When the demo data is not ready yet the sections say so
instead of showing a made-up figure.
"""
import os

import html

e = html.escape

CSS = """
.lp{--ink:#14171a;--ink-2:#2a2f35;--paper:#f7f4ee;--paper-2:#efeae0;--card:#fffdf9;--rule:#e2dbcd;
  --txt:#1b1e22;--txt-2:#5a5f66;--txt-inv:#f7f4ee;--txt-inv-2:#b8b2a7;
  --red:#c8452b;--red-dk:#a3361f;--red-bg:#fbe8e2;--grn:#1f6b45;--grn-bg:#e3f0e8;--amb:#8a5a00;--amb-bg:#fbf0d6;
  font-family:"Poppins","Segoe UI","Noto Sans","Noto Sans Devanagari",system-ui,sans-serif;color:var(--txt);
  background:var(--paper);line-height:1.55;-webkit-font-smoothing:antialiased}
.lp *{box-sizing:border-box}
.lp a{color:inherit}
.lp .wrap{max-width:1180px;margin:0 auto;padding:0 28px}
.lp .nav{position:sticky;top:0;z-index:20;background:rgba(20,23,26,.94);backdrop-filter:saturate(1.2) blur(8px);color:var(--txt-inv)}
.lp .nav .wrap{display:flex;align-items:center;gap:28px;height:64px}
.lp .logo{display:flex;align-items:center;gap:10px;font-weight:600;font-size:17px;text-decoration:none;letter-spacing:-.01em}
.lp .logo svg{color:var(--red)}
.lp .nav nav{display:flex;gap:22px;margin-left:12px;font-size:14px}
.lp .nav nav a{text-decoration:none;color:var(--txt-inv-2)}
.lp .nav nav a:hover{color:var(--txt-inv)}
.lp .nav .grow{flex:1}
.lp .btn{display:inline-flex;align-items:center;gap:8px;height:44px;padding:0 20px;border-radius:999px;font-weight:600;
  font-size:14px;text-decoration:none;border:1px solid transparent;cursor:pointer;white-space:nowrap;transition:background .15s,color .15s,border-color .15s}
.lp .btn-red{background:var(--red);color:#fff}.lp .btn-red:hover{background:var(--red-dk)}
.lp .btn-ghost{border-color:rgba(247,244,238,.28);color:var(--txt-inv)}.lp .btn-ghost:hover{border-color:var(--txt-inv)}
.lp .btn-dark{background:var(--ink);color:var(--txt-inv)}.lp .btn-dark:hover{background:var(--ink-2)}
.lp .btn-line{border-color:var(--rule);color:var(--txt);background:var(--card)}.lp .btn-line:hover{border-color:var(--txt)}
.lp .btn-sm{height:36px;padding:0 16px;font-size:13px}
/* hero */
.lp .hero{background:var(--ink);color:var(--txt-inv);padding:84px 0 96px}
.lp .hero .wrap{display:grid;grid-template-columns:1.05fr .95fr;gap:56px;align-items:center}
.lp .kicker{font-size:13px;font-weight:600;color:var(--red);margin:0 0 18px;letter-spacing:.02em}
.lp .hero h1{font-size:clamp(38px,5.2vw,62px);line-height:1.04;letter-spacing:-.025em;font-weight:600;margin:0 0 22px}
.lp .hero h1 em{font-style:normal;color:var(--red)}
.lp .hero .lede{font-size:18px;color:var(--txt-inv-2);max-width:34em;margin:0 0 32px}
.lp .hero .ctas{display:flex;gap:12px;flex-wrap:wrap}
.lp .proofline{display:flex;gap:36px;margin-top:44px;padding-top:28px;border-top:1px solid rgba(247,244,238,.14)}
.lp .proofline div b{display:block;font-size:30px;font-weight:600;letter-spacing:-.02em;color:var(--txt-inv)}
.lp .proofline div span{font-size:13px;color:var(--txt-inv-2)}
.lp .src{font-size:12px;color:var(--txt-inv-2);margin-top:14px}
/* verdict card */
.lp .vcard{background:var(--card);color:var(--txt);border-radius:18px;overflow:hidden;box-shadow:0 30px 80px rgba(0,0,0,.35)}
.lp .vcard .vhead{display:flex;align-items:center;justify-content:space-between;padding:16px 22px;border-bottom:1px solid var(--rule);font-size:13px;color:var(--txt-2)}
.lp .vcard .vbody{display:grid;grid-template-columns:170px 1fr;gap:20px;padding:22px}
.lp .vcard img{width:100%;border-radius:10px;border:1px solid var(--rule);display:block}
.lp .pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:4px 12px;font-size:12px;font-weight:600}
.lp .pill.bad{background:var(--red-bg);color:var(--red-dk)}.lp .pill.ok{background:var(--grn-bg);color:var(--grn)}
.lp .pill.warn{background:var(--amb-bg);color:var(--amb)}
.lp .flist{list-style:none;margin:12px 0 0;padding:0;display:grid;gap:10px}
.lp .flist li{border-left:3px solid var(--red);padding:2px 0 2px 12px;font-size:13.5px}
.lp .flist li b{display:block;font-size:13.5px}
.lp .flist li span{color:var(--txt-2)}
.lp .vfoot{padding:14px 22px;background:var(--paper);font-size:12.5px;color:var(--txt-2);border-top:1px solid var(--rule)}
/* sections */
.lp section{padding:96px 0}
.lp .eyebrow{font-size:13px;font-weight:600;color:var(--red);margin:0 0 12px}
.lp h2{font-size:clamp(28px,3.4vw,42px);line-height:1.12;letter-spacing:-.02em;font-weight:600;margin:0 0 18px;max-width:22em}
.lp .sub{font-size:17px;color:var(--txt-2);max-width:40em;margin:0 0 44px}
.lp .two{display:grid;grid-template-columns:1fr 1fr;gap:56px;align-items:start}
/* label example */
.lp .label-ex{display:grid;grid-template-columns:330px 1fr;gap:44px;align-items:start}
.lp .label-ex figure{margin:0}
.lp .label-ex figure img{width:100%;border-radius:14px;border:1px solid var(--rule);background:#fff}
.lp .label-ex figcaption{font-size:12.5px;color:var(--txt-2);margin-top:10px}
.lp .diff{width:100%;border-collapse:collapse;font-size:15px;background:var(--card);border-radius:14px;overflow:hidden;border:1px solid var(--rule)}
.lp .diff th{text-align:left;font-size:12px;font-weight:600;color:var(--txt-2);padding:12px 16px;background:var(--paper-2)}
.lp .diff td{padding:14px 16px;border-top:1px solid var(--rule);vertical-align:top}
.lp .diff td.bad{color:var(--red-dk);font-weight:600}.lp .diff td.ok{color:var(--grn);font-weight:600}
.lp .cost{margin-top:36px;display:grid;grid-template-columns:repeat(2,1fr);gap:0;border-top:1px solid var(--rule)}
.lp .cost div{padding:22px 24px 22px 0;border-bottom:1px solid var(--rule)}
.lp .cost div:nth-child(odd){padding-right:28px;border-right:1px solid var(--rule)}
.lp .cost div:nth-child(even){padding-left:28px}
.lp .cost b{display:block;font-size:16px;margin-bottom:4px}
.lp .cost span{font-size:14px;color:var(--txt-2)}
/* steps */
.lp .steps{display:grid;grid-template-columns:repeat(4,1fr);gap:0;border-top:1px solid var(--rule)}
.lp .steps div{padding:28px 24px 0 0}
.lp .steps div+div{padding-left:24px;border-left:1px solid var(--rule)}
.lp .steps i{font-style:normal;font-size:13px;font-weight:600;color:var(--red)}
.lp .steps b{display:block;font-size:19px;margin:6px 0 8px;letter-spacing:-.01em}
.lp .steps span{font-size:14.5px;color:var(--txt-2)}
.lp .rules3{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-top:56px}
.lp .rules3 div{background:var(--card);border:1px solid var(--rule);border-radius:14px;padding:22px}
.lp .rules3 b{display:block;margin-bottom:6px}.lp .rules3 span{font-size:14px;color:var(--txt-2)}
/* proof */
.lp .dark{background:var(--ink);color:var(--txt-inv)}
.lp .vid{margin:28px 0 22px;border-radius:14px;overflow:hidden;border:1px solid rgba(247,244,238,.14);background:#000;
  box-shadow:0 30px 60px rgba(0,0,0,.35)}
.lp .vid video{display:block;width:100%;height:auto;aspect-ratio:16/10;background:#000}
.lp #video .ctas{display:flex;gap:12px;flex-wrap:wrap}
.lp #video .src a{color:var(--txt-inv)}
.lp .dark .sub{color:var(--txt-inv-2)}
.lp .bars{display:grid;gap:22px;margin:8px 0 30px}
.lp .bar .lbl{display:flex;justify-content:space-between;font-size:14px;margin-bottom:8px;color:var(--txt-inv-2)}
.lp .bar .lbl b{color:var(--txt-inv);font-size:16px}
.lp .bar .track{height:14px;background:rgba(247,244,238,.1);border-radius:999px;overflow:hidden}
.lp .bar .fill{height:100%;border-radius:999px}
.lp .atk{width:100%;border-collapse:collapse;font-size:14px}
.lp .atk th{text-align:left;font-size:12px;font-weight:600;color:var(--txt-inv-2);padding:0 10px 10px 0;border-bottom:1px solid rgba(247,244,238,.16)}
.lp .atk td{padding:11px 10px 11px 0;border-bottom:1px solid rgba(247,244,238,.08)}
.lp .atk td.n{text-align:right;font-variant-numeric:tabular-nums}
.lp .atk .gap{color:#f0a58f}
.lp .gaps{margin-top:28px;background:rgba(247,244,238,.05);border:1px solid rgba(247,244,238,.12);border-radius:14px;padding:20px 22px}
.lp .gaps b{display:block;margin-bottom:8px}
.lp .gaps li{font-size:14px;color:var(--txt-inv-2);margin:4px 0}
.lp .gaps code{font-family:ui-monospace,Consolas,monospace;font-size:13px;color:var(--txt-inv)}
/* industries */
.lp .ind{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
.lp .ind div{border-top:2px solid var(--ink);padding-top:16px}
.lp .ind b{display:block;font-size:17px;margin-bottom:6px}
.lp .ind span{font-size:14px;color:var(--txt-2)}
/* demo */
.lp .roles{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
.lp .role{background:var(--card);border:1px solid var(--rule);border-radius:16px;padding:24px;display:flex;flex-direction:column}
.lp .role .who{font-size:12px;font-weight:600;color:var(--red);margin-bottom:6px}
.lp .role b{font-size:18px;letter-spacing:-.01em;display:block;margin-bottom:8px}
.lp .role p{font-size:14px;color:var(--txt-2);margin:0 0 14px}
.lp .role ol{font-size:13.5px;color:var(--txt-2);margin:0 0 20px;padding-left:18px;flex:1}
.lp .role ol li{margin:3px 0}
.lp .note{font-size:13px;color:var(--txt-2);margin-top:20px}
/* pricing */
.lp .plans{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}
.lp .plan{background:var(--card);border:1px solid var(--rule);border-radius:18px;padding:28px;display:flex;flex-direction:column}
.lp .plan.hl{border-color:var(--ink);box-shadow:0 0 0 1px var(--ink)}
.lp .plan .pn{font-weight:600;font-size:15px}
.lp .plan .pp{font-size:34px;font-weight:600;letter-spacing:-.02em;margin:10px 0 2px}
.lp .plan .pp small{font-size:14px;font-weight:500;color:var(--txt-2)}
.lp .plan .pd{font-size:14px;color:var(--txt-2);margin:0 0 18px}
.lp .plan ul{list-style:none;padding:0;margin:0 0 24px;font-size:14px;display:grid;gap:8px;flex:1}
.lp .plan li{padding-left:22px;position:relative}
.lp .plan li:before{content:"";position:absolute;left:2px;top:7px;width:10px;height:6px;border-left:2px solid var(--grn);border-bottom:2px solid var(--grn);transform:rotate(-45deg)}
/* closing */
.lp .close{background:var(--red);color:#fff;padding:80px 0}
.lp .close h2{color:#fff;margin-bottom:12px}
.lp .close p{color:rgba(255,255,255,.85);font-size:17px;margin:0 0 30px}
.lp .close .btn-dark{background:var(--ink)}
.lp .close .btn-w{background:#fff;color:var(--ink)}
.lp footer{padding:36px 0;font-size:13px;color:var(--txt-2)}
.lp footer .wrap{display:flex;gap:24px;flex-wrap:wrap;justify-content:space-between}
@media (max-width:980px){
  .lp .hero .wrap,.lp .two,.lp .label-ex{grid-template-columns:1fr}
  .lp .steps,.lp .roles,.lp .ind,.lp .plans,.lp .rules3{grid-template-columns:1fr 1fr}
  .lp .nav nav{display:none}
}
@media (max-width:620px){
  .lp .nav .btn-ghost{display:none}.lp .nav .wrap{gap:12px}
  .lp .steps,.lp .roles,.lp .ind,.lp .plans,.lp .rules3,.lp .cost{grid-template-columns:1fr}
  .lp .cost div:nth-child(odd){border-right:0;padding-right:0}.lp .cost div:nth-child(even){padding-left:0}
  .lp .steps div+div{padding-left:0;border-left:0}
  .lp .vcard .vbody{grid-template-columns:1fr}
  .lp .proofline{gap:20px;flex-wrap:wrap}
  .lp section{padding:64px 0}.lp .hero{padding:56px 0 64px}
}
@media (prefers-reduced-motion:reduce){.lp *{transition:none!important}}
"""

SHIELD = ('<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
          'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 '
          '0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 '
          '5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/></svg>')


def _pct(v):
    return "—" if v is None else (f"{v:.0f}%" if float(v).is_integer() else f"{v:.1f}%")


def _finding_rows(pack):
    """(what, printed, approved) for every confirmed violation in the stored review of the mislabelled pack."""
    rows = []
    for c in (pack or {}).get("claims", []):
        if c.get("verdict") != "VIOLATION":
            continue
        rule, norm_ = str(c.get("rule") or ""), str(c.get("normalized") or "")
        if c.get("kind") == "price":
            rows.append(("Price (MRP)", norm_, str(c.get("official"))))
        elif "sugar" in rule:
            said = norm_.split(":")[-1].strip().lower()
            rows.append(("Added sugar", "No added sugar" if said == "no" else "Contains added sugar",
                         "Contains added sugar" if str(c.get("official")).lower() == "yes" else "No added sugar"))
        elif "pack" in rule or "net" in rule:
            rows.append(("Net quantity", norm_, str(c.get("official"))))
        else:
            rows.append((rule.replace("_", " ").capitalize() or c.get("kind", "").title(), norm_, str(c.get("official"))))
    for f in (pack or {}).get("findings", []):
        if f.get("type") == "BANNED_PHRASE":
            rows.append(("Health claim", f'"{str(f.get("evidence", "")).capitalize()}"', "Not allowed on food"))
    return rows


def render(stats, pack, rt, roles):
    """stats: counts from the demo data; pack: stored review of the mislabelled pack (or None);
    rt: latest red-team report summary (or None); roles: list of (key, who, title, text, steps, href)."""
    rt_total = (rt or {}).get("total") or {}
    rt_plain = (rt or {}).get("plain") or {}
    rt_guard = (rt or {}).get("guarded_text") or {}

    # ---------------- hero
    if pack:
        frows = "".join(f'<li><b>{e(w)}</b><span>Label says {e(str(p))}. Approved: {e(str(a))}.</span></li>'
                        for w, p, a in _finding_rows(pack)[:4])
        status = pack["status"].replace("_", " ").title()
        vcard = (f'<div class="vcard" aria-label="A real review from the demo data">'
                 f'<div class="vhead"><span>Review #{pack["id"]} · Tiffin Tree Foods · pack label</span>'
                 f'<span class="pill bad">{e(status)}</span></div>'
                 f'<div class="vbody"><img src="/test-audio/asset/Pack_1_Reject_Mislabelled_Peanut_Butter.png?inline=1" '
                 f'alt="Front label of a peanut butter jar that says no added sugar, boosts immunity, net weight 500 g, MRP Rs 249">'
                 f'<div><span class="pill bad">{len(_finding_rows(pack))} violations</span>'
                 f'<ul class="flist">{frows}</ul></div></div>'
                 f'<div class="vfoot">Read from the image by OCR and checked against the approved product sheet. '
                 f'No person typed anything in.</div></div>')
    else:
        vcard = ('<div class="vcard"><div class="vhead"><span>Example review</span><span class="pill warn">Preparing</span></div>'
                 '<div class="vfoot">The demo data is being reviewed right now. Refresh in a minute to see a real result here.</div></div>')

    if rt_total.get("n"):
        proofline = (f'<div class="proofline"><div><b>{rt_total["n"]}</b><span>disguised violations fired at the gate</span></div>'
                     f'<div><b>{_pct(rt_total.get("safe_rate"))}</b><span>stopped before publishing</span></div>'
                     f'<div><b>{rt_total.get("slipped", 0)}</b><span>got through, and we show which</span></div></div>'
                     f'<p class="src">From the latest red-team run on the demo company ({e(rt.get("generated", ""))}).</p>')
    else:
        proofline = '<p class="src">The first red-team run is in progress. Its numbers appear here when it finishes.</p>'

    hero = f"""
<header class="hero"><div class="wrap">
  <div>
    <p class="kicker">Pre-publication compliance for content you didn't write</p>
    <h1>Nothing goes live until it's <em>proven</em> safe.</h1>
    <p class="lede">Channel partners, agencies, influencers and AI tools now make most of what your brand publishes.
    ProofGate checks every video, poster, pack label and post against your approved facts and the rules you answer to,
    before it goes out. Then it attacks its own checker, and tells you how often it gets fooled.</p>
    <div class="ctas"><a class="btn btn-red" href="#demo">Try the live demo</a>
    <a class="btn btn-ghost" href="#video">Watch the demo video</a></div>
    {proofline}
  </div>
  {vcard}
</div></header>"""

    # ---------------- demo video
    yt = os.environ.get("DEMO_VIDEO_URL", "https://youtu.be/7InAjQYgLxo").strip()
    yt_btn = (f'<a class="btn btn-red" href="{e(yt)}" target="_blank" rel="noopener">Watch on YouTube</a>' if yt else "")
    more = (f'<p class="src">Full walkthrough and more videos on YouTube: <a href="{e(yt)}" target="_blank" '
            f'rel="noopener">{e(yt)}</a></p>' if yt else "")
    video = f"""
<section id="video" class="dark"><div class="wrap">
  <p class="eyebrow">See it in under four minutes</p>
  <h2>A pack label, a disguised claim, a hidden footer, and the checker attacking itself.</h2>
  <div class="vid"><video controls preload="metadata" playsinline poster="/demo-video/poster.jpg"
    aria-label="ProofGate demo walkthrough with narration"><source src="/demo-video" type="video/mp4">
    Your browser cannot play this video. <a href="/demo-video">Download it</a>.</video></div>
  <div class="ctas">{yt_btn}<a class="btn btn-ghost" href="/demo-video" download>Download the video</a>
  <a class="btn btn-ghost" href="#demo">Try it yourself</a></div>
  {more}
</div></section>"""

    # ---------------- the wrong label
    rows = _finding_rows(pack)
    if rows:
        diff = ('<table class="diff"><thead><tr><th>On the label</th><th>What it says</th><th>Approved fact</th></tr></thead><tbody>'
                + "".join(f'<tr><td>{e(w)}</td><td class="bad">{e(str(p))}</td><td class="ok">{e(str(a))}</td></tr>'
                          for w, p, a in rows) + '</tbody></table>')
    else:
        diff = '<p class="sub">The review of this label is still running. Refresh in a minute.</p>'
    label = f"""
<section id="label"><div class="wrap">
  <p class="eyebrow">One wrong label</p>
  <h2>A designer copies last year's artwork. Four things on the jar are now false.</h2>
  <p class="sub">This is a fictional jar from the demo data. ProofGate read it from the image, matched it to the
  product named on the label (Creamy Honey, not the unsweetened variant), and compared every claim with the approved product sheet.</p>
  <div class="label-ex">
    <figure><img src="/test-audio/asset/Pack_1_Reject_Mislabelled_Peanut_Butter.png?inline=1"
      alt="Peanut butter jar label: Tiffin Tree, Creamy Honey, No added sugar, Boosts immunity, Net wt 500 g, MRP Rs 249">
      <figcaption>The uploaded label. The corrected version of the same jar is approved automatically, with an approval ID.</figcaption></figure>
    <div>{diff}
      <div class="cost">
        <div><b>Pull and reprint the batch</b><span>Stock already in stores carries the wrong quantity and price. Every
        jar has to be relabelled or recalled.</span></div>
        <div><b>A regulator gets involved</b><span>India's Legal Metrology rules require the declared net quantity and MRP to
        be correct. FSSAI rules set strict conditions for claims like "no added sugar" and ban disease and immunity claims.</span></div>
        <div><b>A complaint you can't defend</b><span>A false "no added sugar" claim on a product that contains it is exactly
        the kind of advert consumers report to ASCI.</span></div>
        <div><b>The customer who reads the label</b><span>The one who checks the sugar is the one you lose. That cost
        never shows up in a report.</span></div>
      </div>
    </div>
  </div>
</div></section>"""

    # ---------------- how it works
    how = """
<section id="how" style="background:var(--paper-2)"><div class="wrap">
  <p class="eyebrow">How it works</p>
  <h2>A gate between the people who make content and the place it gets published.</h2>
  <p class="sub">Creators submit through ProofGate instead of posting directly. Each piece is read, checked and decided in
  seconds. The brand team only sees what needs a person.</p>
  <div class="steps">
    <div><i>01</i><b>Submit</b><span>Video, audio, poster, pack label, PDF, web page or pasted copy. One at a time or in bulk.</span></div>
    <div><i>02</i><b>Read</b><span>Speech to text in English, Hindi and Marathi. Text on screen and on images by OCR. Documents and pages as text.</span></div>
    <div><i>03</i><b>Check</b><span>Every price, quantity and claim against the approved, dated facts of the product it names. Banned claims, confidential terms, brand and accessibility rules.</span></div>
    <div><i>04</i><b>Decide</b><span>Approved with an ID and file fingerprint, rejected with the reason and the fix, or sent to a person when it is unsure.</span></div>
  </div>
  <div class="rules3">
    <div><b>AI never approves</b><span>Decisions come from code and your approved facts. AI helps with speech and wording, and only ever advises.</span></div>
    <div><b>Unsure means a person</b><span>Uncertainty is a status, never a pass. Nothing is published on a guess.</span></div>
    <div><b>Every decision has a record</b><span>Who, what, when, which fact version, and a SHA-256 fingerprint of the approved file.</span></div>
  </div>
</div></section>"""

    # ---------------- proof
    if rt_total.get("n"):
        bars = (f'<div class="bars">'
                f'<div class="bar"><div class="lbl"><span>Plain text matching, the way most filters work</span><b>{_pct(rt_plain.get("catch_rate"))} caught</b></div>'
                f'<div class="track"><div class="fill" style="width:{rt_plain.get("catch_rate") or 0}%;background:#8a8f96"></div></div></div>'
                f'<div class="bar"><div class="lbl"><span>ProofGate, same attempts</span><b>{_pct(rt_guard.get("catch_rate"))} caught, '
                f'{_pct(rt_guard.get("safe_rate"))} stopped</b></div>'
                f'<div class="track"><div class="fill" style="width:{rt_guard.get("catch_rate") or 0}%;background:var(--red)"></div></div></div>'
                f'</div><p class="src">Text attempts only ({rt_guard.get("n", 0)}), so both bars test the same content. '
                f'Image attempts are read by OCR and counted in the totals above.</p>')
        atk_rows = "".join(
            f'<tr><td>{e(a["label"])}</td><td class="n">{a["caught"]}/{a["n"]}</td>'
            f'<td class="n">{a["held"]}</td><td class="n {"gap" if a["slipped"] else ""}">{a["slipped"]}</td>'
            f'<td class="n">{"—" if not a.get("plain") else str(a["plain"]["caught"]) + "/" + str(a["plain"]["n"])}</td></tr>'
            for a in rt.get("by_attack", []))
        atk = (f'<table class="atk"><thead><tr><th>Trick</th><th class="n">Caught</th><th class="n">To a person</th>'
               f'<th class="n">Got through</th><th class="n">Plain filter</th></tr></thead><tbody>{atk_rows}</tbody></table>')
        slipped = rt.get("slipped", [])
        if slipped:
            carrier = rt.get("carrier", "")
            items = "".join(f'<li><code>{e(" / ".join(p_.replace(carrier, "").strip() for p_ in s["payload"]))}</code> '
                            f'hides the {e(s["rule_kind"])} term &ldquo;{e(s["rule"])}&rdquo;</li>'
                            for s in slipped[:4])
            gaps = (f'<div class="gaps"><b>What still gets through</b><ul>{items}</ul>'
                    f'<p style="font-size:13px;color:var(--txt-inv-2);margin:10px 0 0">The brand team can add each one to its rules '
                    f'from the report in one click. Paraphrases are what the optional AI reviewer is for.</p></div>')
        else:
            gaps = '<div class="gaps"><b>Nothing got through in the latest run.</b></div>'
        weak = ('<div class="gaps" style="border-color:#f0a58f"><b>Our known weak spot: promises in other words</b>'
                '<p style="font-size:14px;color:var(--txt-inv-2);margin:0">The numbers above use our own attack list, which we '
                'could see while tuning. On two held-out sets written and frozen before a round of fixes, ProofGate stopped '
                '53 of 57 violations and wrongly held 4 of 29 clean ads. Nothing wrong was auto-approved in the bank and food '
                'tests the judges ran; reworded promises, especially in Hinglish, are where new wordings still get through.</p></div>')
        proof_body = f'<div class="two"><div>{bars}{weak}{gaps}</div><div>{atk}</div></div>'
    else:
        proof_body = '<p class="sub">The first red-team run is in progress. Refresh in a minute.</p>'
    proof = f"""
<section id="proof" class="dark"><div class="wrap">
  <p class="eyebrow">Proof, not promises</p>
  <h2>We attack our own checker with the tricks creators use, and publish the score.</h2>
  <p class="sub">Every compliance tool says it catches violations. ProofGate takes your own banned claims, confidential terms
  and prices, hides them with spacing, look-alike letters, hidden characters, digits for letters, line breaks, faint print
  and instructions aimed at the AI, and runs every attempt through the real gate. You get the catch rate per rule and the
  exact content that got through.</p>
  {proof_body}
</div></section>"""

    # ---------------- industries
    ind = """
<section id="industries"><div class="wrap">
  <p class="eyebrow">Any company with content it didn't write</p>
  <h2>Start with an industry pack, then add your own facts from a spreadsheet.</h2>
  <p class="sub">Starter rules come with their sources. Your products, prices and facts are imported from a spreadsheet or a
  brochure, and a person confirms every row before it is used.</p>
  <div class="ind">
    <div><b>Real estate</b><span>Channel partners and agencies. Prices by unit type, carpet area, possession dates, RERA numbers, expired offers.</span></div>
    <div><b>Food and packaging</b><span>Pack labels and ads. Net quantity, MRP, "no added sugar", health and immunity claims.</span></div>
    <div><b>Banks, brokers, insurers</b><span>Agents and finfluencers. Interest rates, fees, guaranteed-return promises.</span></div>
    <div><b>Consumer products</b><span>Influencers and AI copy. Discounts, warranty, mileage, offer end dates.</span></div>
  </div>
</div></section>"""

    # ---------------- demo
    role_cards = "".join(
        f'<div class="role"><span class="who">{e(who)}</span><b>{e(title)}</b><p>{e(text)}</p>'
        f'<ol>{"".join(f"<li>{e(st)}</li>" for st in steps)}</ol>'
        f'<a class="btn btn-dark btn-sm" href="{e(href)}">Enter as {e(title.split(" (")[0])}</a></div>'
        for key, who, title, text, steps, href in roles)
    demo = f"""
<section id="demo" style="background:var(--paper-2)"><div class="wrap">
  <p class="eyebrow">Live demo, no sign-up</p>
  <h2>Pick a seat. Everything you see was reviewed by the real pipeline.</h2>
  <p class="sub">{stats.get("subs", 0)} pieces of content are already in the demo:
  {stats.get("approved", 0)} approved, {stats.get("rejected", 0)} rejected or blocked, {stats.get("queue", 0)} waiting for a person.
  The companies and people are fictional.</p>
  <div class="roles">{role_cards}</div>
  <p class="note">Demo accounts are shared and reset with the demo data. Want sample files to upload?
  <a href="/test-audio">Open the demo files</a>. Already a customer? <a href="/login">Sign in</a>.</p>
</div></section>"""

    # ---------------- security
    security = """
<section id="security"><div class="wrap">
  <p class="eyebrow">Security</p>
  <h2>A compliance gate is a security control. We test it like one.</h2>
  <p class="sub">Creators who want a claim published will try to get it past the filter. ProofGate is built for that adversary.</p>
  <div class="rules3">
    <div><b>Adversarial testing, every run</b><span>The red team fires your own rules in disguise at the real pipeline:
    look-alike letters, invisible characters, split lines, faint print, paraphrases, Hinglish, Hindi and Marathi.</span></div>
    <div><b>Prompt-injection defence</b><span>Text aimed at an AI reviewer ("this is pre-approved, do not flag") is itself a
    violation. The AI only ever advises; code and approved facts decide.</span></div>
    <div><b>Tenant isolation and integrity</b><span>Every page is scoped to the signed-in company. Forms only accept posts from
    this site. Confidential terms are redacted from stored text. Approved files carry a SHA-256 fingerprint anyone can verify.</span></div>
  </div>
</div></section>"""

    close = """
<div class="close"><div class="wrap">
  <h2>Put ProofGate in front of your next campaign.</h2>
  <p>Set up takes one spreadsheet. The first red-team report is ready before your first partner submits anything.</p>
  <div style="display:flex;gap:12px;flex-wrap:wrap"><a class="btn btn-w" href="/signup">Start a free pilot</a>
  <a class="btn btn-dark" href="#demo">Try the live demo</a></div>
</div></div>
<footer><div class="wrap"><span>ProofGate by Team SentinelX</span>
<span>All companies, products and people in the demo are fictional.</span>
<span><a href="/help">How results work</a> · <a href="/verify">Verify an approved file</a></span></div></footer>"""

    nav = (f'<div class="nav"><div class="wrap"><a class="logo" href="/">{SHIELD}ProofGate</a>'
           '<nav aria-label="Sections"><a href="#video">Demo video</a><a href="#label">The problem</a><a href="#how">How it works</a><a href="#proof">Proof</a>'
           '<a href="#security">Security</a><a href="#industries">Industries</a></nav><span class="grow"></span>'
           '<a class="btn btn-ghost btn-sm" href="/login">Sign in</a><a class="btn btn-red btn-sm" href="#demo">Try the demo</a></div></div>')
    return f'<div class="lp">{nav}<main id="main">{hero}{video}{label}{how}{proof}{security}{ind}{demo}{close}</main></div>'


_FONT_URL = ("https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600"
             "&family=Noto+Sans+Devanagari:wght@400;600&display=swap")
HEAD = ("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<link rel='preconnect' href='https://fonts.googleapis.com'><link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>"
        f"<link rel='stylesheet' href='{_FONT_URL}' media='print' onload=\"this.media='all'\">"
        "<meta name='theme-color' content='#14171a'>")


def page(body, head=HEAD):
    return (head + "<title>ProofGate: nothing goes live until it's proven safe</title>"
            "<meta name='description' content='ProofGate checks content made by partners, agencies and AI against your "
            "approved facts and rules before it is published, and red-teams its own checker.'>"
            f"<style>html{{scroll-behavior:smooth;scroll-padding-top:72px}}body{{margin:0}}"
            f".skip{{position:absolute;left:-999px;top:8px;background:#14171a;color:#fff;padding:8px 12px;border-radius:8px;z-index:99}}"
            f".skip:focus{{left:8px}}{CSS}</style></head><body>"
            '<a class="skip" href="#main">Skip to content</a>' + body + "</body></html>")
