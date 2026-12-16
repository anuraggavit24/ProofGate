# ProofGate

**Nothing goes live until it's proven safe.** Channel partners, agencies, influencers and AI tools now make most of what a brand publishes. ProofGate checks every video, poster, pack label, document and post against the company's approved facts and the rules it answers to, before it is published. It explains every problem, suggests a fix, and sends anything it is unsure about to a person. Then it **attacks its own checker** with the company's rules in disguise and reports how often it was fooled.

- **Track:** GRC (Governance, Risk & Compliance), ActTrident AI Hackathon 2026
- **Team:** SentinelX (Anurag Namdeo Gavit)
- **Live demo:** https://proofgate.onrender.com (the server may take up to a minute to wake on the first visit)
- **Backup demo video:** [docs/ProofGate_demo.mp4](docs/ProofGate_demo.mp4), the same walkthrough recorded, in case the link is down
- **Architecture:** [ARCHITECTURE.md](ARCHITECTURE.md) · **Accuracy on a labelled set:** [docs/BENCHMARK.md](docs/BENCHMARK.md)

---

## Try it in three minutes (no sign-up)

Open the home page. It shows a real review from the demo data and the latest red-team score, then four demo seats.

| Seat | What to do | What you should see |
|---|---|---|
| **Brand manager, food** (Tiffin Tree Foods) | Open the rejected peanut butter label | Four violations read from the image: "No added sugar" on a product that contains sugar, 500 g printed for a 350 g pack, MRP ₹249 for ₹269, and a banned "boosts immunity" claim. The corrected label is auto-approved with an approval ID. |
| **Brand manager, real estate** (Demo Developer) | **Red Team Proof** in the sidebar, then **Run the red team now** | About 165 disguised attempts in about a minute. Catch rate per trick and per rule, the same attempts with plain matching for comparison, and every attempt that got through with a one-click fix. |
| | **Review Queue** | A disputed poster and a "certain appreciation" promise waiting for a decision. Approve or reject with a note; it lands in the audit trail. |
| **Channel partner** (Rahul Realty) | **Submit Content → Paste copy**: `Demo Heights in Wakad, Pune: 2 BHK at 1.5 crore` | Rejected: the approved 2 BHK price is 1.3 crore. Then try `g u a r a n t e e d returns`: caught as a disguised banned claim. |
| **Freelancer** (Priya Freelance) | Upload a poster from **Demo Files** | Text read from the image and every price and claim checked. One login works for two companies. |

All companies, products and people in the demo are fictional.

---

## What makes it different

| | |
|---|---|
| **It proves its own catch rate** | The red team hides each banned claim, confidential term and approved price with 15 tricks creators use (spaced letters, look-alike letters, hidden characters, digits for letters, split lines, faint or tiny print on images, instructions to the AI, paraphrases), adds 30 outcome promises in English, Hinglish, Hindi and Marathi, and runs every attempt through the real pipeline, for real estate, food and banking. Plain text matching stops about a third of the text attempts; ProofGate stops about 98%. That list is ours and we could see it while tuning, so the number to quote is the held-out one below. |
| **Measured on content it had never seen** | Two held-out sets (86 sentences across real estate, food and banking) were each written and frozen with a SHA-256 fingerprint **before** a round of fixes, and scored once. Set 1: **35 of 37 violations stopped, 14 of 18 clean ads approved.** Set 2, heavy on Hinglish, Hindi and Marathi: **18 of 20 stopped, 11 of 11 clean approved.** Both were written by the team, not by customers or judges. Every case: [benchmark/](benchmark/), [docs/BENCHMARK.md](docs/BENCHMARK.md). |
| **Facts, not keyword lists** | Prices, quantities and claims are compared with the dated, approved facts of the exact product and variant named in the content, in any notation: "₹269/-", "1.3 crore", Hindi and Marathi number words. |
| **AI never approves** | Decisions come from code and approved facts. AI (optional) helps with speech, reworded claims and rewrites, and can only send content to a person. Groq is used first; when its free quota runs out, it rate-limits or refuses the key, the same request goes to Google Gemini (`GEMINI_API_KEY`). |
| **Uncertainty is a status** | Unsure means SUPERVISION, never a pass. Approval needs the product identified, a verified claim and nothing open. |
| **Every decision has a record** | Approval ID, SHA-256 file fingerprint, the fact versions used, and a full audit trail. |

