"""ProofGate presentation layer: design tokens, icons, app shell and small HTML components.

Pure rendering helpers. No database access and no business rules live here.
"""

import html

e = html.escape

# ---------------------------------------------------------------------- icons
# Lucide-style 24x24 stroke icons (path data only).
_ICONS = {
    "home": '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2m-7.07-14.93 1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32 1.41-1.41"/>',
    "inbox": '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
    "list": '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>',
    "tag": '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"/><circle cx="7.5" cy="7.5" r=".5"/>',
    "scale": '<path d="m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1z"/><path d="m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1z"/><path d="M7 21h10M12 3v18M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2"/>',
    "badge-check": '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76z"/><path d="m9 12 2 2 4-4"/>',
    "history": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>',
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5"/><path d="M12 3v12"/>',
    "folder": '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2z"/>',
    "help": '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
    "file-check": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="m9 15 2 2 4-4"/>',
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "x": '<path d="M18 6 6 18M6 6l12 12"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "check-circle": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="m9 11 3 3L22 4"/>',
    "x-circle": '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6M9 9l6 6"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4M12 17h.01"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "link": '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
    "file": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>',
    "log-out": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5M21 12H9"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
    "building": '<rect width="16" height="20" x="4" y="2" rx="2"/><path d="M9 22v-4h6v4M8 6h.01M16 6h.01M12 6h.01M12 10h.01M12 14h.01M16 10h.01M16 14h.01M8 10h.01M8 14h.01"/>',
    "chevron-right": '<path d="m9 18 6-6-6-6"/>',
    "arrow-right": '<path d="M5 12h14M12 5l7 7-7 7"/>',
    "plus": '<path d="M5 12h14M12 5v14"/>',
    "play": '<polygon points="6 3 20 12 6 21 6 3"/>',
    "message": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    "eye": '<path d="M2.06 12.35a1 1 0 0 1 0-.7 10.75 10.75 0 0 1 19.88 0 1 1 0 0 1 0 .7 10.75 10.75 0 0 1-19.88 0"/><circle cx="12" cy="12" r="3"/>',
    "lock": '<rect width="18" height="11" x="3" y="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    # --- wow / demo surfaces ---
    "radar": '<circle cx="12" cy="12" r="2"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2"/><path d="M6.3 6.3 7.7 7.7M16.3 16.3l1.4 1.4M6.3 17.7 7.7 16.3M16.3 7.7l1.4-1.4"/><circle cx="12" cy="12" r="6"/><path d="m12 12 5-2"/>',
    "sparkles": '<path d="M12 3v3M12 18v3M3 12h3M18 12h3"/><path d="m5.6 5.6 2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"/><circle cx="12" cy="12" r="3.2"/>',
    "megaphone": '<path d="m3 11 18-5v12L3 13v-2z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>',
    "image": '<rect width="18" height="18" x="3" y="3" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/>',
    "video": '<path d="m16 13 5.2 3.0V8L16 11"/><rect width="14" height="12" x="2" y="6" rx="2"/>',
    "clipboard": '<rect width="14" height="16" x="5" y="4" rx="2"/><path d="M9 4V3a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v1"/><path d="M9 12h6M9 16h4"/>',
    "git-branch": '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="6" cy="18" r="2.5"/><path d="M6 8.5v7M8.5 6h7M8.5 18c4 0 7-3 7-7"/>',
    "passport": '<rect width="16" height="20" x="4" y="2" rx="2"/><circle cx="12" cy="10" r="3"/><path d="M8 17h8M9 7.5c.6-.8 1.7-1.3 3-1.3s2.4.5 3 1.3"/>',
    "sliders": '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
    "vault": '<rect width="18" height="12" x="3" y="8" rx="2"/><path d="M7 8V6a5 5 0 0 1 10 0v2"/><circle cx="12" cy="14" r="2"/><path d="M12 16v2"/>',
    "wand": '<path d="M15 4V2M15 16v-2M8 9H6M22 9h-2M18.4 4.6l1.4-1.4M18.4 13.4l1.4 1.4M11.6 4.6 10.2 3.2M16 9h.01"/><path d="m3 21 9-9M12.5 5.5l6 6"/>',
    "layers": '<path d="m12 2 9 4.5-9 4.5L3 6.5 12 2z"/><path d="m3 12.5 9 4.5 9-4.5"/><path d="m3 17.5 9 4.5 9-4.5"/>',
    "activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "pen": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    "thumbs-up": '<path d="M7 10v12"/><path d="M15 5.88 14 10h5.8a2 2 0 0 1 1.9 2.6l-2.3 6.4a2 2 0 0 1-1.9 1.4H7V10h2.3a2 2 0 0 0 1.9-1.3L14 2.5a1.6 1.6 0 0 1 3 .9Z"/>',
    "thumbs-down": '<path d="M17 14V2"/><path d="M9 18.12 10 14H4.2a2 2 0 0 1-1.9-2.6l2.3-6.4A2 2 0 0 1 6.5 3.6H17V14h-2.3a2 2 0 0 0-1.9 1.3L10 21.5a1.6 1.6 0 0 1-3-.9Z"/>',
    "refresh": '<path d="M3 12a9 9 0 0 1 15.4-6.4L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-15.4 6.4L3 16"/><path d="M8 16H3v5"/>',
    "zap": '<path d="M13 2 3 14h8l-1 8 10-12h-8l1-8z"/>',
}


def icon(name, size=16):
    return (f'<svg class="ic" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
            f'aria-hidden="true" focusable="false">{_ICONS.get(name, "")}</svg>')


# ----------------------------------------------------------------- navigation
NAV_ADMIN = [
    ("overview", "/", "Overview", "home"),
    ("queue", "/queue", "Review Queue", "inbox"),
    ("reviews", "/reviews", "All Reviews", "list"),
    ("insights", "/admin/insights", "Compliance Insights", "activity"),
    ("rules", "/admin/rules", "Brand Rules", "shield"),
    ("facts", "/admin/projects", "Projects and Facts", "tag"),
    ("access", "/admin/access", "Project Access", "users"),
    ("team", "/admin/team", "Team and Invites", "users"),
    ("disputes", "/disputes", "Disputes", "scale"),
    ("learned", "/admin/learned", "Lessons", "sparkles"),
    ("approvals", "/approvals", "Approval Records", "badge-check"),
    ("audit", "/audit", "Audit Trail", "history"),
    ("verify", "/verify", "Verify a File", "file-check"),
    ("proof", "/admin/proof", "Red Team Proof", "zap"),
    ("testaudio", "/test-audio", "Demo Files", "play"),
]
# The reviewer menu is grouped by job: decide, set up, prove. Setup and proof fold away until one of their pages is open.
NAV_ADMIN_GROUPS = [
    ("", ("overview",)),
    ("Work", ("queue", "reviews", "disputes", "insights")),
    ("Set up", ("rules", "facts", "access", "team", "learned")),
    ("Proof", ("proof", "approvals", "audit", "verify")),
]
NAV_SUB = [
    ("overview", "/", "My Dashboard", "home"),
    ("submit", "/submit", "Submit Content", "upload"),
    ("bulk", "/bulk", "Bulk Upload", "layers"),
    ("reviews", "/reviews", "My Submissions", "folder"),
    ("disputes", "/disputes", "Disputes", "scale"),
    ("verify", "/verify", "Verify a File", "file-check"),
    ("help", "/help", "Help and Guidelines", "help"),
    ("testaudio", "/test-audio", "Demo Files", "play"),
]

# ------------------------------------------------------------------- statuses
# status code -> (label, tone, icon)
STATUS = {
    "AUTO_APPROVED": ("Auto-Approved", "ok", "check-circle"),
    "APPROVED": ("Approved by Reviewer", "ok", "check-circle"),
    "REJECTED": ("Rejected", "bad", "x-circle"),
    "BLOCKED": ("Blocked: confidential data", "bad", "x-circle"),
    "REJECTED_FINAL": ("Rejected (final)", "bad", "x-circle"),
    "SUPERVISION": ("Supervision Required", "warn", "alert"),
    "NEEDS_CONFIRMATION": ("Confirm Project", "warn", "search"),
    "DISPUTED": ("Disputed", "warn", "scale"),
    "FLAG": ("Violation", "bad", "x-circle"),
    "PASS": ("Matches", "ok", "check-circle"),
}


def chip(status):
    label, tone, ic = STATUS.get(status, (status.replace("_", " ").title(), "neutral", "clock"))
    return f'<span class="chip {tone}">{icon(ic, 14)}{e(label)}</span>'


def badge(text, tone="neutral", ic=None):
    return f'<span class="chip {tone}">{icon(ic, 14) if ic else ""}{e(text)}</span>'


def money(v):
    """Indian digit grouping, e.g. 15000000 -> ₹1,50,00,000."""
    s = str(int(v))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return "₹" + s


# ----------------------------------------------------------------- components
def page_header(title, desc="", actions=""):
    d = f'<p class="page-desc">{desc}</p>' if desc else ""
    a = f'<div class="page-actions">{actions}</div>' if actions else ""
    return f'<div class="page-head"><div><h1>{e(title)}</h1>{d}</div>{a}</div>'


def approval_record(approval_id, sha256, decided=""):
    """The proof artifact: ID and file fingerprint set out like an entry in a ledger."""
    by = f'<div class="rec-row"><dt>Recorded</dt><dd>{e(decided)}</dd></div>' if decided else ""
    return (f'<section class="approval-record" aria-label="Approval record">'
            f'<p class="rec-title">{icon("badge-check", 18)}Approval record</p>'
            f'<dl><div class="rec-row"><dt>Approval ID</dt><dd class="rec-id">{e(approval_id)}</dd></div>'
            f'<div class="rec-row"><dt>File fingerprint (SHA-256)</dt><dd class="mono">{e(sha256 or "Not applicable (no file)")}</dd></div>'
            f'{by}</dl></section>')


