<div align="center">

# ProofGate

**Nothing goes live until it's proven safe.**

Pre-publication compliance for content your brand didn't write.<br>
ProofGate checks every video, poster, pack label, document and post against your approved facts and the rules you answer to, before it is published. Then it attacks its own checker and tells you how often it was fooled.

[![Python](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Tesseract OCR](https://img.shields.io/badge/OCR-Tesseract%205-5A5A5A)](https://github.com/tesseract-ocr/tesseract)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)](Dockerfile)
[![Track](https://img.shields.io/badge/ActTrident%202026-GRC%20track-C8452B)](#team)

[**Live demo**](https://proofgate.onrender.com) · [**Demo video on YouTube**](https://youtu.be/7InAjQYgLxo) · [Architecture](#architecture) · [Test results](docs/TEST_RESULTS.md) · [Benchmark](docs/BENCHMARK.md) · [Run locally](#run-locally) · [Known limits](#known-weak-spot-we-say-it-first)

<img src="docs/images/home.png" alt="ProofGate home page: a mislabelled peanut butter pack rejected with four violations read from the image" width="900">

</div>

---

## Contents

- [The problem](#the-problem)
- [What ProofGate does](#what-proofgate-does)
- [Try it in three minutes](#try-it-in-three-minutes-no-sign-up)
- [Screenshots](#screenshots)
- [Architecture](#architecture)
- [Demo video](#demo-video)
- [Results](#results)
- [Run locally](#run-locally)
- [Configuration](#configuration)
- [Deploy](#deploy)
- [Testing](#testing)
- [Security](#security)
- [Known weak spot (we say it first)](#known-weak-spot-we-say-it-first)
- [Known limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Project structure](#project-structure)
- [Team](#team)

---

## The problem

Most of what a brand publishes today is made by someone else: channel partners, agencies, influencers, freelancers and AI tools. One wrong price on a property reel, "no added sugar" on a pack that contains sugar, or "guaranteed returns" in a WhatsApp forward is a regulatory problem for the brand, not for the person who posted it (RERA Act 2016 s.12, CCPA 2022 misleading-advertisement guidelines, FSSAI claims rules, SEBI and RBI advertising codes).

Today this is checked by a person reading every post, or not at all. Keyword filters miss the tricks creators use ("g u a r a n t e e d", "guar4nt33d", look-alike letters, faint print on a poster), and AI reviewers can be talked out of a decision.

## What ProofGate does

**For the company (brand team, compliance)**

- **One gate for every format:** video and audio (speech to text plus on-screen text), posters and pack labels (OCR), PDF, Word (body, tables, text boxes, headers, footers, footnotes), web pages and pasted copy.
- **Facts, not keyword lists:** prices, quantities, rates and dates are checked against the dated, approved facts of the exact product and variant the content names, in any notation ("₹269/-", "1.3 crore", "8.50 per cent", Hindi and Marathi number words).
- **Evasion guard:** undoes spaced letters, look-alike letters, hidden characters, digits for letters, split lines and instructions aimed at an AI reviewer before any rule runs.
- **Promises in other words:** structural rules catch outcome promises with no banned word in them, in English, Hinglish, Hindi and Marathi.
- **The rule behind every finding:** each finding names the public regulation it rests on, or says plainly when it is the company's own policy.
- **Red team self-audit:** attacks the checker with the company's own rules in disguise and reports caught, held and got-through, with a one-click fix for each miss.
- **Review queue, disputes and audit trail:** uncertain items go to a person; creators can dispute; every action is logged.
- **Lessons from overturned disputes:** narrow, deterministic, never about prices or facts, and always named on the result.
- **Insights:** Guideline Health (rules that look too strict, with a minimum of 3 decided disputes before it recommends anything), hotspots and a per-review Brand Risk Radar.
- **Starter rule packs** for 9 industries (real estate, banking, insurance, pharma, food, tech, education, e-commerce, beauty), plus product import from a spreadsheet or a PDF brochure.

**For the creator (partner, agency, freelancer)**

- Upload or paste, get a decision in seconds: approved with an ID, or rejected with the reason, the approved value and a fix.
- Suggested compliant wording (rule-based, or AI with a key).
- One login can work for several companies.

**Trust properties**

- **AI never approves.** Decisions come from code and approved facts. AI is optional and can only send content to a person.
- **Uncertainty is a status.** Unsure means SUPERVISION, never a pass.
- **Every approval is provable.** Approval ID, SHA-256 fingerprint of the file, the fact versions used. "Verify a File" detects a one-character edit.

---

## Try it in three minutes (no sign-up)

Open the [live demo](https://proofgate.onrender.com). The first visit after the server sleeps takes up to a minute, then about 40 seconds more while the demo data loads. The home page shows a real review from the demo data and the latest red-team score, then four demo seats.

| Seat | What to do | What you should see |
|---|---|---|
| **Brand manager, food** (Tiffin Tree Foods) | Open the rejected peanut butter label | Four violations read from the image: "No added sugar" on a product that contains sugar, 500 g printed for a 350 g pack, MRP ₹249 for ₹269, and a banned "boosts immunity" claim, each with its FSSAI rule source. The corrected label is auto-approved with an approval ID. |
| **Brand manager, real estate** (Demo Developer) | **Red Team Proof**, then **Run the red team now** | About 165 disguised attempts. Catch rate per trick and per rule, the same attempts with plain matching for comparison, and every attempt that got through with a one-click fix. |
| | **Review Queue** | A disputed poster and a "certain appreciation" promise waiting for a decision. Approve or reject with a note; it lands in the audit trail. |
| **Channel partner** (Rahul Realty) | **Submit Content**, **Paste copy**: `Demo Heights in Wakad, Pune: 2 BHK at 1.5 crore` | Rejected: the approved 2 BHK price is 1.3 crore. Then try `g u a r a n t e e d returns`: caught as a disguised banned claim. |
| **Freelancer** (Priya Freelance) | Upload a poster or Word file from **Demo Files** | Text read from the image or document and every price and claim checked. One login works for two companies. |

All companies, products and people in the demo are fictional.

---

## Screenshots

| A pack label rejected, with the rule behind each finding | The red team attacking the checker |
|---|---|
| <img src="docs/images/review_food_label.png" alt="Review of a mislabelled peanut butter pack: price, sugar claim and pack size violations, each with an FSSAI rule source" width="440"> | <img src="docs/images/red_team_proof.png" alt="Red Team Proof page: 165 attempts, 98.8% stopped before publishing, compared with plain text matching" width="440"> |

| Review queue: what a person still has to decide |
|---|
| <img src="docs/images/review_queue.png" alt="Review queue with a disputed poster and a held promise" width="880"> |

---

## Architecture

ProofGate is **one gate with one loop around it**. The gate reads every submission, checks it against the company's approved facts and rules, and decides. The self-audit loop attacks the same gate with the company's own rules in disguise. Everything else (portals, queue, audit trail, insights) feeds the gate or acts on its decisions.

### System overview

```mermaid
flowchart LR
    subgraph People
        C[Creator<br>partner, agency, freelancer]
        B[Brand team<br>builder, compliance]
    end

    subgraph Gate["The gate: one pipeline for every format"]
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
    D -- rejected: reason + rule + fix --> C
    D -- unsure or disputed --> Q[Review Queue] --> B
    B -- rules, facts, decisions --> K
    RT -- same pipeline, nothing stored --> R
    REP -- one-click new rule --> K
    D --> A[(Audit trail)]
    B -. reads .-> REP
```

### The five steps of the gate

| Step | What happens | Code |
|---|---|---|
| **1 Read** | Video and audio: speech to text (Groq Whisper, or local faster-whisper) and on-screen text from sampled frames. Posters and labels: OCR in several passes (as is, enhanced, black and white), with misreads from overlapping passes dropped. Word, PDF, web pages, pasted copy: text. Everything becomes lines with a time or position and a confidence. | `ocr.py`, `formats.py`, `importer.py`, `proofgate/pipeline.py` |
| **2 Normalise** | A comparison copy of every line with disguises undone: look-alike letters, hidden characters, spaced or dotted letters, digits for letters, hyphens inside words, phrases split over lines. Instructions aimed at an AI reviewer are flagged. The stored text is never changed. | `evasion.py` |
| **3 Identify** | Which product (or property project) and which variant, from names, aliases, RERA numbers, localities and the ad's own words ("used car", "pre-owned"). Not sure means the creator is asked, never a guess. | `realestate.py`, `generic.py` |
| **4 Check** | Prices and the company's own fact types against dated approved values; banned claims, confidential terms, outcome promises, unverifiable claims; tone, wording, logo, colours, contrast, text size. | `engine.py`, `amounts.py`, `generic.py`, `realestate.py`, `assets.py`, `evasion.py` |
| **5 Decide** | Confidential term: BLOCKED. Confirmed violation: REJECTED with reason, rule source and fix. Anything uncertain: SUPERVISION. AUTO_APPROVED only when the product is identified, a claim is verified and nothing is open. | `proofgate/pipeline.py` (`status_of`, `review_submission`) |

### A submission's life

```mermaid
stateDiagram-v2
    [*] --> Reviewing: upload or paste
    Reviewing --> NEEDS_CONFIRMATION: product unclear
    NEEDS_CONFIRMATION --> Reviewing: creator confirms
    Reviewing --> AUTO_APPROVED: verified, nothing open
    Reviewing --> REJECTED: violation (reason + fix)
    Reviewing --> BLOCKED: confidential term
    Reviewing --> SUPERVISION: unsure
    REJECTED --> DISPUTED: creator disputes
    SUPERVISION --> APPROVED: person approves
    SUPERVISION --> REJECTED_FINAL: person rejects
    DISPUTED --> APPROVED: overturned (may create a lesson)
    DISPUTED --> REJECTED_FINAL: upheld
    AUTO_APPROVED --> [*]
    APPROVED --> [*]
```

### The self-audit loop

1. Pick a clean sentence about a real product at its approved price that the gate approves on its own (the carrier).
2. Hide each banned claim and confidential term in the carrier with each trick: mixed capitals, spaced letters, dots, hyphens, digits for letters, look-alike letters, invisible characters, spaces removed, split lines, an instruction to the AI, a paraphrase, and printed on a poster (normal, split, faint, tiny). Add 30 outcome promises in English, Hinglish, Hindi and Marathi, and wrong prices in two notations.
3. Run every probe through steps 1 to 5 exactly as a submission, without storing it, emailing anyone or calling AI.
4. Classify: caught, held for a person, or got through.
5. Run every text probe again with the evasion guard switched off, to show what the guard adds.

### Code layers

`main.py` is a 40-line entry point. The app is the `proofgate` package in layers; a module imports only from layers above it, so there are no import cycles.

| Layer | Module | Owns |
|---|---|---|
| 0 | `proofgate/core.py` | Configuration, the FastAPI app, sessions, the same-origin (CSRF) check, the database, the signed-in user, the page shell |
| 1 | `proofgate/pipeline.py` | The gate. `analyze()` and `review_submission()` are the entry points; the red team calls the same functions |
| 2 | `proofgate/render.py` | How a review is shown: findings by section, rule sources, status banners, claims tables |
| 3 | `proofgate/routes/` | Pages and forms: `creator`, `review`, `brand`, `catalog`, `setup`, `pdf_import`, `accounts`, `bulk`, `ai`, `proof`, `public` |

Engines are plain modules with no web code, so each can be tested on its own:

| Job | Modules |
|---|---|
| Read | `ocr.py`, `formats.py`, `importer.py` |
| Normalise | `evasion.py` |
| Identify and check | `realestate.py`, `generic.py`, `engine.py`, `amounts.py`, `phon.py`, `assets.py` |
| Optional AI (advisory only) | `llm.py` (Groq, then Gemini), `ai_review.py`, `rewrite.py`, `learning.py` |
| Self-audit | `redteam.py` |
| Insight and setup | `governance.py`, `packs.py`, `importer.py` |
| Accounts and delivery | `accounts.py`, `mailer.py`, `ratelimit.py`, `jobs.py`, `envnum.py` |
| Demo | `showcase.py` (only with `SHOWCASE=1`), `marketing.py` (public home page) |

### Tech stack

| Area | Choice | Why |
|---|---|---|
| Web | FastAPI, server-rendered HTML, no front-end build | One process, fast pages, nothing to compile |
| Data | SQLite (one file in `DATA_DIR`) | Right for a pilot; Postgres with row-level security at scale |
| Speech | Groq Whisper, fallback local faster-whisper | Free hosted tier; works offline when needed |
| OCR | Tesseract 5 (English, Hindi, Marathi) + OpenCV preprocessing | Runs on the server, no image leaves it |
| Documents | pypdf, python-docx plus direct XML for headers, footers, footnotes, text boxes | Nothing in a Word file is skipped |
| Optional AI | Groq (`openai/gpt-oss-120b`), failover to Google Gemini Flash | Never decides; only sends content to a person |
| Email | Brevo HTTPS API, or SMTP | Works on hosts that block email ports |
| Deploy | Docker (ffmpeg and Tesseract included) | Same image locally and on Render |

### Data model

| Table | Holds |
|---|---|
| `brands` | Each company and its rule set (banned claims, confidential terms, assets, industry packs) as JSON |
| `projects`, `unit_types`, `facts`, `sources`, `grants` | Products or projects, variants, dated approved facts with their source, who may promote what |
| `fact_defs` | The company's own fact types (label, type, unit, direction) |
| `submissions`, `submission_projects` | Every review: status, full report, file hash, approval ID |
| `lessons`, `lesson_uses` | What overturned disputes taught the gate, and where it was used |
| `audit` | Every action by a person or the engine |
| `redteam_runs` | Every red-team run and its report |
| `users`, `memberships`, `invites` | Accounts, company membership and role |

Uploaded files are deleted after review. The report, the extracted text and the SHA-256 hash are kept, so an approved file can still be verified later.

More detail: [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Demo video

A 3-minute narrated walkthrough of the current build: the food label, a partner's wrong price and disguised claim, a Word brochure with the claim in its footer, the red team, the review queue and Verify a File, and the weak spot with its number. The home page of the live demo plays it too.

<a href="https://youtu.be/7InAjQYgLxo"><img src="docs/images/video_poster.jpg" alt="ProofGate demo video, 3 minutes, narrated" width="640"></a>

**Watch on YouTube:** https://youtu.be/7InAjQYgLxo · Offline copy in the repo: [docs/ProofGate_demo.mp4](docs/ProofGate_demo.mp4)

---

## Results

| Measure | Result |
|---|---|
| Held-out set 1 (55 sentences, real estate, food, banking), first run | 35 of 37 violations stopped, 14 of 18 clean ads approved |
| Held-out set 2 (31 sentences, mostly Hinglish, Hindi, Marathi), first run | 18 of 20 violations stopped, 11 of 11 clean ads approved |
| **Both held-out sets** | **53 of 57 violations stopped, 4 of 29 clean ads wrongly held for a person** |
| Red team, demo real estate company | 165 attempts, 98.8% stopped before publishing, 2 got through |
| Red team, demo food and bank companies | 126 and 123 attempts, 98.4% stopped each |
| Plain text matching on the same text attempts | 32 to 37% stopped |
| Review time, pasted copy | median 30 ms for the gate, 73 ms submit-to-result over HTTP |
| Load | 60 submissions, 30 at once: 5.3 s, 0 failed |

Each held-out set was written and frozen with a SHA-256 fingerprint **before** a round of fixes, then scored once; the first run is the number quoted. The red-team attack list was visible to us while tuning, so treat its score as a floor check, not the headline. Every case: [benchmark/](benchmark/) and [docs/BENCHMARK.md](docs/BENCHMARK.md). The full evidence from one run (all 20 test files, 581 checks, the benchmark, the red team on all three demo companies, and the speed and load check) is in [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md); regenerate it with `python evidence.py`.

---

## Run locally

**Needs:** Python 3.11 and `ffmpeg`. Optional: Tesseract OCR with `hin` and `mar` (images and on-screen text), a free [Groq](https://console.groq.com/) key (speech and AI) and a free [Gemini](https://aistudio.google.com/apikey) key as the AI backup.

```bash
git clone https://github.com/anuraggavit24/ProofGate.git
cd ProofGate
python -m venv .venv
# Windows: .venv\Scripts\activate        macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                     # every key is optional
SHOWCASE=1 python -m uvicorn main:app --port 8000
```

On Windows PowerShell, set the variable first: `$env:SHOWCASE="1"; python -m uvicorn main:app --port 8000`, or run `start_proofgate.bat`.

Open http://localhost:8000. With `SHOWCASE=1` the demo companies, ten reviews, a dispute and a red-team report for each demo company are built in the background in about a minute.

**Without any key**, pasted copy, documents, web pages, posters and pack labels (with Tesseract), rules, facts, the red team, insights and the whole review workflow work. Speech needs `GROQ_API_KEY`, or `TRANSCRIBE_MODE=local` with faster-whisper installed.

---

## Configuration

Every setting is an environment variable. A blank value falls back to the default.

| Variable | Default | What it does |
|---|---|---|
| `SECRET_KEY` | random, saved in `DATA_DIR` | Signs session cookies. Set a long random string on any hosted deploy, or sessions end whenever the data folder is reset |
| `PUBLIC_URL` | empty | The site's address, used in emailed links and the same-origin check |
| `DATA_DIR` | `data` | Where the SQLite file and uploads live |
| `SHOWCASE` | `0` (`1` in the Docker image) | Builds the demo companies, reviews and red-team runs at start-up |
| `GROQ_API_KEY` | empty | Speech to text and optional AI |
| `GEMINI_API_KEY` | empty | AI backup when Groq is out of quota, rate-limited or refuses the key |
| `TRANSCRIBE_MODE` | `groq` | `groq` or `local` (faster-whisper, model `LOCAL_MODEL`, default `medium`) |
| `OCR_ENABLED` | `1` | `0` skips OCR |
| `OCR_LANGS` | `eng+hin+mar` | Tesseract languages; missing packs are skipped |
| `OCR_WORKERS` / `OCR_FPS` / `OCR_MAX_FRAMES` / `OCR_BUDGET` | `3` / `2` / `400` / `75` s | Video OCR effort. Lower them on a small server |
| `LINKS_ENABLED` | `1` | Fetch YouTube, Instagram and web links for review |
| `UPLOADS_PER_HOUR` | `30` | Upload rate limit per user |
| `AI_REVIEW_DAILY_CAP` | `200` | New AI reviews per company per day |
| `DEMO_VIDEO_URL` | the ProofGate YouTube demo | A video link; the home page shows a "Watch on YouTube" button next to the built-in player |
| `KEEP_UPLOADS` | off | Keep uploaded files after review (the hash is kept either way) |
| `BREVO_API_KEY` + `MAIL_FROM` | empty | Email over HTTPS (invites, password reset, results). Works on Render's free plan |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | empty, `587` | Email over SMTP where those ports are open |

Without email, invite links are shown on screen and nothing is sent. See [.env.example](.env.example).

---

## Deploy

**Docker:**

```bash
docker build -t proofgate .
docker run -p 8000:10000 -e SECRET_KEY=change-me -e GROQ_API_KEY=your_key proofgate
```

The image includes ffmpeg and Tesseract (English, Hindi, Marathi) and sets `SHOWCASE=1`.

**Render:** create a Docker web service from this repo. Set `SECRET_KEY`, `PUBLIC_URL`, `GROQ_API_KEY` and `GEMINI_API_KEY`. Do not set `PORT`; Render sets it.

On the free plan:

- The service sleeps after 15 minutes idle, and the first visit takes up to a minute.
- Data is reset on every restart; the demo rebuilds itself.
- CPU is small, so lower `OCR_WORKERS` to `1` and `OCR_MAX_FRAMES` to about `120` for video.

For real data, use a paid instance with a persistent disk and point `DATA_DIR` at it. The judging-day checklist is in [docs/JUDGING_DAY.md](docs/JUDGING_DAY.md).

---

## Testing

```bash
python engine.py --selftest       # number engine
python test_pipeline.py           # end-to-end review workflow
python test_redteam.py            # evasion guard, prompt injection, pack labels, a full red-team run
python test_review_fixes.py       # Word parts, lesson limits, rule sources, OCR misreads
python test_judge_crawl.py        # every page and form as every user, with bad input
python benchmark.py               # tuning set and frozen held-out sets -> docs/BENCHMARK.md
python perf_check.py              # speed and load against the real server
python evidence.py                # all of the above -> docs/TEST_RESULTS.md
```

There are 21 test files; each runs on its own and ends with `ALL PASSED`. Speech and AI are replaced by scripted answers, so results don't depend on a network. `test_groq.py` is the one live check and needs a real key.

---

## Security

- **Tenant isolation:** every query is scoped by the company from the session. Creators see only companies they belong to and products they are granted.
- **Cross-site requests:** every write (POST, PUT, PATCH, DELETE) must come from this site (Origin/Referer check), with SameSite=Lax cookies as a second layer.
- **Sessions and abuse:** signed sessions (`SECRET_KEY`); rate limits on sign-up, login, uploads, invites and red-team runs.
- **Fetching links:** web pages are fetched with SSRF checks, so private, local and cloud-metadata addresses are refused.
- **Uploaded files:** Word and spreadsheet files are parsed with entity expansion and network access off, and with size limits per part. Script and HTML in any input are escaped everywhere they are shown.
- **Confidential terms:** redacted from stored text; a disguised confidential term hides the whole line.
- **Prompt injection:** instructions aimed at an AI reviewer are flagged as a violation, and AI is never allowed to decide.

---

## Known weak spot (we say it first)

**Promises in other words.** A banned-phrase list can never hold every way of saying "you will make money". So the gate also uses structural rules:

- a money or outcome word with a certainty or future word in one sentence;
- a loss word with a negation ("ghata... koi scene nahi", "पैसा कभी नहीं डूबता");
- a multiplier ("teen guna", "दुप्पट");
- claims no fact can confirm ("India's best", "only 3 flats left", "RERA approved" with no number, "metro at your doorstep").

All of these go to a person. On the held-out sets the gate still missed 4 of 57 violations, and people writing to break it still find wordings that get through. We chose more false alarms over more misses.

**Ads with nothing to check.** "Visit your nearest branch" has no price, rate or claim to verify, so it goes to a person. In a busy bank queue a company would want a setting to approve those; it is not built.

## Known limitations

- The red team's attack list is ours. A high score means these tricks are covered, not every possible trick. Spoken audio is not attacked, and the disguise tricks are applied to English rule text.
- Paraphrased confidential terms ("internal markdown" for "internal discount") can still get through; the report shows them so they can be added as rules.
- Speech to text and OCR make mistakes. Numbers are re-checked in code and low confidence goes to a person.
- RERA numbers are checked for format, not looked up on a state register.
- Scanned PDFs are refused with "upload the pages as images"; they are not read page by page.
- Without an AI key, suggested wording appears only when one fix is clear. A rejected ad with a wrong price and a banned phrase gets the reasons and the approved price, not a rewritten sentence.
- Both held-out sets were written by the team (one author). They are honest in time (frozen before the fixes), not independent.

## Roadmap

- A held-out set written by people outside the team, and by real compliance teams.
- A company setting to approve ads that have nothing to check.
- OCR for scanned PDFs, page by page.
- Red-team attacks on spoken audio (synthesised speech with disguised claims).
- RERA number lookup on state registers.
- Postgres with row-level security per company, review workers on Redis, media on object storage.

---

## Project structure

```
main.py                     entry point (40 lines): loads the proofgate package in layer order
proofgate/
  core.py                   configuration, app, CSRF check, database, sessions, page shell
  pipeline.py               the gate: read, normalise, identify, check, decide
  render.py                 how a review is shown
  routes/                   creator, review, brand, catalog, setup, pdf_import, accounts, bulk, ai, proof, public
evasion.py                  disguises, prompt injection, outcome promises (English, Hinglish, Hindi, Marathi)
redteam.py                  the self-audit loop
engine.py realestate.py generic.py amounts.py phon.py assets.py     checks
ocr.py formats.py importer.py                                       readers
llm.py ai_review.py rewrite.py learning.py                          optional AI, advisory only
governance.py packs.py                                              insights, industry rule packs and rule sources
accounts.py mailer.py ratelimit.py jobs.py envnum.py                accounts, email, limits, queue, settings
benchmark.py perf_check.py evidence.py                              accuracy, speed, and the evidence report
marketing.py showcase.py    public home page and demo data
ui.py                       design system and app shell
benchmark/                  tuning and frozen held-out sets
test_*.py                   automated checks
demo_audio/                 demo clips, posters, pack labels, industry spreadsheets
docs/                       test results, benchmark report, judging-day checklist, screenshots, demo video
```

---

## Team

**Team SentinelX**, ActTrident AI Hackathon 2026, GRC track (Governance, Risk and Compliance).

- **Anurag Namdeo Gavit:** design, engineering, testing. [GitHub](https://github.com/anuraggavit24) · [LinkedIn](https://linkedin.com/in/anurag-gavit-b5878128b)

Development was assisted by Claude (Anthropic). All companies, products and people in the demo data are fictional.

## License

No licence has been chosen yet, so all rights are reserved by the author. Open an issue if you want to use the code.
