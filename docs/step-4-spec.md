# Step 4 spec: health page and error logging

**Goal:** when something breaks or slows down, we find out, find the cause, fix it and write down
what we learned.

## What is watched
| Kind | Recorded when |
|---|---|
| error | The server hits a bug and a request fails |
| slow | A request takes over 1 second (15 seconds for the two routes that wait for Groq) |
| groq | Groq rejects a request, hits its limit or can't be reached |
| browser | The screen itself crashes in someone's browser |

## Rules
1. The same problem happening again adds to its count. It doesn't make a new entry.
2. Each problem has a note for the cause and the fix, and can be marked fixed.
3. If a fixed problem happens again, it goes back to open, with its note kept.
4. A person who hits a server error sees a short code. The same code is in the log file next to
   the full error, so one can be found from the other.
5. Watching must never break the app. If a problem can't be saved, it is still written to the log.

## Privacy
Problems store the route, the type of error and the place in the code. They never store ticket text,
commands, addresses with details filled in, or keys. The log file also has the full error, which can
include some data, so it stays on the server and out of Git.

## API
| Method | Path | Does |
|---|---|---|
| GET | /api/health | Short check for uptime tools: 200 if the database works, 503 if not |
| GET | /api/health/details | Everything the health page shows |
| PATCH | /api/health/problems/{id} | Saves a note, or marks a problem fixed or open |
| POST | /api/health/browser-errors | Reports a crash from the screen |

## Limits
- Speed figures cover the last 200 requests per route and restart with the app.
- One shared password protects the online version (step 5), so notes do not show who wrote them.
- Failed deploys show up in GitHub and Render, not here. The app has no background jobs to watch.