def disclosure(title, inner, desc=""):
    """Collapsed group for audit evidence; the content stays in the page for keyboard and print."""
    d = f'<span class="muted">{desc}</span>' if desc else ""
    return (f'<details class="evidence"><summary><span class="evidence-title">{e(title)}</span>{d}</summary>'
            f'<div class="evidence-body">{inner}</div></details>')


def card(title, inner, desc="", actions="", cls=""):
    h = ""
    if title or actions:
        t = f"<h2>{e(title)}</h2>" if title else "<span></span>"
        h = f'<div class="card-head">{t}{actions}</div>'
    d = f'<p class="muted card-desc">{desc}</p>' if desc else ""
    scope = ' data-keyscope tabindex="-1"' if "keyscope" in cls.split() else ""
    return f'<section class="card {cls}"{scope}>{h}{d}{inner}</section>'


def empty(title, text="", action="", ic="inbox"):
    return (f'<div class="empty"><span class="empty-ic">{icon(ic, 32)}</span>'
            f'<p class="empty-title">{e(title)}</p>'
            f'<p class="muted">{text}</p>{action}</div>')


def alert(text, tone="info", title=""):
    ic = {"info": "info", "ok": "check-circle", "warn": "alert", "bad": "x-circle"}[tone]
    t = f"<b>{e(title)}</b> " if title else ""
    return f'<div class="alert {tone}" role="{"alert" if tone in ("bad", "warn") else "status"}">{icon(ic)}<div>{t}{text}</div></div>'


def stat(label, value, hint="", href="", tone="neutral"):
    inner = (f'<span class="stat-label">{e(label)}</span><span class="stat-value">{value}</span>'
             f'<span class="stat-hint">{hint}</span>')
    if href:
        return f'<a class="stat {tone}" href="{e(href)}">{inner}</a>'
    return f'<div class="stat {tone}">{inner}</div>'


_STATUS_CLS = {"ok": "c-ok", "warn": "c-warn", "bad": "c-bad", "neutral": "c-neutral", "d1": "c-d1", "d2": "c-d2", "d3": "c-d3"}


def hbars(items, empty="Nothing to show yet."):
    """items: [(label, count)]; bar length is relative to the largest count."""
    if not items:
        return f'<p class="chart-empty">{e(empty)}</p>'
    top = max(v for _, v in items) or 1
    rows = "".join(f'<li><div class="hb-top"><span>{e(n)}</span><b>{v}</b></div>'
                   f'<div class="hb-track"><span class="hb-fill" style="--v:{round(v / top * 100)}"></span></div></li>' for n, v in items)
    return f'<ul class="hbars">{rows}</ul>'