---

## How a review works

```
content (video, audio, poster, pack label, PDF, web page, pasted copy)
  → 1 Read       speech to text · OCR on frames and images · document text
  → 2 Normalise  evasion guard: undo look-alike letters, hidden characters, spacing, digits, split lines; flag AI instructions
  → 3 Identify   which product and which variant; unsure → the creator confirms
  → 4 Check      prices and the company's own facts · banned claims · confidential terms · outcome promises · brand and accessibility
  → 5 Decide     AUTO_APPROVED (ID + hash) · REJECTED (reason + fix) · BLOCKED · SUPERVISION · NEEDS_CONFIRMATION
```

Word files are read in full: body, tables, nested tables, text boxes, headers, footers, footnotes and endnotes (each extra line is labelled, for example "Footer: ..."). Reviewer comments are not read, because they are notes about the copy, not the copy.

Every finding shows the **rule source** under "Why it matters": the public regulation from the company's industry pack that the check rests on (RERA Act 2016 s.12 for property facts, SEBI collective investment rules for assured returns, RBI Fair Practices Code for bank rates, FSSAI for food labels, ASCI for "best" and "number one", the Consumer Protection Act and CCPA 2022 guidelines otherwise). Checks that only enforce the company's own rules (confidential terms, brand colours, preferred wording) say so instead of naming a law.

**Lessons are narrow on purpose.** When a person overturns a flag ("We do NOT offer guaranteed returns"), ProofGate learns the exact way the negation reaches the phrase. Later it only clears a sentence where the negator governs the phrase the same way: at most three words between them, each an offering word (offer, give, promise) or a word from the approved sentence. "We do not hide that we offer guaranteed returns" stays flagged. Prices and facts are never learned, and the result page names the lesson it relied on.

**Guideline Health needs evidence.** It recommends narrowing a rule only after at least 3 decided disputes on it. Below that it shows "Low evidence" and recommends nothing.

