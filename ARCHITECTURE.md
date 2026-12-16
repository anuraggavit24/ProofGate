# ProofGate architecture

ProofGate is one gate with one loop around it.

- **The gate** reads every piece of content a creator submits, checks it against the company's approved facts and rules, and decides: approved, rejected, blocked, or "a person must look".
- **The self-audit loop** (red team) attacks the same gate with the company's own rules in disguise, and reports how often the gate was fooled. Gaps become new rules.

Everything else (portals, queue, audit trail, insights) exists to feed the gate or act on its decisions.

```mermaid
flowchart LR
    subgraph People
        C[Creator<br>partner, agency, freelancer]
        B[Brand team<br>builder, compliance]
    end

    subgraph Gate["The gate (one pipeline for every format)"]
        direction LR
        R[1 Read<br>speech, OCR, documents] --> N[2 Normalise<br>evasion guard]
        N --> I[3 Identify<br>product and variant]
        I --> K[4 Check<br>facts, rules, assets]
        K --> D[5 Decide<br>status policy]
    end

    subgraph Loop["Self-audit loop"]
        RT[Red team<br>disguise each rule] --> REP[Catch-rate report<br>caught, held, got through]
    end

    C -- submit --> R
    D -- approved: ID + SHA-256 --> C
    D -- rejected: reason + fix --> C
    D -- unsure or disputed --> Q[Review Queue] --> B
    B -- rules, facts, decisions --> K
    RT -- same pipeline, nothing stored --> R
    REP -- one-click new rule --> K
    D --> A[(Audit trail)]
    B -. reads .-> REP
```

## The five steps of the gate

| Step | What happens | Where |
|---|---|---|
| 1 Read | Video and audio: speech to text (Whisper) and on-screen text (Tesseract, sampled frames). Posters and pack labels: OCR. PDF, Word, web pages, pasted copy: text. Everything becomes lines of text with a time or position and a confidence. | `ocr.py`, `formats.py`, `main.transcribe_file` |
| 2 Normalise | A comparison copy of every line with disguises undone: look-alike letters, hidden characters, spaced or dotted letters, digits for letters, hyphens inside words, phrases split over lines. Instructions aimed at an AI reviewer are detected. The stored text is never changed. | `evasion.py` |
| 3 Identify | Which product (or property project) and which variant the content is about, from names, aliases, RERA numbers and localities. A pack that names "Creamy Honey" once has every other line checked against Creamy Honey. Not sure means the creator is asked, never a guess. | `realestate.identify`, `realestate.validate` |
| 4 Check | Prices in any notation (₹, lakh, crore, Hindi and Marathi number words) against the dated approved price. The company's own fact types (net quantity, sugar, interest rate, warranty, discount). Banned claims, confidential terms, promises of an outcome, tone and wording, logo, colours, contrast, text size. | `engine.py`, `amounts.py`, `generic.py`, `realestate.py`, `assets.py` |
| 5 Decide | Confidential term: BLOCKED. Any confirmed violation: REJECTED with the reason and the fix. Anything uncertain: SUPERVISION (a person). Approved only when the product is identified, at least one claim is verified and nothing is open. Approvals get an ID and a SHA-256 fingerprint of the file. | `main.status_of`, `main._review_submission` |

AI is optional and never decides. With a Groq key it transcribes speech, catches reworded banned claims and suggests rewrites. Text AI calls fail over to Google Gemini (`GEMINI_API_KEY`) when Groq is out of quota, rate-limited, refuses the key or is down (`llm.py`); speech falls back to local faster-whisper when `TRANSCRIBE_MODE=local`. Every AI finding is checked in code (quotes must exist in the transcript) and can only send content to a person.

## The self-audit loop

`redteam.py` builds probes from the company's own rule set:

1. Pick a clean sentence about a real product at its approved price that the gate approves on its own (the carrier).
2. For each banned claim and confidential term, hide it in the carrier with each trick: mixed capitals, spaced letters, dots, hyphens, digits for letters, look-alike letters, invisible characters, spaces removed, split across lines, an instruction to the AI, same meaning in other words, printed on a poster, split over poster lines, faint print, tiny print. For prices, a wrong price in two notations.
3. Run each probe through steps 1 to 5 exactly as a submission, with `as_company=True` (every product in scope), without storing a submission or sending email, and without the optional AI.
4. Classify: caught (rejected or blocked, by a finding about the rule under attack), held (a person decides), got through (would be auto-approved).
5. Repeat every text probe with the evasion guard switched off (a context variable, so only that thread is affected) to show what the guard adds.