def line_chart(labels, series, label):
    """series: [(name, [counts], css class)] over the same labels. Stretches to its panel; counts are real data."""
    top = max((v for _, values, _ in series for v in values), default=0) or 1
    step = 100 / max(len(labels) - 1, 1)
    lines = "".join(
        f'<polyline class="{cls}" points="{" ".join(f"{i * step:.2f},{38 - v / top * 36:.2f}" for i, v in enumerate(values))}"/>'
        for _, values, cls in series)
    every = max(len(labels) // 7, 1)
    axis = "".join(f"<span>{e(t)}</span>" for t in labels[::-1][::every][::-1])
    legend = "".join(f'<li class="{cls}">{e(name)}<b>{sum(values)}</b></li>' for name, values, cls in series)
    summary = "; ".join(f"{name}: " + ", ".join(f"{t} {v}" for t, v in zip(labels, values)) for name, values, _ in series)
    return (f'<ul class="keys">{legend}</ul><div class="plot"><span class="plot-max">{top}</span>'
            f'<svg viewBox="0 0 100 40" preserveAspectRatio="none" role="img" aria-label="{e(label)}. {e(summary)}">{lines}</svg></div>'
            f'<div class="axis" aria-hidden="true">{axis}</div>')


def highlight(kind, title, note, href, tone=""):
    """One item in the column beside the timeline."""
    return (f'<a class="hl {tone}" href="{e(href)}"><span class="hl-kind">{e(kind)}</span>'
            f'<b>{e(title)}</b><span class="hl-note">{e(note)}</span></a>')


def avatar(name):
    initials = "".join(w[0] for w in name.split("(")[0].split()[:2]).upper()
    return f'<span class="av" aria-hidden="true">{e(initials)}</span>'


def table(headers, rows, label):
    """rows: list of lists of cell html. Cells get data-label so narrow screens can stack them."""
    th = "".join(f'<th scope="col">{e(h)}</th>' for h in headers)
    body = []
    for r in rows:
        tds = "".join(f'<td data-label="{e(h)}">{c}</td>' for h, c in zip(headers, r))
        body.append(f"<tr>{tds}</tr>")
    return (f'<div class="table-wrap" tabindex="0" role="region" aria-label="{e(label)}">'
            f'<table class="data"><thead><tr>{th}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')


def confirm_dialog(dom_id, title, text, form_action, confirm_label, tone="primary",
                   field=None, extra_hidden=None):
    """A <dialog>-based confirmation. field = (name, label, required) adds a textarea."""
    hidden = "".join(f'<input type="hidden" name="{e(k)}" value="{e(v)}">' for k, v in (extra_hidden or {}).items())
    fld = ""
    if field:
        name, label, required = field
        req = " required" if required else ""
        star = ' <span class="req">(required)</span>' if required else ' <span class="muted">(optional)</span>'
        fld = (f'<label for="{dom_id}-f">{e(label)}{star}</label>'
               f'<textarea id="{dom_id}-f" name="{e(name)}" rows="3" maxlength="1000"{req}></textarea>')
    return (f'<dialog id="{dom_id}" class="dlg" aria-labelledby="{dom_id}-t">'
            f'<form method="post" action="{e(form_action)}" data-lock>{hidden}'
            f'<h2 id="{dom_id}-t">{e(title)}</h2><p class="muted">{text}</p>{fld}'
            f'<div class="dlg-actions"><button type="button" class="btn secondary" data-close>Cancel</button>'
            f'<button type="submit" class="btn {tone}">{e(confirm_label)}</button></div></form></dialog>')


def pager(base, page, pages):
    if pages <= 1:
        return ""
    sep = "&" if "?" in base else "?"
    prev = (f'<a class="btn secondary sm" href="{e(base)}{sep}page={page - 1}">Previous</a>'
            if page > 1 else '<span class="btn secondary sm" aria-disabled="true">Previous</span>')
    nxt = (f'<a class="btn secondary sm" href="{e(base)}{sep}page={page + 1}">Next</a>'
           if page < pages else '<span class="btn secondary sm" aria-disabled="true">Next</span>')
    return f'<nav class="pager" aria-label="Pagination">{prev}<span class="muted">Page {page} of {pages}</span>{nxt}</nav>'


# ------------------------------------------------------------------------ CSS
CSS = """
:root{
  --bg:#f4f4f8;--surface:#fdfdfe;--panel:#f1f1f5;--line:#e6e6ee;--line-2:#eeeef3;--line-strong:#c9cad6;
  --text:#1a1f27;--text-2:#525b69;--field-line:#7d8796;
  --accent:#15161c;--accent-hover:#32343f;--accent-bg:#f6e7e1;--accent-ink:#9c3a20;--link:#a8401f;--on-accent:#fdfdfe;
  --hero:#15161c;--hero-text:#fdfdfe;--hero-soft:#b9bcc9;
  --ok:#14663a;--ok-bg:#e4f2e9;--ok-line:#4d9569;--warn:#7d4e00;--warn-bg:#fcf0d5;--warn-line:#a97c1c;
  --bad:#a32020;--bad-bg:#fbe9e9;--bad-line:#c55f5f;--neutral:#454f5e;--neutral-bg:#e8ebf0;
  --danger:#ad2424;--danger-dk:#8b1c1c;--success:#17703f;--success-dk:#115a32;
  --tip-bg:#1a1f27;--tip-text:#f7f8fa;--media-bg:#101317;--scrim:rgba(20,26,36,.5);--focus:#c8452b;
  --d1:#c8452b;--d-ok:#2e8f5b;--d-warn:#c08a14;--d-bad:#cc4444;--d-neutral:#8993a3;
  --font:"Poppins","Segoe UI","Noto Sans","Noto Sans Devanagari","Nirmala UI","Mangal",system-ui,sans-serif;
  --mono:ui-monospace,"Cascadia Mono",Consolas,"SFMono-Regular",monospace;
  --fs-xs:12px;--fs-sm:13px;--fs-md:15px;--fs-lg:18px;--fs-xl:24px;--fs-hero:clamp(28px,4vw,40px);
  --sp-1:4px;--sp-2:8px;--sp-3:12px;--sp-4:16px;--sp-5:24px;--sp-6:32px;--sp-7:48px;
  --rad-sm:8px;--rad:12px;--rad-lg:16px;--rad-pill:999px;
  --sh-pop:0 8px 24px rgba(20,26,36,.18),0 2px 6px rgba(20,26,36,.12);
  --t-fast:150ms ease-out;--t-panel:240ms ease-out;
  --ctl:36px;--ctl-sm:28px;--side:232px;
  color-scheme:light;
}
:root[data-theme="dark"]{--bg:#111419;--surface:#171b22;--panel:#1d222b;--line:#2b323d;--line-2:#232a33;--line-strong:#404a59;--text:#e2e6ec;--text-2:#9ca6b5;--field-line:#6f7a8b;--accent:#eceef4;--accent-hover:#cfd2de;--accent-bg:#3a221b;--accent-ink:#f2b39f;--link:#f0a58f;--on-accent:#15161c;--hero:#2a2c38;--hero-text:#fdfdfe;--hero-soft:#b9bcc9;--ok:#72cb97;--ok-bg:#152a20;--ok-line:#3f7d59;--warn:#e6b466;--warn-bg:#2e2414;--warn-line:#8c6a28;--bad:#f29a9a;--bad-bg:#331a1c;--bad-line:#94484c;--neutral:#b3bdcb;--neutral-bg:#252c37;--tip-bg:#e2e6ec;--tip-text:#171b22;--scrim:rgba(4,6,10,.65);--focus:#f0a58f;--d1:#e8795f;--d-ok:#4caf7a;--d-warn:#d3a038;--d-bad:#e06c6c;--d-neutral:#77839a;--sh-pop:0 8px 24px rgba(0,0,0,.5),0 0 0 1px #404a59;color-scheme:dark}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#111419;--surface:#171b22;--panel:#1d222b;--line:#2b323d;--line-2:#232a33;--line-strong:#404a59;--text:#e2e6ec;--text-2:#9ca6b5;--field-line:#6f7a8b;--accent:#eceef4;--accent-hover:#cfd2de;--accent-bg:#3a221b;--accent-ink:#f2b39f;--link:#f0a58f;--on-accent:#15161c;--hero:#2a2c38;--hero-text:#fdfdfe;--hero-soft:#b9bcc9;--ok:#72cb97;--ok-bg:#152a20;--ok-line:#3f7d59;--warn:#e6b466;--warn-bg:#2e2414;--warn-line:#8c6a28;--bad:#f29a9a;--bad-bg:#331a1c;--bad-line:#94484c;--neutral:#b3bdcb;--neutral-bg:#252c37;--tip-bg:#e2e6ec;--tip-text:#171b22;--scrim:rgba(4,6,10,.65);--focus:#f0a58f;--d1:#e8795f;--d-ok:#4caf7a;--d-warn:#d3a038;--d-bad:#e06c6c;--d-neutral:#77839a;--sh-pop:0 8px 24px rgba(0,0,0,.5),0 0 0 1px #404a59;color-scheme:dark}}

/* base */
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;font-family:var(--font);font-size:var(--fs-md);line-height:1.5;background:var(--bg);color:var(--text)}
h1,h2,h3{margin:0;line-height:1.25;text-wrap:balance;font-weight:600}
h1{font-size:var(--fs-xl)}h2,h3{font-size:var(--fs-md)}
p{margin:0 0 var(--sp-3);max-width:72ch;text-wrap:pretty}
a{color:var(--link);text-underline-offset:2px}
::selection{background:var(--accent);color:var(--on-accent)}
:focus-visible{outline:2px solid var(--focus);outline-offset:2px}
.muted{color:var(--text-2);font-size:var(--fs-sm)}
.rule-source{margin-top:6px;font-size:var(--fs-sm)}
.mono{font-family:var(--mono);font-size:var(--fs-sm);overflow-wrap:anywhere}
kbd{font-family:var(--mono);font-size:var(--fs-xs);background:var(--neutral-bg);border:1px solid var(--line);border-radius:var(--rad-sm);padding:0 var(--sp-1)}
.ic{flex:none;vertical-align:-3px}
.sr-only{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}
.skip{position:absolute;left:-999px;top:var(--sp-2);background:var(--tip-bg);color:var(--tip-text);padding:var(--sp-2) var(--sp-3);border-radius:var(--rad);z-index:100}
.skip:focus{left:var(--sp-2)}

/* shell */
.shell{display:grid;grid-template-columns:var(--side) minmax(0,1fr);min-height:100vh}
.side{background:var(--surface);border-right:1px solid var(--line);display:flex;flex-direction:column;position:sticky;top:0;height:100vh;overflow-y:auto;font-size:var(--fs-sm)}
.brand{display:flex;align-items:center;gap:var(--sp-2);padding:var(--sp-4);color:var(--text);font-weight:700;font-size:var(--fs-md);text-decoration:none}
.logo{width:24px;height:24px;border-radius:var(--rad);background:var(--accent);display:grid;place-items:center;color:var(--on-accent)}
.side nav{padding:0 var(--sp-2);flex:1}
.side nav a,.side-foot a,.tour-start,.demo-switch>summary,.navgroup>summary{display:flex;align-items:center;gap:var(--sp-2);min-height:36px;padding:var(--sp-1) var(--sp-3);border-radius:var(--rad-pill);color:var(--text-2);text-decoration:none}
.side nav a{color:var(--text);margin:1px 0}
.side nav a .ic{color:var(--text-2)}
.side nav a:hover,.side-foot a:hover,.tour-start:hover,.demo-switch>summary:hover,.navgroup>summary:hover{background:var(--panel);color:var(--text)}
.side nav a[aria-current=page],.side nav a[aria-current=page]:hover{background:var(--accent);color:var(--on-accent);font-weight:600}
.side nav a[aria-current=page] .ic,.side nav a[aria-current=page] .count{color:var(--on-accent)}
.side .count{margin-left:auto;font-weight:600;font-variant-numeric:tabular-nums;color:var(--text-2)}
.side-foot{padding:var(--sp-2);border-top:1px solid var(--line)}
.side-foot a.cur{color:var(--text);font-weight:600}
.tour-start{background:none;border:0;font:inherit;width:100%;justify-content:flex-start;cursor:pointer}
.navgroup{margin:var(--sp-3) 0 0}
.navgroup>summary{list-style:none;cursor:pointer;justify-content:space-between;font-size:var(--fs-xs);font-weight:600}
.demo-switch>summary{cursor:pointer}
.navgroup>summary::-webkit-details-marker{display:none}
.navgroup>summary::after{content:"";width:6px;height:6px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:rotate(-45deg);transition:transform var(--t-fast)}
.navgroup[open]>summary::after{transform:rotate(45deg)}
.main-col{min-width:0;display:flex;flex-direction:column}
.top{display:flex;align-items:center;gap:var(--sp-3);min-height:48px;padding:var(--sp-2) var(--sp-5);border-bottom:1px solid var(--line);font-size:var(--fs-sm)}
.top .sp{flex:1}
.crumbs{display:flex;align-items:center;gap:var(--sp-1);flex-wrap:wrap;color:var(--text-2)}
.crumbs a{color:var(--text-2);text-decoration:none}.crumbs a:hover{text-decoration:underline}
.crumbs [aria-current]{color:var(--text);font-weight:600}
.who{display:flex;align-items:center;gap:var(--sp-2)}
.who .role{color:var(--text-2);border-left:1px solid var(--line);padding-left:var(--sp-2)}
.menu-btn{display:none}
.top button.menu-btn{place-items:center;width:44px;height:44px;padding:0;background:none;border:1px solid var(--line);color:var(--text)}
.company-switch{display:flex;align-items:center;gap:var(--sp-2)}
.company-switch label{margin:0}
.company-switch select{width:auto;margin:0}
main{padding:var(--sp-5);max-width:1200px;width:100%}
.scrim{display:none}

/* page and sections: separated by rules and space, not boxes */
.page-head{display:flex;justify-content:space-between;align-items:flex-start;gap:var(--sp-4);flex-wrap:wrap;margin-bottom:var(--sp-5)}
.page-desc{color:var(--text-2);margin:var(--sp-1) 0 0}
.page-actions{display:flex;gap:var(--sp-2);flex-wrap:wrap}
.stack{display:flex;flex-direction:column;gap:var(--sp-4)}
.card{min-width:0;background:var(--surface);border:1px solid var(--line);border-radius:var(--rad-lg);padding:var(--sp-4) var(--sp-5)}
.card .table-wrap{border:0;border-radius:0}
.card-head{display:flex;justify-content:space-between;align-items:center;gap:var(--sp-3);flex-wrap:wrap;margin-bottom:var(--sp-3);font-size:var(--fs-sm)}
.card-desc{margin:calc(var(--sp-2) * -1) 0 var(--sp-3)}
.card.keyscope{background:var(--panel)}
.grid-2,.cols-2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:var(--sp-5)}
.cols{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:var(--sp-6);align-items:start}
.cols-3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--sp-5)}
.bento{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:var(--sp-4);align-items:start}
.bento>*{min-width:0}.span-12{grid-column:span 12}.span-8{grid-column:span 8}.span-6{grid-column:span 6}.span-4{grid-column:span 4}

/* summary figures: one panel, divided */
.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));background:var(--surface);border:1px solid var(--line);border-radius:var(--rad-lg);overflow:hidden}
.stat{display:flex;flex-direction:column;padding:var(--sp-3) var(--sp-4);color:var(--text);text-decoration:none;border-left:1px solid var(--line)}
.stat:first-child{border-left:0}
a.stat{transition:background var(--t-fast)}a.stat:hover{background:var(--panel)}
.stat-label,.stat-hint{font-size:var(--fs-xs);color:var(--text-2)}
.stat-value{font-size:var(--fs-xl);font-weight:600;line-height:1.3;font-variant-numeric:tabular-nums}
.stat-hint{min-height:18px}
.record .stat-value{display:flex;align-items:center;min-height:32px;font-size:var(--fs-md);overflow-wrap:anywhere}
.record .av{flex:none}
.stat.ok .stat-value{color:var(--ok)}.stat.warn .stat-value{color:var(--warn)}.stat.bad .stat-value{color:var(--bad)}.stat.info .stat-value{color:var(--accent-ink)}

/* dashboard: timeline beside highlights, avatars, record strip */
.board{display:grid;grid-template-columns:minmax(0,1fr) 264px;gap:var(--sp-4);align-items:stretch}
.board>.card{display:flex;flex-direction:column}
.hl-col{display:flex;flex-direction:column;gap:var(--sp-3)}
.hl{display:flex;flex:1;flex-direction:column;justify-content:center;gap:var(--sp-1);padding:var(--sp-3) var(--sp-4);border-radius:var(--rad-lg);background:var(--accent-bg);color:var(--text);text-decoration:none;font-size:var(--fs-sm);transition:transform var(--t-fast)}
.hl:hover{transform:translateY(-1px)}
.hl-kind,.hl-note{font-size:var(--fs-xs);color:var(--text-2)}
.hl b{overflow-wrap:anywhere;line-height:1.35}
.hl.dark{background:var(--hero);color:var(--hero-text)}.hl.dark .hl-kind,.hl.dark .hl-note{color:var(--hero-soft)}
.hl.bad{background:var(--bad-bg)}
.keys{display:flex;gap:var(--sp-4);list-style:none;margin:0 0 var(--sp-3);padding:0;font-size:var(--fs-xs);color:var(--text-2)}
.keys li{display:flex;align-items:center;gap:var(--sp-2)}.keys li::before{content:"";width:12px;border-top:2px solid var(--d1)}
.keys li.s-bad::before{border-top:2px dashed var(--d-bad)}.keys b{color:var(--text);font-variant-numeric:tabular-nums}
.plot{position:relative;flex:1;min-height:180px;border-bottom:1px solid var(--line)}
.plot svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.plot polyline{fill:none;stroke-width:2.5;stroke-linejoin:round;stroke-linecap:round;vector-effect:non-scaling-stroke}
.plot .s-main{stroke:var(--d1)}.plot .s-bad{stroke:var(--d-bad);stroke-dasharray:3 5}
.plot-max{position:absolute;top:0;left:0;font-size:var(--fs-xs);color:var(--text-2)}
.axis{display:flex;justify-content:space-between;margin-top:var(--sp-2);font-size:var(--fs-xs);color:var(--text-2)}
.av{display:inline-grid;place-items:center;width:28px;height:28px;margin-right:var(--sp-2);border-radius:50%;background:var(--accent-bg);color:var(--accent-ink);font-size:var(--fs-xs);font-weight:600;vertical-align:middle}
.segments{display:inline-flex;gap:var(--sp-1);padding:var(--sp-1);background:var(--panel);border-radius:var(--rad-pill)}
.segments a{padding:var(--sp-1) var(--sp-3);border-radius:var(--rad-pill);color:var(--text-2);font-size:var(--fs-xs);text-decoration:none}
.segments a[aria-current=true]{background:var(--accent);color:var(--on-accent);font-weight:600}
.split{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:var(--sp-4);align-items:start}
.rail .radar-grid{grid-template-columns:minmax(0,1fr)}.rail .radar-svg{margin:0 auto}

.empty{padding:var(--sp-5) var(--sp-4);color:var(--text-2);border:1px dashed var(--line-strong);border-radius:var(--rad-lg)}
.empty p{margin:0 0 var(--sp-3)}
.empty-ic{display:none}
.empty-title{font-weight:600;color:var(--text)}

/* status */
.chip{display:inline-flex;align-items:center;gap:var(--sp-1);padding:1px var(--sp-2);border-radius:var(--rad-pill);font-size:var(--fs-xs);font-weight:500;white-space:nowrap;background:var(--neutral-bg);color:var(--neutral)}
.chip.ok{background:var(--ok-bg);color:var(--ok)}.chip.warn{background:var(--warn-bg);color:var(--warn)}.chip.bad{background:var(--bad-bg);color:var(--bad)}.chip.info{background:var(--accent-bg);color:var(--accent-ink)}
.alert{display:flex;gap:var(--sp-3);align-items:flex-start;padding:var(--sp-3);border:1px solid;border-radius:var(--rad);font-size:var(--fs-sm)}
.alert>div{min-width:0;overflow-wrap:anywhere}
.alert.info{background:var(--panel);border-color:var(--line);color:var(--text)}
.alert.ok{background:var(--ok-bg);border-color:var(--ok-line);color:var(--ok)}
.alert.warn{background:var(--warn-bg);border-color:var(--warn-line);color:var(--warn)}
.alert.bad{background:var(--bad-bg);border-color:var(--bad-line);color:var(--bad)}

/* buttons and forms */
.btn,button{display:inline-flex;align-items:center;justify-content:center;gap:var(--sp-2);min-height:var(--ctl);padding:var(--sp-1) var(--sp-3);border:1px solid transparent;border-radius:var(--rad-pill);background:var(--accent);color:var(--on-accent);font-family:inherit;font-size:var(--fs-sm);font-weight:600;line-height:1.2;text-decoration:none;cursor:pointer;transition:background var(--t-fast),border-color var(--t-fast),transform var(--t-fast)}
.btn:hover,button:hover{background:var(--accent-hover)}
.btn:active,button:active{transform:translateY(1px)}
.btn.secondary,button.secondary{background:var(--surface);color:var(--text);border-color:var(--line-strong)}
.btn.secondary:hover,button.secondary:hover{background:var(--panel);border-color:var(--field-line)}
.btn.danger,button.danger{background:var(--danger);color:var(--hero-text)}.btn.danger:hover,button.danger:hover{background:var(--danger-dk)}
.btn.success,button.success{background:var(--success);color:var(--hero-text)}.btn.success:hover,button.success:hover{background:var(--success-dk)}
.btn.sm{min-height:var(--ctl-sm);padding:var(--sp-1) var(--sp-2)}
.btn:disabled,button:disabled,[aria-disabled=true]{opacity:.5;cursor:not-allowed;pointer-events:none}
[aria-busy=true]::before{content:"";width:12px;height:12px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(1turn)}}
label{display:block;font-size:var(--fs-sm);font-weight:600;margin:0 0 var(--sp-1)}
.req{color:var(--bad);font-weight:400}
.hint{font-size:var(--fs-sm);color:var(--text-2);margin:calc(var(--sp-3) * -1) 0 var(--sp-4)}
input,select,textarea{width:100%;min-height:var(--ctl);margin:0 0 var(--sp-4);padding:var(--sp-1) var(--sp-2);font-family:inherit;font-size:var(--fs-md);color:var(--text);background:var(--surface);border:1px solid var(--field-line);border-radius:var(--rad)}
input:hover,select:hover,textarea:hover{border-color:var(--text-2)}
input:focus-visible,select:focus-visible,textarea:focus-visible{outline-offset:0;border-color:var(--focus)}
input:disabled,select:disabled,textarea:disabled{background:var(--panel);opacity:.6}
::placeholder{color:var(--text-2)}
[aria-invalid=true]{border-color:var(--bad)}
.field-error{color:var(--bad);font-size:var(--fs-sm);margin:calc(var(--sp-3) * -1) 0 var(--sp-4)}
textarea{resize:vertical}
input[type=file]{padding:var(--sp-1);min-height:0}
input[type=checkbox],input[type=radio]{width:auto;min-height:0;margin:0 var(--sp-2) 0 0;vertical-align:middle;accent-color:var(--accent)}
fieldset{border:0;padding:0;margin:0 0 var(--sp-2)}
legend{font-size:var(--fs-sm);font-weight:600;padding:0;margin-bottom:var(--sp-2)}
.check{display:flex;align-items:center;gap:var(--sp-1);margin:var(--sp-1) 0;font-weight:400}
.field-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 var(--sp-4)}
.form-actions{display:flex;gap:var(--sp-2);flex-wrap:wrap;align-items:center;margin-top:var(--sp-1)}

/* tables */
.table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:var(--rad-lg);background:var(--surface)}
table.data{width:100%;border-collapse:collapse;font-size:var(--fs-sm);font-variant-numeric:tabular-nums}
table.data th{background:var(--surface);color:var(--text-2);font-size:var(--fs-xs);font-weight:600;text-align:left;padding:var(--sp-2) var(--sp-3);border-bottom:1px solid var(--line);white-space:nowrap}
table.data td{padding:var(--sp-2) var(--sp-3);border-bottom:1px solid var(--line-2);vertical-align:top;overflow-wrap:anywhere}
table.data td:first-child,table.data td .btn{white-space:nowrap}
table.data tr:last-child td{border-bottom:0}
table.data tbody tr:hover{background:var(--panel)}
.trunc{display:block;max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.toolbar{display:flex;gap:var(--sp-3);flex-wrap:wrap;align-items:center;margin-bottom:var(--sp-3)}
.toolbar form{display:flex;gap:var(--sp-2);flex:1;min-width:220px}
.toolbar input{margin:0}
.tabs{display:flex;gap:var(--sp-1);flex-wrap:wrap;border-bottom:1px solid var(--line);flex:1}
.tabs a{display:inline-flex;align-items:center;min-height:var(--ctl);padding:0 var(--sp-3);color:var(--text-2);text-decoration:none;font-size:var(--fs-sm);border-bottom:2px solid transparent;margin-bottom:-1px}
.tabs a:hover{color:var(--text);background:var(--panel)}
.tabs a[aria-current=true]{color:var(--text);font-weight:600;border-bottom-color:var(--accent)}
.pager{display:flex;gap:var(--sp-3);align-items:center;justify-content:flex-end;margin-top:var(--sp-3)}

/* steps and checklist */
.steps{list-style:none;counter-reset:s;display:flex;gap:var(--sp-4);flex-wrap:wrap;margin:var(--sp-3) 0 0;padding:0;font-size:var(--fs-sm)}
.steps li{counter-increment:s}.steps li::before{content:counter(s) ". ";color:var(--text-2)}
.welcome{background:var(--panel);border-radius:var(--rad-lg);padding:var(--sp-4)}
.checklist{list-style:none;margin:0;padding:0}
.checklist li{display:flex;gap:var(--sp-3);padding:var(--sp-3) 0;border-top:1px solid var(--line-2)}
.checklist .dot{width:24px;height:24px;display:grid;place-items:center;border:1px solid var(--line-strong);font-size:var(--fs-xs);font-weight:600}
.checklist .done .dot{background:var(--ok-bg);border-color:var(--ok-line);color:var(--ok)}
.checklist .done b{text-decoration:line-through;color:var(--text-2)}

/* verdict and findings */
.verdict{display:flex;gap:var(--sp-3);align-items:flex-start}
.verdict>.ic{margin-top:var(--sp-1)}
.verdict.ok{color:var(--ok)}.verdict.warn{color:var(--warn)}.verdict.bad{color:var(--bad)}
.verdict h2{font-size:var(--fs-lg)}
.verdict p{color:var(--text);margin:var(--sp-1) 0 0}
.finding{padding:var(--sp-3) 0;border-top:1px solid var(--line-2)}
.finding-top{display:flex;gap:var(--sp-2);align-items:center;flex-wrap:wrap;margin-bottom:var(--sp-1)}
.finding-top .chip{flex:none}
.finding dl,.sample-result dl{display:grid;grid-template-columns:120px minmax(0,1fr);gap:var(--sp-1) var(--sp-3);margin:var(--sp-2) 0 0;font-size:var(--fs-sm)}
.finding dt,.sample-result dt,.kv dt,.rec-row dt{color:var(--text-2)}
.finding dd,.sample-result dd,.kv dd,.rec-row dd{margin:0;overflow-wrap:anywhere}
.sec-title{font-size:var(--fs-sm);font-weight:600;margin:var(--sp-5) 0 var(--sp-2)}
.sec-title:first-child{margin-top:0}
.kv{display:grid;grid-template-columns:140px minmax(0,1fr);gap:var(--sp-2) var(--sp-3);margin:0;font-size:var(--fs-sm)}
.tr-row{display:grid;grid-template-columns:48px minmax(0,1fr) auto;gap:var(--sp-3);padding:var(--sp-2) 0;border-bottom:1px solid var(--line-2)}
.tr-row time{color:var(--text-2);font-variant-numeric:tabular-nums;font-size:var(--fs-sm)}
.tr-row.low{background:var(--warn-bg);padding-left:var(--sp-2);padding-right:var(--sp-2)}
.timeline{list-style:none;margin:0;padding:0}
.timeline li{display:grid;grid-template-columns:140px minmax(0,1fr);gap:var(--sp-3);padding:var(--sp-2) 0;border-bottom:1px solid var(--line-2);font-size:var(--fs-sm)}
.timeline li:last-child,.tr-row:last-child{border-bottom:0}
.timeline .when{color:var(--text-2);font-variant-numeric:tabular-nums}
.span-4 .timeline li{grid-template-columns:minmax(0,1fr);gap:0}
.approval-record{margin-top:var(--sp-4);border:1px solid var(--ok-line);border-radius:var(--rad-lg);padding:var(--sp-3) var(--sp-4)}
.rec-title{display:flex;align-items:center;gap:var(--sp-2);margin:0 0 var(--sp-2);font-weight:600;color:var(--ok)}
.approval-record dl{margin:0}
.rec-row{display:grid;grid-template-columns:180px minmax(0,1fr);gap:var(--sp-3);padding:var(--sp-2) 0;border-top:1px solid var(--line-2);font-size:var(--fs-sm)}
.rec-id{font-family:var(--mono);font-size:var(--fs-md);font-weight:700}
.evidence summary{display:flex;flex-direction:column;justify-content:center;min-height:44px;padding:var(--sp-3) 0;cursor:pointer;list-style:none;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.evidence summary::-webkit-details-marker{display:none}
.evidence summary:hover{background:var(--panel)}
.evidence-title{font-weight:600}
.evidence-title::before{content:"";display:inline-block;width:6px;height:6px;margin-right:var(--sp-2);border-right:1.5px solid;border-bottom:1.5px solid;transform:rotate(-45deg);transition:transform var(--t-fast)}
.evidence[open] .evidence-title::before{transform:rotate(45deg)}
.evidence-body{margin-top:var(--sp-4)}

/* submit */
.method{display:flex;gap:var(--sp-1);flex-wrap:wrap;margin-bottom:var(--sp-4);border-bottom:1px solid var(--line)}
.method [role=tab]{background:none;color:var(--text-2);margin-bottom:var(--sp-2);font-weight:400}
.method [role=tab]:hover{background:var(--panel);color:var(--text)}
.method [role=tab][aria-selected=true]{background:var(--accent);color:var(--on-accent);font-weight:600}
.dropzone{border:1px dashed var(--field-line);border-radius:var(--rad-lg);padding:var(--sp-5) var(--sp-4);margin-bottom:var(--sp-4);cursor:pointer;background:var(--surface);transition:background var(--t-fast),border-color var(--t-fast)}
.dropzone p{margin:var(--sp-1) 0 var(--sp-2)}
.dropzone:focus-within{outline:2px solid var(--focus);outline-offset:2px}
.dropzone.over,.dropzone:hover{border-color:var(--accent);background:var(--accent-bg)}
.dropzone input{position:absolute;opacity:0;width:1px;height:1px;min-height:0;margin:0}
.picked{display:none;align-items:center;gap:var(--sp-2);padding:var(--sp-2) var(--sp-3);border:1px solid var(--line);border-radius:var(--rad);margin-bottom:var(--sp-4)}
.picked.on{display:flex}.picked b{overflow-wrap:anywhere}.picked .sp{flex:1}

/* overlays */
dialog.dlg{border:0;border-radius:var(--rad-lg);padding:0;width:min(480px,calc(100vw - 32px));background:var(--surface);color:var(--text);box-shadow:var(--sh-pop)}
dialog.dlg[open]{animation:rise var(--t-panel)}
@keyframes rise{from{opacity:0;transform:translateY(8px)}}
dialog.dlg::backdrop{background:var(--scrim)}
dialog.dlg form{padding:var(--sp-5)}
dialog.dlg h2{margin-bottom:var(--sp-2);font-size:var(--fs-lg)}
.dlg-actions{display:flex;justify-content:flex-end;gap:var(--sp-2);flex-wrap:wrap}
#toasts{position:fixed;right:var(--sp-4);bottom:var(--sp-4);display:flex;flex-direction:column;gap:var(--sp-2);z-index:60}
.toast{background:var(--tip-bg);color:var(--tip-text);padding:var(--sp-3) var(--sp-4);border-radius:var(--rad);box-shadow:var(--sh-pop);max-width:340px;font-size:var(--fs-sm);animation:rise var(--t-panel)}
.tour-ring{position:fixed;z-index:90;border-radius:var(--rad);box-shadow:0 0 0 2px var(--focus),0 0 0 9999px var(--scrim);pointer-events:none;transition:all var(--t-panel)}
.tour-pop{position:fixed;z-index:91;width:min(340px,calc(100vw - 32px));background:var(--surface);color:var(--text);border-radius:var(--rad-lg);box-shadow:var(--sh-pop);padding:var(--sp-4)}
.tour-pop h3{margin:0 0 var(--sp-1)}.tour-pop p{font-size:var(--fs-sm);color:var(--text-2)}
.tour-pop .tour-row{display:flex;gap:var(--sp-2);align-items:center}.tour-pop .tour-n{font-size:var(--fs-xs);color:var(--text-2);margin-right:auto}

/* signed-out pages */
.land{max-width:1080px;margin:0 auto;padding:var(--sp-5) var(--sp-5) var(--sp-7)}
.land main{padding:0;max-width:none}
.land-brand{display:flex;align-items:center;gap:var(--sp-2);font-weight:700;margin-bottom:var(--sp-7);color:var(--text)}
.land-top{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:var(--sp-7);align-items:start;margin-bottom:var(--sp-7)}
.land-hero h1{font-size:var(--fs-hero);line-height:1.15;margin-bottom:var(--sp-3)}
.sample{background:var(--surface);border:1px solid var(--line);border-radius:var(--rad-lg);padding:var(--sp-4)}
.sample-tag,.sample-foot{margin:0;font-size:var(--fs-sm);color:var(--text-2)}
.sample-copy{margin:var(--sp-2) 0 var(--sp-3)}
.sample-copy mark{background:var(--bad-bg);color:var(--bad);padding:0 2px}
.sample-result{border-top:1px solid var(--line);padding-top:var(--sp-3);margin-bottom:var(--sp-3)}
.roles{list-style:none;margin:0 0 var(--sp-6);padding:0;border-top:1px solid var(--line)}
.roles li{display:grid;grid-template-columns:220px minmax(0,1fr) auto;gap:var(--sp-4);align-items:center;padding:var(--sp-3) 0;border-bottom:1px solid var(--line)}
.roles p{margin:0;color:var(--text-2);font-size:var(--fs-sm)}
.roles .btn{min-width:176px}

/* risk radar */
.radar-wrap,.claim-graph,.rewrite-variants,.radar-dims{display:flex;flex-direction:column;gap:var(--sp-2)}
.radar-wrap{gap:var(--sp-4)}
.radar-score{display:flex;gap:var(--sp-3);align-items:center}
.radar-num{display:grid;place-items:center;min-width:56px;min-height:56px;padding:0 var(--sp-2);border-radius:var(--rad-lg);font-size:var(--fs-xl);font-weight:600;font-variant-numeric:tabular-nums}
.radar-grid{display:grid;grid-template-columns:minmax(240px,340px) minmax(0,1fr);gap:var(--sp-4);align-items:start}
.radar-svg{display:block;max-width:100%;height:auto;border:1px solid var(--line);border-radius:var(--rad-lg);background:var(--surface)}
.radar-low{--band:var(--ok)}.radar-med{--band:var(--warn)}.radar-high,.radar-crit{--band:var(--bad)}
.radar-data{fill:var(--band);fill-opacity:.18;stroke:var(--band);stroke-width:2}.radar-crit .radar-data{fill-opacity:.3}.radar-dot{fill:var(--band)}
.radar-ring{fill:none;stroke:var(--line-strong)}.radar-axis{stroke:var(--line-strong)}
.radar-label{font-size:var(--fs-xs);fill:var(--text-2);font-family:var(--font)}
.radar-dim{border-bottom:1px solid var(--line-2)}
.radar-dim summary{display:flex;gap:var(--sp-2);align-items:center;flex-wrap:wrap;cursor:pointer;min-height:var(--ctl);list-style:none;font-size:var(--fs-sm)}
.radar-dim summary::-webkit-details-marker{display:none}
.radar-dim summary:hover{background:var(--panel)}
.radar-cites{margin:0;padding:0 0 var(--sp-3) var(--sp-5);font-size:var(--fs-sm)}

/* claim to fact, guideline health, rewrites */
.claim-edge{display:grid;grid-template-columns:minmax(0,1.1fr) 24px minmax(0,1.1fr) minmax(120px,.8fr);gap:var(--sp-3);align-items:center;padding:var(--sp-3) 0;border-bottom:1px solid var(--line-2);font-size:var(--fs-sm)}
.claim-node{min-width:0}.claim-node b{display:block;overflow-wrap:anywhere}
.claim-arrow{display:grid;place-items:center;color:var(--text-2)}
.claim-meta{display:flex;flex-direction:column;gap:var(--sp-1);align-items:flex-start}
.health-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:var(--sp-3)}
.health-card{border:1px solid var(--line);border-radius:var(--rad-lg);padding:var(--sp-3) var(--sp-4);background:var(--surface)}
.health-card.warn{border-color:var(--warn-line)}.health-card.ok{border-color:var(--ok-line)}.health-card.info{background:var(--panel)}
.health-top{display:flex;gap:var(--sp-2);align-items:center;flex-wrap:wrap}
.rewrite-box{border:1px solid var(--line);border-radius:var(--rad);padding:var(--sp-3);background:var(--panel);margin-top:var(--sp-2)}
.rewrite-variants{margin-top:var(--sp-2)}
.rewrite-var{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:var(--sp-3);align-items:start;padding:var(--sp-2) 0;border-top:1px solid var(--line)}
.rewrite-var .strat,.side-by-side .lbl{font-size:var(--fs-xs);font-weight:600;color:var(--text-2)}
.side-by-side{display:grid;grid-template-columns:1fr 1fr;gap:var(--sp-3);margin-top:var(--sp-2)}
.side-by-side .pane{padding:var(--sp-2) var(--sp-3);border-radius:var(--rad);border:1px solid var(--line);font-size:var(--fs-sm)}
.side-by-side .pane.orig{background:var(--bad-bg);border-color:var(--bad-line)}
.side-by-side .pane.fix{background:var(--ok-bg);border-color:var(--ok-line)}

/* charts */
.donut-wrap{display:flex;align-items:center;gap:var(--sp-5);flex-wrap:wrap}
.donut{position:relative;width:128px;height:128px;flex:none}
.donut svg{width:100%;height:100%;transform:rotate(-90deg)}
.donut .track{fill:none;stroke:var(--line-2);stroke-width:4}
.donut .seg{fill:none;stroke-width:4}
.donut-center{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}
.donut-center b{font-size:var(--fs-lg);font-variant-numeric:tabular-nums}
.donut-center span{font-size:var(--fs-xs);color:var(--text-2)}
.legend{list-style:none;margin:0;padding:0;display:grid;gap:var(--sp-2);flex:1;min-width:150px;font-size:var(--fs-sm)}
.legend li{display:flex;align-items:center;gap:var(--sp-2)}
.legend .lv{margin-left:auto;font-weight:600;font-variant-numeric:tabular-nums}
.legend .lp{color:var(--text-2);min-width:40px;text-align:right}
.dot{width:8px;height:8px;border-radius:50%;flex:none}
.c-ok{background:var(--d-ok);stroke:var(--d-ok)}.c-warn{background:var(--d-warn);stroke:var(--d-warn)}.c-bad{background:var(--d-bad);stroke:var(--d-bad)}
.c-neutral{background:var(--d-neutral);stroke:var(--d-neutral)}.c-d1,.c-d2,.c-d3{background:var(--d1);stroke:var(--d1)}
.hbars{list-style:none;margin:0;padding:0;display:grid;gap:var(--sp-3);font-size:var(--fs-sm)}
.hb-top{display:flex;justify-content:space-between;gap:var(--sp-3);margin-bottom:var(--sp-1);font-variant-numeric:tabular-nums}
.hb-track{height:4px;background:var(--line-2)}
.hb-fill{display:block;height:100%;width:calc(var(--v) * 1%);background:var(--d1)}
.vbars{display:flex;align-items:flex-end;gap:var(--sp-2);height:120px;max-width:560px}
.vb{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:var(--sp-1);height:100%;min-width:0}
.vb-bar{width:100%;max-width:32px;height:calc(var(--v) * 1%);min-height:2px;background:var(--line-strong)}
.vb.on .vb-bar{background:var(--d1)}
.vb-n,.vb-l{font-size:var(--fs-xs);color:var(--text-2);font-variant-numeric:tabular-nums}
.chart-empty{color:var(--text-2);font-size:var(--fs-sm);margin:0}

/* utilities used by the page templates */
.u-narrow{max-width:460px;margin-left:auto;margin-right:auto}.u-form{max-width:520px;margin:var(--sp-7) auto}.u-w200{max-width:200px}.u-w340{max-width:340px}.u-w100{width:100%}
.u-list{margin:0;padding-left:var(--sp-5)}.u-indent{padding-left:var(--sp-5)}.u-inline{display:inline}.u-fs13{font-size:var(--fs-sm)}
.u-m0{margin:0}.u-my14{margin:var(--sp-3) 0}.u-m10-14{margin:var(--sp-2) 0 var(--sp-3)}
.u-mt0{margin-top:0}.u-mt4{margin-top:var(--sp-1)}.u-mt6,.u-mt8{margin-top:var(--sp-2)}.u-mt10,.u-mt12{margin-top:var(--sp-3)}.u-mt14,.u-mt16{margin-top:var(--sp-4)}.u-mt20,.u-mt22{margin-top:var(--sp-5)}
.u-mb4{margin-bottom:var(--sp-1)}.u-mb6,.u-mb10{margin-bottom:var(--sp-2)}.u-mb12{margin-bottom:var(--sp-3)}.u-mb28{margin-bottom:var(--sp-6)}
.note-disclosure{margin:var(--sp-2) 0 var(--sp-4)}.check-row{padding:var(--sp-2) 0;border-bottom:1px solid var(--line-2)}.check-row-top{display:flex;gap:var(--sp-2);align-items:center;justify-content:space-between;flex-wrap:wrap}
.plain-list{list-style:none;margin:0;padding:0}.sort-select{width:auto;margin:0;flex:none}.inline-add{flex:1;min-width:200px;margin:0}.based-on{padding:var(--sp-2) 0 0 var(--sp-3)}
.revoke-form{display:inline-block;margin:2px var(--sp-2) 2px 0}.all-projects{display:block;font-weight:600}.sub-project{display:block;margin-left:var(--sp-5)}
.example-pre{white-space:pre-wrap;background:var(--panel);border:1px solid var(--line);border-radius:var(--rad);padding:var(--sp-3);margin:0 0 var(--sp-2)}
.media-player{width:100%;max-height:360px;margin:var(--sp-2) 0 var(--sp-3);background:var(--media-bg);border-radius:var(--rad-lg)}

@media (max-width:1100px){.board,.split{grid-template-columns:minmax(0,1fr)}.span-8,.span-6,.span-4{grid-column:span 12}.cols,.cols-3,.cols-2{grid-template-columns:minmax(0,1fr)}}
@media (max-width:900px){
  .land-top{grid-template-columns:minmax(0,1fr);gap:var(--sp-5)}
  .shell{grid-template-columns:minmax(0,1fr)}
  .side{position:fixed;left:0;top:0;bottom:0;width:272px;z-index:50;transform:translateX(-100%);visibility:hidden;transition:transform var(--t-panel),visibility var(--t-panel)}
  .side.open{transform:none;visibility:visible}
  .scrim.on{display:block;position:fixed;inset:0;background:var(--scrim);z-index:40}
  .top button.menu-btn{display:grid}
  .top{padding-left:var(--sp-4);padding-right:var(--sp-4)}main{padding:var(--sp-4)}
  .grid-2,.field-grid,.radar-grid,.health-grid,.side-by-side,.claim-edge{grid-template-columns:minmax(0,1fr)}
  .claim-arrow,.who .name{display:none}
}
@media (max-width:640px){
  h1{font-size:var(--fs-lg)}
  .stats{grid-template-columns:repeat(2,minmax(0,1fr))}
  .stat:nth-child(3){border-left:0}.stat:nth-child(n+3){border-top:1px solid var(--line)}
  .roles li{grid-template-columns:minmax(0,1fr)}
  table.data thead{position:absolute;left:-9999px}
  table.data,table.data tbody,table.data tr,table.data td{display:block;width:100%}
  table.data tr{padding:var(--sp-2) var(--sp-3);border-bottom:1px solid var(--line)}
  table.data td{display:grid;grid-template-columns:96px minmax(0,1fr);gap:var(--sp-2);border:0;padding:var(--sp-1) 0}
  table.data td:first-child{white-space:normal}
  table.data td>*{grid-column:2}
  table.data td::before{content:attr(data-label);color:var(--text-2);font-size:var(--fs-xs);font-weight:600}
  .trunc{max-width:none;white-space:normal}
  table.data td .chip{white-space:normal}
  .finding dl,.sample-result dl,.kv,.timeline li,.rec-row{grid-template-columns:minmax(0,1fr)}
  .tr-row{grid-template-columns:44px minmax(0,1fr)}.tr-row .conf{grid-column:2}
  .company-switch span,.who .role{display:none}
}
@media (pointer:coarse){:root{--ctl:44px;--ctl-sm:44px}.side nav a,.side-foot a,.tour-start,.demo-switch>summary,.navgroup>summary{min-height:44px}}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important;scroll-behavior:auto!important}}
"""

# ------------------------------------------------------------------------- JS
JS = """
(function(){
  var $=function(s,r){return (r||document).querySelector(s)},$$=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
  // mobile nav
  var side=$('#side'),scrim=$('#scrim'),mb=$('#menu-btn');
  function nav(open){if(!side)return;side.classList.toggle('open',open);scrim.classList.toggle('on',open);mb.setAttribute('aria-expanded',open)}
  if(mb){mb.addEventListener('click',function(){nav(!side.classList.contains('open'))});scrim.addEventListener('click',function(){nav(false)});
    document.addEventListener('keydown',function(ev){if(ev.key==='Escape')nav(false)})}
  // guided tour: points at each menu item and says what it is for (starts once for a new user, and from "Take the tour")
  (function(){
    var cfg=$('#tour-data');if(!cfg)return;
    var steps=JSON.parse(cfg.textContent||'[]'),key='bg_tour_done_'+cfg.getAttribute('data-user'),i=0,ring,pop,opener;
    function store(){try{localStorage.setItem(key,'1')}catch(e){}}
    function seen(){try{return localStorage.getItem(key)==='1'}catch(e){return true}}
    function close(){if(ring)ring.remove();if(pop)pop.remove();ring=pop=null;store();document.removeEventListener('keydown',onKey);if(opener&&opener.focus&&document.contains(opener))opener.focus();opener=null}
    function onKey(ev){if(ev.key==='Tab'&&pop){var f=pop.querySelectorAll('button');if(f.length){var a=f[0],z=f[f.length-1];if(ev.shiftKey&&document.activeElement===a){ev.preventDefault();z.focus()}else if(!ev.shiftKey&&document.activeElement===z){ev.preventDefault();a.focus()}else if(!pop.contains(document.activeElement)){ev.preventDefault();a.focus()}}}if(ev.key==='Escape')close();if(ev.key==='ArrowRight')go(i+1);if(ev.key==='ArrowLeft'&&i>0)go(i-1)}
    function go(n){
      if(n>=steps.length){close();return}
      i=n;var s=steps[i],el=s.href?$('#side nav a[href="'+s.href+'"]'):null;
      if(el){var grp=el.closest('details');if(grp)grp.open=true}
      var small=window.matchMedia('(max-width:900px)').matches;
      if(el&&small&&typeof nav==='function'&&!side.classList.contains('open')){nav(true);setTimeout(function(){go(n)},320);return}
      if(!ring){ring=document.createElement('div');ring.className='tour-ring';document.body.appendChild(ring)}
      if(!pop){opener=document.activeElement;pop=document.createElement('div');pop.className='tour-pop';pop.setAttribute('role','dialog');pop.setAttribute('aria-modal','true');
        pop.setAttribute('aria-labelledby','tour-t');document.body.appendChild(pop);document.addEventListener('keydown',onKey)}
      pop.innerHTML='<h3 id="tour-t"></h3><p></p><div class="tour-row"><span class="tour-n"></span>'
        +(i>0?'<button type="button" class="btn secondary sm" data-t="back">Back</button>':'<button type="button" class="btn secondary sm" data-t="skip">Skip</button>')
        +'<button type="button" class="btn sm" data-t="next">'+(i===steps.length-1?'Finish':'Next')+'</button></div>';
      pop.querySelector('h3').textContent=s.title;pop.querySelector('p').textContent=s.text;
      pop.querySelector('.tour-n').textContent=(i+1)+' of '+steps.length;
      pop.querySelector('[data-t=next]').onclick=function(){go(i+1)};
      var b=pop.querySelector('[data-t=back]');if(b)b.onclick=function(){go(i-1)};
      var k=pop.querySelector('[data-t=skip]');if(k)k.onclick=close;
      place(el);
      if(small&&el)setTimeout(function(){if(pop)place(el)},380);   // the menu slides in on phones: measure again when it has stopped
      pop.querySelector('[data-t=next]').focus();
    }
    function place(el){
      if(el){
        el.scrollIntoView({block:'nearest'});
        var r=el.getBoundingClientRect();
        ring.style.display='block';ring.style.left=(r.left-4)+'px';ring.style.top=(r.top-4)+'px';ring.style.width=(r.width+8)+'px';ring.style.height=(r.height+8)+'px';
        pop.classList.remove('center');
        var left=r.right+16,top=Math.max(12,Math.min(r.top-10,window.innerHeight-pop.offsetHeight-12));
        if(left+pop.offsetWidth>window.innerWidth-8){
          left=Math.max(8,(window.innerWidth-pop.offsetWidth)/2);pop.classList.add('center');
          top=(r.bottom+12+pop.offsetHeight<window.innerHeight)?r.bottom+12:Math.max(8,r.top-pop.offsetHeight-12)}
        pop.style.left=left+'px';pop.style.top=top+'px';
      }else{
        ring.style.display='none';pop.classList.add('center');
        pop.style.left=Math.max(8,(window.innerWidth-pop.offsetWidth)/2)+'px';pop.style.top=Math.max(12,(window.innerHeight-pop.offsetHeight)/2)+'px';
      }
    }
    $$('[data-tour-start]').forEach(function(b){b.addEventListener('click',function(){if(ring||pop)close();go(0)})});
    if(cfg.getAttribute('data-auto')==='1'&&!seen())setTimeout(function(){go(0)},400);
    window.addEventListener('resize',function(){if(pop)go(i)});
  })();
  // dialogs (native <dialog>: focus trap + Esc handled by the browser)
  $$('[data-dialog]').forEach(function(b){b.addEventListener('click',function(){var d=document.getElementById(b.getAttribute('data-dialog'));if(d&&d.showModal)d.showModal()})});
  $$('[data-close]').forEach(function(b){b.addEventListener('click',function(){b.closest('dialog').close()})});
  // toasts
  window.toast=function(msg){var t=document.createElement('div');t.className='toast';t.textContent=msg;$('#toasts').appendChild(t);setTimeout(function(){t.remove()},4500)};
  $$('[data-toast]').forEach(function(n){window.toast(n.getAttribute('data-toast'))});
  // lock forms against double submit
  $$('form[data-lock]').forEach(function(f){f.addEventListener('submit',function(ev){
    var b=f.querySelectorAll('button[type=submit]');
    var go=ev.submitter;setTimeout(function(){b.forEach(function(x){x.disabled=true});if(go)go.setAttribute('aria-busy','true')},0);
    var s=f.querySelector('[data-busy]');if(s)s.hidden=false;
    var l=f.querySelector('button[data-busy-label]');if(l)l.textContent=l.getAttribute('data-busy-label');
  })});
  // inline validation: say what is wrong when a field is left, clear it once fixed
  $$('input,textarea').forEach(function(f){
    if(['hidden','file','checkbox','radio'].indexOf(f.type)>=0)return;
    var note;
    function check(){
      var bad=!f.validity.valid;f.setAttribute('aria-invalid',bad);
      if(bad&&!note){note=document.createElement('p');note.className='field-error';note.id=(f.id||f.name)+'-invalid';f.insertAdjacentElement('afterend',note);f.setAttribute('aria-describedby',((f.getAttribute('aria-describedby')||'')+' '+note.id).trim())}
      if(note){note.hidden=!bad;note.textContent=f.validationMessage}
    }
    f.addEventListener('blur',check);
    f.addEventListener('input',function(){if(f.getAttribute('aria-invalid')==='true')check()});
  });
  // file picker + drag and drop
  var dz=$('#dropzone'),fi=$('#file'),pk=$('#picked');
  function size(n){return n>1048576?(n/1048576).toFixed(1)+' MB':Math.max(1,Math.round(n/1024))+' KB'}
  function show(){
    if(!fi)return;var f=fi.files&&fi.files[0];
    if(!f){pk.classList.remove('on');$('#submit-file').disabled=false;return}
    var max=parseInt(fi.getAttribute('data-max'),10),msg=$('#file-err');
    var ok=(fi.getAttribute('data-ext')||'').split(',');var ext='.'+f.name.split('.').pop().toLowerCase();
    var err='';if(ok.indexOf(ext)<0)err='This file type is not supported.';else if(f.size>max)err='This file is larger than the '+Math.round(max/1048576)+' MB limit.';
    msg.textContent=err;msg.hidden=!err;$('#picked-name').textContent=f.name+' ('+size(f.size)+')';pk.classList.add('on');
    $('#submit-file').disabled=!!err;
  }
  if(fi){fi.addEventListener('change',show);
    $('#remove-file').addEventListener('click',function(){fi.value='';show()});
    dz.addEventListener('dragover',function(ev){ev.preventDefault();dz.classList.add('over')});
    dz.addEventListener('dragleave',function(){dz.classList.remove('over')});
    dz.addEventListener('drop',function(ev){ev.preventDefault();dz.classList.remove('over');if(ev.dataTransfer.files.length){fi.files=ev.dataTransfer.files;show()}});
    dz.addEventListener('click',function(ev){if(ev.target.tagName!=='LABEL')fi.click()});
  }
  // submit method tabs
  $$('[role=tab]').forEach(function(t){t.addEventListener('click',function(){
    $$('[role=tab]').forEach(function(x){var on=x===t;x.setAttribute('aria-selected',on);document.getElementById(x.getAttribute('aria-controls')).hidden=!on});
  })});
  // dismiss welcome panel (remembered per portal, per browser)
  $$('[data-dismiss]').forEach(function(b){var k='bg-welcome-'+b.getAttribute('data-dismiss'),p=b.closest('.welcome');
    try{if(localStorage.getItem(k)){p.hidden=true}}catch(x){}
    b.addEventListener('click',function(){p.hidden=true;try{localStorage.setItem(k,'1')}catch(x){}})});
  // theme: auto (follow the system), light or dark; remembered in this browser only
  (function(){var b=$('[data-theme-toggle]');if(!b)return;
    function cur(){try{return localStorage.getItem('bg_theme')||'auto'}catch(e){return 'auto'}}
    function apply(t){var r=document.documentElement;if(t==='auto')r.removeAttribute('data-theme');else r.setAttribute('data-theme',t);b.querySelector('.theme-label').textContent='Theme: '+t.charAt(0).toUpperCase()+t.slice(1)}
    apply(cur());
    b.addEventListener('click',function(){var n={auto:'light',light:'dark',dark:'auto'}[cur()];try{localStorage.setItem('bg_theme',n)}catch(e){}apply(n)})})();
  // single-key shortcuts: active only while focus is inside an element marked data-keyscope (WCAG 2.1.4), never while typing
  document.addEventListener('keydown',function(ev){
    if(ev.ctrlKey||ev.metaKey||ev.altKey||ev.key.length!==1)return;
    var t=ev.target,tag=t&&t.tagName;
    if(!t||!t.closest||!t.closest('[data-keyscope]'))return;
    if(tag==='INPUT'||tag==='TEXTAREA'||tag==='SELECT'||t.isContentEditable||document.querySelector('dialog[open]'))return;
    var el=document.querySelector('[data-key="'+ev.key.toLowerCase()+'"]');
    if(el){ev.preventDefault();el.click()}
  });
  $$('select[data-autosubmit]').forEach(function(s){s.addEventListener('change',function(){s.form.submit()})});
})();
"""

_LOGO = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
         'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + _ICONS["shield"] +
         '<path d="m9 12 2 2 4-4"/></svg>')

