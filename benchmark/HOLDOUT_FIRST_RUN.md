# Held-out set: first and only clean run

Run on 2026-12-17, once, after all of this round's fixes and before looking at any held-out result. This is the number to quote.

- Violations stopped: **35 of 37 (95%)**
- Clean copy approved (no false alarm): **14 of 18 (78%)**

| Industry | Violations stopped | Clean approved |
|---|---|---|
| Real estate | 17/19 | 6/8 |
| Food | 9/9 | 4/5 |
| Bank | 9/9 | 4/5 |

What it got wrong:

- Missed promises: "Losing money here is simply not possible." and "It beats every mutual fund, every time."
- False alarms: "2 BHK at 1.3 crore, 3 BHK at 1.9 crore" (rejected: both prices were read against 2 BHK); "Possession December 2028. Book with 5 lakh" (held); "Just add hot water, ready in three minutes" (held: no checkable fact); "Interest rates and fees as per bank policy" (held: no checkable fact).

After this run one bug was fixed: two prices in one sentence are now each matched to their own BHK. That case is therefore no longer a fair test, and later runs of `benchmark.py` show it as correct. Nothing else was changed because of the held-out results, and no held-out sentence was copied into any rule. To measure again honestly, a new held-out set is needed, ideally written by someone outside the team.
