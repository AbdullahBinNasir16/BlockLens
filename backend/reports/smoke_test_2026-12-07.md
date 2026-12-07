# Smoke test, 7 Dec 2026

The API and scorer were restarted on 7 Dec 2026 after the outage that began
6 Dec 04:38 PKT. This test was run straight after the restart. Times are PKT.

## Start

- `backend/scripts/start_live.ps1`: Postgres was already up; the API started
  on port 8000 with no errors. The scorer and resolver run inside the API
  process.
- `/api/health`: 200; database ok; `buyer-loss-v1` loaded; scorer running.
  The API log has no errors.

## Scorer

- **First new `recorded_at`: 7 Dec 12:02:59.** This was the first of 3,944
  outage rows, for launches from 6 Dec 04:38 onward, all marked "missed during
  an outage (past its 6-hour mark)". No score was made up for a launch past
  its 6-hour mark.
- **First new scored row: recorded 12:58:39.** It was a catch-up score: the
  launch was at 05:54 and scored at 12:19.
- **First near-real-time score:** launch at 13:01:54, scored 14 min after
  launch, recorded 13:16:01.
- **Lag:** the scorer was still catching up at the time of writing. The
  median time from launch to score over the last 30 minutes was 25.7 min. The
  features still come from the first 5 minutes only, but the score arrives
  late.
- **By 14:07:** 664 scored launches since the restart; 604 of them were
  scored within 6 hours of launch and 66 within 15 minutes. The first
  post-restart full run completed at 14:07.

## Screens (examiner walk, `e2e/examiner_walk.mjs`)

The second run, after the API had warmed up, had no page errors. The output
is in `smoke_test_2026-12-07_walk.json`, with screenshots in
`figures/smoke_test_2026-12-07_*.png`.

| Check | Result |
|---|---|
| Live data on every data screen | Clean. Launches, Trending, Portfolio, History and the token pages are live. The sample labels left are the intended ones: Sibyl's case study and the landing-page case studies, both labelled. |
| Launches page matches the pack | Clean: 7.7×, 22.5×, 3.1× and 21.7× (n = 1,601, 57 losses), plus the dated 5.7× to 4.1× correction. |
| Unknown address, empty state | Clean. "Not researched"; the model panel says "Outside the model's scope"; no score is shown. Same result visiting the address directly and typing it in. |
| Model Health | "SCORER STALE" during the walk. That was true at the time: the scorer had not yet completed a run. Not re-walked after the 14:07 run. |

## Not clean

- **During the first walk, right after startup:**
  - Trending showed "SAMPLE DATA, snapshot of 3 Nov, not live, CONNECTING".
  - The C2 paragraph was missing from Launches, because the forward record
    was not yet filled.
  - The unknown-address page said "the API is not reachable".

  All three cleared once the API had warmed up and the resolver had filled
  the forward record.
- **`/app/token/not-an-address`** shows the unknown-token page, not an
  "invalid address" message. This predates the test and was left unchanged.