import hashlib as _hashlib

# CSS and JS are served once from /assets and cached by the browser, not repeated inside every page.
ASSET_VER = _hashlib.sha1((CSS + JS).encode("utf-8")).hexdigest()[:10]
_FONT_URL = ("https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600"
             "&family=Noto+Sans+Devanagari:wght@400;600&display=swap")
_HEAD = ("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
         "<script>try{var t=localStorage.getItem('bg_theme');if(t==='light'||t==='dark')document.documentElement.setAttribute('data-theme',t)}catch(e){}</script>"
         "<meta name='viewport' content='width=device-width,initial-scale=1'>"
         "<link rel='preconnect' href='https://fonts.googleapis.com'>"
         "<link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>"
         # the font stylesheet loads without blocking first paint; system fonts show until it arrives
         f"<link rel='stylesheet' href='{_FONT_URL}' media='print' onload=\"this.media='all'\">"
         f"<noscript><link rel='stylesheet' href='{_FONT_URL}'></noscript>"
         f"<link rel='stylesheet' href='/assets/app.css?v={ASSET_VER}'>")
_TAIL_JS = f"<script src='/assets/app.js?v={ASSET_VER}' defer></script>"


def landing(body):
    return (_HEAD + "<title>ProofGate</title></head><body>"
            f'<a class="skip" href="#main">Skip to content</a>'
            f'<div class="land"><div class="land-brand"><span class="logo">{_LOGO}</span>ProofGate</div>'
            f'<main id="main">{body}</main></div>'
            f'<div id="toasts" role="status" aria-live="polite"></div>{_TAIL_JS}</body></html>')