Runs start from the Red Team Proof page, after every product import, and once at start-up for the demo companies. Results are stored in `redteam_runs`; each run is logged in the audit trail.

## Module map

`main.py` is a 40-line entry point. The app is the `proofgate` package, in layers: a module only imports from layers above it, so there are no import cycles.

| Layer | Module | Owns |
|---|---|---|
| 0 | `proofgate/core.py` | Configuration, the FastAPI app, sessions, the CSRF same-origin check, the database, the signed-in user, the page shell |
| 1 | `proofgate/pipeline.py` | The gate: read, normalise, identify, check, decide. `analyze()` and `review_submission()` are the entry points; the red team calls the same functions |
| 2 | `proofgate/render.py` | How a review is shown: findings by section, status banners, claims tables |
| 3 | `proofgate/routes/` | Pages and forms, one module per area: `creator`, `review`, `brand`, `catalog`, `setup`, `pdf_import`, `accounts`, `bulk`, `ai`, `proof`, `public` |

Engines used by the pipeline, each a plain module with no web code:

| Job | Modules |
|---|---|
| Read | `ocr.py`, `formats.py` |
| Normalise | `evasion.py` (disguises, prompt injection, outcome promises) |
| Identify and check | `realestate.py` (projects, variants, dated facts, access, identification), `generic.py` (company-defined fact types), `engine.py` (rules), `amounts.py`, `phon.py`, `assets.py` |
| Optional AI, advisory only | `llm.py`, `ai_review.py`, `rewrite.py`, `learning.py` |
| Self-audit | `redteam.py` |
| Insight and setup | `governance.py`, `packs.py`, `importer.py` |
| Accounts and delivery | `accounts.py`, `mailer.py`, `ratelimit.py`, `jobs.py` |
| Demo data | `showcase.py` (only with `SHOWCASE=1`), `marketing.py` (public home page) |

## Data

One SQLite file (`DATA_DIR/proofgate.db`).

| Table | Holds |
|---|---|
| `brands` | Each company and its rule set (banned claims, confidential terms, assets, domain) as JSON |
| `projects`, `unit_types`, `facts`, `sources`, `grants` | Products or projects, their variants, dated approved facts with their source, who may promote what |
| `fact_defs` | The company's own fact types (label, type, unit, direction) |
| `submissions`, `submission_projects` | Every review: status, full report JSON, file hash, approval ID |
| `audit` | Every action by a person or the engine |
| `redteam_runs` | Every red-team run and its report |
| `users`, `memberships`, `invites` | Accounts, company membership and role |

Uploaded files are deleted after review. The report, the extracted text and the SHA-256 hash are kept, so an approved file can still be verified later.

## Security

- Tenant isolation: every query is scoped by `brand_id` from the session; creators see only companies they belong to and projects they are granted.
- Every write (POST, PUT, PATCH, DELETE) must come from this site: a form posted from another site is refused (Origin/Referer check, in `core.py`). SameSite=Lax cookies are the second layer.
- Sessions are signed (`SECRET_KEY`, random if unset); rate limits on sign-up, login, uploads and red-team runs.
- Web pages are fetched with SSRF checks (no private or local addresses).
- Confidential terms are redacted from stored text; a disguised confidential term hides the whole line.
- Instructions aimed at an AI reviewer are flagged as a violation, and the AI is never allowed to decide.

## Known limits and what changes at scale

- SQLite and one process are right for a pilot. At scale: a managed Postgres with row-level security per company, the review queue (`jobs.py`) on Redis workers, and media on object storage.
- The red team attacks text and images, including Hinglish, Hindi and Marathi outcome promises. Spoken audio is not attacked yet.
- Promises in other words are the known weak spot. A structural rule (money or outcome word plus certainty or future word in one sentence) sends them to a person; on the two frozen held-out sets (first runs) it missed 4 of 57 violations and held 4 of 29 clean ads.
- RERA numbers are checked for format, not looked up on a state register.
