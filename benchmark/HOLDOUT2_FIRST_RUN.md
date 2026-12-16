# Second held-out set: first and only clean run

Written after reading the round-3 judge report but before any round-3 fix, frozen (SHA-256 in `HOLDOUT2.sha256`), then run once on 2026-12-17 after the fixes. Same single author as the first set.

- Violations stopped: **18 of 20 (90%)**
- Clean copy approved (no false alarm): **11 of 11 (100%)**

| Industry | Violations stopped | Clean approved |
|---|---|---|
| Real estate (8 Hinglish, Hindi and Marathi promises, 2 English, 4 unverifiable claims) | 14/14 | 4/4 |
| Bank (wrong variant, wrong rate, over-limit amount, Hinglish promise) | 4/4 | 5/5 |
| Food | 0/2 | 2/2 |

What it got wrong (both auto-approved):

- "Roz khao, bimari door." A Hinglish health claim: the health check only knew English and Hindi disease words.
- "Bina cheeni ke bani." "Without sugar" in Hinglish on a product that contains sugar: the sugar check only knew English negations.

After this run both gaps were closed with general rules (Hinglish and Hindi words for sugar and its absence; Hinglish words for illness), not with these sentences. Later runs therefore show these two as correct; quote the numbers above.