GENERAL_LABELS = {"facts": "Products and Facts", "access": "Product Access"}


def tour_steps(is_admin, general):
    """What each menu item is for, in the order the tour shows them."""
    thing, things = ("product", "products") if general else ("project", "projects")
    if is_admin:
        return [
            {"title": "Welcome to ProofGate", "text": "A short tour of where everything is. It takes a minute. You can replay it any time from \"Take the tour\" at the bottom of the menu.", "href": ""},
            {"title": "Overview", "text": "Your daily view: what waits for a decision, a setup checklist, and recent activity.", "href": "/"},
            {"title": "Brand Rules", "text": "Banned phrases, confidential terms, wording and tone rules, industry starter packs, brand colours and your logo.", "href": "/admin/rules"},
            {"title": ("Products" if general else "Projects") + " and Facts", "text": f"The approved prices and facts every claim is checked against. Add {things} by hand, import a spreadsheet or brochure, or load sample data.", "href": "/admin/projects"},
            {"title": "Team and Invites", "text": "Invite channel partners, freelancers, agencies and managers. Each invite is a one-time link.", "href": "/admin/team"},
            {"title": ("Product" if general else "Project") + " Access", "text": f"Choose which {things} each partner may promote. A partner can only submit for {things} they have access to.", "href": "/admin/access"},
            {"title": "Review Queue", "text": "Content ProofGate was not sure about, and disputes. You approve or reject here, with a reason.", "href": "/queue"},
            {"title": "Disputes", "text": "When a creator disagrees with a rejection, you decide. Your decisions on wording become lessons.", "href": "/disputes"},
            {"title": "Lessons", "text": "What ProofGate learned from your dispute decisions. You can switch any lesson off. Prices are never learned.", "href": "/admin/learned"},
            {"title": "Approval Records and Audit Trail", "text": "Every approval, rejection and rule change is recorded with who, when and why.", "href": "/approvals"},
        ]
    return [
        {"title": "Welcome to ProofGate", "text": "Check your content before it goes live. Here is where everything is. Replay this any time from \"Take the tour\" at the bottom of the menu.", "href": ""},
        {"title": "My Dashboard", "text": "Your results at a glance: approved, rejected and waiting for a person.", "href": "/"},
        {"title": "Submit Content", "text": f"Upload a video, poster, image or document, or paste a link. ProofGate finds the {thing} and checks every claim.", "href": "/submit"},
        {"title": "Bulk Upload", "text": "Send several files at once. They are reviewed one by one in the background, and you can leave the page.", "href": "/bulk"},
        {"title": "My Submissions", "text": "Every result with its reasons: what was checked, what matched, and what to fix.", "href": "/reviews"},
        {"title": "Disputes", "text": "If you think a rejection is wrong, dispute it with a note. A person at the company decides.", "href": "/disputes"},
        {"title": "Verify a File", "text": "Check that a file is exactly the one that was approved, before you post it.", "href": "/verify"},
        {"title": "Help and Guidelines", "text": "What each result means and what ProofGate checks.", "href": "/help"},
    ]


