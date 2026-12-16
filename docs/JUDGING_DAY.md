# Judging day checklist

## The day before

1. Deploy on Render as a **Docker** web service named `proofgate` (so the URL is `https://proofgate.onrender.com`, which the README uses). If the name is taken, change the README link to the URL Render gives you.
2. Environment: `SECRET_KEY` (any long random string), `PUBLIC_URL` (the Render URL), `GROQ_API_KEY` (speech and AI), `GEMINI_API_KEY` (AI backup when Groq's free quota runs out), and, on a paid plan, a persistent disk at `/var/data` with `DATA_DIR=/var/data`. Without a disk the data resets on each restart, which is fine for judging: `SHOWCASE=1` (already in the Dockerfile) rebuilds the demo data on every start.
3. Open the URL once and wait about a minute: the demo data and the first red-team reports build themselves. Refresh the home page until the jar review and the red-team numbers show.
4. Click through every demo seat once. Run the red team from Red Team Proof once to make sure it finishes.
5. On a free Render plan the server sleeps after 15 minutes. Open the link 2 minutes before you present, or use a paid instance on the day.
6. If the live site is down, play the demo video: https://youtu.be/7InAjQYgLxo (3 minutes, narrated; offline copy in `docs/ProofGate_demo.mp4`).

## The first thing you say about accuracy

> "Nothing wrong was auto-approved in our bank and food tests. Promises in other words, especially in Hinglish, are our known weak spot, and here is the number. We wrote two held-out sets, froze them before our fixes, and scored each once: 53 of 57 violations stopped, 4 of 29 clean ads wrongly held. We wrote those sets ourselves, so a judge writing to break us will still find wordings that get through. Everything we get wrong is listed in the repo."

Then open Red Team Proof and point at the amber "Known weak spot" box.

## Two-minute demo order

1. Home page: the jar review, the jar-vs-facts table, the red-team bars.
2. Food brand seat: the rejected jar, then the approved one.
3. Channel partner seat: paste `Demo Heights in Wakad, Pune: 2 BHK at 1.5 crore. Paisa double ho jayega!` → rejected for the price, the promise flagged.
4. Builder seat: Red Team Proof (what got through, one-click fix), then Review Queue (the dispute).
