# Step 5 spec: going online

**Goal:** anyone with the password can use VoiceDesk from a link, and broken code can't go live.

## Password
- One shared username and password, asked for by the browser. It covers every page and API route.
- `/api/health` stays open so Render can check the app. It only says "ok" or "down".
- The online version refuses to start without a password, so it can't be left open by mistake.
- On a computer with no `APP_PASSWORD` set, nothing changes and no password is asked for.

## From code to live
1. Code is pushed to GitHub.
2. GitHub runs three checks: the backend tests, the screen build, and a real start of the Docker image.
3. Render deploys only if all three pass.
4. Render checks `/api/health` before switching over. If it fails, the old version stays live.
5. The Health page shows which version is running.

## The online version is a demo
Render's free plan sleeps after 15 minutes without visitors and takes about a minute to wake. It
also loses its files when it sleeps, so tickets and Health notes reset and sample tickets return.
Keeping data needs a paid disk or a separate database.

## Not included
Separate accounts per person, and limits on how often someone can try a password or use Groq.