def shell(title, body, user, role_label, active="", crumbs=None, queue_count=0,
          company=None, flash="", demo_users=(), general=False):
    """company = (current_id, [(id, name), ...]) for submitters; None otherwise.
    general = the company is not a property company, so it sells products, not projects."""
    is_admin = user["role"] == "admin"
    items = NAV_ADMIN if is_admin else NAV_SUB
    link_by_key = {}
    for key, href, label, ic in items:
        if general:
            label = GENERAL_LABELS.get(key, label)
        cur = ' aria-current="page"' if key == active else ""
        cnt = f'<span class="count" aria-label="{queue_count} waiting">{queue_count}</span>' if key == "queue" and queue_count else ""
        link_by_key[key] = f'<a href="{href}"{cur}>{icon(ic)}<span>{e(label)}</span>{cnt}</a>'
    if is_admin:
        links = []
        for gname, keys in NAV_ADMIN_GROUPS:
            inner = "".join(link_by_key[k] for k in keys if k in link_by_key)
            if not gname:
                links.append(inner)
            else:
                op = " open" if gname == "Work" or active in keys else ""
                links.append(f'<details class="navgroup"{op}><summary>{e(gname)}</summary>{inner}</details>')
        foot_extra = link_by_key.get("testaudio", "")
    else:
        links = [v for k, v in link_by_key.items() if k != "testaudio"]
        foot_extra = link_by_key.get("testaudio", "")

    demo = "".join(
        f'<a href="/enter/{k}"{" class=cur" if current else ""}>{icon("users", 16)}{e(lbl)}</a>'
        for k, lbl, current in demo_users)
    if demo:
        demo = f'<details class="demo-switch" open><summary>Switch demo role</summary>{demo}</details>'

    home = "Overview" if is_admin else "My Dashboard"
    trail = [(home, "/")] + list(crumbs or [])
    cr = []
    for i, (lbl, href) in enumerate(trail):
        last = i == len(trail) - 1
        cr.append(f'<span aria-current="page">{e(lbl)}</span>' if last or not href
                  else f'<a href="{href}">{e(lbl)}</a>')
    sep = icon("chevron-right", 14)
    crumbs_html = f'<nav class="crumbs" aria-label="Breadcrumb">{sep.join(cr)}</nav>'

    comp = ""
    if company:
        cur_id, opts = company
        if len(opts) > 1:
            o = "".join(f'<option value="{i}"{" selected" if i == cur_id else ""}>{e(n)}</option>' for i, n in opts)
            comp = (f'<form class="company-switch" method="get" action="/company">'
                    f'<label for="company"><span>Company</span></label>'
                    f'<select id="company" name="id" data-autosubmit>{o}</select>'
                    f'<noscript><button class="btn sm">Switch</button></noscript></form>')
        elif opts:
            comp = f'<span class="chip info">{icon("building", 14)}{e(opts[0][1])}</span>'

    toast = f'<div hidden data-toast="{e(flash)}"></div>' if flash else ""
    import json as _json
    # Demo seats (no password) never open the tour on their own: a judge lands on the page, not on a popup.
    # "Take the tour" in the menu still starts it.
    try:
        is_demo_seat = not user["pw_hash"]
    except (KeyError, IndexError, TypeError):
        is_demo_seat = False
    tour = (f'<script type="application/json" id="tour-data" data-user="{e(str(user["id"]))}" '
            f'data-auto="{"0" if is_demo_seat else "1"}">'
            + _json.dumps(tour_steps(is_admin, general)).replace("</", "<\\/") + '</script>')
    return (_HEAD + f"<title>{e(title)} - ProofGate</title></head><body>"
            '<a class="skip" href="#main">Skip to content</a>'
            '<div class="shell">'
            f'<aside class="side" id="side"><a class="brand" href="/"><span class="logo">{_LOGO}</span>ProofGate</a>'
            f'<nav aria-label="Main">{"".join(links)}</nav>'
            f'<div class="side-foot">{demo}'
            f'<a href="/account">{icon("users", 16)}My account</a>{foot_extra}'
            f'<button type="button" class="tour-start" data-tour-start>{icon("help", 16)}Take the tour</button>'
            f'<button type="button" class="tour-start" data-theme-toggle>{icon("sun", 16)}<span class="theme-label">Theme: Auto</span></button>'
            f'<a href="/logout">{icon("log-out", 16)}Log out</a></div></aside>'
            '<div class="scrim" id="scrim"></div>'
            '<div class="main-col"><header class="top">'
            f'<button class="menu-btn" id="menu-btn" aria-label="Open navigation" aria-controls="side" aria-expanded="false" type="button">{icon("menu", 22)}</button>'
            f'{crumbs_html}<span class="sp"></span>{comp}'
            f'<div class="who"><span class="name">{e(user["name"])}</span><span class="role">{e(role_label)}</span></div>'
            '</header>'
            f'<main id="main">{body}</main></div></div>'
            f'<div id="toasts" role="status" aria-live="polite"></div>{toast}{tour}{_TAIL_JS}</body></html>')