The red team sends its probes through the same five steps, stores nothing and emails nobody. Details and the diagram: [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Run it locally

**Needs:** Python 3.11, `ffmpeg`. Optional: Tesseract OCR (images and on-screen text; add `hin` and `mar` for Hindi and Marathi), a free Groq API key (speech and AI) and a free Gemini API key as the AI backup.

```bash
git clone https://github.com/anuraggavit24/proofgate.git
cd proofgate
python -m venv .venv
# Windows: .venv\Scripts\activate        macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                     # every key is optional
SHOWCASE=1 python -m uvicorn main:app --port 8000
```

Open http://localhost:8000. With `SHOWCASE=1` the demo data (Tiffin Tree Foods, ten reviews, a dispute and a red-team report for each demo company) is built in the background in about a minute. On Windows, `start_proofgate.bat` sets up the environment and starts the app.

- **Without any key:** pasted copy, documents, web pages, posters and pack labels (with Tesseract), rules, facts, the red team, insights and the whole review workflow work. Speech needs `GROQ_API_KEY` or `TRANSCRIBE_MODE=local` with faster-whisper.

### Docker / Render

```bash
docker build -t proofgate .
docker run -p 8000:10000 -e SECRET_KEY=change-me -e GROQ_API_KEY=your_key proofgate
```

The image has ffmpeg and Tesseract (English, Hindi, Marathi) and sets `SHOWCASE=1`. On Render: a Docker web service, `SECRET_KEY`, `GROQ_API_KEY`, `PUBLIC_URL`, and a persistent disk with `DATA_DIR` pointing to it.

---

## Testing

```bash
python engine.py --selftest       # number engine
python test_redteam.py            # evasion guard, prompt injection, pack labels, a full red-team run
python benchmark.py               # tuning and frozen held-out sets, both directions -> docs/BENCHMARK.md
python test_judge_crawl.py        # every page and form as every user, with bad input
python test_pipeline.py           # end-to-end review workflow
# each test_*.py runs on its own and prints PASS / FAIL, ending with ALL PASSED
```

Speech and AI are replaced by scripted answers in the tests, so results do not depend on a network. `test_groq.py` is a live check that runs only with a real key.

---

## Known weak spot (we say it first)

**Promises in other words.** A banned-phrase list can never hold every way of saying "you will make money". So the gate also uses structural rules: a money or outcome word with a certainty or future word in one sentence; a loss word with a negation ("ghata... koi scene nahi", "पैसा कभी नहीं डूबता"); a multiplier ("teen guna", "दुप्पट"); and claims no fact can confirm ("India's best", "only 3 flats left", "RERA approved" with no number, "metro at your doorstep"). All of these go to a person. On the held-out sets the gate still missed 4 of 57 violations, and judges writing to break it still find wordings that get through. We chose more false alarms over more misses.

**Banks and insurers get number checks plus triage.** Rates ("8.50 per cent"), fees, loan limits, cashback and offer end dates are checked against the rate card, the variant is picked from the ad's words ("used car", "pre-owned", "self-employed"), and an amount that equals an approved value is verified even when the ad doesn't name the fact. An ad with nothing checkable at all ("Visit your nearest branch") still goes to a person; in a busy queue a company would want a setting to approve those, which we have not built.

## Known limitations

- The red team's attack set is ours. A high score means these tricks are covered, not every possible trick. Spoken audio and non-English disguises are not attacked yet.
- Paraphrased confidential terms ("internal markdown" for "internal discount") can still get through; the report shows them so they can be added as rules.
- Speech to text and OCR make mistakes. Numbers are re-checked in code and low confidence goes to a person.
- RERA numbers are checked for format only.
- Scanned PDFs are refused with "upload the pages as images"; they are not OCR'd page by page.
- Without an AI key, suggested wording appears only when a single fix is clear. A rejected ad with a wrong price and a banned phrase gets the reasons and the approved price, not a rewritten sentence.
- One process and SQLite: right for a pilot. Scale-out plan in [ARCHITECTURE.md](ARCHITECTURE.md).
- Both labelled sets were written by the team (one author), not by customers. The held-out set is honest in time (frozen before the fixes), not fully independent; a set written by an outsider is the next step.

## Repository layout

```
main.py                     entry point (40 lines): loads the proofgate package in layer order
proofgate/core.py           configuration, app, CSRF check, database, sessions, page shell
proofgate/pipeline.py       the gate: read, normalise, identify, check, decide
proofgate/render.py         how a review is shown
proofgate/routes/           creator, review, brand, catalog, setup, pdf_import, accounts, bulk, ai, proof, public
evasion.py                  disguises, prompt injection, outcome promises (English, Hinglish, Hindi, Marathi)
redteam.py                  the self-audit loop
engine.py  realestate.py  generic.py  amounts.py  phon.py  assets.py  ocr.py  formats.py     checks and readers
ai_review.py  rewrite.py  learning.py  llm.py          optional AI, advisory only
governance.py  packs.py  importer.py  accounts.py  mailer.py  ratelimit.py  jobs.py
marketing.py  showcase.py   public home page and demo data
ui.py                       design system and app shell
docs/ProofGate_demo.mp4     backup walkthrough video
test_*.py                   automated checks
demo_audio/                 demo clips, posters, pack labels, industry spreadsheets
```

Development was assisted by Claude (Anthropic).
